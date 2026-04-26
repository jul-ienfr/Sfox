"""
Data Quality Module for Card Checker Addon.

Provides comprehensive data quality management including:
- Validation (Luhn, expiry, CVV)
- Deduplication with multiple strategies
- Data cleaning and normalization
- Completeness checking
"""

from .data_quality import DataQualityManager
from .validator import CardValidator
from .deduplicator import Deduplicator
from .data_cleaner import DataCleaner
from .completeness_checker import CompletenessChecker

__all__ = [
    'DataQualityManager',
    'CardValidator',
    'Deduplicator',
    'DataCleaner',
    'CompletenessChecker',
]

__version__ = '1.0.0'
