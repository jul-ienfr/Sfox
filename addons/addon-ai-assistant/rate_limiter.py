#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Rate Limiter — Compteur glissant par provider avec auto-switch.

Gère les limites de requêtes par minute pour chaque provider
et permet de basculer automatiquement vers un provider avec du quota.
"""

import threading
import time
from collections import deque
from typing import Dict, List, Optional


# Default rate limits (requests per minute) per provider
_DEFAULT_LIMITS: Dict[str, int] = {
    "anthropic": 60,
    "openai": 60,
    "gemini": 15,      # Free tier
    "mistral": 60,
    "groq": 30,         # Free tier
    "openrouter": 60,
    "ollama": 999,       # Local, no limit
    "custom": 60,
}


class RateLimiter:
    """Thread-safe sliding window rate limiter per provider."""

    def __init__(self, limits: Optional[Dict[str, int]] = None):
        self._limits = {**_DEFAULT_LIMITS, **(limits or {})}
        self._calls: Dict[str, deque] = {}
        self._lock = threading.Lock()

    def can_call(self, provider: str, buffer_pct: int = 20) -> bool:
        """
        Check if we can make a call to *provider* without exceeding rate limit.
        ``buffer_pct`` keeps a percentage buffer below the actual limit.
        """
        limit = self._limits.get(provider, 60)
        effective_limit = int(limit * (1 - buffer_pct / 100))
        with self._lock:
            self._purge(provider)
            calls = self._calls.get(provider, deque())
            return len(calls) < effective_limit

    def record_call(self, provider: str) -> None:
        """Record a call to *provider*."""
        with self._lock:
            if provider not in self._calls:
                self._calls[provider] = deque()
            self._calls[provider].append(time.time())

    def get_remaining_pct(self, provider: str) -> float:
        """Return remaining quota as a percentage (0-100)."""
        limit = self._limits.get(provider, 60)
        if limit <= 0:
            return 100.0
        with self._lock:
            self._purge(provider)
            calls = self._calls.get(provider, deque())
            used = len(calls)
            remaining = max(0, limit - used)
            return round(remaining / limit * 100, 1)

    def get_best_available_provider(
        self,
        configured_providers: List[str],
        buffer_pct: int = 20,
    ) -> Optional[str]:
        """
        Among *configured_providers*, return the one with the most remaining quota.
        Returns None if all are exhausted.
        """
        best = None
        best_remaining = -1
        for pname in configured_providers:
            remaining = self.get_remaining_pct(pname)
            if remaining > best_remaining:
                limit = self._limits.get(pname, 60)
                effective_limit = int(limit * (1 - buffer_pct / 100))
                with self._lock:
                    self._purge(pname)
                    calls = self._calls.get(pname, deque())
                    if len(calls) < effective_limit:
                        best = pname
                        best_remaining = remaining
        return best

    def _purge(self, provider: str) -> None:
        """Remove entries older than 60 seconds (must be called with lock held)."""
        calls = self._calls.get(provider)
        if not calls:
            return
        cutoff = time.time() - 60
        while calls and calls[0] < cutoff:
            calls.popleft()

    def reset(self, provider: Optional[str] = None) -> None:
        """Reset counters for *provider* or all providers."""
        with self._lock:
            if provider:
                self._calls.pop(provider, None)
            else:
                self._calls.clear()
