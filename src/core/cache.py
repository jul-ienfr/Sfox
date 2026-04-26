"""
Cache intelligent avec TTL, invalidation par fichier, et LRU.

Features:
- TTL configurable par entrée
- Invalidation automatique si le fichier source est modifié
- Éviction LRU quand la limite d'entrées est atteinte
- Statistiques de performance (hit rate, miss rate, etc.)
"""

import time
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Optional, TypeVar, Generic
from collections import OrderedDict


T = TypeVar('T')


@dataclass
class CacheEntry(Generic[T]):
    """Entrée de cache avec métadonnées."""
    value: T
    created_at: float
    ttl: Optional[float]  # None = pas d'expiration
    file_path: Optional[Path] = None
    file_mtime: Optional[float] = None
    access_count: int = 0
    last_access: float = field(default_factory=time.time)
    
    def is_expired(self) -> bool:
        """Vérifie si l'entrée a expiré (TTL dépassé)."""
        if self.ttl is None:
            return False
        return (time.time() - self.created_at) > self.ttl
    
    def is_file_modified(self) -> bool:
        """Vérifie si le fichier source a été modifié."""
        if self.file_path is None:
            return False
        try:
            current_mtime = self.file_path.stat().st_mtime
            return current_mtime != self.file_mtime
        except (OSError, FileNotFoundError):
            return True  # Fichier supprimé = invalide
    
    def is_valid(self) -> bool:
        """Vérifie si l'entrée est toujours valide."""
        return not self.is_expired() and not self.is_file_modified()
    
    def touch(self) -> None:
        """Met à jour les stats d'accès."""
        self.access_count += 1
        self.last_access = time.time()


@dataclass
class CacheStats:
    """Statistiques du cache."""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    expirations: int = 0
    file_invalidations: int = 0
    manual_invalidations: int = 0
    
    @property
    def total_requests(self) -> int:
        return self.hits + self.misses
    
    @property
    def hit_rate(self) -> float:
        """Taux de succès du cache (0.0 à 1.0)."""
        if self.total_requests == 0:
            return 0.0
        return self.hits / self.total_requests
    
    @property
    def miss_rate(self) -> float:
        """Taux d'échec du cache (0.0 à 1.0)."""
        return 1.0 - self.hit_rate
    
    def to_dict(self) -> Dict[str, Any]:
        """Exporte les stats en dictionnaire."""
        return {
            "hits": self.hits,
            "misses": self.misses,
            "evictions": self.evictions,
            "expirations": self.expirations,
            "file_invalidations": self.file_invalidations,
            "manual_invalidations": self.manual_invalidations,
            "total_requests": self.total_requests,
            "hit_rate": round(self.hit_rate * 100, 2),
            "miss_rate": round(self.miss_rate * 100, 2),
        }
    
    def reset(self) -> None:
        """Réinitialise les statistiques."""
        self.hits = 0
        self.misses = 0
        self.evictions = 0
        self.expirations = 0
        self.file_invalidations = 0
        self.manual_invalidations = 0


class SmartCache:
    """
    Cache intelligent avec TTL, invalidation par fichier, et LRU.
    
    Exemple d'utilisation:
        cache = SmartCache(max_entries=100, default_ttl=300)
        
        # Set avec TTL personnalisé
        cache.set("config", data, ttl=600, file_path=Path("config.json"))
        
        # Get avec loader automatique
        value = cache.get("config", loader=lambda: load_config())
        
        # Stats
        print(cache.stats())
    """
    
    def __init__(
        self,
        max_entries: int = 100,
        default_ttl: Optional[float] = None,
        name: str = "default"
    ):
        """
        Initialise le cache.
        
        Args:
            max_entries: Nombre maximum d'entrées avant éviction LRU
            default_ttl: TTL par défaut en secondes (None = pas d'expiration)
            name: Nom du cache pour le logging/debug
        """
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._max_entries = max_entries
        self._default_ttl = default_ttl
        self._name = name
        self._stats = CacheStats()
        self._lock = threading.RLock()
    
    def get(
        self,
        key: str,
        default: Any = None,
        loader: Optional[Callable[[], T]] = None,
        ttl: Optional[float] = None,
        file_path: Optional[Path] = None
    ) -> Optional[T]:
        """
        Récupère une valeur du cache.
        
        Args:
            key: Clé de cache
            default: Valeur par défaut si absent
            loader: Fonction pour charger la valeur si absente (optionnel)
            ttl: TTL pour la nouvelle entrée si loader utilisé
            file_path: Chemin fichier pour invalidation si loader utilisé
            
        Returns:
            Valeur ou default
        """
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is not None:
                # Vérifier la validité
                if entry.is_valid():
                    # Hit! Mettre à jour LRU et stats
                    entry.touch()
                    self._cache.move_to_end(key)
                    self._stats.hits += 1
                    return entry.value
                else:
                    # Entrée invalide - supprimer
                    if entry.is_expired():
                        self._stats.expirations += 1
                    elif entry.is_file_modified():
                        self._stats.file_invalidations += 1
                    del self._cache[key]
            
            # Miss
            self._stats.misses += 1
            
            # Utiliser le loader si fourni
            if loader is not None:
                value = loader()
                self.set(key, value, ttl=ttl, file_path=file_path)
                return value
            
            return default
    
    def set(
        self,
        key: str,
        value: T,
        ttl: Optional[float] = None,
        file_path: Optional[Path] = None
    ) -> None:
        """
        Stocke une valeur dans le cache.
        
        Args:
            key: Clé de cache
            value: Valeur à stocker
            ttl: TTL en secondes (None = utiliser default_ttl)
            file_path: Chemin fichier pour invalidation automatique
        """
        with self._lock:
            # Utiliser TTL fourni ou par défaut
            effective_ttl = ttl if ttl is not None else self._default_ttl
            
            # Récupérer mtime si fichier spécifié
            file_mtime = None
            if file_path is not None:
                file_path = Path(file_path)
                try:
                    file_mtime = file_path.stat().st_mtime
                except (OSError, FileNotFoundError):
                    pass
            
            # Créer l'entrée
            entry = CacheEntry(
                value=value,
                created_at=time.time(),
                ttl=effective_ttl,
                file_path=file_path,
                file_mtime=file_mtime
            )
            
            # Si la clé existe déjà, la supprimer pour réordonner
            if key in self._cache:
                del self._cache[key]
            
            # Ajouter en fin (plus récent)
            self._cache[key] = entry
            
            # Éviction LRU si nécessaire
            self._evict_if_needed()
    
    def invalidate(self, key: str) -> bool:
        """
        Invalide une entrée spécifique.
        
        Args:
            key: Clé à invalider
            
        Returns:
            True si l'entrée existait et a été supprimée
        """
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                self._stats.manual_invalidations += 1
                return True
            return False
    
    def invalidate_pattern(self, pattern: str) -> int:
        """
        Invalide toutes les entrées correspondant au pattern.
        
        Args:
            pattern: Pattern de recherche (supporte * comme wildcard simple)
            
        Returns:
            Nombre d'entrées invalidées
        """
        import fnmatch
        with self._lock:
            keys_to_remove = [
                k for k in self._cache.keys()
                if fnmatch.fnmatch(k, pattern)
            ]
            for key in keys_to_remove:
                del self._cache[key]
                self._stats.manual_invalidations += 1
            return len(keys_to_remove)
    
    def clear(self) -> int:
        """
        Vide entièrement le cache.
        
        Returns:
            Nombre d'entrées supprimées
        """
        with self._lock:
            count = len(self._cache)
            self._cache.clear()
            return count
    
    def stats(self) -> Dict[str, Any]:
        """
        Retourne les statistiques du cache.
        
        Returns:
            Dictionnaire avec toutes les stats
        """
        with self._lock:
            base_stats = self._stats.to_dict()
            base_stats.update({
                "name": self._name,
                "current_entries": len(self._cache),
                "max_entries": self._max_entries,
                "default_ttl": self._default_ttl,
                "utilization": round(len(self._cache) / self._max_entries * 100, 2)
                    if self._max_entries > 0 else 0,
            })
            return base_stats
    
    def reset_stats(self) -> None:
        """Réinitialise les statistiques de performance."""
        with self._lock:
            self._stats.reset()
    
    def keys(self) -> list[str]:
        """Retourne la liste des clés en cache."""
        with self._lock:
            return list(self._cache.keys())
    
    def contains(self, key: str) -> bool:
        """Vérifie si une clé est en cache et valide."""
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return False
            return entry.is_valid()
    
    def info(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Retourne les métadonnées d'une entrée.
        
        Args:
            key: Clé de cache
            
        Returns:
            Dictionnaire avec les métadonnées ou None
        """
        with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            
            return {
                "key": key,
                "created_at": entry.created_at,
                "ttl": entry.ttl,
                "expires_at": entry.created_at + entry.ttl if entry.ttl else None,
                "time_remaining": max(0, (entry.created_at + entry.ttl) - time.time())
                    if entry.ttl else None,
                "file_path": str(entry.file_path) if entry.file_path else None,
                "access_count": entry.access_count,
                "last_access": entry.last_access,
                "is_valid": entry.is_valid(),
                "is_expired": entry.is_expired(),
                "is_file_modified": entry.is_file_modified(),
            }
    
    def cleanup(self) -> int:
        """
        Supprime les entrées expirées ou invalides.
        
        Returns:
            Nombre d'entrées supprimées
        """
        with self._lock:
            keys_to_remove = []
            for key, entry in self._cache.items():
                if not entry.is_valid():
                    keys_to_remove.append(key)
                    if entry.is_expired():
                        self._stats.expirations += 1
                    elif entry.is_file_modified():
                        self._stats.file_invalidations += 1
            
            for key in keys_to_remove:
                del self._cache[key]
            
            return len(keys_to_remove)
    
    def _evict_if_needed(self) -> None:
        """Éviction LRU si le cache dépasse la limite."""
        while len(self._cache) > self._max_entries:
            # Supprimer le plus ancien (début de OrderedDict)
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
            self._stats.evictions += 1
    
    def __len__(self) -> int:
        return len(self._cache)
    
    def __contains__(self, key: str) -> bool:
        return self.contains(key)
    
    def __repr__(self) -> str:
        return (
            f"SmartCache(name={self._name!r}, entries={len(self)}/{self._max_entries}, "
            f"hit_rate={self._stats.hit_rate:.1%})"
        )


# === Cache global singleton ===

_global_cache: Optional[SmartCache] = None


def get_global_cache() -> SmartCache:
    """Récupère le cache global singleton."""
    global _global_cache
    if _global_cache is None:
        _global_cache = SmartCache(
            max_entries=200,
            default_ttl=None,  # Pas d'expiration par défaut pour les configs
            name="global"
        )
    return _global_cache


def cache_stats() -> Dict[str, Any]:
    """Raccourci pour obtenir les stats du cache global."""
    return get_global_cache().stats()


# === Décorateur de cache ===

def cached(
    key: Optional[str] = None,
    ttl: Optional[float] = None,
    file_path: Optional[Path] = None
):
    """
    Décorateur pour mettre en cache le résultat d'une fonction.
    
    Exemple:
        @cached(key="my_data", ttl=300)
        def load_data():
            return expensive_operation()
    """
    def decorator(func: Callable[[], T]) -> Callable[[], T]:
        cache_key = key or func.__name__
        
        def wrapper() -> T:
            cache = get_global_cache()
            return cache.get(
                cache_key,
                loader=func,
                ttl=ttl,
                file_path=file_path
            )
        
        wrapper.__name__ = func.__name__
        wrapper.__doc__ = func.__doc__
        wrapper._cache_key = cache_key  # Expose la clé pour invalidation manuelle
        return wrapper
    
    return decorator
