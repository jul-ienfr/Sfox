"""
Result Cache - Cache intelligent des résultats de tests avec TTL.

Évite de tester plusieurs fois la même carte sur le même site.
Cache avec expiration configurable et invalidation intelligente.

Amélioration #3
"""

import logging
import time
import hashlib
import json
from dataclasses import dataclass, field
from typing import Dict, Optional, Any, Tuple
from datetime import datetime, timedelta
from pathlib import Path
from collections import OrderedDict

logger = logging.getLogger("addon-card-checker.result_cache")


@dataclass
class CacheEntry:
    """Entrée de cache avec métadonnées."""
    key: str
    value: Any
    created_at: float
    expires_at: float
    hits: int = 0
    last_hit: Optional[float] = None

    # Métadonnées du test
    card_bin: Optional[str] = None
    site: Optional[str] = None
    status: Optional[str] = None

    def is_expired(self) -> bool:
        """Vérifie si l'entrée est expirée."""
        return time.time() > self.expires_at

    def refresh_ttl(self, ttl_seconds: int):
        """Prolonge le TTL."""
        self.expires_at = time.time() + ttl_seconds


@dataclass
class CacheStats:
    """Statistiques du cache."""
    total_hits: int = 0
    total_misses: int = 0
    total_sets: int = 0
    total_evictions: int = 0
    total_expirations: int = 0

    def hit_rate(self) -> float:
        """Calcule le taux de hit."""
        total = self.total_hits + self.total_misses
        return self.total_hits / total if total > 0 else 0.0


class ResultCache:
    """
    Cache intelligent des résultats de tests.

    Features:
    - TTL configurable par type de résultat
    - LRU eviction policy
    - Invalidation par BIN ou site
    - Persistence optionnelle sur disque
    - Statistiques de hit/miss
    - Warm-up automatique
    """

    def __init__(
        self,
        max_size: int = 10000,
        default_ttl_seconds: int = 3600,
        ttl_by_status: Optional[Dict[str, int]] = None,
        persistence_path: Optional[Path] = None,
        auto_cleanup_interval: int = 300  # 5 minutes
    ):
        """
        Initialize result cache.

        Args:
            max_size: Taille maximale du cache
            default_ttl_seconds: TTL par défaut (1h)
            ttl_by_status: TTL spécifique par status (ex: {"LIVE": 86400, "DEAD": 3600})
            persistence_path: Chemin pour persister le cache
            auto_cleanup_interval: Intervalle de nettoyage automatique (secondes)
        """
        self.max_size = max_size
        self.default_ttl = default_ttl_seconds
        self.ttl_by_status = ttl_by_status or {
            "LIVE": 86400,  # 24h pour cartes vivantes
            "DEAD": 3600,   # 1h pour cartes mortes
            "UNKNOWN": 1800,  # 30min pour statut inconnu
            "ERROR": 600    # 10min pour erreurs
        }
        self.persistence_path = persistence_path
        self.auto_cleanup_interval = auto_cleanup_interval

        # Cache principal (OrderedDict pour LRU)
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()

        # Stats
        self.stats = CacheStats()

        # Cleanup
        self._last_cleanup = time.time()

        # Charger depuis disque si disponible
        if self.persistence_path and self.persistence_path.exists():
            self._load_from_disk()

        logger.info(
            f"Result Cache initialized (max_size={max_size}, "
            f"default_ttl={default_ttl_seconds}s, entries={len(self._cache)})"
        )

    def _generate_cache_key(
        self,
        card_number: str,
        site: str,
        additional_params: Optional[Dict] = None
    ) -> str:
        """
        Génère une clé de cache unique.

        Args:
            card_number: Numéro de carte
            site: Site testé
            additional_params: Paramètres additionnels (montant, devise, etc.)

        Returns:
            Clé de cache (hash SHA256)
        """
        # Anonymiser le numéro (garder seulement BIN + 4 derniers chiffres)
        card_bin = card_number[:6] if len(card_number) >= 6 else card_number
        card_last4 = card_number[-4:] if len(card_number) >= 4 else ""

        key_data = {
            "bin": card_bin,
            "last4": card_last4,
            "site": site
        }

        # Ajouter params additionnels si présents
        if additional_params:
            key_data.update(additional_params)

        # Hasher pour anonymat
        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.sha256(key_str.encode()).hexdigest()

    def _get_ttl_for_status(self, status: str) -> int:
        """Récupère le TTL approprié selon le status."""
        return self.ttl_by_status.get(status, self.default_ttl)

    def _evict_lru(self):
        """Éviction LRU : supprime l'entrée la moins récemment utilisée."""
        if len(self._cache) >= self.max_size:
            # OrderedDict maintient l'ordre d'insertion
            # Supprimer le premier (= plus ancien)
            oldest_key = next(iter(self._cache))
            del self._cache[oldest_key]
            self.stats.total_evictions += 1
            logger.debug(f"LRU eviction: {oldest_key}")

    def _cleanup_expired(self):
        """Nettoie les entrées expirées."""
        now = time.time()
        if now - self._last_cleanup < self.auto_cleanup_interval:
            return

        expired_keys = [
            key for key, entry in self._cache.items()
            if entry.is_expired()
        ]

        for key in expired_keys:
            del self._cache[key]
            self.stats.total_expirations += 1

        if expired_keys:
            logger.info(f"Cleaned up {len(expired_keys)} expired entries")

        self._last_cleanup = now

    def get(
        self,
        card_number: str,
        site: str,
        additional_params: Optional[Dict] = None
    ) -> Optional[Any]:
        """
        Récupère un résultat du cache.

        Args:
            card_number: Numéro de carte
            site: Site testé
            additional_params: Paramètres additionnels

        Returns:
            Résultat du cache ou None si non trouvé/expiré
        """
        self._cleanup_expired()

        key = self._generate_cache_key(card_number, site, additional_params)

        if key in self._cache:
            entry = self._cache[key]

            # Vérifier expiration
            if entry.is_expired():
                del self._cache[key]
                self.stats.total_misses += 1
                self.stats.total_expirations += 1
                logger.debug(f"Cache expired: {key}")
                return None

            # Hit
            entry.hits += 1
            entry.last_hit = time.time()
            self.stats.total_hits += 1

            # Déplacer à la fin (LRU)
            self._cache.move_to_end(key)

            logger.debug(f"Cache hit: {key} (hits={entry.hits})")
            return entry.value

        # Miss
        self.stats.total_misses += 1
        logger.debug(f"Cache miss: {key}")
        return None

    def set(
        self,
        card_number: str,
        site: str,
        value: Any,
        status: Optional[str] = None,
        additional_params: Optional[Dict] = None,
        ttl_override: Optional[int] = None
    ):
        """
        Met un résultat en cache.

        Args:
            card_number: Numéro de carte
            site: Site testé
            value: Résultat à cacher
            status: Status du résultat (pour TTL adaptatif)
            additional_params: Paramètres additionnels
            ttl_override: TTL custom (override)
        """
        key = self._generate_cache_key(card_number, site, additional_params)

        # Calculer TTL
        if ttl_override:
            ttl = ttl_override
        elif status:
            ttl = self._get_ttl_for_status(status)
        else:
            ttl = self.default_ttl

        # Éviction LRU si plein
        self._evict_lru()

        # Créer entrée
        card_bin = card_number[:6] if len(card_number) >= 6 else None
        entry = CacheEntry(
            key=key,
            value=value,
            created_at=time.time(),
            expires_at=time.time() + ttl,
            card_bin=card_bin,
            site=site,
            status=status
        )

        self._cache[key] = entry
        self.stats.total_sets += 1

        logger.debug(f"Cache set: {key} (ttl={ttl}s, status={status})")

        # Persister si activé
        if self.persistence_path:
            self._save_to_disk_async()

    def invalidate_by_bin(self, bin: str):
        """
        Invalide toutes les entrées pour un BIN.

        Args:
            bin: BIN à invalider
        """
        keys_to_delete = [
            key for key, entry in self._cache.items()
            if entry.card_bin == bin
        ]

        for key in keys_to_delete:
            del self._cache[key]

        logger.info(f"Invalidated {len(keys_to_delete)} entries for BIN {bin}")

    def invalidate_by_site(self, site: str):
        """
        Invalide toutes les entrées pour un site.

        Args:
            site: Site à invalider
        """
        keys_to_delete = [
            key for key, entry in self._cache.items()
            if entry.site == site
        ]

        for key in keys_to_delete:
            del self._cache[key]

        logger.info(f"Invalidated {len(keys_to_delete)} entries for site {site}")

    def clear(self):
        """Vide complètement le cache."""
        count = len(self._cache)
        self._cache.clear()
        logger.info(f"Cache cleared ({count} entries)")

    def get_statistics(self) -> Dict[str, Any]:
        """
        Retourne les statistiques du cache.

        Returns:
            Dict avec statistiques complètes
        """
        return {
            "size": len(self._cache),
            "max_size": self.max_size,
            "fill_rate": len(self._cache) / self.max_size,
            "hit_rate": self.stats.hit_rate(),
            "total_hits": self.stats.total_hits,
            "total_misses": self.stats.total_misses,
            "total_sets": self.stats.total_sets,
            "total_evictions": self.stats.total_evictions,
            "total_expirations": self.stats.total_expirations,
            "entries_by_site": self._get_entries_by_site(),
            "entries_by_bin": self._get_entries_by_bin()
        }

    def _get_entries_by_site(self) -> Dict[str, int]:
        """Compte les entrées par site."""
        site_counts = {}
        for entry in self._cache.values():
            if entry.site:
                site_counts[entry.site] = site_counts.get(entry.site, 0) + 1
        return site_counts

    def _get_entries_by_bin(self) -> Dict[str, int]:
        """Compte les entrées par BIN."""
        bin_counts = {}
        for entry in self._cache.values():
            if entry.card_bin:
                bin_counts[entry.card_bin] = bin_counts.get(entry.card_bin, 0) + 1
        return bin_counts

    def _save_to_disk_async(self):
        """Sauvegarde asynchrone sur disque via thread."""
        import threading
        thread = threading.Thread(target=self._save_to_disk, daemon=True)
        thread.start()

    def _save_to_disk(self):
        """Sauvegarde le cache sur disque."""
        if not self.persistence_path:
            return

        try:
            # Sérialiser les entrées non expirées
            cache_data = {
                "version": "1.0",
                "saved_at": time.time(),
                "entries": [
                    {
                        "key": entry.key,
                        "value": entry.value,
                        "created_at": entry.created_at,
                        "expires_at": entry.expires_at,
                        "hits": entry.hits,
                        "card_bin": entry.card_bin,
                        "site": entry.site,
                        "status": entry.status
                    }
                    for entry in self._cache.values()
                    if not entry.is_expired()
                ]
            }

            self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.persistence_path, 'w', encoding='utf-8') as f:
                json.dump(cache_data, f, indent=2)

            logger.debug(f"Cache saved to disk ({len(cache_data['entries'])} entries)")

        except Exception as e:
            logger.error(f"Failed to save cache to disk: {e}")

    def _load_from_disk(self):
        """Charge le cache depuis le disque."""
        if not self.persistence_path or not self.persistence_path.exists():
            return

        try:
            with open(self.persistence_path, 'r', encoding='utf-8') as f:
                cache_data = json.load(f)

            loaded = 0
            skipped = 0

            for entry_dict in cache_data.get("entries", []):
                # Recréer l'entrée
                entry = CacheEntry(
                    key=entry_dict["key"],
                    value=entry_dict["value"],
                    created_at=entry_dict["created_at"],
                    expires_at=entry_dict["expires_at"],
                    hits=entry_dict.get("hits", 0),
                    card_bin=entry_dict.get("card_bin"),
                    site=entry_dict.get("site"),
                    status=entry_dict.get("status")
                )

                # Ignorer si expiré
                if entry.is_expired():
                    skipped += 1
                    continue

                self._cache[entry.key] = entry
                loaded += 1

            logger.info(f"Cache loaded from disk ({loaded} entries, {skipped} expired)")

        except Exception as e:
            logger.error(f"Failed to load cache from disk: {e}")

    def warm_up(self, results: list):
        """
        Pré-remplit le cache avec des résultats existants.

        Args:
            results: Liste de résultats à ajouter au cache
                     Format: [{"card_number": "...", "site": "...", "result": {...}, "status": "..."}]
        """
        for item in results:
            self.set(
                card_number=item["card_number"],
                site=item["site"],
                value=item["result"],
                status=item.get("status")
            )

        logger.info(f"Cache warmed up with {len(results)} results")


# Export
__all__ = ['ResultCache', 'CacheEntry', 'CacheStats']
