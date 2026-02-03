#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Telemetry : envoi anonyme et optionnel de métriques (désactivé par défaut, opt-in).
Pour activer : TELEMETRY_OPT_IN=1 ou data/addon_telemetry_config.json {"enabled": true, "endpoint_url": "..."}.
Envoie uniquement event (checkout_success / checkout_failure), sans profil ni URL.
"""

import os
import json
import urllib.request
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_CONFIG_PATH = _BASE_DIR / "data" / "addon_telemetry_config.json"
_enabled = False
_endpoint_url = ""


def _load_config():
    global _enabled, _endpoint_url
    _enabled = os.environ.get("TELEMETRY_OPT_IN", "").strip() == "1"
    _endpoint_url = os.environ.get("TELEMETRY_ENDPOINT_URL", "").strip()
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                _enabled = data.get("enabled", _enabled)
                _endpoint_url = data.get("endpoint_url", _endpoint_url) or _endpoint_url
        except Exception:
            pass


def _send(success, profile_name=None, urls=None, **kwargs):
    _load_config()
    if not _enabled or not _endpoint_url:
        return
    payload = {"event": "checkout_success" if success else "checkout_failure", "anonymous": True}
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            _endpoint_url, data=data, method="POST",
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def register(register_hook):
    register_hook("on_checkout_success", lambda **kw: _send(True, **kw))
    register_hook("on_checkout_failure", lambda **kw: _send(False, **kw))
