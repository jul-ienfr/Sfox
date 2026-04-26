#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Telemetry : envoi anonyme et optionnel de métriques.

Fonctionnalités:
- Opt-in explicite (désactivé par défaut)
- Envoi batch pour réduire les requêtes
- Fallback local si endpoint indisponible
- Métriques agrégées (pas de données personnelles)
- Support de plusieurs endpoints

Configuration:
- TELEMETRY_OPT_IN=1 ou data/addon_telemetry_config.json {"enabled": true}
- endpoint_url: URL de l'endpoint de télémétrie
"""

import os
import json
import ssl
import urllib.request
import urllib.error
import threading
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_telemetry_config.json"
_LOCAL_BUFFER_PATH = _DATA_DIR / "telemetry_buffer.jsonl"
_LOCAL_STATS_PATH = _DATA_DIR / "telemetry_local_stats.json"
_logger = setup_logger("addon-telemetry")

# Configuration
_config = {
    "enabled": False,
    "endpoint_url": "",
    "batch_size": 10,
    "batch_interval_seconds": 300,
    "include_version": True,
    "include_platform": True,
    "instance_id": None,  # Généré automatiquement
}

# Buffer pour envoi batch
_event_buffer: List[Dict] = []
_buffer_lock = threading.Lock()
_last_flush = datetime.now()


def _load_config():
    """Charge la configuration."""
    global _config
    
    # Variables d'environnement
    _config["enabled"] = os.environ.get("TELEMETRY_OPT_IN", "").strip() == "1"
    _config["endpoint_url"] = os.environ.get("TELEMETRY_ENDPOINT_URL", "").strip()
    
    # Fichier de config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                for key in _config:
                    if key in data:
                        _config[key] = data[key]
        except Exception:
            pass
    
    # Générer instance_id si nécessaire
    if not _config.get("instance_id"):
        _config["instance_id"] = _generate_instance_id()


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _generate_instance_id() -> str:
    """Génère un ID d'instance anonyme et stable."""
    try:
        # Utiliser le chemin du projet comme seed
        seed = str(_BASE_DIR)
        return hashlib.sha256(seed.encode()).hexdigest()[:16]
    except Exception:
        return "unknown"


def _get_platform_info() -> Dict[str, str]:
    """Récupère les infos plateforme de manière anonyme."""
    import platform
    return {
        "os": platform.system(),
        "python": platform.python_version()[:3]
    }


def _buffer_event(event_type: str, data: Dict = None):
    """Ajoute un événement au buffer."""
    _load_config()
    
    if not _config.get("enabled"):
        return
    
    event = {
        "type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "instance_id": _config.get("instance_id")
    }
    
    if _config.get("include_platform"):
        event["platform"] = _get_platform_info()
    
    if data:
        # Ne pas inclure de données personnelles
        safe_data = {}
        if "duration_ms" in data:
            safe_data["duration_ms"] = data["duration_ms"]
        if "phase_count" in data:
            safe_data["phase_count"] = data["phase_count"]
        if "success" in data:
            safe_data["success"] = data["success"]
        event["data"] = safe_data
    
    with _buffer_lock:
        _event_buffer.append(event)
        
        # Sauvegarder localement
        _save_to_local_buffer(event)
        
        # Vérifier si flush nécessaire
        if len(_event_buffer) >= _config.get("batch_size", 10):
            _flush_buffer_async()


def _save_to_local_buffer(event: Dict):
    """Sauvegarde un événement dans le buffer local."""
    try:
        _LOCAL_BUFFER_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_LOCAL_BUFFER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _flush_buffer_async():
    """Lance le flush du buffer en arrière-plan."""
    thread = threading.Thread(target=_flush_buffer, daemon=True)
    thread.start()


def _flush_buffer():
    """Envoie les événements bufferisés à l'endpoint."""
    global _event_buffer, _last_flush
    
    _load_config()
    
    if not _config.get("enabled") or not _config.get("endpoint_url"):
        return
    
    with _buffer_lock:
        if not _event_buffer:
            return
        
        events_to_send = _event_buffer.copy()
        _event_buffer = []
    
    try:
        payload = {
            "events": events_to_send,
            "batch_timestamp": datetime.now(timezone.utc).isoformat(),
            "count": len(events_to_send)
        }
        
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            _config["endpoint_url"],
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "User-Agent": "CamoufoxOptimizer/Telemetry"
            }
        )
        
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, timeout=10, context=ctx)
        
        _last_flush = datetime.now()
        
        # Nettoyer le buffer local après envoi réussi
        _clear_local_buffer()
        
    except Exception:
        # En cas d'échec, les événements restent dans le buffer local
        with _buffer_lock:
            _event_buffer = events_to_send + _event_buffer


def _clear_local_buffer():
    """Nettoie le buffer local après envoi réussi."""
    try:
        if _LOCAL_BUFFER_PATH.exists():
            _LOCAL_BUFFER_PATH.write_text("")
    except Exception:
        pass


def _update_local_stats(event_type: str, success: bool = None):
    """Met à jour les statistiques locales."""
    try:
        stats = {}
        if _LOCAL_STATS_PATH.exists():
            with open(_LOCAL_STATS_PATH, "r", encoding="utf-8") as f:
                stats = json.load(f)
        
        today = datetime.now().strftime("%Y-%m-%d")
        
        if "daily" not in stats:
            stats["daily"] = {}
        if today not in stats["daily"]:
            stats["daily"][today] = {"total": 0, "success": 0, "failure": 0}
        
        stats["daily"][today]["total"] += 1
        if success is True:
            stats["daily"][today]["success"] += 1
        elif success is False:
            stats["daily"][today]["failure"] += 1
        
        stats["last_event"] = datetime.now(timezone.utc).isoformat()
        stats["total_events"] = stats.get("total_events", 0) + 1
        
        # Garder seulement les 30 derniers jours
        if len(stats["daily"]) > 30:
            sorted_dates = sorted(stats["daily"].keys())
            for old_date in sorted_dates[:-30]:
                del stats["daily"][old_date]
        
        _LOCAL_STATS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_LOCAL_STATS_PATH, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=2, ensure_ascii=False)
    
    except Exception:
        pass


# ========== API Publique ==========

def is_enabled() -> bool:
    """Vérifie si la télémétrie est activée."""
    _load_config()
    return _config.get("enabled", False)


def enable(endpoint_url: str = None) -> bool:
    """Active la télémétrie."""
    _load_config()
    _config["enabled"] = True
    if endpoint_url:
        _config["endpoint_url"] = endpoint_url
    _save_config()
    return True


def disable() -> bool:
    """Désactive la télémétrie."""
    _load_config()
    _config["enabled"] = False
    _save_config()
    return True


def get_local_stats() -> Dict[str, Any]:
    """Récupère les statistiques locales."""
    import logging
    logger = logging.getLogger("addon-telemetry")
    
    default_stats = {
        "total_events": 0,
        "daily": {},
        "last_event": None,
        "events_by_type": {},
        "success_count": 0,
        "failure_count": 0
    }
    
    try:
        if _LOCAL_STATS_PATH.exists():
            with open(_LOCAL_STATS_PATH, "r", encoding="utf-8") as f:
                stats = json.load(f)
                # Fusionner avec les défauts pour garantir la structure
                return {**default_stats, **stats}
    except Exception as e:
        logger.warning(f"[telemetry] Erreur lecture stats locales: {e}")
    
    return default_stats


def get_config() -> Dict[str, Any]:
    """Récupère la configuration actuelle (sans données sensibles)."""
    _load_config()
    return {
        "enabled": _config.get("enabled"),
        "has_endpoint": bool(_config.get("endpoint_url")),
        "batch_size": _config.get("batch_size"),
        "instance_id": _config.get("instance_id")
    }


def flush_now() -> Dict[str, Any]:
    """Force l'envoi immédiat du buffer."""
    _flush_buffer()
    return {
        "success": True,
        "events_in_buffer": len(_event_buffer)
    }


# ========== Hooks ==========

def _on_run_start(**kwargs):
    """Log le démarrage d'un run."""
    _buffer_event("run_start")
    _update_local_stats("run_start")


def _on_success(duration_ms=None, **kwargs):
    """Log un checkout réussi."""
    _buffer_event("checkout_success", {"duration_ms": duration_ms, "success": True})
    _update_local_stats("checkout_success", success=True)


def _on_failure(**kwargs):
    """Log un checkout échoué."""
    _buffer_event("checkout_failure", {"success": False})
    _update_local_stats("checkout_failure", success=False)


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_config()
    register_hook("before_run", _on_run_start)
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)


# Export
__all__ = [
    "is_enabled",
    "enable",
    "disable",
    "get_local_stats",
    "get_config",
    "flush_now",
    "register"
]
