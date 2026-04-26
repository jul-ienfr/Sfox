#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module de checkout modulaire

Ce module contient la logique de checkout organisée de manière modulaire.

Structure:
- progress.py: Suivi de progression des checkouts
- stealth.py: Fonctions de mode stealth (prewarm, fingerprint, comportement)
- fingerprint.py: Gestion des fingerprints navigateur
- utils.py: Utilitaires généraux (load_json, site_config, etc.)
- config_helpers.py: Helpers de configuration (timezone, proxy, camoufox)
- ui_helpers.py: Helpers d'interface utilisateur
- browser_helpers.py: Gestion des fenêtres navigateur
- error_handler.py: Gestion d'erreurs centralisée
- telemetry.py: Métriques et monitoring
- orchestrator.py: Module pont réexportant les fonctions
- phases/: Modules par phase de checkout
    - cart.py: Phase panier
    - info.py: Phase informations client
    - payment.py: Phase paiement
    - confirmation.py: Phase confirmation

NOTE: Les fonctions execute_profile, run_fingerprint_test et run_browser_only
      restent dans checkout_runner.py car elles dépendent de AppConfig, Logger
      et ProfileManager. Ce module exporte les autres fonctions modulaires.
"""

# Export des fonctions depuis les modules
from .progress import update_checkout_progress, get_checkout_progress, clear_checkout_progress
from .stealth import pre_warm_page, apply_stealth_fingerprint, execute_stealth_behavior
from .fingerprint import get_fingerprint_for_browser
from .utils import (
    load_json,
    load_site_config,
    clean_digits,
    resolve_template,
    load_country_codes,
    load_urls_from_file,
    parse_url_line,
    save_last_run,
    load_last_run,
    clear_last_run_if_profiles_deleted,
    ensure_urls_txt_exists,
    LAST_RUN_FILE,
)
from .config_helpers import (
    get_timezone_from_country,
    get_timezone_for_profile,
    get_public_ip_via_proxy,
    get_public_ip_no_proxy,
    get_timezone_from_ip,
    get_proxy_string,
    _build_base_camoufox_config,
    _add_webgl_to_config,
    _desktop_webgl_for_platform,
    _get_headless_value,
)
from .ui_helpers import wrap_text, display_urls
from .browser_helpers import _move_browser_window_top_right

# Error handling
from .error_handler import (
    ErrorAction,
    CheckoutErrorContext,
    ErrorHandler,
    check_for_page_errors,
    check_for_fatal_errors,
)

# Telemetry
from .telemetry import (
    PhaseMetrics,
    CheckoutSession,
    TelemetryCollector,
    get_telemetry_collector,
    start_checkout_telemetry,
    record_checkout_step,
    complete_checkout_telemetry,
    get_checkout_stats,
)

# Extracted modules from injection_engine (Chantier 4)
from . import iframe_handler, click_handler, dropdown_handler, field_filler

# Phases (sub-package)
from . import phases

__all__ = [
    # Progress tracking
    "update_checkout_progress",
    "get_checkout_progress",
    "clear_checkout_progress",
    # Stealth functionality
    "pre_warm_page",
    "apply_stealth_fingerprint",
    "execute_stealth_behavior",
    # Fingerprint
    "get_fingerprint_for_browser",
    # Utils
    "load_json",
    "load_site_config",
    "clean_digits",
    "resolve_template",
    "load_country_codes",
    "load_urls_from_file",
    "parse_url_line",
    "save_last_run",
    "load_last_run",
    "clear_last_run_if_profiles_deleted",
    "ensure_urls_txt_exists",
    "LAST_RUN_FILE",
    # Config helpers
    "get_timezone_from_country",
    "get_timezone_for_profile",
    "get_public_ip_via_proxy",
    "get_public_ip_no_proxy",
    "get_timezone_from_ip",
    "get_proxy_string",
    "_build_base_camoufox_config",
    "_add_webgl_to_config",
    "_desktop_webgl_for_platform",
    "_get_headless_value",
    # UI helpers
    "wrap_text",
    "display_urls",
    # Browser helpers
    "_move_browser_window_top_right",
    # Error handling
    "ErrorAction",
    "CheckoutErrorContext",
    "ErrorHandler",
    "check_for_page_errors",
    "check_for_fatal_errors",
    # Telemetry
    "PhaseMetrics",
    "CheckoutSession",
    "TelemetryCollector",
    "get_telemetry_collector",
    "start_checkout_telemetry",
    "record_checkout_step",
    "complete_checkout_telemetry",
    "get_checkout_stats",
    # Phases sub-package
    "phases",
]
