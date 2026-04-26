"""
Import Metrics - Track and analyze import performance.
Collects metrics on import operations for dashboard display and analysis.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger("addon-card-checker.import_metrics")


@dataclass
class MetricRecord:
    """A single metric record."""
    timestamp: str
    format: str
    imported: int
    skipped: int
    errors: int
    duration_ms: int
    success: bool
    file_size_bytes: int = 0
    user_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'timestamp': self.timestamp,
            'format': self.format,
            'imported': self.imported,
            'skipped': self.skipped,
            'errors': self.errors,
            'duration_ms': self.duration_ms,
            'success': self.success,
            'file_size_bytes': self.file_size_bytes,
            'user_id': self.user_id
        }


@dataclass
class FormatMetrics:
    """Metrics for a specific format."""
    format: str
    total_imports: int = 0
    successful_imports: int = 0
    failed_imports: int = 0
    total_cards_imported: int = 0
    total_cards_skipped: int = 0
    total_duration_ms: int = 0
    avg_duration_ms: float = 0.0
    success_rate: float = 0.0
    avg_cards_per_import: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'format': self.format,
            'total_imports': self.total_imports,
            'successful_imports': self.successful_imports,
            'failed_imports': self.failed_imports,
            'total_cards_imported': self.total_cards_imported,
            'total_cards_skipped': self.total_cards_skipped,
            'total_duration_ms': self.total_duration_ms,
            'avg_duration_ms': round(self.avg_duration_ms, 2),
            'success_rate': round(self.success_rate, 2),
            'avg_cards_per_import': round(self.avg_cards_per_import, 2)
        }


class ImportMetrics:
    """
    Track and analyze import performance metrics.
    
    Features:
    - Record import metrics
    - Calculate success rates
    - Performance analytics by format
    - Dashboard data aggregation
    """
    
    DEFAULT_METRICS_DIR = "data/import_metrics"
    METRICS_FILE = "data/import_metrics/metrics.jsonl"
    
    def __init__(self, metrics_file: Optional[str] = None):
        """
        Initialize ImportMetrics.
        
        Args:
            metrics_file: Path to metrics file
        """
        self.metrics_file = Path(metrics_file or self.METRICS_FILE)
        self.metrics_file.parent.mkdir(parents=True, exist_ok=True)
        
        self._records: List[MetricRecord] = []
        self._load_records()
    
    def record_import(
        self,
        format: str,
        imported: int,
        skipped: int,
        errors: List[str],
        duration_ms: int,
        file_size_bytes: int = 0,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Record an import operation.
        
        Args:
            format: Detected file format
            imported: Number of cards imported
            skipped: Number of cards skipped
            errors: List of error messages
            duration_ms: Import duration in milliseconds
            file_size_bytes: Size of imported file
            user_id: Optional user identifier
            
        Returns:
            True if record saved successfully
        """
        record = MetricRecord(
            timestamp=datetime.utcnow().isoformat() + "Z",
            format=format,
            imported=imported,
            skipped=skipped,
            errors=len(errors),
            duration_ms=duration_ms,
            success=len(errors) == 0 or imported > 0,
            file_size_bytes=file_size_bytes,
            user_id=user_id
        )
        
        self._records.append(record)
        
        try:
            with open(self.metrics_file, 'a', encoding='utf-8') as f:
                f.write(json.dumps(record.to_dict()) + '\n')
            
            return True
            
        except Exception as e:
            logger.error(f"Error writing metrics: {e}")
            return False
    
    def get_dashboard_data(
        self,
        time_range: str = "24h"
    ) -> Dict[str, Any]:
        """
        Get aggregated metrics for dashboard.
        
        Args:
            time_range: Time range filter ('1h', '24h', '7d', '30d', 'all')
            
        Returns:
            Dictionary with dashboard metrics
        """
        # Filter records by time range
        cutoff_time = self._get_cutoff_time(time_range)
        filtered_records = [
            r for r in self._records
            if not cutoff_time or r.timestamp >= cutoff_time
        ]
        
        # Calculate overall stats
        total_imports = len(filtered_records)
        successful = sum(1 for r in filtered_records if r.success)
        failed = total_imports - successful
        
        total_cards = sum(r.imported for r in filtered_records)
        total_skipped = sum(r.skipped for r in filtered_records)
        total_errors = sum(r.errors for r in filtered_records)
        
        total_duration = sum(r.duration_ms for r in filtered_records)
        avg_duration = total_duration / total_imports if total_imports > 0 else 0
        
        success_rate = (successful / total_imports * 100) if total_imports > 0 else 0
        
        # Calculate by format
        by_format = self._calculate_format_metrics(filtered_records)
        
        # Calculate time series data
        time_series = self._calculate_time_series(filtered_records, time_range)
        
        # Recent activity
        recent = filtered_records[-10:] if len(filtered_records) > 10 else filtered_records
        
        return {
            'summary': {
                'total_imports': total_imports,
                'successful_imports': successful,
                'failed_imports': failed,
                'success_rate': round(success_rate, 2),
                'total_cards_imported': total_cards,
                'total_cards_skipped': total_skipped,
                'total_errors': total_errors,
                'avg_duration_ms': round(avg_duration, 2),
                'total_duration_ms': total_duration
            },
            'by_format': {fmt: m.to_dict() for fmt, m in by_format.items()},
            'time_series': time_series,
            'recent_activity': [r.to_dict() for r in reversed(recent)],
            'time_range': time_range
        }
    
    def get_format_statistics(self, format: str) -> Optional[FormatMetrics]:
        """
        Get statistics for a specific format.
        
        Args:
            format: Format name
            
        Returns:
            FormatMetrics if records exist, None otherwise
        """
        format_records = [r for r in self._records if r.format == format]
        
        if not format_records:
            return None
        
        return self._calculate_format_metrics({format: format_records}).get(format)
    
    def get_top_formats(self, limit: int = 10) -> List[FormatMetrics]:
        """
        Get top formats by import count.
        
        Args:
            limit: Maximum number of formats to return
            
        Returns:
            List of FormatMetrics sorted by total_imports
        """
        by_format = self._calculate_format_metrics(self._records)
        
        formats = sorted(by_format.values(), key=lambda m: m.total_imports, reverse=True)
        return formats[:limit]
    
    def get_user_statistics(self, user_id: str) -> Dict[str, Any]:
        """
        Get statistics for a specific user.
        
        Args:
            user_id: User identifier
            
        Returns:
            Dictionary with user statistics
        """
        user_records = [r for r in self._records if r.user_id == user_id]
        
        if not user_records:
            return {
                'user_id': user_id,
                'total_imports': 0,
                'successful_imports': 0,
                'total_cards_imported': 0
            }
        
        total = len(user_records)
        successful = sum(1 for r in user_records if r.success)
        total_cards = sum(r.imported for r in user_records)
        total_duration = sum(r.duration_ms for r in user_records)
        
        by_format = self._calculate_format_metrics(user_records)
        
        return {
            'user_id': user_id,
            'total_imports': total,
            'successful_imports': successful,
            'failed_imports': total - successful,
            'success_rate': round(successful / total * 100, 2) if total > 0 else 0,
            'total_cards_imported': total_cards,
            'avg_duration_ms': round(total_duration / total, 2) if total > 0 else 0,
            'by_format': {fmt: m.to_dict() for fmt, m in by_format.items()}
        }
    
    def get_performance_trends(
        self,
        format: Optional[str] = None,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get performance trends over time.
        
        Args:
            format: Optional format filter
            days: Number of days to analyze
            
        Returns:
            Dictionary with trend data
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"
        records = [
            r for r in self._records
            if r.timestamp >= cutoff and (not format or r.format == format)
        ]
        
        if not records:
            return {
                'format': format or 'all',
                'period_days': days,
                'trends': 'No data available'
            }
        
        # Group by day
        daily_stats = defaultdict(lambda: {
            'imports': 0,
            'cards': 0,
            'duration_ms': 0,
            'errors': 0
        })
        
        for record in records:
            day = record.timestamp[:10]  # YYYY-MM-DD
            daily_stats[day]['imports'] += 1
            daily_stats[day]['cards'] += record.imported
            daily_stats[day]['duration_ms'] += record.duration_ms
            daily_stats[day]['errors'] += record.errors
        
        # Calculate trends
        days_list = sorted(daily_stats.keys())
        
        return {
            'format': format or 'all',
            'period_days': days,
            'daily_data': [
                {
                    'date': day,
                    'imports': daily_stats[day]['imports'],
                    'cards': daily_stats[day]['cards'],
                    'avg_duration_ms': round(
                        daily_stats[day]['duration_ms'] / daily_stats[day]['imports'], 2
                    ) if daily_stats[day]['imports'] > 0 else 0,
                    'errors': daily_stats[day]['errors']
                }
                for day in days_list
            ]
        }
    
    def export_metrics(self, output_file: Path) -> bool:
        """
        Export all metrics to a file.
        
        Args:
            output_file: Path to output file
            
        Returns:
            True if export successful
        """
        try:
            data = {
                'exported_at': datetime.utcnow().isoformat() + "Z",
                'total_records': len(self._records),
                'records': [r.to_dict() for r in self._records],
                'summary': self.get_dashboard_data('all')
            }
            
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            logger.info(f"Exported {len(self._records)} metric records to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting metrics: {e}")
            return False
    
    def clear_old_records(self, days: int = 90) -> int:
        """
        Remove metric records older than specified days.
        
        Args:
            days: Number of days to retain
            
        Returns:
            Number of records removed
        """
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat() + "Z"
        
        original_count = len(self._records)
        self._records = [r for r in self._records if r.timestamp >= cutoff]
        removed_count = original_count - len(self._records)
        
        if removed_count > 0:
            # Rewrite metrics file
            try:
                with open(self.metrics_file, 'w', encoding='utf-8') as f:
                    for record in self._records:
                        f.write(json.dumps(record.to_dict()) + '\n')
                
                logger.info(f"Cleared {removed_count} old metric records")
                
            except Exception as e:
                logger.error(f"Error clearing old records: {e}")
        
        return removed_count
    
    def _load_records(self):
        """Load metric records from file."""
        if not self.metrics_file.exists():
            return
        
        try:
            with open(self.metrics_file, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        data = json.loads(line)
                        self._records.append(MetricRecord(**data))
                    except (json.JSONDecodeError, TypeError):
                        continue
            
            logger.debug(f"Loaded {len(self._records)} metric records")
            
        except Exception as e:
            logger.error(f"Error loading metrics: {e}")
    
    def _get_cutoff_time(self, time_range: str) -> Optional[str]:
        """Get cutoff timestamp for time range filter."""
        if time_range == "all":
            return None
        
        ranges = {
            '1h': timedelta(hours=1),
            '24h': timedelta(hours=24),
            '7d': timedelta(days=7),
            '30d': timedelta(days=30)
        }
        
        delta = ranges.get(time_range)
        if delta:
            return (datetime.utcnow() - delta).isoformat() + "Z"
        
        return None
    
    def _calculate_format_metrics(
        self,
        records: List[MetricRecord]
    ) -> Dict[str, FormatMetrics]:
        """Calculate metrics by format."""
        by_format: Dict[str, List[MetricRecord]] = defaultdict(list)
        
        for record in records:
            by_format[record.format].append(record)
        
        result = {}
        
        for fmt, fmt_records in by_format.items():
            total = len(fmt_records)
            successful = sum(1 for r in fmt_records if r.success)
            total_cards = sum(r.imported for r in fmt_records)
            total_skipped = sum(r.skipped for r in fmt_records)
            total_duration = sum(r.duration_ms for r in fmt_records)
            
            result[fmt] = FormatMetrics(
                format=fmt,
                total_imports=total,
                successful_imports=successful,
                failed_imports=total - successful,
                total_cards_imported=total_cards,
                total_cards_skipped=total_skipped,
                total_duration_ms=total_duration,
                avg_duration_ms=total_duration / total if total > 0 else 0,
                success_rate=(successful / total * 100) if total > 0 else 0,
                avg_cards_per_import=total_cards / total if total > 0 else 0
            )
        
        return result
    
    def _calculate_time_series(
        self,
        records: List[MetricRecord],
        time_range: str
    ) -> List[Dict[str, Any]]:
        """Calculate time series data for charts."""
        if not records:
            return []
        
        # Determine interval based on time range
        if time_range == '1h':
            interval = '5m'
        elif time_range == '24h':
            interval = '1h'
        else:
            interval = '1d'
        
        # Group records by interval
        grouped = defaultdict(lambda: {'imports': 0, 'cards': 0})
        
        for record in records:
            if interval == '5m':
                # Group by 5-minute intervals
                key = record.timestamp[:16]  # YYYY-MM-DDTHH:M
                minute = int(record.timestamp[14:16])
                key = f"{key[:-2]}{minute // 5 * 5:02d}"
            elif interval == '1h':
                key = record.timestamp[:13] + ':00:00Z'
            else:  # 1d
                key = record.timestamp[:10] + 'T00:00:00Z'
            
            grouped[key]['imports'] += 1
            grouped[key]['cards'] += record.imported
        
        # Sort by timestamp
        time_series = [
            {
                'timestamp': ts,
                'imports': data['imports'],
                'cards': data['cards']
            }
            for ts, data in sorted(grouped.items())
        ]
        
        return time_series


# Convenience functions
def record_import_metrics(
    format: str,
    imported: int,
    skipped: int,
    errors: List[str],
    duration_ms: int
) -> bool:
    """Record import metrics."""
    metrics = ImportMetrics()
    return metrics.record_import(format, imported, skipped, errors, duration_ms)


def get_dashboard_metrics(time_range: str = "24h") -> Dict[str, Any]:
    """Get metrics for dashboard display."""
    metrics = ImportMetrics()
    return metrics.get_dashboard_data(time_range)
