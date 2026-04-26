"""
Profile management routes and data functions.

Extracted from __init__.py (task 4.4) — handles /api/profiles/* endpoints.
"""

import json
import logging
import shutil
from datetime import datetime as _dt
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote

# ---------------------------------------------------------------------------
# Configuration — set by init()
# ---------------------------------------------------------------------------

_state: Dict[str, Any] = {
    "profiles_dir": Path("."),
    "base_dir": Path("."),
    "logger": logging.getLogger("dashboard"),
    "load_addon_module": None,  # Callable to load addons dynamically
    "send_json": None,          # _send_json_response
}


def init(*, profiles_dir: Path, base_dir: Path, logger: logging.Logger,
         load_addon_module, send_json):
    """Initialize profile routes with configuration from the main module."""
    _state["profiles_dir"] = profiles_dir
    _state["base_dir"] = base_dir
    _state["logger"] = logger
    _state["load_addon_module"] = load_addon_module
    _state["send_json"] = send_json


# ---------------------------------------------------------------------------
# Data Functions
# ---------------------------------------------------------------------------

def list_profiles() -> List[Dict[str, Any]]:
    """List all available profiles with their details."""
    profiles_dir = _state["profiles_dir"]
    try:
        profiles_addon = _state["load_addon_module"]("addon-profiles-manager")
        return profiles_addon.list_profiles()
    except Exception as e:
        _state["logger"].warning(f"Fallback profiles list: {e}")

    profiles = []
    if not profiles_dir.exists():
        return profiles

    for item in profiles_dir.iterdir():
        if item.is_dir() and (item / "metadata.json").exists():
            profile_info = {
                "name": item.name,
                "path": str(item.relative_to(_state["base_dir"])),
                "created": _dt.fromtimestamp(item.stat().st_ctime).isoformat(),
            }

            identity = None
            identity_file = item / "identity.json"
            metadata_file = item / "metadata.json"

            if identity_file.exists():
                try:
                    with open(identity_file, "r", encoding="utf-8") as f:
                        identity = json.load(f)
                except Exception:
                    pass

            if not identity and metadata_file.exists():
                try:
                    with open(metadata_file, "r", encoding="utf-8") as f:
                        metadata = json.load(f)
                        identity = metadata.get("identity", {})
                except Exception:
                    pass

            if identity:
                profile_info["identity"] = identity
                profile_info["email"] = identity.get("email", "")
                profile_info["first_name"] = identity.get("first_name", "")
                profile_info["last_name"] = identity.get("last_name", "")

            profiles.append(profile_info)

    return sorted(profiles, key=lambda x: x["name"])


def get_profile_details(profile_name: str) -> Optional[Dict]:
    """Get full details for a profile (with path traversal guard)."""
    profiles_dir = _state["profiles_dir"]
    try:
        profiles_addon = _state["load_addon_module"]("addon-profiles-manager")
        return profiles_addon.get_profile(profile_name)
    except Exception as e:
        _state["logger"].warning(f"Fallback profile details: {e}")

    # Fallback local — path traversal guard
    try:
        profile_path = (profiles_dir / profile_name).resolve()
        if not profile_path.is_relative_to(profiles_dir.resolve()):
            _state["logger"].warning(
                f"Path traversal attempt in get_profile_details: {profile_name!r}")
            return None
    except (ValueError, OSError):
        return None
    if not profile_path.exists():
        return None

    details = {
        "name": profile_name,
        "path": str(profile_path.relative_to(_state["base_dir"])),
        "identity": None,
        "fingerprint": None,
        "files": [],
    }

    identity_file = profile_path / "identity.json"
    metadata_file = profile_path / "metadata.json"

    if identity_file.exists():
        try:
            with open(identity_file, "r", encoding="utf-8") as f:
                details["identity"] = json.load(f)
        except Exception:
            pass

    if not details["identity"] and metadata_file.exists():
        try:
            with open(metadata_file, "r", encoding="utf-8") as f:
                metadata = json.load(f)
                details["identity"] = metadata.get("identity", {})
                if "payment" in metadata:
                    details["payment"] = metadata["payment"]
        except Exception:
            pass

    fingerprint_file = profile_path / "fingerprint.json"
    if fingerprint_file.exists():
        try:
            with open(fingerprint_file, "r", encoding="utf-8") as f:
                details["fingerprint"] = json.load(f)
        except Exception:
            pass

    for f in profile_path.rglob("*"):
        if f.is_file():
            details["files"].append({
                "name": f.name,
                "path": str(f.relative_to(profile_path)),
                "size": f.stat().st_size,
            })

    return details


def save_profile_identity(profile_name: str, identity: Dict) -> bool:
    """Save identity.json for a profile."""
    profile_path = _state["profiles_dir"] / profile_name
    if not profile_path.exists():
        profile_path.mkdir(parents=True, exist_ok=True)

    identity_file = profile_path / "identity.json"
    try:
        with open(identity_file, "w", encoding="utf-8") as f:
            json.dump(identity, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def save_profile_full(profile_name: str, identity: Dict,
                      payment: Dict = None) -> bool:
    """Save full profile to metadata.json."""
    profile_path = _state["profiles_dir"] / profile_name
    if not profile_path.exists():
        profile_path.mkdir(parents=True, exist_ok=True)

    metadata_file = profile_path / "metadata.json"

    existing = {}
    if metadata_file.exists():
        try:
            with open(metadata_file, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            pass

    existing["identity"] = identity
    if payment:
        existing["payment"] = payment

    try:
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Route Handlers (called from do_GET / do_POST / do_PUT)
# ---------------------------------------------------------------------------

def handle_get_profiles(handler: BaseHTTPRequestHandler):
    """GET /api/profiles"""
    _state["send_json"](handler, {"profiles": list_profiles()})


def handle_get_profile(handler: BaseHTTPRequestHandler, profile_name: str):
    """GET /api/profile/<name>"""
    details = get_profile_details(profile_name)
    if details:
        _state["send_json"](handler, details)
    else:
        _state["send_json"](handler, {"error": "Profile not found"}, 404)


def handle_create_profile(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/profiles/create"""
    send = _state["send_json"]
    if not body:
        send(handler, {"error": "No data"}, 400)
        return

    profile_name = body.get("name")
    identity = body.get("identity", {})

    if not profile_name:
        send(handler, {"error": "Profile name required"}, 400)
        return

    profile_path = _state["profiles_dir"] / profile_name
    if profile_path.exists():
        send(handler, {"error": "Profile already exists"}, 400)
        return

    try:
        if identity:
            profile_path.mkdir(parents=True, exist_ok=True)
            save_profile_identity(profile_name, identity)
        else:
            try:
                from profile_manager import create_unified_profile
                create_unified_profile(profile_name, {})
            except Exception:
                profile_path.mkdir(parents=True, exist_ok=True)
                metadata_file = profile_path / "metadata.json"
                _meta = {"identity": {}, "payment": {}}
                with open(metadata_file, "w", encoding="utf-8") as f:
                    json.dump(_meta, f, ensure_ascii=False, indent=2)
        send(handler, {"status": "created", "name": profile_name})
    except Exception as e:
        send(handler, {"error": str(e)}, 500)


def handle_duplicate_profile(handler: BaseHTTPRequestHandler,
                             profile_name: str, body: dict):
    """POST /api/profile/<name>/duplicate"""
    send = _state["send_json"]
    new_name = body.get("new_name") if body else None

    if not new_name:
        send(handler, {"error": "new_name required"}, 400)
        return

    source_path = _state["profiles_dir"] / profile_name
    dest_path = _state["profiles_dir"] / new_name

    if not source_path.exists():
        send(handler, {"error": "Source profile not found"}, 404)
        return
    if dest_path.exists():
        send(handler, {"error": "Destination already exists"}, 400)
        return

    try:
        shutil.copytree(source_path, dest_path)
        send(handler, {"status": "duplicated", "name": new_name})
    except Exception as e:
        send(handler, {"error": str(e)}, 500)


def handle_update_profile(handler: BaseHTTPRequestHandler,
                          profile_name: str, body: dict):
    """PUT /api/profile/<name>"""
    send = _state["send_json"]
    identity = body.get("identity") if body else None
    payment = body.get("payment") if body else None

    if not identity:
        send(handler, {"error": "No identity data"}, 400)
        return

    if save_profile_full(profile_name, identity, payment):
        send(handler, {"status": "saved", "profile": profile_name})
    else:
        send(handler, {"error": "Cannot save profile"}, 500)
