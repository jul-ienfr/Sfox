"""
ConfigManager - Gestionnaire centralisé des configurations.

Singleton thread-safe qui charge et cache toutes les configurations JSON.
Utilise SmartCache pour le caching intelligent avec invalidation fichier.
"""

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from src.core.cache import SmartCache

if TYPE_CHECKING:
    from src.core.schemas import UIConfigSchema

logger = logging.getLogger(__name__)


class ConfigManager:
    """
    Gestionnaire centralisé des configurations.
    
    Singleton thread-safe pour charger et cacher les configurations JSON.
    Supporte le chargement lazy ou eager au démarrage.
    
    Usage:
        # Singleton - même instance partout
        manager = ConfigManager()
        
        # Charger une config
        config = manager.get_config("ui_config")
        
        # Raccourcis
        ui = manager.get_ui_config()
        site = manager.get_site_config("amazon.fr")
        
        # Recharger
        manager.reload("ui_config")  # Une config
        manager.reload()              # Toutes
        
        # Stats
        print(manager.stats())
    """
    
    _instance: Optional["ConfigManager"] = None
    _lock: threading.Lock = threading.Lock()
    _initialized: bool = False
    
    # Chemins de base
    BASE_DIR = Path(__file__).parent.parent.parent
    DATA_DIR = BASE_DIR / "data"
    SITES_DIR = DATA_DIR / "sites"
    
    # Liste des configs standard à précharger
    STANDARD_CONFIGS: List[str] = [
        "messages",
        "engine_defaults",
        "pickup_point_config",
        "identity_defaults",
        "ui_config",
        "settings",
        "fingerprint_data",
    ]
    
    def __new__(cls) -> "ConfigManager":
        """Singleton pattern thread-safe."""
        if cls._instance is None:
            with cls._lock:
                # Double-check locking
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialise le manager (une seule fois)."""
        # Éviter la réinitialisation
        if ConfigManager._initialized:
            return
            
        with ConfigManager._lock:
            if ConfigManager._initialized:
                return
                
            # Cache principal pour les configs brutes
            self._cache = SmartCache(
                max_entries=100,
                default_ttl=None,  # Pas d'expiration, invalidé par modification fichier
                name="config_manager"
            )
            
            # Cache pour les configs par site
            self._site_cache = SmartCache(
                max_entries=50,
                default_ttl=None,
                name="site_configs"
            )
            
            # Cache pour les configs validées par Pydantic (ui_config, etc.)
            self._validated_cache: Dict[str, Any] = {}
            self._validated_lock = threading.Lock()

            # Ensemble des domaines déjà validés — séparé de _validated_cache
            # pour éviter les collisions de clés et borner la mémoire (max 100)
            self._site_validated_domains: set = set()
            self._site_validated_lock = threading.Lock()
            
            ConfigManager._initialized = True
            logger.debug("ConfigManager initialisé")
    
    # === Chargement de base ===
    
    def _load_json_file(self, file_path: Path, default: Any = None) -> Any:
        """Charge un fichier JSON avec gestion d'erreur."""
        try:
            if file_path.exists():
                with open(file_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"Erreur JSON dans {file_path.name}: {e}")
        except Exception as e:
            logger.warning(f"Impossible de charger {file_path.name}: {e}")
        return default if default is not None else {}
    
    def _get_config_path(self, name: str) -> Path:
        """Retourne le chemin d'un fichier de config."""
        return self.DATA_DIR / f"{name}.json"
    
    def _get_site_config_path(self, domain: str) -> Path:
        """Retourne le chemin d'un fichier de config site."""
        # Normaliser le domaine (ex: www.amazon.fr → amazon.fr)
        normalized = domain.lower().strip()
        if normalized.startswith("www."):
            normalized = normalized[4:]
        return self.SITES_DIR / f"{normalized}.json"
    
    # === Méthodes principales ===
    
    def get_config(self, name: str, reload: bool = False) -> Dict[str, Any]:
        """
        Récupère une configuration par son nom.
        
        Args:
            name: Nom de la configuration (sans extension .json)
            reload: Force le rechargement depuis le disque
            
        Returns:
            Dictionnaire de configuration
        """
        if reload:
            self._cache.invalidate(name)
            self._invalidate_validated(name)
        
        file_path = self._get_config_path(name)
        
        return self._cache.get(
            name,
            loader=lambda: self._load_json_file(file_path, {}),
            file_path=file_path
        )
    
    def get_ui_config(self) -> Dict[str, Any]:
        """
        Raccourci pour récupérer la configuration UI.
        
        Returns:
            Dictionnaire de configuration UI
        """
        return self.get_config("ui_config")
    
    def get_validated_ui_config(self) -> "UIConfigSchema":
        """
        Récupère la configuration UI validée par Pydantic.
        
        Returns:
            UIConfigSchema validé avec valeurs par défaut si nécessaire
        """
        with self._validated_lock:
            if "ui_config" not in self._validated_cache:
                try:
                    from src.core.schemas import validate_ui_config, get_default_ui_config
                    raw_config = self.get_config("ui_config")
                    validated, warnings = validate_ui_config(raw_config)
                    
                    for warning in warnings:
                        logger.warning(f"[UIConfig] {warning}")
                    
                    self._validated_cache["ui_config"] = validated
                except ImportError as e:
                    logger.warning(f"Module schemas non disponible: {e}")
                    return self.get_config("ui_config")  # type: ignore
                except Exception as e:
                    logger.error(f"Erreur validation UIConfig: {e}")
                    try:
                        from src.core.schemas import get_default_ui_config
                        self._validated_cache["ui_config"] = get_default_ui_config()
                    except ImportError:
                        return self.get_config("ui_config")  # type: ignore
            
            return self._validated_cache["ui_config"]
    
    # === Validation site_config ===

    _SITE_CONFIG_REQUIRED_FIELDS = ("domains", "phases_order", "injection_phases", "selectors")

    def _validate_site_config(self, config: Dict[str, Any], domain: str) -> List[str]:
        """Valide la structure d'une site_config et retourne la liste des avertissements."""
        warnings: List[str] = []
        if not config:
            return warnings

        # Champs requis
        for field in self._SITE_CONFIG_REQUIRED_FIELDS:
            if field not in config:
                warnings.append(f"[{domain}] Champ requis manquant: '{field}'")

        # Cohérence phases_order ↔ injection_phases
        phases_order = config.get("phases_order", [])
        injection_phases = config.get("injection_phases", {})
        if isinstance(phases_order, list) and isinstance(injection_phases, dict):
            for phase in phases_order:
                if phase not in injection_phases:
                    warnings.append(
                        f"[{domain}] Phase '{phase}' dans phases_order mais absente de injection_phases"
                    )
            # Steps référencés dans injection_phases doivent exister dans selectors ou checkboxes
            selectors = config.get("selectors", {})
            checkboxes = config.get("checkboxes", {})
            for phase, steps in injection_phases.items():
                if not isinstance(steps, list):
                    warnings.append(
                        f"[{domain}] injection_phases['{phase}'] devrait être une liste"
                    )
                    continue
                for step in steps:
                    if step not in selectors and step not in checkboxes:
                        warnings.append(
                            f"[{domain}] Step '{step}' (phase '{phase}') absent de selectors et checkboxes"
                        )

        return warnings

    def get_site_config(self, domain: str) -> Dict[str, Any]:
        """
        Récupère la configuration d'un site spécifique.

        Valide la structure au chargement et logge les avertissements.

        Args:
            domain: Domaine du site (ex: "amazon.fr", "www.amazon.fr")

        Returns:
            Dictionnaire de configuration du site, ou {} si non trouvé
        """
        # Normaliser le domaine pour la clé de cache
        normalized = domain.lower().strip()
        if normalized.startswith("www."):
            normalized = normalized[4:]

        file_path = self._get_site_config_path(domain)

        config = self._site_cache.get(
            normalized,
            loader=lambda: self._load_json_file(file_path, {}),
            file_path=file_path
        )

        # Validation au premier chargement — borné à 100 domaines, lock atomique
        if config:
            with self._site_validated_lock:
                if normalized not in self._site_validated_domains:
                    warnings_list = self._validate_site_config(config, domain)
                    for w in warnings_list:
                        logger.warning(f"[SiteConfig] {w}")
                    # Limiter la mémoire à 100 entrées (LRU implicite : vider si plein)
                    if len(self._site_validated_domains) >= 100:
                        self._site_validated_domains.clear()
                    self._site_validated_domains.add(normalized)

        return config
    
    # === Raccourcis vers configs spécifiques ===
    
    def get_messages(self) -> Dict[str, Any]:
        """Récupère les messages utilisateur."""
        return self.get_config("messages")
    
    def get_engine_defaults(self) -> Dict[str, Any]:
        """Récupère les valeurs par défaut du moteur."""
        return self.get_config("engine_defaults")
    
    def get_pickup_config(self) -> Dict[str, Any]:
        """Récupère la configuration des points relais."""
        return self.get_config("pickup_point_config")
    
    def get_identity_defaults(self) -> Dict[str, Any]:
        """Récupère les valeurs par défaut pour les identités."""
        return self.get_config("identity_defaults")
    
    def get_settings(self) -> Dict[str, Any]:
        """Récupère les paramètres généraux."""
        return self.get_config("settings")
    
    def get_fingerprint_data(self) -> Dict[str, Any]:
        """Récupère les données de fingerprint."""
        return self.get_config("fingerprint_data")
    
    # === Accesseurs par clé ===
    
    def get_value(
        self, 
        config_name: str, 
        section: str, 
        key: str = None, 
        default: Any = None
    ) -> Any:
        """
        Récupère une valeur spécifique d'une config.
        
        Args:
            config_name: Nom de la config
            section: Section dans la config
            key: Clé dans la section (optionnel)
            default: Valeur par défaut
            
        Returns:
            Valeur trouvée ou default
        """
        config = self.get_config(config_name)
        section_data = config.get(section, {})
        
        if key is None:
            return section_data if section_data else default
        return section_data.get(key, default)
    
    def get_ui_value(self, section: str, key: str = None, default: Any = None) -> Any:
        """Raccourci pour get_value('ui_config', ...)."""
        return self.get_value("ui_config", section, key, default)
    
    def get_message(self, category: str, key: str, default: str = "", **kwargs) -> str:
        """
        Récupère un message formaté.
        
        Args:
            category: Catégorie du message
            key: Clé du message
            default: Valeur par défaut
            **kwargs: Variables pour le formatage
            
        Returns:
            Message formaté
        """
        messages = self.get_messages()
        msg = messages.get(category, {}).get(key, default)
        
        if kwargs and msg:
            try:
                return msg.format(**kwargs)
            except KeyError:
                return msg
        return msg
    
    # === Rechargement et invalidation ===
    
    def reload(self, name: str = None) -> None:
        """
        Recharge une ou toutes les configurations.
        
        Args:
            name: Nom de la config à recharger, ou None pour toutes
        """
        if name:
            self._cache.invalidate(name)
            self._invalidate_validated(name)
            # Force le rechargement
            self.get_config(name)
            logger.debug(f"Config '{name}' rechargée")
        else:
            # Recharger toutes les configs standard
            self._cache.clear()
            self._site_cache.clear()
            self._invalidate_validated()
            self.preload_all()
            logger.debug("Toutes les configs rechargées")
    
    def invalidate(self, name: str) -> bool:
        """
        Invalide une configuration du cache.
        
        Args:
            name: Nom de la config à invalider
            
        Returns:
            True si l'entrée existait
        """
        self._invalidate_validated(name)
        return self._cache.invalidate(name)
    
    def invalidate_site(self, domain: str) -> bool:
        """
        Invalide une configuration de site.
        
        Args:
            domain: Domaine du site
            
        Returns:
            True si l'entrée existait
        """
        normalized = domain.lower().strip()
        if normalized.startswith("www."):
            normalized = normalized[4:]
        return self._site_cache.invalidate(normalized)
    
    def _invalidate_validated(self, name: str = None) -> None:
        """Invalide le cache des configs validées."""
        with self._validated_lock:
            if name:
                self._validated_cache.pop(name, None)
            else:
                self._validated_cache.clear()
    
    # === Préchargement ===
    
    def preload_all(self) -> None:
        """Précharge toutes les configurations standard."""
        for config_name in self.STANDARD_CONFIGS:
            try:
                self.get_config(config_name)
            except Exception as e:
                logger.warning(f"Impossible de précharger '{config_name}': {e}")
    
    def preload_sites(self, domains: List[str]) -> None:
        """
        Précharge les configurations de sites spécifiques.
        
        Args:
            domains: Liste des domaines à précharger
        """
        for domain in domains:
            try:
                self.get_site_config(domain)
            except Exception as e:
                logger.warning(f"Impossible de précharger site '{domain}': {e}")
    
    # === Statistiques ===
    
    def stats(self) -> Dict[str, Any]:
        """
        Retourne les statistiques complètes du cache.
        
        Returns:
            Dictionnaire avec stats des deux caches
        """
        return {
            "main_cache": self._cache.stats(),
            "site_cache": self._site_cache.stats(),
            "validated_entries": len(self._validated_cache),
            "standard_configs": self.STANDARD_CONFIGS,
        }
    
    def info(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Retourne les infos détaillées d'une config en cache.
        
        Args:
            name: Nom de la config
            
        Returns:
            Métadonnées ou None
        """
        return self._cache.info(name)
    
    def cached_keys(self) -> List[str]:
        """Retourne la liste des configs en cache."""
        return self._cache.keys()
    
    def cached_sites(self) -> List[str]:
        """Retourne la liste des sites en cache."""
        return self._site_cache.keys()
    
    def cleanup(self) -> int:
        """
        Nettoie les entrées expirées ou invalides.
        
        Returns:
            Nombre total d'entrées supprimées
        """
        cleaned = self._cache.cleanup()
        cleaned += self._site_cache.cleanup()
        return cleaned
    
    def __repr__(self) -> str:
        return (
            f"ConfigManager(configs={len(self._cache)}, "
            f"sites={len(self._site_cache)}, "
            f"validated={len(self._validated_cache)})"
        )


# === Instance singleton globale ===

_manager: Optional[ConfigManager] = None


def get_config_manager() -> ConfigManager:
    """
    Récupère l'instance singleton du ConfigManager.
    
    Returns:
        Instance ConfigManager
    """
    global _manager
    if _manager is None:
        _manager = ConfigManager()
    return _manager


# === Fonctions utilitaires raccourcies ===

def get_config(name: str, reload: bool = False) -> Dict[str, Any]:
    """Raccourci pour ConfigManager().get_config()."""
    return get_config_manager().get_config(name, reload)


def get_ui_config() -> Dict[str, Any]:
    """Raccourci pour ConfigManager().get_ui_config()."""
    return get_config_manager().get_ui_config()


def get_site_config(domain: str) -> Dict[str, Any]:
    """Raccourci pour ConfigManager().get_site_config()."""
    return get_config_manager().get_site_config(domain)


def reload_config(name: str = None) -> None:
    """Raccourci pour ConfigManager().reload()."""
    get_config_manager().reload(name)


def invalidate_config(name: str) -> bool:
    """Raccourci pour ConfigManager().invalidate()."""
    return get_config_manager().invalidate(name)


def config_stats() -> Dict[str, Any]:
    """Raccourci pour ConfigManager().stats()."""
    return get_config_manager().stats()
