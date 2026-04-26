"""
addon-card-checker-cooldown - Rate Limiting Module
===================================================
Cooldown and rate limiting for Card Checker.

Features:
- Rate limiting per site
- Anti-velocity detection
- Card cooldown after failures
- Dynamic throttling
"""

import time
import logging
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque
import threading

# Utilisation des utilitaires communs
from addons.common import setup_logger

__version__ = "1.0.0"
logger = setup_logger("addon-card-checker-cooldown")


@dataclass
class CooldownConfig:
    """Cooldown configuration."""
    default_cooldown_ms: int = 5000
    min_cooldown_ms: int = 1000
    max_cooldown_ms: int = 60000
    cooldown_after_success_ms: int = 3000
    cooldown_after_fail_ms: int = 10000
    cooldown_after_block_ms: int = 30000
    velocity_window_seconds: int = 300
    velocity_max_attempts: int = 5
    velocity_bin_multiplier: int = 3
    velocity_ip_multiplier: int = 5


@dataclass
class RateLimitConfig:
    """Rate limit configuration per site."""
    requests_per_minute: int = 10
    requests_per_hour: int = 100
    burst_limit: int = 3
    burst_window_ms: int = 5000


class CooldownManager:
    """Manage cooldowns for cards and sites."""
    
    def __init__(self, config: Optional[CooldownConfig] = None):
        self.config = config or CooldownConfig()
        self._card_cooldowns: Dict[str, float] = {}  # card_id -> cooldown_until_timestamp
        self._site_cooldowns: Dict[str, float] = {}
        self._lock = threading.Lock()
    
    def set_card_cooldown(
        self,
        card_id: str,
        duration_ms: Optional[int] = None,
        reason: str = "default"
    ):
        """Set a cooldown for a card."""
        with self._lock:
            if duration_ms is None:
                if reason == "success":
                    duration_ms = self.config.cooldown_after_success_ms
                elif reason == "fail":
                    duration_ms = self.config.cooldown_after_fail_ms
                elif reason == "block":
                    duration_ms = self.config.cooldown_after_block_ms
                else:
                    duration_ms = self.config.default_cooldown_ms
            
            cooldown_until = time.time() + (duration_ms / 1000)
            self._card_cooldowns[card_id] = cooldown_until
            
            logger.debug(f"Card {card_id} cooldown set for {duration_ms}ms (reason: {reason})")
    
    def set_site_cooldown(self, site: str, duration_ms: int):
        """Set a cooldown for a site."""
        with self._lock:
            cooldown_until = time.time() + (duration_ms / 1000)
            self._site_cooldowns[site] = cooldown_until
            
            logger.debug(f"Site {site} cooldown set for {duration_ms}ms")
    
    def is_card_on_cooldown(self, card_id: str) -> bool:
        """Check if a card is on cooldown."""
        with self._lock:
            cooldown_until = self._card_cooldowns.get(card_id, 0)
            return time.time() < cooldown_until
    
    def is_site_on_cooldown(self, site: str) -> bool:
        """Check if a site is on cooldown."""
        with self._lock:
            cooldown_until = self._site_cooldowns.get(site, 0)
            return time.time() < cooldown_until
    
    def get_card_cooldown_remaining(self, card_id: str) -> int:
        """Get remaining cooldown for a card in ms."""
        with self._lock:
            cooldown_until = self._card_cooldowns.get(card_id, 0)
            remaining = cooldown_until - time.time()
            return max(0, int(remaining * 1000))
    
    def get_site_cooldown_remaining(self, site: str) -> int:
        """Get remaining cooldown for a site in ms."""
        with self._lock:
            cooldown_until = self._site_cooldowns.get(site, 0)
            remaining = cooldown_until - time.time()
            return max(0, int(remaining * 1000))
    
    def wait_for_card_cooldown(self, card_id: str) -> int:
        """Wait for card cooldown to expire. Returns time waited in ms."""
        remaining = self.get_card_cooldown_remaining(card_id)
        if remaining > 0:
            time.sleep(remaining / 1000)
        return remaining
    
    def wait_for_site_cooldown(self, site: str) -> int:
        """Wait for site cooldown to expire. Returns time waited in ms."""
        remaining = self.get_site_cooldown_remaining(site)
        if remaining > 0:
            time.sleep(remaining / 1000)
        return remaining
    
    def clear_card_cooldown(self, card_id: str):
        """Clear cooldown for a card."""
        with self._lock:
            self._card_cooldowns.pop(card_id, None)
    
    def clear_all_cooldowns(self):
        """Clear all cooldowns."""
        with self._lock:
            self._card_cooldowns.clear()
            self._site_cooldowns.clear()
    
    def get_cards_on_cooldown(self) -> List[str]:
        """Get list of cards currently on cooldown."""
        now = time.time()
        with self._lock:
            return [
                card_id for card_id, until in self._card_cooldowns.items()
                if now < until
            ]


class RateLimiter:
    """Rate limiting per site."""
    
    def __init__(self, default_config: Optional[RateLimitConfig] = None):
        self.default_config = default_config or RateLimitConfig()
        self._site_configs: Dict[str, RateLimitConfig] = {}
        self._request_times: Dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
    
    def set_site_config(self, site: str, config: RateLimitConfig):
        """Set rate limit config for a site."""
        self._site_configs[site] = config
    
    def _get_config(self, site: str) -> RateLimitConfig:
        """Get config for a site."""
        return self._site_configs.get(site, self.default_config)
    
    def can_make_request(self, site: str) -> bool:
        """Check if a request can be made to this site."""
        config = self._get_config(site)
        now = time.time()
        
        with self._lock:
            # Clean old entries (O(k) where k = expired)
            times = self._request_times[site]
            cutoff = now - 3600
            while times and times[0] < cutoff:
                times.popleft()
            
            # Check per-minute limit
            last_minute = [t for t in times if now - t < 60]
            if len(last_minute) >= config.requests_per_minute:
                return False
            
            # Check per-hour limit
            if len(times) >= config.requests_per_hour:
                return False
            
            # Check burst limit
            last_burst = [t for t in times if now - t < config.burst_window_ms / 1000]
            if len(last_burst) >= config.burst_limit:
                return False
            
            return True
    
    def record_request(self, site: str):
        """Record a request to a site."""
        with self._lock:
            self._request_times[site].append(time.time())
    
    def wait_for_slot(self, site: str, timeout_ms: int = 60000) -> bool:
        """Wait until a request slot is available. Returns False if timeout."""
        start = time.time()
        timeout_s = timeout_ms / 1000
        
        while not self.can_make_request(site):
            if time.time() - start > timeout_s:
                return False
            time.sleep(0.5)
        
        return True
    
    def get_wait_time(self, site: str) -> int:
        """Get estimated wait time in ms."""
        if self.can_make_request(site):
            return 0
        
        config = self._get_config(site)
        now = time.time()
        
        with self._lock:
            times = self._request_times[site]
            
            if not times:
                return 0
            
            # Find when the oldest relevant request will expire
            last_minute = [t for t in times if now - t < 60]
            if len(last_minute) >= config.requests_per_minute:
                oldest = min(last_minute)
                wait = 60 - (now - oldest)
                return max(0, int(wait * 1000))
            
            # Check burst
            last_burst = [t for t in times if now - t < config.burst_window_ms / 1000]
            if len(last_burst) >= config.burst_limit:
                oldest = min(last_burst)
                wait = (config.burst_window_ms / 1000) - (now - oldest)
                return max(0, int(wait * 1000))
        
        return 0
    
    def get_stats(self, site: str) -> Dict[str, Any]:
        """Get rate limit stats for a site."""
        config = self._get_config(site)
        now = time.time()
        
        with self._lock:
            times = self._request_times.get(site, [])
            last_minute = len([t for t in times if now - t < 60])
            last_hour = len([t for t in times if now - t < 3600])
        
        return {
            "site": site,
            "requests_last_minute": last_minute,
            "requests_last_hour": last_hour,
            "limit_per_minute": config.requests_per_minute,
            "limit_per_hour": config.requests_per_hour,
            "can_request": self.can_make_request(site),
            "wait_time_ms": self.get_wait_time(site)
        }


class VelocityDetector:
    """Detect velocity patterns that might trigger fraud detection."""
    
    def __init__(self, config: Optional[CooldownConfig] = None):
        self.config = config or CooldownConfig()
        self._card_attempts: Dict[str, deque] = defaultdict(deque)
        self._bin_attempts: Dict[str, deque] = defaultdict(deque)
        self._ip_attempts: Dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()
    
    def record_attempt(
        self,
        card_id: str,
        bin_prefix: str = "",
        ip_address: str = ""
    ):
        """Record an attempt."""
        now = time.time()
        
        with self._lock:
            self._card_attempts[card_id].append(now)
            if bin_prefix:
                self._bin_attempts[bin_prefix].append(now)
            if ip_address:
                self._ip_attempts[ip_address].append(now)
            
            # Cleanup old entries (O(k) where k = expired)
            cutoff = now - self.config.velocity_window_seconds
            cards = self._card_attempts[card_id]
            while cards and cards[0] < cutoff:
                cards.popleft()
            if bin_prefix:
                bins = self._bin_attempts[bin_prefix]
                while bins and bins[0] < cutoff:
                    bins.popleft()
            if ip_address:
                ips = self._ip_attempts[ip_address]
                while ips and ips[0] < cutoff:
                    ips.popleft()
    
    def is_velocity_exceeded(
        self,
        card_id: str,
        bin_prefix: str = "",
        ip_address: str = ""
    ) -> Dict[str, bool]:
        """Check if velocity limits are exceeded."""
        now = time.time()
        window = self.config.velocity_window_seconds
        max_attempts = self.config.velocity_max_attempts
        
        results = {
            "card": False,
            "bin": False,
            "ip": False,
            "any": False
        }
        
        with self._lock:
            # Check card
            card_recent = [t for t in self._card_attempts.get(card_id, []) if now - t < window]
            if len(card_recent) >= max_attempts:
                results["card"] = True
            
            # Check BIN
            if bin_prefix:
                bin_recent = [t for t in self._bin_attempts.get(bin_prefix, []) if now - t < window]
                if len(bin_recent) >= max_attempts * self.config.velocity_bin_multiplier:
                    results["bin"] = True
            
            # Check IP
            if ip_address:
                ip_recent = [t for t in self._ip_attempts.get(ip_address, []) if now - t < window]
                if len(ip_recent) >= max_attempts * self.config.velocity_ip_multiplier:
                    results["ip"] = True
        
        results["any"] = results["card"] or results["bin"] or results["ip"]
        return results
    
    def get_attempt_count(self, card_id: str) -> int:
        """Get attempt count for a card in the current window."""
        now = time.time()
        window = self.config.velocity_window_seconds
        
        with self._lock:
            attempts = self._card_attempts.get(card_id, [])
            return len([t for t in attempts if now - t < window])
    
    def clear_card_history(self, card_id: str):
        """Clear velocity history for a card."""
        with self._lock:
            self._card_attempts.pop(card_id, None)


# Main instances
cooldown_config = CooldownConfig()
rate_limit_config = RateLimitConfig()

cooldown_manager = CooldownManager(cooldown_config)
rate_limiter = RateLimiter(rate_limit_config)
velocity_detector = VelocityDetector(cooldown_config)


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info(f"addon-card-checker-cooldown v{__version__} registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass


__all__ = [
    'CooldownManager',
    'RateLimiter',
    'VelocityDetector',
    'CooldownConfig',
    'RateLimitConfig',
    'cooldown_manager',
    'rate_limiter',
    'velocity_detector',
    'register'
]
