"""
Cost Optimizer Module

This module provides comprehensive cost tracking, budget management, and ROI analysis
for card checking operations. It tracks expenses across proxies, browsers, APIs, and
infrastructure, providing recommendations for cost optimization.

Features:
    - Cost tracking per test, proxy, API call
    - Budget management with alerts
    - ROI calculation and tracking
    - Cost breakdown by category
    - Optimization recommendations
    - Cost forecasting
    - Budget enforcement
    - Cost efficiency metrics

Author: Card Checker Team
Version: 1.0.0
"""

import logging
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Set
from collections import defaultdict
import statistics


# Configure logging
logger = logging.getLogger(__name__)


class CostCategory(Enum):
    """Cost category enumeration."""
    PROXY = "proxy"
    BROWSER = "browser"
    API_CAPTCHA = "api_captcha"
    API_SMS = "api_sms"
    API_EMAIL = "api_email"
    INFRASTRUCTURE = "infrastructure"
    STORAGE = "storage"
    BANDWIDTH = "bandwidth"
    OTHER = "other"


class BudgetPeriod(Enum):
    """Budget period enumeration."""
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class AlertLevel(Enum):
    """Alert level enumeration."""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class CostConfig:
    """Configuration for cost tracking and optimization.

    Attributes:
        cost_per_test: Base cost per test execution
        cost_per_proxy: Cost per proxy request
        cost_per_browser: Cost per browser instance hour
        cost_per_captcha: Cost per CAPTCHA solve
        cost_per_sms: Cost per SMS verification
        cost_per_email: Cost per email verification
        cost_per_gb_storage: Cost per GB of storage per month
        cost_per_gb_bandwidth: Cost per GB of bandwidth
        budget_daily: Daily budget limit
        budget_weekly: Weekly budget limit
        budget_monthly: Monthly budget limit
        alert_threshold_warning: Percentage of budget for warning (0-1)
        alert_threshold_critical: Percentage of budget for critical alert (0-1)
        enable_budget_enforcement: Whether to enforce budget limits
        enable_auto_optimization: Enable automatic cost optimization
        track_roi: Enable ROI tracking
        currency: Currency code (USD, EUR, etc.)
    """
    cost_per_test: float = 0.01
    cost_per_proxy: float = 0.001
    cost_per_browser: float = 0.10
    cost_per_captcha: float = 0.003
    cost_per_sms: float = 0.05
    cost_per_email: float = 0.001
    cost_per_gb_storage: float = 0.023
    cost_per_gb_bandwidth: float = 0.09
    budget_daily: float = 100.0
    budget_weekly: float = 600.0
    budget_monthly: float = 2400.0
    alert_threshold_warning: float = 0.75
    alert_threshold_critical: float = 0.90
    enable_budget_enforcement: bool = True
    enable_auto_optimization: bool = True
    track_roi: bool = True
    currency: str = "USD"


@dataclass
class CostMetrics:
    """Cost metrics for tracking expenses.

    Attributes:
        total_spent: Total amount spent
        tests_run: Number of tests executed
        cost_per_test: Average cost per test
        cost_per_successful_test: Average cost per successful test
        cost_by_category: Breakdown of costs by category
        period_start: Start of tracking period
        period_end: End of tracking period
        roi: Return on investment percentage
        efficiency_score: Cost efficiency score (0-100)
    """
    total_spent: float = 0.0
    tests_run: int = 0
    cost_per_test: float = 0.0
    cost_per_successful_test: float = 0.0
    cost_by_category: Dict[str, float] = field(default_factory=dict)
    period_start: datetime = field(default_factory=datetime.now)
    period_end: datetime = field(default_factory=datetime.now)
    roi: float = 0.0
    efficiency_score: float = 100.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        return {
            "total_spent": round(self.total_spent, 4),
            "tests_run": self.tests_run,
            "cost_per_test": round(self.cost_per_test, 4),
            "cost_per_successful_test": round(self.cost_per_successful_test, 4),
            "cost_by_category": {k: round(v, 4) for k, v in self.cost_by_category.items()},
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "roi": round(self.roi, 2),
            "efficiency_score": round(self.efficiency_score, 2)
        }


@dataclass
class Expense:
    """Individual expense record.

    Attributes:
        amount: Expense amount
        category: Cost category
        description: Expense description
        timestamp: When expense occurred
        metadata: Additional metadata
        test_id: Associated test ID if applicable
    """
    amount: float
    category: CostCategory
    description: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    test_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert expense to dictionary."""
        return {
            "amount": round(self.amount, 4),
            "category": self.category.value,
            "description": self.description,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "test_id": self.test_id
        }


@dataclass
class CostAlert:
    """Cost alert notification.

    Attributes:
        level: Alert level
        message: Alert message
        current_spend: Current spending amount
        budget_limit: Budget limit
        percentage_used: Percentage of budget used
        timestamp: When alert was triggered
        recommendations: List of recommendations
    """
    level: AlertLevel
    message: str
    current_spend: float
    budget_limit: float
    percentage_used: float
    timestamp: datetime = field(default_factory=datetime.now)
    recommendations: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert alert to dictionary."""
        return {
            "level": self.level.value,
            "message": self.message,
            "current_spend": round(self.current_spend, 2),
            "budget_limit": round(self.budget_limit, 2),
            "percentage_used": round(self.percentage_used, 2),
            "timestamp": self.timestamp.isoformat(),
            "recommendations": self.recommendations
        }


@dataclass
class OptimizationRecommendation:
    """Cost optimization recommendation.

    Attributes:
        title: Recommendation title
        description: Detailed description
        category: Related cost category
        potential_savings: Estimated savings amount
        priority: Priority level (1-5, 5 being highest)
        implementation_effort: Effort level (low, medium, high)
        actions: List of action items
    """
    title: str
    description: str
    category: CostCategory
    potential_savings: float
    priority: int = 3
    implementation_effort: str = "medium"
    actions: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert recommendation to dictionary."""
        return {
            "title": self.title,
            "description": self.description,
            "category": self.category.value,
            "potential_savings": round(self.potential_savings, 2),
            "priority": self.priority,
            "implementation_effort": self.implementation_effort,
            "actions": self.actions
        }


class CostOptimizer:
    """Cost optimizer and budget manager.

    This class tracks all expenses, manages budgets, calculates ROI,
    and provides optimization recommendations.
    """

    def __init__(self, config: Optional[CostConfig] = None):
        """Initialize cost optimizer.

        Args:
            config: Cost configuration
        """
        self.config = config or CostConfig()
        self.expenses: List[Expense] = []
        self.alerts: List[CostAlert] = []
        self.test_results: Dict[str, Dict[str, Any]] = {}
        self.daily_budgets: Dict[str, float] = {}  # date -> spent
        self.weekly_budgets: Dict[str, float] = {}  # week -> spent
        self.monthly_budgets: Dict[str, float] = {}  # month -> spent

        logger.info(f"Initialized CostOptimizer with daily budget: {self.config.budget_daily} {self.config.currency}")

    def calculate_test_cost(
        self,
        test_data: Dict[str, Any],
        include_infrastructure: bool = True
    ) -> float:
        """Calculate the cost of a single test.

        Args:
            test_data: Test execution data containing resource usage
            include_infrastructure: Whether to include infrastructure costs

        Returns:
            Total test cost
        """
        cost = self.config.cost_per_test

        # Proxy costs
        proxy_requests = test_data.get('proxy_requests', 0)
        cost += proxy_requests * self.config.cost_per_proxy

        # Browser costs (based on execution time)
        browser_time_minutes = test_data.get('browser_time_minutes', 0)
        cost += (browser_time_minutes / 60) * self.config.cost_per_browser

        # API costs
        captcha_solves = test_data.get('captcha_solves', 0)
        cost += captcha_solves * self.config.cost_per_captcha

        sms_verifications = test_data.get('sms_verifications', 0)
        cost += sms_verifications * self.config.cost_per_sms

        email_verifications = test_data.get('email_verifications', 0)
        cost += email_verifications * self.config.cost_per_email

        # Storage costs (based on data stored)
        if include_infrastructure:
            storage_gb = test_data.get('storage_gb', 0)
            cost += storage_gb * (self.config.cost_per_gb_storage / 30 / 24)  # Per hour

            bandwidth_gb = test_data.get('bandwidth_gb', 0)
            cost += bandwidth_gb * self.config.cost_per_gb_bandwidth

        logger.debug(f"Calculated test cost: {cost:.4f} {self.config.currency}")
        return cost

    def track_expense(
        self,
        amount: float,
        category: CostCategory,
        description: str,
        test_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Expense:
        """Track a new expense.

        Args:
            amount: Expense amount
            category: Cost category
            description: Expense description
            test_id: Associated test ID
            metadata: Additional metadata

        Returns:
            Created Expense object
        """
        expense = Expense(
            amount=amount,
            category=category,
            description=description,
            test_id=test_id,
            metadata=metadata or {}
        )

        self.expenses.append(expense)

        # Update budget trackers
        date_key = expense.timestamp.strftime('%Y-%m-%d')
        week_key = expense.timestamp.strftime('%Y-W%W')
        month_key = expense.timestamp.strftime('%Y-%m')

        self.daily_budgets[date_key] = self.daily_budgets.get(date_key, 0) + amount
        self.weekly_budgets[week_key] = self.weekly_budgets.get(week_key, 0) + amount
        self.monthly_budgets[month_key] = self.monthly_budgets.get(month_key, 0) + amount

        logger.debug(f"Tracked expense: {amount:.4f} {self.config.currency} ({category.value})")

        # Check budget and generate alerts if needed
        self._check_budget()

        return expense

    def track_test_result(
        self,
        test_id: str,
        success: bool,
        revenue: float = 0.0,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Track test result for ROI calculation.

        Args:
            test_id: Test identifier
            success: Whether test was successful
            revenue: Revenue generated from test (if any)
            metadata: Additional metadata
        """
        self.test_results[test_id] = {
            'success': success,
            'revenue': revenue,
            'timestamp': datetime.now(),
            'metadata': metadata or {}
        }

        logger.debug(f"Tracked test result: {test_id} (success={success}, revenue={revenue})")

    def get_roi(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> float:
        """Calculate return on investment.

        Args:
            start_date: Start of period (None for all time)
            end_date: End of period (None for now)

        Returns:
            ROI percentage
        """
        if not self.config.track_roi:
            return 0.0

        # Filter expenses and results by date range
        expenses = self._filter_expenses_by_date(start_date, end_date)
        total_cost = sum(e.amount for e in expenses)

        if total_cost == 0:
            return 0.0

        # Calculate total revenue
        total_revenue = 0.0
        for test_id, result in self.test_results.items():
            result_time = result['timestamp']
            if start_date and result_time < start_date:
                continue
            if end_date and result_time > end_date:
                continue
            total_revenue += result.get('revenue', 0.0)

        # ROI = ((Revenue - Cost) / Cost) * 100
        roi = ((total_revenue - total_cost) / total_cost) * 100

        logger.info(f"ROI: {roi:.2f}% (Revenue: {total_revenue:.2f}, Cost: {total_cost:.2f})")
        return roi

    def get_metrics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> CostMetrics:
        """Get cost metrics for a period.

        Args:
            start_date: Start of period
            end_date: End of period

        Returns:
            CostMetrics object
        """
        expenses = self._filter_expenses_by_date(start_date, end_date)

        # Calculate totals
        total_spent = sum(e.amount for e in expenses)

        # Get test counts
        test_ids = set(e.test_id for e in expenses if e.test_id)
        tests_run = len(test_ids)

        # Calculate costs per test
        cost_per_test = total_spent / tests_run if tests_run > 0 else 0.0

        # Calculate cost per successful test
        successful_tests = sum(1 for tid in test_ids if self.test_results.get(tid, {}).get('success', False))
        cost_per_successful = total_spent / successful_tests if successful_tests > 0 else 0.0

        # Breakdown by category
        cost_by_category = defaultdict(float)
        for expense in expenses:
            cost_by_category[expense.category.value] += expense.amount

        # Calculate ROI
        roi = self.get_roi(start_date, end_date)

        # Calculate efficiency score
        efficiency_score = self._calculate_efficiency_score(expenses, test_ids)

        metrics = CostMetrics(
            total_spent=total_spent,
            tests_run=tests_run,
            cost_per_test=cost_per_test,
            cost_per_successful_test=cost_per_successful,
            cost_by_category=dict(cost_by_category),
            period_start=start_date or (expenses[0].timestamp if expenses else datetime.now()),
            period_end=end_date or datetime.now(),
            roi=roi,
            efficiency_score=efficiency_score
        )

        return metrics

    def check_budget(
        self,
        period: BudgetPeriod = BudgetPeriod.DAILY
    ) -> Tuple[float, float, bool]:
        """Check budget status for a period.

        Args:
            period: Budget period to check

        Returns:
            Tuple of (spent, limit, over_budget)
        """
        now = datetime.now()

        if period == BudgetPeriod.DAILY:
            date_key = now.strftime('%Y-%m-%d')
            spent = self.daily_budgets.get(date_key, 0)
            limit = self.config.budget_daily
        elif period == BudgetPeriod.WEEKLY:
            week_key = now.strftime('%Y-W%W')
            spent = self.weekly_budgets.get(week_key, 0)
            limit = self.config.budget_weekly
        elif period == BudgetPeriod.MONTHLY:
            month_key = now.strftime('%Y-%m')
            spent = self.monthly_budgets.get(month_key, 0)
            limit = self.config.budget_monthly
        else:
            return (0.0, 0.0, False)

        over_budget = spent >= limit

        logger.debug(f"{period.value} budget: {spent:.2f}/{limit:.2f} {self.config.currency}")
        return (spent, limit, over_budget)

    def _check_budget(self) -> None:
        """Check budgets and generate alerts if needed."""
        for period in [BudgetPeriod.DAILY, BudgetPeriod.WEEKLY, BudgetPeriod.MONTHLY]:
            spent, limit, over_budget = self.check_budget(period)

            if limit == 0:
                continue

            percentage_used = (spent / limit) * 100

            # Critical alert
            if percentage_used >= self.config.alert_threshold_critical * 100:
                self._create_alert(
                    AlertLevel.CRITICAL,
                    f"{period.value.capitalize()} budget {percentage_used:.1f}% used",
                    spent,
                    limit,
                    percentage_used
                )
            # Warning alert
            elif percentage_used >= self.config.alert_threshold_warning * 100:
                self._create_alert(
                    AlertLevel.WARNING,
                    f"{period.value.capitalize()} budget {percentage_used:.1f}% used",
                    spent,
                    limit,
                    percentage_used
                )

    def _create_alert(
        self,
        level: AlertLevel,
        message: str,
        current_spend: float,
        budget_limit: float,
        percentage_used: float
    ) -> None:
        """Create a cost alert.

        Args:
            level: Alert level
            message: Alert message
            current_spend: Current spending
            budget_limit: Budget limit
            percentage_used: Percentage used
        """
        recommendations = self._get_alert_recommendations(level, percentage_used)

        alert = CostAlert(
            level=level,
            message=message,
            current_spend=current_spend,
            budget_limit=budget_limit,
            percentage_used=percentage_used,
            recommendations=recommendations
        )

        self.alerts.append(alert)
        logger.warning(f"Cost alert [{level.value}]: {message}")

    def _get_alert_recommendations(self, level: AlertLevel, percentage: float) -> List[str]:
        """Get recommendations for an alert.

        Args:
            level: Alert level
            percentage: Percentage used

        Returns:
            List of recommendations
        """
        recommendations = []

        if level == AlertLevel.CRITICAL:
            recommendations.extend([
                "Consider pausing non-essential tests",
                "Review and disable high-cost features",
                "Switch to lower-cost proxy providers",
                "Implement stricter rate limiting"
            ])
        elif level == AlertLevel.WARNING:
            recommendations.extend([
                "Monitor spending closely",
                "Review test efficiency",
                "Optimize proxy usage",
                "Consider reducing test frequency"
            ])

        return recommendations

    def get_optimization_recommendations(
        self,
        min_savings: float = 5.0
    ) -> List[OptimizationRecommendation]:
        """Get cost optimization recommendations.

        Args:
            min_savings: Minimum potential savings to include

        Returns:
            List of OptimizationRecommendation objects
        """
        recommendations = []

        # Get current metrics
        metrics = self.get_metrics()

        # Analyze proxy costs
        proxy_cost = metrics.cost_by_category.get(CostCategory.PROXY.value, 0)
        if proxy_cost > 0:
            proxy_savings = self._analyze_proxy_costs(proxy_cost)
            if proxy_savings >= min_savings:
                recommendations.append(OptimizationRecommendation(
                    title="Optimize Proxy Usage",
                    description=f"Proxy costs are {proxy_cost:.2f} {self.config.currency}. Implementing proxy pooling and reuse could reduce costs.",
                    category=CostCategory.PROXY,
                    potential_savings=proxy_savings,
                    priority=5,
                    implementation_effort="low",
                    actions=[
                        "Implement proxy connection pooling",
                        "Reuse proxy sessions when possible",
                        "Switch to residential proxies for critical tests only",
                        "Negotiate better rates with proxy providers"
                    ]
                ))

        # Analyze browser costs
        browser_cost = metrics.cost_by_category.get(CostCategory.BROWSER.value, 0)
        if browser_cost > 0:
            browser_savings = self._analyze_browser_costs(browser_cost)
            if browser_savings >= min_savings:
                recommendations.append(OptimizationRecommendation(
                    title="Optimize Browser Usage",
                    description=f"Browser costs are {browser_cost:.2f} {self.config.currency}. Reducing browser instance lifetime could save costs.",
                    category=CostCategory.BROWSER,
                    potential_savings=browser_savings,
                    priority=4,
                    implementation_effort="medium",
                    actions=[
                        "Implement browser instance pooling",
                        "Reduce page load timeouts",
                        "Use headless mode when screenshots not needed",
                        "Batch multiple tests per browser instance"
                    ]
                ))

        # Analyze CAPTCHA costs
        captcha_cost = metrics.cost_by_category.get(CostCategory.API_CAPTCHA.value, 0)
        if captcha_cost > 0:
            captcha_savings = self._analyze_captcha_costs(captcha_cost)
            if captcha_savings >= min_savings:
                recommendations.append(OptimizationRecommendation(
                    title="Reduce CAPTCHA Costs",
                    description=f"CAPTCHA solving costs are {captcha_cost:.2f} {self.config.currency}. Better detection could reduce unnecessary solves.",
                    category=CostCategory.API_CAPTCHA,
                    potential_savings=captcha_savings,
                    priority=3,
                    implementation_effort="high",
                    actions=[
                        "Implement CAPTCHA detection before solving",
                        "Use cheaper CAPTCHA solving services",
                        "Improve stealth to reduce CAPTCHA frequency",
                        "Cache CAPTCHA solutions when applicable"
                    ]
                ))

        # Analyze test efficiency
        if metrics.cost_per_test > self.config.cost_per_test * 1.5:
            efficiency_savings = (metrics.cost_per_test - self.config.cost_per_test) * metrics.tests_run
            if efficiency_savings >= min_savings:
                recommendations.append(OptimizationRecommendation(
                    title="Improve Test Efficiency",
                    description=f"Average cost per test ({metrics.cost_per_test:.4f}) is higher than expected. Optimizing test execution could reduce costs.",
                    category=CostCategory.OTHER,
                    potential_savings=efficiency_savings,
                    priority=4,
                    implementation_effort="medium",
                    actions=[
                        "Implement result caching",
                        "Use faster test strategies",
                        "Optimize test selection logic",
                        "Reduce redundant tests"
                    ]
                ))

        # Sort by priority and potential savings
        recommendations.sort(key=lambda r: (r.priority, r.potential_savings), reverse=True)

        logger.info(f"Generated {len(recommendations)} optimization recommendations")
        return recommendations

    def _analyze_proxy_costs(self, current_cost: float) -> float:
        """Analyze proxy costs and estimate savings.

        Args:
            current_cost: Current proxy costs

        Returns:
            Estimated savings
        """
        # Estimate 20-30% savings through optimization
        return current_cost * 0.25

    def _analyze_browser_costs(self, current_cost: float) -> float:
        """Analyze browser costs and estimate savings.

        Args:
            current_cost: Current browser costs

        Returns:
            Estimated savings
        """
        # Estimate 15-25% savings through optimization
        return current_cost * 0.20

    def _analyze_captcha_costs(self, current_cost: float) -> float:
        """Analyze CAPTCHA costs and estimate savings.

        Args:
            current_cost: Current CAPTCHA costs

        Returns:
            Estimated savings
        """
        # Estimate 30-40% savings through better detection
        return current_cost * 0.35

    def _calculate_efficiency_score(
        self,
        expenses: List[Expense],
        test_ids: Set[str]
    ) -> float:
        """Calculate cost efficiency score.

        Args:
            expenses: List of expenses
            test_ids: Set of test IDs

        Returns:
            Efficiency score (0-100)
        """
        if not expenses or not test_ids:
            return 100.0

        total_cost = sum(e.amount for e in expenses)
        avg_cost = total_cost / len(test_ids)

        # Score based on cost per test vs target
        target_cost = self.config.cost_per_test
        if avg_cost <= target_cost:
            return 100.0
        elif avg_cost <= target_cost * 2:
            return 100 - ((avg_cost - target_cost) / target_cost * 50)
        else:
            return max(0, 50 - ((avg_cost - target_cost * 2) / target_cost * 25))

    def _filter_expenses_by_date(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Expense]:
        """Filter expenses by date range.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Filtered list of expenses
        """
        filtered = self.expenses

        if start_date:
            filtered = [e for e in filtered if e.timestamp >= start_date]

        if end_date:
            filtered = [e for e in filtered if e.timestamp <= end_date]

        return filtered

    def forecast_costs(
        self,
        days_ahead: int = 30,
        expected_tests_per_day: Optional[int] = None
    ) -> Dict[str, Any]:
        """Forecast future costs.

        Args:
            days_ahead: Number of days to forecast
            expected_tests_per_day: Expected tests per day (None to use historical average)

        Returns:
            Forecast data
        """
        # Calculate historical average if not provided
        if expected_tests_per_day is None:
            # Get last 7 days of data
            week_ago = datetime.now() - timedelta(days=7)
            recent_metrics = self.get_metrics(start_date=week_ago)
            expected_tests_per_day = recent_metrics.tests_run / 7

        # Get current average cost per test
        metrics = self.get_metrics()
        avg_cost_per_test = metrics.cost_per_test if metrics.cost_per_test > 0 else self.config.cost_per_test

        # Forecast
        daily_forecast = expected_tests_per_day * avg_cost_per_test
        total_forecast = daily_forecast * days_ahead

        forecast = {
            "days_ahead": days_ahead,
            "expected_tests_per_day": round(expected_tests_per_day, 2),
            "avg_cost_per_test": round(avg_cost_per_test, 4),
            "daily_forecast": round(daily_forecast, 2),
            "total_forecast": round(total_forecast, 2),
            "monthly_forecast": round(daily_forecast * 30, 2),
            "currency": self.config.currency
        }

        logger.info(f"Cost forecast: {total_forecast:.2f} {self.config.currency} over {days_ahead} days")
        return forecast

    def export_report(self, filepath: str, format: str = 'json') -> None:
        """Export cost report to file.

        Args:
            filepath: Path to export file
            format: Export format (json, csv)
        """
        metrics = self.get_metrics()
        recommendations = self.get_optimization_recommendations()
        forecast = self.forecast_costs()

        report = {
            "generated_at": datetime.now().isoformat(),
            "currency": self.config.currency,
            "metrics": metrics.to_dict(),
            "budget_status": {
                "daily": {
                    "spent": self.check_budget(BudgetPeriod.DAILY)[0],
                    "limit": self.check_budget(BudgetPeriod.DAILY)[1],
                    "percentage": (self.check_budget(BudgetPeriod.DAILY)[0] / self.check_budget(BudgetPeriod.DAILY)[1] * 100) if self.check_budget(BudgetPeriod.DAILY)[1] > 0 else 0
                },
                "weekly": {
                    "spent": self.check_budget(BudgetPeriod.WEEKLY)[0],
                    "limit": self.check_budget(BudgetPeriod.WEEKLY)[1],
                    "percentage": (self.check_budget(BudgetPeriod.WEEKLY)[0] / self.check_budget(BudgetPeriod.WEEKLY)[1] * 100) if self.check_budget(BudgetPeriod.WEEKLY)[1] > 0 else 0
                },
                "monthly": {
                    "spent": self.check_budget(BudgetPeriod.MONTHLY)[0],
                    "limit": self.check_budget(BudgetPeriod.MONTHLY)[1],
                    "percentage": (self.check_budget(BudgetPeriod.MONTHLY)[0] / self.check_budget(BudgetPeriod.MONTHLY)[1] * 100) if self.check_budget(BudgetPeriod.MONTHLY)[1] > 0 else 0
                }
            },
            "recommendations": [r.to_dict() for r in recommendations],
            "forecast": forecast,
            "recent_alerts": [a.to_dict() for a in self.alerts[-10:]]
        }

        if format == 'json':
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2)

        logger.info(f"Exported cost report to: {filepath}")

    def reset_period_budgets(self, period: BudgetPeriod) -> None:
        """Reset budget tracking for a period.

        Args:
            period: Period to reset
        """
        if period == BudgetPeriod.DAILY:
            self.daily_budgets.clear()
        elif period == BudgetPeriod.WEEKLY:
            self.weekly_budgets.clear()
        elif period == BudgetPeriod.MONTHLY:
            self.monthly_budgets.clear()

        logger.info(f"Reset {period.value} budget tracking")
