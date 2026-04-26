"""
Addon Proxy Manager - Generic proxy rotation and management

This addon provides comprehensive proxy management functionality including:
- Multiple rotation strategies (round-robin, least-used, fastest, random)
- Automatic health checking and monitoring
- Proxy blacklisting and recovery
- Detailed statistics and analytics
- Support for HTTP, HTTPS, and SOCKS5 proxies

Usage:
    from addons.addon_proxy_manager import ProxyRotationManager, ProxyConfig, RotationStrategy

    manager = ProxyRotationManager(strategy=RotationStrategy.FASTEST)
    proxy_config = ProxyConfig(url="http://proxy.example.com:8080")
    manager.add_proxy(proxy_config)
    await manager.start()
"""

from .manager import (
    ProxyType,
    RotationStrategy,
    ProxyConfig,
    ProxyStats,
    ProxyRotationManager
)

__version__ = "1.0.0"
__author__ = "Swiftfox Team"

__all__ = [
    "ProxyType",
    "RotationStrategy",
    "ProxyConfig",
    "ProxyStats",
    "ProxyRotationManager"
]
