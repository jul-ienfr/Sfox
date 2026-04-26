"""
Import Queue - Asynchronous job queue for card imports.
Manages import jobs with status tracking and progress reporting.
"""

import uuid
import logging
import threading
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from queue import Queue, Empty
import time

logger = logging.getLogger("addon-card-checker.import_queue")


class ImportJobStatus(Enum):
    """Status of an import job."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ImportJob:
    """An import job in the queue."""
    job_id: str
    file_path: str
    status: ImportJobStatus = ImportJobStatus.PENDING
    progress: float = 0.0  # 0.0 to 1.0
    imported: int = 0
    skipped: int = 0
    failed: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    dry_run: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'job_id': self.job_id,
            'file_path': self.file_path,
            'status': self.status.value,
            'progress': round(self.progress, 3),
            'imported': self.imported,
            'skipped': self.skipped,
            'failed': self.failed,
            'errors': self.errors,
            'warnings': self.warnings,
            'created_at': self.created_at.isoformat() + 'Z' if self.created_at else None,
            'started_at': self.started_at.isoformat() + 'Z' if self.started_at else None,
            'completed_at': self.completed_at.isoformat() + 'Z' if self.completed_at else None,
            'metadata': self.metadata,
            'dry_run': self.dry_run
        }


class ImportQueue:
    """
    Asynchronous job queue for card imports.
    
    Features:
    - Thread-safe job queue
    - Progress tracking
    - Status management
    - Callback support
    - Worker thread management
    """

    def __init__(self, max_workers: int = 2):
        """
        Initialize ImportQueue.
        
        Args:
            max_workers: Maximum number of worker threads
        """
        self.max_workers = max_workers
        self._jobs: Dict[str, ImportJob] = {}
        self._queue: Queue = Queue()
        self._workers: List[threading.Thread] = []
        self._running = False
        self._lock = threading.Lock()
        self._progress_callbacks: Dict[str, List[Callable]] = {}

    def submit(
        self,
        file_path: str,
        dry_run: bool = False,
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Submit a new import job.
        
        Args:
            file_path: Path to the file to import
            dry_run: If True, analyze without importing
            metadata: Optional metadata for the job
            
        Returns:
            Job ID
        """
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        
        job = ImportJob(
            job_id=job_id,
            file_path=file_path,
            dry_run=dry_run,
            metadata=metadata or {}
        )
        
        with self._lock:
            self._jobs[job_id] = job
        
        self._queue.put(job_id)
        
        return job_id

    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get the status of a job.
        
        Args:
            job_id: Job ID
            
        Returns:
            Job status dictionary or None if not found
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                return job.to_dict()
        return None

    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a pending job.
        
        Args:
            job_id: Job ID
            
        Returns:
            True if cancelled
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status == ImportJobStatus.PENDING:
                job.status = ImportJobStatus.CANCELLED
                return True
        return False

    def list_jobs(
        self,
        status: Optional[ImportJobStatus] = None
    ) -> List[Dict[str, Any]]:
        """
        List all jobs, optionally filtered by status.
        
        Args:
            status: Optional status filter
            
        Returns:
            List of job dictionaries
        """
        with self._lock:
            jobs = list(self._jobs.values())
        
        if status:
            jobs = [j for j in jobs if j.status == status]
        
        return [j.to_dict() for j in jobs]

    def add_progress_callback(
        self,
        job_id: str,
        callback: Callable[[str, float, Dict[str, Any]], None]
    ) -> None:
        """
        Add a progress callback for a job.
        
        Args:
            job_id: Job ID
            callback: Callback function(job_id, progress, metadata)
        """
        if job_id not in self._progress_callbacks:
            self._progress_callbacks[job_id] = []
        self._progress_callbacks[job_id].append(callback)

    def start_worker(self, process_func: Callable[[ImportJob], ImportJob]) -> None:
        """
        Start the worker thread.
        
        Args:
            process_func: Function to process each job
        """
        if self._running:
            return
        
        self._running = True
        
        for i in range(self.max_workers):
            worker = threading.Thread(
                target=self._worker_loop,
                args=(process_func,),
                daemon=True,
                name=f"ImportWorker-{i}"
            )
            worker.start()
            self._workers.append(worker)

    def stop_worker(self) -> None:
        """Stop all worker threads."""
        self._running = False
        
        for worker in self._workers:
            worker.join(timeout=5)
        
        self._workers.clear()

    def _worker_loop(self, process_func: Callable[[ImportJob], ImportJob]) -> None:
        """Worker thread loop."""
        while self._running:
            try:
                job_id = self._queue.get(timeout=1)
                
                with self._lock:
                    job = self._jobs.get(job_id)
                
                if not job or job.status == ImportJobStatus.CANCELLED:
                    continue
                
                # Update status
                job.status = ImportJobStatus.RUNNING
                job.started_at = datetime.utcnow()
                self._notify_progress(job_id, 0.0)
                
                try:
                    # Process the job
                    result = process_func(job)
                    
                    # Update with result
                    job.status = ImportJobStatus.COMPLETED
                    job.imported = result.imported
                    job.skipped = result.skipped
                    job.failed = result.failed
                    job.errors = result.errors
                    job.warnings = result.warnings
                    job.progress = 1.0
                    
                except Exception as e:
                    logger.error(f"Error processing job {job_id}: {e}")
                    job.status = ImportJobStatus.FAILED
                    job.errors.append(str(e))
                
                finally:
                    job.completed_at = datetime.utcnow()
                    self._notify_progress(job_id, job.progress)
                
            except Empty:
                continue
            except Exception as e:
                logger.error(f"Worker error: {e}")

    def _notify_progress(self, job_id: str, progress: float) -> None:
        """Notify progress callbacks."""
        if job_id in self._progress_callbacks:
            for callback in self._progress_callbacks[job_id]:
                try:
                    callback(job_id, progress, self.get_job_status(job_id))
                except Exception as e:
                    logger.error(f"Callback error: {e}")

    def update_progress(
        self,
        job_id: str,
        progress: float,
        imported: int = 0,
        skipped: int = 0,
        failed: int = 0
    ) -> None:
        """
        Update job progress (called from process_func).
        
        Args:
            job_id: Job ID
            progress: Progress (0.0 to 1.0)
            imported: Number imported
            skipped: Number skipped
            failed: Number failed
        """
        with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.progress = max(0.0, min(1.0, progress))
                job.imported = imported
                job.skipped = skipped
                job.failed = failed
        
        self._notify_progress(job_id, progress)

    def clear_completed(self, older_than_hours: int = 24) -> int:
        """
        Clear completed jobs older than specified hours.
        
        Args:
            older_than_hours: Age in hours
            
        Returns:
            Number of jobs cleared
        """
        cutoff = datetime.utcnow() - timedelta(hours=older_than_hours)
        
        with self._lock:
            to_remove = [
                job_id for job_id, job in self._jobs.items()
                if job.completed_at and job.completed_at < cutoff
            ]
            
            for job_id in to_remove:
                del self._jobs[job_id]
                if job_id in self._progress_callbacks:
                    del self._progress_callbacks[job_id]
        
        return len(to_remove)


# Convenience functions
def submit_import_job(
    file_path: str,
    dry_run: bool = False,
    queue: Optional[ImportQueue] = None
) -> str:
    """
    Convenience function to submit an import job.
    
    Args:
        file_path: Path to the file
        dry_run: Dry run flag
        queue: ImportQueue instance (creates default if None)
        
    Returns:
        Job ID
    """
    if queue is None:
        queue = ImportQueue()
    return queue.submit(file_path, dry_run)


def get_job_status(job_id: str, queue: Optional[ImportQueue] = None) -> Optional[Dict[str, Any]]:
    """
    Convenience function to get job status.
    
    Args:
        job_id: Job ID
        queue: ImportQueue instance
        
    Returns:
        Job status or None
    """
    if queue is None:
        queue = ImportQueue()
    return queue.get_job_status(job_id)
