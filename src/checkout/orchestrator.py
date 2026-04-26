#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module orchestrateur

Ce module contient la logique principale d'exécution des checkouts.
Les fonctions sont importées depuis checkout_runner pour compatibilité
et seront progressivement déplacées ici.

NOTE: Pour l'instant, ce module sert de pont vers checkout_runner
      où résident encore AppConfig, Logger et ProfileManager.
"""

# Import des fonctions depuis les modules créés
from .fingerprint import get_fingerprint_for_browser
from .stealth import pre_warm_page, apply_stealth_fingerprint, execute_stealth_behavior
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
    _build_camoufox_kwargs,
)
from .browser_helpers import _move_browser_window_top_right

# Les fonctions execute_profile, run_fingerprint_test et run_browser_only
# restent dans checkout_runner.py pour l'instant car elles dépendent de
# AppConfig, Logger et ProfileManager qui y sont définis.
#
# Elles seront importées depuis checkout_runner dans __init__.py pour
# maintenir la compatibilité avec le code existant.


__all__ = [
    "get_fingerprint_for_browser",
    "pre_warm_page",
    "apply_stealth_fingerprint",
    "execute_stealth_behavior",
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
    "_build_camoufox_kwargs",
    "_move_browser_window_top_right",
]
