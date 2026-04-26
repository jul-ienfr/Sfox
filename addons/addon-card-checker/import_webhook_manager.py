"""
Import Webhook Manager - Webhook notifications for import events.
Sends notifications to external endpoints when imports occur.
"""

import json
import hmac
import hashlib
import logging
import asyncio
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False

logger = logging.getLogger("addon-card-checker.import_webhook_manager")


class WebhookEvent(Enum):
    """Types of import events."""
    IMPORT_STARTED = "import.started"
    IMPORT_COMPLETED = "import.completed"
    IMPORT_FAILED = "import.failed"
    IMPORT_PROGRESS = "import.progress"
    CARD_IMPORTED = "card.imported"
    IMPORT_VALIDATION_FAILED = "import.validation_failed"


@dataclass
class WebhookConfig:
    """Configuration for a webhook endpoint."""
    url: str
    secret: Optional[str] = None
    events: List[str] = field(default_factory=list)
    enabled: bool = True
    headers: Dict[str, str] = field(default_factory=dict)
    timeout: int = 10
    retry_count: int = 3
    retry_delay: int = 1
    
    def __post_init__(self):
        if not self.events:
            # Subscribe to all events by default
            self.events = [e.value for e in WebhookEvent]


@dataclass
class WebhookDelivery:
    """Record of a webhook delivery attempt."""
    webhook_url: str
    event: str
    status: str  # 'pending', 'success', 'failed'
    status_code: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    timestamp: str = ""
    attempt: int = 1
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'webhook_url': self.webhook_url,
            'event': self.event,
            'status': self.status,
            'status_code': self.status_code,
            'response_body': self.response_body,
            'error_message': self.error_message,
            'timestamp': self.timestamp,
            'attempt': self.attempt
        }


class ImportWebhookManager:
    """
    Manages webhook notifications for import events.
    
    Features:
    - Multiple webhook endpoints
    - Event filtering
    - HMAC signature verification
    - Retry logic with exponential backoff
    - Delivery history tracking
    """
    
    DEFAULT_CONFIG_FILE = "data/webhooks.json"
    DEFAULT_DELIVERY_LOG = "data/webhook_deliveries.jsonl"
    
    def __init__(
        self,
        config_file: Optional[str] = None,
        delivery_log: Optional[str] = None
    ):
        """
        Initialize ImportWebhookManager.
        
        Args:
            config_file: Path to webhooks configuration file
            delivery_log: Path to delivery log file
        """
        self.config_file = Path(config_file or self.DEFAULT_CONFIG_FILE)
        self.delivery_log = Path(delivery_log or self.DEFAULT_DELIVERY_LOG)
        self._webhooks: Dict[str, WebhookConfig] = {}
        self._delivery_history: List[WebhookDelivery] = []
        
        # Ensure directories exist
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
        self.delivery_log.parent.mkdir(parents=True, exist_ok=True)
        
        # Load configuration
        self._load_webhooks()
    
    def register_webhook(
        self,
        name: str,
        url: str,
        secret: Optional[str] = None,
        events: Optional[List[str]] = None,
        headers: Optional[Dict[str, str]] = None,
        timeout: int = 10,
        retry_count: int = 3
    ) -> bool:
        """
        Register a new webhook endpoint.
        
        Args:
            name: Unique identifier for this webhook
            url: Webhook URL
            secret: Optional secret for HMAC signature
            events: List of events to subscribe to
            headers: Additional HTTP headers
            timeout: Request timeout in seconds
            retry_count: Number of retry attempts
            
        Returns:
            True if registration successful
        """
        if not url:
            logger.error("Webhook URL is required")
            return False
        
        webhook = WebhookConfig(
            url=url,
            secret=secret,
            events=events or [e.value for e in WebhookEvent],
            headers=headers or {},
            timeout=timeout,
            retry_count=retry_count
        )
        
        self._webhooks[name] = webhook
        self._save_webhooks()
        
        logger.info(f"Registered webhook: {name} -> {url}")
        return True
    
    def unregister_webhook(self, name: str) -> bool:
        """
        Remove a webhook endpoint.
        
        Args:
            name: Webhook identifier
            
        Returns:
            True if webhook was removed
        """
        if name in self._webhooks:
            del self._webhooks[name]
            self._save_webhooks()
            logger.info(f"Unregistered webhook: {name}")
            return True
        return False
    
    def enable_webhook(self, name: str) -> bool:
        """Enable a webhook endpoint."""
        if name in self._webhooks:
            self._webhooks[name].enabled = True
            self._save_webhooks()
            return True
        return False
    
    def disable_webhook(self, name: str) -> bool:
        """Disable a webhook endpoint."""
        if name in self._webhooks:
            self._webhooks[name].enabled = False
            self._save_webhooks()
            return True
        return False
    
    async def notify_async(
        self,
        event: str,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[WebhookDelivery]:
        """
        Send webhook notifications asynchronously.
        
        Args:
            event: Event type (from WebhookEvent)
            data: Event data
            metadata: Optional metadata about the event
            
        Returns:
            List of delivery results
        """
        if not AIOHTTP_AVAILABLE:
            logger.warning("aiohttp not available, falling back to sync notify")
            return self.notify(event, data, metadata)
        
        deliveries = []
        tasks = []
        
        for name, webhook in self._webhooks.items():
            if not webhook.enabled:
                continue
            
            if event not in webhook.events:
                continue
            
            tasks.append(self._send_webhook_async(name, webhook, event, data, metadata))
        
        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for result in results:
                if isinstance(result, WebhookDelivery):
                    deliveries.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Webhook task failed: {result}")
        
        # Save delivery history
        self._save_deliveries(deliveries)
        
        return deliveries
    
    def notify(
        self,
        event: str,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[WebhookDelivery]:
        """
        Send webhook notifications (synchronous).
        
        Args:
            event: Event type (from WebhookEvent)
            data: Event data
            metadata: Optional metadata about the event
            
        Returns:
            List of delivery results
        """
        deliveries = []
        
        for name, webhook in self._webhooks.items():
            if not webhook.enabled:
                continue
            
            if event not in webhook.events:
                continue
            
            delivery = self._send_webhook(name, webhook, event, data, metadata)
            deliveries.append(delivery)
        
        # Save delivery history
        self._save_deliveries(deliveries)
        
        return deliveries
    
    def get_delivery_history(
        self,
        event: Optional[str] = None,
        limit: int = 100
    ) -> List[WebhookDelivery]:
        """
        Get webhook delivery history.
        
        Args:
            event: Filter by event type
            limit: Maximum number of records to return
            
        Returns:
            List of delivery records
        """
        history = self._delivery_history
        
        if event:
            history = [d for d in history if d.event == event]
        
        return history[-limit:]
    
    async def _send_webhook_async(
        self,
        name: str,
        webhook: WebhookConfig,
        event: str,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> WebhookDelivery:
        """Send webhook asynchronously using aiohttp if available, else sync in thread."""
        delivery = WebhookDelivery(
            webhook_url=webhook.url,
            event=event,
            status='pending'
        )

        # Prepare payload
        payload = {
            'event': event,
            'timestamp': datetime.utcnow().isoformat() + "Z",
            'data': data,
            'metadata': metadata or {}
        }

        payload_json = json.dumps(payload)

        # Prepare headers
        headers = {
            'Content-Type': 'application/json',
            **webhook.headers
        }

        # Add signature if secret is configured
        if webhook.secret:
            signature = self._generate_signature(payload_json, webhook.secret)
            headers['X-Webhook-Signature'] = signature

        if AIOHTTP_AVAILABLE:
            # Use aiohttp for truly async delivery
            for attempt in range(1, webhook.retry_count + 1):
                delivery.attempt = attempt
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.post(
                            webhook.url,
                            data=payload_json,
                            headers=headers,
                            timeout=aiohttp.ClientTimeout(total=webhook.timeout)
                        ) as response:
                            delivery.status_code = response.status
                            delivery.response_body = await response.text()
                            if 200 <= response.status < 300:
                                delivery.status = 'success'
                                return delivery
                            else:
                                delivery.status = 'failed'
                except Exception as e:
                    delivery.error_message = str(e)

                if attempt < webhook.retry_count:
                    await asyncio.sleep(min(webhook.retry_delay * (2 ** (attempt - 1)), 30))
        else:
            # Fallback: run sync HTTP in executor to avoid blocking
            import concurrent.futures
            loop = asyncio.get_running_loop()
            sync_delivery = await loop.run_in_executor(
                None,
                lambda: self._send_webhook(name, webhook, event, data, metadata)
            )
            return sync_delivery

        return delivery
    
    def _send_webhook(
        self,
        name: str,
        webhook: WebhookConfig,
        event: str,
        data: Dict[str, Any],
        metadata: Optional[Dict[str, Any]]
    ) -> WebhookDelivery:
        """Send webhook synchronously."""
        import time
        import urllib.request
        import urllib.error
        
        delivery = WebhookDelivery(
            webhook_url=webhook.url,
            event=event,
            status='pending'
        )
        
        # Prepare payload
        payload = {
            'event': event,
            'timestamp': datetime.utcnow().isoformat() + "Z",
            'data': data,
            'metadata': metadata or {}
        }
        
        payload_json = json.dumps(payload)
        
        # Prepare headers
        headers = {'Content-Type': 'application/json', **webhook.headers}
        
        # Add signature if secret is configured
        if webhook.secret:
            signature = self._generate_signature(payload_json, webhook.secret)
            headers['X-Webhook-Signature'] = signature
        
        # Send with retry
        for attempt in range(1, webhook.retry_count + 1):
            delivery.attempt = attempt
            
            try:
                req = urllib.request.Request(
                    webhook.url,
                    data=payload_json.encode('utf-8'),
                    headers=headers,
                    method='POST'
                )
                
                with urllib.request.urlopen(req, timeout=webhook.timeout) as response:
                    delivery.status_code = response.status
                    delivery.response_body = response.read().decode('utf-8')
                    
                    if response.status >= 200 and response.status < 300:
                        delivery.status = 'success'
                        break
                    else:
                        delivery.status = 'failed'
                        
            except urllib.error.HTTPError as e:
                delivery.status_code = e.code
                delivery.status = 'failed'
                delivery.error_message = str(e)
            except urllib.error.URLError as e:
                delivery.error_message = f"Connection error: {e.reason}"
            except Exception as e:
                delivery.error_message = str(e)
            
            # Exponential backoff
            if attempt < webhook.retry_count:
                time.sleep(webhook.retry_delay * (2 ** (attempt - 1)))
        
        return delivery
    
    def _generate_signature(self, payload: str, secret: str) -> str:
        """Generate HMAC signature for webhook payload."""
        return hmac.new(
            secret.encode('utf-8'),
            payload.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
    
    def _load_webhooks(self):
        """Load webhook configuration from file."""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)

                for name, webhook_config in config.items():
                    self._webhooks[name] = WebhookConfig(**webhook_config)
                
                logger.info(f"Loaded {len(self._webhooks)} webhooks from config")
                
            except Exception as e:
                logger.error(f"Error loading webhooks config: {e}")
    
    def _save_webhooks(self):
        """Save webhook configuration to file."""
        try:
            config = {}
            for name, webhook in self._webhooks.items():
                config[name] = {
                    'url': webhook.url,
                    'secret': webhook.secret,
                    'events': webhook.events,
                    'enabled': webhook.enabled,
                    'headers': webhook.headers,
                    'timeout': webhook.timeout,
                    'retry_count': webhook.retry_count
                }
            
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving webhooks config: {e}")
    
    def _save_deliveries(self, deliveries: List[WebhookDelivery]):
        """Append delivery records to log file."""
        if not deliveries:
            return
        
        try:
            with open(self.delivery_log, 'a') as f:
                for delivery in deliveries:
                    f.write(json.dumps(delivery.to_dict()) + '\n')
            
            self._delivery_history.extend(deliveries)
            
        except Exception as e:
            logger.error(f"Error saving delivery log: {e}")


# Convenience functions
def notify_import_started(
    file_path: str,
    format_detected: str,
    card_count: int = 0
):
    """Send import.started webhook notification."""
    manager = ImportWebhookManager()
    manager.notify(
        WebhookEvent.IMPORT_STARTED.value,
        {
            'file_path': file_path,
            'format_detected': format_detected,
            'card_count': card_count
        }
    )


def notify_import_completed(
    file_path: str,
    format_detected: str,
    imported: int,
    skipped: int,
    errors: List[str],
    duration_ms: int
):
    """Send import.completed webhook notification."""
    manager = ImportWebhookManager()
    manager.notify(
        WebhookEvent.IMPORT_COMPLETED.value,
        {
            'file_path': file_path,
            'format_detected': format_detected,
            'imported': imported,
            'skipped': skipped,
            'errors': errors,
            'duration_ms': duration_ms
        }
    )


def notify_import_failed(
    file_path: str,
    error: str,
    format_detected: str = "unknown"
):
    """Send import.failed webhook notification."""
    manager = ImportWebhookManager()
    manager.notify(
        WebhookEvent.IMPORT_FAILED.value,
        {
            'file_path': file_path,
            'error': error,
            'format_detected': format_detected
        }
    )
