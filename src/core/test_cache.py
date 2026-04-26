"""
Tests pour le module SmartCache.
"""

import time
import tempfile
from pathlib import Path
import pytest

from src.core.cache import SmartCache, CacheEntry, CacheStats, cached, get_global_cache


class TestCacheEntry:
    """Tests pour CacheEntry."""
    
    def test_entry_not_expired_without_ttl(self):
        """Une entrée sans TTL n'expire jamais."""
        entry = CacheEntry(value="test", created_at=time.time(), ttl=None)
        assert not entry.is_expired()
    
    def test_entry_not_expired_within_ttl(self):
        """Une entrée dans son TTL n'est pas expirée."""
        entry = CacheEntry(value="test", created_at=time.time(), ttl=60)
        assert not entry.is_expired()
    
    def test_entry_expired_after_ttl(self):
        """Une entrée après son TTL est expirée."""
        entry = CacheEntry(value="test", created_at=time.time() - 10, ttl=5)
        assert entry.is_expired()
    
    def test_entry_valid_without_file(self):
        """Une entrée sans fichier associé reste valide."""
        entry = CacheEntry(value="test", created_at=time.time(), ttl=None)
        assert entry.is_valid()
    
    def test_entry_invalid_when_file_modified(self):
        """Une entrée devient invalide si son fichier est modifié."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write("initial")
            file_path = Path(f.name)
        
        try:
            mtime = file_path.stat().st_mtime
            entry = CacheEntry(
                value="test",
                created_at=time.time(),
                ttl=None,
                file_path=file_path,
                file_mtime=mtime - 1  # Simuler un fichier modifié
            )
            assert entry.is_file_modified()
            assert not entry.is_valid()
        finally:
            file_path.unlink()
    
    def test_entry_touch_updates_stats(self):
        """Touch met à jour les statistiques d'accès."""
        entry = CacheEntry(value="test", created_at=time.time(), ttl=None)
        assert entry.access_count == 0
        
        entry.touch()
        assert entry.access_count == 1
        
        entry.touch()
        assert entry.access_count == 2


class TestCacheStats:
    """Tests pour CacheStats."""
    
    def test_hit_rate_zero_when_no_requests(self):
        """Hit rate est 0 sans requêtes."""
        stats = CacheStats()
        assert stats.hit_rate == 0.0
    
    def test_hit_rate_calculation(self):
        """Calcul correct du hit rate."""
        stats = CacheStats(hits=75, misses=25)
        assert stats.hit_rate == 0.75
        assert stats.miss_rate == 0.25
    
    def test_total_requests(self):
        """Total des requêtes = hits + misses."""
        stats = CacheStats(hits=100, misses=50)
        assert stats.total_requests == 150
    
    def test_reset(self):
        """Reset remet tout à zéro."""
        stats = CacheStats(hits=10, misses=5, evictions=2)
        stats.reset()
        assert stats.hits == 0
        assert stats.misses == 0
        assert stats.evictions == 0
    
    def test_to_dict(self):
        """Export en dictionnaire."""
        stats = CacheStats(hits=80, misses=20)
        d = stats.to_dict()
        assert d["hits"] == 80
        assert d["misses"] == 20
        assert d["hit_rate"] == 80.0
        assert d["miss_rate"] == 20.0


class TestSmartCache:
    """Tests pour SmartCache."""
    
    def test_get_set_basic(self):
        """Set et get basiques."""
        cache = SmartCache()
        cache.set("key1", "value1")
        assert cache.get("key1") == "value1"
    
    def test_get_default_when_missing(self):
        """Get retourne default si clé absente."""
        cache = SmartCache()
        assert cache.get("missing", default="default") == "default"
    
    def test_get_with_loader(self):
        """Get avec loader charge la valeur si absente."""
        cache = SmartCache()
        load_count = [0]
        
        def loader():
            load_count[0] += 1
            return "loaded_value"
        
        # Premier appel: loader exécuté
        value = cache.get("key", loader=loader)
        assert value == "loaded_value"
        assert load_count[0] == 1
        
        # Deuxième appel: cache hit, loader non exécuté
        value = cache.get("key", loader=loader)
        assert value == "loaded_value"
        assert load_count[0] == 1
    
    def test_ttl_expiration(self):
        """Les entrées expirent après leur TTL."""
        cache = SmartCache()
        cache.set("key", "value", ttl=0.1)  # 100ms
        
        assert cache.get("key") == "value"
        time.sleep(0.15)
        assert cache.get("key") is None
    
    def test_file_invalidation(self):
        """Les entrées sont invalidées si leur fichier change."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write("initial")
            file_path = Path(f.name)
        
        try:
            cache = SmartCache()
            cache.set("key", "value", file_path=file_path)
            
            assert cache.get("key") == "value"
            
            # Modifier le fichier
            time.sleep(0.01)  # Assurer un mtime différent
            file_path.write_text("modified")
            
            # L'entrée devrait être invalidée
            assert cache.get("key") is None
        finally:
            file_path.unlink()
    
    def test_lru_eviction(self):
        """Éviction LRU quand max_entries atteint."""
        cache = SmartCache(max_entries=3)
        
        cache.set("a", 1)
        cache.set("b", 2)
        cache.set("c", 3)
        
        # Accéder à "a" pour le rendre récent
        cache.get("a")
        
        # Ajouter "d" devrait évincer "b" (le plus ancien non-accédé)
        cache.set("d", 4)
        
        assert cache.get("a") == 1  # Toujours là
        assert cache.get("b") is None  # Évincé
        assert cache.get("c") == 3
        assert cache.get("d") == 4
    
    def test_invalidate(self):
        """Invalidation manuelle d'une clé."""
        cache = SmartCache()
        cache.set("key", "value")
        
        assert cache.invalidate("key") is True
        assert cache.get("key") is None
        assert cache.invalidate("key") is False  # Déjà absent
    
    def test_invalidate_pattern(self):
        """Invalidation par pattern."""
        cache = SmartCache()
        cache.set("config_a", 1)
        cache.set("config_b", 2)
        cache.set("other", 3)
        
        count = cache.invalidate_pattern("config_*")
        assert count == 2
        assert cache.get("config_a") is None
        assert cache.get("config_b") is None
        assert cache.get("other") == 3
    
    def test_clear(self):
        """Clear vide tout le cache."""
        cache = SmartCache()
        cache.set("a", 1)
        cache.set("b", 2)
        
        count = cache.clear()
        assert count == 2
        assert len(cache) == 0
    
    def test_stats_tracking(self):
        """Les statistiques sont correctement trackées."""
        cache = SmartCache()
        cache.set("key", "value")
        
        cache.get("key")  # Hit
        cache.get("key")  # Hit
        cache.get("missing")  # Miss
        
        stats = cache.stats()
        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["hit_rate"] == pytest.approx(66.67, rel=0.01)
    
    def test_contains(self):
        """Test de l'opérateur in."""
        cache = SmartCache()
        cache.set("key", "value")
        
        assert "key" in cache
        assert "missing" not in cache
    
    def test_info(self):
        """Récupération des métadonnées d'une entrée."""
        cache = SmartCache()
        cache.set("key", "value", ttl=60)
        
        info = cache.info("key")
        assert info is not None
        assert info["key"] == "key"
        assert info["ttl"] == 60
        assert info["is_valid"] is True
    
    def test_cleanup(self):
        """Cleanup supprime les entrées invalides."""
        cache = SmartCache()
        cache.set("fresh", "value", ttl=60)
        cache.set("expired", "value", ttl=0.01)
        
        time.sleep(0.02)
        
        cleaned = cache.cleanup()
        assert cleaned == 1
        assert cache.get("fresh") == "value"


class TestCachedDecorator:
    """Tests pour le décorateur @cached."""
    
    def test_cached_decorator_basic(self):
        """Le décorateur met en cache le résultat."""
        call_count = [0]
        
        @cached(key="test_func")
        def expensive_func():
            call_count[0] += 1
            return "result"
        
        # Réinitialiser le cache global
        get_global_cache().clear()
        
        result1 = expensive_func()
        result2 = expensive_func()
        
        assert result1 == "result"
        assert result2 == "result"
        assert call_count[0] == 1  # Appelé une seule fois
    
    def test_cached_decorator_with_ttl(self):
        """Le décorateur respecte le TTL."""
        call_count = [0]
        
        @cached(key="test_ttl", ttl=0.1)
        def func_with_ttl():
            call_count[0] += 1
            return "value"
        
        # Réinitialiser le cache global
        get_global_cache().invalidate("test_ttl")
        call_count[0] = 0
        
        func_with_ttl()
        func_with_ttl()
        assert call_count[0] == 1
        
        time.sleep(0.15)
        func_with_ttl()
        assert call_count[0] == 2  # Rechargé après expiration


class TestThreadSafety:
    """Tests de thread-safety."""
    
    def test_concurrent_access(self):
        """Le cache est thread-safe."""
        import threading
        
        cache = SmartCache(max_entries=100)
        errors = []
        
        def worker(thread_id):
            try:
                for i in range(100):
                    key = f"key_{thread_id}_{i}"
                    cache.set(key, i)
                    cache.get(key)
            except Exception as e:
                errors.append(e)
        
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
