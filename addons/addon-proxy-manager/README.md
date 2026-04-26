# Addon Proxy Manager

Generic proxy rotation and management system for Swiftfox.

## Overview

This addon provides a comprehensive proxy management solution with automatic rotation, health checking, and detailed statistics tracking. It's designed to be reusable across any Swiftfox addon that needs proxy functionality.

## Features

- **Multiple Rotation Strategies**:
  - Round-robin: Distribute load evenly across proxies
  - Least-used: Use the proxy with fewest requests
  - Fastest: Prioritize proxies with lowest latency
  - Random: Randomly select available proxies

- **Automatic Health Checking**:
  - Periodic health checks for all proxies
  - Configurable check intervals and URLs
  - Latency tracking and monitoring

- **Intelligent Blacklisting**:
  - Auto-blacklist proxies after consecutive failures
  - Configurable thresholds and durations
  - Automatic recovery after cooldown

- **Proxy Types Supported**:
  - HTTP proxies
  - HTTPS proxies
  - SOCKS5 proxies

- **Advanced Features**:
  - Authenticated proxy support
  - Concurrent connection limits per proxy
  - Detailed statistics and analytics
  - Async/await support throughout

## Installation

No additional dependencies beyond the base requirements:

```bash
pip install aiohttp
```

## Quick Start

```python
import asyncio
from addons.addon_proxy_manager import (
    ProxyRotationManager,
    ProxyConfig,
    RotationStrategy,
    ProxyType
)

async def main():
    # Create manager with fastest-proxy strategy
    manager = ProxyRotationManager(
        strategy=RotationStrategy.FASTEST,
        health_check_interval=300,
        blacklist_threshold=3
    )

    # Add proxies
    proxy1 = ProxyConfig(
        url="http://proxy1.example.com:8080",
        proxy_type=ProxyType.HTTP
    )
    manager.add_proxy(proxy1)

    proxy2 = ProxyConfig(
        url="http://proxy2.example.com:8080",
        auth="username:password",  # Authenticated proxy
        proxy_type=ProxyType.HTTP
    )
    manager.add_proxy(proxy2)

    # Start manager (enables background health checks)
    await manager.start()

    # Get next available proxy
    result = await manager.get_next_proxy()
    if result:
        proxy, stats = result
        print(f"Using proxy: {proxy.url}")

        # Use proxy for your request...
        # Then mark success or failure
        await manager.mark_proxy_success(proxy.url, latency_ms=150.5)

        # Release proxy
        await manager.release_proxy(proxy.url)

    # Get statistics
    stats = manager.get_statistics()
    print(f"Total proxies: {stats['global']['total_proxies']}")
    print(f"Healthy proxies: {stats['global']['healthy_proxies']}")

    # Stop manager
    await manager.stop()

if __name__ == "__main__":
    asyncio.run(main())
```

## Configuration

### ProxyConfig

Configure individual proxies:

```python
proxy = ProxyConfig(
    url="http://proxy.example.com:8080",
    proxy_type=ProxyType.HTTP,
    auth="user:pass",           # Optional authentication
    enabled=True,               # Enable/disable proxy
    priority=1,                 # Priority level (higher = preferred)
    max_concurrent=10,          # Max concurrent connections
    timeout=10.0,               # Connection timeout in seconds
    tags=["premium", "us"]      # Optional tags for categorization
)
```

### ProxyRotationManager

Configure the manager:

```python
manager = ProxyRotationManager(
    strategy=RotationStrategy.ROUND_ROBIN,  # Rotation strategy
    health_check_interval=300,              # Seconds between health checks
    health_check_url="https://httpbin.org/ip",  # URL for health checks
    blacklist_threshold=3,                  # Failures before blacklisting
    blacklist_duration=600,                 # Blacklist duration in seconds
    enable_auto_health_check=True          # Enable background checks
)
```

## API Reference

### ProxyRotationManager

Main manager class for proxy operations.

#### Methods

- `add_proxy(proxy_config: ProxyConfig)`: Add a proxy to the pool
- `remove_proxy(proxy_url: str) -> bool`: Remove a proxy
- `enable_proxy(proxy_url: str, enabled: bool) -> bool`: Enable/disable proxy
- `await get_next_proxy() -> Optional[Tuple[ProxyConfig, ProxyStats]]`: Get next proxy
- `await release_proxy(proxy_url: str)`: Release proxy after use
- `await mark_proxy_success(proxy_url: str, latency_ms: float)`: Mark request success
- `await mark_proxy_failed(proxy_url: str, error: str)`: Mark request failure
- `await health_check_proxy(proxy_url: str) -> bool`: Check single proxy health
- `await health_check_all() -> Dict[str, bool]`: Check all proxies
- `get_statistics() -> Dict`: Get comprehensive statistics
- `get_proxy_stats(proxy_url: str) -> Optional[Dict]`: Get stats for specific proxy
- `await start()`: Start background tasks
- `await stop()`: Stop background tasks

## Statistics

Get detailed statistics:

```python
stats = manager.get_statistics()

# Global stats
print(stats['global']['total_proxies'])
print(stats['global']['healthy_proxies'])
print(stats['global']['total_requests'])
print(stats['global']['overall_success_rate'])

# Per-proxy stats
for url, proxy_stats in stats['proxies'].items():
    print(f"{url}:")
    print(f"  Success rate: {proxy_stats['success_rate']}%")
    print(f"  Avg latency: {proxy_stats['avg_latency_ms']}ms")
    print(f"  Is healthy: {proxy_stats['is_healthy']}")
```

## Use Cases

- **Web scraping**: Rotate IPs to avoid rate limiting
- **API testing**: Distribute load across multiple proxies
- **Geo-targeting**: Use proxies from specific regions
- **High-availability**: Automatic failover to healthy proxies
- **Performance optimization**: Route through fastest proxies

## Architecture

The addon is completely autonomous with zero dependencies on other Swiftfox addons. It can be used in any project requiring proxy management.

### Key Components

1. **ProxyConfig**: Immutable proxy configuration
2. **ProxyStats**: Real-time statistics tracking
3. **ProxyRotationManager**: Core orchestration and rotation logic
4. **Health Checker**: Background monitoring system
5. **Blacklist Manager**: Automatic failure handling

## Thread Safety

All operations are async-safe with internal locking. Multiple concurrent operations are supported.

## Best Practices

1. **Health Checks**: Enable automatic health checks for production use
2. **Blacklisting**: Set appropriate thresholds based on proxy reliability
3. **Statistics**: Monitor success rates to detect proxy issues
4. **Strategy Selection**:
   - FASTEST: For latency-sensitive applications
   - ROUND_ROBIN: For even load distribution
   - LEAST_USED: For cost optimization (pay-per-request proxies)
   - RANDOM: For maximum unpredictability

## Examples

See the `examples/` directory for complete usage examples:

- `example_basic.py`: Basic proxy rotation
- `example_advanced.py`: Advanced features and monitoring
- `example_strategies.py`: Comparing rotation strategies

## Version History

### 1.0.0 (2026-02-11)
- Initial release
- Extracted from addon-card-checker
- Full async/await support
- Comprehensive statistics
- Multiple rotation strategies

## License

Part of the Swiftfox project.

## Author

Swiftfox Team
