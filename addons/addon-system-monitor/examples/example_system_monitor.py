"""
Example: System Monitor Usage

This example demonstrates how to use the System Monitor addon
for auto-healing, analytics, and cost tracking.
"""

import asyncio
import json
from pathlib import Path
from datetime import datetime, timedelta
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from healing import AutoHealing, HealthStatus
from analytics import AdvancedAnalytics, AnalyticsConfig
from cost_tracker import CostOptimizer, CostConfig, CostCategory


async def example_auto_healing():
    """Demonstrate auto-healing features."""
    print("=== Auto-Healing Examples ===\n")

    # Configure
    config = {
        "auto_healing": {
            "enabled": True,
            "check_interval": 30,
            "disk_space_min_gb": 5,
            "memory_max_percent": 85
        }
    }

    # Create auto-healing system
    healing = AutoHealing(config, data_dir=Path("data"))

    # Example 1: Manual health check
    print("1. Running manual health check...")
    health_checks = await healing.monitor_health()
    for check in health_checks:
        print(f"   {check.component}: {check.status.value} - {check.message}")
    print()

    # Example 2: Get health report
    print("2. Getting health report...")
    report = healing.get_health_report()
    print(f"   Overall status: {report['overall_status']}")
    print(f"   Components checked: {len(report['components'])}")
    print(f"   Recent issues: {len(report['recent_issues'])}")
    print(f"   Browser restarts: {report['browser_restarts']}")
    print()

    # Example 3: Add alert callback
    print("3. Setting up alert callback...")

    async def alert_handler(status, report):
        print(f"   ALERT: System status is {status.value}")

    healing.add_alert_callback(alert_handler)
    print("   Alert callback registered\n")

    # Example 4: Manual component restart
    print("4. Testing manual component restart...")
    success = await healing.restart_component("browser")
    print(f"   Restart successful: {success}\n")

    # Example 5: Get health history
    print("5. Getting health history (last 24 hours)...")
    history = healing.get_health_history(hours=24)
    print(f"   History entries: {len(history)}\n")

    print("   Note: Start monitoring with await healing.start_monitoring()")
    print("   for continuous health checks and auto-recovery\n")


def example_analytics():
    """Demonstrate analytics features."""
    print("=== Advanced Analytics Examples ===\n")

    # Configure
    config = AnalyticsConfig(
        window_size=24,
        alert_threshold=2.0,
        min_samples=10,
        forecast_periods=24
    )

    # Create analytics engine
    analytics = AdvancedAnalytics(config, data_dir=Path("data"))

    # Sample data
    base_time = datetime.now() - timedelta(hours=48)
    data = []
    for i in range(48):
        timestamp = base_time + timedelta(hours=i)
        data.append({
            "timestamp": timestamp.isoformat(),
            "status": "success" if i % 5 != 0 else "failed",
            "duration_ms": 1500 + (i * 10),
            "site": f"site{i % 3}",
            "card": {"number": f"411111{i:06d}"}
        })

    # Example 1: Detect trends
    print("1. Detecting trends...")
    trend = analytics.detect_trends("success_rate", data)
    print(f"   Trend direction: {trend.trend}")
    print(f"   Slope: {trend.slope:.4f}")
    print(f"   R-squared: {trend.r_squared:.4f}")
    print(f"   Mean: {trend.metadata['mean']:.2f}")
    print(f"   Volatility: {trend.metadata['volatility']:.2f}")
    print()

    # Example 2: Detect anomalies
    print("2. Detecting anomalies...")
    anomalies = analytics.detect_anomalies(data, metric="success_rate")
    print(f"   Anomalies found: {len(anomalies)}")
    for anomaly in anomalies[:3]:
        print(f"   - {anomaly.timestamp.strftime('%Y-%m-%d %H:%M')}: "
              f"value={anomaly.value:.2f}, Z-score={anomaly.z_score:.2f}, "
              f"severity={anomaly.severity}")
    print()

    # Example 3: Forecast
    print("3. Forecasting future values...")
    forecast = analytics.forecast("success_rate", data, periods=24)
    if forecast['status'] == 'success':
        print(f"   Forecast status: {forecast['status']}")
        print(f"   Periods forecasted: {len(forecast['forecast'])}")
        print(f"   Next 3 values: {forecast['forecast'][:3]}")
        print(f"   Confidence level: {forecast['confidence_level']:.0%}")
    print()

    # Example 4: Find patterns
    print("4. Finding patterns...")
    patterns = analytics.find_patterns(data)
    print(f"   Patterns found: {len(patterns)}")
    for pattern in patterns[:3]:
        print(f"   - {pattern.pattern_type}: {pattern.description} "
              f"(confidence: {pattern.confidence:.2f})")
    print()

    # Example 5: Generate heatmap
    print("5. Generating heatmap (site × hour)...")
    heatmap = analytics.generate_heatmap("site_hour", data)
    print(f"   Dimension: {heatmap['dimension']}")
    print(f"   Sites tracked: {len(heatmap['heatmap'])}")
    print()

    # Example 6: Analyze BIN performance
    print("6. Analyzing BIN performance...")
    bin_perf = analytics.analyze_bin_performance(data)
    print(f"   BINs analyzed: {len(bin_perf)}")
    for bin_prefix, stats in list(bin_perf.items())[:2]:
        print(f"   - {bin_prefix}: {stats['total_tests']} tests, "
              f"{stats['success_rate']:.1f}% success, "
              f"{stats['avg_duration']:.0f}ms avg")
    print()

    # Example 7: Generate summary report
    print("7. Generating summary report...")
    report = analytics.generate_summary_report(data)
    print(f"   Overall success rate: {report['overall']['success_rate']:.1f}%")
    print(f"   Average duration: {report['overall']['avg_duration']:.0f}ms")
    print(f"   BINs tracked: {len(report['bin_performance'])}")
    print(f"   Sites tracked: {len(report['site_performance'])}")
    print()


def example_cost_tracker():
    """Demonstrate cost tracking features."""
    print("=== Cost Tracker Examples ===\n")

    # Configure
    config = CostConfig(
        cost_per_test=0.01,
        cost_per_proxy=0.001,
        cost_per_browser=0.10,
        cost_per_captcha=0.003,
        budget_daily=100.0,
        budget_monthly=2400.0,
        enable_budget_enforcement=True,
        track_roi=True,
        currency="USD"
    )

    # Create cost optimizer
    optimizer = CostOptimizer(config)

    # Example 1: Track expenses
    print("1. Tracking expenses...")
    for i in range(5):
        optimizer.track_expense(
            amount=0.05,
            category=CostCategory.PROXY,
            description=f"Proxy request {i+1}",
            test_id=f"test_{i}"
        )
    print("   5 proxy expenses tracked\n")

    # Example 2: Calculate test cost
    print("2. Calculating test cost...")
    test_cost = optimizer.calculate_test_cost({
        "proxy_requests": 5,
        "browser_time_minutes": 2,
        "captcha_solves": 1,
        "storage_gb": 0.1,
        "bandwidth_gb": 0.05
    })
    print(f"   Test cost: ${test_cost:.4f}\n")

    # Example 3: Track test results for ROI
    print("3. Tracking test results for ROI...")
    for i in range(5):
        optimizer.track_test_result(
            test_id=f"test_{i}",
            success=i % 2 == 0,
            revenue=10.0 if i % 2 == 0 else 0.0
        )
    print("   5 test results tracked\n")

    # Example 4: Get metrics
    print("4. Getting cost metrics...")
    metrics = optimizer.get_metrics()
    print(f"   Total spent: ${metrics.total_spent:.2f}")
    print(f"   Tests run: {metrics.tests_run}")
    print(f"   Cost per test: ${metrics.cost_per_test:.4f}")
    print(f"   Cost per successful test: ${metrics.cost_per_successful_test:.4f}")
    print(f"   ROI: {metrics.roi:.2f}%")
    print(f"   Efficiency score: {metrics.efficiency_score:.1f}/100")
    print()

    # Example 5: Check budget
    print("5. Checking budget status...")
    spent, limit, over_budget = optimizer.check_budget()
    print(f"   Daily budget: ${spent:.2f} / ${limit:.2f}")
    print(f"   Over budget: {over_budget}")
    print(f"   Percentage used: {(spent/limit*100):.1f}%\n")

    # Example 6: Get optimization recommendations
    print("6. Getting optimization recommendations...")
    recommendations = optimizer.get_optimization_recommendations(min_savings=0.01)
    print(f"   Recommendations: {len(recommendations)}")
    for rec in recommendations[:2]:
        print(f"   - [Priority {rec.priority}] {rec.title}")
        print(f"     Potential savings: ${rec.potential_savings:.2f}")
        print(f"     Actions: {len(rec.actions)} action(s)")
    print()

    # Example 7: Forecast costs
    print("7. Forecasting costs (30 days)...")
    forecast = optimizer.forecast_costs(days_ahead=30, expected_tests_per_day=100)
    print(f"   Expected tests/day: {forecast['expected_tests_per_day']}")
    print(f"   Avg cost per test: ${forecast['avg_cost_per_test']:.4f}")
    print(f"   Daily forecast: ${forecast['daily_forecast']:.2f}")
    print(f"   30-day forecast: ${forecast['total_forecast']:.2f}")
    print(f"   Monthly forecast: ${forecast['monthly_forecast']:.2f}")
    print()

    # Example 8: Export report
    print("8. Exporting cost report...")
    optimizer.export_report("cost_report.json")
    print("   Report exported to cost_report.json\n")


async def main():
    """Run all examples."""
    print("=" * 60)
    print("System Monitor Addon - Examples")
    print("=" * 60)
    print()

    await example_auto_healing()
    example_analytics()
    example_cost_tracker()

    print("=" * 60)
    print("All examples completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
