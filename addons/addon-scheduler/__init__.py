#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Scheduler : Planification de checkouts
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_SCHEDULES_FILE = _BASE_DIR / "data" / "schedules.json"


def _load_schedules() -> List[Dict]:
    """Charge tous les schedules depuis le fichier JSON."""
    if not _SCHEDULES_FILE.exists():
        return []
    
    try:
        with open(_SCHEDULES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("schedules", [])
    except Exception:
        return []


def _save_schedules(schedules: List[Dict]) -> bool:
    """Sauvegarde les schedules dans le fichier JSON."""
    try:
        _SCHEDULES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_SCHEDULES_FILE, "w", encoding="utf-8") as f:
            json.dump({"schedules": schedules}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def get_schedules() -> List[Dict]:
    """Retourne tous les schedules."""
    return _load_schedules()


def get_schedule(schedule_id: str) -> Optional[Dict]:
    """Retourne un schedule spécifique."""
    schedules = _load_schedules()
    for schedule in schedules:
        if schedule.get("id") == schedule_id:
            return schedule
    return None


def create_schedule(data: Dict) -> Dict:
    """Crée un nouveau schedule."""
    import uuid
    
    schedules = _load_schedules()
    
    new_schedule = {
        "id": str(uuid.uuid4()),
        "name": data.get("name", "Nouveau schedule"),
        "profile": data.get("profile"),
        "url": data.get("url"),
        "config": data.get("config"),
        "schedule_type": data.get("schedule_type", "once"),  # once, daily, weekly, cron
        "schedule_time": data.get("schedule_time"),  # ISO datetime
        "cron_expression": data.get("cron_expression"),  # Pour mode cron
        "enabled": data.get("enabled", True),
        "last_run": None,
        "next_run": data.get("schedule_time"),
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
    }
    
    schedules.append(new_schedule)
    _save_schedules(schedules)
    
    return new_schedule


def update_schedule(schedule_id: str, data: Dict) -> Optional[Dict]:
    """Met à jour un schedule."""
    schedules = _load_schedules()
    
    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            # Mettre à jour les champs
            schedule.update({
                "name": data.get("name", schedule.get("name")),
                "profile": data.get("profile", schedule.get("profile")),
                "url": data.get("url", schedule.get("url")),
                "config": data.get("config", schedule.get("config")),
                "schedule_type": data.get("schedule_type", schedule.get("schedule_type")),
                "schedule_time": data.get("schedule_time", schedule.get("schedule_time")),
                "cron_expression": data.get("cron_expression", schedule.get("cron_expression")),
                "enabled": data.get("enabled", schedule.get("enabled")),
                "updated_at": datetime.now().isoformat(),
            })
            
            schedules[i] = schedule
            _save_schedules(schedules)
            return schedule
    
    return None


def delete_schedule(schedule_id: str) -> bool:
    """Supprime un schedule."""
    schedules = _load_schedules()
    
    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            schedules.pop(i)
            _save_schedules(schedules)
            return True
    
    return False


def register(register_hook):
    """Enregistrement add-on."""
    # Les endpoints sont gérés directement dans le dashboard
    pass


# Alias de compatibilité pour les tests
_SCHEDULE_PATH = _SCHEDULES_FILE


def _load_schedule() -> Optional[Dict]:
    """Charge un schedule (alias de compatibilité)."""
    if not _SCHEDULE_PATH.exists():
        return None
    schedules = _load_schedules()
    return schedules[0] if schedules else None
