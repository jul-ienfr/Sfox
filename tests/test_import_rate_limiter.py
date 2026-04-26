"""
Tests for Import Rate Limiter.

Tests the P0-CRITIQUE feature that prevents DoS attacks through massive card imports.

Author: Swiftfox Team
Date: 2026-02-11
"""

import time
import threading
import pytest
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "addons" / "addon-card-checker"))

from import_rate_limiter import ImportRateLimiter, ImportQuota, ImportStats


class TestImportQuota:
    """Test ImportQuota configuration."""

    def test_default_quota(self):
        """Test default quota values."""
        quota = ImportQuota()

        assert quota.max_cards_per_import == 10000
        assert quota.max_cards_per_hour == 50000
        assert quota.max_cards_per_day == 200000
        assert quota.max_imports_per_minute == 5

    def test_custom_quota(self):
        """Test custom quota values."""
        quota = ImportQuota(
            max_cards_per_import=5000,
            max_cards_per_hour=25000,
            max_cards_per_day=100000,
            max_imports_per_minute=10
        )

        assert quota.max_cards_per_import == 5000
        assert quota.max_cards_per_hour == 25000
        assert quota.max_cards_per_day == 100000
        assert quota.max_imports_per_minute == 10


class TestImportStats:
    """Test ImportStats tracking."""

    def test_default_stats(self):
        """Test default stats values."""
        stats = ImportStats()

        assert stats.cards_imported_hour == 0
        assert stats.cards_imported_day == 0
        assert stats.imports_this_minute == 0
        assert stats.last_import_time == 0


class TestImportRateLimiter:
    """Test ImportRateLimiter functionality."""

    def test_initialization(self):
        """Test rate limiter initialization."""
        limiter = ImportRateLimiter()

        assert limiter.quota is not None
        assert limiter.stats is not None
        assert limiter.is_enabled() is True

    def test_initialization_with_custom_quota(self):
        """Test initialization with custom quota."""
        quota = ImportQuota(max_cards_per_import=1000)
        limiter = ImportRateLimiter(quota)

        assert limiter.quota.max_cards_per_import == 1000

    def test_enable_disable(self):
        """Test enabling and disabling rate limiting."""
        limiter = ImportRateLimiter()

        assert limiter.is_enabled() is True

        limiter.set_enabled(False)
        assert limiter.is_enabled() is False

        limiter.set_enabled(True)
        assert limiter.is_enabled() is True

    def test_disabled_allows_all(self):
        """Test that disabled limiter allows all imports."""
        limiter = ImportRateLimiter()
        limiter.set_enabled(False)

        # Try importing massive amount
        allowed, reason = limiter.check_import_allowed(1000000)

        assert allowed is True
        assert reason == ""

    def test_per_import_limit(self):
        """Test per-import limit enforcement."""
        quota = ImportQuota(max_cards_per_import=100)
        limiter = ImportRateLimiter(quota)

        # Within limit
        allowed, reason = limiter.check_import_allowed(50)
        assert allowed is True
        assert reason == ""

        # At limit
        allowed, reason = limiter.check_import_allowed(100)
        assert allowed is True
        assert reason == ""

        # Over limit
        allowed, reason = limiter.check_import_allowed(101)
        assert allowed is False
        assert "Import size limit exceeded" in reason
        assert "101" in reason
        assert "100" in reason

    def test_hourly_limit(self):
        """Test hourly limit enforcement."""
        quota = ImportQuota(
            max_cards_per_import=1000,
            max_cards_per_hour=500
        )
        limiter = ImportRateLimiter(quota)

        # First import
        allowed, reason = limiter.check_import_allowed(300)
        assert allowed is True
        limiter.record_import(300)

        # Second import within limit
        allowed, reason = limiter.check_import_allowed(100)
        assert allowed is True
        limiter.record_import(100)

        # Third import exceeds hourly limit
        allowed, reason = limiter.check_import_allowed(200)
        assert allowed is False
        assert "Hourly quota exceeded" in reason
        assert "400/500" in reason

        # Import within remaining quota
        allowed, reason = limiter.check_import_allowed(100)
        assert allowed is True

    def test_daily_limit(self):
        """Test daily limit enforcement."""
        quota = ImportQuota(
            max_cards_per_import=5000,
            max_cards_per_hour=10000,
            max_cards_per_day=5000
        )
        limiter = ImportRateLimiter(quota)

        # Import within daily limit
        allowed, reason = limiter.check_import_allowed(3000)
        assert allowed is True
        limiter.record_import(3000)

        # Second import exceeds daily limit
        allowed, reason = limiter.check_import_allowed(2500)
        assert allowed is False
        assert "Daily quota exceeded" in reason
        assert "3000/5000" in reason

        # Import within remaining quota
        allowed, reason = limiter.check_import_allowed(2000)
        assert allowed is True

    def test_imports_per_minute_limit(self):
        """Test imports per minute limit enforcement."""
        quota = ImportQuota(
            max_cards_per_import=1000,
            max_imports_per_minute=3
        )
        limiter = ImportRateLimiter(quota)

        # First 3 imports should succeed
        for i in range(3):
            allowed, reason = limiter.check_import_allowed(10)
            assert allowed is True, f"Import {i+1} should be allowed"
            limiter.record_import(10)

        # 4th import should be blocked
        allowed, reason = limiter.check_import_allowed(10)
        assert allowed is False
        assert "Too many imports" in reason
        assert "3 in last minute" in reason

    def test_window_reset(self):
        """Test that time windows reset correctly."""
        quota = ImportQuota(
            max_cards_per_import=1000,
            max_cards_per_hour=500,
            hour_window=1  # 1 second for testing
        )
        limiter = ImportRateLimiter(quota)

        # Fill hourly quota
        allowed, reason = limiter.check_import_allowed(500)
        assert allowed is True
        limiter.record_import(500)

        # Should be blocked
        allowed, reason = limiter.check_import_allowed(100)
        assert allowed is False

        # Wait for window to reset
        time.sleep(1.1)

        # Should be allowed again
        allowed, reason = limiter.check_import_allowed(100)
        assert allowed is True

    def test_record_import_updates_stats(self):
        """Test that recording imports updates statistics."""
        limiter = ImportRateLimiter()

        # Record first import
        limiter.record_import(100)

        stats = limiter.get_stats()
        assert stats["current"]["cards_this_hour"] == 100
        assert stats["current"]["cards_today"] == 100
        assert stats["current"]["imports_this_minute"] == 1

        # Record second import
        limiter.record_import(200)

        stats = limiter.get_stats()
        assert stats["current"]["cards_this_hour"] == 300
        assert stats["current"]["cards_today"] == 300
        assert stats["current"]["imports_this_minute"] == 2

    def test_get_stats(self):
        """Test get_stats returns complete information."""
        limiter = ImportRateLimiter()
        limiter.record_import(100)

        stats = limiter.get_stats()

        # Check structure
        assert "enabled" in stats
        assert "quota" in stats
        assert "current" in stats
        assert "remaining" in stats
        assert "windows" in stats

        # Check quota section
        assert stats["quota"]["max_per_import"] == 10000
        assert stats["quota"]["max_per_hour"] == 50000

        # Check current section
        assert stats["current"]["cards_this_hour"] == 100
        assert stats["current"]["cards_today"] == 100

        # Check remaining section
        assert stats["remaining"]["cards_this_hour"] == 49900
        assert stats["remaining"]["cards_today"] == 199900

    def test_reset_stats(self):
        """Test reset_stats clears all counters."""
        limiter = ImportRateLimiter()

        # Record some imports
        limiter.record_import(100)
        limiter.record_import(200)

        stats_before = limiter.get_stats()
        assert stats_before["current"]["cards_this_hour"] == 300

        # Reset
        limiter.reset_stats()

        stats_after = limiter.get_stats()
        assert stats_after["current"]["cards_this_hour"] == 0
        assert stats_after["current"]["cards_today"] == 0
        assert stats_after["current"]["imports_this_minute"] == 0

    def test_update_quota(self):
        """Test updating quota configuration."""
        limiter = ImportRateLimiter()

        # Update quota
        limiter.update_quota(
            max_cards_per_import=5000,
            max_cards_per_hour=25000
        )

        assert limiter.quota.max_cards_per_import == 5000
        assert limiter.quota.max_cards_per_hour == 25000

        # Original values unchanged
        assert limiter.quota.max_cards_per_day == 200000

    def test_update_quota_invalid_param(self):
        """Test that invalid quota parameters raise error."""
        limiter = ImportRateLimiter()

        with pytest.raises(ValueError, match="Unknown quota parameter"):
            limiter.update_quota(invalid_param=123)

    def test_thread_safety(self):
        """Test that rate limiter is thread-safe."""
        limiter = ImportRateLimiter()
        results = []

        def import_cards():
            for _ in range(10):
                allowed, reason = limiter.check_import_allowed(10)
                if allowed:
                    limiter.record_import(10)
                    results.append(True)
                else:
                    results.append(False)
                time.sleep(0.01)

        # Create multiple threads
        threads = [threading.Thread(target=import_cards) for _ in range(5)]

        # Start all threads
        for t in threads:
            t.start()

        # Wait for completion
        for t in threads:
            t.join()

        # Verify stats are consistent
        stats = limiter.get_stats()
        successful_imports = sum(1 for r in results if r)

        # The number of successful imports should match recorded stats
        assert stats["current"]["cards_this_hour"] == successful_imports * 10

    def test_realistic_scenario(self):
        """Test a realistic import scenario with multiple operations."""
        quota = ImportQuota(
            max_cards_per_import=1000,
            max_cards_per_hour=5000,
            max_cards_per_day=20000,
            max_imports_per_minute=10
        )
        limiter = ImportRateLimiter(quota)

        # Import 1: 500 cards
        allowed, _ = limiter.check_import_allowed(500)
        assert allowed is True
        limiter.record_import(500)

        # Import 2: 800 cards
        allowed, _ = limiter.check_import_allowed(800)
        assert allowed is True
        limiter.record_import(800)

        # Import 3: 500 cards (total 1800, within hourly limit)
        allowed, _ = limiter.check_import_allowed(500)
        assert allowed is True
        limiter.record_import(500)

        # Check stats
        stats = limiter.get_stats()
        assert stats["current"]["cards_this_hour"] == 1800
        assert stats["remaining"]["cards_this_hour"] == 3200

        # Import 4: 4000 cards (would exceed per-import limit of 1000)
        allowed, reason = limiter.check_import_allowed(4000)
        assert allowed is False
        assert "Import size limit exceeded" in reason or "Hourly quota exceeded" in reason

        # Import 5: 1000 cards (still within limit)
        allowed, _ = limiter.check_import_allowed(1000)
        assert allowed is True

    def test_dos_prevention(self):
        """Test that rate limiter prevents DoS attacks."""
        quota = ImportQuota(
            max_cards_per_import=10000,
            max_cards_per_hour=50000,
            max_cards_per_day=200000
        )
        limiter = ImportRateLimiter(quota)

        # Attempt to import 1 million cards
        allowed, reason = limiter.check_import_allowed(1000000)

        assert allowed is False
        assert "Import size limit exceeded" in reason
        assert "1000000" in reason
        assert "10000" in reason

    def test_memory_saturation_prevention(self):
        """Test that multiple large imports are blocked."""
        quota = ImportQuota(
            max_cards_per_import=10000,
            max_cards_per_hour=50000,
            max_imports_per_minute=10  # Allow enough imports per minute for this test
        )
        limiter = ImportRateLimiter(quota)

        # Import 6 batches of 10k cards (60k total)
        # Only first 5 should succeed (50k total)
        for i in range(5):
            allowed, reason = limiter.check_import_allowed(10000)
            assert allowed is True, f"Import {i+1} should be allowed"
            limiter.record_import(10000)

        # 6th import should be blocked (hourly quota)
        allowed, reason = limiter.check_import_allowed(10000)
        assert allowed is False
        assert "Hourly quota exceeded" in reason


class TestRateLimiterIntegration:
    """Integration tests with CardManager."""

    def test_integration_placeholder(self):
        """
        Placeholder for integration tests.

        These should test:
        - Rate limiter integration in CardManager
        - API endpoints for rate limit monitoring
        - Rate limit enforcement in import_csv/json/txt/smart
        """
        # These tests would require CardManager setup
        # Skipping for now as this is a unit test file
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
