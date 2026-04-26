#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Response Cache — Cache en mémoire avec TTL pour les réponses LLM.

Évite de re-appeler l'API pour des requêtes identiques.
Clé = hash(provider + model + system + messages).
"""

import threading
import time
from typing import Any, Dict, Optional


class ResponseCache:
    """Thread-safe in-memory response cache with TTL."""

    def __init__(self):
        self._store: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, key: str, ttl_min: int = 60) -> Optional[Dict]:
        """
        Get a cached response.
        Returns None if key not found or TTL expired.
        """
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                self._misses += 1
                return None
            age_min = (time.time() - entry["timestamp"]) / 60
            if age_min > ttl_min:
                del self._store[key]
                self._misses += 1
                return None
            self._hits += 1
            return entry["value"]

    def set(self, key: str, value: Dict) -> None:
        """Store a response in the cache."""
        with self._lock:
            self._store[key] = {
                "value": value,
                "timestamp": time.time(),
            }
            # Evict oldest entries if cache grows too large (>500)
            if len(self._store) > 500:
                self._evict_oldest(100)

    def invalidate(self, key: str) -> bool:
        """Remove a specific key from the cache."""
        with self._lock:
            if key in self._store:
                del self._store[key]
                return True
            return False

    def clear(self) -> None:
        """Clear the entire cache."""
        with self._lock:
            self._store.clear()
            self._hits = 0
            self._misses = 0

    def stats(self) -> Dict[str, Any]:
        """Return cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            return {
                "size": len(self._store),
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate_pct": round((self._hits / total * 100) if total > 0 else 0, 1),
            }

    def _evict_oldest(self, count: int) -> None:
        """Remove the N oldest entries (must be called with lock held)."""
        if not self._store:
            return
        sorted_keys = sorted(self._store.keys(), key=lambda k: self._store[k]["timestamp"])
        for k in sorted_keys[:count]:
            del self._store[k]
