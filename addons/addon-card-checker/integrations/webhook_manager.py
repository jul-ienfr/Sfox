# -*- coding: utf-8 -*-
"""
Custom Webhook Manager for Card Checker
Register and trigger custom webhooks for various events.
"""

import asyncio
import logging
import uuid
import hashlib
import hmac
import json
from typing import Optional, Dict, Any, List, Set, Callable
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import aiohttp

logger = logging.getLogger(__name__)


class WebhookEvent(Enum):
    """Available webhook events."""
    # Card events
    CARD_CHECKED = "card.checked"
    CARD_LIVE = "card.live"
    CARD_DEAD = "card.dead"
    CARD_ERROR = "card.error"
    
    # Batch events
    BATCH_STARTED = "batch.started"
    BATCH_COMPLETED = "batch.completed"
    BATCH_PROGRESS = "batch.progress"
    
    # System events
    SYSTEM_STARTED = "system.started"
    SYSTEM_STOPPED = "system.stopped"
    SYSTEM_ERROR = "system.error"
    
    # Queue events
    QUEUE_EMPTY = "queue.empty"
    QUEUE_THRESHOLD = "queue.threshold"
    
    @classmethod
    def all_events(cls) -> List[str]:
        """Get all event names."""
        return [e.value for e in cls]


@dataclass
class Webhook:
    """Webhook configuration."""
    id: str
    url: str
    events: Set[str]
    secret: Optional[str] = None
    headers: Dict[str, str] = field(default_factory=dict)
    enabled: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    last_triggered: Optional[datetime] = None
    success_count: int = 0
    failure_count: int = 0
    retry_count: int = 3
    timeout_seconds: int = 30
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "url": self.url,
            "events": list(self.events),
            "enabled": self.enabled,
            "created_at": self.created_at.isoformat(),
            "last_triggered": self.last_triggered.isoformat() if self.last_triggered else None,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
        }


@dataclass
class WebhookDelivery:
    """Record of a webhook delivery attempt."""
    id: str
    webhook_id: str
    event: str
    payload: Dict[str, Any]
    status_code: Optional[int] = None
    response_body: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    duration_ms: float = 0
    timestamp: datetime = field(default_factory=datetime.now)


class WebhookManager:
    """
    Custom Webhook Manager for Card Checker.
    
    Features:
    - Register webhooks for specific events
    - Trigger webhooks with payload
    - HMAC signature for security
    - Retry logic with exponential backoff
    - Delivery history tracking
    """
    
    def __init__(self, max_deliveries_history: int = 100):
        """
        Initialize webhook manager.
        
        Args:
            max_deliveries_history: Maximum delivery records to keep
        """
        self.webhooks: Dict[str, Webhook] = {}
        self.deliveries: List[WebhookDelivery] = []
        self.max_deliveries_history = max_deliveries_history
        self.session: Optional[aiohttp.ClientSession] = None
        self._event_hooks: Dict[str, List[str]] = {}  # event -> [webhook_ids]
        self._transform_hooks: Dict[str, Callable] = {}  # event -> transform function
    
    async def __aenter__(self):
        """Async context manager entry."""
        await self._ensure_session()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close()
    
    async def _ensure_session(self):
        """Ensure HTTP session exists."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=60)
            )
    
    async def close(self):
        """Close the HTTP session."""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def register_webhook(
        self,
        url: str,
        events: List[str],
        secret: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        webhook_id: Optional[str] = None
    ) -> Webhook:
        """
        Register a new webhook.
        
        Args:
            url: Webhook URL to call
            events: List of events to subscribe to
            secret: Optional secret for HMAC signing
            headers: Optional additional headers
            webhook_id: Optional custom ID (auto-generated if not provided)
            
        Returns:
            The created Webhook object
        """
        # Validate events
        valid_events = set(WebhookEvent.all_events())
        event_set = set()
        
        for event in events:
            if event == "*":
                # Subscribe to all events
                event_set = valid_events
                break
            elif event in valid_events:
                event_set.add(event)
            else:
                logger.warning(f"Unknown event type: {event}")
        
        if not event_set:
            raise ValueError("No valid events specified")
        
        # Create webhook
        wh_id = webhook_id or str(uuid.uuid4())[:8]
        webhook = Webhook(
            id=wh_id,
            url=url,
            events=event_set,
            secret=secret,
            headers=headers or {},
        )
        
        # Store webhook
        self.webhooks[wh_id] = webhook
        
        # Update event index
        for event in event_set:
            if event not in self._event_hooks:
                self._event_hooks[event] = []
            self._event_hooks[event].append(wh_id)
        
        logger.info(f"Registered webhook {wh_id} for events: {event_set}")
        return webhook
    
    def unregister_webhook(self, webhook_id: str) -> bool:
        """
        Unregister a webhook.
        
        Args:
            webhook_id: ID of webhook to remove
            
        Returns:
            True if removed, False if not found
        """
        if webhook_id not in self.webhooks:
            return False
        
        webhook = self.webhooks[webhook_id]
        
        # Remove from event index
        for event in webhook.events:
            if event in self._event_hooks:
                self._event_hooks[event] = [
                    wid for wid in self._event_hooks[event]
                    if wid != webhook_id
                ]
        
        # Remove webhook
        del self.webhooks[webhook_id]
        logger.info(f"Unregistered webhook {webhook_id}")
        return True
    
    async def trigger_webhook(
        self,
        event: str,
        data: Dict[str, Any],
        webhook_ids: Optional[List[str]] = None
    ) -> List[WebhookDelivery]:
        """
        Trigger webhooks for an event.
        
        Args:
            event: Event name to trigger
            data: Event data payload
            webhook_ids: Optional specific webhooks to trigger
            
        Returns:
            List of delivery records
        """
        # Get webhooks for this event
        if webhook_ids:
            target_ids = webhook_ids
        else:
            target_ids = self._event_hooks.get(event, [])
        
        if not target_ids:
            return []
        
        await self._ensure_session()
        
        # Build payload
        payload = {
            "event": event,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": data,
        }
        
        # Apply transform if registered
        if event in self._transform_hooks:
            try:
                payload = self._transform_hooks[event](payload)
            except Exception as e:
                logger.error(f"Transform hook error for {event}: {e}")
        
        # Trigger all webhooks concurrently
        deliveries = await asyncio.gather(*[
            self._deliver_webhook(webhook_id, event, payload)
            for webhook_id in target_ids
            if webhook_id in self.webhooks and self.webhooks[webhook_id].enabled
        ], return_exceptions=True)
        
        # Filter out exceptions and collect results
        results = []
        for delivery in deliveries:
            if isinstance(delivery, WebhookDelivery):
                results.append(delivery)
                self._record_delivery(delivery)
        
        return results
    
    async def _deliver_webhook(
        self,
        webhook_id: str,
        event: str,
        payload: Dict[str, Any]
    ) -> WebhookDelivery:
        """Deliver payload to a single webhook with retry."""
        webhook = self.webhooks.get(webhook_id)
        if not webhook:
            return WebhookDelivery(
                id=str(uuid.uuid4())[:8],
                webhook_id=webhook_id,
                event=event,
                payload=payload,
                success=False,
                error="Webhook not found"
            )
        
        delivery_id = str(uuid.uuid4())[:8]
        payload_json = json.dumps(payload, default=str)
        
        # Build headers
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "CardChecker-Webhook/1.0",
            "X-Webhook-ID": webhook_id,
            "X-Event-Type": event,
            "X-Delivery-ID": delivery_id,
            **webhook.headers
        }
        
        # Add HMAC signature if secret is set
        if webhook.secret:
            signature = hmac.new(
                webhook.secret.encode(),
                payload_json.encode(),
                hashlib.sha256
            ).hexdigest()
            headers["X-Signature-256"] = f"sha256={signature}"
        
        # Retry loop
        last_error = None
        for attempt in range(webhook.retry_count):
            start_time = datetime.now()
            
            try:
                async with self.session.post(
                    webhook.url,
                    data=payload_json,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=webhook.timeout_seconds)
                ) as response:
                    duration_ms = (datetime.now() - start_time).total_seconds() * 1000
                    response_body = await response.text()
                    
                    delivery = WebhookDelivery(
                        id=delivery_id,
                        webhook_id=webhook_id,
                        event=event,
                        payload=payload,
                        status_code=response.status,
                        response_body=response_body[:500],
                        success=200 <= response.status < 300,
                        duration_ms=duration_ms,
                    )
                    
                    if delivery.success:
                        webhook.success_count += 1
                        webhook.last_triggered = datetime.now()
                        return delivery
                    else:
                        last_error = f"HTTP {response.status}"
                        
            except asyncio.TimeoutError:
                last_error = "Timeout"
            except aiohttp.ClientError as e:
                last_error = str(e)
            except Exception as e:
                last_error = str(e)
            
            # Exponential backoff
            if attempt < webhook.retry_count - 1:
                await asyncio.sleep(2 ** attempt)
        
        # All retries failed
        webhook.failure_count += 1
        return WebhookDelivery(
            id=delivery_id,
            webhook_id=webhook_id,
            event=event,
            payload=payload,
            success=False,
            error=last_error,
        )
    
    def _record_delivery(self, delivery: WebhookDelivery):
        """Record a delivery in history."""
        self.deliveries.append(delivery)
        
        # Trim history if needed
        if len(self.deliveries) > self.max_deliveries_history:
            self.deliveries = self.deliveries[-self.max_deliveries_history:]
    
    def list_webhooks(self) -> List[Dict[str, Any]]:
        """
        List all registered webhooks.
        
        Returns:
            List of webhook dictionaries
        """
        return [wh.to_dict() for wh in self.webhooks.values()]
    
    def get_webhook(self, webhook_id: str) -> Optional[Webhook]:
        """Get a webhook by ID."""
        return self.webhooks.get(webhook_id)
    
    def enable_webhook(self, webhook_id: str) -> bool:
        """Enable a webhook."""
        if webhook_id in self.webhooks:
            self.webhooks[webhook_id].enabled = True
            return True
        return False
    
    def disable_webhook(self, webhook_id: str) -> bool:
        """Disable a webhook."""
        if webhook_id in self.webhooks:
            self.webhooks[webhook_id].enabled = False
            return True
        return False
    
    async def test_webhook(self, webhook_id: str) -> WebhookDelivery:
        """
        Test a webhook with a ping event.
        
        Args:
            webhook_id: ID of webhook to test
            
        Returns:
            Delivery record with test results
        """
        webhook = self.webhooks.get(webhook_id)
        if not webhook:
            return WebhookDelivery(
                id="test",
                webhook_id=webhook_id,
                event="test.ping",
                payload={},
                success=False,
                error="Webhook not found"
            )
        
        test_payload = {
            "type": "test",
            "message": "This is a test webhook delivery",
            "webhook_id": webhook_id,
        }
        
        # Temporarily enable the webhook for testing
        was_enabled = webhook.enabled
        webhook.enabled = True
        
        try:
            results = await self.trigger_webhook(
                "test.ping",
                test_payload,
                webhook_ids=[webhook_id]
            )
            return results[0] if results else WebhookDelivery(
                id="test",
                webhook_id=webhook_id,
                event="test.ping",
                payload=test_payload,
                success=False,
                error="No delivery result"
            )
        finally:
            webhook.enabled = was_enabled
    
    def get_deliveries(
        self,
        webhook_id: Optional[str] = None,
        event: Optional[str] = None,
        limit: int = 20
    ) -> List[WebhookDelivery]:
        """
        Get delivery history.
        
        Args:
            webhook_id: Filter by webhook ID
            event: Filter by event type
            limit: Maximum records to return
            
        Returns:
            List of delivery records
        """
        deliveries = self.deliveries
        
        if webhook_id:
            deliveries = [d for d in deliveries if d.webhook_id == webhook_id]
        
        if event:
            deliveries = [d for d in deliveries if d.event == event]
        
        return deliveries[-limit:]
    
    def register_transform(self, event: str, transform: Callable[[Dict], Dict]):
        """
        Register a payload transform function for an event.
        
        Args:
            event: Event name
            transform: Function that takes payload and returns modified payload
        """
        self._transform_hooks[event] = transform
    
    def get_stats(self) -> Dict[str, Any]:
        """Get webhook statistics."""
        total_success = sum(w.success_count for w in self.webhooks.values())
        total_failure = sum(w.failure_count for w in self.webhooks.values())
        
        return {
            "total_webhooks": len(self.webhooks),
            "enabled_webhooks": sum(1 for w in self.webhooks.values() if w.enabled),
            "total_deliveries": len(self.deliveries),
            "total_success": total_success,
            "total_failure": total_failure,
            "success_rate": (total_success / (total_success + total_failure) * 100) 
                           if (total_success + total_failure) > 0 else 0,
        }
