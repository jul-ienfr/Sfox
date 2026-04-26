"""
cache.py — TTL-based in-memory cache for the dashboard server.

Avoids repeated JSON file reads on every HTTP request.
Thread-safe via a simple lock.

Usage:
    from addons.addon-dashboard.utils.cache import ttl_cache, invalidate_cache

    # With a TTL loader:
    data = ttl_cache("addons_list", ttl=30.0, loader=lambda: _read_addons_from_disk())

    # Invalidate on write:
    invalidate_cache("addons_list")

    # Clear all:
    clear_all_cache()
"""
import threading
import time
from typing import Any, Callable, Optional

_cache: dict[str, tuple[float, Any]] = {}
_cache_lock = threading.Lock()

# Sentinel for "no cached value"
_MISSING = object()


def ttl_cache(key: str, ttl: float, loader: Callable[[], Any]) -> Any:
    """
    Return cached value for key if still fresh (< ttl seconds old).
    Otherwise call loader(), store and return the result.

    Args:
        key: Cache key string.
        ttl: Time-to-live in seconds. Use float('inf') for infinite TTL.
        loader: Callable that produces the value when cache is cold/stale.

    Returns:
        Cached or freshly-loaded value.
    """
    now = time.monotonic()
    with _cache_lock:
        if key in _cache:
            ts, val = _cache[key]
            if now - ts < ttl:
                return val

    # Load outside lock to avoid blocking other cache operations
    val = loader()

    with _cache_lock:
        _cache[key] = (time.monotonic(), val)

    return val


def invalidate_cache(key: str) -> None:
    """Remove a specific key from the cache (call after write operations)."""
    with _cache_lock:
        _cache.pop(key, None)


def invalidate_prefix(prefix: str) -> None:
    """Remove all keys starting with prefix."""
    with _cache_lock:
        to_remove = [k for k in _cache if k.startswith(prefix)]
        for k in to_remove:
            del _cache[k]


def clear_all_cache() -> None:
    """Clear the entire cache (e.g. on server restart)."""
    with _cache_lock:
        _cache.clear()


def cache_stats() -> dict:
    """Return cache statistics for diagnostics."""
    with _cache_lock:
        now = time.monotonic()
        return {
            "entries": len(_cache),
            "keys": list(_cache.keys()),
            "ages_seconds": {k: round(now - ts, 1) for k, (ts, _) in _cache.items()},
        }
