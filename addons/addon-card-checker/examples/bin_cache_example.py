"""
Example usage of BIN Cache system.

This demonstrates the performance improvement from caching BIN lookups.
"""

import time
from pathlib import Path
from bin_cache import BINCache


def simulate_api_call(bin_number: str) -> dict:
    """Simulate a slow API call (100ms)."""
    time.sleep(0.1)
    return {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'United States',
        'country_code': 'US'
    }


def example_without_cache(card_numbers: list):
    """Process cards WITHOUT cache (slow)."""
    print("\n=== WITHOUT CACHE ===")
    start = time.time()

    for card in card_numbers:
        bin_number = card[:6]
        # Every card = API call
        info = simulate_api_call(bin_number)

    elapsed = time.time() - start
    print(f"Processed {len(card_numbers)} cards")
    print(f"API calls: {len(card_numbers)}")
    print(f"Time: {elapsed:.2f}s")
    return elapsed


def example_with_cache(card_numbers: list):
    """Process cards WITH cache (fast)."""
    print("\n=== WITH CACHE ===")

    # Initialize cache
    cache = BINCache(Path("data"), default_ttl=86400)

    start = time.time()
    api_calls = 0

    for card in card_numbers:
        bin_number = card[:6]

        # Try cache first
        cached = cache.get(bin_number)
        if cached:
            # Cache hit - no API call
            info = cached
        else:
            # Cache miss - do API call
            info = simulate_api_call(bin_number)
            cache.set(bin_number, info)
            api_calls += 1

    elapsed = time.time() - start

    # Get statistics
    stats = cache.get_stats()

    print(f"Processed {len(card_numbers)} cards")
    print(f"API calls: {api_calls}")
    print(f"Time: {elapsed:.2f}s")
    print(f"Cache hit rate: {stats['hit_rate']:.1f}%")
    print(f"Cache entries: {stats['total_entries']}")
    return elapsed, stats


def main():
    """Run example comparison."""
    print("=" * 60)
    print("BIN CACHE PERFORMANCE COMPARISON")
    print("=" * 60)

    # Generate 10K test cards with 100 unique BINs
    # (simulates real-world scenario where many cards share same BIN)
    print("\nGenerating 10,000 test cards (100 unique BINs)...")
    card_numbers = []
    for i in range(100):  # 100 unique BINs
        bin_prefix = f"{411111 + i}"
        for j in range(100):  # 100 cards per BIN
            card_numbers.append(f"{bin_prefix}1234567890")

    print(f"Total cards: {len(card_numbers)}")
    print(f"Unique BINs: 100")

    # Test WITHOUT cache
    time_without = example_without_cache(card_numbers)

    # Test WITH cache
    time_with, stats = example_with_cache(card_numbers)

    # Results
    print("\n" + "=" * 60)
    print("RESULTS")
    print("=" * 60)
    print(f"Without cache: {time_without:.2f}s")
    print(f"With cache:    {time_with:.2f}s")
    print(f"Speedup:       {time_without / time_with:.1f}x faster")
    print(f"Time saved:    {time_without - time_with:.2f}s")
    print(f"Cache hit rate: {stats['hit_rate']:.1f}%")


if __name__ == '__main__':
    main()
