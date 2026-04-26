"""
Proxy Rotation Manager - Generic proxy rotation and management system

This module provides a comprehensive proxy rotation and management system with:
- Support for SOCKS5, HTTP, and HTTPS proxies
- Automatic health checking with timeout and latency monitoring
- Multiple rotation strategies (round-robin, least-used, fastest)
- Automatic fallback when proxies fail
- Temporary blacklisting for failing proxies
- Detailed statistics per proxy (requests, failures, average latency)
- Support for authenticated proxies (paid proxies with URL auth)
- Full async/await support for non-blocking operations

Features:
    - ProxyConfig: Configuration dataclass for proxy settings
    - ProxyStats: Statistics tracking for each proxy
    - ProxyRotationManager: Main manager class with rotation logic
    - Health check system with configurable thresholds
    - Blacklist with automatic recovery after cooldown period

Author: Swiftfox Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Tuple, Union
from urllib.parse import urlparse
import aiohttp
import random
from collections import deque

# Configure logging
logger = logging.getLogger(__name__)


class ProxyType(Enum):
    """Supported proxy types"""
    HTTP = "http"
    HTTPS = "https"
    SOCKS5 = "socks5"


class RotationStrategy(Enum):
    """Proxy rotation strategies"""
    ROUND_ROBIN = "round_robin"
    LEAST_USED = "least_used"
    FASTEST = "fastest"
    RANDOM = "random"


@dataclass
class ProxyConfig:
    """
    Proxy configuration dataclass

    Attributes:
        url: Full proxy URL (e.g., 'http://proxy.example.com:8080')
        proxy_type: Type of proxy (HTTP, HTTPS, SOCKS5)
        auth: Optional authentication in format 'username:password'
        enabled: Whether this proxy is currently enabled
        priority: Priority level (higher = preferred)
        max_concurrent: Maximum concurrent connections
        timeout: Connection timeout in seconds
        tags: Optional tags for categorization
    """
    url: str
    proxy_type: ProxyType = ProxyType.HTTP
    auth: Optional[str] = None
    enabled: bool = True
    priority: int = 1
    max_concurrent: int = 10
    timeout: float = 10.0
    tags: List[str] = field(default_factory=list)

    def get_proxy_url(self) -> str:
        """Get formatted proxy URL with authentication"""
        if self.auth:
            parsed = urlparse(self.url)
            return f"{parsed.scheme}://{self.auth}@{parsed.netloc}{parsed.path}"
        return self.url

    def __post_init__(self):
        """Validate proxy configuration"""
        if not self.url:
            raise ValueError("Proxy URL cannot be empty")

        parsed = urlparse(self.url)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError(f"Invalid proxy URL format: {self.url}")


@dataclass
class ProxyStats:
    """
    Proxy statistics dataclass

    Attributes:
        total_requests: Total number of requests made through this proxy
        successful_requests: Number of successful requests
        failures: Number of failed requests
        avg_latency_ms: Average latency in milliseconds
        last_used: Timestamp of last usage
        last_check: Timestamp of last health check
        consecutive_failures: Number of consecutive failures
        total_latency_ms: Cumulative latency for average calculation
        is_healthy: Current health status
        blacklisted_until: Blacklist expiration timestamp
    """
    total_requests: int = 0
    successful_requests: int = 0
    failures: int = 0
    avg_latency_ms: float = 0.0
    last_used: Optional[datetime] = None
    last_check: Optional[datetime] = None
    consecutive_failures: int = 0
    total_latency_ms: float = 0.0
    is_healthy: bool = True
    blacklisted_until: Optional[datetime] = None

    @property
    def success_rate(self) -> float:
        """Calculate success rate percentage"""
        if self.total_requests == 0:
            return 100.0
        return (self.successful_requests / self.total_requests) * 100.0

    @property
    def failure_rate(self) -> float:
        """Calculate failure rate percentage"""
        return 100.0 - self.success_rate

    @property
    def is_blacklisted(self) -> bool:
        """Check if proxy is currently blacklisted"""
        if self.blacklisted_until is None:
            return False
        return datetime.now() < self.blacklisted_until

    def update_latency(self, latency_ms: float) -> None:
        """Update average latency with new measurement"""
        self.total_latency_ms += latency_ms
        if self.total_requests > 0:
            self.avg_latency_ms = self.total_latency_ms / self.total_requests


class ProxyRotationManager:
    """
    Main proxy rotation manager with health checking and statistics

    This manager handles:
    - Adding and removing proxies
    - Rotating proxies based on strategy
    - Health checking all proxies
    - Blacklisting failed proxies
    - Tracking detailed statistics
    """

    def __init__(
        self,
        strategy: RotationStrategy = RotationStrategy.ROUND_ROBIN,
        health_check_interval: int = 300,
        health_check_url: str = "https://httpbin.org/ip",
        blacklist_threshold: int = 3,
        blacklist_duration: int = 600,
        enable_auto_health_check: bool = True
    ):
        """
        Initialize proxy rotation manager

        Args:
            strategy: Rotation strategy to use
            health_check_interval: Seconds between health checks
            health_check_url: URL to use for health checks
            blacklist_threshold: Consecutive failures before blacklisting
            blacklist_duration: Seconds to blacklist a proxy
            enable_auto_health_check: Enable automatic periodic health checks
        """
        self.strategy = strategy
        self.health_check_interval = health_check_interval
        self.health_check_url = health_check_url
        self.blacklist_threshold = blacklist_threshold
        self.blacklist_duration = blacklist_duration
        self.enable_auto_health_check = enable_auto_health_check

        # Storage
        self._proxies: Dict[str, ProxyConfig] = {}
        self._stats: Dict[str, ProxyStats] = {}
        self._rotation_index: int = 0
        self._usage_queue: deque = deque()
        self._lock = asyncio.Lock()
        self._health_check_task: Optional[asyncio.Task] = None
        self._active_connections: Dict[str, int] = {}

        logger.info(
            f"ProxyRotationManager initialized with strategy={strategy.value}, "
            f"health_check_interval={health_check_interval}s"
        )

    async def start(self) -> None:
        """Start the proxy manager and background tasks"""
        if self.enable_auto_health_check and self._health_check_task is None:
            self._health_check_task = asyncio.create_task(self._health_check_loop())
            logger.info("Started automatic health check background task")

    async def stop(self) -> None:
        """Stop the proxy manager and background tasks"""
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass
            self._health_check_task = None
            logger.info("Stopped health check background task")

    def add_proxy(self, proxy_config: ProxyConfig) -> None:
        """
        Add a new proxy to the manager

        Args:
            proxy_config: Proxy configuration object

        Raises:
            ValueError: If proxy with same URL already exists
        """
        if proxy_config.url in self._proxies:
            raise ValueError(f"Proxy already exists: {proxy_config.url}")

        self._proxies[proxy_config.url] = proxy_config
        self._stats[proxy_config.url] = ProxyStats()
        self._active_connections[proxy_config.url] = 0

        logger.info(
            f"Added proxy: {proxy_config.url} "
            f"(type={proxy_config.proxy_type.value}, priority={proxy_config.priority})"
        )

    def remove_proxy(self, proxy_url: str) -> bool:
        """
        Remove a proxy from the manager

        Args:
            proxy_url: URL of the proxy to remove

        Returns:
            True if proxy was removed, False if not found
        """
        if proxy_url not in self._proxies:
            return False

        del self._proxies[proxy_url]
        del self._stats[proxy_url]
        if proxy_url in self._active_connections:
            del self._active_connections[proxy_url]

        logger.info(f"Removed proxy: {proxy_url}")
        return True

    def enable_proxy(self, proxy_url: str, enabled: bool = True) -> bool:
        """
        Enable or disable a proxy

        Args:
            proxy_url: URL of the proxy
            enabled: True to enable, False to disable

        Returns:
            True if updated, False if proxy not found
        """
        if proxy_url not in self._proxies:
            return False

        self._proxies[proxy_url].enabled = enabled
        logger.info(f"Proxy {proxy_url} {'enabled' if enabled else 'disabled'}")
        return True

    async def get_next_proxy(self) -> Optional[Tuple[ProxyConfig, ProxyStats]]:
        """
        Get the next proxy based on rotation strategy

        Returns:
            Tuple of (ProxyConfig, ProxyStats) or None if no proxies available
        """
        async with self._lock:
            available_proxies = self._get_available_proxies()

            if not available_proxies:
                logger.warning("No available proxies")
                return None

            # Apply rotation strategy
            if self.strategy == RotationStrategy.ROUND_ROBIN:
                proxy_url = self._round_robin_selection(available_proxies)
            elif self.strategy == RotationStrategy.LEAST_USED:
                proxy_url = self._least_used_selection(available_proxies)
            elif self.strategy == RotationStrategy.FASTEST:
                proxy_url = self._fastest_selection(available_proxies)
            else:  # RANDOM
                proxy_url = random.choice(available_proxies)

            # Check concurrent connection limit
            proxy = self._proxies[proxy_url]
            stats = self._stats[proxy_url]

            if self._active_connections[proxy_url] >= proxy.max_concurrent:
                logger.warning(
                    f"Proxy {proxy_url} at max concurrent connections "
                    f"({proxy.max_concurrent}), trying next"
                )
                # Try to find another proxy
                available_proxies.remove(proxy_url)
                if available_proxies:
                    return await self.get_next_proxy()
                return None

            # Update usage tracking
            self._active_connections[proxy_url] += 1
            stats.last_used = datetime.now()

            logger.debug(f"Selected proxy: {proxy_url} (strategy={self.strategy.value})")
            return (proxy, stats)

    async def release_proxy(self, proxy_url: str) -> None:
        """
        Release a proxy after use

        Args:
            proxy_url: URL of the proxy to release
        """
        async with self._lock:
            if proxy_url in self._active_connections:
                self._active_connections[proxy_url] = max(
                    0, self._active_connections[proxy_url] - 1
                )

    async def mark_proxy_success(
        self,
        proxy_url: str,
        latency_ms: float
    ) -> None:
        """
        Mark a proxy request as successful

        Args:
            proxy_url: URL of the proxy
            latency_ms: Request latency in milliseconds
        """
        async with self._lock:
            if proxy_url not in self._stats:
                return

            stats = self._stats[proxy_url]
            stats.total_requests += 1
            stats.successful_requests += 1
            stats.consecutive_failures = 0
            stats.update_latency(latency_ms)
            stats.is_healthy = True

            logger.debug(
                f"Proxy success: {proxy_url} "
                f"(latency={latency_ms:.2f}ms, success_rate={stats.success_rate:.1f}%)"
            )

    async def mark_proxy_failed(
        self,
        proxy_url: str,
        error: Optional[str] = None
    ) -> None:
        """
        Mark a proxy request as failed

        Args:
            proxy_url: URL of the proxy
            error: Optional error message
        """
        async with self._lock:
            if proxy_url not in self._stats:
                return

            stats = self._stats[proxy_url]
            stats.total_requests += 1
            stats.failures += 1
            stats.consecutive_failures += 1

            logger.warning(
                f"Proxy failure: {proxy_url} "
                f"(consecutive={stats.consecutive_failures}, error={error})"
            )

            # Check if should blacklist
            if stats.consecutive_failures >= self.blacklist_threshold:
                stats.blacklisted_until = datetime.now() + timedelta(
                    seconds=self.blacklist_duration
                )
                stats.is_healthy = False
                logger.error(
                    f"Proxy blacklisted: {proxy_url} "
                    f"for {self.blacklist_duration}s"
                )

    async def health_check_proxy(self, proxy_url: str) -> bool:
        """
        Perform health check on a single proxy

        Args:
            proxy_url: URL of the proxy to check

        Returns:
            True if proxy is healthy, False otherwise
        """
        if proxy_url not in self._proxies:
            return False

        proxy = self._proxies[proxy_url]
        stats = self._stats[proxy_url]

        start_time = time.time()

        try:
            async with aiohttp.ClientSession() as session:
                proxy_url_formatted = proxy.get_proxy_url()

                async with session.get(
                    self.health_check_url,
                    proxy=proxy_url_formatted,
                    timeout=aiohttp.ClientTimeout(total=proxy.timeout)
                ) as response:
                    latency_ms = (time.time() - start_time) * 1000

                    if response.status == 200:
                        stats.is_healthy = True
                        stats.consecutive_failures = 0
                        stats.last_check = datetime.now()

                        logger.info(
                            f"Health check passed: {proxy_url} "
                            f"(latency={latency_ms:.2f}ms)"
                        )
                        return True
                    else:
                        stats.is_healthy = False
                        logger.warning(
                            f"Health check failed: {proxy_url} "
                            f"(status={response.status})"
                        )
                        return False

        except asyncio.TimeoutError:
            stats.is_healthy = False
            logger.warning(f"Health check timeout: {proxy_url}")
            return False
        except Exception as e:
            stats.is_healthy = False
            logger.error(f"Health check error for {proxy_url}: {e}")
            return False

    async def health_check_all(self) -> Dict[str, bool]:
        """
        Perform health check on all proxies

        Returns:
            Dictionary mapping proxy URLs to health status
        """
        logger.info(f"Starting health check for {len(self._proxies)} proxies")

        results = {}
        tasks = []

        for proxy_url in self._proxies.keys():
            task = asyncio.create_task(self.health_check_proxy(proxy_url))
            tasks.append((proxy_url, task))

        for proxy_url, task in tasks:
            try:
                results[proxy_url] = await task
            except Exception as e:
                logger.error(f"Health check task failed for {proxy_url}: {e}")
                results[proxy_url] = False

        healthy_count = sum(1 for v in results.values() if v)
        logger.info(
            f"Health check complete: {healthy_count}/{len(results)} proxies healthy"
        )

        return results

    def get_statistics(self) -> Dict[str, Dict]:
        """
        Get comprehensive statistics for all proxies

        Returns:
            Dictionary with global stats and per-proxy stats
        """
        total_requests = sum(s.total_requests for s in self._stats.values())
        total_failures = sum(s.failures for s in self._stats.values())
        healthy_proxies = sum(
            1 for s in self._stats.values()
            if s.is_healthy and not s.is_blacklisted
        )

        proxy_stats = {}
        for url, stats in self._stats.items():
            proxy = self._proxies[url]
            proxy_stats[url] = {
                "enabled": proxy.enabled,
                "priority": proxy.priority,
                "type": proxy.proxy_type.value,
                "total_requests": stats.total_requests,
                "successful_requests": stats.successful_requests,
                "failures": stats.failures,
                "success_rate": stats.success_rate,
                "avg_latency_ms": stats.avg_latency_ms,
                "is_healthy": stats.is_healthy,
                "is_blacklisted": stats.is_blacklisted,
                "consecutive_failures": stats.consecutive_failures,
                "last_used": stats.last_used.isoformat() if stats.last_used else None,
                "last_check": stats.last_check.isoformat() if stats.last_check else None,
                "active_connections": self._active_connections.get(url, 0)
            }

        return {
            "global": {
                "total_proxies": len(self._proxies),
                "healthy_proxies": healthy_proxies,
                "total_requests": total_requests,
                "total_failures": total_failures,
                "overall_success_rate": (
                    (total_requests - total_failures) / total_requests * 100
                    if total_requests > 0 else 100.0
                ),
                "strategy": self.strategy.value
            },
            "proxies": proxy_stats
        }

    def get_proxy_stats(self, proxy_url: str) -> Optional[Dict]:
        """
        Get statistics for a specific proxy

        Args:
            proxy_url: URL of the proxy

        Returns:
            Dictionary with proxy statistics or None if not found
        """
        if proxy_url not in self._stats:
            return None

        stats = self._stats[proxy_url]
        proxy = self._proxies[proxy_url]

        return {
            "url": proxy_url,
            "type": proxy.proxy_type.value,
            "enabled": proxy.enabled,
            "total_requests": stats.total_requests,
            "successful_requests": stats.successful_requests,
            "failures": stats.failures,
            "success_rate": stats.success_rate,
            "avg_latency_ms": stats.avg_latency_ms,
            "is_healthy": stats.is_healthy,
            "is_blacklisted": stats.is_blacklisted,
            "consecutive_failures": stats.consecutive_failures,
            "last_used": stats.last_used,
            "last_check": stats.last_check
        }

    def _get_available_proxies(self) -> List[str]:
        """Get list of available proxy URLs"""
        available = []

        for url, proxy in self._proxies.items():
            if not proxy.enabled:
                continue

            stats = self._stats[url]
            if stats.is_blacklisted:
                # Check if blacklist expired
                if datetime.now() >= stats.blacklisted_until:
                    stats.blacklisted_until = None
                    stats.consecutive_failures = 0
                    logger.info(f"Proxy recovered from blacklist: {url}")
                else:
                    continue

            available.append(url)

        return available

    def _round_robin_selection(self, available: List[str]) -> str:
        """Round-robin proxy selection"""
        self._rotation_index = (self._rotation_index + 1) % len(available)
        return available[self._rotation_index]

    def _least_used_selection(self, available: List[str]) -> str:
        """Select proxy with least total requests"""
        return min(available, key=lambda url: self._stats[url].total_requests)

    def _fastest_selection(self, available: List[str]) -> str:
        """Select proxy with lowest average latency"""
        # Filter proxies that have been used at least once
        used_proxies = [
            url for url in available
            if self._stats[url].total_requests > 0
        ]

        if not used_proxies:
            # If no proxies have been used, pick randomly
            return random.choice(available)

        return min(used_proxies, key=lambda url: self._stats[url].avg_latency_ms)

    async def _health_check_loop(self) -> None:
        """Background task for periodic health checks"""
        logger.info("Health check loop started")

        while True:
            try:
                await asyncio.sleep(self.health_check_interval)
                await self.health_check_all()
            except asyncio.CancelledError:
                logger.info("Health check loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in health check loop: {e}")
                await asyncio.sleep(60)  # Wait before retrying


__all__ = [
    "ProxyType",
    "RotationStrategy",
    "ProxyConfig",
    "ProxyStats",
    "ProxyRotationManager"
]
