#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Audit : enregistrement des événements (run, succès/échec, timestamp) dans data/addon_audit.json.
"""

import json
from pathlib import Path
from datetime import datetime, timezone

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_AUDIT_PATH = _BASE_DIR / "data" / "addon_audit.json"


def _append(event: str, **data):
    (_BASE_DIR / "data").mkdir(exist_ok=True)
    entry = {"event": event, "at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"), **data}
    try:
        with open(_AUDIT_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _before_run(profile_name=None, urls=None, **kwargs):
    _append("run_start", profile=profile_name, urls=urls)


def _on_success(profile_name=None, urls=None, **kwargs):
    _append("checkout_success", profile=profile_name, urls=urls)


def _on_failure(profile_name=None, urls=None, **kwargs):
    _append("checkout_failure", profile=profile_name, urls=urls)


def register(register_hook):
    register_hook("before_run", _before_run)
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)
