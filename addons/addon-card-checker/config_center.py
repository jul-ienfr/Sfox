"""
Configuration Center
====================

Interface centralisée pour configurer TOUTES les fonctionnalités.

10 catégories consolidées:
- Général, Tests (Essentiel)
- Stealth & Anti-détection, Profils (Anti-détection)
- Paiement (Paiement)
- Monitoring & Données (Monitoring)
- Système, IA/ML, Avancé (Système)
- Presets (Minimal, Standard, Aggressive, Stealth, Debug)
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.config_center")


class ConfigPreset(Enum):
    """Presets de configuration prédéfinis."""
    MINIMAL = "minimal"
    STANDARD = "standard"
    AGGRESSIVE = "aggressive"
    STEALTH = "stealth"
    DEBUG = "debug"
    CUSTOM = "custom"


@dataclass
class ConfigCategory:
    """Catégorie de configuration."""
    name: str
    description: str
    icon: str
    settings: List[Dict[str, Any]]
    enabled: bool = True
    group: str = "essential"


# Super-groupes pour organiser les catégories dans la sidebar
SUPER_GROUPS = {
    "essential": {"name": "Essentiel", "icon": "⚙️", "order": 0},
    "antidetection": {"name": "Anti-Détection", "icon": "🥷", "order": 1},
    "payment": {"name": "Paiement", "icon": "💳", "order": 2},
    "monitoring": {"name": "Monitoring & Données", "icon": "📊", "order": 3},
    "system": {"name": "Système", "icon": "🔧", "order": 4},
}


@dataclass
class ConfigSetting:
    """Définition d'un paramètre de configuration."""
    key: str
    label: str
    type: str  # "boolean", "number", "string", "select", "slider", "text"
    default: Any
    description: str = ""
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    options: List[Dict[str, Any]] = field(default_factory=list)
    requires: Optional[str] = None  # Autre setting requis pour activer
    category: str = ""


# Helpers pour overridden_by
_OVERRIDE_BY_PROFILE = lambda reason: {
    "category": "profiles", "key": "auto_profile_enabled", "when": True, "reason": reason
}

# Définitions des paramètres par catégorie (10 catégories consolidées)
CONFIG_DEFINITIONS = {
    # ==================== ESSENTIEL ====================
    "general": ConfigCategory(
        name="Général",
        description="Paramètres généraux et options d'import/export",
        icon="⚙️",
        group="essential",
        settings=[
            # -- Général --
            {"key": "enabled", "label": "Activer l'addon", "type": "boolean", "default": True},
            {"key": "language", "label": "Langue", "type": "select", "default": "fr",
             "options": [{"value": "fr", "label": "Français"}, {"value": "en", "label": "English"}]},
            {"key": "timezone", "label": "Fuseau horaire", "type": "select", "default": "Europe/Paris",
             "options": [{"value": "Europe/Paris", "label": "Paris"}, {"value": "UTC", "label": "UTC"}]},
            {"key": "log_level", "label": "Niveau de log", "type": "select", "default": "INFO",
             "options": [{"value": "DEBUG", "label": "Debug"}, {"value": "INFO", "label": "Info"},
                        {"value": "WARNING", "label": "Warning"}, {"value": "ERROR", "label": "Error"}]},
            # -- Import / Export --
            {"key": "validate_on_import", "label": "Valider à l'import", "type": "boolean", "default": True},
            {"key": "skip_duplicates", "label": "Ignorer les doublons", "type": "boolean", "default": True},
            {"key": "skip_expired", "label": "Ignorer les expirées", "type": "boolean", "default": True},
            {"key": "default_separator", "label": "Séparateur TXT", "type": "string", "default": "|"},
            {"key": "export_format", "label": "Format export par défaut", "type": "select", "default": "csv",
             "options": [{"value": "csv", "label": "CSV"}, {"value": "json", "label": "JSON"}]},
        ]
    ),
    "testing": ConfigCategory(
        name="Tests",
        description="Options d'exécution des tests",
        icon="🧪",
        group="essential",
        settings=[
            {"key": "parallel_enabled", "label": "Mode parallèle", "type": "boolean", "default": True},
            {"key": "max_workers", "label": "Workers max", "type": "slider", "default": 3, "min_value": 1, "max_value": 10},
            {"key": "browser_type", "label": "Navigateur", "type": "select", "default": "camoufox",
             "description": "Navigateur utilisé pour les tests réels et preflight",
             "options": [{"value": "camoufox", "label": "Camoufox (anti-détection)"},
                        {"value": "chrome", "label": "Chrome (Playwright)"}]},
            {"key": "headless_mode", "label": "Affichage navigateur", "type": "select", "default": "true",
             "description": "Afficher ou masquer la fenêtre du navigateur pendant les tests",
             "options": [{"value": "false", "label": "Visible (fenêtre affichée)"},
                        {"value": "true", "label": "Invisible (headless)"},
                        {"value": "virtual", "label": "Virtual (Xvfb, Linux uniquement)"}]},
            {"key": "cooldown_between_tests_ms", "label": "Cooldown (ms)", "type": "number", "default": 1000},
            {"key": "timeout_per_test_ms", "label": "Timeout (ms)", "type": "number", "default": 60000},
            {"key": "retry_on_error", "label": "Retry sur erreur", "type": "boolean", "default": True},
            {"key": "max_retries", "label": "Max retries", "type": "slider", "default": 2, "min_value": 0, "max_value": 5},
            {"key": "save_results_realtime", "label": "Sauv. temps réel", "type": "boolean", "default": True},
        ]
    ),

    # ==================== ANTI-DÉTECTION ====================
    "stealth": ConfigCategory(
        name="Stealth & Anti-détection",
        description="Mode stealth, pre-warming et simulation comportementale",
        icon="🥷",
        group="antidetection",
        settings=[
            # -- Mode Stealth --
            {"key": "stealth_mode", "label": "Mode Stealth", "type": "boolean", "default": True},
            {"key": "stealth_level", "label": "Niveau stealth", "type": "select", "default": "medium",
             "options": [{"value": "low", "label": "Bas"}, {"value": "medium", "label": "Moyen"},
                        {"value": "high", "label": "Élevé"}, {"value": "paranoid", "label": "Paranoïaque"}]},
            {"key": "rotate_fingerprint", "label": "Rotation fingerprint", "type": "boolean", "default": True,
             "overridden_by": _OVERRIDE_BY_PROFILE("Le fingerprint est géré par le profil de chaque carte")},
            {"key": "fingerprint_rotation_interval", "label": "Intervalle rotation (tests)", "type": "slider",
             "default": 5, "min_value": 1, "max_value": 50,
             "overridden_by": _OVERRIDE_BY_PROFILE("Le fingerprint est fixe par carte quand les profils sont activés")},
            {"key": "use_proxy", "label": "Utiliser un proxy", "type": "boolean", "default": False},
            {"key": "proxy_type", "label": "Type de proxy", "type": "select", "default": "residential",
             "options": [{"value": "datacenter", "label": "Datacenter"}, {"value": "residential", "label": "Résidentiel"},
                        {"value": "mobile", "label": "Mobile"}, {"value": "rotating", "label": "Rotatif"}]},
            {"key": "rotate_proxy", "label": "Rotation proxy", "type": "boolean", "default": True},
            {"key": "human_typing", "label": "Frappe humaine", "type": "boolean", "default": True},
            {"key": "typing_delay_min", "label": "Délai frappe min (ms)", "type": "slider", "default": 50, "min_value": 10, "max_value": 200},
            {"key": "typing_delay_max", "label": "Délai frappe max (ms)", "type": "slider", "default": 150, "min_value": 50, "max_value": 500},
            {"key": "random_mouse_movements", "label": "Mouvements souris aléatoires", "type": "boolean", "default": True},
            {"key": "random_scroll", "label": "Scroll aléatoire", "type": "boolean", "default": False},
            {"key": "user_agent_rotation", "label": "Rotation User-Agent", "type": "boolean", "default": True,
             "overridden_by": _OVERRIDE_BY_PROFILE("Le User-Agent est fixé par le profil de chaque carte")},
            {"key": "timezone_spoof", "label": "Spoof Timezone", "type": "boolean", "default": True,
             "overridden_by": _OVERRIDE_BY_PROFILE("Le timezone est aligné sur le pays du profil de chaque carte")},
            {"key": "webgl_spoof", "label": "Spoof WebGL", "type": "boolean", "default": True,
             "overridden_by": _OVERRIDE_BY_PROFILE("Le WebGL est défini par le fingerprint du profil de chaque carte")},
            # -- Pre-warming --
            {"key": "prewarming_enabled", "label": "Activer pre-warming", "type": "boolean", "default": True},
            {"key": "prewarming_strategy", "label": "Stratégie pre-warming", "type": "select", "default": "normal",
             "options": [{"value": "minimal", "label": "Minimal"}, {"value": "normal", "label": "Normal"},
                        {"value": "thorough", "label": "Approfondi"}, {"value": "realistic", "label": "Réaliste"}]},
            {"key": "browse_duration_s", "label": "Durée navigation (s)", "type": "slider", "default": 30,
             "min_value": 5, "max_value": 120},
            {"key": "mouse_movements", "label": "Mouvements souris pre-warming", "type": "boolean", "default": True},
            {"key": "scroll_simulation", "label": "Simulation scroll", "type": "boolean", "default": True},
        ]
    ),
    "profiles": ConfigCategory(
        name="Profils",
        description="Profils automatiques par carte (identité + fingerprint) et génération",
        icon="🆔",
        group="antidetection",
        settings=[
            # -- Profil automatique --
            {"key": "auto_profile_enabled", "label": "Profil automatique par carte", "type": "boolean", "default": False,
             "description": "Génère automatiquement un profil unique (identité + fingerprint) pour chaque carte"},
            {"key": "profile_strategy", "label": "Stratégie de génération", "type": "select", "default": "auto",
             "description": "Méthode de génération des profils",
             "options": [{"value": "auto", "label": "Automatique (basé sur la carte)"},
                        {"value": "realistic", "label": "Réaliste (identité complète fake)"},
                        {"value": "from_cardholder", "label": "Basé sur le titulaire"},
                        {"value": "minimal", "label": "Minimal"}]},
            {"key": "profile_use_card_info", "label": "Utiliser les infos de la carte", "type": "boolean", "default": True,
             "description": "Récupère nom, prénom, adresse etc. de la carte si disponibles. Si désactivé ou données absentes, génère des informations fictives"},
            {"key": "profile_default_country", "label": "Pays par défaut", "type": "select", "default": "auto",
             "options": [{"value": "auto", "label": "Auto (basé sur le BIN)"},
                        {"value": "fr_FR", "label": "France"}, {"value": "en_US", "label": "USA"},
                        {"value": "en_GB", "label": "UK"}, {"value": "de_DE", "label": "Allemagne"},
                        {"value": "es_ES", "label": "Espagne"}, {"value": "it_IT", "label": "Italie"}]},
            {"key": "match_bin_country", "label": "Matcher pays du BIN", "type": "boolean", "default": True},
            {"key": "profile_include_fingerprint", "label": "Inclure fingerprint navigateur", "type": "boolean", "default": True},
            {"key": "fingerprint_tier", "label": "Tier matériel du fingerprint", "type": "select", "default": "auto",
             "options": [{"value": "auto", "label": "Auto"}, {"value": "low", "label": "Low"},
                        {"value": "mid", "label": "Mid"}, {"value": "high", "label": "High"}]},
            {"key": "fingerprint_platform", "label": "Plateforme", "type": "select", "default": "random",
             "options": [{"value": "random", "label": "Aléatoire"}, {"value": "windows", "label": "Windows"},
                        {"value": "macos", "label": "macOS"}, {"value": "linux", "label": "Linux"},
                        {"value": "android", "label": "Android"}]},
            {"key": "profile_persist_across_sites", "label": "Conserver le profil entre les sites", "type": "boolean", "default": True},
            {"key": "profile_isolated_cookies", "label": "Cookies isolés par carte", "type": "boolean", "default": True},
            {"key": "profile_auto_generate_on_import", "label": "Générer à l'import", "type": "boolean", "default": True},
        ]
    ),

    # ==================== PAIEMENT ====================
    "payment": ConfigCategory(
        name="Paiement",
        description="3D Secure, authentification, AVS et cooldowns",
        icon="💳",
        group="payment",
        settings=[
            # -- 3D Secure --
            {"key": "threeds_enabled", "label": "Activer détection 3DS", "type": "boolean", "default": True},
            {"key": "skip_3ds_cards", "label": "Ignorer cartes 3DS", "type": "boolean", "default": False},
            {"key": "handle_otp", "label": "Gérer OTP auto", "type": "boolean", "default": False},
            {"key": "threeds_timeout_ms", "label": "Timeout 3DS (ms)", "type": "number", "default": 120000},
            # -- Auth Only --
            {"key": "auth_only_enabled", "label": "Activer Auth Only", "type": "boolean", "default": False},
            {"key": "auth_type", "label": "Type d'auth", "type": "select", "default": "zero_dollar",
             "options": [{"value": "zero_dollar", "label": "$0 Auth"}, {"value": "one_dollar", "label": "$1 Auth"},
                        {"value": "auth_only", "label": "Auth Only"}]},
            {"key": "void_after_auth", "label": "Void après auth", "type": "boolean", "default": True},
            # -- AVS --
            {"key": "avs_enabled", "label": "Activer AVS", "type": "boolean", "default": True},
            {"key": "require_full_match", "label": "Exiger match complet AVS", "type": "boolean", "default": False},
            {"key": "match_bin_country", "label": "Matcher pays BIN (AVS)", "type": "boolean", "default": True},
            {"key": "generate_matching_address", "label": "Générer adresse matching", "type": "boolean", "default": True},
            # -- Cooldowns --
            {"key": "per_card_cooldown_ms", "label": "Cooldown par carte (ms)", "type": "number", "default": 60000},
            {"key": "per_site_cooldown_ms", "label": "Cooldown par site (ms)", "type": "number", "default": 5000},
            {"key": "adaptive_cooldown", "label": "Cooldown adaptatif", "type": "boolean", "default": True},
            {"key": "increase_on_failure", "label": "Augmenter sur échec", "type": "boolean", "default": True},
            {"key": "cooldown_multiplier", "label": "Multiplicateur échec", "type": "slider", "default": 2.0,
             "min_value": 1.0, "max_value": 5.0},
        ]
    ),

    # ==================== MONITORING ====================
    "monitoring": ConfigCategory(
        name="Monitoring & Données",
        description="Analytics, coûts, qualité des données, health check et refunds",
        icon="📊",
        group="monitoring",
        settings=[
            # -- Analytics --
            {"key": "analytics_enabled", "label": "Activer analytics", "type": "boolean", "default": True},
            {"key": "track_by_bin", "label": "Stats par BIN", "type": "boolean", "default": True},
            {"key": "track_by_site", "label": "Stats par site", "type": "boolean", "default": True},
            {"key": "track_by_hour", "label": "Stats par heure", "type": "boolean", "default": True},
            {"key": "retention_days", "label": "Rétention analytics (jours)", "type": "slider", "default": 90,
             "min_value": 7, "max_value": 365},
            # -- Suivi des coûts --
            {"key": "cost_tracking_enabled", "label": "Activer suivi des coûts", "type": "boolean", "default": True},
            {"key": "proxy_cost_per_request", "label": "Coût proxy/req ($)", "type": "number", "default": 0.01},
            {"key": "captcha_cost", "label": "Coût captcha ($)", "type": "number", "default": 0.002},
            {"key": "budget_limit", "label": "Budget max ($)", "type": "number", "default": 100},
            {"key": "alert_on_budget", "label": "Alerte budget", "type": "boolean", "default": True},
            # -- Qualité des données --
            {"key": "auto_cleanup_expired", "label": "Nettoyer expirées auto", "type": "boolean", "default": False},
            {"key": "deduplicate_on_import", "label": "Dédupliquer à l'import", "type": "boolean", "default": True},
            {"key": "quality_threshold", "label": "Seuil qualité (%)", "type": "slider", "default": 70,
             "min_value": 0, "max_value": 100},
            # -- Health Check --
            {"key": "health_check_enabled", "label": "Activer health check", "type": "boolean", "default": True},
            {"key": "check_before_session", "label": "Vérifier avant session", "type": "boolean", "default": True},
            {"key": "skip_unhealthy_sites", "label": "Ignorer sites down", "type": "boolean", "default": True},
            {"key": "min_uptime_percent", "label": "Uptime min (%)", "type": "slider", "default": 90,
             "min_value": 50, "max_value": 100},
            # -- Refunds --
            {"key": "refund_tracking_enabled", "label": "Activer suivi refunds", "type": "boolean", "default": True},
            {"key": "refund_deadline_hours", "label": "Deadline refund (heures)", "type": "number", "default": 24},
            {"key": "alert_before_deadline", "label": "Alerte avant deadline", "type": "boolean", "default": True},
            {"key": "alert_hours_before", "label": "Heures avant alerte", "type": "slider", "default": 6,
             "min_value": 1, "max_value": 24},
        ]
    ),

    # ==================== SYSTÈME ====================
    "system": ConfigCategory(
        name="Système",
        description="Notifications, screenshots et logging",
        icon="🔔",
        group="system",
        settings=[
            # -- Notifications --
            {"key": "notifications_enabled", "label": "Activer notifications", "type": "boolean", "default": True},
            {"key": "notify_on_success", "label": "Notifier succès", "type": "boolean", "default": True},
            {"key": "notify_on_failure", "label": "Notifier échec", "type": "boolean", "default": False},
            {"key": "notify_session_complete", "label": "Fin de session", "type": "boolean", "default": True},
            {"key": "notify_channels", "label": "Canaux", "type": "select", "default": "dashboard",
             "options": [{"value": "dashboard", "label": "Dashboard"}, {"value": "telegram", "label": "Telegram"},
                        {"value": "email", "label": "Email"}]},
            # -- Screenshots --
            {"key": "screenshot_on_error", "label": "Screenshot sur erreur", "type": "boolean", "default": True},
            {"key": "screenshot_on_success", "label": "Screenshot sur succès", "type": "boolean", "default": False},
            {"key": "screenshot_format", "label": "Format screenshot", "type": "select", "default": "png",
             "options": [{"value": "png", "label": "PNG"}, {"value": "jpg", "label": "JPG"}]},
            {"key": "screenshot_quality", "label": "Qualité (%)", "type": "slider", "default": 80,
             "min_value": 10, "max_value": 100},
            {"key": "max_screenshots", "label": "Max stockés", "type": "number", "default": 1000},
            # -- Logging --
            {"key": "log_to_file", "label": "Log vers fichier", "type": "boolean", "default": True},
            {"key": "log_compression", "label": "Compression gzip", "type": "boolean", "default": True},
            {"key": "log_retention_days", "label": "Rétention logs (jours)", "type": "slider", "default": 30,
             "min_value": 1, "max_value": 365},
            {"key": "log_max_size_mb", "label": "Taille max logs (MB)", "type": "number", "default": 100},
        ]
    ),
    "ai_ml": ConfigCategory(
        name="IA / ML",
        description="Intelligence artificielle et machine learning",
        icon="🤖",
        group="system",
        settings=[
            {"key": "ml_enabled", "label": "Activer IA", "type": "boolean", "default": False},
            {"key": "auto_train", "label": "Entraînement auto", "type": "boolean", "default": True},
            {"key": "prediction_threshold", "label": "Seuil prédiction", "type": "slider", "default": 0.5,
             "min_value": 0, "max_value": 1},
            {"key": "anomaly_detection", "label": "Détection anomalies", "type": "boolean", "default": True},
            {"key": "auto_tuning", "label": "Auto-tuning", "type": "boolean", "default": True},
        ]
    ),
    "advanced": ConfigCategory(
        name="Avancé",
        description="Paramètres avancés pour utilisateurs experts",
        icon="🔧",
        group="system",
        settings=[
            {"key": "viewport_width", "label": "Largeur viewport (px)", "type": "slider", "default": 1920,
             "min_value": 800, "max_value": 3840,
             "overridden_by": _OVERRIDE_BY_PROFILE("La résolution est définie par le fingerprint du profil de chaque carte")},
            {"key": "viewport_height", "label": "Hauteur viewport (px)", "type": "slider", "default": 1080,
             "min_value": 600, "max_value": 2160,
             "overridden_by": _OVERRIDE_BY_PROFILE("La résolution est définie par le fingerprint du profil de chaque carte")},
            {"key": "user_agent_type", "label": "Type User-Agent", "type": "select", "default": "desktop",
             "options": [{"value": "desktop", "label": "Desktop"}, {"value": "mobile", "label": "Mobile"},
                        {"value": "tablet", "label": "Tablette"}, {"value": "random", "label": "Aléatoire"}],
             "overridden_by": _OVERRIDE_BY_PROFILE("Le User-Agent est défini par le profil de chaque carte")},
            {"key": "debug_mode", "label": "Mode Debug", "type": "boolean", "default": False},
            {"key": "verbose_logging", "label": "Logging verbeux", "type": "boolean", "default": False},
            {"key": "browser_pool_size", "label": "Taille pool navigateurs", "type": "slider", "default": 3, "min_value": 1, "max_value": 10},
            {"key": "browser_recycle_interval", "label": "Recyclage navigateur (tests)", "type": "slider", "default": 50, "min_value": 10, "max_value": 200},
            {"key": "memory_limit_mb", "label": "Limite mémoire (MB)", "type": "slider", "default": 512, "min_value": 256, "max_value": 2048},
            {"key": "cpu_throttle", "label": "Throttle CPU (%)", "type": "slider", "default": 100, "min_value": 25, "max_value": 100},
            {"key": "network_throttle", "label": "Throttle réseau", "type": "select", "default": "none",
             "options": [{"value": "none", "label": "Aucun"}, {"value": "4g", "label": "4G"},
                        {"value": "3g", "label": "3G"}, {"value": "slow_3g", "label": "3G Lent"}]},
            {"key": "custom_headers", "label": "Headers personnalisés", "type": "boolean", "default": False},
            {"key": "enable_devtools", "label": "DevTools", "type": "boolean", "default": False},
            {"key": "capture_har", "label": "Capture HAR", "type": "boolean", "default": False},
            {"key": "use_experimental_features", "label": "Fonctionnalités expérimentales", "type": "boolean", "default": False},
            {"key": "api_rate_limit", "label": "Rate limit API (req/sec)", "type": "slider", "default": 10, "min_value": 1, "max_value": 50},
            {"key": "cache_ttl", "label": "TTL Cache (sec)", "type": "slider", "default": 300, "min_value": 60, "max_value": 3600},
            {"key": "db_connection_pool", "label": "Pool connexions DB", "type": "slider", "default": 5, "min_value": 1, "max_value": 20},
        ]
    ),
}

# Presets prédéfinis
PRESETS = {
    ConfigPreset.MINIMAL: {
        "parallel_enabled": False,
        "max_workers": 1,
        "prewarming_enabled": False,
        "stealth_enabled": False,
        "screenshot_on_error": False,
        "ml_enabled": False,
    },
    ConfigPreset.STANDARD: {
        "parallel_enabled": True,
        "max_workers": 3,
        "prewarming_enabled": True,
        "prewarming_strategy": "normal",
        "stealth_enabled": True,
        "stealth_level": "medium",
        "screenshot_on_error": True,
        "ml_enabled": False,
    },
    ConfigPreset.AGGRESSIVE: {
        "parallel_enabled": True,
        "max_workers": 5,
        "prewarming_enabled": True,
        "prewarming_strategy": "minimal",
        "cooldown_between_tests_ms": 500,
        "retry_on_error": True,
        "max_retries": 3,
    },
    ConfigPreset.STEALTH: {
        "parallel_enabled": True,
        "max_workers": 2,
        "prewarming_enabled": True,
        "prewarming_strategy": "realistic",
        "browse_duration_s": 60,
        "stealth_enabled": True,
        "stealth_level": "paranoid",
        "rotate_fingerprint": True,
        "match_ip_country": True,
        "residential_proxies": True,
        "cooldown_between_tests_ms": 3000,
    },
    ConfigPreset.DEBUG: {
        "log_level": "DEBUG",
        "screenshot_on_error": True,
        "screenshot_on_success": True,
        "log_to_file": True,
        "parallel_enabled": False,
        "max_workers": 1,
    },
}


class ConfigCenter:
    """Centre de configuration centralisé."""
    
    CONFIG_FILE = "addon_card_checker_config.json"
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._config: Dict[str, Any] = {}
        self._current_preset: ConfigPreset = ConfigPreset.CUSTOM
        self._load()
    
    def _load(self):
        """Charge la configuration."""
        path = self.data_dir / self.CONFIG_FILE
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self._config = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load config: {e}")
                self._config = self._get_defaults()
        else:
            self._config = self._get_defaults()
    
    def reload(self):
        """Recharge la configuration depuis le fichier disque."""
        self._load()

    def _save(self):
        """Sauvegarde la configuration."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.CONFIG_FILE
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._config, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
            return False
    
    def _get_defaults(self) -> Dict[str, Any]:
        """Retourne la configuration par défaut."""
        defaults = {}
        for category in CONFIG_DEFINITIONS.values():
            for setting in category.settings:
                defaults[setting["key"]] = setting["default"]
        return defaults
    
    # ==================== Read ====================
    
    def get(self, key: str, default: Any = None) -> Any:
        """Récupère une valeur de configuration."""
        return self._config.get(key, default)
    
    def get_all(self) -> Dict[str, Any]:
        """Récupère toute la configuration."""
        return self._config.copy()
    
    def get_category(self, category_name: str) -> Dict[str, Any]:
        """Récupère les paramètres d'une catégorie."""
        category = CONFIG_DEFINITIONS.get(category_name)
        if not category:
            return {}
        
        result = {}
        for setting in category.settings:
            key = setting["key"]
            result[key] = self._config.get(key, setting["default"])
        return result
    
    def get_categories(self) -> List[Dict[str, Any]]:
        """Retourne la liste des catégories avec leurs définitions."""
        categories = []
        for name, category in CONFIG_DEFINITIONS.items():
            cat_dict = {
                "id": name,
                "name": category.name,
                "description": category.description,
                "icon": category.icon,
                "enabled": category.enabled,
                "group": category.group,
                "settings": []
            }
            for setting in category.settings:
                setting_dict = {**setting}
                setting_dict["value"] = self._config.get(setting["key"], setting["default"])
                cat_dict["settings"].append(setting_dict)
            categories.append(cat_dict)
        return categories

    def get_super_groups(self) -> Dict[str, Any]:
        """Retourne les super-groupes pour la navigation sidebar."""
        return SUPER_GROUPS
    
    # ==================== Write ====================
    
    def set(self, key: str, value: Any) -> bool:
        """Définit une valeur de configuration."""
        self._config[key] = value
        self._current_preset = ConfigPreset.CUSTOM
        return self._save()
    
    def set_many(self, updates: Dict[str, Any]) -> bool:
        """Définit plusieurs valeurs."""
        self._config.update(updates)
        self._current_preset = ConfigPreset.CUSTOM
        return self._save()
    
    def reset_to_defaults(self) -> bool:
        """Remet la configuration par défaut."""
        self._config = self._get_defaults()
        self._current_preset = ConfigPreset.CUSTOM
        return self._save()
    
    def reset_category(self, category_name: str) -> bool:
        """Remet une catégorie par défaut."""
        category = CONFIG_DEFINITIONS.get(category_name)
        if not category:
            return False
        
        for setting in category.settings:
            self._config[setting["key"]] = setting["default"]
        
        return self._save()
    
    # ==================== Presets ====================
    
    def apply_preset(self, preset: str) -> bool:
        """Applique un preset de configuration."""
        try:
            preset_enum = ConfigPreset(preset)
        except ValueError:
            return False
        
        if preset_enum not in PRESETS:
            return False
        
        # Start from defaults
        self._config = self._get_defaults()
        
        # Apply preset overrides
        self._config.update(PRESETS[preset_enum])
        self._current_preset = preset_enum
        
        return self._save()
    
    def get_preset(self) -> str:
        """Retourne le preset actuel."""
        return self._current_preset.value
    
    def list_presets(self) -> List[Dict[str, Any]]:
        """Liste les presets disponibles."""
        return [
            {"id": preset.value, "name": preset.value.title(), "settings_count": len(PRESETS.get(preset, {}))}
            for preset in ConfigPreset
        ]
    
    # ==================== Export/Import ====================
    
    def export_config(self) -> Dict[str, Any]:
        """Exporte la configuration."""
        return {
            "config": self._config,
            "preset": self._current_preset.value,
            "exported_at": datetime.utcnow().isoformat() + "Z",
            "version": "1.0"
        }
    
    def import_config(self, data: Dict[str, Any]) -> bool:
        """Importe une configuration."""
        if "config" not in data:
            return False
        
        self._config = data["config"]
        if "preset" in data:
            try:
                self._current_preset = ConfigPreset(data["preset"])
            except ValueError:
                self._current_preset = ConfigPreset.CUSTOM
        
        return self._save()
    
    # ==================== Validation ====================
    
    def validate(self) -> Dict[str, Any]:
        """Valide la configuration actuelle."""
        issues = []
        
        for category in CONFIG_DEFINITIONS.values():
            for setting in category.settings:
                key = setting["key"]
                value = self._config.get(key)
                
                # Check required
                if value is None:
                    issues.append({"key": key, "issue": "Missing value"})
                    continue
                
                # Check type
                expected_type = setting["type"]
                if expected_type == "boolean" and not isinstance(value, bool):
                    issues.append({"key": key, "issue": f"Expected boolean, got {type(value).__name__}"})
                elif expected_type in {"number", "slider"} and not isinstance(value, (int, float)):
                    issues.append({"key": key, "issue": f"Expected number, got {type(value).__name__}"})
                
                # Check min/max
                if setting.get("min_value") is not None and value < setting["min_value"]:
                    issues.append({"key": key, "issue": f"Value {value} below minimum {setting['min_value']}"})
                if setting.get("max_value") is not None and value > setting["max_value"]:
                    issues.append({"key": key, "issue": f"Value {value} above maximum {setting['max_value']}"})
        
        return {
            "valid": len(issues) == 0,
            "issues": issues
        }


# Export
__all__ = [
    'ConfigPreset',
    'ConfigCategory',
    'ConfigSetting',
    'CONFIG_DEFINITIONS',
    'PRESETS',
    'ConfigCenter'
]
