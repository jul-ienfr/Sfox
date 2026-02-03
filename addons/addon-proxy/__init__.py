#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Proxy : rotation de proxy (data/addon_proxy_list.json). Hook before_run peut fournir un proxy.
Le core utilise déjà le proxy du profil ; cet add-on peut surcharger avec une liste tournante.
"""

import json
from pathlib import Path
from typing import List

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_PROXY_LIST_PATH = _BASE_DIR / "data" / "addon_proxy_list.json"
_index = 0


def _load_proxies() -> List[str]:
    if not _PROXY_LIST_PATH.exists():
        return []
    try:
        with open(_PROXY_LIST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("proxies", []) if isinstance(data, dict) else data
    except Exception:
        return []


def _before_run(profile_name=None, urls=None, config=None, **kwargs):
    """Optionnel : injecte un proxy rotatif dans config pour ce run. Le core doit lire config['_proxy_override']."""
    global _index
    proxies = _load_proxies()
    if not proxies:
        return
    proxy = proxies[_index % len(proxies)]
    _index += 1
    if config is not None:
        config["_proxy_override"] = proxy


def get_next_proxy() -> str:
    """Retourne le prochain proxy de la liste (rotation)."""
    global _index
    proxies = _load_proxies()
    if not proxies:
        return ""
    p = proxies[_index % len(proxies)]
    _index += 1
    return p


def register(register_hook):
    register_hook("before_run", _before_run)
