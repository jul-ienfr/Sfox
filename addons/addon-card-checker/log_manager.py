"""
Log Manager - Structured logging for card tests.
"""

import json
import gzip
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.log_manager")


class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogType(Enum):
    NETWORK = "network"        # HTTP requests/responses
    CONSOLE = "console"        # Browser console
    DOM = "dom"               # DOM changes/snapshots
    ACTION = "action"         # User actions (clicks, inputs)
    PAYMENT = "payment"       # Payment-specific events
    ERROR = "error"           # Errors
    SYSTEM = "system"         # System events


@dataclass
class LogEntry:
    """Single log entry."""
    timestamp: str
    level: str
    type: str
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    card_id: str = ""
    test_id: str = ""
    site_name: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'LogEntry':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class TestLog:
    """Log for a single test."""
    
    def __init__(self, test_id: str, card_id: str, site_name: str = ""):
        self.test_id = test_id
        self.card_id = card_id
        self.site_name = site_name
        self.entries: List[LogEntry] = []
        self.started_at = datetime.utcnow().isoformat() + "Z"
        self.ended_at: Optional[str] = None
    
    def log(
        self,
        level: LogLevel,
        log_type,
        message: str,
        data: Optional[Dict[str, Any]] = None
    ):
        """Add a log entry."""
        entry = LogEntry(
            timestamp=datetime.utcnow().isoformat() + "Z",
            level=level.value if isinstance(level, Enum) else str(level),
            type=log_type.value if isinstance(log_type, Enum) else str(log_type),
            message=message,
            data=data or {},
            card_id=self.card_id,
            test_id=self.test_id,
            site_name=self.site_name
        )
        self.entries.append(entry)
    
    def debug(self, log_type: LogType, message: str, data: Optional[Dict[str, Any]] = None):
        self.log(LogLevel.DEBUG, log_type, message, data)
    
    def info(self, log_type: LogType, message: str, data: Optional[Dict[str, Any]] = None):
        self.log(LogLevel.INFO, log_type, message, data)
    
    def warning(self, log_type: LogType, message: str, data: Optional[Dict[str, Any]] = None):
        self.log(LogLevel.WARNING, log_type, message, data)
    
    def error(self, log_type: LogType, message: str, data: Optional[Dict[str, Any]] = None):
        self.log(LogLevel.ERROR, log_type, message, data)
    
    def critical(self, log_type: LogType, message: str, data: Optional[Dict[str, Any]] = None):
        self.log(LogLevel.CRITICAL, log_type, message, data)
    
    # Convenience methods
    def network(self, message: str, data: Optional[Dict[str, Any]] = None):
        self.info(LogType.NETWORK, message, data)
    
    def console(self, message: str, level: str = "log", data: Optional[Dict[str, Any]] = None):
        log_level = LogLevel.WARNING if level == "error" else LogLevel.INFO
        self.log(log_level, LogType.CONSOLE, message, {"console_level": level, **(data or {})})
    
    def dom(self, message: str, data: Optional[Dict[str, Any]] = None):
        self.debug(LogType.DOM, message, data)
    
    def action(self, message: str, data: Optional[Dict[str, Any]] = None):
        self.info(LogType.ACTION, message, data)
    
    def payment(self, message: str, data: Optional[Dict[str, Any]] = None):
        self.info(LogType.PAYMENT, message, data)
    
    def end(self):
        """Mark test as ended."""
        self.ended_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "test_id": self.test_id,
            "card_id": self.card_id,
            "site_name": self.site_name,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "entry_count": len(self.entries),
            "entries": [e.to_dict() for e in self.entries]
        }
    
    def get_errors(self) -> List[LogEntry]:
        """Get all error entries."""
        return [e for e in self.entries if e.level in ["ERROR", "CRITICAL"]]
    
    def get_by_type(self, log_type: LogType) -> List[LogEntry]:
        """Get entries by type."""
        return [e for e in self.entries if e.type == log_type.value]


class LogManager:
    """Manage logs for all tests."""
    
    def __init__(self, log_dir: Path):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._active_logs: Dict[str, TestLog] = {}
    
    def create_test_log(self, test_id: str, card_id: str, site_name: str = "") -> TestLog:
        """Create a new test log."""
        log = TestLog(test_id, card_id, site_name)
        self._active_logs[test_id] = log
        return log
    
    def get_test_log(self, test_id: str) -> Optional[TestLog]:
        """Get an active test log."""
        return self._active_logs.get(test_id)
    
    def save_test_log(self, test_id: str, compress: bool = True) -> Optional[str]:
        """Save and close a test log."""
        log = self._active_logs.pop(test_id, None)
        if not log:
            return None
        
        log.end()
        
        # Create directory structure: logs/YYYY-MM/DD/
        date = datetime.utcnow()
        month_dir = self.log_dir / date.strftime("%Y-%m")
        day_dir = month_dir / date.strftime("%d")
        day_dir.mkdir(parents=True, exist_ok=True)
        
        # Save file
        if compress:
            filename = f"{test_id}.json.gz"
            filepath = day_dir / filename
            with gzip.open(filepath, 'wt', encoding='utf-8') as f:
                json.dump(log.to_dict(), f, indent=2)
        else:
            filename = f"{test_id}.json"
            filepath = day_dir / filename
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(log.to_dict(), f, indent=2)
        
        logger.info(f"Saved test log: {filepath}")
        return str(filepath)
    
    def load_test_log(self, filepath: str) -> Optional[Dict[str, Any]]:
        """Load a test log from file."""
        path = Path(filepath)
        
        try:
            if path.suffix == ".gz":
                with gzip.open(path, 'rt', encoding='utf-8') as f:
                    return json.load(f)
            else:
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Failed to load log: {e}")
            return None
    
    def find_logs(
        self,
        card_id: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 100
    ) -> List[str]:
        """Find log files matching criteria."""
        results = []
        
        for month_dir in sorted(self.log_dir.iterdir(), reverse=True):
            if not month_dir.is_dir():
                continue
            
            for day_dir in sorted(month_dir.iterdir(), reverse=True):
                if not day_dir.is_dir():
                    continue
                
                # Date filtering based on directory structure (YYYY-MM/DD)
                if date_from or date_to:
                    try:
                        dir_date = datetime.strptime(
                            f"{month_dir.name}/{day_dir.name}", "%Y-%m/%d"
                        )
                        if date_from:
                            from_dt = datetime.strptime(date_from[:10], "%Y-%m-%d")
                            if dir_date < from_dt:
                                continue
                        if date_to:
                            to_dt = datetime.strptime(date_to[:10], "%Y-%m-%d")
                            if dir_date > to_dt:
                                continue
                    except ValueError:
                        pass

                for log_file in sorted(day_dir.iterdir(), reverse=True):
                    if log_file.suffix not in [".json", ".gz"]:
                        continue

                    # Card ID filtering: check filename or peek into file
                    if card_id:
                        log_data = self.load_test_log(str(log_file))
                        if not log_data or log_data.get("card_id") != card_id:
                            continue

                    results.append(str(log_file))

                    if len(results) >= limit:
                        return results
        
        return results
    
    def get_recent_logs(self, count: int = 20) -> List[Dict[str, Any]]:
        """Get recent test logs with metadata."""
        log_files = self.find_logs(limit=count)
        
        logs = []
        for filepath in log_files:
            try:
                log_data = self.load_test_log(filepath)
                if log_data:
                    logs.append({
                        "filepath": filepath,
                        "test_id": log_data.get("test_id"),
                        "card_id": log_data.get("card_id"),
                        "site_name": log_data.get("site_name"),
                        "started_at": log_data.get("started_at"),
                        "ended_at": log_data.get("ended_at"),
                        "entry_count": log_data.get("entry_count", 0),
                        "has_errors": any(
                            e.get("level") in ["ERROR", "CRITICAL"]
                            for e in log_data.get("entries", [])
                        )
                    })
            except Exception:
                continue
        
        return logs
    
    def clear_all(self) -> int:
        """Delete all log files. Returns count deleted."""
        deleted = 0

        for month_dir in list(self.log_dir.iterdir()):
            if not month_dir.is_dir():
                continue

            for day_dir in list(month_dir.iterdir()):
                if not day_dir.is_dir():
                    continue

                for log_file in list(day_dir.iterdir()):
                    try:
                        log_file.unlink()
                        deleted += 1
                    except OSError as e:
                        logger.error(f"Failed to delete log {log_file}: {e}")

                try:
                    day_dir.rmdir()
                except OSError:
                    pass

            try:
                month_dir.rmdir()
            except OSError:
                pass

        self._active_logs.clear()
        logger.info(f"Cleared all {deleted} log files")
        return deleted

    def cleanup_old(self, days: int = 30) -> int:
        """Delete logs older than X days."""
        from datetime import timedelta
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        deleted = 0
        
        for month_dir in self.log_dir.iterdir():
            if not month_dir.is_dir():
                continue
            
            for day_dir in month_dir.iterdir():
                if not day_dir.is_dir():
                    continue
                
                try:
                    dir_date = datetime.strptime(
                        f"{month_dir.name}/{day_dir.name}",
                        "%Y-%m/%d"
                    )
                    
                    if dir_date < cutoff:
                        for log_file in day_dir.iterdir():
                            log_file.unlink()
                            deleted += 1
                        day_dir.rmdir()
                except (ValueError, OSError):
                    continue
        
        return deleted

    def get_statistics(self) -> Dict[str, Any]:
        """Get log statistics."""
        total_files = 0
        total_size = 0
        
        for month_dir in self.log_dir.iterdir():
            if not month_dir.is_dir():
                continue
            
            for day_dir in month_dir.iterdir():
                if not day_dir.is_dir():
                    continue
                
                for log_file in day_dir.iterdir():
                    if log_file.suffix in [".json", ".gz"]:
                        total_files += 1
                        total_size += log_file.stat().st_size
        
        return {
            "total_files": total_files,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "active_logs": len(self._active_logs),
            "directory": str(self.log_dir)
        }
