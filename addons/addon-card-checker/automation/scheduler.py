"""
Workflow Scheduler - Time-based workflow scheduling

Provides cron-like scheduling for automated workflow execution.
"""

import asyncio
import uuid
import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger(__name__)


class ScheduleStatus(Enum):
    """Status of a scheduled workflow"""
    ACTIVE = "active"
    PAUSED = "paused"
    EXPIRED = "expired"
    CANCELLED = "cancelled"


@dataclass
class CronExpression:
    """Parsed cron expression"""
    minute: str = "*"
    hour: str = "*"
    day_of_month: str = "*"
    month: str = "*"
    day_of_week: str = "*"
    
    @classmethod
    def parse(cls, expression: str) -> 'CronExpression':
        """
        Parse a cron expression
        
        Format: minute hour day_of_month month day_of_week
        Examples:
            "* * * * *" - Every minute
            "0 * * * *" - Every hour
            "0 0 * * *" - Every day at midnight
            "0 9 * * 1" - Every Monday at 9am
            "*/5 * * * *" - Every 5 minutes
            "0 9-17 * * 1-5" - Every hour 9am-5pm, Mon-Fri
        """
        parts = expression.strip().split()
        if len(parts) != 5:
            raise ValueError(f"Invalid cron expression: {expression}")
        
        return cls(
            minute=parts[0],
            hour=parts[1],
            day_of_month=parts[2],
            month=parts[3],
            day_of_week=parts[4]
        )
    
    def matches(self, dt: datetime) -> bool:
        """Check if a datetime matches this cron expression"""
        return (
            self._matches_field(self.minute, dt.minute, 0, 59) and
            self._matches_field(self.hour, dt.hour, 0, 23) and
            self._matches_field(self.day_of_month, dt.day, 1, 31) and
            self._matches_field(self.month, dt.month, 1, 12) and
            self._matches_field(self.day_of_week, dt.weekday(), 0, 6)
        )
    
    def _matches_field(self, field: str, value: int, min_val: int, max_val: int) -> bool:
        """Check if a value matches a cron field"""
        if field == "*":
            return True
        
        # Handle step values (*/n)
        if field.startswith("*/"):
            step = int(field[2:])
            return value % step == 0
        
        # Handle ranges (n-m)
        if "-" in field and "/" not in field:
            start, end = map(int, field.split("-"))
            return start <= value <= end
        
        # Handle range with step (n-m/s)
        if "-" in field and "/" in field:
            range_part, step = field.split("/")
            start, end = map(int, range_part.split("-"))
            step = int(step)
            return start <= value <= end and (value - start) % step == 0
        
        # Handle lists (n,m,o)
        if "," in field:
            values = [int(v) for v in field.split(",")]
            return value in values
        
        # Handle single value
        return value == int(field)
    
    def next_run(self, after: Optional[datetime] = None) -> datetime:
        """Calculate the next run time after a given datetime"""
        if after is None:
            after = datetime.now()
        
        # Start from the next minute
        candidate = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
        
        # Search for next matching time (limit to prevent infinite loop)
        for _ in range(525600):  # Max 1 year of minutes
            if self.matches(candidate):
                return candidate
            candidate += timedelta(minutes=1)
        
        raise ValueError("Could not find next run time within 1 year")
    
    def to_string(self) -> str:
        return f"{self.minute} {self.hour} {self.day_of_month} {self.month} {self.day_of_week}"


@dataclass
class ScheduledWorkflow:
    """A scheduled workflow execution"""
    id: str
    workflow_id: str
    cron: CronExpression
    status: ScheduleStatus = ScheduleStatus.ACTIVE
    context: Dict[str, Any] = field(default_factory=dict)
    
    # Limits
    max_runs: Optional[int] = None
    expires_at: Optional[datetime] = None
    
    # Stats
    run_count: int = 0
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    last_result: Optional[Dict[str, Any]] = None
    
    # Metadata
    name: Optional[str] = None
    description: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if self.next_run is None and self.status == ScheduleStatus.ACTIVE:
            self.next_run = self.cron.next_run()
    
    def can_run(self) -> bool:
        """Check if the schedule can still run"""
        if self.status != ScheduleStatus.ACTIVE:
            return False
        
        if self.max_runs is not None and self.run_count >= self.max_runs:
            return False
        
        if self.expires_at and datetime.now() > self.expires_at:
            return False
        
        return True
    
    def record_run(self, result: Dict[str, Any]) -> None:
        """Record a run execution"""
        self.run_count += 1
        self.last_run = datetime.now()
        self.last_result = result
        
        if self.can_run():
            self.next_run = self.cron.next_run()
        else:
            self.status = ScheduleStatus.EXPIRED
            self.next_run = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'workflow_id': self.workflow_id,
            'cron': self.cron.to_string(),
            'status': self.status.value,
            'name': self.name,
            'description': self.description,
            'run_count': self.run_count,
            'max_runs': self.max_runs,
            'last_run': self.last_run.isoformat() if self.last_run else None,
            'next_run': self.next_run.isoformat() if self.next_run else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'created_at': self.created_at.isoformat()
        }


class WorkflowScheduler:
    """
    Scheduler for time-based workflow execution
    
    Uses cron expressions to schedule workflow runs.
    """
    
    def __init__(self, workflow_engine=None):
        """
        Initialize the scheduler
        
        Args:
            workflow_engine: WorkflowEngine instance for executing workflows
        """
        self._schedules: Dict[str, ScheduledWorkflow] = {}
        self._workflow_engine = workflow_engine
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._check_interval = 60  # Check every minute
        self._hooks: Dict[str, List[Callable]] = {
            'on_scheduled_run': [],
            'on_schedule_complete': [],
            'on_schedule_error': [],
        }
        logger.info("WorkflowScheduler initialized")
    
    def set_workflow_engine(self, engine) -> None:
        """Set the workflow engine"""
        self._workflow_engine = engine
    
    def register_hook(self, event: str, callback: Callable) -> None:
        """Register a hook callback"""
        if event in self._hooks:
            self._hooks[event].append(callback)
    
    def schedule_workflow(
        self,
        workflow_id: str,
        cron: str,
        context: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        description: Optional[str] = None,
        max_runs: Optional[int] = None,
        expires_at: Optional[datetime] = None
    ) -> str:
        """
        Schedule a workflow for execution
        
        Args:
            workflow_id: ID of the workflow to run
            cron: Cron expression (e.g., "0 */2 * * *" for every 2 hours)
            context: Context to pass to workflow execution
            name: Optional name for the schedule
            description: Optional description
            max_runs: Maximum number of times to run (None = unlimited)
            expires_at: When the schedule expires
            
        Returns:
            schedule_id: Unique identifier for the schedule
        """
        schedule_id = str(uuid.uuid4())[:8]
        
        try:
            cron_expr = CronExpression.parse(cron)
        except ValueError as e:
            raise ValueError(f"Invalid cron expression: {e}")
        
        schedule = ScheduledWorkflow(
            id=schedule_id,
            workflow_id=workflow_id,
            cron=cron_expr,
            context=context or {},
            name=name or f"schedule_{schedule_id}",
            description=description,
            max_runs=max_runs,
            expires_at=expires_at
        )
        
        self._schedules[schedule_id] = schedule
        
        logger.info(
            f"Scheduled workflow {workflow_id} as {schedule_id} "
            f"(cron: {cron}, next run: {schedule.next_run})"
        )
        
        return schedule_id
    
    def get_scheduled(self, status: Optional[ScheduleStatus] = None) -> List[Dict[str, Any]]:
        """
        Get all scheduled workflows
        
        Args:
            status: Optional status filter
            
        Returns:
            List of schedule details
        """
        schedules = list(self._schedules.values())
        
        if status:
            schedules = [s for s in schedules if s.status == status]
        
        # Sort by next run time
        schedules.sort(key=lambda s: s.next_run or datetime.max)
        
        return [s.to_dict() for s in schedules]
    
    def get_schedule(self, schedule_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific schedule"""
        schedule = self._schedules.get(schedule_id)
        return schedule.to_dict() if schedule else None
    
    def cancel_scheduled(self, schedule_id: str) -> bool:
        """
        Cancel a scheduled workflow
        
        Returns:
            True if cancelled, False if not found
        """
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            return False
        
        schedule.status = ScheduleStatus.CANCELLED
        schedule.next_run = None
        
        logger.info(f"Cancelled schedule {schedule_id}")
        return True
    
    def pause_schedule(self, schedule_id: str) -> bool:
        """Pause a schedule"""
        schedule = self._schedules.get(schedule_id)
        if not schedule or schedule.status != ScheduleStatus.ACTIVE:
            return False
        
        schedule.status = ScheduleStatus.PAUSED
        logger.info(f"Paused schedule {schedule_id}")
        return True
    
    def resume_schedule(self, schedule_id: str) -> bool:
        """Resume a paused schedule"""
        schedule = self._schedules.get(schedule_id)
        if not schedule or schedule.status != ScheduleStatus.PAUSED:
            return False
        
        schedule.status = ScheduleStatus.ACTIVE
        schedule.next_run = schedule.cron.next_run()
        logger.info(f"Resumed schedule {schedule_id}")
        return True
    
    def update_schedule(
        self,
        schedule_id: str,
        cron: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        max_runs: Optional[int] = None,
        expires_at: Optional[datetime] = None
    ) -> bool:
        """Update a schedule's configuration"""
        schedule = self._schedules.get(schedule_id)
        if not schedule:
            return False
        
        if cron:
            schedule.cron = CronExpression.parse(cron)
            if schedule.status == ScheduleStatus.ACTIVE:
                schedule.next_run = schedule.cron.next_run()
        
        if context is not None:
            schedule.context = context
        
        if max_runs is not None:
            schedule.max_runs = max_runs
        
        if expires_at is not None:
            schedule.expires_at = expires_at
        
        logger.info(f"Updated schedule {schedule_id}")
        return True
    
    def delete_schedule(self, schedule_id: str) -> bool:
        """Delete a schedule"""
        if schedule_id in self._schedules:
            del self._schedules[schedule_id]
            logger.info(f"Deleted schedule {schedule_id}")
            return True
        return False
    
    async def start(self) -> None:
        """Start the scheduler loop"""
        if self._running:
            logger.warning("Scheduler already running")
            return
        
        self._running = True
        self._task = asyncio.create_task(self._scheduler_loop())
        logger.info("Scheduler started")
    
    async def stop(self) -> None:
        """Stop the scheduler loop"""
        self._running = False
        
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        
        logger.info("Scheduler stopped")
    
    async def _scheduler_loop(self) -> None:
        """Main scheduler loop"""
        while self._running:
            try:
                await self._check_schedules()
                await asyncio.sleep(self._check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                await asyncio.sleep(self._check_interval)
    
    async def _check_schedules(self) -> None:
        """Check all schedules and run due workflows"""
        now = datetime.now()
        
        for schedule in list(self._schedules.values()):
            if not schedule.can_run():
                continue
            
            if schedule.next_run and schedule.next_run <= now:
                await self._run_scheduled(schedule)
    
    async def _run_scheduled(self, schedule: ScheduledWorkflow) -> None:
        """Execute a scheduled workflow"""
        logger.info(f"Running scheduled workflow {schedule.workflow_id} (schedule: {schedule.id})")
        
        # Trigger pre-run hook
        for hook in self._hooks.get('on_scheduled_run', []):
            try:
                if asyncio.iscoroutinefunction(hook):
                    await hook(schedule)
                else:
                    hook(schedule)
            except Exception as e:
                logger.error(f"Hook error: {e}")
        
        result = {'success': False, 'error': None}
        
        try:
            if self._workflow_engine:
                result = await self._workflow_engine.execute_workflow(
                    schedule.workflow_id,
                    context=schedule.context.copy()
                )
            else:
                # Simulate execution
                logger.info(f"Would execute workflow {schedule.workflow_id}")
                result = {'success': True, 'simulated': True}
            
            # Trigger completion hook
            for hook in self._hooks.get('on_schedule_complete', []):
                try:
                    if asyncio.iscoroutinefunction(hook):
                        await hook(schedule, result)
                    else:
                        hook(schedule, result)
                except Exception as e:
                    logger.error(f"Hook error: {e}")
                    
        except Exception as e:
            logger.error(f"Scheduled workflow {schedule.workflow_id} failed: {e}")
            result = {'success': False, 'error': str(e)}
            
            # Trigger error hook
            for hook in self._hooks.get('on_schedule_error', []):
                try:
                    if asyncio.iscoroutinefunction(hook):
                        await hook(schedule, e)
                    else:
                        hook(schedule, e)
                except Exception as he:
                    logger.error(f"Hook error: {he}")
        
        schedule.record_run(result)
    
    def get_next_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get the next scheduled runs across all schedules"""
        upcoming = []
        
        for schedule in self._schedules.values():
            if schedule.can_run() and schedule.next_run:
                upcoming.append({
                    'schedule_id': schedule.id,
                    'workflow_id': schedule.workflow_id,
                    'name': schedule.name,
                    'next_run': schedule.next_run.isoformat(),
                    'cron': schedule.cron.to_string()
                })
        
        # Sort by next run time
        upcoming.sort(key=lambda x: x['next_run'])
        
        return upcoming[:limit]
    
    def get_run_history(
        self,
        schedule_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Get run history for schedules"""
        history = []
        
        schedules = [self._schedules[schedule_id]] if schedule_id else self._schedules.values()
        
        for schedule in schedules:
            if schedule.last_run:
                history.append({
                    'schedule_id': schedule.id,
                    'workflow_id': schedule.workflow_id,
                    'name': schedule.name,
                    'last_run': schedule.last_run.isoformat(),
                    'run_count': schedule.run_count,
                    'last_result': schedule.last_result
                })
        
        # Sort by last run descending
        history.sort(key=lambda x: x['last_run'], reverse=True)
        
        return history[:limit]
    
    @property
    def is_running(self) -> bool:
        """Check if scheduler is running"""
        return self._running
    
    def get_stats(self) -> Dict[str, Any]:
        """Get scheduler statistics"""
        total = len(self._schedules)
        active = sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.ACTIVE)
        paused = sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.PAUSED)
        expired = sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.EXPIRED)
        cancelled = sum(1 for s in self._schedules.values() if s.status == ScheduleStatus.CANCELLED)
        
        total_runs = sum(s.run_count for s in self._schedules.values())
        
        return {
            'running': self._running,
            'total_schedules': total,
            'active': active,
            'paused': paused,
            'expired': expired,
            'cancelled': cancelled,
            'total_runs': total_runs
        }
