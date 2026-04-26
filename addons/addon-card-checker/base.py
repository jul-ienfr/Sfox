"""
Card Checker Base Module
========================
Classes et utilitaires de base partagés entre tous les modules card-checker.

Ce module fournit:
- BaseCardCheckerAddon: Classe de base pour les sous-addons
- BaseManager: Gestionnaire avec thread-safety et persistence
- DataclassMixin: Méthodes to_dict/from_dict pour dataclasses
- Utilitaires communs (paths, config, logging)
"""

import json
import logging
import threading
from dataclasses import dataclass, asdict, fields
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Type, TypeVar

# Import Integrity Manager for data protection (Point 6)
try:
    from .integrity_manager import IntegrityManager, IntegrityError
    INTEGRITY_AVAILABLE = True
except ImportError:
    INTEGRITY_AVAILABLE = False
    IntegrityManager = None
    IntegrityError = Exception

# Paths communs
ADDON_DIR = Path(__file__).parent
ADDONS_DIR = ADDON_DIR.parent
BASE_DIR = ADDONS_DIR.parent
DATA_DIR = BASE_DIR / "data"

T = TypeVar('T')


def get_logger(name: str) -> logging.Logger:
    """
    Retourne un logger standardisé pour les modules card-checker.
    
    Args:
        name: Nom du module (sera préfixé par 'addon-card-checker-')
        
    Returns:
        Logger configuré
    """
    full_name = f"addon-card-checker-{name}" if not name.startswith("addon-") else name
    return logging.getLogger(full_name)


def get_data_path(filename: str) -> Path:
    """
    Retourne le chemin vers un fichier dans le répertoire data/.
    
    Args:
        filename: Nom du fichier
        
    Returns:
        Path complet vers le fichier
    """
    return DATA_DIR / filename


def load_json(path: Path, default: Any = None) -> Any:
    """
    Charge un fichier JSON avec gestion d'erreurs.
    
    Args:
        path: Chemin du fichier
        default: Valeur par défaut si erreur
        
    Returns:
        Contenu du fichier ou default
    """
    if not path.exists():
        return default if default is not None else {}
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default if default is not None else {}


def save_json(path: Path, data: Any, indent: int = 2) -> bool:
    """
    Sauvegarde des données en JSON avec création du répertoire parent.
    
    Args:
        path: Chemin du fichier
        data: Données à sauvegarder
        indent: Indentation
        
    Returns:
        True si succès
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
        return True
    except Exception:
        return False


class DataclassMixin:
    """
    Mixin pour ajouter to_dict() et from_dict() aux dataclasses.
    
    Usage:
        @dataclass
        class MyData(DataclassMixin):
            name: str
            value: int
        
        data = MyData(name="test", value=42)
        d = data.to_dict()
        data2 = MyData.from_dict(d)
    """
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit la dataclass en dictionnaire."""
        return asdict(self)
    
    @classmethod
    def from_dict(cls: Type[T], data: Dict[str, Any]) -> T:
        """
        Crée une instance depuis un dictionnaire.
        
        Ignore les clés qui ne sont pas des champs de la dataclass.
        """
        field_names = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in data.items() if k in field_names}
        return cls(**filtered)


class BaseManager:
    """
    Classe de base pour les gestionnaires avec thread-safety et persistence.
    
    Fournit:
    - Chargement/sauvegarde automatique
    - Lock pour thread-safety
    - Gestion des données en mémoire
    
    Usage:
        class MyManager(BaseManager):
            def __init__(self, data_dir):
                super().__init__(data_dir, "my_data.json", {"items": []})
            
            def add_item(self, item):
                with self._lock:
                    self._data["items"].append(item)
                    self._save()
    """
    
    def __init__(
        self,
        data_dir: Path,
        filename: str,
        default_data: Optional[Dict[str, Any]] = None,
        auto_load: bool = True,
        logger: Optional[logging.Logger] = None,
        enable_integrity: bool = True  # ✅ NOUVEAU: Active la validation d'intégrité
    ):
        """
        Args:
            data_dir: Répertoire des données
            filename: Nom du fichier de données
            default_data: Données par défaut
            auto_load: Charger automatiquement au démarrage
            logger: Logger optionnel
            enable_integrity: Active la validation d'intégrité (HMAC-SHA256)
        """
        self._data_dir = Path(data_dir)
        self._data_path = self._data_dir / filename
        self._default_data = default_data or {}
        self._data: Dict[str, Any] = self._default_data.copy()
        self._lock = threading.RLock()
        self._logger = logger or logging.getLogger(__name__)
        self._dirty = False

        # ✅ NOUVEAU: Integrity Manager (Point 6)
        if enable_integrity and INTEGRITY_AVAILABLE:
            self._integrity = IntegrityManager(self._data_dir)
            self._logger.debug(f"Integrity protection enabled for {filename}")
        else:
            self._integrity = None
            if enable_integrity and not INTEGRITY_AVAILABLE:
                self._logger.warning("Integrity manager not available, running without protection")

        if auto_load:
            self._load()
    
    def _load(self) -> bool:
        """Charge les données depuis le fichier avec vérification d'intégrité."""
        with self._lock:
            # ✅ MODIFICATION: Utiliser integrity si disponible
            if self._integrity:
                loaded, is_valid, error = self._integrity.load_with_integrity(self._data_path)

                if not is_valid and loaded is not None:
                    # Données chargées mais intégrité compromise
                    self._logger.error(f"❌ INTEGRITY CHECK FAILED: {error}")
                    self._logger.warning(f"File: {self._data_path.name}")

                    # Option 1: Refuser de charger (sécurité maximale)
                    # raise IntegrityError(f"Data integrity compromised: {error}")

                    # Option 2: Charger avec warning (mode permissif)
                    self._logger.warning("⚠️  Loading data despite integrity failure (permissive mode)")
                    self._data = {**self._default_data, **loaded} if isinstance(loaded, dict) else loaded
                    self._dirty = True  # Marquer dirty pour re-signature
                    return False
                elif loaded is None:
                    # Fichier n'existe pas ou erreur de lecture
                    self._logger.debug(f"No existing data file, using defaults")
                    self._data = self._default_data.copy()
                    self._dirty = False
                    return True
                else:
                    # Intégrité OK
                    self._logger.debug(f"✅ Integrity verified for {self._data_path.name}")
                    self._data = {**self._default_data, **loaded} if isinstance(loaded, dict) else loaded
                    self._dirty = False
                    return True
            else:
                # Mode legacy sans intégrité
                loaded = load_json(self._data_path, self._default_data)
                if isinstance(loaded, dict):
                    self._data = {**self._default_data, **loaded}
                else:
                    self._data = loaded
                self._dirty = False
                return True
    
    def _save(self) -> bool:
        """Sauvegarde les données dans le fichier avec signature d'intégrité."""
        with self._lock:
            # ✅ MODIFICATION: Utiliser integrity si disponible
            if self._integrity:
                result = self._integrity.save_with_integrity(self._data_path, self._data)
                if result:
                    self._logger.debug(f"✅ Saved with integrity: {self._data_path.name}")
            else:
                result = save_json(self._data_path, self._data)

            if result:
                self._dirty = False
            return result
    
    def reload(self) -> bool:
        """Recharge les données depuis le fichier."""
        return self._load()
    
    def save(self) -> bool:
        """Sauvegarde manuelle."""
        return self._save()
    
    @property
    def data(self) -> Dict[str, Any]:
        """Accès aux données (lecture)."""
        return self._data
    
    @property
    def is_dirty(self) -> bool:
        """Indique si des modifications non sauvegardées existent."""
        return self._dirty
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur."""
        return self._data.get(key, default)
    
    def set(self, key: str, value: Any, auto_save: bool = True) -> None:
        """Définit une valeur."""
        with self._lock:
            self._data[key] = value
            self._dirty = True
            if auto_save:
                self._save()
    
    def update(self, updates: Dict[str, Any], auto_save: bool = True) -> None:
        """Met à jour plusieurs valeurs."""
        with self._lock:
            self._data.update(updates)
            self._dirty = True
            if auto_save:
                self._save()


class BaseCardCheckerAddon:
    """
    Classe de base pour les sous-addons card-checker.
    
    Fournit les utilitaires communs:
    - Gestion des paths
    - Configuration
    - Logger standardisé
    - Méthode register()
    
    Usage:
        class MyAddon(BaseCardCheckerAddon):
            def __init__(self):
                super().__init__("balance", "1.0.0")
                self._init_managers()
            
            def _init_managers(self):
                self.manager = BalanceManager(self.data_dir)
    """
    
    def __init__(
        self,
        name: str,
        version: str = "1.0.0",
        default_config: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            name: Nom du sous-addon (ex: "balance", "3ds", "cooldown")
            version: Version du module
            default_config: Configuration par défaut
        """
        self.name = name
        self.version = version
        self.full_name = f"addon-card-checker-{name}"
        
        # Paths
        self.addon_dir = ADDONS_DIR / f"addon-card-checker-{name}"
        self.data_dir = DATA_DIR
        self.config_path = DATA_DIR / f"addon_card_checker_{name.replace('-', '_')}_config.json"
        
        # Logger
        self.logger = get_logger(name)
        
        # Config
        self._default_config = default_config or {}
        self._config: Dict[str, Any] = {}
        self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Charge la configuration."""
        loaded = load_json(self.config_path, {})
        self._config = {**self._default_config, **loaded}
        return self._config
    
    def _save_config(self) -> bool:
        """Sauvegarde la configuration."""
        return save_json(self.config_path, self._config)
    
    @property
    def config(self) -> Dict[str, Any]:
        """Accès à la configuration."""
        return self._config
    
    def get_config(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de config."""
        return self._config.get(key, default)
    
    def set_config(self, key: str, value: Any, auto_save: bool = True) -> None:
        """Définit une valeur de config."""
        self._config[key] = value
        if auto_save:
            self._save_config()
    
    def register(self, app=None, socketio=None) -> Dict[str, Any]:
        """
        Enregistre l'addon.
        
        Args:
            app: Application Flask (optionnel)
            socketio: SocketIO instance (optionnel)
            
        Returns:
            Dict avec informations d'enregistrement
        """
        self.logger.info(f"{self.full_name} v{self.version} registered")
        
        return {
            "name": self.full_name,
            "version": self.version,
            "status": "active"
        }
    
    def info(self) -> Dict[str, Any]:
        """Retourne les informations du module."""
        return {
            "name": self.full_name,
            "version": self.version,
            "config_path": str(self.config_path),
            "config": self._config
        }


class ConfigManager(BaseManager):
    """
    Gestionnaire de configuration spécialisé pour card-checker.
    
    Supporte les presets et la validation.
    """
    
    def __init__(
        self,
        data_dir: Path,
        module_name: str,
        default_config: Optional[Dict[str, Any]] = None,
        presets: Optional[Dict[str, Dict[str, Any]]] = None
    ):
        """
        Args:
            data_dir: Répertoire des données
            module_name: Nom du module (pour le nom du fichier)
            default_config: Configuration par défaut
            presets: Presets de configuration nommés
        """
        filename = f"addon_card_checker_{module_name.replace('-', '_')}_config.json"
        super().__init__(data_dir, filename, default_config)
        
        self._presets = presets or {}
        self._current_preset = self._data.get("_current_preset", "default")
    
    @property
    def current_preset(self) -> str:
        """Nom du preset actuel."""
        return self._current_preset
    
    def apply_preset(self, preset_name: str, auto_save: bool = True) -> bool:
        """
        Applique un preset de configuration.
        
        Args:
            preset_name: Nom du preset
            auto_save: Sauvegarder après application
            
        Returns:
            True si succès
        """
        if preset_name not in self._presets:
            return False
        
        with self._lock:
            preset = self._presets[preset_name]
            self._data.update(preset)
            self._data["_current_preset"] = preset_name
            self._current_preset = preset_name
            self._dirty = True
            
            if auto_save:
                self._save()
        
        return True
    
    def list_presets(self) -> List[str]:
        """Liste les presets disponibles."""
        return list(self._presets.keys())
    
    def add_preset(self, name: str, config: Dict[str, Any]) -> None:
        """Ajoute un preset custom."""
        self._presets[name] = config


# Export
__all__ = [
    # Paths
    'ADDON_DIR',
    'ADDONS_DIR',
    'BASE_DIR',
    'DATA_DIR',
    # Functions
    'get_logger',
    'get_data_path',
    'load_json',
    'save_json',
    # Classes
    'DataclassMixin',
    'BaseManager',
    'BaseCardCheckerAddon',
    'ConfigManager',
    # Integrity (Point 6)
    'IntegrityManager',
    'IntegrityError',
    'INTEGRITY_AVAILABLE',
]
