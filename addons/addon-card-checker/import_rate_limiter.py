"""
Import Rate Limiter - Protect against massive card imports.

This module provides rate limiting functionality to prevent:
- DoS attacks through massive imports
- Memory saturation from importing too many cards
- System instability from concurrent import operations

Author: Swiftfox Team
Date: 2026-02-11
Priority: P0-CRITIQUE
"""

import time
import threading
from typing import Optional, Dict, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class ImportQuota:
    """
    Import quota configuration.

    Defines limits for card import operations to prevent abuse and ensure
    system stability.
    """
    max_cards_per_import: int = 10000  # Max cards in single import
    max_cards_per_hour: int = 50000    # Max cards per rolling hour
    max_cards_per_day: int = 200000    # Max cards per rolling day
    max_imports_per_minute: int = 5     # Max import operations per minute

    # Time windows (seconds)
    hour_window: int = 3600
    day_window: int = 86400
    minute_window: int = 60


@dataclass
class ImportStats:
    """
    Track import statistics.

    Maintains counters for cards and operations across different time windows.
    """
    cards_imported_hour: int = 0
    cards_imported_day: int = 0
    imports_this_minute: int = 0
    last_import_time: float = 0
    hour_reset_time: float = field(default_factory=time.time)
    day_reset_time: float = field(default_factory=time.time)
    minute_reset_time: float = field(default_factory=time.time)


class ImportRateLimiter:
    """
    Rate limiter for card imports.

    Prevents:
    - Importing too many cards at once (per-import limit)
    - DoS through massive imports (hourly/daily limits)
    - Memory saturation (total cards limit)
    - Concurrent import abuse (operations per minute)

    Thread-safe implementation using RLock for concurrent access.

    Usage:
        limiter = ImportRateLimiter()

        # Before import
        allowed, reason = limiter.check_import_allowed(card_count)
        if not allowed:
            raise ValueError(reason)

        # After successful import
        limiter.record_import(imported_count)
    """

    def __init__(self, quota: Optional[ImportQuota] = None):
        """
        Initialize rate limiter.

        Args:
            quota: Custom quota configuration (uses defaults if None)
        """
        self.quota = quota or ImportQuota()
        self.stats = ImportStats()
        self._lock = threading.RLock()
        self._enabled = True

    def check_import_allowed(self, card_count: int) -> Tuple[bool, str]:
        """
        Check if import is allowed based on current quotas.

        Args:
            card_count: Number of cards to import

        Returns:
            Tuple of (allowed, reason_if_denied)
            - allowed: True if import can proceed, False otherwise
            - reason: Empty string if allowed, error message if denied
        """
        if not self._enabled:
            return True, ""

        with self._lock:
            now = time.time()

            # Reset counters if windows expired
            self._reset_expired_windows(now)

            # Check 1: Cards per import limit
            if card_count > self.quota.max_cards_per_import:
                return False, (
                    f"Import size limit exceeded: {card_count} cards requested, "
                    f"max {self.quota.max_cards_per_import} per import"
                )

            # Check 2: Imports per minute limit
            if self.stats.imports_this_minute >= self.quota.max_imports_per_minute:
                wait_seconds = int(self.quota.minute_window - (now - self.stats.minute_reset_time))
                return False, (
                    f"Too many imports: {self.stats.imports_this_minute} in last minute, "
                    f"max {self.quota.max_imports_per_minute}. Wait {wait_seconds}s"
                )

            # Check 3: Cards per hour limit
            if self.stats.cards_imported_hour + card_count > self.quota.max_cards_per_hour:
                remaining = self.quota.max_cards_per_hour - self.stats.cards_imported_hour
                return False, (
                    f"Hourly quota exceeded: {self.stats.cards_imported_hour}/{self.quota.max_cards_per_hour} cards used, "
                    f"only {remaining} remaining"
                )

            # Check 4: Cards per day limit
            if self.stats.cards_imported_day + card_count > self.quota.max_cards_per_day:
                remaining = self.quota.max_cards_per_day - self.stats.cards_imported_day
                return False, (
                    f"Daily quota exceeded: {self.stats.cards_imported_day}/{self.quota.max_cards_per_day} cards used, "
                    f"only {remaining} remaining"
                )

            return True, ""

    def record_import(self, card_count: int):
        """
        Record an import operation.

        Updates all counters after a successful import.
        Should be called AFTER the import completes successfully.

        Args:
            card_count: Number of cards successfully imported
        """
        with self._lock:
            now = time.time()
            self._reset_expired_windows(now)

            self.stats.cards_imported_hour += card_count
            self.stats.cards_imported_day += card_count
            self.stats.imports_this_minute += 1
            self.stats.last_import_time = now

    def _reset_expired_windows(self, now: float):
        """
        Reset counters for expired time windows.

        Internal method called automatically by check_import_allowed and record_import.

        Args:
            now: Current timestamp
        """
        # Reset minute window
        if now - self.stats.minute_reset_time >= self.quota.minute_window:
            self.stats.imports_this_minute = 0
            self.stats.minute_reset_time = now

        # Reset hour window
        if now - self.stats.hour_reset_time >= self.quota.hour_window:
            self.stats.cards_imported_hour = 0
            self.stats.hour_reset_time = now

        # Reset day window
        if now - self.stats.day_reset_time >= self.quota.day_window:
            self.stats.cards_imported_day = 0
            self.stats.day_reset_time = now

    def get_stats(self) -> Dict:
        """
        Get current rate limiter statistics.

        Returns:
            Dictionary with quota configuration, current usage, and remaining quotas
        """
        with self._lock:
            now = time.time()
            return {
                "enabled": self._enabled,
                "quota": {
                    "max_per_import": self.quota.max_cards_per_import,
                    "max_per_hour": self.quota.max_cards_per_hour,
                    "max_per_day": self.quota.max_cards_per_day,
                    "max_imports_per_minute": self.quota.max_imports_per_minute,
                },
                "current": {
                    "cards_this_hour": self.stats.cards_imported_hour,
                    "cards_today": self.stats.cards_imported_day,
                    "imports_this_minute": self.stats.imports_this_minute,
                    "last_import_ago_seconds": int(now - self.stats.last_import_time) if self.stats.last_import_time else None,
                },
                "remaining": {
                    "cards_this_hour": max(0, self.quota.max_cards_per_hour - self.stats.cards_imported_hour),
                    "cards_today": max(0, self.quota.max_cards_per_day - self.stats.cards_imported_day),
                    "imports_this_minute": max(0, self.quota.max_imports_per_minute - self.stats.imports_this_minute),
                },
                "windows": {
                    "minute_expires_in": int(self.quota.minute_window - (now - self.stats.minute_reset_time)),
                    "hour_expires_in": int(self.quota.hour_window - (now - self.stats.hour_reset_time)),
                    "day_expires_in": int(self.quota.day_window - (now - self.stats.day_reset_time)),
                }
            }

    def reset_stats(self):
        """
        Reset all statistics (admin function).

        Clears all counters and resets time windows.
        Use with caution - this bypasses all rate limits.
        """
        with self._lock:
            self.stats = ImportStats()

    def set_enabled(self, enabled: bool):
        """
        Enable or disable rate limiting.

        Args:
            enabled: True to enable rate limiting, False to disable
        """
        self._enabled = enabled

    def is_enabled(self) -> bool:
        """
        Check if rate limiting is enabled.

        Returns:
            True if rate limiting is active, False otherwise
        """
        return self._enabled

    def update_quota(self, **kwargs):
        """
        Update quota configuration.

        Args:
            **kwargs: Quota parameters to update (e.g., max_cards_per_import=5000)
        """
        with self._lock:
            for key, value in kwargs.items():
                if hasattr(self.quota, key):
                    setattr(self.quota, key, value)
                else:
                    raise ValueError(f"Unknown quota parameter: {key}")
