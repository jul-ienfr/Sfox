"""
Chargeur centralisé des configurations JSON.
Charge les fichiers de configuration une seule fois au démarrage et les met en cache.
"""

import json
from pathlib import Path
from typing import Dict, Any, Optional

# Chemins de base
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"

# Cache des configurations chargées
_config_cache: Dict[str, Any] = {}


def _load_json_file(file_path: Path, default: Any = None) -> Any:
    """Charge un fichier JSON avec gestion d'erreur."""
    try:
        if file_path.exists():
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"[WARN] Impossible de charger {file_path.name}: {e}")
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
    if config_name not in _config_cache or reload:
        file_path = DATA_DIR / f"{config_name}.json"
        _config_cache[config_name] = _load_json_file(file_path, {})
    return _config_cache[config_name]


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
