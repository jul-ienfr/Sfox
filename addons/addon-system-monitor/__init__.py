"""
System Monitor Addon for Swiftfox

This addon provides comprehensive system monitoring, auto-healing,
analytics, and cost tracking capabilities.

Modules:
    - healing: Auto-healing system with health monitoring
    - analytics: Advanced analytics with trend detection and forecasting
    - cost_tracker: Cost optimization and budget management

Author: Swiftfox Team
Version: 1.0.0
"""

from .healing import (
    AutoHealing,
    HealthStatus,
    HealthCheck,
    Issue,
    RecoveryAction
)

from .analytics import (
    AdvancedAnalytics,
    AnalyticsConfig,
    TrendData,
    AnomalyResult,
    Pattern
)

from .cost_tracker import (
    CostOptimizer,
    CostConfig,
    CostCategory,
    BudgetPeriod,
    AlertLevel,
    CostMetrics,
    Expense,
    CostAlert,
    OptimizationRecommendation
)


__all__ = [
    # Auto-Healing
    "AutoHealing",
    "HealthStatus",
    "HealthCheck",
    "Issue",
    "RecoveryAction",

    # Analytics
    "AdvancedAnalytics",
    "AnalyticsConfig",
    "TrendData",
    "AnomalyResult",
    "Pattern",

    # Cost Tracking
    "CostOptimizer",
    "CostConfig",
    "CostCategory",
    "BudgetPeriod",
    "AlertLevel",
    "CostMetrics",
    "Expense",
    "CostAlert",
    "OptimizationRecommendation"
]

__version__ = "1.0.0"
