"""
Import History - Track import operations with rollback capability.
Maintains snapshots of card collections before imports for undo functionality.
"""

import json
import shutil
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.import_history")


class ImportStatus(Enum):
    """Status of an import operation."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLED_BACK = "rolled_back"


@dataclass
class ImportSnapshot:
    """Snapshot of card collection before/after an import."""
    import_id: str
    timestamp: str
    file_path: str
    format_detected: str
    status: ImportStatus
    cards_before: int
    cards_after: int = 0
    cards_added: int = 0
    cards_skipped: int = 0
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'import_id': self.import_id,
            'timestamp': self.timestamp,
            'file_path': self.file_path,
            'format_detected': self.format_detected,
            'status': self.status.value,
            'cards_before': self.cards_before,
            'cards_after': self.cards_after,
            'cards_added': self.cards_added,
            'cards_skipped': self.cards_skipped,
            'errors': self.errors,
            'metadata': self.metadata
        }


class ImportHistory:
    """
    Tracks import operations with rollback capability.
    
    Features:
    - Snapshot of cards before each import
    - Complete history of imports
    - Rollback to previous state
    - Export/import of history
    """
    
    DEFAULT_HISTORY_DIR = "data/import_history"
    DEFAULT_SNAPSHOTS_DIR = "data/import_snapshots"
    MAX_HISTORY_SIZE = 1000  # Maximum number of snapshots to keep
    
    def __init__(
        self,
        history_dir: Optional[str] = None,
        snapshots_dir: Optional[str] = None,
        max_snapshots: int = MAX_HISTORY_SIZE
    ):
        """
        Initialize ImportHistory.
        
        Args:
            history_dir: Directory for history metadata
            snapshots_dir: Directory for card snapshots
            max_snapshots: Maximum number of snapshots to retain
        """
        self.history_dir = Path(history_dir or self.DEFAULT_HISTORY_DIR)
        self.snapshots_dir = Path(snapshots_dir or self.DEFAULT_SNAPSHOTS_DIR)
        self.max_snapshots = max_snapshots
        
        self._snapshots: Dict[str, ImportSnapshot] = {}
        
        # Create directories
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        
        # Load existing history
        self._load_history()
    
    def save_snapshot(
        self,
        import_id: str,
        cards_before: List[Dict[str, Any]],
        file_path: str,
        format_detected: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Save a snapshot of cards before import.
        
        Args:
            import_id: Unique identifier for this import
            cards_before: List of cards before the import
            file_path: Path to file being imported
            format_detected: Detected file format
            metadata: Optional additional metadata
            
        Returns:
            True if snapshot saved successfully
        """
        snapshot = ImportSnapshot(
            import_id=import_id,
            timestamp=datetime.utcnow().isoformat() + "Z",
            file_path=file_path,
            format_detected=format_detected,
            status=ImportStatus.IN_PROGRESS,
            cards_before=len(cards_before),
            metadata=metadata or {}
        )
        
        try:
            # Save cards to snapshot file
            snapshot_file = self.snapshots_dir / f"{import_id}_before.json"
            with open(snapshot_file, 'w', encoding='utf-8') as f:
                json.dump(cards_before, f, indent=2, ensure_ascii=False)
            
            # Save snapshot metadata
            meta_file = self.snapshots_dir / f"{import_id}_meta.json"
            with open(meta_file, 'w', encoding='utf-8') as f:
                json.dump(snapshot.to_dict(), f, indent=2)
            
            self._snapshots[import_id] = snapshot
            self._save_history_index()
            
            logger.info(f"Saved snapshot for import: {import_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving snapshot: {e}")
            return False
    
    def update_snapshot(
        self,
        import_id: str,
        status: ImportStatus,
        cards_added: int = 0,
        cards_skipped: int = 0,
        errors: Optional[List[str]] = None
    ) -> bool:
        """
        Update snapshot after import completion.
        
        Args:
            import_id: Import identifier
            status: Final import status
            cards_added: Number of cards added
            cards_skipped: Number of cards skipped
            errors: List of errors that occurred
            
        Returns:
            True if update successful
        """
        if import_id not in self._snapshots:
            logger.warning(f"Snapshot not found: {import_id}")
            return False
        
        snapshot = self._snapshots[import_id]
        snapshot.status = status
        snapshot.cards_added = cards_added
        snapshot.cards_skipped = cards_skipped
        snapshot.cards_after = snapshot.cards_before + cards_added
        
        if errors:
            snapshot.errors.extend(errors)
        
        try:
            # Update snapshot metadata file
            meta_file = self.snapshots_dir / f"{import_id}_meta.json"
            with open(meta_file, 'w', encoding='utf-8') as f:
                json.dump(snapshot.to_dict(), f, indent=2)
            
            self._save_history_index()
            
            logger.info(f"Updated snapshot for import: {import_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating snapshot: {e}")
            return False
    
    def get_snapshot(self, import_id: str) -> Optional[ImportSnapshot]:
        """
        Get snapshot metadata for an import.
        
        Args:
            import_id: Import identifier
            
        Returns:
            ImportSnapshot if found, None otherwise
        """
        return self._snapshots.get(import_id)
    
    def get_cards_before(self, import_id: str) -> Optional[List[Dict[str, Any]]]:
        """
        Get cards before an import.
        
        Args:
            import_id: Import identifier
            
        Returns:
            List of cards before import, or None if not found
        """
        snapshot_file = self.snapshots_dir / f"{import_id}_before.json"
        
        if not snapshot_file.exists():
            return None
        
        try:
            with open(snapshot_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading snapshot: {e}")
            return None
    
    def rollback(
        self,
        import_id: str,
        cards_file: Path,
        backup: bool = True
    ) -> int:
        """
        Rollback an import by restoring cards to before state.
        
        Args:
            import_id: Import to rollback
            cards_file: Path to current cards.json file
            backup: Whether to backup current state before rollback
            
        Returns:
            Number of cards after rollback, or -1 on error
        """
        if import_id not in self._snapshots:
            logger.warning(f"Cannot rollback: snapshot not found: {import_id}")
            return -1
        
        snapshot = self._snapshots[import_id]
        
        if snapshot.status != ImportStatus.COMPLETED:
            logger.warning(f"Cannot rollback: import not completed: {import_id}")
            return -1
        
        # Get cards before import
        cards_before = self.get_cards_before(import_id)
        if cards_before is None:
            logger.error(f"Cannot rollback: snapshot data not found: {import_id}")
            return -1
        
        try:
            # Backup current state if requested
            if backup and cards_file.exists():
                backup_file = cards_file.parent / f"{cards_file.stem}_backup_{import_id}.json"
                shutil.copy2(cards_file, backup_file)
                logger.info(f"Backed up current cards to: {backup_file}")
            
            # Write cards before import
            cards_file.parent.mkdir(parents=True, exist_ok=True)
            with open(cards_file, 'w', encoding='utf-8') as f:
                json.dump(cards_before, f, indent=2, ensure_ascii=False)
            
            # Update snapshot status
            snapshot.status = ImportStatus.ROLLED_BACK
            self._save_history_index()
            
            logger.info(f"Rolled back import: {import_id} ({len(cards_before)} cards)")
            return len(cards_before)
            
        except Exception as e:
            logger.error(f"Error during rollback: {e}")
            return -1
    
    def list_history(
        self,
        limit: int = 50,
        status_filter: Optional[ImportStatus] = None
    ) -> List[ImportSnapshot]:
        """
        List import history.
        
        Args:
            limit: Maximum number of records to return
            status_filter: Filter by import status
            
        Returns:
            List of snapshots sorted by timestamp (newest first)
        """
        snapshots = list(self._snapshots.values())
        
        if status_filter:
            snapshots = [s for s in snapshots if s.status == status_filter]
        
        # Sort by timestamp (newest first)
        snapshots.sort(key=lambda s: s.timestamp, reverse=True)
        
        return snapshots[:limit]
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get import statistics.
        
        Returns:
            Dictionary with import statistics
        """
        snapshots = list(self._snapshots.values())
        
        total_imports = len(snapshots)
        successful = sum(1 for s in snapshots if s.status == ImportStatus.COMPLETED)
        failed = sum(1 for s in snapshots if s.status == ImportStatus.FAILED)
        rolled_back = sum(1 for s in snapshots if s.status == ImportStatus.ROLLED_BACK)
        
        total_cards_added = sum(s.cards_added for s in snapshots)
        total_cards_skipped = sum(s.cards_skipped for s in snapshots)
        
        # By format
        by_format = {}
        for s in snapshots:
            fmt = s.format_detected or "unknown"
            if fmt not in by_format:
                by_format[fmt] = {"count": 0, "cards_added": 0}
            by_format[fmt]["count"] += 1
            by_format[fmt]["cards_added"] += s.cards_added
        
        return {
            "total_imports": total_imports,
            "successful": successful,
            "failed": failed,
            "rolled_back": rolled_back,
            "total_cards_added": total_cards_added,
            "total_cards_skipped": total_cards_skipped,
            "by_format": by_format,
            "snapshot_count": len(self._snapshots)
        }
    
    def cleanup_old_snapshots(self, keep_count: Optional[int] = None) -> int:
        """
        Remove old snapshots, keeping only the most recent ones.
        
        Args:
            keep_count: Number of snapshots to keep (default: max_snapshots)
            
        Returns:
            Number of snapshots removed
        """
        keep = keep_count or self.max_snapshots
        
        if len(self._snapshots) <= keep:
            return 0
        
        # Sort by timestamp (oldest first)
        snapshots = sorted(
            self._snapshots.values(),
            key=lambda s: s.timestamp
        )
        
        # Remove oldest snapshots
        to_remove = snapshots[:-keep]
        removed_count = 0
        
        for snapshot in to_remove:
            try:
                # Remove snapshot files
                snapshot_file = self.snapshots_dir / f"{snapshot.import_id}_before.json"
                meta_file = self.snapshots_dir / f"{snapshot.import_id}_meta.json"
                
                snapshot_file.unlink(missing_ok=True)
                meta_file.unlink(missing_ok=True)
                
                # Remove from index
                del self._snapshots[snapshot.import_id]
                
                removed_count += 1
                
            except Exception as e:
                logger.error(f"Error removing snapshot {snapshot.import_id}: {e}")
        
        if removed_count > 0:
            self._save_history_index()
            logger.info(f"Cleaned up {removed_count} old snapshots")
        
        return removed_count
    
    def export_history(self, output_file: Path) -> bool:
        """
        Export history to a file.
        
        Args:
            output_file: Path to output file
            
        Returns:
            True if export successful
        """
        try:
            history_data = {
                "exported_at": datetime.utcnow().isoformat() + "Z",
                "snapshots": [s.to_dict() for s in self._snapshots.values()],
                "statistics": self.get_statistics()
            }
            
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Exported history to: {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting history: {e}")
            return False
    
    def import_history(self, input_file: Path, merge: bool = True) -> bool:
        """
        Import history from a file.
        
        Args:
            input_file: Path to input file
            merge: If True, merge with existing history; otherwise replace
            
        Returns:
            True if import successful
        """
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                history_data = json.load(f)
            
            if not merge:
                # Clear existing history
                self._snapshots.clear()
            
            # Import snapshots
            for snapshot_dict in history_data.get("snapshots", []):
                snapshot = ImportSnapshot(
                    import_id=snapshot_dict["import_id"],
                    timestamp=snapshot_dict.get("timestamp", ""),
                    file_path=snapshot_dict["file_path"],
                    format_detected=snapshot_dict["format_detected"],
                    status=ImportStatus(snapshot_dict.get("status", "pending")),
                    cards_before=snapshot_dict.get("cards_before", 0),
                    cards_after=snapshot_dict.get("cards_after", 0),
                    cards_added=snapshot_dict.get("cards_added", 0),
                    cards_skipped=snapshot_dict.get("cards_skipped", 0),
                    errors=snapshot_dict.get("errors", []),
                    metadata=snapshot_dict.get("metadata", {})
                )
                self._snapshots[snapshot.import_id] = snapshot
            
            self._save_history_index()
            logger.info(f"Imported history from: {input_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error importing history: {e}")
            return False
    
    def _load_history(self):
        """Load history from disk."""
        # Load index file
        index_file = self.history_dir / "index.json"
        
        if index_file.exists():
            try:
                with open(index_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                for snapshot_id, snapshot_data in index_data.get("snapshots", {}).items():
                    self._snapshots[snapshot_id] = ImportSnapshot(
                        import_id=snapshot_data["import_id"],
                        timestamp=snapshot_data.get("timestamp", ""),
                        file_path=snapshot_data["file_path"],
                        format_detected=snapshot_data["format_detected"],
                        status=ImportStatus(snapshot_data.get("status", "pending")),
                        cards_before=snapshot_data.get("cards_before", 0),
                        cards_after=snapshot_data.get("cards_after", 0),
                        cards_added=snapshot_data.get("cards_added", 0),
                        cards_skipped=snapshot_data.get("cards_skipped", 0),
                        errors=snapshot_data.get("errors", []),
                        metadata=snapshot_data.get("metadata", {})
                    )
                
                logger.info(f"Loaded {len(self._snapshots)} snapshots from history")
                
            except Exception as e:
                logger.error(f"Error loading history index: {e}")
    
    def _save_history_index(self):
        """Save history index to disk."""
        try:
            index_data = {
                "updated_at": datetime.utcnow().isoformat() + "Z",
                "snapshots": {
                    sid: s.to_dict()
                    for sid, s in self._snapshots.items()
                }
            }
            
            index_file = self.history_dir / "index.json"
            with open(index_file, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving history index: {e}")


# Convenience functions
def create_snapshot(
    import_id: str,
    cards_before: List[Dict[str, Any]],
    file_path: str,
    format_detected: str
) -> bool:
    """Create a new import snapshot."""
    history = ImportHistory()
    return history.save_snapshot(import_id, cards_before, file_path, format_detected)


def rollback_import(import_id: str, cards_file: Path) -> int:
    """Rollback an import operation."""
    history = ImportHistory()
    return history.rollback(import_id, cards_file)
