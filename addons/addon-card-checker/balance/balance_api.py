"""
Balance API Client - APIs externes pour cartes prépayées et gift cards

Interfaces avec les APIs de vérification de solde des principaux fournisseurs.
"""

import asyncio
import aiohttp
import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class CardProvider(Enum):
    """Fournisseurs de cartes prépayées/gift cards."""
    AMAZON = "amazon"
    VISA_GIFT = "visa_gift"
    MASTERCARD_GIFT = "mastercard_gift"
    AMEX_GIFT = "amex_gift"
    WALMART = "walmart"
    TARGET = "target"
    STARBUCKS = "starbucks"
    APPLE = "apple"
    GOOGLE_PLAY = "google_play"
    STEAM = "steam"
    PLAYSTATION = "playstation"
    XBOX = "xbox"
    NETFLIX = "netflix"
    SPOTIFY = "spotify"
    UBER = "uber"
    GENERIC_PREPAID = "generic_prepaid"


@dataclass
class BalanceCheckResult:
    """Résultat d'une vérification de solde via API."""
    success: bool
    balance: Optional[float]
    currency: str
    provider: CardProvider
    error: Optional[str]
    expiry_date: Optional[str]
    last_transaction: Optional[str]
    card_status: str  # active, inactive, expired, blocked
    raw_response: Dict[str, Any]


@dataclass
class CardInfo:
    """Informations d'une carte pour vérification."""
    number: str
    pin: Optional[str] = None
    cvv: Optional[str] = None
    expiry: Optional[str] = None  # MM/YY ou MMYY
    name: Optional[str] = None


class BalanceAPIClient:
    """
    Client pour vérifier le solde via les APIs des fournisseurs.
    
    Supporte les gift cards et cartes prépayées de nombreux fournisseurs.
    """
    
    # Configuration des endpoints (fictifs - à remplacer par les vrais)
    PROVIDER_CONFIGS = {
        CardProvider.AMAZON: {
            "base_url": "https://www.amazon.com/gc/api",
            "balance_endpoint": "/balance",
            "requires_pin": True,
        },
        CardProvider.VISA_GIFT: {
            "base_url": "https://mygift.giftcardmall.com/api",
            "balance_endpoint": "/v1/card/balance",
            "requires_cvv": True,
        },
        CardProvider.MASTERCARD_GIFT: {
            "base_url": "https://www.mastercard.com/gift/api",
            "balance_endpoint": "/balance/check",
            "requires_cvv": True,
        },
        CardProvider.STARBUCKS: {
            "base_url": "https://www.starbucks.com/bff/api",
            "balance_endpoint": "/cards/balance",
            "requires_pin": True,
        },
        CardProvider.WALMART: {
            "base_url": "https://www.walmart.com/api/giftcard",
            "balance_endpoint": "/balance",
            "requires_pin": True,
        },
    }
    
    # BIN ranges pour identifier le type de carte
    BIN_PROVIDER_MAP = {
        # Visa Gift Cards
        "400115": CardProvider.VISA_GIFT,
        "426684": CardProvider.VISA_GIFT,
        "439309": CardProvider.VISA_GIFT,
        "471621": CardProvider.VISA_GIFT,
        # Mastercard Gift Cards  
        "516698": CardProvider.MASTERCARD_GIFT,
        "519657": CardProvider.MASTERCARD_GIFT,
        "531099": CardProvider.MASTERCARD_GIFT,
        # American Express Gift Cards
        "376680": CardProvider.AMEX_GIFT,
        "379005": CardProvider.AMEX_GIFT,
    }
    
    def __init__(
        self,
        timeout: float = 30.0,
        max_retries: int = 3,
        proxy: Optional[str] = None
    ):
        """
        Args:
            timeout: Timeout des requêtes en secondes
            max_retries: Nombre max de tentatives
            proxy: Proxy à utiliser (optionnel)
        """
        self.timeout = timeout
        self.max_retries = max_retries
        self.proxy = proxy
        self._session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Obtient ou crée une session HTTP."""
        if self._session is None or self._session.closed:
            connector = aiohttp.TCPConnector(limit=10, ttl_dns_cache=300)
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            self._session = aiohttp.ClientSession(
                connector=connector,
                timeout=timeout
            )
        return self._session
    
    async def close(self):
        """Ferme la session HTTP."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    async def check_gift_card(
        self,
        card: CardInfo,
        provider: CardProvider
    ) -> BalanceCheckResult:
        """
        Vérifie le solde d'une gift card.
        
        Args:
            card: Informations de la carte
            provider: Fournisseur de la gift card
        
        Returns:
            BalanceCheckResult avec le solde ou l'erreur
        """
        # Log BIN only (first 6 digits), never full card number
        logger.info(f"Vérification gift card {provider.value}: BIN={card.number[:6]}...")
        
        # Vérifier si le provider est supporté
        if provider not in self.PROVIDER_CONFIGS:
            return BalanceCheckResult(
                success=False,
                balance=None,
                currency="USD",
                provider=provider,
                error=f"Provider {provider.value} non supporté",
                expiry_date=None,
                last_transaction=None,
                card_status="unknown",
                raw_response={}
            )
        
        config = self.PROVIDER_CONFIGS[provider]
        
        # Vérifier les données requises
        if config.get("requires_pin") and not card.pin:
            return BalanceCheckResult(
                success=False,
                balance=None,
                currency="USD",
                provider=provider,
                error="PIN requis pour ce type de carte",
                expiry_date=None,
                last_transaction=None,
                card_status="unknown",
                raw_response={}
            )
        
        if config.get("requires_cvv") and not card.cvv:
            return BalanceCheckResult(
                success=False,
                balance=None,
                currency="USD",
                provider=provider,
                error="CVV requis pour ce type de carte",
                expiry_date=None,
                last_transaction=None,
                card_status="unknown",
                raw_response={}
            )
        
        # Effectuer la requête
        for attempt in range(self.max_retries):
            try:
                result = await self._make_balance_request(card, provider, config)
                return result
            except aiohttp.ClientError as e:
                logger.warning(f"Tentative {attempt + 1} échouée: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)  # Backoff exponentiel
            except Exception as e:
                logger.error(f"Erreur inattendue: {e}")
                break
        
        return BalanceCheckResult(
            success=False,
            balance=None,
            currency="USD",
            provider=provider,
            error="Échec après plusieurs tentatives",
            expiry_date=None,
            last_transaction=None,
            card_status="error",
            raw_response={}
        )
    
    async def _make_balance_request(
        self,
        card: CardInfo,
        provider: CardProvider,
        config: Dict[str, Any]
    ) -> BalanceCheckResult:
        """
        Effectue la requête de vérification de solde.
        
        Note: Implémentation générique - les vrais endpoints varient.
        """
        session = await self._get_session()
        
        url = config["base_url"] + config["balance_endpoint"]
        
        # Construire le payload selon le provider
        payload = self._build_payload(card, provider)
        headers = self._build_headers(provider)
        
        async with session.post(
            url,
            json=payload,
            headers=headers,
            proxy=self.proxy
        ) as response:
            data = await response.json()
            
            if response.status == 200 and data.get("success"):
                return BalanceCheckResult(
                    success=True,
                    balance=data.get("balance", 0.0),
                    currency=data.get("currency", "USD"),
                    provider=provider,
                    error=None,
                    expiry_date=data.get("expiry_date"),
                    last_transaction=data.get("last_transaction"),
                    card_status=data.get("status", "active"),
                    raw_response=data
                )
            else:
                return BalanceCheckResult(
                    success=False,
                    balance=None,
                    currency="USD",
                    provider=provider,
                    error=data.get("error", "Unknown error"),
                    expiry_date=None,
                    last_transaction=None,
                    card_status=data.get("status", "unknown"),
                    raw_response=data
                )
    
    def _build_payload(
        self,
        card: CardInfo,
        provider: CardProvider
    ) -> Dict[str, Any]:
        """Construit le payload selon le provider."""
        base_payload = {
            "card_number": card.number,
            "timestamp": int(time.time() * 1000),
        }
        
        if card.pin:
            base_payload["pin"] = card.pin
        if card.cvv:
            base_payload["cvv"] = card.cvv
        if card.expiry:
            base_payload["expiry"] = card.expiry
        
        return base_payload
    
    def _build_headers(self, provider: CardProvider) -> Dict[str, str]:
        """Construit les headers selon le provider."""
        return {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "X-Requested-With": "XMLHttpRequest",
        }
    
    async def check_prepaid(self, card: CardInfo) -> BalanceCheckResult:
        """
        Vérifie le solde d'une carte prépayée générique.
        
        Tente d'identifier le provider via le BIN puis utilise l'API appropriée.
        
        Args:
            card: Informations de la carte
        
        Returns:
            BalanceCheckResult
        """
        # Identifier le provider via le BIN
        bin_prefix = card.number[:6]
        provider = self.BIN_PROVIDER_MAP.get(bin_prefix, CardProvider.GENERIC_PREPAID)
        
        logger.info(f"Carte prépayée BIN {bin_prefix} → Provider: {provider.value}")
        
        if provider == CardProvider.GENERIC_PREPAID:
            # Essayer plusieurs méthodes génériques
            return await self._check_generic_prepaid(card)
        
        return await self.check_gift_card(card, provider)
    
    async def _check_generic_prepaid(
        self,
        card: CardInfo
    ) -> BalanceCheckResult:
        """
        Vérification générique pour cartes prépayées inconnues.
        
        Utilise des services tiers de vérification.
        """
        # Liste de services génériques à essayer
        generic_services = [
            self._check_via_visa_checkout,
            self._check_via_mastercard_lookup,
        ]
        
        for check_func in generic_services:
            try:
                result = await check_func(card)
                if result.success:
                    return result
            except NotImplementedError:
                # Service non implémenté, passer au suivant
                continue
            except Exception as e:
                logger.debug(f"Service générique échoué: {e}")
                continue
        
        return BalanceCheckResult(
            success=False,
            balance=None,
            currency="USD",
            provider=CardProvider.GENERIC_PREPAID,
            error="Impossible de vérifier le solde via les services disponibles",
            expiry_date=None,
            last_transaction=None,
            card_status="unknown",
            raw_response={}
        )
    
    async def _check_via_visa_checkout(
        self,
        card: CardInfo
    ) -> BalanceCheckResult:
        """Vérification via Visa Checkout (si applicable)."""
        # Implémentation placeholder
        raise NotImplementedError("Visa Checkout balance check not implemented")
    
    async def _check_via_mastercard_lookup(
        self,
        card: CardInfo
    ) -> BalanceCheckResult:
        """Vérification via Mastercard Lookup (si applicable)."""
        # Implémentation placeholder
        raise NotImplementedError("Mastercard lookup not implemented")
    
    def identify_provider(self, card_number: str) -> Optional[CardProvider]:
        """
        Identifie le provider d'une carte via son BIN.
        
        Args:
            card_number: Numéro de carte
        
        Returns:
            CardProvider ou None si non identifié
        """
        bin_prefix = card_number[:6]
        return self.BIN_PROVIDER_MAP.get(bin_prefix)
    
    def get_supported_providers(self) -> List[CardProvider]:
        """Retourne la liste des providers supportés."""
        return list(self.PROVIDER_CONFIGS.keys())
    
    async def batch_check(
        self,
        cards: List[CardInfo],
        provider: Optional[CardProvider] = None,
        concurrency: int = 3
    ) -> List[BalanceCheckResult]:
        """
        Vérifie le solde de plusieurs cartes en parallèle.
        
        Args:
            cards: Liste des cartes à vérifier
            provider: Provider spécifique (auto-détecté si None)
            concurrency: Nombre de requêtes parallèles
        
        Returns:
            Liste des résultats
        """
        semaphore = asyncio.Semaphore(concurrency)
        
        async def check_with_limit(card: CardInfo) -> BalanceCheckResult:
            async with semaphore:
                if provider:
                    return await self.check_gift_card(card, provider)
                else:
                    return await self.check_prepaid(card)
        
        tasks = [check_with_limit(card) for card in cards]
        return await asyncio.gather(*tasks)
