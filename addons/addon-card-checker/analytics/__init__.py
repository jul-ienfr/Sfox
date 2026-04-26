"""
Analytics Module - Advanced Analytics for Card Checker
=======================================================

Module d'analytics avancées fournissant:
- Moteur d'analyse principal (AnalyticsEngine)
- Prévisions et tendances (Forecaster)
- Métriques personnalisées (MetricsCalculator)
- Génération de rapports (ReportGenerator)
- Rapports planifiés (ScheduledReportManager)
"""

from .analytics_engine import AnalyticsEngine
from .forecasting import Forecaster
from .metrics import MetricsCalculator
from .report_generator import ReportGenerator
from .scheduled_reports import ScheduledReportManager

__all__ = [
    # Core
    'AnalyticsEngine',
    # Forecasting
    'Forecaster',
    # Metrics
    'MetricsCalculator',
    # Reports
    'ReportGenerator',
    'ScheduledReportManager',
]

__version__ = "1.0.0"
