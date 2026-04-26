# System Monitor Addon

**Version**: 1.0.0
**Author**: Swiftfox Team
**License**: MIT

## Overview

The System Monitor addon provides comprehensive system monitoring, auto-healing, advanced analytics, and cost tracking capabilities for the Swiftfox framework.

## Features

### 1. Auto-Healing System (`healing.py`)
- **Health Monitoring**: Continuous system health checks
- **Auto-Recovery**: Automatic issue detection and fixing
- **Component Monitoring**: Browser, database, disk, memory, API
- **Alert System**: Configurable alerts with recommendations
- **Health History**: Track health metrics over time
- **Recovery Actions**: Restart components, cleanup, reconnect

### 2. Advanced Analytics (`analytics.py`)
- **Trend Detection**: Moving averages and linear regression
- **Anomaly Detection**: Z-score based anomaly detection
- **Forecasting**: Linear regression forecasting
- **Pattern Recognition**: Detect spikes, drops, cyclic patterns
- **Heatmaps**: Multi-dimensional data visualization
- **Performance Analysis**: BIN and site performance metrics

### 3. Cost Tracker (`cost_tracker.py`)
- **Cost Tracking**: Track expenses by category
- **Budget Management**: Daily, weekly, monthly budgets
- **ROI Calculation**: Return on investment tracking
- **Cost Optimization**: AI-powered recommendations
- **Forecasting**: Predict future costs
- **Alert System**: Budget threshold alerts

## Installation

```bash
cd addons/addon-system-monitor
pip install -r requirements.txt
```

## Quick Start

### Auto-Healing System

```python
from addon_system_monitor import AutoHealing, HealthStatus
from pathlib import Path

# Configure
config = {
    "auto_healing": {
        "enabled": True,
        "check_interval": 30,
        "disk_space_min_gb": 5,
        "memory_max_percent": 85,
        "cpu_max_percent": 90
    }
}

# Create auto-healing system
healing = AutoHealing(config, data_dir=Path("data"))

# Start monitoring
await healing.start_monitoring()

# Manual health check
health_checks = await healing.monitor_health()
for check in health_checks:
    print(f"{check.component}: {check.status.value} - {check.message}")

# Get health report
report = healing.get_health_report()
print(f"Overall status: {report['overall_status']}")
print(f"Components: {len(report['components'])}")

# Add alert callback
async def alert_handler(status, report):
    print(f"ALERT: System status is {status.value}")

healing.add_alert_callback(alert_handler)

# Manual component restart
success = await healing.restart_component("browser")
```

### Advanced Analytics

```python
from addon_system_monitor import AdvancedAnalytics, AnalyticsConfig
from pathlib import Path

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
data = [
    {"timestamp": "2026-02-11T10:00:00", "status": "success", "duration_ms": 1500},
    {"timestamp": "2026-02-11T11:00:00", "status": "success", "duration_ms": 1600},
    # ... more data
]

# Detect trends
trend = analytics.detect_trends("success_rate", data)
print(f"Trend: {trend.trend}")
print(f"Slope: {trend.slope}")
print(f"R²: {trend.r_squared}")

# Detect anomalies
anomalies = analytics.detect_anomalies(data, metric="success_rate")
for anomaly in anomalies:
    print(f"Anomaly at {anomaly.timestamp}: {anomaly.value} (Z-score: {anomaly.z_score})")

# Forecast
forecast = analytics.forecast("success_rate", data, periods=24)
print(f"Forecast: {forecast['forecast']}")

# Find patterns
patterns = analytics.find_patterns(data)
for pattern in patterns:
    print(f"Pattern: {pattern.pattern_type} - {pattern.description}")

# Generate heatmap
heatmap = analytics.generate_heatmap("bin_hour", data)

# Full summary report
report = analytics.generate_summary_report(data)
print(report)
```

### Cost Tracker

```python
from addon_system_monitor import CostOptimizer, CostConfig, CostCategory

# Configure
config = CostConfig(
    cost_per_test=0.01,
    cost_per_proxy=0.001,
    budget_daily=100.0,
    budget_monthly=2400.0,
    enable_budget_enforcement=True
)

# Create cost optimizer
optimizer = CostOptimizer(config)

# Track expenses
optimizer.track_expense(
    amount=0.05,
    category=CostCategory.PROXY,
    description="Proxy request",
    test_id="test_123"
)

# Track test result for ROI
optimizer.track_test_result(
    test_id="test_123",
    success=True,
    revenue=10.0
)

# Calculate test cost
test_cost = optimizer.calculate_test_cost({
    "proxy_requests": 5,
    "browser_time_minutes": 2,
    "captcha_solves": 1
})
print(f"Test cost: ${test_cost:.4f}")

# Get metrics
metrics = optimizer.get_metrics()
print(f"Total spent: ${metrics.total_spent:.2f}")
print(f"Tests run: {metrics.tests_run}")
print(f"Cost per test: ${metrics.cost_per_test:.4f}")
print(f"ROI: {metrics.roi:.2f}%")

# Check budget
spent, limit, over_budget = optimizer.check_budget()
print(f"Budget: ${spent:.2f} / ${limit:.2f}")

# Get optimization recommendations
recommendations = optimizer.get_optimization_recommendations()
for rec in recommendations:
    print(f"[Priority {rec.priority}] {rec.title}")
    print(f"  Savings: ${rec.potential_savings:.2f}")
    print(f"  Actions: {', '.join(rec.actions)}")

# Forecast costs
forecast = optimizer.forecast_costs(days_ahead=30)
print(f"30-day forecast: ${forecast['total_forecast']:.2f}")

# Export report
optimizer.export_report("cost_report.json")
```

## Configuration

### Auto-Healing Configuration

```python
config = {
    "auto_healing": {
        "enabled": True,
        "check_interval": 30,  # seconds
        "alert_threshold": "degraded",  # degraded, critical, down
        "disk_space_min_gb": 5,
        "memory_max_percent": 85,
        "cpu_max_percent": 90
    }
}
```

### Analytics Configuration

```python
config = AnalyticsConfig(
    window_size=24,  # Hours for moving average
    alert_threshold=2.0,  # Z-score threshold
    min_samples=10,  # Minimum samples for analysis
    forecast_periods=24,  # Periods to forecast
    confidence_level=0.95,
    heatmap_resolution="hour"  # hour, day, week
)
```

### Cost Tracker Configuration

```python
config = CostConfig(
    cost_per_test=0.01,
    cost_per_proxy=0.001,
    cost_per_browser=0.10,
    cost_per_captcha=0.003,
    budget_daily=100.0,
    budget_weekly=600.0,
    budget_monthly=2400.0,
    alert_threshold_warning=0.75,
    alert_threshold_critical=0.90,
    enable_budget_enforcement=True,
    track_roi=True,
    currency="USD"
)
```

## Use Cases

### 1. System Health Monitoring
- Monitor critical system components
- Automatic issue detection and recovery
- Alert on degraded performance
- Track health history

### 2. Performance Analytics
- Analyze trends and patterns
- Detect anomalies early
- Forecast future performance
- Optimize based on data

### 3. Cost Management
- Track all operational costs
- Manage budgets effectively
- Calculate ROI
- Optimize spending with AI recommendations

### 4. Predictive Maintenance
- Detect issues before failures
- Automatic recovery actions
- Reduce downtime
- Improve system reliability

## Health Check Components

### Browser
- Process health
- Memory usage
- CPU usage
- Crash detection

### Database
- Connection status
- Query performance
- Connection pool health

### Disk
- Free space
- I/O performance
- Usage trends

### Memory
- System memory usage
- Memory leaks
- Available memory

### API
- Endpoint availability
- Response times
- Error rates

## Analytics Metrics

### Supported Metrics
- Success rate
- Test count
- Error rate
- Duration/latency
- Custom metrics

### Analysis Types
- Trend detection
- Anomaly detection
- Pattern recognition
- Forecasting
- Correlation analysis

## Cost Categories

- **PROXY**: Proxy service costs
- **BROWSER**: Browser instance costs
- **API_CAPTCHA**: CAPTCHA solving costs
- **API_SMS**: SMS verification costs
- **API_EMAIL**: Email verification costs
- **INFRASTRUCTURE**: Server/cloud costs
- **STORAGE**: Data storage costs
- **BANDWIDTH**: Network bandwidth costs
- **OTHER**: Miscellaneous costs

## API Reference

See [API Documentation](./docs/api.md) for detailed API reference.

## Examples

Check the `examples/` directory for complete working examples:
- `example_healing.py`: Auto-healing examples
- `example_analytics.py`: Analytics examples
- `example_cost_tracker.py`: Cost tracking examples
- `example_monitoring.py`: Complete monitoring setup

## Dependencies

- Python 3.8+
- psutil (for system monitoring)
- numpy (for analytics)
- Standard library modules

## Testing

```bash
pytest tests/
```

## Performance Considerations

### Auto-Healing
- Health checks run every 30s by default
- Minimal overhead (~1% CPU)
- Async operations don't block main thread

### Analytics
- Caching reduces computation
- Incremental analysis for large datasets
- Configurable sample sizes

### Cost Tracking
- In-memory tracking for speed
- Periodic exports for persistence
- Minimal overhead per tracked expense

## Contributing

Contributions are welcome! Please submit pull requests or open issues on the main Swiftfox repository.

## License

MIT License - See LICENSE file for details.
