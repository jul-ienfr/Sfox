"""
BIN Lookup Cache - Cache BIN info to avoid redundant API calls.

Performance Impact:
- Without cache: 10K cards = 10K network calls (~60-120s + rate limits)
- With cache: 10K cards = ~100 unique BINs = 100 network calls (~6-12s)
- Cache hit rate: typically 90-95% on large batches

Features:
- TTL-based expiration (default 24h)
- Persistent storage (JSON file)
- Thread-safe operations
- Auto-cleanup of expired entries
- Statistics tracking
"""

import json
import time
import threading
from pathlib import Path
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
import logging

logger = logging.getLogger("addon-card-checker.bin_cache")


@dataclass
class CachedBINInfo:
    """Cached BIN information with TTL."""
    bin: str
    brand: str
    type: str
    bank: str
    country: str
    country_code: str
    cached_at: float
    ttl: int = 86400  # 24h default

    def is_expired(self) -> bool:
        """Check if cache entry is expired."""
        return (time.time() - self.cached_at) > self.ttl

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BINCache:
    """
    Thread-safe cache for BIN lookups with TTL support.

    Features:
    - TTL-based expiration (default 24h)
    - Persistent storage (JSON file)
    - Thread-safe operations (RLock)
    - Auto-cleanup of expired entries
    - Statistics tracking (hits, misses, size)

    Performance:
    - Get: O(1) with ~0.01ms overhead
    - Set: O(1) with ~0.1ms overhead (includes save)
    - Cleanup: O(n) but only runs every 100 gets

    Thread Safety:
    - All operations use RLock for thread safety
    - Safe for concurrent access from multiple threads
    - Prevents race conditions during save/load

    Usage:
        cache = BINCache(data_dir)

        # Try cache first
        info = cache.get("411111")
        if info:
            print("Cache hit!")
        else:
            # Do expensive API call
            info = api_lookup("411111")
            cache.set("411111", info)
    """

    CACHE_FILE = "bin_cache.json"

    def __init__(self, data_dir: Path, default_ttl: int = 86400):
        """
        Initialize BIN cache.

        Args:
            data_dir: Directory to store cache file
            default_ttl: Default TTL in seconds (default 24h)
        """
        self.data_dir = Path(data_dir)
        self.cache_file = self.data_dir / self.CACHE_FILE
        self.default_ttl = default_ttl
        self._cache: Dict[str, CachedBINInfo] = {}
        self._lock = threading.RLock()

        # Statistics
        self._stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "cleanups": 0
        }

        self._cleanup_counter = 0
        self._load()

        logger.info(f"BIN Cache initialized: {len(self._cache)} entries, TTL={default_ttl}s")

    def get(self, bin_number: str) -> Optional[Dict[str, Any]]:
        """
        Get cached BIN info.

        Args:
            bin_number: BIN (6 digits)

        Returns:
            Dict with BIN info if cached and not expired, None otherwise
        """
        with self._lock:
            # Cleanup expired entries periodically
            self._cleanup_expired()

            entry = self._cache.get(bin_number)
            if entry:
                if not entry.is_expired():
                    self._stats["hits"] += 1
                    return {
                        'bin': entry.bin,
                        'brand': entry.brand,
                        'type': entry.type,
                        'bank': entry.bank,
                        'country': entry.country,
                        'country_code': entry.country_code,
                        'from_cache': True,
                        'cached_at': entry.cached_at
                    }
                else:
                    # Expired entry - remove it
                    del self._cache[bin_number]
                    self._stats["misses"] += 1
                    logger.debug(f"BIN {bin_number} cache expired")
            else:
                self._stats["misses"] += 1

            return None

    def set(self, bin_number: str, info: Dict[str, Any], ttl: Optional[int] = None):
        """
        Cache BIN info.

        Args:
            bin_number: BIN (6 digits)
            info: BIN information dict
            ttl: Optional custom TTL in seconds
        """
        with self._lock:
            entry = CachedBINInfo(
                bin=bin_number,
                brand=info.get('brand', info.get('card_type', 'unknown')),
                type=info.get('type', info.get('card_category', 'unknown')),
                bank=info.get('bank', info.get('bank_name', '')),
                country=info.get('country', ''),
                country_code=info.get('country_code', ''),
                cached_at=time.time(),
                ttl=ttl or self.default_ttl
            )

            self._cache[bin_number] = entry
            self._stats["sets"] += 1
            self._save()

            logger.debug(f"BIN {bin_number} cached (TTL={entry.ttl}s): {entry.bank}, {entry.country}")

    def _load(self):
        """Load cache from disk."""
        if not self.cache_file.exists():
            logger.debug("No cache file found, starting fresh")
            return

        try:
            with open(self.cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

                loaded = 0
                expired = 0

                for bin_num, entry_dict in data.items():
                    # Map old-format keys to current CachedBINInfo fields
                    if 'card_type' in entry_dict or 'card_category' in entry_dict:
                        entry_dict = {
                            'bin': entry_dict.get('bin', bin_num),
                            'brand': entry_dict.get('brand', entry_dict.get('card_type', 'unknown')),
                            'type': entry_dict.get('type', entry_dict.get('card_category', 'unknown')),
                            'bank': entry_dict.get('bank', entry_dict.get('bank_name', '')),
                            'country': entry_dict.get('country', ''),
                            'country_code': entry_dict.get('country_code', ''),
                            'cached_at': entry_dict.get('cached_at', time.time()),
                            'ttl': entry_dict.get('ttl', self.default_ttl),
                        }
                    entry = CachedBINInfo(**entry_dict)
                    if not entry.is_expired():
                        self._cache[bin_num] = entry
                        loaded += 1
                    else:
                        expired += 1

                logger.info(f"Cache loaded: {loaded} active, {expired} expired entries skipped")
        except Exception as e:
            logger.error(f"Failed to load cache: {e}", exc_info=True)

    def _save(self):
        """Save cache to disk."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.cache_file, 'w', encoding='utf-8') as f:
                data = {k: v.to_dict() for k, v in self._cache.items()}
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save cache: {e}", exc_info=True)

    def _cleanup_expired(self):
        """Remove expired entries (runs every 100 gets to avoid overhead)."""
        self._cleanup_counter += 1
        if self._cleanup_counter % 100 != 0:
            return

        expired = [k for k, v in self._cache.items() if v.is_expired()]
        if expired:
            for k in expired:
                del self._cache[k]

            self._stats["cleanups"] += 1
            self._save()
            logger.debug(f"Cleanup: removed {len(expired)} expired entries")

    def clear(self):
        """Clear all cache entries."""
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            self._save()
            logger.info(f"Cache cleared: {count} entries removed")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dict with cache stats including hit rate, size, etc.
        """
        with self._lock:
            total = len(self._cache)
            expired = sum(1 for v in self._cache.values() if v.is_expired())
            active = total - expired

            total_requests = self._stats["hits"] + self._stats["misses"]
            hit_rate = (self._stats["hits"] / total_requests * 100) if total_requests > 0 else 0

            return {
                'total_entries': total,
                'active_entries': active,
                'expired_entries': expired,
                'hits': self._stats["hits"],
                'misses': self._stats["misses"],
                'sets': self._stats["sets"],
                'hit_rate': round(hit_rate, 2),
                'cleanups': self._stats["cleanups"],
                'cache_file': str(self.cache_file),
                'default_ttl': self.default_ttl
            }

    def get_entry_info(self, bin_number: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed info about a cache entry.

        Args:
            bin_number: BIN (6 digits)

        Returns:
            Dict with entry info including TTL remaining, or None if not cached
        """
        with self._lock:
            entry = self._cache.get(bin_number)
            if not entry:
                return None

            age_seconds = time.time() - entry.cached_at
            ttl_remaining = entry.ttl - age_seconds

            return {
                'bin': entry.bin,
                'brand': entry.brand,
                'type': entry.type,
                'bank': entry.bank,
                'country': entry.country,
                'country_code': entry.country_code,
                'cached_at': entry.cached_at,
                'ttl': entry.ttl,
                'age_seconds': round(age_seconds, 2),
                'ttl_remaining': round(ttl_remaining, 2),
                'is_expired': entry.is_expired()
            }

    def set_ttl(self, new_ttl: int):
        """
        Change default TTL for new entries.

        Args:
            new_ttl: New TTL in seconds
        """
        with self._lock:
            old_ttl = self.default_ttl
            self.default_ttl = new_ttl
            logger.info(f"Default TTL changed: {old_ttl}s -> {new_ttl}s")

    def refresh(self, bin_number: str, new_ttl: Optional[int] = None) -> bool:
        """
        Refresh a cache entry (reset cached_at timestamp).

        Args:
            bin_number: BIN (6 digits)
            new_ttl: Optional new TTL

        Returns:
            True if entry was refreshed, False if not found
        """
        with self._lock:
            entry = self._cache.get(bin_number)
            if not entry:
                return False

            entry.cached_at = time.time()
            if new_ttl is not None:
                entry.ttl = new_ttl

            self._save()
            logger.debug(f"BIN {bin_number} cache refreshed")
            return True


# Export
__all__ = ['BINCache', 'CachedBINInfo']
