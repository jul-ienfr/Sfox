#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Scheduler : planification avancée (data/schedule.json ou par profil).
Le core gère déjà schedule dans site_config ; cet add-on peut lire un schedule global
et bloquer/débloquer le lancement selon l'heure.
"""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_SCHEDULE_PATH = _BASE_DIR / "data" / "schedule.json"


def _load_schedule():
    if not _SCHEDULE_PATH.exists():
        return None
    try:
        with open(_SCHEDULE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _before_run(profile_name=None, urls=None, config=None, **kwargs):
    """Optionnel : si schedule global impose une heure, attendre jusqu'à start_at."""
    s = _load_schedule()
    if not s or not s.get("enabled"):
        return
    start_at_str = s.get("start_at")
    if not start_at_str:
        return
    try:
        start_at = datetime.fromisoformat(start_at_str.replace("Z", "+00:00"))
        if start_at.tzinfo is None:
            start_at = start_at.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if start_at > now:
            delta = (start_at - now).total_seconds()
            time.sleep(min(delta, 86400))  # max 24h
    except Exception:
        pass


def register(register_hook):
    register_hook("before_run", _before_run)
