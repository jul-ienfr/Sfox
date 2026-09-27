"""
Core module - Fonctionnalités de base partagées.

Ce package exporte:
- Les exceptions personnalisées depuis .exceptions
- Les fonctions utilitaires de base depuis core.py (Colors, etc.)
"""

# Import des exceptions personnalisées
from .exceptions import (
    CheckoutError,
    InjectionError,
    SelectorNotFound,
    ElementNotVisible,
    ElementNotInteractable,
    TimeoutError,
    IframeNotFoundError,
    DropdownError,
    ConfigurationError,
    InvalidConfigError,
    MissingConfigError,
    NetworkError,
    PageLoadError,
    NavigationError,
    CaptchaError,
    CaptchaSolverError,
    CaptchaNotFoundError,
    is_retriable_error,
    get_error_category,
    ErrorCodes,
)

# Import du pattern Result<T, E>
from .result import (
    Result,
    Ok,
    Err,
    wrap_exception,
    collect_results,
    partition_results,
)

# Import du cache intelligent
from .cache import (
    SmartCache,
    CacheEntry,
    CacheStats,
    get_global_cache,
    cache_stats,
    cached,
)

# Import des schémas Pydantic pour validation
from .schemas import (
    UIConfigSchema,
    ColorsSchema,
    DisplaySchema,
    ProfileFormatsSchema,
    SymbolsSchema,
    LabelsSchema,
    MessagesSchema,
    MenusSchema,
    EditProfileFieldSchema,
    validate_ui_config,
    get_default_ui_config,
    config_to_dict,
)

# Import des fonctions utilitaires depuis core.py pour compatibilité
# Import dynamique pour éviter les imports circulaires
import sys
from pathlib import Path
_core_py_path = Path(__file__).parent.parent / "core.py"
if _core_py_path.exists():
    # Charger core.py comme module séparément
    import importlib.util
    spec = importlib.util.spec_from_file_location("core_py", str(_core_py_path))
    if spec and spec.loader:
        core_py = importlib.util.module_from_spec(spec)
        sys.modules["core_py"] = core_py
        spec.loader.exec_module(core_py)
        
        # Exporter les symboles importants
        Colors = core_py.Colors
        PROFILES_DIR = core_py.PROFILES_DIR
        BASE_DIR = core_py.BASE_DIR
        DATA_DIR = core_py.DATA_DIR
        SITE_CONFIGS_DIR = core_py.SITE_CONFIGS_DIR
        UI_CONFIG_FILE = core_py.UI_CONFIG_FILE
        print_header = core_py.print_header
        print_separator = core_py.print_separator
        resize_console = core_py.resize_console
        display_profiles = core_py.display_profiles
        get_ui_width = core_py.get_ui_width
        get_label = core_py.get_label
        get_entity_label = core_py.get_entity_label
        get_device_label = core_py.get_device_label
        _i18n = core_py._i18n
        UI_WIDTH = core_py.UI_WIDTH
        list_profiles_for_display = core_py.list_profiles_for_display
        load_country_codes = core_py.load_country_codes
        get_country_map_raw = core_py.get_country_map_raw
        get_timezone_for_profile = core_py.get_timezone_for_profile
        list_profile_names = core_py.list_profile_names
else:
    # Fallback si core.py n'existe plus (migration complète vers package)
    Colors = type("Colors", (), {"RESET": "", "RED": "", "GREEN": "", "YELLOW": "", "CYAN": "", "MAGENTA": "", "WHITE": "", "BOLD": ""})()
    PROFILES_DIR = Path("profiles")
    BASE_DIR = Path(".")
    DATA_DIR = Path("data")
    SITE_CONFIGS_DIR = Path("site_configs")
    UI_CONFIG_FILE = Path("data/ui_config.json")
    def print_header(*args, **kwargs):
        return None

    def print_separator(*args, **kwargs):
        return None

    def resize_console(*args, **kwargs):
        return False

    def display_profiles(*args, **kwargs):
        return None

    def get_ui_width():
        return 78

    def get_label(*args, **kwargs):
        return ""

    def get_entity_label(x):
        return "Perso"

    def get_device_label(x):
        return "PC"

    def _i18n(k, d):
        return d

    UI_WIDTH = 78

    def list_profiles_for_display():
        return []

    def load_country_codes():
        return {}

    def get_country_map_raw():
        return {}

    def get_timezone_for_profile(ident):
        return "Europe/Paris"

    def list_profile_names():
        return []

__all__ = [
    # Cache intelligent
    "SmartCache",
    "CacheEntry",
    "CacheStats",
    "get_global_cache",
    "cache_stats",
    "cached",
    
    # Pattern Result<T, E>
    "Result",
    "Ok",
    "Err",
    "wrap_exception",
    "collect_results",
    "partition_results",
    
    # Exceptions de base
    "CheckoutError",
    "InjectionError",
    "ConfigurationError",
    "NetworkError",
    "CaptchaError",
    
    # Exceptions spécifiques
    "SelectorNotFound",
    "ElementNotVisible",
    "ElementNotInteractable",
    "TimeoutError",
    "IframeNotFoundError",
    "DropdownError",
    "InvalidConfigError",
    "MissingConfigError",
    "PageLoadError",
    "NavigationError",
    "CaptchaSolverError",
    "CaptchaNotFoundError",
    
    # Utilitaires
    "is_retriable_error",
    "get_error_category",
    "ErrorCodes",
    
    # Schémas Pydantic
    "UIConfigSchema",
    "ColorsSchema",
    "DisplaySchema",
    "ProfileFormatsSchema",
    "SymbolsSchema",
    "LabelsSchema",
    "MessagesSchema",
    "MenusSchema",
    "EditProfileFieldSchema",
    "validate_ui_config",
    "get_default_ui_config",
    "config_to_dict",
    
    # Imports depuis core.py pour compatibilité
    "Colors",
    "PROFILES_DIR",
    "BASE_DIR",
    "DATA_DIR",
    "SITE_CONFIGS_DIR",
    "UI_CONFIG_FILE",
    "print_header",
    "print_separator",
    "resize_console",
    "display_profiles",
    "get_ui_width",
    "get_label",
    "get_entity_label",
    "get_device_label",
    "_i18n",
    "UI_WIDTH",
    "list_profiles_for_display",
    "load_country_codes",
    "get_country_map_raw",
    "get_timezone_for_profile",
    "list_profile_names",
]
