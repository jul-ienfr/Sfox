"""
Import Audit Logger - Audit trail for all import operations.
Logs import events to JSONL file for compliance and analysis.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.import_audit_logger")


class AuditEventType(Enum):
    """Types of audit events."""
    IMPORT_STARTED = "import.started"
    FORMAT_DETECTED = "format.detected"
    IMPORT_PROGRESS = "import.progress"
    IMPORT_COMPLETED = "import.completed"
    IMPORT_FAILED = "import.failed"
    IMPORT_ROLLED_BACK = "import.rolled_back"
    CARDS_IMPORTED = "cards.imported"
    CARDS_SKIPPED = "cards.skipped"
    DUPLICATES_FOUND = "duplicates.found"
    VALIDATION_FAILED = "validation.failed"
    TEMPLATE_APPLIED = "template.applied"
    WEBHOOK_SENT = "webhook.sent"


@dataclass
class AuditEvent:
    """A single audit event."""
    event_type: str
    timestamp: str
    import_id: str
    user_id: Optional[str] = None
    file_name: str = ""
    file_format: str = ""
    cards_imported: int = 0
    cards_skipped: int = 0
    duration_ms: int = 0
    success: bool = True
    error_message: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    def to_jsonl(self) -> str:
        """Convert to JSONL format string."""
        return json.dumps(self.to_dict())


class ImportAuditLogger:
    """
    Audit logger for import operations.
    
    Features:
    - JSONL format logging (one JSON per line)
    - Structured event types
    - User tracking
    - Compliance-friendly format
    """
    
    DEFAULT_AUDIT_DIR = "data/audit"
    AUDIT_FILE = "data/audit/imports.jsonl"
    
    def __init__(
        self,
        audit_dir: Optional[str] = None,
        audit_file: Optional[str] = None
    ):
        """
        Initialize ImportAuditLogger.
        
        Args:
            audit_dir: Directory for audit logs
            audit_file: Path to audit file (relative to audit_dir)
        """
        self.audit_dir = Path(audit_dir or self.DEFAULT_AUDIT_DIR)
        self.audit_file = Path(audit_file or self.AUDIT_FILE)
        
        # Ensure full path
        if not self.audit_file.is_absolute():
            self.audit_file = self.audit_dir / self.audit_file.name
        
        # Create directory
        self.audit_file.parent.mkdir(parents=True, exist_ok=True)
    
    def log_import(
        self,
        event: AuditEvent
    ) -> bool:
        """
        Log an import audit event.
        
        Args:
            event: AuditEvent to log
            
        Returns:
            True if log successful
        """
        try:
            with open(self.audit_file, 'a', encoding='utf-8') as f:
                f.write(event.to_jsonl() + '\n')
            
            logger.debug(f"Audit log: {event.event_type} for {event.import_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error writing audit log: {e}")
            return False
    
    def log_import_started(
        self,
        import_id: str,
        file_name: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Log import started event.
        
        Args:
            import_id: Unique import identifier
            file_name: Name of file being imported
            user_id: Optional user identifier
            metadata: Optional additional metadata
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.IMPORT_STARTED.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            file_name=file_name,
            metadata=metadata or {}
        )
        
        return self.log_import(event)
    
    def log_format_detected(
        self,
        import_id: str,
        file_format: str,
        confidence: float,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Log format detection event.
        
        Args:
            import_id: Import identifier
            file_format: Detected format
            confidence: Detection confidence score
            user_id: Optional user identifier
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.FORMAT_DETECTED.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            file_format=file_format,
            metadata={'confidence': confidence}
        )
        
        return self.log_import(event)
    
    def log_import_completed(
        self,
        import_id: str,
        file_name: str,
        file_format: str,
        cards_imported: int,
        cards_skipped: int,
        duration_ms: int,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Log import completed event.
        
        Args:
            import_id: Import identifier
            file_name: Name of imported file
            file_format: Detected file format
            cards_imported: Number of cards imported
            cards_skipped: Number of cards skipped
            duration_ms: Import duration in milliseconds
            user_id: Optional user identifier
            metadata: Optional additional metadata
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.IMPORT_COMPLETED.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            file_name=file_name,
            file_format=file_format,
            cards_imported=cards_imported,
            cards_skipped=cards_skipped,
            duration_ms=duration_ms,
            success=True,
            metadata=metadata or {}
        )
        
        return self.log_import(event)
    
    def log_import_failed(
        self,
        import_id: str,
        file_name: str,
        error_message: str,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Log import failed event.
        
        Args:
            import_id: Import identifier
            file_name: Name of file that failed
            error_message: Error description
            user_id: Optional user identifier
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.IMPORT_FAILED.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            file_name=file_name,
            success=False,
            error_message=error_message
        )
        
        return self.log_import(event)
    
    def log_import_rolled_back(
        self,
        import_id: str,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Log import rollback event.
        
        Args:
            import_id: Import identifier
            user_id: Optional user identifier
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.IMPORT_ROLLED_BACK.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            success=True,
            metadata={'action': 'rollback'}
        )
        
        return self.log_import(event)
    
    def log_duplicates_found(
        self,
        import_id: str,
        duplicate_count: int,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Log duplicates found event.
        
        Args:
            import_id: Import identifier
            duplicate_count: Number of duplicates found
            user_id: Optional user identifier
            
        Returns:
            True if log successful
        """
        event = AuditEvent(
            event_type=AuditEventType.DUPLICATES_FOUND.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            import_id=import_id,
            user_id=user_id,
            cards_skipped=duplicate_count,
            metadata={'duplicate_count': duplicate_count}
        )
        
        return self.log_import(event)
    
    def query_audit_log(
        self,
        import_id: Optional[str] = None,
        user_id: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditEvent]:
        """
        Query audit log.
        
        Args:
            import_id: Filter by import ID
            user_id: Filter by user ID
            event_type: Filter by event type
            limit: Maximum number of records to return
            
        Returns:
            List of matching AuditEvents
        """
        results = []
        
        try:
            with open(self.audit_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if len(results) >= limit:
                        break
                    
                    try:
                        event_data = json.loads(line.strip())
                        
                        # Apply filters
                        if import_id and event_data.get('import_id') != import_id:
                            continue
                        if user_id and event_data.get('user_id') != user_id:
                            continue
                        if event_type and event_data.get('event_type') != event_type:
                            continue
                        
                        results.append(AuditEvent(**event_data))
                        
                    except (json.JSONDecodeError, TypeError):
                        continue
            
        except FileNotFoundError:
            logger.warning(f"Audit log file not found: {self.audit_file}")
        except Exception as e:
            logger.error(f"Error querying audit log: {e}")
        
        return results
    
    def get_import_history(
        self,
        import_id: str
    ) -> List[AuditEvent]:
        """
        Get all audit events for an import.
        
        Args:
            import_id: Import identifier
            
        Returns:
            List of AuditEvents for the import
        """
        return self.query_audit_log(import_id=import_id, limit=1000)
    
    def get_user_activity(
        self,
        user_id: str,
        limit: int = 100
    ) -> List[AuditEvent]:
        """
        Get audit events for a user.
        
        Args:
            user_id: User identifier
            limit: Maximum number of records
            
        Returns:
            List of AuditEvents for the user
        """
        return self.query_audit_log(user_id=user_id, limit=limit)
    
    def get_statistics(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get audit log statistics.
        
        Args:
            start_date: Optional start date filter (ISO format)
            end_date: Optional end date filter (ISO format)
            
        Returns:
            Dictionary with statistics
        """
        stats = {
            'total_events': 0,
            'by_event_type': {},
            'by_user': {},
            'by_format': {},
            'successful_imports': 0,
            'failed_imports': 0,
            'total_cards_imported': 0,
            'total_cards_skipped': 0
        }
        
        try:
            with open(self.audit_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        event_data = json.loads(line.strip())
                        
                        stats['total_events'] += 1
                        
                        # Count by event type
                        event_type = event_data.get('event_type', 'unknown')
                        stats['by_event_type'][event_type] = \
                            stats['by_event_type'].get(event_type, 0) + 1
                        
                        # Count by user
                        user = event_data.get('user_id', 'anonymous')
                        stats['by_user'][user] = stats['by_user'].get(user, 0) + 1
                        
                        # Count by format
                        fmt = event_data.get('file_format', 'unknown')
                        stats['by_format'][fmt] = stats['by_format'].get(fmt, 0) + 1
                        
                        # Count imports
                        if event_type == AuditEventType.IMPORT_COMPLETED.value:
                            stats['successful_imports'] += 1
                            stats['total_cards_imported'] += event_data.get('cards_imported', 0)
                            stats['total_cards_skipped'] += event_data.get('cards_skipped', 0)
                        
                        elif event_type == AuditEventType.IMPORT_FAILED.value:
                            stats['failed_imports'] += 1
                    
                    except (json.JSONDecodeError, TypeError):
                        continue
        
        except FileNotFoundError:
            pass
        except Exception as e:
            logger.error(f"Error calculating audit statistics: {e}")
        
        return stats
    
    def export_audit_log(
        self,
        output_file: Path,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> bool:
        """
        Export audit log to a file.
        
        Args:
            output_file: Path to output file
            start_date: Optional start date filter
            end_date: Optional end date filter
            
        Returns:
            True if export successful
        """
        try:
            events = []
            
            with open(self.audit_file, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        event_data = json.loads(line.strip())
                        
                        # Apply date filters
                        if start_date and event_data.get('timestamp', '') < start_date:
                            continue
                        if end_date and event_data.get('timestamp', '') > end_date:
                            continue
                        
                        events.append(event_data)
                    
                    except (json.JSONDecodeError, TypeError):
                        continue
            
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(events, f, indent=2)
            
            logger.info(f"Exported {len(events)} audit records to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting audit log: {e}")
            return False
    
    def rotate_log(self, max_size_mb: int = 100) -> bool:
        """
        Rotate audit log if it exceeds size limit.
        
        Args:
            max_size_mb: Maximum size in MB before rotation
            
        Returns:
            True if rotation was performed
        """
        try:
            file_size = self.audit_file.stat().st_size
            max_size_bytes = max_size_mb * 1024 * 1024
            
            if file_size < max_size_bytes:
                return False
            
            # Create backup file
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            backup_file = self.audit_file.parent / f"imports_{timestamp}.jsonl"
            
            # Move current log to backup
            self.audit_file.rename(backup_file)
            
            # Create new empty log
            self.audit_file.touch()
            
            logger.info(f"Rotated audit log: {backup_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error rotating audit log: {e}")
            return False


# Convenience functions
def log_import_event(
    event_type: str,
    import_id: str,
    **kwargs
) -> bool:
    """Log an import event."""
    audit_logger = ImportAuditLogger()
    
    event = AuditEvent(
        event_type=event_type,
        timestamp=datetime.utcnow().isoformat() + "Z",
        import_id=import_id,
        **kwargs
    )
    
    return audit_logger.log_import(event)


def get_import_audit_trail(import_id: str) -> List[AuditEvent]:
    """Get complete audit trail for an import."""
    audit_logger = ImportAuditLogger()
    return audit_logger.get_import_history(import_id)
