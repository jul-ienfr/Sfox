#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Scheduler : Planification de checkouts avec daemon d'exécution.

Supporte:
- once: Exécution unique à une date/heure
- interval: Toutes les N minutes/heures
- daily: Tous les jours à une heure fixe
- weekly: Chaque semaine à un jour/heure
- cron: Expression cron complète (minute hour day month weekday)
"""

import json
import time
import threading
import subprocess
import sys
import re
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_SCHEDULES_FILE = _DATA_DIR / "schedules.json"
_SCHEDULER_LOG = _DATA_DIR / "scheduler.log"
_logger = setup_logger("addon-scheduler")

# État du daemon
_daemon_thread: Optional[threading.Thread] = None
_daemon_running = False
_daemon_lock = threading.Lock()


def _log(message: str):
    """Log un message dans le fichier scheduler.log."""
    try:
        _SCHEDULER_LOG.parent.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(_SCHEDULER_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] {message}\n")
    except Exception:
        pass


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
        "schedule_type": data.get("schedule_type", "once"),
        "schedule_time": data.get("schedule_time"),
        "interval_minutes": data.get("interval_minutes", 60),
        "cron_expression": data.get("cron_expression"),
        "weekday": data.get("weekday", 0),  # 0=lundi
        "enabled": data.get("enabled", True),
        "last_run": None,
        "last_result": None,
        "run_count": 0,
        "success_count": 0,
        "next_run": None,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat(),
    }
    
    # Calculer next_run
    new_schedule["next_run"] = _calculate_next_run(new_schedule)
    
    schedules.append(new_schedule)
    _save_schedules(schedules)
    
    _log(f"Schedule créé: {new_schedule['name']} ({new_schedule['id']})")
    
    return new_schedule


def update_schedule(schedule_id: str, data: Dict) -> Optional[Dict]:
    """Met à jour un schedule."""
    schedules = _load_schedules()
    
    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            schedule.update({
                "name": data.get("name", schedule.get("name")),
                "profile": data.get("profile", schedule.get("profile")),
                "url": data.get("url", schedule.get("url")),
                "config": data.get("config", schedule.get("config")),
                "schedule_type": data.get("schedule_type", schedule.get("schedule_type")),
                "schedule_time": data.get("schedule_time", schedule.get("schedule_time")),
                "interval_minutes": data.get("interval_minutes", schedule.get("interval_minutes")),
                "cron_expression": data.get("cron_expression", schedule.get("cron_expression")),
                "weekday": data.get("weekday", schedule.get("weekday")),
                "enabled": data.get("enabled", schedule.get("enabled")),
                "updated_at": datetime.now().isoformat(),
            })
            
            # Recalculer next_run
            schedule["next_run"] = _calculate_next_run(schedule)
            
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
            _log(f"Schedule supprimé: {schedule_id}")
            return True
    
    return False


# ========== Calcul du prochain run ==========

def _parse_cron(expression: str) -> Optional[Dict]:
    """Parse une expression cron (minute hour day month weekday)."""
    if not expression:
        return None
    parts = expression.strip().split()
    if len(parts) != 5:
        return None
    return {
        "minute": parts[0],
        "hour": parts[1],
        "day": parts[2],
        "month": parts[3],
        "weekday": parts[4]
    }


def _cron_matches(cron_part: str, value: int, max_val: int) -> bool:
    """Vérifie si une valeur correspond à une partie d'expression cron."""
    if cron_part == "*":
        return True
    if cron_part.isdigit():
        return int(cron_part) == value
    if "/" in cron_part:
        _, step = cron_part.split("/", 1)
        return value % int(step) == 0
    if "-" in cron_part:
        start, end = cron_part.split("-", 1)
        return int(start) <= value <= int(end)
    if "," in cron_part:
        return value in [int(x) for x in cron_part.split(",")]
    return False


def _calculate_next_run(schedule: Dict) -> Optional[str]:
    """Calcule la prochaine exécution d'un schedule."""
    if not schedule.get("enabled", True):
        return None
    
    schedule_type = schedule.get("schedule_type", "once")
    now = datetime.now()
    
    if schedule_type == "once":
        schedule_time = schedule.get("schedule_time")
        if schedule_time:
            try:
                dt = datetime.fromisoformat(schedule_time.replace("Z", ""))
                if dt > now:
                    return dt.isoformat()
            except Exception:
                pass
        return None
    
    elif schedule_type == "interval":
        interval = schedule.get("interval_minutes", 60)
        last_run = schedule.get("last_run")
        if last_run:
            try:
                last_dt = datetime.fromisoformat(last_run.replace("Z", ""))
                next_dt = last_dt + timedelta(minutes=interval)
                if next_dt < now:
                    next_dt = now + timedelta(minutes=1)
                return next_dt.isoformat()
            except Exception:
                pass
        return (now + timedelta(minutes=interval)).isoformat()
    
    elif schedule_type == "daily":
        schedule_time = schedule.get("schedule_time", "09:00")
        try:
            if "T" in schedule_time:
                time_part = schedule_time.split("T")[1][:5]
            else:
                time_part = schedule_time[:5]
            hour, minute = map(int, time_part.split(":"))
            next_dt = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if next_dt <= now:
                next_dt += timedelta(days=1)
            return next_dt.isoformat()
        except Exception:
            pass
        return None
    
    elif schedule_type == "weekly":
        schedule_time = schedule.get("schedule_time", "09:00")
        weekday = schedule.get("weekday", 0)
        try:
            if "T" in schedule_time:
                time_part = schedule_time.split("T")[1][:5]
            else:
                time_part = schedule_time[:5]
            hour, minute = map(int, time_part.split(":"))
            days_ahead = weekday - now.weekday()
            if days_ahead < 0 or (days_ahead == 0 and now.hour * 60 + now.minute >= hour * 60 + minute):
                days_ahead += 7
            next_dt = now + timedelta(days=days_ahead)
            next_dt = next_dt.replace(hour=hour, minute=minute, second=0, microsecond=0)
            return next_dt.isoformat()
        except Exception:
            pass
        return None
    
    elif schedule_type == "cron":
        cron = _parse_cron(schedule.get("cron_expression", ""))
        if not cron:
            return None
        # Chercher dans les prochaines 48h
        check_dt = now.replace(second=0, microsecond=0) + timedelta(minutes=1)
        for _ in range(48 * 60):
            if (_cron_matches(cron["minute"], check_dt.minute, 59) and
                _cron_matches(cron["hour"], check_dt.hour, 23) and
                _cron_matches(cron["day"], check_dt.day, 31) and
                _cron_matches(cron["month"], check_dt.month, 12) and
                _cron_matches(cron["weekday"], check_dt.weekday(), 6)):
                return check_dt.isoformat()
            check_dt += timedelta(minutes=1)
        return None
    
    return None


# ========== Exécution des schedules ==========

def _execute_schedule(schedule: Dict) -> bool:
    """Exécute un schedule (lance le checkout)."""
    profile = schedule.get("profile", "")
    url = schedule.get("url", "")
    config = schedule.get("config", "")
    
    if not profile or not url:
        _log(f"Schedule {schedule['id']}: profil ou URL manquant")
        return False
    
    _log(f"Exécution schedule: {schedule['name']} - Profil: {profile}, URL: {url}")
    
    try:
        # Lancer le checkout via checkout_runner.py
        checkout_script = _BASE_DIR / "src" / "checkout_runner.py"
        if not checkout_script.exists():
            _log(f"Script checkout_runner.py introuvable")
            return False
        
        cmd = [sys.executable, str(checkout_script), "--profile", profile, "--url", url]
        if config:
            cmd.extend(["--config", config])
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=300,  # 5 minutes max
            cwd=str(_BASE_DIR)
        )
        
        success = result.returncode == 0
        _log(f"Schedule {schedule['name']}: {'SUCCESS' if success else 'FAILED'} (code {result.returncode})")
        
        return success
    
    except subprocess.TimeoutExpired:
        _log(f"Schedule {schedule['name']}: TIMEOUT")
        return False
    except Exception as e:
        _log(f"Schedule {schedule['name']}: ERREUR - {e}")
        return False


def _update_schedule_after_run(schedule_id: str, success: bool):
    """Met à jour un schedule après exécution."""
    schedules = _load_schedules()
    
    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            schedule["last_run"] = datetime.now().isoformat()
            schedule["last_result"] = "success" if success else "failed"
            schedule["run_count"] = schedule.get("run_count", 0) + 1
            if success:
                schedule["success_count"] = schedule.get("success_count", 0) + 1
            
            # Désactiver si "once"
            if schedule.get("schedule_type") == "once":
                schedule["enabled"] = False
                schedule["next_run"] = None
            else:
                schedule["next_run"] = _calculate_next_run(schedule)
            
            schedules[i] = schedule
            _save_schedules(schedules)
            return
    

def _check_and_run_schedules():
    """Vérifie et exécute les schedules dus."""
    schedules = _load_schedules()
    now = datetime.now()
    
    for schedule in schedules:
        if not schedule.get("enabled", True):
            continue
        
        next_run = schedule.get("next_run")
        if not next_run:
            continue
        
        try:
            next_dt = datetime.fromisoformat(next_run.replace("Z", ""))
            if next_dt <= now:
                # C'est l'heure d'exécuter
                success = _execute_schedule(schedule)
                _update_schedule_after_run(schedule["id"], success)
        except Exception as e:
            _log(f"Erreur check schedule {schedule.get('id')}: {e}")


# ========== Daemon ==========

def _daemon_loop():
    """Boucle principale du daemon scheduler."""
    global _daemon_running
    _log("Daemon scheduler démarré")
    
    while _daemon_running:
        try:
            _check_and_run_schedules()
        except Exception as e:
            _log(f"Erreur daemon: {e}")
        
        # Dormir 30 secondes entre chaque vérification
        for _ in range(30):
            if not _daemon_running:
                break
            time.sleep(1)
    
    _log("Daemon scheduler arrêté")


def start_daemon() -> bool:
    """Démarre le daemon scheduler."""
    global _daemon_thread, _daemon_running
    
    with _daemon_lock:
        if _daemon_running:
            return True  # Déjà en cours
        
        _daemon_running = True
        _daemon_thread = threading.Thread(target=_daemon_loop, daemon=True)
        _daemon_thread.start()
        return True


def stop_daemon() -> bool:
    """Arrête le daemon scheduler."""
    global _daemon_running
    
    with _daemon_lock:
        if not _daemon_running:
            return True
        
        _daemon_running = False
        if _daemon_thread:
            _daemon_thread.join(timeout=5)
        return True


def is_daemon_running() -> bool:
    """Vérifie si le daemon est en cours d'exécution."""
    return _daemon_running


def get_daemon_status() -> Dict[str, Any]:
    """Retourne le statut du daemon."""
    schedules = _load_schedules()
    enabled_count = sum(1 for s in schedules if s.get("enabled", True))
    
    return {
        "running": _daemon_running,
        "schedules_total": len(schedules),
        "schedules_enabled": enabled_count,
        "log_file": str(_SCHEDULER_LOG)
    }


def run_schedule_now(schedule_id: str) -> Dict[str, Any]:
    """Exécute un schedule immédiatement."""
    schedule = get_schedule(schedule_id)
    if not schedule:
        return {"success": False, "error": "Schedule not found"}
    
    success = _execute_schedule(schedule)
    _update_schedule_after_run(schedule_id, success)
    
    return {
        "success": success,
        "schedule_id": schedule_id,
        "schedule_name": schedule.get("name")
    }


def register(register_hook):
    """
    Enregistrement add-on Scheduler.
    
    Le daemon de scheduling n'est pas démarré automatiquement.
    Utiliser start_daemon() pour le démarrer, ou via le Dashboard.
    
    Types de schedules supportés:
    - cron: Expression cron (ex: "0 9 * * 1-5" pour 9h du lundi au vendredi)
    - interval: Intervalle en minutes
    - daily: Heure quotidienne (HH:MM)
    - weekly: Jour et heure de la semaine
    """
    import logging
    logger = logging.getLogger("addon-scheduler")
    
    # Charger les schedules existants
    schedules = _load_schedules()
    enabled_count = sum(1 for s in schedules if s.get("enabled"))
    
    logger.debug(f"Addon-scheduler initialisé - {len(schedules)} schedules ({enabled_count} actifs)")


# Alias de compatibilité pour les tests
_SCHEDULE_PATH = _SCHEDULES_FILE


def _load_schedule() -> Optional[Dict]:
    """Charge un schedule (alias de compatibilité)."""
    if not _SCHEDULE_PATH.exists():
        return None
    schedules = _load_schedules()
    return schedules[0] if schedules else None


# Export
__all__ = [
    "get_schedules",
    "get_schedule",
    "create_schedule",
    "update_schedule",
    "delete_schedule",
    "start_daemon",
    "stop_daemon",
    "is_daemon_running",
    "get_daemon_status",
    "run_schedule_now",
    "register"
]
