"""
Example usage of addon-proxy-manager

This example demonstrates:
- Adding multiple proxies
- Different rotation strategies
- Health checking
- Success/failure marking
- Statistics retrieval
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from addons.addon_proxy_manager import (
    ProxyRotationManager,
    ProxyConfig,
    ProxyType,
    RotationStrategy
)


async def example_basic():
    """Basic proxy rotation example"""
    print("=== Basic Proxy Rotation Example ===\n")

    # Create manager with round-robin strategy
    manager = ProxyRotationManager(
        strategy=RotationStrategy.ROUND_ROBIN,
        health_check_interval=60,
        blacklist_threshold=3,
        enable_auto_health_check=False  # Disabled for this example
    )

    # Add some proxies
    proxies = [
        ProxyConfig(url="http://proxy1.example.com:8080", proxy_type=ProxyType.HTTP),
        ProxyConfig(url="http://proxy2.example.com:8080", proxy_type=ProxyType.HTTP),
        ProxyConfig(url="http://proxy3.example.com:8080", proxy_type=ProxyType.HTTP),
    ]

    for proxy in proxies:
        manager.add_proxy(proxy)
        print(f"Added proxy: {proxy.url}")

    print("\n--- Getting proxies (round-robin) ---")
    for i in range(6):
        result = await manager.get_next_proxy()
        if result:
            proxy, stats = result
            print(f"Request {i+1}: Using {proxy.url}")

            # Simulate success with random latency
            import random
            latency = random.uniform(50, 200)
            await manager.mark_proxy_success(proxy.url, latency)
            await manager.release_proxy(proxy.url)

    # Show statistics
    stats = manager.get_statistics()
    print("\n--- Statistics ---")
    print(f"Total proxies: {stats['global']['total_proxies']}")
    print(f"Total requests: {stats['global']['total_requests']}")
    print(f"Success rate: {stats['global']['overall_success_rate']:.1f}%")


async def example_strategies():
    """Compare different rotation strategies"""
    print("\n\n=== Rotation Strategies Comparison ===\n")

    strategies = [
        RotationStrategy.ROUND_ROBIN,
        RotationStrategy.LEAST_USED,
        RotationStrategy.FASTEST
    ]

    for strategy in strategies:
        print(f"\n--- Strategy: {strategy.value} ---")

        manager = ProxyRotationManager(
            strategy=strategy,
            enable_auto_health_check=False
        )

        # Add proxies with different characteristics
        proxies = [
            ProxyConfig(url="http://fast-proxy.example.com:8080"),
            ProxyConfig(url="http://slow-proxy.example.com:8080"),
            ProxyConfig(url="http://medium-proxy.example.com:8080"),
        ]

        for proxy in proxies:
            manager.add_proxy(proxy)

        # Simulate requests with different latencies
        latencies = {"fast": 50, "slow": 200, "medium": 100}

        for i in range(5):
            result = await manager.get_next_proxy()
            if result:
                proxy, stats = result
                proxy_type = "fast" if "fast" in proxy.url else "slow" if "slow" in proxy.url else "medium"
                latency = latencies[proxy_type]

                print(f"  Request {i+1}: {proxy_type}-proxy ({latency}ms)")

                await manager.mark_proxy_success(proxy.url, latency)
                await manager.release_proxy(proxy.url)

        # Show which proxy was used most
        stats = manager.get_statistics()
        for url, proxy_stats in stats['proxies'].items():
            print(f"  {url}: {proxy_stats['total_requests']} requests, {proxy_stats['avg_latency_ms']:.1f}ms avg")


async def example_health_check():
    """Demonstrate health checking"""
    print("\n\n=== Health Check Example ===\n")

    manager = ProxyRotationManager(
        strategy=RotationStrategy.ROUND_ROBIN,
        health_check_url="https://httpbin.org/ip",
        enable_auto_health_check=False
    )

    # Add a real proxy (httpbin) and fake ones
    proxies = [
        ProxyConfig(url="http://httpbin.org:80"),  # This should work
        ProxyConfig(url="http://invalid-proxy-12345.com:8080"),  # This will fail
    ]

    for proxy in proxies:
        manager.add_proxy(proxy)
        print(f"Added proxy: {proxy.url}")

    print("\n--- Running health checks ---")
    results = await manager.health_check_all()

    for url, healthy in results.items():
        status = "HEALTHY" if healthy else "UNHEALTHY"
        print(f"{url}: {status}")

    # Get detailed stats
    stats = manager.get_statistics()
    print(f"\nHealthy proxies: {stats['global']['healthy_proxies']}/{stats['global']['total_proxies']}")


async def example_blacklisting():
    """Demonstrate proxy blacklisting"""
    print("\n\n=== Blacklisting Example ===\n")

    manager = ProxyRotationManager(
        strategy=RotationStrategy.ROUND_ROBIN,
        blacklist_threshold=3,
        blacklist_duration=10,  # 10 seconds for demo
        enable_auto_health_check=False
    )

    # Add proxies
    proxies = [
        ProxyConfig(url="http://proxy1.example.com:8080"),
        ProxyConfig(url="http://proxy2.example.com:8080"),
    ]

    for proxy in proxies:
        manager.add_proxy(proxy)

    # Simulate failures on proxy1
    print("--- Simulating failures on proxy1 ---")
    for i in range(4):
        await manager.mark_proxy_failed("http://proxy1.example.com:8080", f"Error {i+1}")

        stats = manager.get_proxy_stats("http://proxy1.example.com:8080")
        print(f"Failure {i+1}: consecutive_failures={stats['consecutive_failures']}, blacklisted={stats['is_blacklisted']}")

    # Try to get proxies
    print("\n--- Getting proxies (proxy1 should be blacklisted) ---")
    for i in range(3):
        result = await manager.get_next_proxy()
        if result:
            proxy, stats = result
            print(f"Request {i+1}: Using {proxy.url}")
            await manager.release_proxy(proxy.url)


async def example_authenticated_proxy():
    """Demonstrate authenticated proxy usage"""
    print("\n\n=== Authenticated Proxy Example ===\n")

    manager = ProxyRotationManager(enable_auto_health_check=False)

    # Add authenticated proxy
    proxy = ProxyConfig(
        url="http://proxy.example.com:8080",
        auth="username:password",
        proxy_type=ProxyType.HTTP
    )

    manager.add_proxy(proxy)

    result = await manager.get_next_proxy()
    if result:
        proxy_config, stats = result
        formatted_url = proxy_config.get_proxy_url()
        print(f"Proxy URL with auth: {formatted_url}")
        await manager.release_proxy(proxy_config.url)


async def main():
    """Run all examples"""
    await example_basic()
    await example_strategies()
    # await example_health_check()  # Commented out as it makes real HTTP requests
    await example_blacklisting()
    await example_authenticated_proxy()

    print("\n\n=== All examples completed ===")


if __name__ == "__main__":
    asyncio.run(main())
