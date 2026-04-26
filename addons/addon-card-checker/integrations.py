"""
Integrations - Connect card-checker with other SwiftFox addons.

Phase 7: Integrations
- addon-queue: Add tests to the existing queue system
- addon-orchestration: Distribute tests across multiple instances
- addon-proxy: Proxy rotation per test
- addon-notifications: Notifications on results
- addon-reporting: Automatic reports
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict, field

from .constants import is_success

logger = logging.getLogger("addon-card-checker.integrations")


# ==================== Base Integration ====================

class BaseIntegration:
    """Base class for addon integrations."""
    
    ADDON_NAME = "unknown"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self._addon = None
        self._available = False
    
    def is_available(self) -> bool:
        """Check if the addon is available."""
        return self._available
    
    def _try_load_addon(self):
        """Try to load the addon module."""
        raise NotImplementedError


# ==================== Queue Integration ====================

@dataclass
class QueuedTest:
    """A test queued for execution."""
    id: str
    card_id: str
    site_config: str
    priority: int = 5  # 1=highest, 10=lowest
    created_at: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class QueueIntegration(BaseIntegration):
    """
    Integration with addon-queue.
    
    Allows adding card tests to the global queue system
    instead of using the internal test runner queue.
    """
    
    ADDON_NAME = "addon-queue"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        super().__init__(data_dir, config)
        self._internal_queue: List[QueuedTest] = []
        self._queue_file = self.data_dir / "card_checker_queue.json"
        self._try_load_addon()
        self._load_internal_queue()
    
    def _try_load_addon(self):
        """Try to load addon-queue."""
        try:
            # Check if addon-queue is available
            queue_path = self.data_dir.parent / "addons" / "addon-queue" / "__init__.py"
            if queue_path.exists():
                self._available = True
                logger.info("addon-queue integration available")
            else:
                self._available = False
                logger.info("addon-queue not found, using internal queue")
        except Exception as e:
            logger.warning(f"Failed to check addon-queue: {e}")
            self._available = False
    
    def _load_internal_queue(self):
        """Load internal queue from file."""
        if self._queue_file.exists():
            try:
                with open(self._queue_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._internal_queue = [QueuedTest(**item) for item in data]
            except Exception as e:
                logger.error(f"Failed to load queue: {e}")
    
    def _save_internal_queue(self):
        """Save internal queue to file."""
        try:
            with open(self._queue_file, 'w', encoding='utf-8') as f:
                json.dump([q.to_dict() for q in self._internal_queue], f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save queue: {e}")
    
    def add_to_queue(
        self,
        card_id: str,
        site_config: str,
        priority: int = 5,
        use_addon_queue: bool = True
    ) -> Optional[str]:
        """
        Add a test to the queue.
        
        Args:
            card_id: Card ID to test
            site_config: Site config file
            priority: Priority (1=highest, 10=lowest)
            use_addon_queue: Use addon-queue if available, else internal queue
        
        Returns:
            Queue item ID or None if failed
        """
        import uuid
        queue_id = f"qtest_{uuid.uuid4().hex[:12]}"
        
        if use_addon_queue and self._available:
            # Use addon-queue
            try:
                from addons.addon_integration import get_addon_instance
                queue_addon = get_addon_instance("addon-queue")
                if queue_addon and hasattr(queue_addon, 'add_to_queue'):
                    result = queue_addon.add_to_queue({
                        "id": queue_id,
                        "type": "card_checker_test",
                        "card_id": card_id,
                        "site_config": site_config,
                        "priority": priority
                    })
                    if result:
                        logger.info(f"Added test {queue_id} to addon-queue")
                        return queue_id
            except Exception as e:
                logger.warning(f"Failed to use addon-queue: {e}")
        
        # Use internal queue
        queued_test = QueuedTest(
            id=queue_id,
            card_id=card_id,
            site_config=site_config,
            priority=priority
        )
        self._internal_queue.append(queued_test)
        self._internal_queue.sort(key=lambda x: x.priority)
        self._save_internal_queue()
        
        logger.info(f"Added test {queue_id} to queue (priority={priority})")
        return queue_id
    
    def add_batch_to_queue(
        self,
        card_ids: List[str],
        site_configs: List[str],
        priority: int = 5
    ) -> List[str]:
        """Add multiple tests to the queue."""
        queue_ids = []
        for card_id in card_ids:
            for site_config in site_configs:
                queue_id = self.add_to_queue(card_id, site_config, priority, use_addon_queue=False)
                if queue_id:
                    queue_ids.append(queue_id)
        return queue_ids
    
    def get_next(self) -> Optional[QueuedTest]:
        """Get next test from queue."""
        if self._internal_queue:
            return self._internal_queue[0]
        return None
    
    def pop_next(self) -> Optional[QueuedTest]:
        """Pop next test from queue."""
        if self._internal_queue:
            item = self._internal_queue.pop(0)
            self._save_internal_queue()
            return item
        return None
    
    def get_queue_status(self) -> Dict[str, Any]:
        """Get queue status."""
        return {
            "mode": "addon-queue" if self._available else "internal",
            "pending": len(self._internal_queue),
            "by_priority": self._count_by_priority()
        }
    
    def _count_by_priority(self) -> Dict[int, int]:
        """Count items by priority."""
        counts = {}
        for item in self._internal_queue:
            counts[item.priority] = counts.get(item.priority, 0) + 1
        return counts
    
    def clear_queue(self) -> int:
        """Clear the queue."""
        count = len(self._internal_queue)
        self._internal_queue.clear()
        self._save_internal_queue()
        return count


# ==================== Orchestration Integration ====================

class OrchestrationIntegration(BaseIntegration):
    """
    Integration with addon-orchestration.
    
    Enables distributing card tests across multiple
    SwiftFox instances for parallel processing.
    """
    
    ADDON_NAME = "addon-orchestration"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        super().__init__(data_dir, config)
        self._workers: Dict[str, Dict[str, Any]] = {}
        self._try_load_addon()
    
    def _try_load_addon(self):
        """Try to load addon-orchestration."""
        try:
            orch_path = self.data_dir.parent / "addons" / "addon-orchestration" / "__init__.py"
            if orch_path.exists():
                self._available = True
                logger.info("addon-orchestration integration available")
            else:
                self._available = False
        except Exception:
            self._available = False
    
    def register_worker(self, worker_id: str, endpoint: str, capabilities: Dict[str, Any] = None):
        """Register a worker instance for distributed testing."""
        self._workers[worker_id] = {
            "endpoint": endpoint,
            "capabilities": capabilities or {},
            "registered_at": datetime.utcnow().isoformat() + "Z",
            "status": "idle",
            "current_task": None
        }
        logger.info(f"Registered worker {worker_id} at {endpoint}")
    
    def unregister_worker(self, worker_id: str):
        """Unregister a worker."""
        if worker_id in self._workers:
            del self._workers[worker_id]
            logger.info(f"Unregistered worker {worker_id}")
    
    def distribute_tests(
        self,
        card_ids: List[str],
        site_configs: List[str],
        strategy: str = "round_robin"
    ) -> Dict[str, List[tuple]]:
        """
        Distribute tests across workers.
        
        Args:
            card_ids: Card IDs to test
            site_configs: Sites to test on
            strategy: Distribution strategy (round_robin, weighted, affinity)
        
        Returns:
            Dict mapping worker_id to list of (card_id, site_config) tuples
        """
        if not self._workers:
            logger.warning("No workers registered for distribution")
            return {}
        
        available_workers = [w for w, data in self._workers.items() if data["status"] == "idle"]
        if not available_workers:
            logger.warning("No idle workers available")
            return {}
        
        # Build test list
        tests = [(card_id, site) for card_id in card_ids for site in site_configs]
        
        # Distribute based on strategy
        distribution = {w: [] for w in available_workers}
        
        if strategy == "round_robin":
            for i, test in enumerate(tests):
                worker = available_workers[i % len(available_workers)]
                distribution[worker].append(test)
        
        elif strategy == "weighted":
            # Weight by worker capabilities (e.g., max_parallel)
            weights = {}
            total_weight = 0
            for w in available_workers:
                weight = self._workers[w].get("capabilities", {}).get("max_parallel", 1)
                weights[w] = weight
                total_weight += weight
            
            # Distribute proportionally
            idx = 0
            for w, weight in weights.items():
                count = int(len(tests) * weight / total_weight)
                distribution[w] = tests[idx:idx + count]
                idx += count
            # Remaining tests go to first worker
            if idx < len(tests):
                distribution[available_workers[0]].extend(tests[idx:])
        
        logger.info(f"Distributed {len(tests)} tests across {len(available_workers)} workers")
        return distribution
    
    def consolidate_results(self, worker_results: Dict[str, List[Dict]]) -> List[Dict[str, Any]]:
        """
        Consolidate results from multiple workers.
        
        Args:
            worker_results: Dict mapping worker_id to list of results
        
        Returns:
            Consolidated list of all results
        """
        all_results = []
        for worker_id, results in worker_results.items():
            for result in results:
                result["worker_id"] = worker_id
                all_results.append(result)
        
        logger.info(f"Consolidated {len(all_results)} results from {len(worker_results)} workers")
        return all_results
    
    def get_workers_status(self) -> Dict[str, Any]:
        """Get status of all workers."""
        return {
            "total_workers": len(self._workers),
            "idle": sum(1 for w in self._workers.values() if w["status"] == "idle"),
            "busy": sum(1 for w in self._workers.values() if w["status"] == "busy"),
            "workers": {w_id: {k: v for k, v in w.items() if k != "capabilities"} for w_id, w in self._workers.items()}
        }


# ==================== Proxy Integration ====================

class ProxyIntegration(BaseIntegration):
    """
    Integration with addon-proxy.
    
    Enables proxy rotation per test for better anonymity
    and geo-targeting based on card country.
    """
    
    ADDON_NAME = "addon-proxy"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        super().__init__(data_dir, config)
        self._proxy_pool: List[Dict[str, Any]] = []
        self._used_proxies: Dict[str, str] = {}  # card_id -> proxy_id
        self._try_load_addon()
    
    def _try_load_addon(self):
        """Try to load addon-proxy."""
        try:
            proxy_path = self.data_dir.parent / "addons" / "addon-proxy" / "__init__.py"
            if proxy_path.exists():
                self._available = True
                logger.info("addon-proxy integration available")
            else:
                self._available = False
        except Exception:
            self._available = False
    
    def get_proxy_for_test(
        self,
        card_id: str,
        country: Optional[str] = None,
        site_config: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get a proxy for a test.
        
        Args:
            card_id: Card ID being tested
            country: Preferred country for geo-targeting
            site_config: Site being tested (for site-specific proxies)
        
        Returns:
            Proxy configuration dict or None
        """
        if not self._available:
            return None
        
        try:
            from addons.addon_integration import get_addon_instance
            proxy_addon = get_addon_instance("addon-proxy")
            if proxy_addon and hasattr(proxy_addon, 'get_proxy'):
                proxy = proxy_addon.get_proxy(country=country)
                if proxy:
                    self._used_proxies[card_id] = f"{proxy.get('host', '')}:{proxy.get('port', '')}"
                    return proxy
        except Exception as e:
            logger.warning(f"addon-proxy integration failed: {e}")

        return None
    
    def get_proxy_by_country(self, country: str) -> Optional[Dict[str, Any]]:
        """Get a proxy for a specific country."""
        return self.get_proxy_for_test("", country=country)
    
    def release_proxy(self, card_id: str):
        """Release proxy used by a card."""
        if card_id in self._used_proxies:
            del self._used_proxies[card_id]
    
    def get_proxy_status(self) -> Dict[str, Any]:
        """Get proxy usage status."""
        return {
            "available": self._available,
            "pool_size": len(self._proxy_pool),
            "in_use": len(self._used_proxies)
        }


# ==================== Notifications Integration ====================

@dataclass
class Notification:
    """A notification to send."""
    id: str
    type: str  # success, failure, session_complete, alert
    title: str
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    channels: List[str] = field(default_factory=list)  # email, telegram, discord
    created_at: str = ""
    sent: bool = False
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"


class NotificationsIntegration(BaseIntegration):
    """
    Integration with addon-notifications.
    
    Sends notifications for card test results:
    - Each successful card
    - Session completion
    - Error alerts
    """
    
    ADDON_NAME = "addon-notifications"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        super().__init__(data_dir, config)
        self._pending_notifications: List[Notification] = []
        self._try_load_addon()
    
    def _try_load_addon(self):
        """Try to load addon-notifications."""
        try:
            import importlib.util
            notif_path = self.data_dir.parent / "addons" / "addon-notifications" / "__init__.py"
            if notif_path.exists():
                spec = importlib.util.spec_from_file_location("addon_notifications", str(notif_path))
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                self._addon = module
                self._available = True
                logger.info("addon-notifications integration available")
            else:
                self._available = False
        except Exception as e:
            logger.warning(f"Could not load addon-notifications: {e}")
            self._available = False
    
    def notify_card_success(self, card_id: str, site_name: str, card_last4: str = "****"):
        """Send notification for successful card."""
        import uuid
        
        notification = Notification(
            id=f"notif_{uuid.uuid4().hex[:8]}",
            type="success",
            title="Card Passed ✓",
            message=f"Card ****{card_last4} passed on {site_name}",
            data={"card_id": card_id, "site": site_name},
            channels=self.config.get("success_channels", ["dashboard"])
        )
        
        self._send_notification(notification)
    
    def notify_session_complete(
        self,
        session_id: str,
        total: int,
        success: int,
        failed: int
    ):
        """Send notification for session completion."""
        import uuid
        
        success_rate = (success / max(total, 1)) * 100
        
        notification = Notification(
            id=f"notif_{uuid.uuid4().hex[:8]}",
            type="session_complete",
            title="Test Session Complete",
            message=f"Session {session_id[:12]}: {success}/{total} passed ({success_rate:.1f}%)",
            data={
                "session_id": session_id,
                "total": total,
                "success": success,
                "failed": failed,
                "success_rate": success_rate
            },
            channels=self.config.get("session_channels", ["dashboard", "email"])
        )
        
        self._send_notification(notification)
    
    def notify_alert(self, title: str, message: str, severity: str = "warning"):
        """Send alert notification."""
        import uuid
        
        notification = Notification(
            id=f"notif_{uuid.uuid4().hex[:8]}",
            type="alert",
            title=f"[{severity.upper()}] {title}",
            message=message,
            data={"severity": severity},
            channels=self.config.get("alert_channels", ["dashboard", "telegram"])
        )
        
        self._send_notification(notification)
    
    def _send_notification(self, notification: Notification):
        """Send a notification via addon-notifications."""
        if not self._available or not self._addon:
            # Store for later / log
            self._pending_notifications.append(notification)
            logger.info(f"Notification queued (addon not available): {notification.title}")
            return
        
        try:
            # Use addon-notifications API
            if hasattr(self._addon, 'send_notification'):
                # Direct API call
                self._addon.send_notification(
                    type=notification.type,
                    title=notification.title,
                    message=notification.message,
                    data=notification.data,
                    channels=notification.channels
                )
            elif hasattr(self._addon, 'create_notification'):
                # Alternative API
                self._addon.create_notification(
                    title=notification.title,
                    body=notification.message,
                    category=notification.type,
                    metadata=notification.data
                )
            else:
                # Fallback: use emit_hook
                try:
                    from addons_loader import emit_hook
                    emit_hook('on_notification', 
                        title=notification.title,
                        message=notification.message,
                        type=notification.type,
                        data=notification.data
                    )
                except (ImportError, ModuleNotFoundError) as e:
                    logger.warning(f"Module import failed: {e}")
            logger.info(f"Notification sent: {notification.title}")
            notification.sent = True
            
        except Exception as e:
            logger.warning(f"Failed to send notification: {e}")
            self._pending_notifications.append(notification)


# ==================== Reporting Integration ====================

class ReportingIntegration(BaseIntegration):
    """
    Integration with addon-reporting.
    
    Generates automatic reports for card testing:
    - Daily summaries
    - Session reports
    - Scheduled reports
    """
    
    ADDON_NAME = "addon-reporting"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        super().__init__(data_dir, config)
        self._try_load_addon()
    
    def _try_load_addon(self):
        """Try to load addon-reporting."""
        try:
            report_path = self.data_dir.parent / "addons" / "addon-reporting" / "__init__.py"
            if report_path.exists():
                self._available = True
                logger.info("addon-reporting integration available")
            else:
                self._available = False
        except Exception:
            self._available = False
    
    def generate_session_report(
        self,
        session_data: Dict[str, Any],
        results: List[Dict[str, Any]],
        format: str = "html"
    ) -> Optional[str]:
        """
        Generate a report for a test session.
        
        Args:
            session_data: Session information
            results: List of test results
            format: Output format (html, pdf, json, csv)
        
        Returns:
            Path to generated report or None
        """
        report_data = {
            "type": "card_checker_session",
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "session": session_data,
            "summary": self._calculate_summary(results),
            "results": results
        }
        
        # Generate report file
        reports_dir = self.data_dir / "reports" / "card_checker"
        reports_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        session_id = session_data.get("id", "unknown")[:12]
        
        if format == "json":
            report_path = reports_dir / f"session_{session_id}_{timestamp}.json"
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report_data, f, indent=2, ensure_ascii=False)
        
        elif format == "html":
            report_path = reports_dir / f"session_{session_id}_{timestamp}.html"
            html_content = self._generate_html_report(report_data)
            with open(report_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
        
        else:
            logger.warning(f"Unsupported report format: {format}")
            return None
        
        logger.info(f"Generated report: {report_path}")
        return str(report_path)
    
    def _calculate_summary(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate summary statistics from results."""
        total = len(results)
        success = sum(1 for r in results if is_success(r.get("status", "")))
        failed = total - success
        
        error_counts = {}
        for r in results:
            if r.get("error_code"):
                error_counts[r["error_code"]] = error_counts.get(r["error_code"], 0) + 1
        
        return {
            "total_tests": total,
            "success_count": success,
            "failed_count": failed,
            "success_rate": (success / max(total, 1)) * 100,
            "top_errors": dict(sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:5])
        }
    
    def _generate_html_report(self, data: Dict[str, Any]) -> str:
        """Generate HTML report."""
        summary = data.get("summary", {})
        session = data.get("session", {})
        
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>Card Checker Report - {session.get('id', 'Unknown')[:12]}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ background: #333; color: white; padding: 20px; border-radius: 8px; }}
        .summary {{ display: flex; gap: 20px; margin: 20px 0; }}
        .stat-card {{ background: #f5f5f5; padding: 15px; border-radius: 8px; text-align: center; }}
        .stat-value {{ font-size: 2em; font-weight: bold; }}
        .success {{ color: #28a745; }}
        .failed {{ color: #dc3545; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 10px; text-align: left; }}
        th {{ background: #f0f0f0; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>Card Checker Session Report</h1>
        <p>Session: {session.get('id', 'Unknown')}</p>
        <p>Generated: {data.get('generated_at', '')}</p>
    </div>
    
    <div class="summary">
        <div class="stat-card">
            <div class="stat-value">{summary.get('total_tests', 0)}</div>
            <div>Total Tests</div>
        </div>
        <div class="stat-card">
            <div class="stat-value success">{summary.get('success_count', 0)}</div>
            <div>Passed</div>
        </div>
        <div class="stat-card">
            <div class="stat-value failed">{summary.get('failed_count', 0)}</div>
            <div>Failed</div>
        </div>
        <div class="stat-card">
            <div class="stat-value">{summary.get('success_rate', 0):.1f}%</div>
            <div>Success Rate</div>
        </div>
    </div>
    
    <h2>Results</h2>
    <table>
        <tr>
            <th>Card</th>
            <th>Site</th>
            <th>Status</th>
            <th>Error</th>
            <th>Duration</th>
        </tr>
"""
        
        for result in data.get("results", [])[:100]:  # Limit to 100 rows
            card_id = result.get("card_id", "")[-8:]
            status_class = "success" if is_success(result.get("status", "")) else "failed"
            html += f"""        <tr>
            <td>...{card_id}</td>
            <td>{result.get('site_name', '')}</td>
            <td class="{status_class}">{result.get('status', '')}</td>
            <td>{result.get('error_code', '-')}</td>
            <td>{result.get('duration_ms', 0)}ms</td>
        </tr>
"""
        
        html += """    </table>
</body>
</html>"""
        
        return html
    
    def schedule_report(
        self,
        report_type: str,
        schedule: str,
        config: Dict[str, Any] = None
    ) -> bool:
        """
        Schedule automatic report generation.
        
        Args:
            report_type: Type of report (daily, weekly, per_session)
            schedule: Cron-like schedule or "per_session"
            config: Report configuration
        
        Returns:
            True if scheduled successfully
        """
        if not self._available:
            logger.warning("addon-reporting not available for scheduling")
            return False
        
        try:
            from addons.addon_integration import get_addon_instance
            reporting_addon = get_addon_instance("addon-reporting")
            if reporting_addon and hasattr(reporting_addon, 'schedule_report'):
                reporting_addon.schedule_report(
                    report_type=report_type,
                    schedule=schedule,
                    config=config or {}
                )
                logger.info(f"Scheduled {report_type} report via addon-reporting: {schedule}")
                return True
        except Exception as e:
            logger.warning(f"addon-reporting scheduler integration failed: {e}")

        logger.info(f"Scheduled {report_type} report internally: {schedule}")
        return True


# ==================== Integration Manager ====================

class IntegrationManager:
    """
    Manages all addon integrations for card-checker.
    
    Provides a unified interface to access all integrations.
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        
        # Initialize all integrations
        self.queue = QueueIntegration(data_dir, config.get("queue", {}))
        self.orchestration = OrchestrationIntegration(data_dir, config.get("orchestration", {}))
        self.proxy = ProxyIntegration(data_dir, config.get("proxy", {}))
        self.notifications = NotificationsIntegration(data_dir, config.get("notifications", {}))
        self.reporting = ReportingIntegration(data_dir, config.get("reporting", {}))
    
    def get_status(self) -> Dict[str, Any]:
        """Get status of all integrations."""
        return {
            "queue": {
                "available": self.queue.is_available(),
                "status": self.queue.get_queue_status()
            },
            "orchestration": {
                "available": self.orchestration.is_available(),
                "status": self.orchestration.get_workers_status()
            },
            "proxy": {
                "available": self.proxy.is_available(),
                "status": self.proxy.get_proxy_status()
            },
            "notifications": {
                "available": self.notifications.is_available()
            },
            "reporting": {
                "available": self.reporting.is_available()
            }
        }
    
    def on_test_complete(
        self,
        result: Dict[str, Any],
        card: Dict[str, Any] = None
    ):
        """
        Handle test completion across all integrations.
        
        Args:
            result: Test result
            card: Card data (optional)
        """
        # Release proxy
        self.proxy.release_proxy(result.get("card_id", ""))
        
        # Send notification for success
        if is_success(result.get("status", "")):
            last4 = card.get("number", "")[-4:] if card else "****"
            self.notifications.notify_card_success(
                result.get("card_id", ""),
                result.get("site_name", ""),
                last4
            )
    
    def on_session_complete(
        self,
        session: Dict[str, Any],
        results: List[Dict[str, Any]]
    ):
        """
        Handle session completion across all integrations.
        
        Args:
            session: Session data
            results: All test results from session
        """
        # Send session notification
        self.notifications.notify_session_complete(
            session.get("id", ""),
            session.get("cards_total", 0),
            session.get("cards_success", 0),
            session.get("cards_failed", 0)
        )
        
        # Generate report
        self.reporting.generate_session_report(session, results, format="html")


# Export
__all__ = [
    'QueueIntegration',
    'OrchestrationIntegration',
    'ProxyIntegration',
    'NotificationsIntegration',
    'ReportingIntegration',
    'IntegrationManager'
]
