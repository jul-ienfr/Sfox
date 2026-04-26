"""
Chargeur centralisé des configurations JSON.
Charge les fichiers de configuration une seule fois au démarrage et les met en cache.
Utilise SmartCache pour TTL, invalidation fichier, et LRU.
Inclut validation Pydantic avec fallback gracieux.
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, TYPE_CHECKING

from src.core.cache import SmartCache, cache_stats as global_cache_stats

if TYPE_CHECKING:
    from src.core.schemas import UIConfigSchema

logger = logging.getLogger(__name__)

# Chemins de base
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"

# Cache intelligent pour les configurations
# TTL=None signifie pas d'expiration auto, mais invalide si fichier modifié
_config_cache = SmartCache(
    max_entries=50,
    default_ttl=None,  # Configs persistantes, invalidées par modification fichier
    name="config"
)

# Cache pour les configurations validées par Pydantic
_validated_cache: Dict[str, Any] = {}


def _load_json_file(file_path: Path, default: Any = None) -> Any:
    """Charge un fichier JSON avec gestion d'erreur."""
    try:
        if file_path.exists():
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"JSON corrompu: {file_path.name}: {e}")
        # Configs critiques : propager l'erreur
        if file_path.name in ("settings.json", "engine_defaults.json"):
            raise
    except Exception as e:
        logger.error(f"Impossible de charger {file_path.name}: {e}")
    return default if default is not None else {}


def get_config(config_name: str, reload: bool = False) -> Dict[str, Any]:
    """
    Récupère une configuration par son nom.
    
    Args:
        config_name: Nom de la configuration (sans extension .json)
        reload: Force le rechargement depuis le disque
        
    Returns:
        Dictionnaire de configuration
    """
    if reload:
        _config_cache.invalidate(config_name)
    
    file_path = DATA_DIR / f"{config_name}.json"
    
    # Utilise le loader automatique du cache
    return _config_cache.get(
        config_name,
        loader=lambda: _load_json_file(file_path, {}),
        file_path=file_path
    )


def get_messages() -> Dict[str, Any]:
    """Récupère les messages utilisateur."""
    return get_config("messages")


def get_engine_defaults() -> Dict[str, Any]:
    """Récupère les valeurs par défaut du moteur."""
    return get_config("engine_defaults")


def get_pickup_config() -> Dict[str, Any]:
    """Récupère la configuration des points relais."""
    return get_config("pickup_point_config")


def get_identity_defaults() -> Dict[str, Any]:
    """Récupère les valeurs par défaut pour les identités."""
    return get_config("identity_defaults")


def get_ui_config() -> Dict[str, Any]:
    """Récupère la configuration UI."""
    return get_config("ui_config")


def get_validated_ui_config() -> "UIConfigSchema":
    """
    Récupère la configuration UI validée par Pydantic.
    
    Charge la config brute, la valide avec les schémas Pydantic,
    et retourne un objet typé avec valeurs par défaut si nécessaire.
    
    Returns:
        UIConfigSchema: Configuration validée avec valeurs par défaut si nécessaire
    """
    global _validated_cache
    
    if "ui_config" not in _validated_cache:
        try:
            from src.core.schemas import validate_ui_config, get_default_ui_config
            raw_config = get_config("ui_config")
            validated, warnings = validate_ui_config(raw_config)
            
            for warning in warnings:
                logger.warning(f"[UIConfig] {warning}")
            
            _validated_cache["ui_config"] = validated
        except ImportError as e:
            logger.warning(f"Module schemas non disponible: {e}")
            # Fallback: créer un objet mock minimal
            return get_config("ui_config")  # type: ignore
        except Exception as e:
            logger.error(f"Erreur validation UIConfig: {e}")
            # Fallback: retourner config par défaut
            try:
                from src.core.schemas import get_default_ui_config
                _validated_cache["ui_config"] = get_default_ui_config()
            except ImportError:
                return get_config("ui_config")  # type: ignore
    
    return _validated_cache["ui_config"]


def invalidate_validated_cache(config_name: str = None) -> None:
    """
    Invalide le cache des configurations validées.
    
    Args:
        config_name: Nom spécifique à invalider, ou None pour tout
    """
    global _validated_cache
    if config_name:
        _validated_cache.pop(config_name, None)
    else:
        _validated_cache.clear()


def get_settings() -> Dict[str, Any]:
    """Récupère les paramètres généraux."""
    return get_config("settings")


def get_fingerprint_data() -> Dict[str, Any]:
    """Récupère les données de fingerprint."""
    return get_config("fingerprint_data")


# === Fonctions utilitaires pour accès rapide ===

def get_message(category: str, key: str, default: str = "", **kwargs) -> str:
    """
    Récupère un message formaté.
    
    Args:
        category: Catégorie du message (ex: "errors", "success")
        key: Clé du message
        default: Valeur par défaut si non trouvé
        **kwargs: Variables pour le formatage
        
    Returns:
        Message formaté
    """
    messages = get_messages()
    msg = messages.get(category, {}).get(key, default)
    if kwargs and msg:
        try:
            return msg.format(**kwargs)
        except KeyError:
            return msg
    return msg


def get_engine_value(section: str, key: str, default: Any = None) -> Any:
    """Récupère une valeur du moteur par section et clé."""
    engine = get_engine_defaults()
    return engine.get(section, {}).get(key, default)


def get_ui_value(section: str, key: str = None, default: Any = None) -> Any:
    """Récupère une valeur UI par section et clé optionnelle."""
    ui = get_ui_config()
    section_data = ui.get(section, {})
    if key is None:
        return section_data if section_data else default
    return section_data.get(key, default)


def get_setting(section: str, key: str = None, default: Any = None) -> Any:
    """Récupère un paramètre par section et clé optionnelle."""
    settings = get_settings()
    section_data = settings.get(section, {})
    if key is None:
        return section_data if section_data else default
    return section_data.get(key, default)


def get_identity_value(section: str, key: str = None, default: Any = None) -> Any:
    """Récupère une valeur d'identité par section et clé optionnelle."""
    identity = get_identity_defaults()
    section_data = identity.get(section, {})
    if key is None:
        return section_data if section_data else default
    return section_data.get(key, default)


def get_pickup_value(section: str, key: str = None, default: Any = None) -> Any:
    """Récupère une valeur de point relais par section et clé optionnelle."""
    pickup = get_pickup_config()
    section_data = pickup.get(section, {})
    if key is None:
        return section_data if section_data else default
    return section_data.get(key, default)


# === Couleurs ANSI ===

class Colors:
    """Couleurs ANSI chargées depuis la configuration."""
    _colors = None
    
    @classmethod
    def _load(cls):
        if cls._colors is None:
            cls._colors = get_ui_value("colors", default={})
    
    @classmethod
    def get(cls, color_name: str) -> str:
        cls._load()
        return cls._colors.get(color_name, "")
    
    @property
    def RED(self) -> str:
        return self.get("RED")
    
    @property
    def GREEN(self) -> str:
        return self.get("GREEN")
    
    @property
    def YELLOW(self) -> str:
        return self.get("YELLOW")
    
    @property
    def CYAN(self) -> str:
        return self.get("CYAN")
    
    @property
    def MAGENTA(self) -> str:
        return self.get("MAGENTA")
    
    @property
    def BLUE(self) -> str:
        return self.get("BLUE")
    
    @property
    def WHITE(self) -> str:
        return self.get("WHITE")
    
    @property
    def RESET(self) -> str:
        return self.get("RESET")
    
    @property
    def BOLD(self) -> str:
        return self.get("BOLD")


# Instance globale des couleurs
COLORS = Colors()


# === Symboles UI ===

def get_symbol(name: str, default: str = "") -> str:
    """Récupère un symbole UI par son nom."""
    return get_ui_value("symbols", name, default)


# === Labels ===

def get_label(category: str, key: str, default: str = "") -> str:
    """Récupère un label par catégorie et clé."""
    return get_ui_value("labels", default={}).get(category, {}).get(key, default)


def get_entity_label(entity_type: str) -> str:
    """Récupère le label d'un type d'entité."""
    labels = get_ui_value("labels", default={}).get("entity_types", {})
    return labels.get(entity_type, labels.get("perso", "Perso"))


def get_device_label(device_type: str) -> str:
    """Récupère le label d'un type d'appareil."""
    labels = get_ui_value("labels", default={}).get("device_types", {})
    return labels.get(device_type, labels.get("desktop", "PC"))


def get_delivery_label(delivery_type: str) -> str:
    """Récupère le label d'un type de livraison."""
    labels = get_ui_value("labels", default={}).get("delivery_types", {})
    return labels.get(delivery_type, delivery_type)


# === Gestion du cache ===

def cache_stats() -> Dict[str, Any]:
    """
    Retourne les statistiques du cache de configuration.
    
    Returns:
        Dictionnaire avec hits, misses, hit_rate, etc.
    """
    return _config_cache.stats()


def cache_clear() -> int:
    """
    Vide le cache de configuration (brut + validé).
    
    Returns:
        Nombre d'entrées supprimées
    """
    invalidate_validated_cache()  # Clear validated cache too
    return _config_cache.clear()


def cache_invalidate(config_name: str) -> bool:
    """
    Invalide une configuration spécifique du cache (brut + validé).
    
    Args:
        config_name: Nom de la configuration à invalider
        
    Returns:
        True si l'entrée existait
    """
    invalidate_validated_cache(config_name)  # Invalidate validated too
    return _config_cache.invalidate(config_name)


def cache_info(config_name: str) -> Optional[Dict[str, Any]]:
    """
    Retourne les infos détaillées d'une entrée du cache.
    
    Args:
        config_name: Nom de la configuration
        
    Returns:
        Dictionnaire avec métadonnées ou None
    """
    return _config_cache.info(config_name)


def cache_cleanup() -> int:
    """
    Nettoie les entrées expirées ou invalides.
    
    Returns:
        Nombre d'entrées supprimées
    """
    return _config_cache.cleanup()


# === Préchargement au démarrage ===

def preload_all_configs():
    """Précharge toutes les configurations en mémoire."""
    configs = [
        "messages",
        "engine_defaults", 
        "pickup_point_config",
        "identity_defaults",
        "ui_config",
        "settings",
        "fingerprint_data"
    ]
    for config_name in configs:
        get_config(config_name)


# Précharger au premier import
preload_all_configs()
