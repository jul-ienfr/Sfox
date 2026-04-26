"""
Import Alert Manager - Detect and alert on import anomalies.
Monitors import operations for unusual patterns and potential issues.
"""

import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger("addon-card-checker.import_alert_manager")


class AlertSeverity(Enum):
    """Severity levels for alerts."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertType(Enum):
    """Types of alerts."""
    HIGH_ERROR_RATE = "high_error_rate"
    LARGE_IMPORT = "large_import"
    HIGH_DUPLICATE_RATE = "high_duplicate_rate"
    SLOW_IMPORT = "slow_import"
    UNUSUAL_FORMAT = "unusual_format"
    SECURITY_CONCERN = "security_concern"
    QUALITY_LOW = "quality_low"


@dataclass
class Alert:
    """An import alert."""
    alert_type: str
    severity: str
    message: str
    timestamp: str
    import_id: str
    details: Dict[str, Any] = field(default_factory=dict)
    resolved: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'alert_type': self.alert_type,
            'severity': self.severity,
            'message': self.message,
            'timestamp': self.timestamp,
            'import_id': self.import_id,
            'details': self.details,
            'resolved': self.resolved
        }


@dataclass
class ImportResult:
    """Result of an import operation for analysis."""
    import_id: str
    file_path: str
    format_detected: str
    imported: int
    skipped: int
    errors: List[str]
    warnings: List[str]
    duplicates_found: int
    duration_ms: int
    quality_score: float
    file_size_bytes: int = 0


class ImportAlertManager:
    """
    Detect and alert on import anomalies.
    
    Features:
    - Configurable alert thresholds
    - Multiple alert types
    - Callback notification system
    - Alert history tracking
    """
    
    # Default thresholds
    DEFAULT_HIGH_ERROR_RATE = 0.5  # 50%
    DEFAULT_LARGE_IMPORT = 5000  # cards
    DEFAULT_HIGH_DUPLICATE_RATE = 0.3  # 30%
    DEFAULT_SLOW_IMPORT_PER_CARD = 100  # ms per card
    DEFAULT_LOW_QUALITY_SCORE = 0.5
    
    def __init__(
        self,
        high_error_rate: float = DEFAULT_HIGH_ERROR_RATE,
        large_import_threshold: int = DEFAULT_LARGE_IMPORT,
        high_duplicate_rate: float = DEFAULT_HIGH_DUPLICATE_RATE,
        slow_import_per_card: int = DEFAULT_SLOW_IMPORT_PER_CARD,
        low_quality_score: float = DEFAULT_LOW_QUALITY_SCORE,
        alert_callback: Optional[Callable[[Alert], None]] = None
    ):
        """
        Initialize ImportAlertManager.
        
        Args:
            high_error_rate: Error rate threshold (0-1)
            large_import_threshold: Card count threshold
            high_duplicate_rate: Duplicate rate threshold (0-1)
            slow_import_per_card: Max ms per card before alert
            low_quality_score: Minimum quality score
            alert_callback: Optional callback for alerts
        """
        self.high_error_rate = high_error_rate
        self.large_import_threshold = large_import_threshold
        self.high_duplicate_rate = high_duplicate_rate
        self.slow_import_per_card = slow_import_per_card
        self.low_quality_score = low_quality_score
        self.alert_callback = alert_callback
        
        self._alert_history: List[Alert] = []
    
    def check_anomalies(self, result: ImportResult) -> List[Alert]:
        """
        Check import result for anomalies.
        
        Args:
            result: ImportResult to analyze
            
        Returns:
            List of generated alerts
        """
        alerts = []
        
        # Calculate total processed
        total_processed = result.imported + result.skipped
        
        if total_processed == 0:
            # No cards processed - check for errors
            if result.errors:
                alerts.append(self._create_alert(
                    AlertType.HIGH_ERROR_RATE,
                    AlertSeverity.ERROR,
                    f"Import failed with {len(result.errors)} errors",
                    result.import_id,
                    {'errors': result.errors}
                ))
            return alerts
        
        # Check error rate
        error_rate = len(result.errors) / total_processed
        if error_rate >= self.high_error_rate:
            alerts.append(self._create_alert(
                AlertType.HIGH_ERROR_RATE,
                AlertSeverity.ERROR,
                f"High error rate: {error_rate:.1%} ({len(result.errors)}/{total_processed})",
                result.import_id,
                {
                    'error_rate': error_rate,
                    'error_count': len(result.errors),
                    'total_processed': total_processed
                }
            ))
        
        # Check for large import
        if result.imported >= self.large_import_threshold:
            alerts.append(self._create_alert(
                AlertType.LARGE_IMPORT,
                AlertSeverity.INFO,
                f"Large import: {result.imported} cards from {result.format_detected}",
                result.import_id,
                {
                    'card_count': result.imported,
                    'format': result.format_detected
                }
            ))
        
        # Check duplicate rate
        if total_processed > 10:  # Only check if we have enough data
            duplicate_rate = result.duplicates_found / total_processed
            if duplicate_rate >= self.high_duplicate_rate:
                alerts.append(self._create_alert(
                    AlertType.HIGH_DUPLICATE_RATE,
                    AlertSeverity.WARNING,
                    f"High duplicate rate: {duplicate_rate:.1%} ({result.duplicates_found}/{total_processed})",
                    result.import_id,
                    {
                        'duplicate_rate': duplicate_rate,
                        'duplicate_count': result.duplicates_found,
                        'total_processed': total_processed
                    }
                ))
        
        # Check import speed
        if result.imported > 0:
            ms_per_card = result.duration_ms / result.imported
            if ms_per_card > self.slow_import_per_card:
                alerts.append(self._create_alert(
                    AlertType.SLOW_IMPORT,
                    AlertSeverity.WARNING,
                    f"Slow import: {ms_per_card:.1f}ms per card",
                    result.import_id,
                    {
                        'ms_per_card': ms_per_card,
                        'total_cards': result.imported,
                        'duration_ms': result.duration_ms
                    }
                ))
        
        # Check quality score
        if result.quality_score > 0 and result.quality_score < self.low_quality_score:
            alerts.append(self._create_alert(
                AlertType.QUALITY_LOW,
                AlertSeverity.WARNING,
                f"Low data quality score: {result.quality_score:.2f}",
                result.import_id,
                {'quality_score': result.quality_score}
            ))
        
        # Check for unusual format
        if result.format_detected in ['unknown', 'custom']:
            alerts.append(self._create_alert(
                AlertType.UNUSUAL_FORMAT,
                AlertSeverity.INFO,
                f"Unusual or unknown format detected: {result.format_detected}",
                result.import_id,
                {'format': result.format_detected}
            ))
        
        # Add to history and trigger callback
        for alert in alerts:
            self._add_to_history(alert)
            if self.alert_callback:
                try:
                    self.alert_callback(alert)
                except Exception as e:
                    logger.error(f"Error in alert callback: {e}")
        
        return alerts
    
    def get_recent_alerts(
        self,
        severity: Optional[str] = None,
        limit: int = 50
    ) -> List[Alert]:
        """
        Get recent alerts.
        
        Args:
            severity: Optional severity filter
            limit: Maximum number of alerts to return
            
        Returns:
            List of recent alerts
        """
        alerts = self._alert_history
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        
        # Return most recent first
        return alerts[-limit:][::-1]
    
    def get_alert_statistics(self) -> Dict[str, Any]:
        """
        Get alert statistics.
        
        Returns:
            Dictionary with alert statistics
        """
        if not self._alert_history:
            return {
                'total_alerts': 0,
                'by_severity': {},
                'by_type': {},
                'unresolved_count': 0
            }
        
        by_severity = {}
        by_type = {}
        unresolved = 0
        
        for alert in self._alert_history:
            # Count by severity
            by_severity[alert.severity] = by_severity.get(alert.severity, 0) + 1
            
            # Count by type
            by_type[alert.alert_type] = by_type.get(alert.alert_type, 0) + 1
            
            # Count unresolved
            if not alert.resolved:
                unresolved += 1
        
        return {
            'total_alerts': len(self._alert_history),
            'by_severity': by_severity,
            'by_type': by_type,
            'unresolved_count': unresolved
        }
    
    def resolve_alert(self, alert_index: int) -> bool:
        """
        Mark an alert as resolved.
        
        Args:
            alert_index: Index of alert in history
            
        Returns:
            True if alert was resolved
        """
        if 0 <= alert_index < len(self._alert_history):
            self._alert_history[alert_index].resolved = True
            return True
        return False
    
    def clear_resolved_alerts(self) -> int:
        """
        Remove all resolved alerts from history.
        
        Returns:
            Number of alerts cleared
        """
        original_count = len(self._alert_history)
        self._alert_history = [a for a in self._alert_history if not a.resolved]
        return original_count - len(self._alert_history)
    
    def set_threshold(self, threshold_name: str, value: float):
        """
        Update an alert threshold.
        
        Args:
            threshold_name: Name of threshold to update
            value: New threshold value
        """
        if hasattr(self, threshold_name):
            setattr(self, threshold_name, value)
            logger.info(f"Updated alert threshold: {threshold_name} = {value}")
    
    def _create_alert(
        self,
        alert_type: AlertType,
        severity: AlertSeverity,
        message: str,
        import_id: str,
        details: Optional[Dict[str, Any]] = None
    ) -> Alert:
        """Create an alert."""
        return Alert(
            alert_type=alert_type.value,
            severity=severity.value,
            message=message,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            details=details or {}
        )
    
    def _add_to_history(self, alert: Alert):
        """Add alert to history."""
        self._alert_history.append(alert)
        
        # Limit history size
        if len(self._alert_history) > 1000:
            # Keep only recent 500
            self._alert_history = self._alert_history[-500:]


# Convenience functions
def check_import_for_alerts(
    import_id: str,
    file_path: str,
    format_detected: str,
    imported: int,
    skipped: int,
    errors: List[str],
    duration_ms: int,
    quality_score: float = 0.0
) -> List[Alert]:
    """Check an import for potential issues."""
    result = ImportResult(
        import_id=import_id,
        file_path=file_path,
        format_detected=format_detected,
        imported=imported,
        skipped=skipped,
        errors=errors,
        warnings=[],
        duplicates_found=0,
        duration_ms=duration_ms,
        quality_score=quality_score
    )
    
    manager = ImportAlertManager()
    return manager.check_anomalies(result)


def get_recent_alerts(limit: int = 50) -> List[Alert]:
    """Get recent alerts."""
    manager = ImportAlertManager()
    return manager.get_recent_alerts(limit=limit)
