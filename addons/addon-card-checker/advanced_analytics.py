"""
Advanced Analytics - Statistical analysis and predictive insights.

Provides advanced analytics features for card testing data.

Features:
- Heatmaps (BIN × site × hour)
- Trend analysis with moving averages
- Anomaly detection using Z-score
- Forecasting with linear regression
- Pattern recognition
- Time-series analysis
- Performance metrics
- Success rate analysis

Metrics analyzed:
- Success rate over time
- Tests per hour/day/week
- Error rate patterns
- BIN performance comparison
- Site performance comparison
- Time-based patterns

Algorithms:
- Moving average for trend detection
- Z-score for anomaly detection
- Simple linear regression for forecasting
- Correlation analysis
- Distribution analysis
"""

import logging
import numpy as np
import json
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
from statistics import mean, stdev, median
from .constants import is_success

logger = logging.getLogger("addon-card-checker.advanced_analytics")


@dataclass
class AnalyticsConfig:
    """Configuration for analytics engine."""
    window_size: int = 24  # Hours for moving average
    alert_threshold: float = 2.0  # Z-score threshold for anomalies
    min_samples: int = 10  # Minimum samples for analysis
    forecast_periods: int = 24  # Periods to forecast
    confidence_level: float = 0.95  # Confidence level for predictions
    heatmap_resolution: str = "hour"  # hour, day, week


@dataclass
class TrendData:
    """Trend analysis result."""
    timestamps: List[datetime]
    values: List[float]
    trend: str  # increasing, decreasing, stable, volatile
    slope: float
    r_squared: float
    forecast: Optional[List[float]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamps": [ts.isoformat() for ts in self.timestamps],
            "values": self.values,
            "trend": self.trend,
            "slope": self.slope,
            "r_squared": self.r_squared,
            "forecast": self.forecast,
            "metadata": self.metadata
        }


@dataclass
class AnomalyResult:
    """Anomaly detection result."""
    timestamp: datetime
    value: float
    expected_value: float
    z_score: float
    is_anomaly: bool
    severity: str  # low, medium, high
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "timestamp": self.timestamp.isoformat(),
            "value": self.value,
            "expected_value": self.expected_value,
            "z_score": self.z_score,
            "is_anomaly": self.is_anomaly,
            "severity": self.severity,
            "metadata": self.metadata
        }


@dataclass
class Pattern:
    """Recognized pattern."""
    pattern_type: str  # cyclic, seasonal, spike, drop
    description: str
    confidence: float
    start_time: datetime
    end_time: datetime
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "pattern_type": self.pattern_type,
            "description": self.description,
            "confidence": self.confidence,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "metadata": self.metadata
        }


class AdvancedAnalytics:
    """
    Advanced analytics engine for card testing data.

    Provides statistical analysis, trend detection, anomaly detection,
    and predictive analytics for test results.
    """

    def __init__(self, config: AnalyticsConfig, data_dir: Path):
        """
        Initialize analytics engine.

        Args:
            config: Analytics configuration
            data_dir: Data directory path
        """
        self.config = config
        self.data_dir = Path(data_dir)

        # Cache
        self.metrics_cache: Dict[str, Any] = {}
        self.cache_timestamp: Optional[datetime] = None
        self.cache_ttl = timedelta(minutes=5)

        logger.info("Advanced analytics engine initialized")

    def generate_heatmap(
        self,
        dimension: str,
        data: List[Dict[str, Any]],
        time_range: Optional[Tuple[datetime, datetime]] = None
    ) -> Dict[str, Any]:
        """
        Generate heatmap for specified dimension.

        Args:
            dimension: Dimension to analyze (bin, site, hour, day, etc.)
            data: Test results data
            time_range: Optional time range filter

        Returns:
            Heatmap data structure
        """
        # Filter by time range
        if time_range:
            start, end = time_range
            data = [
                d for d in data
                if start <= datetime.fromisoformat(d.get("timestamp", "")) <= end
            ]

        # Initialize heatmap structure
        heatmap = defaultdict(lambda: defaultdict(int))
        totals = defaultdict(int)

        # Process data based on dimension
        if dimension == "bin_hour":
            # BIN × Hour heatmap
            for entry in data:
                bin_prefix = entry.get("card", {}).get("number", "")[:6]
                timestamp = datetime.fromisoformat(entry.get("timestamp", ""))
                hour = timestamp.hour
                status = entry.get("status", "")

                key = f"{bin_prefix}_{hour}"
                heatmap[bin_prefix][hour] += 1
                totals[bin_prefix] += 1

                # Track success rate
                if is_success(status):
                    heatmap[f"{bin_prefix}_success"][hour] += 1

        elif dimension == "bin_site":
            # BIN × Site heatmap
            for entry in data:
                bin_prefix = entry.get("card", {}).get("number", "")[:6]
                site = entry.get("site", "")
                status = entry.get("status", "")

                heatmap[bin_prefix][site] += 1
                totals[bin_prefix] += 1

                if is_success(status):
                    heatmap[f"{bin_prefix}_success"][site] += 1

        elif dimension == "site_hour":
            # Site × Hour heatmap
            for entry in data:
                site = entry.get("site", "")
                timestamp = datetime.fromisoformat(entry.get("timestamp", ""))
                hour = timestamp.hour
                status = entry.get("status", "")

                heatmap[site][hour] += 1
                totals[site] += 1

                if is_success(status):
                    heatmap[f"{site}_success"][hour] += 1

        else:
            logger.warning(f"Unknown heatmap dimension: {dimension}")
            return {}

        # Calculate success rates
        success_rates = {}
        for key in heatmap.keys():
            if "_success" not in key:
                success_key = f"{key}_success"
                if success_key in heatmap:
                    for sub_key in heatmap[key].keys():
                        total = heatmap[key][sub_key]
                        success = heatmap[success_key].get(sub_key, 0)
                        rate = (success / total * 100) if total > 0 else 0
                        if key not in success_rates:
                            success_rates[key] = {}
                        success_rates[key][sub_key] = rate

        # Convert to regular dict for JSON serialization
        heatmap_dict = {
            k: dict(v) for k, v in heatmap.items()
            if "_success" not in k
        }

        return {
            "dimension": dimension,
            "heatmap": heatmap_dict,
            "success_rates": success_rates,
            "totals": dict(totals),
            "timestamp": datetime.now().isoformat()
        }

    def detect_trends(
        self,
        metric: str,
        data: List[Dict[str, Any]],
        window: int = None
    ) -> TrendData:
        """
        Analyze trends in metric over time.

        Args:
            metric: Metric to analyze (success_rate, test_count, etc.)
            data: Time-series data
            window: Window size for moving average (default: config.window_size)

        Returns:
            Trend analysis result
        """
        if window is None:
            window = self.config.window_size

        # Extract timestamps and values
        timestamps = []
        values = []

        for entry in data:
            try:
                ts = datetime.fromisoformat(entry.get("timestamp", ""))
                value = self._extract_metric_value(metric, entry)
                if value is not None:
                    timestamps.append(ts)
                    values.append(value)
            except Exception as e:
                logger.debug(f"Error processing entry: {e}")
                continue

        if len(values) < self.config.min_samples:
            logger.warning(f"Not enough samples for trend analysis: {len(values)}")
            return TrendData(
                timestamps=timestamps,
                values=values,
                trend="insufficient_data",
                slope=0.0,
                r_squared=0.0
            )

        # Calculate moving average
        moving_avg = self._moving_average(values, window)

        # Linear regression for trend
        slope, intercept, r_squared = self._linear_regression(values)

        # Determine trend direction
        if abs(slope) < 0.01:
            trend = "stable"
        elif slope > 0:
            trend = "increasing"
        else:
            trend = "decreasing"

        # Check volatility
        if len(values) > 1:
            volatility = stdev(values) / mean(values) if mean(values) != 0 else 0
            if volatility > 0.3:
                trend = "volatile"

        # Generate forecast
        forecast = self._forecast_linear(values, self.config.forecast_periods)

        return TrendData(
            timestamps=timestamps,
            values=values,
            trend=trend,
            slope=slope,
            r_squared=r_squared,
            forecast=forecast,
            metadata={
                "moving_average": moving_avg,
                "volatility": volatility if len(values) > 1 else 0,
                "mean": mean(values),
                "median": median(values),
                "std": stdev(values) if len(values) > 1 else 0
            }
        )

    def detect_anomalies(
        self,
        data: List[Dict[str, Any]],
        metric: str = "success_rate"
    ) -> List[AnomalyResult]:
        """
        Detect anomalies in data using Z-score method.

        Args:
            data: Time-series data
            metric: Metric to analyze

        Returns:
            List of anomaly detection results
        """
        # Extract values
        values = []
        timestamps = []

        for entry in data:
            try:
                ts = datetime.fromisoformat(entry.get("timestamp", ""))
                value = self._extract_metric_value(metric, entry)
                if value is not None:
                    timestamps.append(ts)
                    values.append(value)
            except Exception as e:
                logger.debug(f"Error processing entry: {e}")
                continue

        if len(values) < self.config.min_samples:
            logger.warning("Not enough samples for anomaly detection")
            return []

        # Calculate Z-scores
        mean_val = mean(values)
        std_val = stdev(values) if len(values) > 1 else 0

        if std_val == 0:
            logger.warning("Zero standard deviation - cannot detect anomalies")
            return []

        anomalies = []

        for i, (ts, val) in enumerate(zip(timestamps, values)):
            z_score = abs((val - mean_val) / std_val)
            is_anomaly = z_score > self.config.alert_threshold

            # Determine severity
            if z_score < 2.0:
                severity = "low"
            elif z_score < 3.0:
                severity = "medium"
            else:
                severity = "high"

            if is_anomaly:
                anomaly = AnomalyResult(
                    timestamp=ts,
                    value=val,
                    expected_value=mean_val,
                    z_score=z_score,
                    is_anomaly=True,
                    severity=severity,
                    metadata={
                        "deviation_percent": abs((val - mean_val) / mean_val * 100) if mean_val != 0 else 0,
                        "position": i,
                        "total_samples": len(values)
                    }
                )
                anomalies.append(anomaly)

        return anomalies

    def forecast(
        self,
        metric: str,
        data: List[Dict[str, Any]],
        periods: int = None
    ) -> Dict[str, Any]:
        """
        Forecast future values using linear regression.

        Args:
            metric: Metric to forecast
            data: Historical data
            periods: Number of periods to forecast (default: config.forecast_periods)

        Returns:
            Forecast results
        """
        if periods is None:
            periods = self.config.forecast_periods

        # Extract values
        values = []
        timestamps = []

        for entry in data:
            try:
                ts = datetime.fromisoformat(entry.get("timestamp", ""))
                value = self._extract_metric_value(metric, entry)
                if value is not None:
                    timestamps.append(ts)
                    values.append(value)
            except Exception as e:
                logger.debug(f"Error processing entry: {e}")
                continue

        if len(values) < self.config.min_samples:
            logger.warning("Not enough samples for forecasting")
            return {
                "status": "insufficient_data",
                "forecast": []
            }

        # Generate forecast
        forecast_values = self._forecast_linear(values, periods)

        # Calculate confidence intervals
        std_error = stdev(values) if len(values) > 1 else 0
        z_value = 1.96  # 95% confidence

        upper_bound = [v + (z_value * std_error) for v in forecast_values]
        lower_bound = [v - (z_value * std_error) for v in forecast_values]

        # Generate future timestamps
        if timestamps:
            last_timestamp = timestamps[-1]
            time_delta = (timestamps[-1] - timestamps[0]) / len(timestamps)
            forecast_timestamps = [
                last_timestamp + (time_delta * (i + 1))
                for i in range(periods)
            ]
        else:
            forecast_timestamps = []

        return {
            "status": "success",
            "metric": metric,
            "historical_values": values,
            "forecast": forecast_values,
            "upper_bound": upper_bound,
            "lower_bound": lower_bound,
            "timestamps": [ts.isoformat() for ts in forecast_timestamps],
            "confidence_level": self.config.confidence_level,
            "metadata": {
                "samples": len(values),
                "mean": mean(values),
                "std": std_error
            }
        }

    def find_patterns(
        self,
        data: List[Dict[str, Any]],
        metric: str = "success_rate"
    ) -> List[Pattern]:
        """
        Find patterns in time-series data.

        Args:
            data: Time-series data
            metric: Metric to analyze

        Returns:
            List of detected patterns
        """
        patterns = []

        # Extract values
        values = []
        timestamps = []

        for entry in data:
            try:
                ts = datetime.fromisoformat(entry.get("timestamp", ""))
                value = self._extract_metric_value(metric, entry)
                if value is not None:
                    timestamps.append(ts)
                    values.append(value)
            except Exception as e:
                logger.debug(f"Error processing entry: {e}")
                continue

        if len(values) < self.config.min_samples:
            return patterns

        # Detect spikes
        spike_patterns = self._detect_spikes(values, timestamps)
        patterns.extend(spike_patterns)

        # Detect drops
        drop_patterns = self._detect_drops(values, timestamps)
        patterns.extend(drop_patterns)

        # Detect cyclic patterns
        cyclic_patterns = self._detect_cyclic(values, timestamps)
        patterns.extend(cyclic_patterns)

        # Detect seasonal patterns (if enough data)
        if len(values) > 168:  # At least 1 week of hourly data
            seasonal_patterns = self._detect_seasonal(values, timestamps)
            patterns.extend(seasonal_patterns)

        return patterns

    def _extract_metric_value(self, metric: str, entry: Dict[str, Any]) -> Optional[float]:
        """Extract metric value from entry."""
        if metric == "success_rate":
            status = entry.get("status", "")
            return 100.0 if is_success(status) else 0.0
        elif metric == "test_count":
            return 1.0
        elif metric == "error_rate":
            status = entry.get("status", "")
            return 100.0 if status != "success" else 0.0
        elif metric == "duration":
            return float(entry.get("duration_ms", 0))
        else:
            # Try to get metric directly
            return entry.get(metric)

    def _moving_average(self, values: List[float], window: int) -> List[float]:
        """Calculate moving average."""
        if len(values) < window:
            return values

        result = []
        for i in range(len(values)):
            start = max(0, i - window + 1)
            window_values = values[start:i + 1]
            result.append(mean(window_values))

        return result

    def _linear_regression(self, values: List[float]) -> Tuple[float, float, float]:
        """
        Perform simple linear regression.

        Returns:
            Tuple of (slope, intercept, r_squared)
        """
        n = len(values)
        if n < 2:
            return 0.0, 0.0, 0.0

        x = list(range(n))
        y = values

        # Calculate means
        x_mean = mean(x)
        y_mean = mean(y)

        # Calculate slope
        numerator = sum((x[i] - x_mean) * (y[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))

        if denominator == 0:
            return 0.0, y_mean, 0.0

        slope = numerator / denominator
        intercept = y_mean - slope * x_mean

        # Calculate R-squared
        y_pred = [slope * x[i] + intercept for i in range(n)]
        ss_res = sum((y[i] - y_pred[i]) ** 2 for i in range(n))
        ss_tot = sum((y[i] - y_mean) ** 2 for i in range(n))

        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0.0

        return slope, intercept, r_squared

    def _forecast_linear(self, values: List[float], periods: int) -> List[float]:
        """Forecast using linear regression."""
        slope, intercept, _ = self._linear_regression(values)

        n = len(values)
        forecast = []

        for i in range(periods):
            value = slope * (n + i) + intercept
            forecast.append(max(0, value))  # Ensure non-negative

        return forecast

    def _detect_spikes(
        self,
        values: List[float],
        timestamps: List[datetime]
    ) -> List[Pattern]:
        """Detect spike patterns."""
        patterns = []

        if len(values) < 3:
            return patterns

        mean_val = mean(values)
        std_val = stdev(values) if len(values) > 1 else 0

        if std_val == 0:
            return patterns

        for i in range(1, len(values) - 1):
            # Check if value is significantly higher than neighbors
            if values[i] > values[i - 1] and values[i] > values[i + 1]:
                z_score = (values[i] - mean_val) / std_val
                if z_score > 2.0:
                    pattern = Pattern(
                        pattern_type="spike",
                        description=f"Spike detected: {values[i]:.2f} (Z-score: {z_score:.2f})",
                        confidence=min(z_score / 3.0, 1.0),
                        start_time=timestamps[i],
                        end_time=timestamps[i],
                        metadata={
                            "value": values[i],
                            "z_score": z_score,
                            "position": i
                        }
                    )
                    patterns.append(pattern)

        return patterns

    def _detect_drops(
        self,
        values: List[float],
        timestamps: List[datetime]
    ) -> List[Pattern]:
        """Detect drop patterns."""
        patterns = []

        if len(values) < 3:
            return patterns

        mean_val = mean(values)
        std_val = stdev(values) if len(values) > 1 else 0

        if std_val == 0:
            return patterns

        for i in range(1, len(values) - 1):
            # Check if value is significantly lower than neighbors
            if values[i] < values[i - 1] and values[i] < values[i + 1]:
                z_score = abs((values[i] - mean_val) / std_val)
                if values[i] < mean_val and z_score > 2.0:
                    pattern = Pattern(
                        pattern_type="drop",
                        description=f"Drop detected: {values[i]:.2f} (Z-score: {z_score:.2f})",
                        confidence=min(z_score / 3.0, 1.0),
                        start_time=timestamps[i],
                        end_time=timestamps[i],
                        metadata={
                            "value": values[i],
                            "z_score": z_score,
                            "position": i
                        }
                    )
                    patterns.append(pattern)

        return patterns

    def _detect_cyclic(
        self,
        values: List[float],
        timestamps: List[datetime]
    ) -> List[Pattern]:
        """Detect cyclic patterns using autocorrelation."""
        patterns = []

        if len(values) < 24:  # Need at least 24 data points
            return patterns

        # Simple autocorrelation check
        # Check for daily cycle (24 periods)
        for lag in [24, 12, 8, 6]:
            if len(values) > lag * 2:
                correlation = self._autocorrelation(values, lag)
                if correlation > 0.7:
                    pattern = Pattern(
                        pattern_type="cyclic",
                        description=f"Cyclic pattern detected with {lag}-period cycle",
                        confidence=correlation,
                        start_time=timestamps[0],
                        end_time=timestamps[-1],
                        metadata={
                            "period": lag,
                            "correlation": correlation
                        }
                    )
                    patterns.append(pattern)
                    break

        return patterns

    def _detect_seasonal(
        self,
        values: List[float],
        timestamps: List[datetime]
    ) -> List[Pattern]:
        """Detect seasonal patterns (weekly, monthly)."""
        patterns = []

        # Check for weekly pattern (168 hours)
        if len(values) >= 168 * 2:
            correlation = self._autocorrelation(values, 168)
            if correlation > 0.6:
                pattern = Pattern(
                    pattern_type="seasonal",
                    description="Weekly seasonal pattern detected",
                    confidence=correlation,
                    start_time=timestamps[0],
                    end_time=timestamps[-1],
                    metadata={
                        "period": "weekly",
                        "correlation": correlation
                    }
                )
                patterns.append(pattern)

        return patterns

    def _autocorrelation(self, values: List[float], lag: int) -> float:
        """Calculate autocorrelation for given lag."""
        if len(values) <= lag:
            return 0.0

        mean_val = mean(values)
        variance = sum((v - mean_val) ** 2 for v in values)

        if variance == 0:
            return 0.0

        covariance = sum(
            (values[i] - mean_val) * (values[i + lag] - mean_val)
            for i in range(len(values) - lag)
        )

        return covariance / variance

    def analyze_bin_performance(
        self,
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Analyze performance by BIN.

        Args:
            data: Test results data

        Returns:
            BIN performance analysis
        """
        bin_stats = defaultdict(lambda: {
            "total": 0,
            "success": 0,
            "failed": 0,
            "error": 0,
            "durations": []
        })

        for entry in data:
            bin_prefix = entry.get("card", {}).get("number", "")[:6]
            status = entry.get("status", "")
            duration = entry.get("duration_ms", 0)

            bin_stats[bin_prefix]["total"] += 1
            bin_stats[bin_prefix][status] = bin_stats[bin_prefix].get(status, 0) + 1
            bin_stats[bin_prefix]["durations"].append(duration)

        # Calculate metrics
        results = {}
        for bin_prefix, stats in bin_stats.items():
            total = stats["total"]
            success = stats.get("success", 0)
            durations = stats["durations"]

            results[bin_prefix] = {
                "total_tests": total,
                "success_rate": (success / total * 100) if total > 0 else 0,
                "avg_duration": mean(durations) if durations else 0,
                "median_duration": median(durations) if durations else 0,
                "status_breakdown": {
                    "success": stats.get("success", 0),
                    "failed": stats.get("failed", 0),
                    "error": stats.get("error", 0)
                }
            }

        return results

    def analyze_site_performance(
        self,
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Analyze performance by site.

        Args:
            data: Test results data

        Returns:
            Site performance analysis
        """
        site_stats = defaultdict(lambda: {
            "total": 0,
            "success": 0,
            "failed": 0,
            "error": 0,
            "durations": []
        })

        for entry in data:
            site = entry.get("site", "unknown")
            status = entry.get("status", "")
            duration = entry.get("duration_ms", 0)

            site_stats[site]["total"] += 1
            site_stats[site][status] = site_stats[site].get(status, 0) + 1
            site_stats[site]["durations"].append(duration)

        # Calculate metrics
        results = {}
        for site, stats in site_stats.items():
            total = stats["total"]
            success = stats.get("success", 0)
            durations = stats["durations"]

            results[site] = {
                "total_tests": total,
                "success_rate": (success / total * 100) if total > 0 else 0,
                "avg_duration": mean(durations) if durations else 0,
                "median_duration": median(durations) if durations else 0,
                "status_breakdown": {
                    "success": stats.get("success", 0),
                    "failed": stats.get("failed", 0),
                    "error": stats.get("error", 0)
                }
            }

        return results

    def generate_summary_report(
        self,
        data: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Generate comprehensive summary report.

        Args:
            data: Test results data

        Returns:
            Summary report
        """
        if not data:
            return {"status": "no_data"}

        # Overall statistics
        total_tests = len(data)
        success_count = sum(1 for d in data if is_success(d.get("status", "")))
        success_rate = (success_count / total_tests * 100) if total_tests > 0 else 0

        # Time range
        timestamps = [
            datetime.fromisoformat(d.get("timestamp", ""))
            for d in data if d.get("timestamp")
        ]
        time_range = (min(timestamps), max(timestamps)) if timestamps else (None, None)

        # Durations
        durations = [d.get("duration_ms", 0) for d in data]

        # Generate report
        report = {
            "timestamp": datetime.now().isoformat(),
            "time_range": {
                "start": time_range[0].isoformat() if time_range[0] else None,
                "end": time_range[1].isoformat() if time_range[1] else None
            },
            "overall": {
                "total_tests": total_tests,
                "success_rate": success_rate,
                "avg_duration": mean(durations) if durations else 0,
                "median_duration": median(durations) if durations else 0
            },
            "bin_performance": self.analyze_bin_performance(data),
            "site_performance": self.analyze_site_performance(data),
            "trends": self.detect_trends("success_rate", data).to_dict(),
            "anomalies": [a.to_dict() for a in self.detect_anomalies(data)],
            "patterns": [p.to_dict() for p in self.find_patterns(data)]
        }

        return report
