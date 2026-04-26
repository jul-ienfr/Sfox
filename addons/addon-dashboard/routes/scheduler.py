"""
Scheduler & schedules routes and data functions.

Extracted from __init__.py (task 4.9) — handles /api/scheduler/* and /api/schedules/* endpoints.
"""

import json
import logging
import time
import uuid
from datetime import datetime as _dt
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import unquote

# ---------------------------------------------------------------------------
# Configuration — set by init()
# ---------------------------------------------------------------------------

_state: Dict[str, Any] = {
    "base_dir": Path("."),
    "schedules_file": Path("data/schedules.json"),
    "logger": logging.getLogger("dashboard"),
    "send_json": None,
    "cache_get": None,
    "cache_invalidate": None,
    "save_json_atomic": None,
}


def init(
    *,
    base_dir: Path,
    schedules_file: Path,
    logger: logging.Logger,
    send_json: Callable,
    cache_get: Callable,
    cache_invalidate: Callable,
    save_json_atomic: Callable,
):
    """Initialize scheduler routes with configuration from the main module."""
    _state["base_dir"] = base_dir
    _state["schedules_file"] = schedules_file
    _state["logger"] = logger
    _state["send_json"] = send_json
    _state["cache_get"] = cache_get
    _state["cache_invalidate"] = cache_invalidate
    _state["save_json_atomic"] = save_json_atomic


# ---------------------------------------------------------------------------
# Data functions
# ---------------------------------------------------------------------------

def load_schedules_data_uncached() -> dict:
    """Load all scheduler data from the JSON file."""
    sfile = _state["schedules_file"]
    if not sfile.exists():
        return {"scheduler_enabled": True, "schedules": [], "tasks": []}
    try:
        with open(sfile, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "scheduler_enabled": data.get("scheduler_enabled", True),
                "max_concurrent": data.get("max_concurrent", 3),
                "schedules": data.get("schedules", []),
                "tasks": data.get("tasks", []),
            }
    except Exception as e:
        _state["logger"].warning(f"load_schedules_data: failed to read {sfile}: {e}")
        return {"scheduler_enabled": True, "schedules": [], "tasks": []}


def load_schedules_data() -> dict:
    """Load all scheduler data — cached with TTL 10s."""
    return _state["cache_get"]("schedules_data", ttl=10.0, loader=load_schedules_data_uncached)


def load_schedules() -> list:
    """Load schedules list (backward compat)."""
    return load_schedules_data().get("schedules", [])


def save_schedules_data(data: dict) -> bool:
    """Save all scheduler data (atomic write)."""
    _state["cache_invalidate"]("schedules_data")
    return _state["save_json_atomic"](_state["schedules_file"], data)


def save_schedules(schedules: list) -> bool:
    """Save schedules list (backward compat) — delegates to save_schedules_data for atomicity."""
    try:
        current_data = load_schedules_data()
        current_data["schedules"] = schedules
        return save_schedules_data(current_data)
    except Exception as _e:
        _state["logger"].warning(f"save_schedules: failed: {_e}")
        return False


# ---------------------------------------------------------------------------
# GET route handlers (HTTP responses via send_json)
# ---------------------------------------------------------------------------

def handle_get_schedules_list(handler: BaseHTTPRequestHandler):
    """GET /api/schedules/list"""
    schedules = load_schedules()
    _state["send_json"](handler, {"schedules": schedules})


def handle_get_schedule_by_id(handler: BaseHTTPRequestHandler, path_part: str):
    """GET /api/schedules/{id}"""
    schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
    schedules = load_schedules()
    for schedule in schedules:
        if schedule.get("id") == schedule_id:
            _state["send_json"](handler, schedule)
            return
    _state["send_json"](handler, {"error": "Schedule not found"}, 404)


def handle_get_scheduler_config(handler: BaseHTTPRequestHandler):
    """GET /api/scheduler/config"""
    data = load_schedules_data()
    _state["send_json"](handler, {
        "config": {
            "active": data.get("scheduler_enabled", True),
            "max_concurrent": data.get("max_concurrent", 3),
        }
    })


def handle_get_scheduler_tasks(handler: BaseHTTPRequestHandler):
    """GET /api/scheduler/tasks"""
    schedules = load_schedules()
    tasks = []
    for s in schedules:
        tasks.append({
            "id": s.get("id", s.get("name", "task")),
            "name": s.get("name", "Tâche"),
            "action_type": s.get("type", "checkout"),
            "schedule_type": s.get("schedule_type", "once"),
            "active": s.get("enabled", True),
            "paused": False,
            "next_run": s.get("next_run"),
            "last_run": s.get("last_run"),
            "run_count": s.get("run_count", 0),
            "cron": s.get("cron"),
            "interval": s.get("interval"),
        })
    _state["send_json"](handler, {"tasks": tasks})


def handle_get_scheduler_history(handler: BaseHTTPRequestHandler):
    """GET /api/scheduler/history"""
    try:
        sched_data = load_schedules_data()
        schedules = sched_data.get("schedules", [])
        history = []
        for s in schedules:
            if s.get("last_run"):
                history.append({
                    "id": s.get("id", s.get("name", "task")),
                    "name": s.get("name", "Tâche"),
                    "last_run": s.get("last_run"),
                    "run_count": s.get("run_count", 0),
                    "status": s.get("last_status", "unknown"),
                    "type": s.get("type", "checkout"),
                })
        _state["send_json"](handler, {"history": history})
    except Exception as _e:
        _state["logger"].warning(f"handle_get_scheduler_history: {_e}")
        _state["send_json"](handler, {"history": []})


def handle_get_scheduler_waits(handler: BaseHTTPRequestHandler):
    """GET /api/scheduler/waits"""
    try:
        sched_data = load_schedules_data()
        schedules = sched_data.get("schedules", [])
        waits = []
        for s in schedules:
            if s.get("enabled", True) and s.get("next_run"):
                waits.append({
                    "id": s.get("id", s.get("name", "task")),
                    "name": s.get("name", "Tâche"),
                    "next_run": s.get("next_run"),
                    "schedule_type": s.get("schedule_type", "once"),
                    "type": s.get("type", "checkout"),
                })
        _state["send_json"](handler, {"waits": waits})
    except Exception as _e:
        _state["logger"].warning(f"handle_get_scheduler_waits: {_e}")
        _state["send_json"](handler, {"waits": []})


# ---------------------------------------------------------------------------
# POST route handlers
# ---------------------------------------------------------------------------

def handle_post_scheduler_toggle(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/scheduler/toggle"""
    active = body.get("active", True) if body else True
    schedules_data = load_schedules_data()
    schedules_data["scheduler_enabled"] = active
    save_schedules_data(schedules_data)
    _state["send_json"](handler, {"success": True, "active": active})


_TASK_ALLOWED_FIELDS = {
    "id", "name", "action_type", "schedule_type", "cron", "interval",
    "active", "paused", "next_run", "last_run", "run_count", "config",
}

def handle_post_scheduler_tasks(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/scheduler/tasks — create a new scheduler task."""
    raw = body if body else {}
    # Whitelist fields to prevent mass assignment
    task: Dict[str, Any] = {k: v for k, v in raw.items() if k in _TASK_ALLOWED_FIELDS}
    task["id"] = task.get("id", f"task_{int(time.time())}")
    task["created_at"] = _dt.now().isoformat()
    schedules_data = load_schedules_data()
    # Guard: ensure "tasks" is a list (could be None if JSON was corrupted)
    if not isinstance(schedules_data.get("tasks"), list):
        schedules_data["tasks"] = []
    schedules_data["tasks"].append(task)
    save_schedules_data(schedules_data)
    _state["send_json"](handler, {"success": True, "task": task})


def handle_post_schedules_create(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/schedules/create — create a new schedule."""
    if not body:
        _state["send_json"](handler, {"error": "No data"}, 400)
        return

    schedules = load_schedules()
    new_schedule = {
        "id": str(uuid.uuid4()),
        "name": body.get("name", "Nouveau schedule"),
        "profile": body.get("profile"),
        "url": body.get("url"),
        "config": body.get("config"),
        "schedule_type": body.get("schedule_type", "once"),
        "schedule_time": body.get("schedule_time"),
        "enabled": body.get("enabled", True),
        "created_at": _dt.now().isoformat(),
        "last_run": None,
    }

    schedules.append(new_schedule)
    if save_schedules(schedules):
        _state["send_json"](handler, new_schedule)
    else:
        _state["send_json"](handler, {"error": "Cannot save schedule"}, 500)


# ---------------------------------------------------------------------------
# DELETE route handlers
# ---------------------------------------------------------------------------

def handle_delete_schedule(handler: BaseHTTPRequestHandler, path_part: str):
    """DELETE /api/schedules/{id}"""
    schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
    schedules = load_schedules()

    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            schedules.pop(i)
            if save_schedules(schedules):
                _state["send_json"](handler, {"status": "deleted", "id": schedule_id})
            else:
                _state["send_json"](handler, {"error": "Cannot save"}, 500)
            return

    _state["send_json"](handler, {"error": "Schedule not found"}, 404)


# ---------------------------------------------------------------------------
# PUT route handlers
# ---------------------------------------------------------------------------

def handle_put_schedule(handler: BaseHTTPRequestHandler, path_part: str, body: dict):
    """PUT /api/schedules/{id}"""
    schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
    schedules = load_schedules()

    for i, schedule in enumerate(schedules):
        if schedule.get("id") == schedule_id:
            if body:
                schedule.update({
                    "name": body.get("name", schedule.get("name")),
                    "profile": body.get("profile", schedule.get("profile")),
                    "url": body.get("url", schedule.get("url")),
                    "config": body.get("config", schedule.get("config")),
                    "schedule_type": body.get("schedule_type", schedule.get("schedule_type")),
                    "schedule_time": body.get("schedule_time", schedule.get("schedule_time")),
                    "enabled": body.get("enabled", schedule.get("enabled")),
                    "updated_at": _dt.now().isoformat(),
                })
                schedules[i] = schedule

                if save_schedules(schedules):
                    _state["send_json"](handler, schedule)
                else:
                    _state["send_json"](handler, {"error": "Cannot save"}, 500)
            else:
                _state["send_json"](handler, {"error": "No data"}, 400)
            return

    _state["send_json"](handler, {"error": "Schedule not found"}, 404)
