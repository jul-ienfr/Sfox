#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Queue : file d'URLs (data/addon_queue.json). Enregistre les résultats des runs.
Un script externe ou le Launcher peut consommer la file (pop prochaine URL) et lancer le checkout.
"""

import json
from pathlib import Path
from datetime import datetime, timezone

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_QUEUE_PATH = _BASE_DIR / "data" / "addon_queue.json"


def _load_queue():
    if not _QUEUE_PATH.exists():
        return {"items": [], "results": []}
    try:
        with open(_QUEUE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"items": [], "results": []}


def _save_queue(q):
    _BASE_DIR.mkdir(exist_ok=True)
    (_BASE_DIR / "data").mkdir(exist_ok=True)
    try:
        with open(_QUEUE_PATH, "w", encoding="utf-8") as f:
            json.dump(q, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _on_success(profile_name=None, urls=None, **kwargs):
    q = _load_queue()
    q.setdefault("results", []).append({
        "profile": profile_name, "urls": urls, "status": "success",
        "at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    })
    if len(q["results"]) > 200:
        q["results"] = q["results"][-200:]
    _save_queue(q)


def _on_failure(profile_name=None, urls=None, **kwargs):
    q = _load_queue()
    q.setdefault("results", []).append({
        "profile": profile_name, "urls": urls, "status": "failure",
        "at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    })
    if len(q["results"]) > 200:
        q["results"] = q["results"][-200:]
    _save_queue(q)


def pop_next():
    """Retourne le prochain item de la file (profile, urls) ou None. À appeler par un script/Launcher."""
    q = _load_queue()
    items = q.get("items", [])
    if not items:
        return None
    item = items.pop(0)
    _save_queue(q)
    return item.get("profile"), item.get("urls", [])


def push(profile, urls, priority=0):
    """Ajoute un run à la file. priority: plus haut = traité en premier."""
    q = _load_queue()
    q.setdefault("items", []).append({"profile": profile, "urls": urls, "priority": priority})
    q["items"].sort(key=lambda x: -x.get("priority", 0))
    _save_queue(q)


def register(register_hook):
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)
