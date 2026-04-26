"""
Addons Common - Utilitaires partagés pour tous les add-ons.

Ce module centralise les fonctions communes utilisées par les add-ons:
- Gestion des chemins (addon_dir, base_dir, data_dir)
- Chargement/sauvegarde de configuration JSON
- Setup de logger standardisé
- Import optionnel de Flask
"""

import json
import logging
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple, TypeVar

__version__ = "1.0.0"

T = TypeVar('T')


def get_addon_paths(addon_file: str) -> Dict[str, Path]:
    """
    Retourne les chemins standards d'un add-on.
    
    Args:
        addon_file: __file__ de l'add-on appelant
        
    Returns:
        Dict avec les clés:
        - addon_dir: Répertoire de l'add-on
        - base_dir: Répertoire racine du projet
        - data_dir: Répertoire data/
        - addons_dir: Répertoire addons/
        
    Example:
        >>> paths = get_addon_paths(__file__)
        >>> config_path = paths['data_dir'] / 'addon_myname_config.json'
    """
    addon_dir = Path(addon_file).resolve().parent
    addons_dir = addon_dir.parent
    base_dir = addons_dir.parent
    data_dir = base_dir / "data"
    
    return {
        "addon_dir": addon_dir,
        "addons_dir": addons_dir,
        "base_dir": base_dir,
        "data_dir": data_dir,
    }


def get_config_path(addon_file: str, addon_name: str) -> Path:
    """
    Retourne le chemin standard du fichier de config d'un add-on.
    
    Args:
        addon_file: __file__ de l'add-on
        addon_name: Nom de l'add-on (ex: "notifications", "proxy")
        
    Returns:
        Path vers data/addon_{name}_config.json
    """
    paths = get_addon_paths(addon_file)
    # Normaliser le nom (remplacer - par _)
    normalized_name = addon_name.replace("-", "_")
    return paths["data_dir"] / f"addon_{normalized_name}_config.json"


def load_config(
    path: Path,
    default: Optional[Dict[str, Any]] = None,
    logger: Optional[logging.Logger] = None
) -> Dict[str, Any]:
    """
    Charge une configuration JSON avec gestion d'erreurs.
    
    Args:
        path: Chemin du fichier JSON
        default: Configuration par défaut si le fichier n'existe pas ou erreur
        logger: Logger optionnel pour les warnings
        
    Returns:
        Configuration chargée fusionnée avec les defaults
        
    Example:
        >>> config = load_config(Path("data/config.json"), {"enabled": True})
    """
    result = (default or {}).copy()
    
    if not path.exists():
        return result
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
            if isinstance(loaded, dict):
                result.update(loaded)
            else:
                # Si le fichier contient autre chose qu'un dict, on le retourne tel quel
                return loaded
    except json.JSONDecodeError as e:
        if logger:
            logger.warning(f"Erreur JSON dans {path}: {e}")
    except Exception as e:
        if logger:
            logger.warning(f"Erreur chargement {path}: {e}")
    
    return result


def save_config(
    path: Path,
    config: Dict[str, Any],
    logger: Optional[logging.Logger] = None,
    indent: int = 2,
    ensure_ascii: bool = False
) -> bool:
    """
    Sauvegarde une configuration JSON avec création des répertoires parents.
    
    Args:
        path: Chemin du fichier JSON
        config: Configuration à sauvegarder
        logger: Logger optionnel pour les erreurs
        indent: Indentation JSON (défaut: 2)
        ensure_ascii: Si False, garde les caractères Unicode (défaut: False)
        
    Returns:
        True si succès, False sinon
        
    Example:
        >>> save_config(Path("data/config.json"), {"enabled": True})
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=indent, ensure_ascii=ensure_ascii)
        return True
    except Exception as e:
        if logger:
            logger.error(f"Erreur sauvegarde {path}: {e}")
        return False


def load_json_file(
    path: Path,
    default: Optional[T] = None,
    logger: Optional[logging.Logger] = None
) -> T:
    """
    Charge un fichier JSON générique (pas forcément un dict de config).
    
    Args:
        path: Chemin du fichier
        default: Valeur par défaut si erreur ou fichier inexistant
        logger: Logger optionnel
        
    Returns:
        Contenu du fichier JSON ou default
    """
    if not path.exists():
        return default
    
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        if logger:
            logger.warning(f"Erreur chargement JSON {path}: {e}")
        return default


def save_json_file(
    path: Path,
    data: Any,
    logger: Optional[logging.Logger] = None,
    indent: int = 2
) -> bool:
    """
    Sauvegarde des données dans un fichier JSON (atomic write via temp file + rename).

    Args:
        path: Chemin du fichier
        data: Données à sauvegarder (list, dict, etc.)
        logger: Logger optionnel
        indent: Indentation (défaut: 2)

    Returns:
        True si succès
    """
    import tempfile
    tmp_name = None
    try:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode='w', dir=path.parent, delete=False,
            suffix='.tmp', encoding='utf-8'
        ) as f:
            json.dump(data, f, indent=indent, ensure_ascii=False)
            tmp_name = f.name
        Path(tmp_name).replace(path)
        return True
    except Exception as e:
        if logger:
            logger.error(f"Erreur sauvegarde JSON {path}: {e}")
        # Clean up temp file on failure
        if tmp_name:
            try:
                Path(tmp_name).unlink(missing_ok=True)
            except Exception:
                pass
        return False


def setup_logger(
    name: str,
    level: int = logging.INFO,
    format_string: Optional[str] = None
) -> logging.Logger:
    """
    Configure et retourne un logger standardisé pour un add-on.
    
    Args:
        name: Nom du logger (ex: "addon-proxy", "addon-notifications")
        level: Niveau de log (défaut: INFO)
        format_string: Format personnalisé (optionnel)
        
    Returns:
        Logger configuré
        
    Example:
        >>> logger = setup_logger("addon-proxy")
        >>> logger.info("Proxy loaded")
    """
    logger = logging.getLogger(name)
    
    # Ne configurer que si pas déjà fait
    if not logger.handlers:
        logger.setLevel(level)
        
        handler = logging.StreamHandler()
        handler.setLevel(level)
        
        if format_string:
            formatter = logging.Formatter(format_string)
        else:
            formatter = logging.Formatter(
                f"[%(asctime)s] [{name}] %(levelname)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S"
            )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    
    return logger


class ConfigManager:
    """
    Gestionnaire de configuration pour add-on.
    
    Encapsule le chargement, la modification et la sauvegarde
    d'une configuration avec des valeurs par défaut.
    
    Example:
        >>> config_mgr = ConfigManager(
        ...     config_path=Path("data/addon_myname_config.json"),
        ...     defaults={"enabled": True, "interval": 30}
        ... )
        >>> config_mgr.get("enabled")  # True
        >>> config_mgr.set("interval", 60)
        >>> config_mgr.save()
    """
    
    def __init__(
        self,
        config_path: Path,
        defaults: Optional[Dict[str, Any]] = None,
        auto_load: bool = True,
        logger: Optional[logging.Logger] = None
    ):
        """
        Args:
            config_path: Chemin du fichier de configuration
            defaults: Valeurs par défaut
            auto_load: Charger automatiquement au démarrage
            logger: Logger pour les messages
        """
        self.path = config_path
        self.defaults = defaults or {}
        self.logger = logger
        self._config: Dict[str, Any] = self.defaults.copy()
        
        if auto_load:
            self.load()
    
    def load(self) -> Dict[str, Any]:
        """Charge la configuration depuis le fichier."""
        self._config = load_config(self.path, self.defaults, self.logger)
        return self._config
    
    def save(self) -> bool:
        """Sauvegarde la configuration dans le fichier."""
        return save_config(self.path, self._config, self.logger)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de configuration."""
        return self._config.get(key, default)
    
    def set(self, key: str, value: Any) -> None:
        """Définit une valeur de configuration."""
        self._config[key] = value
    
    def update(self, updates: Dict[str, Any]) -> None:
        """Met à jour plusieurs valeurs."""
        self._config.update(updates)
    
    def reset(self) -> None:
        """Réinitialise aux valeurs par défaut."""
        self._config = self.defaults.copy()
    
    @property
    def config(self) -> Dict[str, Any]:
        """Accès direct à la config (lecture seule recommandée)."""
        return self._config
    
    def __getitem__(self, key: str) -> Any:
        return self._config[key]
    
    def __setitem__(self, key: str, value: Any) -> None:
        self._config[key] = value
    
    def __contains__(self, key: str) -> bool:
        return key in self._config


class BaseAddon:
    """
    Classe de base pour les add-ons.
    
    Fournit les utilitaires communs: paths, config, logger.
    
    Example:
        >>> class MyAddon(BaseAddon):
        ...     def __init__(self):
        ...         super().__init__(__file__, "my-addon", "1.0.0")
        ...         self.config = self.load_config({"enabled": True})
    """
    
    def __init__(
        self,
        addon_file: str,
        name: str,
        version: str = "1.0.0",
        default_config: Optional[Dict[str, Any]] = None
    ):
        """
        Args:
            addon_file: __file__ du module de l'add-on
            name: Nom de l'add-on (ex: "my-addon")
            version: Version de l'add-on
            default_config: Configuration par défaut
        """
        self.name = name
        self.version = version
        self.paths = get_addon_paths(addon_file)
        self.config_path = get_config_path(addon_file, name)
        self.logger = setup_logger(f"addon-{name}")
        self._default_config = default_config or {}
        self._config: Dict[str, Any] = {}
    
    @property
    def addon_dir(self) -> Path:
        return self.paths["addon_dir"]
    
    @property
    def base_dir(self) -> Path:
        return self.paths["base_dir"]
    
    @property
    def data_dir(self) -> Path:
        return self.paths["data_dir"]
    
    def load_config(self, defaults: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Charge la configuration de l'add-on."""
        merged_defaults = {**self._default_config, **(defaults or {})}
        self._config = load_config(self.config_path, merged_defaults, self.logger)
        return self._config
    
    def save_config(self) -> bool:
        """Sauvegarde la configuration de l'add-on."""
        return save_config(self.config_path, self._config, self.logger)
    
    @property
    def config(self) -> Dict[str, Any]:
        return self._config
    
    def register(self, register_hook: Callable) -> None:
        """
        Méthode à surcharger pour enregistrer les hooks.
        
        Args:
            register_hook: Fonction pour enregistrer un hook
        """
        self.logger.info(f"{self.name} v{self.version} registered")
    
    def info(self) -> Dict[str, Any]:
        """Retourne les informations de l'add-on."""
        return {
            "name": self.name,
            "version": self.version,
            "config_path": str(self.config_path),
        }
