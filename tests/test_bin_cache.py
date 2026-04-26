"""
Tests for BIN Cache with TTL.

Tests:
- Cache get/set operations
- TTL expiration
- Thread safety
- Statistics tracking
- Persistence (save/load)
- Auto-cleanup
"""

import time
import json
import threading
from pathlib import Path
import pytest
import tempfile
import shutil

# Import the BINCache class
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

_addon_dir = Path(__file__).parent.parent / "addons" / "addon-card-checker"
sys.path.insert(0, str(_addon_dir))
from bin_cache import BINCache, CachedBINInfo


@pytest.fixture
def temp_data_dir():
    """Create a temporary data directory for tests."""
    temp_dir = tempfile.mkdtemp()
    yield Path(temp_dir)
    shutil.rmtree(temp_dir)


@pytest.fixture
def cache(temp_data_dir):
    """Create a BINCache instance for testing."""
    return BINCache(temp_data_dir, default_ttl=2)  # 2s TTL for faster tests


def test_cache_set_and_get(cache):
    """Test basic cache set and get operations."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'United States',
        'country_code': 'US'
    }

    # Set cache
    cache.set('411111', bin_info)

    # Get cache
    result = cache.get('411111')

    assert result is not None
    assert result['bin'] == '411111'
    assert result['brand'] == 'visa'
    assert result['type'] == 'credit'
    assert result['bank'] == 'Test Bank'
    assert result['from_cache'] is True


def test_cache_miss(cache):
    """Test cache miss (BIN not in cache)."""
    result = cache.get('999999')
    assert result is None


def test_cache_expiration(cache):
    """Test TTL expiration."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Set with 1s TTL
    cache.set('411111', bin_info, ttl=1)

    # Should be in cache immediately
    result = cache.get('411111')
    assert result is not None

    # Wait for expiration
    time.sleep(1.5)

    # Should be expired now
    result = cache.get('411111')
    assert result is None


def test_cache_statistics(cache):
    """Test cache statistics tracking."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Set cache
    cache.set('411111', bin_info)

    # Hit
    cache.get('411111')
    cache.get('411111')

    # Miss
    cache.get('999999')

    stats = cache.get_stats()

    assert stats['hits'] == 2
    assert stats['misses'] == 1
    assert stats['sets'] == 1
    assert stats['hit_rate'] == 66.67  # 2/(2+1) * 100
    assert stats['total_entries'] == 1
    assert stats['active_entries'] == 1


def test_cache_clear(cache):
    """Test cache clearing."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Add entries
    cache.set('411111', bin_info)
    cache.set('424242', bin_info)

    assert cache.get('411111') is not None
    assert cache.get('424242') is not None

    # Clear
    cache.clear()

    assert cache.get('411111') is None
    assert cache.get('424242') is None

    stats = cache.get_stats()
    assert stats['total_entries'] == 0


def test_cache_persistence(temp_data_dir):
    """Test that cache persists across instances."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Create cache and add entry
    cache1 = BINCache(temp_data_dir, default_ttl=10)
    cache1.set('411111', bin_info)
    del cache1

    # Create new instance - should load from file
    cache2 = BINCache(temp_data_dir, default_ttl=10)
    result = cache2.get('411111')

    assert result is not None
    assert result['bin'] == '411111'
    assert result['brand'] == 'visa'


def test_cache_thread_safety(cache):
    """Test thread-safe operations."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    errors = []

    def set_cache(bin_number):
        try:
            cache.set(bin_number, bin_info)
        except Exception as e:
            errors.append(e)

    def get_cache(bin_number):
        try:
            cache.get(bin_number)
        except Exception as e:
            errors.append(e)

    # Create multiple threads
    threads = []
    for i in range(10):
        bin_num = f'41111{i}'
        t1 = threading.Thread(target=set_cache, args=(bin_num,))
        t2 = threading.Thread(target=get_cache, args=(bin_num,))
        threads.extend([t1, t2])

    # Start all threads
    for t in threads:
        t.start()

    # Wait for completion
    for t in threads:
        t.join()

    # No errors should occur
    assert len(errors) == 0


def test_cache_set_ttl(cache):
    """Test changing default TTL."""
    original_ttl = cache.default_ttl

    cache.set_ttl(5)
    assert cache.default_ttl == 5

    cache.set_ttl(original_ttl)
    assert cache.default_ttl == original_ttl


def test_cache_refresh(cache):
    """Test refreshing a cache entry."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Set with short TTL
    cache.set('411111', bin_info, ttl=1)

    # Get entry info
    entry = cache.get_entry_info('411111')
    assert entry is not None
    original_cached_at = entry['cached_at']

    # Wait a bit
    time.sleep(0.5)

    # Refresh
    refreshed = cache.refresh('411111')
    assert refreshed is True

    # Check that cached_at was updated
    entry = cache.get_entry_info('411111')
    assert entry['cached_at'] > original_cached_at


def test_cached_bin_info_dataclass():
    """Test CachedBINInfo dataclass."""
    info = CachedBINInfo(
        bin='411111',
        brand='visa',
        type='credit',
        bank='Test Bank',
        country='United States',
        country_code='US',
        cached_at=time.time(),
        ttl=86400
    )

    # Test is_expired (should not be expired immediately)
    assert info.is_expired() is False

    # Test to_dict
    data = info.to_dict()
    assert data['bin'] == '411111'
    assert data['brand'] == 'visa'
    assert 'cached_at' in data


def test_auto_cleanup(cache):
    """Test automatic cleanup of expired entries."""
    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Add entry with short TTL
    cache.set('411111', bin_info, ttl=1)
    cache.set('424242', bin_info, ttl=10)  # Won't expire

    # Wait for first entry to expire
    time.sleep(1.5)

    # Trigger cleanup by doing 100 gets
    for i in range(100):
        cache.get('999999')  # Miss

    # Check stats - expired entry should be removed
    stats = cache.get_stats()

    # We should have 1 active entry (424242), cleanup should have run
    assert stats['active_entries'] == 1
    assert stats['cleanups'] >= 1


def test_large_batch_performance(temp_data_dir):
    """Test performance with large number of entries."""
    # Use a longer TTL (60s) so entries don't expire during the batch test
    cache = BINCache(temp_data_dir, default_ttl=60)

    bin_info = {
        'brand': 'visa',
        'type': 'credit',
        'bank': 'Test Bank',
        'country': 'US',
        'country_code': 'US'
    }

    # Add 1000 entries
    start = time.time()
    for i in range(1000):
        cache.set(f'{411111 + i}', bin_info)
    set_time = time.time() - start

    # Get 1000 entries (cache hits)
    start = time.time()
    for i in range(1000):
        result = cache.get(f'{411111 + i}')
        assert result is not None, f"Entry {411111 + i} expired (set took {set_time:.1f}s)"
    get_time = time.time() - start

    # Check stats
    stats = cache.get_stats()
    assert stats['total_entries'] == 1000
    assert stats['hit_rate'] == 100.0  # All hits

    # Performance should be reasonable (relaxed for WSL2/CI environments)
    assert set_time < 30.0  # Should set 1000 entries in < 30s
    assert get_time < 5.0   # Should get 1000 entries in < 5s


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
