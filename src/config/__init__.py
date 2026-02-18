"""
Module de configuration centralisé.

Exports:
    - ConfigManager: Classe singleton pour gérer toutes les configurations
    - get_config_manager(): Récupère l'instance singleton
    - get_config(): Charge une config par nom
    - get_ui_config(): Raccourci pour la config UI
    - get_site_config(): Config par domaine de site
    - reload_config(): Recharge une ou toutes les configs
    - invalidate_config(): Invalide une config du cache
    - config_stats(): Statistiques du cache

Usage:
    from src.config import ConfigManager, get_config, get_site_config
    
    # Via singleton
    manager = ConfigManager()
    ui = manager.get_ui_config()
    
    # Via fonctions raccourcies
    config = get_config("settings")
    site = get_site_config("amazon.fr")
"""

from src.config.manager import (
    ConfigManager,
    get_config_manager,
    get_config,
    get_ui_config,
    get_site_config,
    reload_config,
    invalidate_config,
    config_stats,
)

# Self-Healing Config (Chantier 1)
from config.version_manager import ConfigVersionManager
from config.failure_analyzer import FailureAnalyzer, FailureType
from config.selector_healer import SelectorHealer, TimeoutAdjuster, PhaseReorderer
from config.healing_integration import apply_healing, HealingResult, reset_session_mutations

# Variables/Conditions (Chantier 3)
from config.variable_resolver import VariableResolver
from config.condition_evaluator import ConditionEvaluator
from config.template_engine import init_from_template, detect_platform, list_templates

__all__ = [
    "ConfigManager",
    "get_config_manager",
    "get_config",
    "get_ui_config",
    "get_site_config",
    "reload_config",
    "invalidate_config",
    "config_stats",
    # Self-Healing
    "ConfigVersionManager",
    "FailureAnalyzer",
    "FailureType",
    "SelectorHealer",
    "TimeoutAdjuster",
    "PhaseReorderer",
    "apply_healing",
    "HealingResult",
    "reset_session_mutations",
    # Variables/Conditions
    "VariableResolver",
    "ConditionEvaluator",
    "init_from_template",
    "detect_platform",
    "list_templates",
]
