#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Recorder : Gestion des sessions d'enregistrement Site Recorder.
Interface pour lancer, gérer et convertir les sessions en configurations.
"""

import json
import logging
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-recorder")
_RECORDINGS_DIR = _BASE_DIR / "recordings"
_CONFIGS_DIR = _BASE_DIR / "site_configs"
_PROFILES_DIR = _BASE_DIR / "profiles"
_SRC_DIR = _BASE_DIR / "src"
_config: Dict[str, Any] = {}

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "recordings_dir": "recordings",
    "auto_cleanup_days": 30,
    "max_sessions": 100,
    "default_device": "desktop",
    "default_browser": "camoufox"
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration."""
    global _config
    config_path = _BASE_DIR / "data" / "addon_recorder_config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                _config = {**DEFAULT_CONFIG, **json.load(f)}
        except Exception:
            _config = DEFAULT_CONFIG.copy()
    else:
        _config = DEFAULT_CONFIG.copy()
    return _config


def _save_config(config: Dict[str, Any]) -> bool:
    """Sauvegarde la configuration."""
    global _config
    config_path = _BASE_DIR / "data" / "addon_recorder_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config recorder: {e}")
        return False


# ========== Gestion des sessions ==========

def list_sessions() -> List[Dict[str, Any]]:
    """Liste toutes les sessions d'enregistrement."""
    sessions = []
    
    if not _RECORDINGS_DIR.exists():
        return sessions
    
    for folder in sorted(_RECORDINGS_DIR.iterdir(), reverse=True):
        if folder.is_dir():
            session_file = folder / "session.json"
            if session_file.exists():
                try:
                    with open(session_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    
                    # Vérifier si une config a été générée
                    site = data.get("site", "unknown")
                    has_config = any(_CONFIGS_DIR.glob(f"*{site}*.json"))
                    
                    sessions.append({
                        "folder": folder.name,
                        "site": site,
                        "url": data.get("url", ""),
                        "date": data.get("session_date", ""),
                        "duration": data.get("duration_seconds", 0),
                        "events_count": len(data.get("events", [])),
                        "profile": data.get("profile_used"),
                        "device_type": data.get("device_type", "desktop"),
                        "browser_type": data.get("browser_type", "camoufox"),
                        "has_config": has_config,
                        "notes": data.get("notes", "")
                    })
                except Exception as e:
                    _logger.warning(f"Erreur lecture session {folder}: {e}")
    
    return sessions


def get_session(folder_name: str) -> Optional[Dict[str, Any]]:
    """Récupère les détails complets d'une session."""
    session_file = _RECORDINGS_DIR / folder_name / "session.json"
    
    if not session_file.exists():
        return None
    
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        data["folder"] = folder_name
        
        # Ajouter les fichiers associés
        folder_path = _RECORDINGS_DIR / folder_name
        data["files"] = {
            "session": str(session_file),
            "screenshots": [str(f) for f in folder_path.glob("*.png")],
            "videos": [str(f) for f in folder_path.glob("*.webm")]
        }
        
        return data
    except Exception as e:
        _logger.error(f"Erreur lecture session {folder_name}: {e}")
        return None


def delete_session(folder_name: str) -> Dict[str, Any]:
    """Supprime une session d'enregistrement."""
    folder_path = _RECORDINGS_DIR / folder_name
    
    if not folder_path.exists():
        return {"success": False, "error": "Session not found"}
    
    try:
        shutil.rmtree(folder_path)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def update_session_notes(folder_name: str, notes: str) -> Dict[str, Any]:
    """Met à jour les notes d'une session."""
    session_file = _RECORDINGS_DIR / folder_name / "session.json"
    
    if not session_file.exists():
        return {"success": False, "error": "Session not found"}
    
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        data["notes"] = notes
        data["notes_updated_at"] = datetime.now().isoformat()
        
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ========== Lancement du recorder ==========

def start_recording(
    url: str,
    profile: str = None,
    device: str = "desktop",
    browser: str = "camoufox"
) -> Dict[str, Any]:
    """Lance un nouvel enregistrement Site Recorder."""
    try:
        # Construire la commande
        script_path = _BASE_DIR / "scripts" / "run_site_recorder.py"
        
        if not script_path.exists():
            # Fallback sur le module directement
            script_path = _SRC_DIR / "site_recorder.py"
        
        cmd = [sys.executable, str(script_path), url]
        
        if profile:
            cmd.extend(["--profile", profile])
        if device:
            cmd.extend(["--device", device])
        
        # Lancer en subprocess détaché
        process = subprocess.Popen(
            cmd,
            cwd=str(_BASE_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True
        )
        
        return {
            "success": True,
            "pid": process.pid,
            "message": f"Recording started for {url}"
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def stop_recording(pid: int) -> Dict[str, Any]:
    """Arrête un enregistrement en cours."""
    try:
        import signal
        import os
        os.kill(pid, signal.SIGTERM)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ========== Conversion en config ==========

def convert_to_config(
    folder_name: str,
    config_name: str = None,
    template: str = "auto"
) -> Dict[str, Any]:
    """Convertit une session en configuration site."""
    session = get_session(folder_name)
    
    if not session:
        return {"success": False, "error": "Session not found"}
    
    try:
        # Importer le convertisseur
        sys.path.insert(0, str(_SRC_DIR))
        from auto_to_site_config import convert_auto_to_site_config
        
        # Générer le nom de config
        if not config_name:
            site = session.get("site", "unknown")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            config_name = f"{site}_{timestamp}"
        
        # Chemin de sortie
        output_path = _CONFIGS_DIR / f"{config_name}.json"
        
        # Convertir
        session_file = _RECORDINGS_DIR / folder_name / "session.json"
        convert_auto_to_site_config(str(session_file), str(output_path))
        
        return {
            "success": True,
            "config_name": config_name,
            "config_path": str(output_path)
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_conversion_preview(folder_name: str) -> Dict[str, Any]:
    """Génère un aperçu de la config qui serait générée."""
    session = get_session(folder_name)
    
    if not session:
        return {"error": "Session not found"}
    
    events = session.get("events", [])
    
    # Extraire les steps principaux
    steps = []
    for event in events:
        if event.get("type") in ("click", "fill", "select"):
            steps.append({
                "action": event.get("type"),
                "selector": event.get("selector"),
                "value": event.get("value", "")[:50] if event.get("value") else None
            })
    
    return {
        "site": session.get("site"),
        "url": session.get("url"),
        "steps_count": len(steps),
        "steps_preview": steps[:20],  # Premiers 20 steps
        "events_count": len(events),
        "device_type": session.get("device_type"),
        "estimated_fields": {
            "selectors": len([s for s in steps if s.get("selector")]),
            "inputs": len([s for s in steps if s.get("action") == "fill"]),
            "clicks": len([s for s in steps if s.get("action") == "click"])
        }
    }


# ========== Mode Hybride (#8) ==========

_HYBRID_SESSIONS_DIR = _DATA_DIR / "hybrid_sessions"


def start_hybrid(
    url: str,
    profile: str = None,
    device_key: str = None,
    session_id: str = None
) -> Dict[str, Any]:
    """Lance un checkout hybride (apprentissage sur blocage)."""
    try:
        script_path = _SRC_DIR / "hybrid_checkout.py"
        if not script_path.exists():
            return {"success": False, "error": "hybrid_checkout.py introuvable"}

        cmd = [sys.executable, str(script_path)]

        # Generer un session_id si non fourni pour pouvoir le retourner au frontend
        import os
        import uuid
        if not session_id:
            session_id = str(uuid.uuid4())

        env = os.environ.copy()
        env["HYBRID_URL"] = url
        env["HYBRID_SESSION_ID"] = session_id
        if profile:
            env["HYBRID_PROFILE"] = profile
        if device_key:
            env["HYBRID_DEVICE_KEY"] = device_key

        creation_flags = 0
        if sys.platform == "win32":
            creation_flags = subprocess.CREATE_NEW_CONSOLE

        process = subprocess.Popen(
            cmd,
            cwd=str(_BASE_DIR),
            env=env,
            creationflags=creation_flags,
            start_new_session=(sys.platform != "win32"),
        )

        return {
            "success": True,
            "pid": process.pid,
            "session_id": session_id,
            "message": f"Hybrid checkout started for {url}",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_hybrid_status(session_id: str = None) -> Dict[str, Any]:
    """Retourne le statut de la session hybride en cours."""
    if not _HYBRID_SESSIONS_DIR.exists():
        return {"active": False, "sessions": []}

    sessions = []
    for p in sorted(_HYBRID_SESSIONS_DIR.glob("*.json"), reverse=True):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            if session_id and data.get("session_id") != session_id:
                continue
            sessions.append({
                "session_id": data.get("session_id"),
                "domain": data.get("domain"),
                "status": data.get("status"),
                "started_at": data.get("started_at"),
                "last_update": data.get("last_update"),
                "learned_count": len(data.get("learned_items", [])),
                "removed_count": len(data.get("steps_to_remove", [])),
                "diagnostics_count": len(data.get("diagnostics", [])),
            })
        except (json.JSONDecodeError, OSError):
            continue

    active = any(s["status"] == "in_progress" for s in sessions)
    return {"active": active, "sessions": sessions[:10]}


def get_hybrid_session(session_id: str) -> Optional[Dict[str, Any]]:
    """Retourne les details complets d'une session hybride."""
    session_file = _HYBRID_SESSIONS_DIR / f"{session_id}.json"
    if not session_file.exists():
        return None
    try:
        with open(session_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


# ========== Stats ==========

def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques des sessions."""
    sessions = list_sessions()
    
    total = len(sessions)
    converted = sum(1 for s in sessions if s.get("has_config"))
    
    # Durée totale et moyenne
    durations = [s.get("duration", 0) for s in sessions]
    total_duration = sum(durations)
    avg_duration = total_duration / total if total > 0 else 0
    
    # Events totaux
    total_events = sum(s.get("events_count", 0) for s in sessions)
    
    # Par device type
    by_device = {}
    for session in sessions:
        device = session.get("device_type", "unknown")
        by_device[device] = by_device.get(device, 0) + 1
    
    return {
        "total_sessions": total,
        "converted": converted,
        "not_converted": total - converted,
        "conversion_rate": round(converted / total * 100, 1) if total > 0 else 0,
        "total_events": total_events,
        "avg_events_per_session": round(total_events / total, 1) if total > 0 else 0,
        "total_duration_seconds": total_duration,
        "avg_duration_seconds": round(avg_duration, 1),
        "by_device": by_device
    }


def cleanup_old_sessions(days: int = None) -> Dict[str, Any]:
    """Supprime les sessions plus anciennes que X jours."""
    config = _load_config()
    days = days or config.get("auto_cleanup_days", 30)
    
    cutoff = datetime.now().timestamp() - (days * 24 * 60 * 60)
    deleted = 0
    
    sessions = list_sessions()
    for session in sessions:
        folder = session.get("folder")
        folder_path = _RECORDINGS_DIR / folder
        
        # Utiliser la date de modification du dossier
        if folder_path.exists():
            mtime = folder_path.stat().st_mtime
            if mtime < cutoff:
                try:
                    shutil.rmtree(folder_path)
                    deleted += 1
                except Exception:
                    pass
    
    return {"deleted": deleted}


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("recorder", __name__, url_prefix="/api/recorder")
    
    @bp.route("/sessions", methods=["GET"])
    def api_list():
        return jsonify(list_sessions())
    
    @bp.route("/sessions/<folder>", methods=["GET"])
    def api_get(folder):
        session = get_session(folder)
        if session:
            return jsonify(session)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/sessions/<folder>", methods=["DELETE"])
    def api_delete(folder):
        result = delete_session(folder)
        return jsonify(result)
    
    @bp.route("/sessions/<folder>/notes", methods=["PUT"])
    def api_update_notes(folder):
        data = request.get_json() or {}
        result = update_session_notes(folder, data.get("notes", ""))
        return jsonify(result)
    
    @bp.route("/start", methods=["POST"])
    def api_start():
        data = request.get_json() or {}
        result = start_recording(
            url=data.get("url", ""),
            profile=data.get("profile"),
            device=data.get("device", "desktop"),
            browser=data.get("browser", "camoufox")
        )
        return jsonify(result)
    
    @bp.route("/stop/<int:pid>", methods=["POST"])
    def api_stop(pid):
        result = stop_recording(pid)
        return jsonify(result)
    
    @bp.route("/convert", methods=["POST"])
    def api_convert():
        data = request.get_json() or {}
        result = convert_to_config(
            folder_name=data.get("folder"),
            config_name=data.get("config_name"),
            template=data.get("template", "auto")
        )
        return jsonify(result)
    
    @bp.route("/preview/<folder>", methods=["GET"])
    def api_preview(folder):
        return jsonify(get_conversion_preview(folder))
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        return jsonify(get_stats())
    
    @bp.route("/cleanup", methods=["POST"])
    def api_cleanup():
        data = request.get_json() or {}
        result = cleanup_old_sessions(data.get("days"))
        return jsonify(result)
    
    @bp.route("/config", methods=["GET"])
    def api_get_config():
        return jsonify(_load_config())

    @bp.route("/config", methods=["POST"])
    def api_save_config():
        data = request.get_json() or {}
        success = _save_config(data)
        return jsonify({"success": success})

    # ---- Routes Hybrid (#8) ----

    @bp.route("/hybrid/start", methods=["POST"])
    def api_hybrid_start():
        data = request.get_json() or {}
        result = start_hybrid(
            url=data.get("url", ""),
            profile=data.get("profile"),
            device_key=data.get("device_key"),
            session_id=data.get("session_id"),
        )
        return jsonify(result)

    @bp.route("/hybrid/status", methods=["GET"])
    def api_hybrid_status():
        sid = request.args.get("session_id")
        return jsonify(get_hybrid_status(sid))

    @bp.route("/hybrid/session/<session_id>", methods=["GET"])
    def api_hybrid_session(session_id):
        session = get_hybrid_session(session_id)
        if session:
            return jsonify(session)
        return jsonify({"error": "Not found"}), 404

    @bp.route("/hybrid/stop/<int:pid>", methods=["POST"])
    def api_hybrid_stop(pid):
        result = stop_recording(pid)
        return jsonify(result)

    # ---- Routes Hybrid Reports (#31) ----

    @bp.route("/hybrid/reports", methods=["GET"])
    def api_hybrid_reports():
        """Liste les rapports de sessions hybrides (#31)."""
        reports_dir = _DATA_DIR / "hybrid_reports"
        if not reports_dir.exists():
            return jsonify({"reports": []})
        reports = []
        for p in sorted(reports_dir.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                reports.append({
                    "filename": p.name,
                    "domain": data.get("domain", ""),
                    "session_id": data.get("session_id", ""),
                    "status": data.get("status", ""),
                    "ended_at": data.get("ended_at", ""),
                    "stats": data.get("stats", {}),
                })
            except (json.JSONDecodeError, OSError):
                continue
        return jsonify({"reports": reports})

    @bp.route("/hybrid/reports/<filename>", methods=["GET"])
    def api_hybrid_report_detail(filename):
        """Retourne le detail d'un rapport de session hybride (#31)."""
        reports_dir = _DATA_DIR / "hybrid_reports"
        # Securite: empecher path traversal
        safe_name = Path(filename).name
        path = reports_dir / safe_name
        if not path.exists() or not path.suffix == ".json":
            return jsonify({"error": "Not found"}), 404
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return jsonify(data)
        except (json.JSONDecodeError, OSError) as e:
            return jsonify({"error": str(e)}), 500

except ImportError:
    bp = None


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    # Cet addon n'a pas de hooks à enregistrer
    pass
