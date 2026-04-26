# -*- coding: utf-8 -*-
"""
Discord Webhook Integration for Card Checker
Send rich embeds and notifications to Discord channels.
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass
from enum import Enum
import aiohttp

logger = logging.getLogger(__name__)


class AlertLevel(Enum):
    """Alert severity levels."""
    INFO = "info"
    SUCCESS = "success"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class EmbedField:
    """Discord embed field."""
    name: str
    value: str
    inline: bool = True


@dataclass
class Embed:
    """Discord embed structure."""
    title: Optional[str] = None
    description: Optional[str] = None
    color: int = 0x5865F2  # Discord blurple
    url: Optional[str] = None
    timestamp: Optional[str] = None
    footer_text: Optional[str] = None
    footer_icon: Optional[str] = None
    thumbnail_url: Optional[str] = None
    image_url: Optional[str] = None
    author_name: Optional[str] = None
    author_url: Optional[str] = None
    author_icon: Optional[str] = None
    fields: List[EmbedField] = None
    
    def __post_init__(self):
        if self.fields is None:
            self.fields = []
    
    def add_field(self, name: str, value: str, inline: bool = True):
        """Add a field to the embed."""
        self.fields.append(EmbedField(name=name, value=value, inline=inline))
        return self
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert embed to Discord API format."""
        data = {"color": self.color}
        
        if self.title:
            data["title"] = self.title
        if self.description:
            data["description"] = self.description
        if self.url:
            data["url"] = self.url
        if self.timestamp:
            data["timestamp"] = self.timestamp
        
        if self.footer_text:
            data["footer"] = {"text": self.footer_text}
            if self.footer_icon:
                data["footer"]["icon_url"] = self.footer_icon
        
        if self.thumbnail_url:
            data["thumbnail"] = {"url": self.thumbnail_url}
        
        if self.image_url:
            data["image"] = {"url": self.image_url}
        
        if self.author_name:
            data["author"] = {"name": self.author_name}
            if self.author_url:
                data["author"]["url"] = self.author_url
            if self.author_icon:
                data["author"]["icon_url"] = self.author_icon
        
        if self.fields:
            data["fields"] = [
                {"name": f.name, "value": f.value, "inline": f.inline}
                for f in self.fields
            ]
        
        return data


class DiscordWebhook:
    """
    Discord Webhook integration for Card Checker.
    
    Features:
    - Send rich embeds with card check results
    - Alert notifications with severity levels
    - Batch summaries and statistics
    - Rate limiting handling
    """
    
    # Color palette for different statuses
    COLORS = {
        "live": 0x57F287,      # Green
        "dead": 0xED4245,      # Red
        "unknown": 0xFEE75C,   # Yellow
        "error": 0xEB459E,     # Fuchsia
        "info": 0x5865F2,      # Blurple
        "success": 0x57F287,   # Green
        "warning": 0xFEE75C,   # Yellow
        "critical": 0xED4245,  # Red
    }
    
    def __init__(self, default_webhook_url: Optional[str] = None):
        """
        Initialize Discord webhook integration.
        
        Args:
            default_webhook_url: Default webhook URL for all sends
        """
        self.default_webhook_url = default_webhook_url
        self.session: Optional[aiohttp.ClientSession] = None
        self._rate_limit_remaining = 5
        self._rate_limit_reset = 0
        self._stats = {
            "messages_sent": 0,
            "errors": 0,
            "rate_limits_hit": 0,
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
    
    async def send(
        self,
        webhook_url: Optional[str] = None,
        embed: Optional[Embed] = None,
        embeds: Optional[List[Embed]] = None,
        content: Optional[str] = None,
        username: Optional[str] = None,
        avatar_url: Optional[str] = None,
        wait: bool = False
    ) -> bool:
        """
        Send a message to Discord webhook.
        
        Args:
            webhook_url: Webhook URL (uses default if not provided)
            embed: Single embed to send
            embeds: Multiple embeds to send
            content: Plain text content
            username: Override bot username
            avatar_url: Override bot avatar
            wait: Wait for message confirmation
            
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
        
        if content:
            payload["content"] = content
        
        if embed:
            payload["embeds"] = [embed.to_dict()]
        elif embeds:
            payload["embeds"] = [e.to_dict() for e in embeds[:10]]  # Max 10 embeds
        
        if username:
            payload["username"] = username
        if avatar_url:
            payload["avatar_url"] = avatar_url
        
        if not payload:
            logger.warning("Empty payload, nothing to send")
            return False
        
        # Handle rate limiting
        if self._rate_limit_remaining <= 0:
            wait_time = max(0, self._rate_limit_reset - datetime.now().timestamp())
            if wait_time > 0:
                logger.info(f"Rate limited, waiting {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
        
        try:
            # Append ?wait=true if we want confirmation
            send_url = f"{url}?wait=true" if wait else url
            
            async with self.session.post(send_url, json=payload) as response:
                # Update rate limit info from headers
                self._rate_limit_remaining = int(
                    response.headers.get("X-RateLimit-Remaining", 5)
                )
                self._rate_limit_reset = float(
                    response.headers.get("X-RateLimit-Reset", 0)
                )
                
                if response.status == 204 or response.status == 200:
                    self._stats["messages_sent"] += 1
                    return True
                elif response.status == 429:
                    # Rate limited
                    self._stats["rate_limits_hit"] += 1
                    retry_after = (await response.json()).get("retry_after", 1)
                    logger.warning(f"Rate limited, retry after {retry_after}s")
                    await asyncio.sleep(retry_after)
                    return await self.send(webhook_url, embed, embeds, content, username, avatar_url, wait)
                else:
                    error_text = await response.text()
                    logger.error(f"Discord webhook error {response.status}: {error_text}")
                    self._stats["errors"] += 1
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to send Discord webhook: {e}")
            self._stats["errors"] += 1
            return False
    
    async def send_result(
        self,
        result: Dict[str, Any],
        webhook_url: Optional[str] = None
    ) -> bool:
        """
        Send a formatted card check result as an embed.
        
        Args:
            result: Check result dictionary
            webhook_url: Optional webhook URL override
            
        Returns:
            True if sent successfully
        """
        status = result.get("status", "unknown").lower()
        
        # Create embed
        embed = Embed(
            title=f"{'✅' if status == 'live' else '❌' if status == 'dead' else '❓'} Card Check Result",
            color=self.COLORS.get(status, self.COLORS["info"]),
            timestamp=datetime.utcnow().isoformat() + "Z",
            footer_text="Card Checker",
        )
        
        # Mask card number
        card = result.get("card", "")
        if len(card) >= 12:
            masked = f"{card[:6]}******{card[-4:]}"
        else:
            masked = card[:4] + "****" if len(card) >= 4 else "****"
        
        embed.add_field("💳 Card", f"`{masked}`", inline=True)
        embed.add_field("📊 Status", f"**{status.upper()}**", inline=True)
        
        if result.get("site"):
            embed.add_field("🌐 Site", result["site"], inline=True)
        
        if result.get("response_code"):
            embed.add_field("📝 Response", result["response_code"], inline=True)
        
        if result.get("message"):
            embed.add_field("💬 Message", result["message"], inline=False)
        
        if result.get("time_ms"):
            embed.add_field("⏱️ Time", f"{result['time_ms']}ms", inline=True)
        
        if result.get("bin_info"):
            bin_info = result["bin_info"]
            bin_text = f"{bin_info.get('brand', 'Unknown')} - {bin_info.get('type', 'Unknown')}"
            if bin_info.get("bank"):
                bin_text += f"\n{bin_info['bank']}"
            embed.add_field("🏦 BIN Info", bin_text, inline=False)
        
        return await self.send(webhook_url=webhook_url, embed=embed)
    
    async def send_alert(
        self,
        message: str,
        level: AlertLevel = AlertLevel.INFO,
        webhook_url: Optional[str] = None,
        title: Optional[str] = None,
        fields: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Send an alert notification.
        
        Args:
            message: Alert message
            level: Alert severity level
            webhook_url: Optional webhook URL override
            title: Optional custom title
            fields: Optional additional fields
            
        Returns:
            True if sent successfully
        """
        level_config = {
            AlertLevel.INFO: ("ℹ️ Info", self.COLORS["info"]),
            AlertLevel.SUCCESS: ("✅ Success", self.COLORS["success"]),
            AlertLevel.WARNING: ("⚠️ Warning", self.COLORS["warning"]),
            AlertLevel.ERROR: ("❌ Error", self.COLORS["error"]),
            AlertLevel.CRITICAL: ("🚨 Critical", self.COLORS["critical"]),
        }
        
        default_title, color = level_config.get(level, level_config[AlertLevel.INFO])
        
        embed = Embed(
            title=title or default_title,
            description=message,
            color=color,
            timestamp=datetime.utcnow().isoformat() + "Z",
            footer_text="Card Checker Alert",
        )
        
        if fields:
            for name, value in fields.items():
                embed.add_field(name, value, inline=True)
        
        return await self.send(webhook_url=webhook_url, embed=embed)
    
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
        
        # Determine overall status color
        if live > 0 and errors == 0:
            color = self.COLORS["success"]
        elif errors > total * 0.1:  # More than 10% errors
            color = self.COLORS["warning"]
        else:
            color = self.COLORS["info"]
        
        embed = Embed(
            title="📊 Batch Check Complete",
            color=color,
            timestamp=datetime.utcnow().isoformat() + "Z",
            footer_text="Card Checker",
        )
        
        embed.add_field("📦 Total", str(total), inline=True)
        embed.add_field("✅ Live", f"{live} ({live_rate:.1f}%)", inline=True)
        embed.add_field("❌ Dead", str(dead), inline=True)
        embed.add_field("⚠️ Errors", str(errors), inline=True)
        embed.add_field("⏱️ Duration", f"{duration_seconds:.1f}s", inline=True)
        embed.add_field("⚡ Speed", f"{speed:.1f}/s", inline=True)
        
        return await self.send(webhook_url=webhook_url, embed=embed)
    
    async def send_stats(
        self,
        stats: Dict[str, Any],
        webhook_url: Optional[str] = None
    ) -> bool:
        """
        Send statistics summary.
        
        Args:
            stats: Statistics dictionary
            webhook_url: Optional webhook URL override
            
        Returns:
            True if sent successfully
        """
        embed = Embed(
            title="📈 Card Checker Statistics",
            color=self.COLORS["info"],
            timestamp=datetime.utcnow().isoformat() + "Z",
            footer_text="Card Checker",
        )
        
        for key, value in stats.items():
            name = key.replace("_", " ").title()
            embed.add_field(name, str(value), inline=True)
        
        return await self.send(webhook_url=webhook_url, embed=embed)
    
    def get_stats(self) -> Dict[str, int]:
        """Get webhook sending statistics."""
        return self._stats.copy()
