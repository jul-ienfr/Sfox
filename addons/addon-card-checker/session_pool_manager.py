"""
Session Pool Manager - Browser session pool management with warmup and reuse.

Manages a pool of pre-warmed browser sessions for faster test execution.

Features:
- Pool of hot browser sessions
- Session warmup (pre-navigation)
- Cookie persistence across tests
- Session rotation for anti-detection
- Session recycling and reuse
- Automatic cleanup of old sessions
- Session health monitoring
- Concurrent session management

Benefits:
- Faster test execution (no browser startup delay)
- Reduced resource usage through reuse
- Better anti-detection through realistic behavior
- Cookie persistence for authenticated tests
- Session rotation prevents fingerprinting
"""

import asyncio
import logging
import json
import time
import random
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger("addon-card-checker.session_pool_manager")


class SessionState(Enum):
    """Session state."""
    INITIALIZING = "initializing"
    WARMING_UP = "warming_up"
    READY = "ready"
    IN_USE = "in_use"
    EXPIRED = "expired"
    FAILED = "failed"


@dataclass
class SessionConfig:
    """Configuration for session pool."""
    pool_size: int = 3  # Number of sessions to maintain
    warmup_url: str = "https://example.com"  # URL for warmup
    max_age: int = 3600  # Max session age in seconds
    max_uses: int = 10  # Max uses per session before recycling
    warmup_enabled: bool = True
    cookie_persistence: bool = True
    rotation_interval: int = 300  # Seconds between rotations
    cleanup_interval: int = 60  # Seconds between cleanup runs
    max_concurrent: int = 5  # Max concurrent sessions


@dataclass
class BrowserSession:
    """Browser session wrapper."""
    session_id: str
    browser: Any  # Browser instance
    context: Any  # Browser context
    page: Optional[Any] = None  # Current page
    created_at: datetime = field(default_factory=datetime.now)
    last_used: datetime = field(default_factory=datetime.now)
    use_count: int = 0
    state: SessionState = SessionState.INITIALIZING
    metadata: Dict[str, Any] = field(default_factory=dict)

    def age(self) -> float:
        """Get session age in seconds."""
        return (datetime.now() - self.created_at).total_seconds()

    def idle_time(self) -> float:
        """Get time since last use in seconds."""
        return (datetime.now() - self.last_used).total_seconds()

    def is_expired(self, max_age: int, max_uses: int) -> bool:
        """Check if session is expired."""
        return self.age() > max_age or self.use_count >= max_uses

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "session_id": self.session_id,
            "created_at": self.created_at.isoformat(),
            "last_used": self.last_used.isoformat(),
            "use_count": self.use_count,
            "age": self.age(),
            "idle_time": self.idle_time(),
            "state": self.state.value,
            "metadata": self.metadata
        }


class SessionPoolManager:
    """
    Manages a pool of pre-warmed browser sessions.

    Maintains a pool of ready-to-use browser sessions to reduce
    test startup time and improve anti-detection.
    """

    def __init__(self, config: SessionConfig, data_dir: Path):
        """
        Initialize session pool manager.

        Args:
            config: Session pool configuration
            data_dir: Data directory for cookie storage
        """
        self.config = config
        self.data_dir = Path(data_dir)

        # Session pool
        self.sessions: Dict[str, BrowserSession] = {}
        self.available_sessions: asyncio.Queue = asyncio.Queue()
        self.session_lock = asyncio.Lock()

        # Statistics
        self.total_sessions_created = 0
        self.total_sessions_recycled = 0
        self.total_sessions_expired = 0

        # Background tasks
        self.cleanup_task: Optional[asyncio.Task] = None
        self.rotation_task: Optional[asyncio.Task] = None
        self.warmup_tasks: List[asyncio.Task] = []

        # Cookie storage
        self.cookie_dir = self.data_dir / "session_cookies"
        self.cookie_dir.mkdir(parents=True, exist_ok=True)

        # State
        self.running = False
        self.initialized = False

        logger.info("Session pool manager initialized")

    async def initialize(self):
        """Initialize the session pool."""
        if self.initialized:
            logger.warning("Session pool already initialized")
            return

        logger.info(f"Initializing session pool with {self.config.pool_size} sessions")

        # Create initial sessions
        for i in range(self.config.pool_size):
            try:
                session = await self._create_session()
                if session:
                    await self.available_sessions.put(session.session_id)
            except Exception as e:
                logger.error(f"Failed to create initial session {i}: {e}")

        # Start background tasks
        self.running = True
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        self.rotation_task = asyncio.create_task(self._rotation_loop())

        self.initialized = True
        logger.info("Session pool initialization complete")

    async def shutdown(self):
        """Shutdown the session pool."""
        logger.info("Shutting down session pool")

        self.running = False

        # Cancel background tasks
        if self.cleanup_task:
            self.cleanup_task.cancel()
        if self.rotation_task:
            self.rotation_task.cancel()

        for task in self.warmup_tasks:
            task.cancel()

        # Close all sessions
        async with self.session_lock:
            for session_id, session in list(self.sessions.items()):
                await self._close_session(session)

        self.sessions.clear()
        self.initialized = False

        logger.info("Session pool shutdown complete")

    async def get_session(self, timeout: float = 30.0) -> Optional[BrowserSession]:
        """
        Get an available session from the pool.

        Args:
            timeout: Timeout in seconds to wait for session

        Returns:
            Browser session or None if timeout
        """
        try:
            # Wait for available session
            session_id = await asyncio.wait_for(
                self.available_sessions.get(),
                timeout=timeout
            )

            async with self.session_lock:
                session = self.sessions.get(session_id)

                if not session:
                    logger.warning(f"Session {session_id} not found in pool")
                    return None

                # Check if session is still valid
                if session.is_expired(self.config.max_age, self.config.max_uses):
                    logger.info(f"Session {session_id} expired, recycling")
                    await self._recycle_session(session)
                    return await self.get_session(timeout)

                # Mark as in use
                session.state = SessionState.IN_USE
                session.last_used = datetime.now()
                session.use_count += 1

                logger.debug(f"Session {session_id} acquired (uses: {session.use_count})")
                return session

        except asyncio.TimeoutError:
            logger.warning(f"Timeout waiting for session after {timeout}s")
            # Try to create new session on demand
            session = await self._create_session()
            if session:
                session.state = SessionState.IN_USE
                return session
            return None

        except Exception as e:
            logger.error(f"Error getting session: {e}", exc_info=True)
            return None

    async def release_session(self, session: BrowserSession):
        """
        Release a session back to the pool.

        Args:
            session: Session to release
        """
        async with self.session_lock:
            if session.session_id not in self.sessions:
                logger.warning(f"Session {session.session_id} not in pool")
                return

            # Check if session should be recycled
            if session.is_expired(self.config.max_age, self.config.max_uses):
                logger.info(f"Session {session.session_id} expired, recycling")
                await self._recycle_session(session)
                return

            # Mark as ready
            session.state = SessionState.READY
            await self.available_sessions.put(session.session_id)

            logger.debug(f"Session {session.session_id} released")

    async def _create_session(self) -> Optional[BrowserSession]:
        """Create a new browser session."""
        session_id = f"session_{self.total_sessions_created}_{int(time.time())}"

        try:
            logger.info(f"Creating session {session_id}")

            # Check if we can use Camoufox
            try:
                try:
                    from camoufox.async_api import AsyncCamoufox as Camoufox
                except ImportError:
                    from camoufox.async_api import Camoufox

                # Binaire local (Navigateur/Camoufox/)
                _camoufox_exe = Path(__file__).resolve().parents[2] / "Navigateur" / "Camoufox" / "camoufox.exe"
                _exe_kw = {"executable_path": str(_camoufox_exe)} if _camoufox_exe.exists() else {}

                # Create browser instance
                browser = await Camoufox(
                    headless=True,
                    humanize=True,
                    **_exe_kw,
                )

                # Create context
                context_options = {}

                # Load cookies if persistence enabled
                if self.config.cookie_persistence:
                    cookie_file = self.cookie_dir / f"{session_id}.json"
                    if cookie_file.exists():
                        with open(cookie_file, 'r', encoding='utf-8') as f:
                            cookies = json.load(f)
                            context_options['cookies'] = cookies

                context = await browser.new_context(**context_options)

                # Create page
                page = await context.new_page()

                # Create session object
                session = BrowserSession(
                    session_id=session_id,
                    browser=browser,
                    context=context,
                    page=page,
                    state=SessionState.INITIALIZING
                )

                # Store in pool
                async with self.session_lock:
                    self.sessions[session_id] = session
                    self.total_sessions_created += 1

                # Warmup session
                if self.config.warmup_enabled:
                    await self.warmup_session(session)
                else:
                    session.state = SessionState.READY

                logger.info(f"Session {session_id} created successfully")
                return session

            except ImportError:
                logger.warning("Camoufox not available, using Playwright")

                from playwright.async_api import async_playwright

                playwright = await async_playwright().start()
                browser = await playwright.chromium.launch(headless=True)
                context = await browser.new_context()
                page = await context.new_page()

                session = BrowserSession(
                    session_id=session_id,
                    browser=browser,
                    context=context,
                    page=page,
                    state=SessionState.READY
                )

                async with self.session_lock:
                    self.sessions[session_id] = session
                    self.total_sessions_created += 1

                return session

        except Exception as e:
            logger.error(f"Failed to create session {session_id}: {e}", exc_info=True)
            return None

    async def warmup_session(self, session: BrowserSession):
        """
        Warmup a session by navigating and simulating activity.

        Args:
            session: Session to warmup
        """
        try:
            logger.info(f"Warming up session {session.session_id}")
            session.state = SessionState.WARMING_UP

            if not session.page:
                logger.warning("Session has no page for warmup")
                session.state = SessionState.READY
                return

            # Navigate to warmup URL
            await session.page.goto(self.config.warmup_url, wait_until="networkidle")

            # Simulate human behavior
            await self._simulate_human_activity(session.page)

            # Save cookies if persistence enabled
            if self.config.cookie_persistence:
                await self._save_cookies(session)

            session.state = SessionState.READY
            session.metadata['warmed_up'] = True
            session.metadata['warmup_url'] = self.config.warmup_url

            logger.info(f"Session {session.session_id} warmup complete")

        except Exception as e:
            logger.error(f"Failed to warmup session {session.session_id}: {e}")
            session.state = SessionState.FAILED

    async def _simulate_human_activity(self, page):
        """Simulate human-like activity on page."""
        try:
            # Random scroll
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight / 2)")
            await asyncio.sleep(random.uniform(0.5, 1.5))

            # Random mouse movement
            await page.mouse.move(
                random.randint(100, 500),
                random.randint(100, 500)
            )
            await asyncio.sleep(random.uniform(0.3, 0.8))

            # Scroll back up
            await page.evaluate("window.scrollTo(0, 0)")
            await asyncio.sleep(random.uniform(0.5, 1.0))

        except Exception as e:
            logger.debug(f"Error simulating activity: {e}")

    async def _save_cookies(self, session: BrowserSession):
        """Save session cookies."""
        try:
            if not session.context:
                return

            cookies = await session.context.cookies()
            cookie_file = self.cookie_dir / f"{session.session_id}.json"

            with open(cookie_file, 'w', encoding='utf-8') as f:
                json.dump(cookies, f, indent=2)

            logger.debug(f"Saved {len(cookies)} cookies for session {session.session_id}")

        except Exception as e:
            logger.error(f"Failed to save cookies: {e}")

    async def _recycle_session(self, session: BrowserSession):
        """Recycle an expired session."""
        try:
            logger.info(f"Recycling session {session.session_id}")

            # Close old session
            await self._close_session(session)

            # Remove from pool
            async with self.session_lock:
                if session.session_id in self.sessions:
                    del self.sessions[session.session_id]
                self.total_sessions_recycled += 1

            # Create new session
            new_session = await self._create_session()
            if new_session:
                await self.available_sessions.put(new_session.session_id)

        except Exception as e:
            logger.error(f"Failed to recycle session: {e}")

    async def _close_session(self, session: BrowserSession):
        """Close a browser session."""
        try:
            # Save cookies before closing
            if self.config.cookie_persistence:
                await self._save_cookies(session)

            # Close page
            if session.page:
                await session.page.close()

            # Close context
            if session.context:
                await session.context.close()

            # Close browser
            if session.browser:
                if hasattr(session.browser, 'close'):
                    await session.browser.close()

            logger.debug(f"Session {session.session_id} closed")

        except Exception as e:
            logger.error(f"Error closing session {session.session_id}: {e}")

    async def rotate_sessions(self):
        """
        Rotate sessions to prevent fingerprinting.

        Recycles the oldest session and creates a new one.
        """
        async with self.session_lock:
            if not self.sessions:
                return

            # Find oldest session
            oldest_session = min(
                self.sessions.values(),
                key=lambda s: s.created_at
            )

            # Don't rotate if in use
            if oldest_session.state == SessionState.IN_USE:
                logger.debug("Oldest session in use, skipping rotation")
                return

            logger.info(f"Rotating session {oldest_session.session_id}")
            await self._recycle_session(oldest_session)

    async def cleanup_old_sessions(self):
        """Clean up expired sessions."""
        async with self.session_lock:
            expired_sessions = []

            for session_id, session in self.sessions.items():
                if session.state != SessionState.IN_USE:
                    if session.is_expired(self.config.max_age, self.config.max_uses):
                        expired_sessions.append(session)

            for session in expired_sessions:
                logger.info(f"Cleaning up expired session {session.session_id}")
                await self._recycle_session(session)
                self.total_sessions_expired += 1

    async def _cleanup_loop(self):
        """Background task for cleanup."""
        while self.running:
            try:
                await asyncio.sleep(self.config.cleanup_interval)
                await self.cleanup_old_sessions()
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}", exc_info=True)

    async def _rotation_loop(self):
        """Background task for session rotation."""
        while self.running:
            try:
                await asyncio.sleep(self.config.rotation_interval)
                await self.rotate_sessions()
            except Exception as e:
                logger.error(f"Error in rotation loop: {e}", exc_info=True)

    def get_pool_stats(self) -> Dict[str, Any]:
        """
        Get pool statistics.

        Returns:
            Pool statistics dictionary
        """
        active_sessions = len([
            s for s in self.sessions.values()
            if s.state == SessionState.IN_USE
        ])

        ready_sessions = len([
            s for s in self.sessions.values()
            if s.state == SessionState.READY
        ])

        return {
            "timestamp": datetime.now().isoformat(),
            "total_sessions": len(self.sessions),
            "active_sessions": active_sessions,
            "ready_sessions": ready_sessions,
            "total_created": self.total_sessions_created,
            "total_recycled": self.total_sessions_recycled,
            "total_expired": self.total_sessions_expired,
            "sessions": [s.to_dict() for s in self.sessions.values()]
        }

    async def scale_pool(self, new_size: int):
        """
        Scale the pool to a new size.

        Args:
            new_size: New pool size
        """
        current_size = len(self.sessions)

        if new_size > current_size:
            # Scale up
            logger.info(f"Scaling pool up from {current_size} to {new_size}")
            for i in range(new_size - current_size):
                session = await self._create_session()
                if session:
                    await self.available_sessions.put(session.session_id)

        elif new_size < current_size:
            # Scale down
            logger.info(f"Scaling pool down from {current_size} to {new_size}")
            sessions_to_remove = current_size - new_size

            async with self.session_lock:
                # Remove ready sessions first
                ready_sessions = [
                    s for s in self.sessions.values()
                    if s.state == SessionState.READY
                ]

                for session in ready_sessions[:sessions_to_remove]:
                    await self._close_session(session)
                    del self.sessions[session.session_id]

        self.config.pool_size = new_size

    async def warm_all_sessions(self):
        """Warmup all sessions in the pool."""
        async with self.session_lock:
            tasks = []
            for session in self.sessions.values():
                if session.state == SessionState.READY:
                    tasks.append(self.warmup_session(session))

            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

    def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a specific session.

        Args:
            session_id: Session ID

        Returns:
            Session info or None
        """
        session = self.sessions.get(session_id)
        if session:
            return session.to_dict()
        return None

    async def refresh_session(self, session: BrowserSession):
        """
        Refresh a session (re-warmup).

        Args:
            session: Session to refresh
        """
        if session.state == SessionState.IN_USE:
            logger.warning("Cannot refresh session in use")
            return

        await self.warmup_session(session)


# Context manager for session usage
class SessionContext:
    """Context manager for automatic session acquisition and release."""

    def __init__(self, pool_manager: SessionPoolManager, timeout: float = 30.0):
        """
        Initialize session context.

        Args:
            pool_manager: Session pool manager
            timeout: Timeout for session acquisition
        """
        self.pool_manager = pool_manager
        self.timeout = timeout
        self.session: Optional[BrowserSession] = None

    async def __aenter__(self) -> Optional[BrowserSession]:
        """Acquire session."""
        self.session = await self.pool_manager.get_session(self.timeout)
        return self.session

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Release session."""
        if self.session:
            await self.pool_manager.release_session(self.session)
        return False
