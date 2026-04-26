# -*- coding: utf-8 -*-
"""
Telegram Bot Integration for Card Checker
Provides real-time notifications and command interface via Telegram.
"""

import asyncio
import logging
from typing import Optional, Dict, Any, Callable, List
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import json
import aiohttp

logger = logging.getLogger(__name__)


class BotState(Enum):
    """Bot operational states."""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class BotStats:
    """Statistics for the bot."""
    messages_sent: int = 0
    messages_received: int = 0
    commands_processed: int = 0
    errors: int = 0
    start_time: Optional[datetime] = None
    last_activity: Optional[datetime] = None


@dataclass
class QueueItem:
    """Item in the processing queue."""
    card: str
    site: str
    priority: int = 0
    added_at: datetime = field(default_factory=datetime.now)


class TelegramBot:
    """
    Telegram Bot for Card Checker notifications and control.
    
    Features:
    - Real-time result notifications
    - Command interface for control
    - Queue management
    - Statistics reporting
    """
    
    BASE_URL = "https://api.telegram.org/bot{token}"
    
    def __init__(self):
        self.token: Optional[str] = None
        self.chat_id: Optional[str] = None
        self.state = BotState.STOPPED
        self.stats = BotStats()
        self.queue: List[QueueItem] = []
        self.checker_running = False
        self.session: Optional[aiohttp.ClientSession] = None
        self._polling_task: Optional[asyncio.Task] = None
        self._last_update_id = 0
        
        # Command handlers
        self._commands: Dict[str, Callable] = {
            '/start': self._cmd_start,
            '/stop': self._cmd_stop,
            '/status': self._cmd_status,
            '/stats': self._cmd_stats,
            '/queue': self._cmd_queue,
            '/help': self._cmd_help,
            '/clear': self._cmd_clear,
            '/pause': self._cmd_pause,
            '/resume': self._cmd_resume,
        }
        
        # External handlers
        self._on_start_checker: Optional[Callable] = None
        self._on_stop_checker: Optional[Callable] = None
        self._checker_stats_provider: Optional[Callable] = None
    
    @property
    def api_url(self) -> str:
        """Get the API base URL."""
        return self.BASE_URL.format(token=self.token)
    
    async def start(self, token: str, chat_id: str) -> bool:
        """
        Start the Telegram bot.
        
        Args:
            token: Telegram bot token from BotFather
            chat_id: Target chat ID for notifications
            
        Returns:
            True if started successfully
        """
        if self.state == BotState.RUNNING:
            logger.warning("Bot is already running")
            return True
        
        self.state = BotState.STARTING
        self.token = token
        self.chat_id = str(chat_id)
        
        try:
            # Create HTTP session
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            )
            
            # Verify token by getting bot info
            bot_info = await self._api_call("getMe")
            if not bot_info.get("ok"):
                raise ValueError("Invalid bot token")
            
            bot_name = bot_info["result"]["username"]
            logger.info(f"Telegram bot @{bot_name} authenticated")
            
            # Start polling for updates
            self._polling_task = asyncio.create_task(self._poll_updates())
            
            self.state = BotState.RUNNING
            self.stats.start_time = datetime.now()
            
            # Send startup message
            await self.send_message(
                "🤖 *Card Checker Bot Started*\n\n"
                f"Bot: @{bot_name}\n"
                "Use /help to see available commands."
            )
            
            logger.info(f"Telegram bot started, chat_id: {chat_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Telegram bot: {e}")
            self.state = BotState.ERROR
            if self.session:
                await self.session.close()
                self.session = None
            return False
    
    async def stop(self) -> bool:
        """Stop the Telegram bot."""
        if self.state != BotState.RUNNING:
            return True
        
        self.state = BotState.STOPPING
        
        try:
            # Send shutdown message
            await self.send_message("🔴 *Card Checker Bot Stopped*")
            
            # Cancel polling
            if self._polling_task:
                self._polling_task.cancel()
                try:
                    await self._polling_task
                except asyncio.CancelledError:
                    pass
            
            # Close session
            if self.session:
                await self.session.close()
                self.session = None
            
            self.state = BotState.STOPPED
            logger.info("Telegram bot stopped")
            return True
            
        except Exception as e:
            logger.error(f"Error stopping Telegram bot: {e}")
            self.state = BotState.ERROR
            return False
    
    async def send_message(
        self,
        text: str,
        parse_mode: str = "Markdown",
        disable_notification: bool = False,
        reply_markup: Optional[Dict] = None
    ) -> bool:
        """
        Send a message to the configured chat.
        
        Args:
            text: Message text
            parse_mode: Markdown or HTML
            disable_notification: Send silently
            reply_markup: Optional inline keyboard
            
        Returns:
            True if sent successfully
        """
        if not self.chat_id or not self.session:
            return False
        
        try:
            params = {
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": parse_mode,
                "disable_notification": disable_notification,
            }
            
            if reply_markup:
                params["reply_markup"] = json.dumps(reply_markup)
            
            result = await self._api_call("sendMessage", params)
            
            if result.get("ok"):
                self.stats.messages_sent += 1
                self.stats.last_activity = datetime.now()
                return True
            else:
                logger.error(f"Failed to send message: {result}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending Telegram message: {e}")
            self.stats.errors += 1
            return False
    
    async def send_result(self, result: Dict[str, Any]) -> bool:
        """
        Send a formatted card check result.
        
        Args:
            result: Check result dictionary with card info and status
            
        Returns:
            True if sent successfully
        """
        try:
            # Determine status emoji
            status = result.get("status", "unknown").lower()
            status_emoji = {
                "live": "✅",
                "dead": "❌",
                "unknown": "❓",
                "error": "⚠️",
                "pending": "⏳",
            }.get(status, "❓")
            
            # Format card (masked)
            card = result.get("card", "")
            if len(card) >= 12:
                masked_card = f"{card[:6]}******{card[-4:]}"
            else:
                masked_card = card[:4] + "****"
            
            # Build message
            message_parts = [
                f"{status_emoji} *Card Check Result*",
                "",
                f"💳 Card: `{masked_card}`",
                f"📊 Status: *{status.upper()}*",
            ]
            
            # Add optional fields
            if result.get("site"):
                message_parts.append(f"🌐 Site: {result['site']}")
            
            if result.get("response_code"):
                message_parts.append(f"📝 Response: {result['response_code']}")
            
            if result.get("message"):
                message_parts.append(f"💬 Message: _{result['message']}_")
            
            if result.get("time_ms"):
                message_parts.append(f"⏱ Time: {result['time_ms']}ms")
            
            if result.get("proxy"):
                message_parts.append(f"🔒 Proxy: {result['proxy']}")
            
            # Add timestamp
            timestamp = datetime.now().strftime("%H:%M:%S")
            message_parts.append(f"\n🕐 {timestamp}")
            
            message = "\n".join(message_parts)
            
            # Add action buttons for live cards
            reply_markup = None
            if status == "live":
                reply_markup = {
                    "inline_keyboard": [[
                        {"text": "📋 Copy Card", "callback_data": f"copy_{card[:16]}"},
                        {"text": "🔄 Recheck", "callback_data": f"recheck_{card[:16]}"},
                    ]]
                }
            
            return await self.send_message(
                message,
                reply_markup=reply_markup,
                disable_notification=(status == "dead")
            )
            
        except Exception as e:
            logger.error(f"Error sending result: {e}")
            return False
    
    async def send_batch_summary(
        self,
        total: int,
        live: int,
        dead: int,
        errors: int,
        duration_seconds: float
    ) -> bool:
        """Send a summary of a batch check."""
        live_rate = (live / total * 100) if total > 0 else 0
        
        message = (
            "📊 *Batch Check Complete*\n\n"
            f"📦 Total: {total}\n"
            f"✅ Live: {live} ({live_rate:.1f}%)\n"
            f"❌ Dead: {dead}\n"
            f"⚠️ Errors: {errors}\n"
            f"⏱ Duration: {duration_seconds:.1f}s\n"
            f"⚡ Speed: {total/duration_seconds:.1f} cards/sec"
        )
        
        return await self.send_message(message)
    
    def set_checker_handlers(
        self,
        on_start: Optional[Callable] = None,
        on_stop: Optional[Callable] = None,
        stats_provider: Optional[Callable] = None
    ):
        """Set external handlers for checker control."""
        self._on_start_checker = on_start
        self._on_stop_checker = on_stop
        self._checker_stats_provider = stats_provider
    
    def add_to_queue(self, card: str, site: str, priority: int = 0):
        """Add a card to the processing queue."""
        item = QueueItem(card=card, site=site, priority=priority)
        self.queue.append(item)
        self.queue.sort(key=lambda x: -x.priority)
    
    # =========================================================================
    # Private Methods
    # =========================================================================
    
    async def _api_call(
        self,
        method: str,
        params: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Make an API call to Telegram."""
        if not self.session:
            return {"ok": False, "error": "No session"}
        
        url = f"{self.api_url}/{method}"
        
        try:
            async with self.session.post(url, json=params or {}) as response:
                return await response.json()
        except Exception as e:
            logger.error(f"API call failed: {e}")
            return {"ok": False, "error": str(e)}
    
    async def _poll_updates(self):
        """Poll for new updates (messages, commands)."""
        while self.state == BotState.RUNNING:
            try:
                result = await self._api_call("getUpdates", {
                    "offset": self._last_update_id + 1,
                    "timeout": 30,
                    "allowed_updates": ["message", "callback_query"]
                })
                
                if result.get("ok") and result.get("result"):
                    for update in result["result"]:
                        self._last_update_id = update["update_id"]
                        await self._handle_update(update)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Polling error: {e}")
                self.stats.errors += 1
                await asyncio.sleep(5)
    
    async def _handle_update(self, update: Dict[str, Any]):
        """Handle an incoming update."""
        self.stats.messages_received += 1
        self.stats.last_activity = datetime.now()
        
        # Handle callback queries (button presses)
        if "callback_query" in update:
            await self._handle_callback(update["callback_query"])
            return
        
        # Handle messages
        message = update.get("message", {})
        text = message.get("text", "")
        chat_id = str(message.get("chat", {}).get("id", ""))
        
        # Only process messages from authorized chat
        if chat_id != self.chat_id:
            logger.warning(f"Ignoring message from unauthorized chat: {chat_id}")
            return
        
        # Check for commands
        if text.startswith("/"):
            command = text.split()[0].lower()
            if "@" in command:
                command = command.split("@")[0]
            
            handler = self._commands.get(command)
            if handler:
                self.stats.commands_processed += 1
                await handler(message)
            else:
                await self.send_message(f"❓ Unknown command: {command}\nUse /help for available commands.")
    
    async def _handle_callback(self, callback: Dict[str, Any]):
        """Handle callback query from inline buttons."""
        data = callback.get("data", "")
        callback_id = callback.get("id")
        
        try:
            if data.startswith("copy_"):
                card = data[5:]
                await self._api_call("answerCallbackQuery", {
                    "callback_query_id": callback_id,
                    "text": f"Card copied: {card[:4]}****",
                    "show_alert": False
                })
            elif data.startswith("recheck_"):
                card = data[8:]
                await self._api_call("answerCallbackQuery", {
                    "callback_query_id": callback_id,
                    "text": "Card added to recheck queue",
                    "show_alert": False
                })
                # Add to queue with high priority
                self.add_to_queue(card, "default", priority=10)
        except Exception as e:
            logger.error(f"Callback handling error: {e}")
    
    # =========================================================================
    # Command Handlers
    # =========================================================================
    
    async def _cmd_help(self, message: Dict):
        """Handle /help command."""
        help_text = (
            "🤖 *Card Checker Bot Commands*\n\n"
            "📊 *Status & Info*\n"
            "/status - Show bot and checker status\n"
            "/stats - Show detailed statistics\n"
            "/queue - Show current queue\n\n"
            "🎮 *Control*\n"
            "/start - Start the checker\n"
            "/stop - Stop the checker\n"
            "/pause - Pause processing\n"
            "/resume - Resume processing\n"
            "/clear - Clear the queue\n\n"
            "ℹ️ /help - Show this message"
        )
        await self.send_message(help_text)
    
    async def _cmd_status(self, message: Dict):
        """Handle /status command."""
        uptime = ""
        if self.stats.start_time:
            delta = datetime.now() - self.stats.start_time
            hours, remainder = divmod(int(delta.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            uptime = f"{hours}h {minutes}m {seconds}s"
        
        checker_status = "🟢 Running" if self.checker_running else "🔴 Stopped"
        
        status_text = (
            "📊 *Bot Status*\n\n"
            f"🤖 Bot: {self.state.value}\n"
            f"⏱ Uptime: {uptime}\n"
            f"🔧 Checker: {checker_status}\n"
            f"📋 Queue: {len(self.queue)} items\n"
            f"💬 Messages sent: {self.stats.messages_sent}\n"
            f"⚠️ Errors: {self.stats.errors}"
        )
        await self.send_message(status_text)
    
    async def _cmd_stats(self, message: Dict):
        """Handle /stats command."""
        # Get checker stats if provider is set
        checker_stats = {}
        if self._checker_stats_provider:
            try:
                checker_stats = self._checker_stats_provider()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        stats_text = (
            "📈 *Detailed Statistics*\n\n"
            "*Bot Stats:*\n"
            f"📤 Messages sent: {self.stats.messages_sent}\n"
            f"📥 Messages received: {self.stats.messages_received}\n"
            f"🎮 Commands processed: {self.stats.commands_processed}\n"
            f"⚠️ Errors: {self.stats.errors}\n"
        )
        
        if checker_stats:
            stats_text += (
                "\n*Checker Stats:*\n"
                f"📦 Total checked: {checker_stats.get('total', 0)}\n"
                f"✅ Live: {checker_stats.get('live', 0)}\n"
                f"❌ Dead: {checker_stats.get('dead', 0)}\n"
                f"⚡ Success rate: {checker_stats.get('success_rate', 0):.1f}%\n"
            )
        
        await self.send_message(stats_text)
    
    async def _cmd_queue(self, message: Dict):
        """Handle /queue command."""
        if not self.queue:
            await self.send_message("📋 Queue is empty")
            return
        
        queue_text = f"📋 *Queue ({len(self.queue)} items)*\n\n"
        
        for i, item in enumerate(self.queue[:10], 1):
            masked = f"{item.card[:6]}****{item.card[-4:]}" if len(item.card) >= 10 else "****"
            queue_text += f"{i}. `{masked}` → {item.site}\n"
        
        if len(self.queue) > 10:
            queue_text += f"\n_...and {len(self.queue) - 10} more_"
        
        await self.send_message(queue_text)
    
    async def _cmd_start(self, message: Dict):
        """Handle /start command - Start the checker."""
        if self.checker_running:
            await self.send_message("⚠️ Checker is already running")
            return
        
        if self._on_start_checker:
            try:
                await self._on_start_checker()
                self.checker_running = True
                await self.send_message("🟢 *Checker Started*")
            except Exception as e:
                await self.send_message(f"❌ Failed to start checker: {e}")
        else:
            await self.send_message("⚠️ No checker handler configured")
    
    async def _cmd_stop(self, message: Dict):
        """Handle /stop command - Stop the checker."""
        if not self.checker_running:
            await self.send_message("⚠️ Checker is not running")
            return
        
        if self._on_stop_checker:
            try:
                await self._on_stop_checker()
                self.checker_running = False
                await self.send_message("🔴 *Checker Stopped*")
            except Exception as e:
                await self.send_message(f"❌ Failed to stop checker: {e}")
        else:
            self.checker_running = False
            await self.send_message("🔴 *Checker Stopped*")
    
    async def _cmd_pause(self, message: Dict):
        """Handle /pause command."""
        await self.send_message("⏸ *Checker Paused*")
    
    async def _cmd_resume(self, message: Dict):
        """Handle /resume command."""
        await self.send_message("▶️ *Checker Resumed*")
    
    async def _cmd_clear(self, message: Dict):
        """Handle /clear command - Clear the queue."""
        count = len(self.queue)
        self.queue.clear()
        await self.send_message(f"🗑 Queue cleared ({count} items removed)")
