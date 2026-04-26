"""
Site config management routes and data functions.

Extracted from __init__.py (task 4.5) — handles /api/configs/* and /api/config/* endpoints.
"""

import json
import logging
import re
from datetime import datetime as _dt
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Configuration — set by init()
# ---------------------------------------------------------------------------

_state: Dict[str, Any] = {
    "configs_dir": Path("."),
    "base_dir": Path("."),
    "logger": logging.getLogger("dashboard"),
    "send_json": None,
    "cache_get": None,
    "cache_invalidate": None,
}


def init(*, configs_dir: Path, base_dir: Path, logger: logging.Logger,
         send_json, cache_get, cache_invalidate):
    """Initialize config routes with configuration from the main module."""
    _state["configs_dir"] = configs_dir
    _state["base_dir"] = base_dir
    _state["logger"] = logger
    _state["send_json"] = send_json
    _state["cache_get"] = cache_get
    _state["cache_invalidate"] = cache_invalidate


# ---------------------------------------------------------------------------
# Data Functions
# ---------------------------------------------------------------------------

def list_configs_uncached() -> List[Dict[str, Any]]:
    """List all config files with their details (disk read)."""
    configs_dir = _state["configs_dir"]
    base_dir = _state["base_dir"]
    configs = []
    if not configs_dir.exists():
        return configs

    for f in configs_dir.glob("*.json"):
        if f.name.startswith("_merged"):
            continue
        config_info = {
            "name": f.name,
            "path": str(f.relative_to(base_dir)),
            "size": f.stat().st_size,
            "modified": _dt.fromtimestamp(f.stat().st_mtime).isoformat(),
            "domains": [],
            "phases_count": 0,
        }

        try:
            with open(f, "r", encoding="utf-8") as cf:
                content = json.load(cf)
                config_info["domains"] = content.get("domains", [])
                phases_order = content.get("phases_order", [])
                injection_phases = content.get("injection_phases", {})
                if phases_order:
                    config_info["phases_count"] = len(phases_order)
                elif injection_phases:
                    config_info["phases_count"] = len(injection_phases)
        except Exception as e:
            _state["logger"].debug(f"list_configs: failed to read {f.name}: {e}")

        configs.append(config_info)

    return sorted(configs, key=lambda x: x["name"])


def list_configs() -> List[Dict[str, Any]]:
    """List all config files — with TTL cache 60s."""
    return _state["cache_get"]("configs_list", ttl=60.0, loader=list_configs_uncached)


def get_config_content(config_name: str) -> Optional[Dict]:
    """Load config content (with path traversal guard)."""
    configs_dir = _state["configs_dir"]
    if not re.match(r'^[\w\-\.]+\.json$', config_name):
        _state["logger"].warning(
            f"Invalid config name rejected: {config_name!r}")
        return None
    try:
        path = (configs_dir / config_name).resolve()
        if not path.is_relative_to(configs_dir.resolve()):
            _state["logger"].warning(
                f"Path traversal attempt in get_config_content: {config_name!r}")
            return None
    except (ValueError, OSError):
        return None
    if path.exists() and path.suffix == ".json":
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def save_config_content(config_name: str, content: Dict) -> bool:
    """Save config content to disk."""
    path = _state["configs_dir"] / config_name
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        _state["cache_invalidate"]("configs_list")
        return True
    except Exception:
        pass
    return False


def create_config(name: str, content: Dict) -> Dict[str, Any]:
    """Create a new config file."""
    path = _state["configs_dir"] / name
    if path.exists():
        return {"error": "Config already exists"}
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        return {"success": True, "name": name}
    except Exception as e:
        return {"error": str(e)}


# ---------------------------------------------------------------------------
# Route Handlers
# ---------------------------------------------------------------------------

def handle_get_configs(handler: BaseHTTPRequestHandler):
    """GET /api/configs"""
    _state["send_json"](handler, {"configs": list_configs()})


def handle_get_config(handler: BaseHTTPRequestHandler, config_name: str):
    """GET /api/config/<name>"""
    send = _state["send_json"]
    content = get_config_content(config_name)
    if content:
        send(handler, {"content": content})
    else:
        send(handler, {"error": "Config not found"}, 404)


def handle_save_config(handler: BaseHTTPRequestHandler, config_name: str,
                       body: dict):
    """PUT /api/config/<name>"""
    send = _state["send_json"]
    content = body.get("content") if body else None
    if not content:
        send(handler, {"error": "No content"}, 400)
        return
    if save_config_content(config_name, content):
        send(handler, {"status": "saved", "name": config_name})
    else:
        send(handler, {"error": "Cannot save config"}, 500)
