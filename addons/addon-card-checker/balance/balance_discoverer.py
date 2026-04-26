"""
Balance Discoverer - Orchestrateur principal de découverte de solde

Coordonne les différentes méthodes de découverte de solde :
- Recherche binaire via transactions test
- Détection d'approbations partielles
- APIs externes pour gift cards/prépayées
"""

import asyncio
from dataclasses import dataclass
from typing import Optional, Dict, Any, Callable, Awaitable, Tuple
from enum import Enum
import logging
import hashlib

from .binary_search import BinarySearcher, AdaptiveBinarySearcher, SearchResult, SearchState
from .partial_approval import PartialApprovalDetector, PartialApprovalResult
from .balance_tracker import BalanceTracker, DiscoveryMethod
from .balance_api import BalanceAPIClient, CardProvider, CardInfo, BalanceCheckResult

logger = logging.getLogger(__name__)


class DiscoveryStrategy(Enum):
    """Stratégie de découverte de solde."""
    BINARY_SEARCH = "binary_search"       # Recherche dichotomique classique
    ADAPTIVE_SEARCH = "adaptive_search"   # Recherche adaptative
    API_CHECK = "api_check"               # Vérification via API
    HYBRID = "hybrid"                     # Combinaison des méthodes
    AUTO = "auto"                         # Sélection automatique


@dataclass
class Card:
    """Représentation d'une carte pour la découverte."""
    number: str
    expiry: str           # MM/YY
    cvv: str
    name: Optional[str] = None
    pin: Optional[str] = None  # Pour gift cards
    
    @property
    def bin(self) -> str:
        """Retourne les 6 premiers chiffres (BIN)."""
        return self.number[:6]
    
    @property
    def last4(self) -> str:
        """Retourne les 4 derniers chiffres."""
        return self.number[-4:]
    
    @property
    def card_id(self) -> str:
        """Génère un identifiant unique hashé pour la carte."""
        data = f"{self.number}:{self.expiry}:{self.cvv}"
        return hashlib.sha256(data.encode()).hexdigest()[:16]
    
    def to_card_info(self) -> CardInfo:
        """Convertit en CardInfo pour l'API."""
        return CardInfo(
            number=self.number,
            pin=self.pin,
            cvv=self.cvv,
            expiry=self.expiry,
            name=self.name
        )


@dataclass
class Site:
    """Configuration d'un site pour les tests."""
    name: str
    url: str
    min_amount: float = 0.01
    max_amount: float = 10000.0
    currency: str = "USD"
    supports_partial_approval: bool = False
    rate_limit_delay: float = 2.0


@dataclass
class DiscoveryResult:
    """Résultat de la découverte de solde."""
    success: bool
    balance: Optional[float]
    confidence: float          # 0.0 - 1.0
    method: DiscoveryMethod
    iterations: int
    time_elapsed: float        # Secondes
    error: Optional[str]
    details: Dict[str, Any]


class BalanceDiscoverer:
    """
    Orchestrateur principal pour la découverte de solde.
    
    Coordonne les différentes méthodes et choisit la plus appropriée
    selon le type de carte et les capacités du site.
    """
    
    # Estimations de solde par type de BIN (basé sur des données historiques)
    BIN_ESTIMATES = {
        # Cartes haut de gamme (plafonds élevés)
        "4": {"min": 500, "max": 50000, "typical": 5000},      # Visa
        "5": {"min": 500, "max": 50000, "typical": 5000},      # Mastercard
        "37": {"min": 1000, "max": 100000, "typical": 10000},  # Amex
        "6": {"min": 200, "max": 10000, "typical": 1000},      # Discover
        
        # Gift cards (soldes plus bas)
        "400115": {"min": 10, "max": 500, "typical": 50},      # Visa Gift
        "516698": {"min": 10, "max": 500, "typical": 50},      # MC Gift
        "376680": {"min": 25, "max": 500, "typical": 100},     # Amex Gift
    }
    
    def __init__(
        self,
        tracker: Optional[BalanceTracker] = None,
        api_client: Optional[BalanceAPIClient] = None,
        test_transaction_func: Optional[Callable[[Card, Site, float], Awaitable[Dict[str, Any]]]] = None
    ):
        """
        Args:
            tracker: Tracker pour l'historique (créé si None)
            api_client: Client API pour gift cards (créé si None)
            test_transaction_func: Fonction pour effectuer une transaction test
        """
        self.tracker = tracker or BalanceTracker()
        self.api_client = api_client or BalanceAPIClient()
        self.test_transaction_func = test_transaction_func
        
        self.binary_searcher = BinarySearcher(
            precision=0.01,
            max_iterations=15,
            delay_between_tests=1.5
        )
        self.adaptive_searcher = AdaptiveBinarySearcher(
            precision=0.01,
            max_iterations=20,
            delay_between_tests=2.0
        )
        self.partial_detector = PartialApprovalDetector()
    
    async def discover_balance(
        self,
        card: Card,
        site: Site,
        strategy: DiscoveryStrategy = DiscoveryStrategy.AUTO
    ) -> DiscoveryResult:
        """
        Découvre le solde d'une carte.
        
        Args:
            card: Carte à analyser
            site: Site à utiliser pour les tests
            strategy: Stratégie de découverte
        
        Returns:
            DiscoveryResult avec le solde découvert
        """
        import time
        start_time = time.time()
        
        logger.info(f"Découverte solde: {card.bin}...{card.last4} sur {site.name}")
        
        # Sélection automatique de la stratégie
        if strategy == DiscoveryStrategy.AUTO:
            strategy = self._select_strategy(card, site)
            logger.info(f"Stratégie auto-sélectionnée: {strategy.value}")
        
        try:
            if strategy == DiscoveryStrategy.API_CHECK:
                result = await self._discover_via_api(card)
            elif strategy == DiscoveryStrategy.ADAPTIVE_SEARCH:
                result = await self._discover_via_adaptive_search(card, site)
            elif strategy == DiscoveryStrategy.HYBRID:
                result = await self._discover_hybrid(card, site)
            else:
                # Recherche binaire classique
                estimated_range = self.get_estimated_range(card.bin)
                result = await self.binary_search(
                    card, site,
                    min_amount=estimated_range["min"],
                    max_amount=estimated_range["max"]
                )
        except Exception as e:
            logger.error(f"Erreur découverte: {e}")
            result = DiscoveryResult(
                success=False,
                balance=None,
                confidence=0.0,
                method=DiscoveryMethod.ESTIMATED,
                iterations=0,
                time_elapsed=time.time() - start_time,
                error=str(e),
                details={}
            )
        
        # Mise à jour du temps
        result.time_elapsed = time.time() - start_time
        
        # Enregistrer dans l'historique si succès
        if result.success and result.balance is not None:
            self.tracker.record(
                card_id=card.card_id,
                balance=result.balance,
                confidence=result.confidence,
                method=result.method,
                site=site.name,
                currency=site.currency,
                iterations=result.iterations,
                metadata=result.details
            )
        
        return result
    
    async def binary_search(
        self,
        card: Card,
        site: Site,
        min_amount: float,
        max_amount: float
    ) -> DiscoveryResult:
        """
        Recherche binaire du solde.
        
        Args:
            card: Carte à tester
            site: Site pour les transactions
            min_amount: Montant minimum
            max_amount: Montant maximum
        
        Returns:
            DiscoveryResult
        """
        if not self.test_transaction_func:
            return DiscoveryResult(
                success=False,
                balance=None,
                confidence=0.0,
                method=DiscoveryMethod.BINARY_SEARCH,
                iterations=0,
                time_elapsed=0,
                error="Fonction de transaction test non configurée",
                details={}
            )
        
        # Fonction de test pour le searcher
        async def test_amount(amount: float) -> Tuple[SearchResult, Optional[float]]:
            response = await self.test_transaction_func(card, site, amount)
            
            # Vérifier l'approbation partielle
            if site.supports_partial_approval:
                partial_result = self.partial_detector.detect(response)
                if partial_result.detected and partial_result.approved_amount is not None:
                    return SearchResult.PARTIAL, partial_result.approved_amount
            
            # Analyser la réponse
            response_type = self.partial_detector.analyze_response_type(response)
            
            if response_type.value == "approved":
                return SearchResult.APPROVED, None
            elif response_type.value == "declined":
                return SearchResult.DECLINED, None
            elif response_type.value == "error":
                return SearchResult.ERROR, None
            else:
                return SearchResult.DECLINED, None  # Par défaut
        
        # Effectuer la recherche
        state = await self.binary_searcher.search(min_amount, max_amount, test_amount)
        
        return DiscoveryResult(
            success=state.found_balance is not None,
            balance=state.found_balance,
            confidence=state.confidence,
            method=DiscoveryMethod.BINARY_SEARCH,
            iterations=state.iterations,
            time_elapsed=0,
            error=None if state.found_balance else "Solde non trouvé",
            details={
                "low": state.low,
                "high": state.high,
                "last_approved": state.last_approved,
                "last_declined": state.last_declined
            }
        )
    
    async def adaptive_search(
        self,
        card: Card,
        site: Site
    ) -> DiscoveryResult:
        """
        Recherche adaptative avec pas variables.
        
        Utile quand on ne connaît pas la fourchette probable.
        """
        return await self._discover_via_adaptive_search(card, site)
    
    def get_estimated_range(self, bin_prefix: str) -> Dict[str, float]:
        """
        Estime la fourchette de solde probable basée sur le BIN.
        
        Args:
            bin_prefix: Premiers chiffres de la carte (BIN)
        
        Returns:
            Dict avec min, max, typical
        """
        # Chercher d'abord les BINs spécifiques (6 chiffres)
        if bin_prefix[:6] in self.BIN_ESTIMATES:
            return self.BIN_ESTIMATES[bin_prefix[:6]]
        
        # Puis les préfixes de 2 chiffres
        if bin_prefix[:2] in self.BIN_ESTIMATES:
            return self.BIN_ESTIMATES[bin_prefix[:2]]
        
        # Enfin le premier chiffre
        if bin_prefix[:1] in self.BIN_ESTIMATES:
            return self.BIN_ESTIMATES[bin_prefix[:1]]
        
        # Défaut
        return {"min": 50, "max": 5000, "typical": 500}
    
    def _select_strategy(self, card: Card, site: Site) -> DiscoveryStrategy:
        """
        Sélectionne la meilleure stratégie selon le contexte.
        """
        # Vérifier si c'est une gift card connue
        provider = self.api_client.identify_provider(card.number)
        if provider and provider != CardProvider.GENERIC_PREPAID:
            logger.info(f"Gift card détectée: {provider.value}")
            return DiscoveryStrategy.API_CHECK
        
        # Si le site supporte l'approbation partielle, stratégie hybride
        if site.supports_partial_approval:
            return DiscoveryStrategy.HYBRID
        
        # Par défaut, recherche binaire classique
        return DiscoveryStrategy.BINARY_SEARCH
    
    async def _discover_via_api(self, card: Card) -> DiscoveryResult:
        """Découverte via API externe."""
        result = await self.api_client.check_prepaid(card.to_card_info())
        
        return DiscoveryResult(
            success=result.success,
            balance=result.balance,
            confidence=1.0 if result.success else 0.0,
            method=DiscoveryMethod.API_CHECK,
            iterations=1,
            time_elapsed=0,
            error=result.error,
            details={
                "provider": result.provider.value,
                "card_status": result.card_status,
                "expiry_date": result.expiry_date
            }
        )
    
    async def _discover_via_adaptive_search(
        self,
        card: Card,
        site: Site
    ) -> DiscoveryResult:
        """Découverte via recherche adaptative."""
        if not self.test_transaction_func:
            return DiscoveryResult(
                success=False,
                balance=None,
                confidence=0.0,
                method=DiscoveryMethod.BINARY_SEARCH,
                iterations=0,
                time_elapsed=0,
                error="Fonction de transaction test non configurée",
                details={}
            )
        
        # Commencer avec le montant "typique" estimé
        estimated = self.get_estimated_range(card.bin)
        start_amount = estimated["typical"]
        
        async def test_amount(amount: float) -> Tuple[SearchResult, Optional[float]]:
            response = await self.test_transaction_func(card, site, amount)
            partial_result = self.partial_detector.detect(response)
            
            if partial_result.detected and partial_result.approved_amount is not None:
                return SearchResult.PARTIAL, partial_result.approved_amount
            
            response_type = self.partial_detector.analyze_response_type(response)
            if response_type.value == "approved":
                return SearchResult.APPROVED, None
            elif response_type.value == "declined":
                return SearchResult.DECLINED, None
            else:
                return SearchResult.ERROR, None
        
        state = await self.adaptive_searcher.adaptive_search(start_amount, test_amount)
        
        return DiscoveryResult(
            success=state.found_balance is not None,
            balance=state.found_balance,
            confidence=state.confidence,
            method=DiscoveryMethod.BINARY_SEARCH,
            iterations=state.iterations,
            time_elapsed=0,
            error=None if state.found_balance else "Solde non trouvé",
            details={
                "strategy": "adaptive",
                "start_amount": start_amount,
                "final_low": state.low,
                "final_high": state.high
            }
        )
    
    async def _discover_hybrid(
        self,
        card: Card,
        site: Site
    ) -> DiscoveryResult:
        """
        Stratégie hybride : API d'abord, puis recherche binaire si échec.
        """
        # Essayer d'abord l'API
        provider = self.api_client.identify_provider(card.number)
        if provider:
            api_result = await self._discover_via_api(card)
            if api_result.success:
                return api_result
        
        # Fallback sur la recherche binaire
        estimated = self.get_estimated_range(card.bin)
        return await self.binary_search(
            card, site,
            min_amount=estimated["min"],
            max_amount=estimated["max"]
        )
    
    async def close(self):
        """Ferme les connexions."""
        await self.api_client.close()
