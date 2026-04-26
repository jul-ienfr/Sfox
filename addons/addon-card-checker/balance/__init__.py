"""
Balance Discovery Module

Découverte de solde pour cartes de crédit/débit via différentes méthodes :
- Recherche binaire (dichotomique)
- Détection d'approbation partielle
- APIs externes pour cartes prépayées/gift cards
"""

from .balance_discoverer import BalanceDiscoverer
from .binary_search import BinarySearcher
from .partial_approval import PartialApprovalDetector
from .balance_tracker import BalanceTracker
from .balance_api import BalanceAPIClient

__all__ = [
    "BalanceDiscoverer",
    "BinarySearcher",
    "PartialApprovalDetector",
    "BalanceTracker",
    "BalanceAPIClient",
]

__version__ = "1.0.0"
