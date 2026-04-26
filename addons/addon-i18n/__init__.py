#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on i18n : messages par locale (fr, en) depuis addons/addon-i18n/locales/.
- get_message(key, locale=None) : locale depuis env LOCALE ou "fr".
- Une fois l'add-on chargé, addons_loader.get_i18n_message(key, default) est utilisable
  par le core (checkout_runner) et les scripts.
- scripts/print_launcher_menu.py : affiche le menu Launcher dans la locale courante.
"""

import os
import json
import logging
from pathlib import Path

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_LOCALES_DIR = _ADDON_DIR / "locales"
_messages: dict = {}
_logger = setup_logger("addon-i18n")


def _load_locale(locale: str):
    """Charge les messages pour une locale depuis le fichier JSON."""
    path = _LOCALES_DIR / f"{locale}.json"
    if not path.exists():
        _logger.warning(f"[i18n] Fichier locale introuvable: {path}")
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            messages = json.load(f)
            _logger.debug(f"[i18n] Locale '{locale}' chargée: {len(messages)} messages")
            return messages
    except json.JSONDecodeError as e:
        _logger.error(f"[i18n] Erreur JSON dans {path}: {e}")
        return {}
    except Exception as e:
        _logger.error(f"[i18n] Erreur chargement locale '{locale}': {e}")
        return {}


def get_message(key: str, locale: str = None) -> str:
    locale = locale or os.environ.get("LOCALE", "fr")
    if locale not in _messages:
        _messages[locale] = _load_locale(locale)
    return _messages[locale].get(key, key)


def list_available_locales() -> list:
    """Liste les locales disponibles."""
    locales = []
    if _LOCALES_DIR.exists():
        for f in _LOCALES_DIR.glob("*.json"):
            locales.append(f.stem)
    return sorted(locales)


def get_all_messages(locale: str = None) -> dict:
    """Retourne tous les messages pour une locale."""
    locale = locale or os.environ.get("LOCALE", "fr")
    if locale not in _messages:
        _messages[locale] = _load_locale(locale)
    return _messages.get(locale, {})


def register(register_hook):
    """
    Enregistrement add-on i18n.
    
    Précharge la locale par défaut pour optimiser les premiers appels à get_message().
    Les locales sont chargées depuis addons/addon-i18n/locales/*.json
    """
    import logging
    logger = logging.getLogger("addon-i18n")
    
    # Précharger la locale par défaut
    default_locale = os.environ.get("LOCALE", "fr")
    if default_locale not in _messages:
        _messages[default_locale] = _load_locale(default_locale)
    
    available = list_available_locales()
    logger.debug(f"Addon-i18n initialisé - locales: {available}, défaut: {default_locale}")
