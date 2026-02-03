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
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_LOCALES_DIR = _ADDON_DIR / "locales"
_messages: dict = {}


def _load_locale(locale: str):
    path = _LOCALES_DIR / f"{locale}.json"
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def get_message(key: str, locale: str = None) -> str:
    locale = locale or os.environ.get("LOCALE", "fr")
    if locale not in _messages:
        _messages[locale] = _load_locale(locale)
    return _messages[locale].get(key, key)


def register(register_hook):
    pass
