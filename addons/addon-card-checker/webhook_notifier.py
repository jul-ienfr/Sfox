"""
Webhook Notifier - Notifications webhook pour intégrations externes.

Envoie des notifications à des webhooks externes (Slack, Discord, Teams, custom).
Support retry, rate limiting, et templates de messages.

Amélioration #10
"""

import logging
import asyncio
import aiohttp
import json
import time
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger("addon-card-checker.webhook_notifier")


class WebhookType(Enum):
    """Types de webhooks supportés."""
    SLACK = "slack"
    DISCORD = "discord"
    TEAMS = "teams"
    CUSTOM = "custom"


class EventSeverity(Enum):
    """Niveaux de sévérité des événements."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class WebhookConfig:
    """Configuration d'un webhook."""
    name: str
    url: str
    type: WebhookType
    enabled: bool = True
    retry_count: int = 3
    timeout: int = 10
    rate_limit_per_minute: int = 60
    events: List[str] = field(default_factory=lambda: ["all"])
    min_severity: EventSeverity = EventSeverity.INFO


@dataclass
class WebhookEvent:
    """Événement à envoyer via webhook."""
    event_type: str
    severity: EventSeverity
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class WebhookStats:
    """Statistiques d'un webhook."""
    total_sent: int = 0
    total_success: int = 0
    total_failed: int = 0
    total_retries: int = 0
    last_sent: Optional[float] = None
    last_error: Optional[str] = None

    def success_rate(self) -> float:
        """Calcule le taux de succès."""
        return self.total_success / self.total_sent if self.total_sent > 0 else 0.0


class WebhookNotifier:
    """
    Gestionnaire de notifications webhook.

    Features:
    - Support multi-plateformes (Slack, Discord, Teams, custom)
    - Retry automatique avec backoff
    - Rate limiting par webhook
    - Templates de messages
    - Queue avec priorités
    - Statistiques et monitoring
    """

    def __init__(self):
        """Initialize webhook notifier."""
        self.webhooks: Dict[str, WebhookConfig] = {}
        self.stats: Dict[str, WebhookStats] = {}

        # Rate limiting
        self._rate_limit_counters: Dict[str, List[float]] = {}

        # Queue d'événements
        self._event_queue: asyncio.Queue = asyncio.Queue()
        self._worker_task: Optional[asyncio.Task] = None

        logger.info("Webhook Notifier initialized")

    async def start(self):
        """Démarre le worker de notifications."""
        self._worker_task = asyncio.create_task(self._notification_worker())
        logger.info("Webhook Notifier started")

    async def stop(self):
        """Arrête le worker."""
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        logger.info("Webhook Notifier stopped")

    def add_webhook(self, config: WebhookConfig):
        """
        Ajoute un webhook.

        Args:
            config: Configuration du webhook
        """
        self.webhooks[config.name] = config
        self.stats[config.name] = WebhookStats()
        logger.info(f"Webhook added: {config.name} ({config.type.value})")

    def remove_webhook(self, name: str):
        """Supprime un webhook."""
        if name in self.webhooks:
            del self.webhooks[name]
            del self.stats[name]
            logger.info(f"Webhook removed: {name}")

    async def notify(
        self,
        event: WebhookEvent,
        webhook_names: Optional[List[str]] = None
    ):
        """
        Envoie une notification.

        Args:
            event: Événement à notifier
            webhook_names: Noms des webhooks (None = tous)
        """
        # Filtrer les webhooks
        target_webhooks = []

        for name, config in self.webhooks.items():
            # Filtrer par nom si spécifié
            if webhook_names and name not in webhook_names:
                continue

            # Vérifier si activé
            if not config.enabled:
                continue

            # Vérifier sévérité
            if event.severity.value < config.min_severity.value:
                continue

            # Vérifier type d'événement
            if "all" not in config.events and event.event_type not in config.events:
                continue

            target_webhooks.append((name, config))

        # Envoyer aux webhooks cibles
        for name, config in target_webhooks:
            await self._event_queue.put((name, config, event))

    async def notify_test_completed(
        self,
        card_id: str,
        site: str,
        status: str,
        duration_ms: int
    ):
        """Notification de test complété."""
        event = WebhookEvent(
            event_type="test_completed",
            severity=EventSeverity.INFO,
            message=f"Test completed: {card_id} on {site} - {status}",
            data={
                "card_id": card_id,
                "site": site,
                "status": status,
                "duration_ms": duration_ms
            }
        )
        await self.notify(event)

    async def notify_batch_completed(
        self,
        total_tests: int,
        success_count: int,
        duration_seconds: int
    ):
        """Notification de batch complété."""
        event = WebhookEvent(
            event_type="batch_completed",
            severity=EventSeverity.INFO,
            message=f"Batch completed: {success_count}/{total_tests} successful in {duration_seconds}s",
            data={
                "total_tests": total_tests,
                "success_count": success_count,
                "duration_seconds": duration_seconds,
                "success_rate": (success_count / total_tests) * 100 if total_tests > 0 else 0
            }
        )
        await self.notify(event)

    async def notify_error(
        self,
        error_type: str,
        message: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Notification d'erreur."""
        event = WebhookEvent(
            event_type="error",
            severity=EventSeverity.ERROR,
            message=f"Error: {error_type} - {message}",
            data={"error_type": error_type, "details": details or {}}
        )
        await self.notify(event)

    async def notify_alert(
        self,
        level: str,
        message: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Notification d'alerte."""
        severity_map = {
            "info": EventSeverity.INFO,
            "warning": EventSeverity.WARNING,
            "error": EventSeverity.ERROR,
            "critical": EventSeverity.CRITICAL
        }

        event = WebhookEvent(
            event_type="alert",
            severity=severity_map.get(level.lower(), EventSeverity.INFO),
            message=message,
            data=details or {}
        )
        await self.notify(event)

    async def _notification_worker(self):
        """Worker qui traite la queue de notifications."""
        while True:
            try:
                # Récupérer événement de la queue
                name, config, event = await self._event_queue.get()

                # Vérifier rate limit
                if not self._check_rate_limit(name, config):
                    logger.warning(f"Rate limit exceeded for webhook: {name}")
                    continue

                # Envoyer notification
                await self._send_notification(name, config, event)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in notification worker: {e}")

    def _check_rate_limit(self, name: str, config: WebhookConfig) -> bool:
        """Vérifie le rate limit."""
        now = time.time()

        # Initialiser compteur si nécessaire
        if name not in self._rate_limit_counters:
            self._rate_limit_counters[name] = []

        # Nettoyer les timestamps > 1 minute
        self._rate_limit_counters[name] = [
            ts for ts in self._rate_limit_counters[name]
            if now - ts < 60
        ]

        # Vérifier limite
        if len(self._rate_limit_counters[name]) >= config.rate_limit_per_minute:
            return False

        # Ajouter timestamp
        self._rate_limit_counters[name].append(now)
        return True

    async def _send_notification(
        self,
        name: str,
        config: WebhookConfig,
        event: WebhookEvent
    ):
        """Envoie une notification à un webhook."""
        stats = self.stats[name]
        stats.total_sent += 1

        # Construire payload selon le type
        payload = self._build_payload(config.type, event)

        # Retry loop
        for attempt in range(config.retry_count + 1):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        config.url,
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=config.timeout)
                    ) as response:
                        if response.status in [200, 201, 204]:
                            stats.total_success += 1
                            stats.last_sent = time.time()
                            logger.debug(f"Webhook notification sent: {name}")
                            return
                        else:
                            error_text = await response.text()
                            raise Exception(f"HTTP {response.status}: {error_text}")

            except Exception as e:
                if attempt < config.retry_count:
                    stats.total_retries += 1
                    logger.warning(f"Webhook retry {attempt + 1}/{config.retry_count} for {name}: {e}")
                    await asyncio.sleep(2 ** attempt)  # Backoff exponentiel
                else:
                    stats.total_failed += 1
                    stats.last_error = str(e)
                    logger.error(f"Webhook notification failed for {name}: {e}")

    def _build_payload(self, webhook_type: WebhookType, event: WebhookEvent) -> Dict[str, Any]:
        """Construit le payload selon le type de webhook."""
        if webhook_type == WebhookType.SLACK:
            return self._build_slack_payload(event)
        elif webhook_type == WebhookType.DISCORD:
            return self._build_discord_payload(event)
        elif webhook_type == WebhookType.TEAMS:
            return self._build_teams_payload(event)
        else:  # CUSTOM
            return self._build_custom_payload(event)

    def _build_slack_payload(self, event: WebhookEvent) -> Dict[str, Any]:
        """Construit un payload Slack."""
        color_map = {
            EventSeverity.INFO: "#36a64f",
            EventSeverity.WARNING: "#ff9900",
            EventSeverity.ERROR: "#ff0000",
            EventSeverity.CRITICAL: "#990000"
        }

        return {
            "attachments": [
                {
                    "color": color_map.get(event.severity, "#cccccc"),
                    "title": f"{event.event_type.upper()}",
                    "text": event.message,
                    "fields": [
                        {"title": key, "value": str(value), "short": True}
                        for key, value in event.data.items()
                    ],
                    "footer": "Card Checker",
                    "ts": int(event.timestamp)
                }
            ]
        }

    def _build_discord_payload(self, event: WebhookEvent) -> Dict[str, Any]:
        """Construit un payload Discord."""
        color_map = {
            EventSeverity.INFO: 0x00ff00,
            EventSeverity.WARNING: 0xffa500,
            EventSeverity.ERROR: 0xff0000,
            EventSeverity.CRITICAL: 0x990000
        }

        fields = [
            {"name": key, "value": str(value), "inline": True}
            for key, value in event.data.items()
        ]

        return {
            "embeds": [
                {
                    "title": f"{event.event_type.upper()}",
                    "description": event.message,
                    "color": color_map.get(event.severity, 0xcccccc),
                    "fields": fields,
                    "footer": {"text": "Card Checker"},
                    "timestamp": datetime.fromtimestamp(event.timestamp).isoformat()
                }
            ]
        }

    def _build_teams_payload(self, event: WebhookEvent) -> Dict[str, Any]:
        """Construit un payload Microsoft Teams."""
        color_map = {
            EventSeverity.INFO: "Good",
            EventSeverity.WARNING: "Warning",
            EventSeverity.ERROR: "Attention",
            EventSeverity.CRITICAL: "Attention"
        }

        return {
            "@type": "MessageCard",
            "@context": "https://schema.org/extensions",
            "summary": event.message,
            "themeColor": color_map.get(event.severity, "Good"),
            "sections": [
                {
                    "activityTitle": f"{event.event_type.upper()}",
                    "activitySubtitle": event.message,
                    "facts": [
                        {"name": key, "value": str(value)}
                        for key, value in event.data.items()
                    ]
                }
            ]
        }

    def _build_custom_payload(self, event: WebhookEvent) -> Dict[str, Any]:
        """Construit un payload custom."""
        return {
            "event_type": event.event_type,
            "severity": event.severity.value,
            "message": event.message,
            "data": event.data,
            "timestamp": event.timestamp
        }

    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques de tous les webhooks."""
        return {
            name: {
                "total_sent": stats.total_sent,
                "total_success": stats.total_success,
                "total_failed": stats.total_failed,
                "total_retries": stats.total_retries,
                "success_rate": stats.success_rate(),
                "last_sent": stats.last_sent,
                "last_error": stats.last_error
            }
            for name, stats in self.stats.items()
        }


# Helper pour configuration depuis dict
def create_webhook_from_dict(data: Dict[str, Any]) -> WebhookConfig:
    """
    Crée une WebhookConfig depuis un dictionnaire.

    Args:
        data: Configuration en dict

    Returns:
        WebhookConfig
    """
    webhook_type = WebhookType(data.get("type", "custom"))
    min_severity = EventSeverity(data.get("min_severity", "info"))

    return WebhookConfig(
        name=data["name"],
        url=data["url"],
        type=webhook_type,
        enabled=data.get("enabled", True),
        retry_count=data.get("retry_count", 3),
        timeout=data.get("timeout", 10),
        rate_limit_per_minute=data.get("rate_limit_per_minute", 60),
        events=data.get("events", ["all"]),
        min_severity=min_severity
    )


# Export
__all__ = [
    'WebhookNotifier',
    'WebhookConfig',
    'WebhookEvent',
    'WebhookType',
    'EventSeverity',
    'create_webhook_from_dict'
]
