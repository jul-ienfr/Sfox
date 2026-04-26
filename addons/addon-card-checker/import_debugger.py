"""
Import Debugger - Debug and profile import operations.
Provides timing information and detailed logging for troubleshooting.
"""

import time
import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime
from contextlib import contextmanager

logger = logging.getLogger("addon-card-checker.import_debugger")


@dataclass
class TimingRecord:
    """Record of a timed operation."""
    operation: str
    duration_ms: float
    timestamp: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'operation': self.operation,
            'duration_ms': round(self.duration_ms, 2),
            'timestamp': self.timestamp,
            'metadata': self.metadata
        }


@dataclass
class DebugEvent:
    """A debug event during import."""
    event_type: str  # 'detection', 'parsing', 'validation', 'normalization', etc.
    message: str
    timestamp: str
    level: str = "info"  # 'debug', 'info', 'warning', 'error'
    data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'event_type': self.event_type,
            'message': self.message,
            'timestamp': self.timestamp,
            'level': self.level,
            'data': self.data
        }


@dataclass
class DebugReport:
    """Complete debug report for an import operation."""
    import_id: str
    file_path: str
    start_time: str
    end_time: str
    total_duration_ms: float
    events: List[DebugEvent] = field(default_factory=list)
    timings: List[TimingRecord] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'import_id': self.import_id,
            'file_path': self.file_path,
            'start_time': self.start_time,
            'end_time': self.end_time,
            'total_duration_ms': round(self.total_duration_ms, 2),
            'events': [e.to_dict() for e in self.events],
            'timings': [t.to_dict() for t in self.timings],
            'summary': self.summary
        }


class ImportDebugger:
    """
    Debug and profile import operations.
    
    Features:
    - Timing of operations with context manager
    - Event logging
    - Detailed debug reports
    - Performance profiling
    """
    
    DEFAULT_LOG_DIR = "data/import_debug"
    
    def __init__(self, log_dir: Optional[str] = None, enabled: bool = True):
        """
        Initialize ImportDebugger.
        
        Args:
            log_dir: Directory for debug logs
            enabled: Whether debugging is enabled
        """
        self.log_dir = Path(log_dir or self.DEFAULT_LOG_DIR)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.enabled = enabled
        
        self._current_report: Optional[DebugReport] = None
        self._active_timings: Dict[str, float] = {}
    
    def start_session(self, import_id: str, file_path: str) -> DebugReport:
        """
        Start a new debug session.
        
        Args:
            import_id: Unique import identifier
            file_path: Path to file being imported
            
        Returns:
            New DebugReport
        """
        self._current_report = DebugReport(
            import_id=import_id,
            file_path=file_path,
            start_time=datetime.utcnow().isoformat() + "Z",
            end_time="",
            total_duration_ms=0
        )
        
        self.log_event("session", f"Started debug session for {import_id}")
        
        return self._current_report
    
    def end_session(self) -> Optional[DebugReport]:
        """
        End the current debug session.
        
        Returns:
            Completed DebugReport, or None if no active session
        """
        if not self._current_report:
            return None
        
        self._current_report.end_time = datetime.utcnow().isoformat() + "Z"
        
        # Calculate total duration
        start = datetime.fromisoformat(self._current_report.start_time.replace('Z', ''))
        end = datetime.fromisoformat(self._current_report.end_time.replace('Z', ''))
        self._current_report.total_duration_ms = (end - start).total_seconds() * 1000
        
        # Generate summary
        self._current_report.summary = self._generate_summary()
        
        # Save report
        self._save_report()
        
        report = self._current_report
        self._current_report = None
        
        return report
    
    @contextmanager
    def timer(self, operation: str, metadata: Optional[Dict[str, Any]] = None):
        """
        Context manager for timing operations.
        
        Usage:
            with debugger.timer("format_detection"):
                result = detector.detect_format(file_path)
        
        Args:
            operation: Name of the operation being timed
            metadata: Optional metadata to attach to timing record
        """
        if not self.enabled:
            yield
            return
        
        start_time = time.perf_counter()
        self._active_timings[operation] = start_time
        
        self.log_event("timing_start", f"Started: {operation}")
        
        try:
            yield
        finally:
            duration_ms = (time.perf_counter() - start_time) * 1000
            
            if self._current_report:
                record = TimingRecord(
                    operation=operation,
                    duration_ms=duration_ms,
                    timestamp=datetime.utcnow().isoformat() + "Z",
                    metadata=metadata or {}
                )
                self._current_report.timings.append(record)
            
            self.log_event("timing_end", f"Completed: {operation} in {duration_ms:.2f}ms")
            
            if operation in self._active_timings:
                del self._active_timings[operation]
    
    def log_detection(self, result: Any, duration_ms: Optional[float] = None):
        """
        Log format detection result.
        
        Args:
            result: FormatDetectionResult from FormatDetector
            duration_ms: Optional detection duration
        """
        metadata = {
            'format': result.format.value if hasattr(result, 'format') else str(result),
            'confidence': getattr(result, 'confidence', 0),
            'encoding': getattr(result, 'encoding', ''),
            'row_count': getattr(result, 'row_count', 0)
        }
        
        if duration_ms:
            metadata['duration_ms'] = duration_ms
        
        self.log_event(
            "detection",
            f"Detected format: {metadata['format']} (confidence: {metadata['confidence']})",
            "info",
            metadata
        )
    
    def log_card_parsing(self, card_index: int, success: bool, errors: Optional[List[str]] = None):
        """
        Log card parsing result.
        
        Args:
            card_index: Index of the card being parsed
            success: Whether parsing succeeded
            errors: Optional list of errors
        """
        level = "info" if success else "warning"
        message = f"Card {card_index}: {'parsed successfully' if success else 'parsing failed'}"
        
        data = {'card_index': card_index, 'success': success}
        if errors:
            data['errors'] = errors
        
        self.log_event("parsing", message, level, data)
    
    def log_validation(self, card_index: int, valid: bool, errors: Optional[List[str]] = None):
        """
        Log card validation result.
        
        Args:
            card_index: Index of the card being validated
            valid: Whether card is valid
            errors: Optional list of validation errors
        """
        level = "info" if valid else "warning"
        message = f"Card {card_index}: {'validation passed' if valid else 'validation failed'}"
        
        data = {'card_index': card_index, 'valid': valid}
        if errors:
            data['errors'] = errors
        
        self.log_event("validation", message, level, data)
    
    def log_normalization(self, card_index: int, changes: List[str]):
        """
        Log data normalization changes.
        
        Args:
            card_index: Index of the card being normalized
            changes: List of changes made
        """
        self.log_event(
            "normalization",
            f"Card {card_index}: applied {len(changes)} normalizations",
            "debug",
            {'card_index': card_index, 'changes': changes}
        )
    
    def log_event(
        self,
        event_type: str,
        message: str,
        level: str = "info",
        data: Optional[Dict[str, Any]] = None
    ):
        """
        Log a debug event.
        
        Args:
            event_type: Type of event
            message: Event message
            level: Log level (debug, info, warning, error)
            data: Optional event data
        """
        if not self.enabled or not self._current_report:
            return
        
        event = DebugEvent(
            event_type=event_type,
            message=message,
            timestamp=datetime.utcnow().isoformat() + "Z",
            level=level,
            data=data or {}
        )
        
        self._current_report.events.append(event)
        
        # Also log to standard logger
        log_func = getattr(logger, level, logger.info)
        log_func(f"[{event_type}] {message}")
    
    def get_report(self) -> Optional[DebugReport]:
        """
        Get the current debug report.
        
        Returns:
            Current DebugReport, or None if no active session
        """
        return self._current_report
    
    def get_timings_summary(self) -> Dict[str, Any]:
        """
        Get summary of operation timings.
        
        Returns:
            Dictionary with timing statistics
        """
        if not self._current_report:
            return {}
        
        timings = self._current_report.timings
        
        if not timings:
            return {}
        
        # Group by operation
        by_operation: Dict[str, List[float]] = {}
        for timing in timings:
            if timing.operation not in by_operation:
                by_operation[timing.operation] = []
            by_operation[timing.operation].append(timing.duration_ms)
        
        # Calculate stats
        summary = {}
        for op, durations in by_operation.items():
            summary[op] = {
                'count': len(durations),
                'total_ms': sum(durations),
                'avg_ms': sum(durations) / len(durations),
                'min_ms': min(durations),
                'max_ms': max(durations)
            }
        
        return summary
    
    def _generate_summary(self) -> Dict[str, Any]:
        """Generate summary statistics from report."""
        if not self._current_report:
            return {}
        
        summary = {
            'total_events': len(self._current_report.events),
            'total_timings': len(self._current_report.timings),
            'by_event_type': {},
            'by_level': {}
        }
        
        # Count events by type and level
        for event in self._current_report.events:
            summary['by_event_type'][event.event_type] = \
                summary['by_event_type'].get(event.event_type, 0) + 1
            summary['by_level'][event.level] = \
                summary['by_level'].get(event.level, 0) + 1
        
        # Add timing summary
        summary['timings'] = self.get_timings_summary()
        
        return summary
    
    def _save_report(self):
        """Save debug report to file."""
        if not self._current_report:
            return
        
        try:
            report_file = self.log_dir / f"{self._current_report.import_id}_debug.json"
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(self._current_report.to_dict(), f, indent=2)
            
            logger.debug(f"Saved debug report: {report_file}")
            
        except Exception as e:
            logger.error(f"Error saving debug report: {e}")
    
    def export_report(self, output_file: Path) -> bool:
        """
        Export current debug report to a file.
        
        Args:
            output_file: Path to output file
            
        Returns:
            True if export successful
        """
        if not self._current_report:
            return False
        
        try:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(self._current_report.to_dict(), f, indent=2)
            
            logger.info(f"Exported debug report: {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting debug report: {e}")
            return False
    
    @staticmethod
    def format_report(report: DebugReport) -> str:
        """
        Format a debug report as readable text.
        
        Args:
            report: DebugReport to format
            
        Returns:
            Formatted report string
        """
        lines = [
            "=" * 60,
            f"DEBUG REPORT: {report.import_id}",
            "=" * 60,
            f"File: {report.file_path}",
            f"Start: {report.start_time}",
            f"End: {report.end_time}",
            f"Duration: {report.total_duration_ms:.2f}ms",
            "",
            "TIMINGS:",
            "-" * 40
        ]
        
        for timing in report.timings:
            lines.append(f"  {timing.operation}: {timing.duration_ms:.2f}ms")
        
        lines.extend([
            "",
            "EVENTS:",
            "-" * 40
        ])
        
        for event in report.events:
            lines.append(f"  [{event.level}] {event.event_type}: {event.message}")
        
        lines.extend([
            "",
            "SUMMARY:",
            "-" * 40
        ])
        
        for key, value in report.summary.items():
            lines.append(f"  {key}: {value}")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)


# Convenience functions
@contextmanager
def debug_import(import_id: str, file_path: str, enabled: bool = True):
    """Context manager for debugging an import operation."""
    debugger = ImportDebugger(enabled=enabled)
    
    debugger.start_session(import_id, file_path)
    
    try:
        yield debugger
    finally:
        debugger.end_session()


def get_debug_report(import_id: str) -> Optional[DebugReport]:
    """Load a debug report by import ID."""
    log_dir = Path(ImportDebugger.DEFAULT_LOG_DIR)
    report_file = log_dir / f"{import_id}_debug.json"
    
    if not report_file.exists():
        return None
    
    try:
        with open(report_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Reconstruct DebugReport
        events = [DebugEvent(**e) for e in data.get('events', [])]
        timings = [TimingRecord(**t) for t in data.get('timings', [])]
        
        report = DebugReport(
            import_id=data['import_id'],
            file_path=data['file_path'],
            start_time=data['start_time'],
            end_time=data['end_time'],
            total_duration_ms=data['total_duration_ms'],
            events=events,
            timings=timings,
            summary=data.get('summary', {})
        )
        
        return report
        
    except Exception as e:
        logger.error(f"Error loading debug report: {e}")
        return None
