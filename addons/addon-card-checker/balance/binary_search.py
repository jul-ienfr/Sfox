"""
Binary Search Algorithm for Balance Discovery

Implémentation générique de recherche binaire adaptée à la découverte de solde.
"""

import asyncio
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Optional, Awaitable, Tuple
import logging

logger = logging.getLogger(__name__)


class SearchResult(Enum):
    """Résultat d'un test de montant."""
    APPROVED = "approved"           # Montant approuvé (solde >= montant)
    DECLINED = "declined"           # Montant refusé (solde < montant)
    PARTIAL = "partial"             # Approbation partielle (solde révélé)
    ERROR = "error"                 # Erreur technique
    RATE_LIMITED = "rate_limited"   # Trop de requêtes


@dataclass
class SearchState:
    """État de la recherche binaire."""
    low: float
    high: float
    iterations: int
    last_approved: Optional[float]
    last_declined: Optional[float]
    found_balance: Optional[float]
    confidence: float  # 0.0 - 1.0


class BinarySearcher:
    """
    Algorithme de recherche binaire pour découverte de solde.
    
    Utilise une approche dichotomique pour trouver le solde exact
    en testant des montants de plus en plus précis.
    """
    
    def __init__(
        self,
        precision: float = 0.01,
        max_iterations: int = 20,
        delay_between_tests: float = 1.0,
        use_golden_ratio: bool = True
    ):
        """
        Args:
            precision: Précision souhaitée (ex: 0.01 pour le centime)
            max_iterations: Nombre max d'itérations
            delay_between_tests: Délai entre chaque test (secondes)
            use_golden_ratio: Utiliser le ratio d'or au lieu de 0.5
        """
        self.precision = precision
        self.max_iterations = max_iterations
        self.delay_between_tests = delay_between_tests
        self.use_golden_ratio = use_golden_ratio
        
        # Ratio d'or ≈ 0.618 - converge plus vite dans certains cas
        self.golden_ratio = 0.618033988749895
    
    async def search(
        self,
        min_amount: float,
        max_amount: float,
        test_func: Callable[[float], Awaitable[Tuple[SearchResult, Optional[float]]]]
    ) -> SearchState:
        """
        Effectue une recherche binaire pour trouver le solde.
        
        Args:
            min_amount: Montant minimum à tester
            max_amount: Montant maximum à tester
            test_func: Fonction async qui teste un montant et retourne (result, partial_amount)
        
        Returns:
            SearchState avec le résultat de la recherche
        """
        state = SearchState(
            low=min_amount,
            high=max_amount,
            iterations=0,
            last_approved=None,
            last_declined=None,
            found_balance=None,
            confidence=0.0
        )
        
        logger.info(f"Démarrage recherche binaire: {min_amount:.2f} - {max_amount:.2f}")
        
        while state.iterations < self.max_iterations:
            # Vérifier si on a atteint la précision souhaitée
            if (state.high - state.low) <= self.precision:
                state.found_balance = state.low if state.last_approved else state.high
                state.confidence = self._calculate_confidence(state)
                logger.info(f"Précision atteinte: {state.found_balance:.2f} (conf: {state.confidence:.2%})")
                break
            
            # Calculer le prochain montant à tester
            test_amount = self.calculate_next_amount(state.low, state.high)
            state.iterations += 1
            
            logger.debug(f"Iteration {state.iterations}: test {test_amount:.2f}")
            
            # Tester le montant
            try:
                result, partial_amount = await test_func(test_amount)
            except Exception as e:
                logger.error(f"Erreur lors du test: {e}")
                result = SearchResult.ERROR
                partial_amount = None
            
            # Traiter le résultat
            if result == SearchResult.PARTIAL and partial_amount is not None:
                # Jackpot ! Approbation partielle révèle le solde exact
                state.found_balance = partial_amount
                state.confidence = 1.0
                logger.info(f"Approbation partielle: solde exact = {partial_amount:.2f}")
                break
            
            elif result == SearchResult.APPROVED:
                # Montant approuvé → solde >= test_amount
                state.last_approved = test_amount
                state.low = test_amount
                logger.debug(f"Approuvé → nouvelle borne basse: {state.low:.2f}")
            
            elif result == SearchResult.DECLINED:
                # Montant refusé → solde < test_amount
                state.last_declined = test_amount
                state.high = test_amount
                logger.debug(f"Refusé → nouvelle borne haute: {state.high:.2f}")
            
            elif result == SearchResult.RATE_LIMITED:
                # Pause plus longue avant de réessayer
                logger.warning("Rate limited, pause de 30s...")
                await asyncio.sleep(30)
                state.iterations -= 1  # Ne pas compter cette itération
                continue
            
            elif result == SearchResult.ERROR:
                # Erreur technique, réessayer avec un délai
                logger.warning("Erreur, pause de 5s...")
                await asyncio.sleep(5)
                continue
            
            # Délai entre les tests
            if self.delay_between_tests > 0:
                await asyncio.sleep(self.delay_between_tests)
        
        # Si on n'a pas trouvé de solde exact, estimer
        if state.found_balance is None:
            if state.last_approved is not None:
                state.found_balance = state.last_approved
            elif state.last_declined is not None:
                state.found_balance = 0.0
            state.confidence = self._calculate_confidence(state)
        
        return state
    
    def calculate_next_amount(self, low: float, high: float) -> float:
        """
        Calcule le prochain montant à tester.
        
        Utilise soit le milieu (0.5) soit le ratio d'or (0.618) 
        pour une convergence potentiellement plus rapide.
        
        Args:
            low: Borne basse actuelle
            high: Borne haute actuelle
        
        Returns:
            Prochain montant à tester
        """
        if self.use_golden_ratio:
            # Le ratio d'or peut être plus efficace dans certains cas
            ratio = self.golden_ratio
        else:
            ratio = 0.5
        
        amount = low + (high - low) * ratio
        
        # Arrondir à la précision souhaitée
        amount = round(amount / self.precision) * self.precision
        
        # S'assurer qu'on ne retourne pas les bornes exactes
        if amount <= low:
            amount = low + self.precision
        if amount >= high:
            amount = high - self.precision
        
        return amount
    
    def _calculate_confidence(self, state: SearchState) -> float:
        """
        Calcule le niveau de confiance du résultat.
        
        Basé sur :
        - La réduction de l'intervalle
        - Le nombre d'itérations
        - La présence d'approbations/refus
        """
        if state.found_balance is None:
            return 0.0
        
        # Intervalle initial vs final
        initial_range = state.high - state.low
        
        # Si on a à la fois approuvé et refusé, haute confiance
        if state.last_approved is not None and state.last_declined is not None:
            range_reduction = 1 - ((state.last_declined - state.last_approved) / initial_range)
            confidence = min(0.99, 0.5 + range_reduction * 0.5)
        elif state.last_approved is not None:
            # On sait que le solde est au moins last_approved
            confidence = 0.6
        elif state.last_declined is not None:
            # On sait que le solde est moins que last_declined
            confidence = 0.4
        else:
            confidence = 0.1
        
        # Bonus pour les itérations
        iteration_bonus = min(0.2, state.iterations * 0.01)
        
        return min(0.99, confidence + iteration_bonus)


class AdaptiveBinarySearcher(BinarySearcher):
    """
    Version adaptative qui ajuste sa stratégie selon les résultats.
    
    - Commence avec des pas plus grands
    - Affine progressivement
    - Détecte les patterns de réponse
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.step_multipliers = [0.5, 0.25, 0.1, 0.05, 0.01]
        self.current_step_index = 0
    
    async def adaptive_search(
        self,
        start_amount: float,
        test_func: Callable[[float], Awaitable[Tuple[SearchResult, Optional[float]]]]
    ) -> SearchState:
        """
        Recherche adaptative qui commence à un montant et explore.
        
        Utile quand on ne connaît pas la fourchette probable.
        """
        # Trouver d'abord une borne haute (premier refus)
        current = start_amount
        step = start_amount  # Double à chaque fois
        
        state = SearchState(
            low=0.0,
            high=float('inf'),
            iterations=0,
            last_approved=None,
            last_declined=None,
            found_balance=None,
            confidence=0.0
        )
        
        # Phase 1: Trouver la borne haute
        while state.last_declined is None and state.iterations < 10:
            state.iterations += 1
            result, partial = await test_func(current)
            
            if result == SearchResult.PARTIAL and partial is not None:
                state.found_balance = partial
                state.confidence = 1.0
                return state
            elif result == SearchResult.APPROVED:
                state.last_approved = current
                state.low = current
                current = current * 2  # Doubler
            elif result == SearchResult.DECLINED:
                state.last_declined = current
                state.high = current
                break
            
            await asyncio.sleep(self.delay_between_tests)
        
        # Phase 2: Recherche binaire classique
        if state.last_declined is not None:
            return await self.search(state.low, state.high, test_func)
        
        return state
