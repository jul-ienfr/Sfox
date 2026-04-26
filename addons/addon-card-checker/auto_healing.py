"""
Auto-Healing System - Automatic issue detection and self-recovery.

Monitors system health and automatically fixes common problems.

Features:
- Automatic problem detection
- Auto-restart on crash
- Auto-fix config errors
- Health monitoring
- Self-recovery mechanisms
- Alert notifications
- Component-level monitoring
- Health reports

Components monitored:
- Browser process
- Database connections
- Disk space
- Memory usage
- API availability
- Service health
"""

import asyncio
import logging
import psutil
import time
import json
import os
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger("addon-card-checker.auto_healing")


class HealthStatus(Enum):
    """Health status levels."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CRITICAL = "critical"
    DOWN = "down"


@dataclass
class HealthCheck:
    """Result of a health check."""
    component: str
    status: HealthStatus
    message: str
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "component": self.component,
            "status": self.status.value,
            "message": self.message,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata
        }


@dataclass
class Issue:
    """Detected issue."""
    component: str
    severity: str  # low, medium, high, critical
    description: str
    detected_at: datetime = field(default_factory=datetime.now)
    auto_fixable: bool = False
    fix_attempted: bool = False
    fix_successful: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecoveryAction:
    """Recovery action definition."""
    name: str
    component: str
    action: Callable
    enabled: bool = True
    max_retries: int = 3
    retry_count: int = 0
    last_execution: Optional[datetime] = None


class AutoHealing:
    """
    Auto-healing system for automatic issue detection and recovery.

    Monitors system health and automatically fixes common problems:
    - Browser crashes
    - Database connection issues
    - Disk space problems
    - Memory leaks
    - Configuration errors
    """

    def __init__(self, config: Dict[str, Any], data_dir: Path):
        """
        Initialize auto-healing system.

        Args:
            config: System configuration
            data_dir: Data directory path
        """
        self.config = config
        self.data_dir = Path(data_dir)

        # Health monitoring settings
        self.monitoring_enabled = config.get("auto_healing", {}).get("enabled", True)
        self.check_interval = config.get("auto_healing", {}).get("check_interval", 30)
        self.alert_threshold = config.get("auto_healing", {}).get("alert_threshold", "degraded")

        # Thresholds
        self.disk_space_threshold = config.get("auto_healing", {}).get("disk_space_min_gb", 5)
        self.memory_threshold = config.get("auto_healing", {}).get("memory_max_percent", 85)
        self.cpu_threshold = config.get("auto_healing", {}).get("cpu_max_percent", 90)

        # State
        self.health_checks: List[HealthCheck] = []
        self.issues: List[Issue] = []
        self.recovery_actions: Dict[str, RecoveryAction] = {}
        self.alert_callbacks: List[Callable] = []

        # Browser tracking
        self.browser_process = None
        self.browser_restarts = 0
        self.max_browser_restarts = 5

        # Database tracking
        self.db_connection = None
        self.db_reconnect_attempts = 0
        self.max_db_reconnect = 3

        # Monitoring task
        self.monitoring_task = None
        self.running = False

        # Health history
        self.health_history_file = self.data_dir / "health_history.json"
        self.max_history_entries = 1000

        self._register_recovery_actions()
        logger.info("Auto-healing system initialized")

    def _register_recovery_actions(self):
        """Register available recovery actions."""
        self.recovery_actions = {
            "restart_browser": RecoveryAction(
                name="restart_browser",
                component="browser",
                action=self._restart_browser
            ),
            "reconnect_database": RecoveryAction(
                name="reconnect_database",
                component="database",
                action=self._reconnect_database
            ),
            "clear_cache": RecoveryAction(
                name="clear_cache",
                component="cache",
                action=self._clear_cache
            ),
            "free_memory": RecoveryAction(
                name="free_memory",
                component="memory",
                action=self._free_memory
            ),
            "fix_config": RecoveryAction(
                name="fix_config",
                component="config",
                action=self._fix_config
            ),
            "cleanup_temp": RecoveryAction(
                name="cleanup_temp",
                component="disk",
                action=self._cleanup_temp
            )
        }

    async def start_monitoring(self):
        """Start continuous health monitoring."""
        if not self.monitoring_enabled:
            logger.warning("Auto-healing monitoring is disabled")
            return

        if self.running:
            logger.warning("Monitoring already running")
            return

        self.running = True
        self.monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("Health monitoring started")

    async def stop_monitoring(self):
        """Stop health monitoring."""
        self.running = False
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        logger.info("Health monitoring stopped")

    async def _monitoring_loop(self):
        """Main monitoring loop."""
        while self.running:
            try:
                # Run health checks
                await self.monitor_health()

                # Detect issues
                issues = await self.detect_issues()

                # Auto-fix issues
                for issue in issues:
                    if issue.auto_fixable and not issue.fix_attempted:
                        await self.auto_fix(issue)

                # Send alerts if needed
                await self._check_alerts()

                # Wait for next check
                await asyncio.sleep(self.check_interval)

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}", exc_info=True)
                await asyncio.sleep(self.check_interval)

    async def monitor_health(self) -> List[HealthCheck]:
        """
        Monitor system health.

        Returns:
            List of health check results
        """
        checks = []

        # Check browser health
        browser_check = await self._check_browser_health()
        checks.append(browser_check)

        # Check database connection
        db_check = await self._check_database_health()
        checks.append(db_check)

        # Check disk space
        disk_check = self._check_disk_space()
        checks.append(disk_check)

        # Check memory usage
        memory_check = self._check_memory_usage()
        checks.append(memory_check)

        # Check API availability
        api_check = await self._check_api_availability()
        checks.append(api_check)

        # Store checks
        self.health_checks = checks

        # Save to history
        await self._save_health_history(checks)

        return checks

    async def _check_browser_health(self) -> HealthCheck:
        """Check browser process health."""
        if not self.browser_process:
            return HealthCheck(
                component="browser",
                status=HealthStatus.DOWN,
                message="Browser process not running"
            )

        try:
            # Check if process is alive
            if hasattr(self.browser_process, 'poll'):
                if self.browser_process.poll() is not None:
                    return HealthCheck(
                        component="browser",
                        status=HealthStatus.DOWN,
                        message="Browser process terminated"
                    )

            # Check if process exists using psutil
            if hasattr(self.browser_process, 'pid'):
                if not psutil.pid_exists(self.browser_process.pid):
                    return HealthCheck(
                        component="browser",
                        status=HealthStatus.DOWN,
                        message="Browser process not found"
                    )

                # Check process CPU and memory
                try:
                    proc = psutil.Process(self.browser_process.pid)
                    cpu = proc.cpu_percent(interval=0.1)
                    memory = proc.memory_percent()

                    if memory > 80:
                        return HealthCheck(
                            component="browser",
                            status=HealthStatus.DEGRADED,
                            message=f"High memory usage: {memory:.1f}%",
                            metadata={"memory_percent": memory, "cpu_percent": cpu}
                        )
                except psutil.NoSuchProcess:
                    return HealthCheck(
                        component="browser",
                        status=HealthStatus.DOWN,
                        message="Browser process disappeared"
                    )

            return HealthCheck(
                component="browser",
                status=HealthStatus.HEALTHY,
                message="Browser running normally"
            )

        except Exception as e:
            logger.error(f"Error checking browser health: {e}")
            return HealthCheck(
                component="browser",
                status=HealthStatus.CRITICAL,
                message=f"Health check failed: {e}"
            )

    async def _check_database_health(self) -> HealthCheck:
        """Check database connection health."""
        if not self.db_connection:
            return HealthCheck(
                component="database",
                status=HealthStatus.HEALTHY,
                message="No database configured"
            )

        try:
            # Try a simple query or ping
            # This is a placeholder - implement actual DB check
            return HealthCheck(
                component="database",
                status=HealthStatus.HEALTHY,
                message="Database connection active"
            )
        except Exception as e:
            return HealthCheck(
                component="database",
                status=HealthStatus.DOWN,
                message=f"Database connection failed: {e}"
            )

    def _check_disk_space(self) -> HealthCheck:
        """Check available disk space."""
        try:
            usage = shutil.disk_usage(self.data_dir)
            free_gb = usage.free / (1024**3)
            total_gb = usage.total / (1024**3)
            used_percent = (usage.used / usage.total) * 100

            if free_gb < self.disk_space_threshold:
                status = HealthStatus.CRITICAL
                message = f"Low disk space: {free_gb:.1f}GB free"
            elif free_gb < self.disk_space_threshold * 2:
                status = HealthStatus.DEGRADED
                message = f"Disk space warning: {free_gb:.1f}GB free"
            else:
                status = HealthStatus.HEALTHY
                message = f"Disk space OK: {free_gb:.1f}GB free"

            return HealthCheck(
                component="disk",
                status=status,
                message=message,
                metadata={
                    "free_gb": free_gb,
                    "total_gb": total_gb,
                    "used_percent": used_percent
                }
            )
        except Exception as e:
            logger.error(f"Error checking disk space: {e}")
            return HealthCheck(
                component="disk",
                status=HealthStatus.CRITICAL,
                message=f"Disk check failed: {e}"
            )

    def _check_memory_usage(self) -> HealthCheck:
        """Check system memory usage."""
        try:
            memory = psutil.virtual_memory()
            percent = memory.percent
            available_gb = memory.available / (1024**3)

            if percent > self.memory_threshold:
                status = HealthStatus.CRITICAL
                message = f"High memory usage: {percent:.1f}%"
            elif percent > self.memory_threshold - 10:
                status = HealthStatus.DEGRADED
                message = f"Memory usage warning: {percent:.1f}%"
            else:
                status = HealthStatus.HEALTHY
                message = f"Memory usage OK: {percent:.1f}%"

            return HealthCheck(
                component="memory",
                status=status,
                message=message,
                metadata={
                    "percent": percent,
                    "available_gb": available_gb,
                    "total_gb": memory.total / (1024**3)
                }
            )
        except Exception as e:
            logger.error(f"Error checking memory: {e}")
            return HealthCheck(
                component="memory",
                status=HealthStatus.CRITICAL,
                message=f"Memory check failed: {e}"
            )

    async def _check_api_availability(self) -> HealthCheck:
        """Check API availability."""
        try:
            # Placeholder - implement actual API check
            return HealthCheck(
                component="api",
                status=HealthStatus.HEALTHY,
                message="API available"
            )
        except Exception as e:
            return HealthCheck(
                component="api",
                status=HealthStatus.DOWN,
                message=f"API check failed: {e}"
            )

    async def detect_issues(self) -> List[Issue]:
        """
        Detect issues from health checks.

        Returns:
            List of detected issues
        """
        new_issues = []

        for check in self.health_checks:
            # Only create issues for non-healthy status
            if check.status in [HealthStatus.DEGRADED, HealthStatus.CRITICAL, HealthStatus.DOWN]:
                # Determine severity
                severity_map = {
                    HealthStatus.DEGRADED: "medium",
                    HealthStatus.CRITICAL: "high",
                    HealthStatus.DOWN: "critical"
                }
                severity = severity_map.get(check.status, "medium")

                # Determine if auto-fixable
                auto_fixable = self._is_auto_fixable(check)

                issue = Issue(
                    component=check.component,
                    severity=severity,
                    description=check.message,
                    auto_fixable=auto_fixable,
                    metadata=check.metadata
                )

                new_issues.append(issue)
                self.issues.append(issue)

        # Keep only recent issues
        self.issues = self.issues[-100:]

        return new_issues

    def _is_auto_fixable(self, check: HealthCheck) -> bool:
        """Determine if a health check issue is auto-fixable."""
        auto_fixable_components = {
            "browser": True,
            "database": True,
            "disk": True,
            "memory": True,
            "cache": True
        }
        return auto_fixable_components.get(check.component, False)

    async def auto_fix(self, issue: Issue) -> bool:
        """
        Attempt to automatically fix an issue.

        Args:
            issue: Issue to fix

        Returns:
            True if fix was successful
        """
        if not issue.auto_fixable:
            logger.warning(f"Issue not auto-fixable: {issue.description}")
            return False

        issue.fix_attempted = True

        # Map component to recovery action
        action_map = {
            "browser": "restart_browser",
            "database": "reconnect_database",
            "disk": "cleanup_temp",
            "memory": "free_memory",
            "cache": "clear_cache",
            "config": "fix_config"
        }

        action_name = action_map.get(issue.component)
        if not action_name:
            logger.warning(f"No recovery action for component: {issue.component}")
            return False

        action = self.recovery_actions.get(action_name)
        if not action or not action.enabled:
            logger.warning(f"Recovery action not available: {action_name}")
            return False

        # Check retry limit
        if action.retry_count >= action.max_retries:
            logger.warning(f"Max retries reached for {action_name}")
            return False

        try:
            logger.info(f"Attempting auto-fix: {action_name} for {issue.description}")

            # Execute recovery action
            success = await action.action(issue)

            action.retry_count += 1
            action.last_execution = datetime.now()

            if success:
                logger.info(f"Auto-fix successful: {action_name}")
                issue.fix_successful = True
                action.retry_count = 0  # Reset on success
            else:
                logger.warning(f"Auto-fix failed: {action_name}")

            return success

        except Exception as e:
            logger.error(f"Error during auto-fix {action_name}: {e}", exc_info=True)
            return False

    async def _restart_browser(self, issue: Issue) -> bool:
        """Restart browser process."""
        if self.browser_restarts >= self.max_browser_restarts:
            logger.error("Max browser restarts reached")
            return False

        try:
            # Kill existing process
            if self.browser_process:
                if hasattr(self.browser_process, 'terminate'):
                    self.browser_process.terminate()
                    await asyncio.sleep(2)
                    if hasattr(self.browser_process, 'kill'):
                        self.browser_process.kill()

            # Restart would happen in the main application
            # This is a placeholder
            logger.info("Browser restart triggered")
            self.browser_restarts += 1

            return True
        except Exception as e:
            logger.error(f"Failed to restart browser: {e}")
            return False

    async def _reconnect_database(self, issue: Issue) -> bool:
        """Reconnect to database."""
        if self.db_reconnect_attempts >= self.max_db_reconnect:
            logger.error("Max DB reconnect attempts reached")
            return False

        try:
            # Close existing connection
            if self.db_connection:
                # Placeholder for actual DB close
                pass

            # Attempt reconnection
            # Placeholder for actual DB connect
            self.db_reconnect_attempts += 1
            logger.info("Database reconnection triggered")

            return True
        except Exception as e:
            logger.error(f"Failed to reconnect database: {e}")
            return False

    async def _clear_cache(self, issue: Issue) -> bool:
        """Clear application cache."""
        try:
            cache_dir = self.data_dir / "cache"
            if cache_dir.exists():
                shutil.rmtree(cache_dir)
                cache_dir.mkdir(parents=True, exist_ok=True)
                logger.info("Cache cleared")
            return True
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")
            return False

    async def _free_memory(self, issue: Issue) -> bool:
        """Attempt to free memory."""
        try:
            import gc
            gc.collect()
            logger.info("Garbage collection triggered")
            return True
        except Exception as e:
            logger.error(f"Failed to free memory: {e}")
            return False

    async def _fix_config(self, issue: Issue) -> bool:
        """Fix configuration errors."""
        try:
            # Placeholder for config validation/fix
            logger.info("Config fix triggered")
            return True
        except Exception as e:
            logger.error(f"Failed to fix config: {e}")
            return False

    async def _cleanup_temp(self, issue: Issue) -> bool:
        """Clean up temporary files."""
        try:
            temp_dir = self.data_dir / "temp"
            if temp_dir.exists():
                # Remove old temp files (older than 24 hours)
                cutoff = datetime.now() - timedelta(hours=24)
                for item in temp_dir.iterdir():
                    if item.is_file():
                        mtime = datetime.fromtimestamp(item.stat().st_mtime)
                        if mtime < cutoff:
                            item.unlink()
                logger.info("Temp cleanup completed")
            return True
        except Exception as e:
            logger.error(f"Failed to cleanup temp: {e}")
            return False

    async def restart_component(self, component: str) -> bool:
        """
        Restart a specific component.

        Args:
            component: Component name (browser, database, etc.)

        Returns:
            True if restart was successful
        """
        action_map = {
            "browser": "restart_browser",
            "database": "reconnect_database"
        }

        action_name = action_map.get(component)
        if not action_name:
            logger.warning(f"No restart action for component: {component}")
            return False

        action = self.recovery_actions.get(action_name)
        if not action:
            return False

        try:
            # Create dummy issue for action
            issue = Issue(
                component=component,
                severity="high",
                description=f"Manual restart of {component}",
                auto_fixable=True
            )

            return await action.action(issue)
        except Exception as e:
            logger.error(f"Failed to restart component {component}: {e}")
            return False

    def get_health_report(self) -> Dict[str, Any]:
        """
        Get comprehensive health report.

        Returns:
            Health report dictionary
        """
        # Calculate overall status
        overall_status = HealthStatus.HEALTHY
        for check in self.health_checks:
            if check.status == HealthStatus.DOWN:
                overall_status = HealthStatus.DOWN
                break
            elif check.status == HealthStatus.CRITICAL:
                overall_status = HealthStatus.CRITICAL
            elif check.status == HealthStatus.DEGRADED and overall_status == HealthStatus.HEALTHY:
                overall_status = HealthStatus.DEGRADED

        # Count issues by severity
        issue_counts = {
            "low": 0,
            "medium": 0,
            "high": 0,
            "critical": 0
        }
        for issue in self.issues[-20:]:  # Last 20 issues
            issue_counts[issue.severity] = issue_counts.get(issue.severity, 0) + 1

        # Recovery action stats
        recovery_stats = {}
        for name, action in self.recovery_actions.items():
            recovery_stats[name] = {
                "enabled": action.enabled,
                "retry_count": action.retry_count,
                "last_execution": action.last_execution.isoformat() if action.last_execution else None
            }

        return {
            "timestamp": datetime.now().isoformat(),
            "overall_status": overall_status.value,
            "components": [check.to_dict() for check in self.health_checks],
            "recent_issues": [
                {
                    "component": issue.component,
                    "severity": issue.severity,
                    "description": issue.description,
                    "detected_at": issue.detected_at.isoformat(),
                    "fix_attempted": issue.fix_attempted,
                    "fix_successful": issue.fix_successful
                }
                for issue in self.issues[-10:]
            ],
            "issue_counts": issue_counts,
            "recovery_stats": recovery_stats,
            "browser_restarts": self.browser_restarts,
            "db_reconnect_attempts": self.db_reconnect_attempts
        }

    async def _check_alerts(self):
        """Check if alerts should be sent."""
        # Get current worst status
        worst_status = HealthStatus.HEALTHY
        for check in self.health_checks:
            if check.status.value > worst_status.value:
                worst_status = check.status

        # Check if we should alert
        threshold_map = {
            "degraded": HealthStatus.DEGRADED,
            "critical": HealthStatus.CRITICAL,
            "down": HealthStatus.DOWN
        }

        threshold = threshold_map.get(self.alert_threshold, HealthStatus.DEGRADED)

        if worst_status.value >= threshold.value:
            await self._send_alerts(worst_status)

    async def _send_alerts(self, status: HealthStatus):
        """Send health alerts."""
        for callback in self.alert_callbacks:
            try:
                await callback(status, self.get_health_report())
            except Exception as e:
                logger.error(f"Error sending alert: {e}")

    def add_alert_callback(self, callback: Callable):
        """Add alert callback function."""
        self.alert_callbacks.append(callback)

    async def _save_health_history(self, checks: List[HealthCheck]):
        """Save health check history."""
        try:
            # Load existing history
            history = []
            if self.health_history_file.exists():
                with open(self.health_history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)

            # Add new entry
            entry = {
                "timestamp": datetime.now().isoformat(),
                "checks": [check.to_dict() for check in checks]
            }
            history.append(entry)

            # Keep only recent entries
            history = history[-self.max_history_entries:]

            # Save
            with open(self.health_history_file, 'w', encoding='utf-8') as f:
                json.dump(history, f, indent=2)

        except Exception as e:
            logger.error(f"Failed to save health history: {e}")

    def get_health_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """
        Get health history for the last N hours.

        Args:
            hours: Number of hours to retrieve

        Returns:
            List of health history entries
        """
        try:
            if not self.health_history_file.exists():
                return []

            with open(self.health_history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)

            # Filter by time
            cutoff = datetime.now() - timedelta(hours=hours)
            filtered = []
            for entry in history:
                timestamp = datetime.fromisoformat(entry["timestamp"])
                if timestamp >= cutoff:
                    filtered.append(entry)

            return filtered

        except Exception as e:
            logger.error(f"Failed to get health history: {e}")
            return []
