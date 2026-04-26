"""
Addon Browser Stealth - Browser fingerprinting and session management

This addon provides comprehensive browser anti-detection functionality including:
- Canvas, WebGL, and Audio fingerprint randomization
- User-Agent and timezone/locale randomization
- Browser session pool management with warmup
- Cookie persistence and session rotation

Usage:
    from addons.addon_browser_stealth import FingerprintRandomizer, SessionPoolManager

    # Fingerprint randomization
    randomizer = FingerprintRandomizer()
    profile = randomizer.generate_profile()
    await randomizer.apply_to_page(page, profile)

    # Session pool
    pool = SessionPoolManager(config, data_dir)
    await pool.initialize()
    session = await pool.get_session()
"""

from .fingerprint import (
    FingerprintConfig,
    FingerprintProfile,
    FingerprintRandomizer,
    create_randomizer
)

from .session_pool import (
    SessionState,
    SessionConfig,
    BrowserSession,
    SessionPoolManager,
    SessionContext
)

__version__ = "1.0.0"
__author__ = "Swiftfox Team"

__all__ = [
    # Fingerprint
    "FingerprintConfig",
    "FingerprintProfile",
    "FingerprintRandomizer",
    "create_randomizer",
    # Session Pool
    "SessionState",
    "SessionConfig",
    "BrowserSession",
    "SessionPoolManager",
    "SessionContext"
]
