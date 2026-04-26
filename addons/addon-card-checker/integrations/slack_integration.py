# -*- coding: utf-8 -*-
"""
Slack Integration for Card Checker
Send notifications using Slack's Block Kit format.
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List, Union
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import aiohttp
import json

logger = logging.getLogger(__name__)


class BlockType(Enum):
    """Slack block types."""
    SECTION = "section"
    DIVIDER = "divider"
    HEADER = "header"
    CONTEXT = "context"
    ACTIONS = "actions"
    IMAGE = "image"


class TextType(Enum):
    """Slack text types."""
    PLAIN = "plain_text"
    MRKDWN = "mrkdwn"


@dataclass
class TextObject:
    """Slack text object."""
    type: TextType
    text: str
    emoji: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        result = {"type": self.type.value, "text": self.text}
        if self.type == TextType.PLAIN:
            result["emoji"] = self.emoji
        return result


@dataclass
class Block:
    """Base Slack block."""
    type: BlockType
    block_id: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {"type": self.type.value}
        if self.block_id:
            result["block_id"] = self.block_id
        return result


@dataclass
class SectionBlock(Block):
    """Section block with text and optional accessory."""
    text: Optional[TextObject] = None
    fields: List[TextObject] = field(default_factory=list)
    accessory: Optional[Dict] = None
    
    def __post_init__(self):
        self.type = BlockType.SECTION
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        if self.text:
            result["text"] = self.text.to_dict()
        if self.fields:
            result["fields"] = [f.to_dict() for f in self.fields]
        if self.accessory:
            result["accessory"] = self.accessory
        return result


@dataclass
class HeaderBlock(Block):
    """Header block."""
    text: str = ""
    
    def __post_init__(self):
        self.type = BlockType.HEADER
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result["text"] = {"type": "plain_text", "text": self.text, "emoji": True}
        return result


@dataclass
class DividerBlock(Block):
    """Divider block."""
    
    def __post_init__(self):
        self.type = BlockType.DIVIDER


@dataclass
class ContextBlock(Block):
    """Context block with multiple elements."""
    elements: List[Union[TextObject, Dict]] = field(default_factory=list)
    
    def __post_init__(self):
        self.type = BlockType.CONTEXT
    
    def to_dict(self) -> Dict[str, Any]:
        result = super().to_dict()
        result["elements"] = [
            e.to_dict() if hasattr(e, 'to_dict') else e
            for e in self.elements
        ]
        return result


class SlackIntegration:
    """
    Slack Integration for Card Checker.
    
    Features:
    - Block Kit formatted messages
    - Rich card check result notifications
    - Batch summaries with statistics
    - Alert notifications with severity
    """
    
    # Status colors for attachments
    COLORS = {
        "live": "#36a64f",      # Green
        "dead": "#dc3545",      # Red
        "unknown": "#ffc107",   # Yellow
        "error": "#e83e8c",     # Pink
        "info": "#17a2b8",      # Cyan
        "success": "#28a745",   # Green
        "warning": "#ffc107",   # Yellow
        "critical": "#dc3545",  # Red
    }
    
    def __init__(self, default_webhook_url: Optional[str] = None):
        """
        Initialize Slack integration.
        
        Args:
            default_webhook_url: Default Slack webhook URL
        """
        self.default_webhook_url = default_webhook_url
        self.session: Optional[aiohttp.ClientSession] = None
        self._stats = {
            "messages_sent": 0,
            "errors": 0,
        }
    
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
                timeout=aiohttp.ClientTimeout(total=30)
            )
    
    async def close(self):
        """Close the HTTP session."""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def send_message(
        self,
        webhook_url: Optional[str] = None,
        blocks: Optional[List[Block]] = None,
        text: Optional[str] = None,
        attachments: Optional[List[Dict]] = None,
        username: Optional[str] = None,
        icon_emoji: Optional[str] = None,
        icon_url: Optional[str] = None
    ) -> bool:
        """
        Send a message to Slack.
        
        Args:
            webhook_url: Slack webhook URL
            blocks: List of Block Kit blocks
            text: Fallback text (required for notifications)
            attachments: Legacy attachments
            username: Override username
            icon_emoji: Override icon with emoji
            icon_url: Override icon with URL
            
        Returns:
            True if sent successfully
        """
        url = webhook_url or self.default_webhook_url
        if not url:
            logger.error("No webhook URL provided")
            return False
        
        await self._ensure_session()
        
        # Build payload
        payload: Dict[str, Any] = {}
        
        # Text is required as fallback
        if text:
            payload["text"] = text
        elif blocks:
            # Extract text from first block as fallback
            payload["text"] = "Card Checker Notification"
        
        if blocks:
            payload["blocks"] = [b.to_dict() for b in blocks]
        
        if attachments:
            payload["attachments"] = attachments
        
        if username:
            payload["username"] = username
        if icon_emoji:
            payload["icon_emoji"] = icon_emoji
        if icon_url:
            payload["icon_url"] = icon_url
        
        try:
            async with self.session.post(url, json=payload) as response:
                response_text = await response.text()
                
                if response.status == 200 and response_text == "ok":
                    self._stats["messages_sent"] += 1
                    return True
                else:
                    logger.error(f"Slack webhook error {response.status}: {response_text}")
                    self._stats["errors"] += 1
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to send Slack message: {e}")
            self._stats["errors"] += 1
            return False
    
    async def send_result(
        self,
        result: Dict[str, Any],
        webhook_url: Optional[str] = None
    ) -> bool:
        """
        Send a formatted card check result.
        
        Args:
            result: Check result dictionary
            webhook_url: Optional webhook URL override
            
        Returns:
            True if sent successfully
        """
        status = result.get("status", "unknown").lower()
        
        # Status emoji
        status_emoji = {
            "live": "✅",
            "dead": "❌",
            "unknown": "❓",
            "error": "⚠️",
        }.get(status, "❓")
        
        # Mask card
        card = result.get("card", "")
        if len(card) >= 12:
            masked = f"{card[:6]}******{card[-4:]}"
        else:
            masked = card[:4] + "****" if len(card) >= 4 else "****"
        
        # Build blocks
        blocks = [
            HeaderBlock(text=f"{status_emoji} Card Check Result"),
            SectionBlock(
                fields=[
                    TextObject(TextType.MRKDWN, f"*💳 Card:*\n`{masked}`"),
                    TextObject(TextType.MRKDWN, f"*📊 Status:*\n*{status.upper()}*"),
                ]
            ),
        ]
        
        # Additional info section
        info_fields = []
        
        if result.get("site"):
            info_fields.append(
                TextObject(TextType.MRKDWN, f"*🌐 Site:*\n{result['site']}")
            )
        
        if result.get("response_code"):
            info_fields.append(
                TextObject(TextType.MRKDWN, f"*📝 Response:*\n{result['response_code']}")
            )
        
        if result.get("time_ms"):
            info_fields.append(
                TextObject(TextType.MRKDWN, f"*⏱️ Time:*\n{result['time_ms']}ms")
            )
        
        if info_fields:
            blocks.append(SectionBlock(fields=info_fields))
        
        # Message if present
        if result.get("message"):
            blocks.append(
                SectionBlock(
                    text=TextObject(TextType.MRKDWN, f"*💬 Message:* {result['message']}")
                )
            )
        
        # Timestamp context
        blocks.append(DividerBlock())
        blocks.append(
            ContextBlock(elements=[
                TextObject(TextType.PLAIN, f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            ])
        )
        
        # Use attachment for color sidebar
        attachments = [{
            "color": self.COLORS.get(status, self.COLORS["info"]),
            "blocks": [b.to_dict() for b in blocks]
        }]
        
        return await self.send_message(
            webhook_url=webhook_url,
            text=f"{status_emoji} Card Check: {status.upper()}",
            attachments=attachments
        )
    
    async def send_alert(
        self,
        message: str,
        level: str = "info",
        webhook_url: Optional[str] = None,
        title: Optional[str] = None
    ) -> bool:
        """
        Send an alert notification.
        
        Args:
            message: Alert message
            level: Alert level (info, success, warning, error, critical)
            webhook_url: Optional webhook URL override
            title: Optional custom title
            
        Returns:
            True if sent successfully
        """
        level_config = {
            "info": ("ℹ️", "Info"),
            "success": ("✅", "Success"),
            "warning": ("⚠️", "Warning"),
            "error": ("❌", "Error"),
            "critical": ("🚨", "Critical"),
        }
        
        emoji, default_title = level_config.get(level, level_config["info"])
        
        blocks = [
            HeaderBlock(text=f"{emoji} {title or default_title}"),
            SectionBlock(
                text=TextObject(TextType.MRKDWN, message)
            ),
            ContextBlock(elements=[
                TextObject(TextType.PLAIN, f"🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            ])
        ]
        
        attachments = [{
            "color": self.COLORS.get(level, self.COLORS["info"]),
            "blocks": [b.to_dict() for b in blocks]
        }]
        
        return await self.send_message(
            webhook_url=webhook_url,
            text=f"{emoji} {title or default_title}: {message[:100]}",
            attachments=attachments
        )
    
    async def send_batch_summary(
        self,
        total: int,
        live: int,
        dead: int,
        errors: int,
        duration_seconds: float,
        webhook_url: Optional[str] = None
    ) -> bool:
        """
        Send a batch check summary.
        
        Args:
            total: Total cards checked
            live: Number of live cards
            dead: Number of dead cards
            errors: Number of errors
            duration_seconds: Total duration
            webhook_url: Optional webhook URL override
            
        Returns:
            True if sent successfully
        """
        live_rate = (live / total * 100) if total > 0 else 0
        speed = total / duration_seconds if duration_seconds > 0 else 0
        
        blocks = [
            HeaderBlock(text="📊 Batch Check Complete"),
            SectionBlock(
                fields=[
                    TextObject(TextType.MRKDWN, f"*📦 Total:*\n{total}"),
                    TextObject(TextType.MRKDWN, f"*✅ Live:*\n{live} ({live_rate:.1f}%)"),
                    TextObject(TextType.MRKDWN, f"*❌ Dead:*\n{dead}"),
                    TextObject(TextType.MRKDWN, f"*⚠️ Errors:*\n{errors}"),
                ]
            ),
            SectionBlock(
                fields=[
                    TextObject(TextType.MRKDWN, f"*⏱️ Duration:*\n{duration_seconds:.1f}s"),
                    TextObject(TextType.MRKDWN, f"*⚡ Speed:*\n{speed:.1f} cards/sec"),
                ]
            ),
            DividerBlock(),
            ContextBlock(elements=[
                TextObject(TextType.PLAIN, f"Completed at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            ])
        ]
        
        # Determine color based on results
        if live > 0 and errors == 0:
            color = self.COLORS["success"]
        elif errors > total * 0.1:
            color = self.COLORS["warning"]
        else:
            color = self.COLORS["info"]
        
        attachments = [{
            "color": color,
            "blocks": [b.to_dict() for b in blocks]
        }]
        
        return await self.send_message(
            webhook_url=webhook_url,
            text=f"📊 Batch Complete: {live}/{total} live ({live_rate:.1f}%)",
            attachments=attachments
        )
    
    def create_blocks(self) -> 'BlockBuilder':
        """Create a block builder for custom messages."""
        return BlockBuilder()
    
    def get_stats(self) -> Dict[str, int]:
        """Get sending statistics."""
        return self._stats.copy()


class BlockBuilder:
    """Fluent builder for Slack blocks."""
    
    def __init__(self):
        self.blocks: List[Block] = []
    
    def header(self, text: str) -> 'BlockBuilder':
        """Add a header block."""
        self.blocks.append(HeaderBlock(text=text))
        return self
    
    def divider(self) -> 'BlockBuilder':
        """Add a divider block."""
        self.blocks.append(DividerBlock())
        return self
    
    def section(
        self,
        text: Optional[str] = None,
        fields: Optional[List[str]] = None,
        markdown: bool = True
    ) -> 'BlockBuilder':
        """Add a section block."""
        text_type = TextType.MRKDWN if markdown else TextType.PLAIN
        
        section = SectionBlock()
        if text:
            section.text = TextObject(text_type, text)
        if fields:
            section.fields = [TextObject(text_type, f) for f in fields]
        
        self.blocks.append(section)
        return self
    
    def context(self, *texts: str) -> 'BlockBuilder':
        """Add a context block."""
        elements = [TextObject(TextType.PLAIN, t) for t in texts]
        self.blocks.append(ContextBlock(elements=elements))
        return self
    
    def build(self) -> List[Block]:
        """Build and return the blocks."""
        return self.blocks
