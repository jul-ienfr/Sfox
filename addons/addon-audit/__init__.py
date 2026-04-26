#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Audit : enregistrement complet des événements avec:
- Logging structuré JSONL (une ligne JSON par événement)
- Recherche et filtrage avancé
- Export CSV/JSON
- Rotation et rétention automatique
- Statistiques et analytics
"""

import json
import os
import gzip
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_AUDIT_PATH = _DATA_DIR / "addon_audit.jsonl"
_AUDIT_ARCHIVE_DIR = _DATA_DIR / "audit_archives"
_CONFIG_PATH = _DATA_DIR / "addon_audit_config.json"
_logger = setup_logger("addon-audit")

# Configuration par défaut
_config = {
    "max_file_size_mb": 10,
    "retention_days": 90,
    "auto_archive": True,
    "log_request_details": False,
}


import logging
_logger = logging.getLogger("addon-audit")


def _load_config():
    """Charge la configuration."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                _config.update(json.load(f))
        except Exception as e:
            _logger.warning(f"[audit] Erreur chargement config: {e}")


def _append(event: str, **data):
    """Ajoute un événement au log d'audit."""
    (_BASE_DIR / "data").mkdir(exist_ok=True)
    
    entry = {
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        **data
    }
    
    try:
        with open(_AUDIT_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        
        # Vérifier si rotation nécessaire
        _check_rotation()
    except Exception as e:
        _logger.error(f"[audit] CRITICAL - Erreur écriture audit log: {e}")


def _check_rotation():
    """Vérifie si le fichier doit être archivé."""
    _load_config()
    
    if not _config.get("auto_archive", True):
        return
    
    max_size = _config.get("max_file_size_mb", 10) * 1024 * 1024
    
    try:
        if _AUDIT_PATH.exists() and _AUDIT_PATH.stat().st_size > max_size:
            _archive_current()
    except Exception as e:
        _logger.warning(f"[audit] Erreur vérification rotation: {e}")


def _archive_current():
    """Archive le fichier d'audit actuel."""
    if not _AUDIT_PATH.exists():
        return
    
    _AUDIT_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    archive_name = f"audit_{timestamp}.jsonl.gz"
    archive_path = _AUDIT_ARCHIVE_DIR / archive_name
    
    try:
        with open(_AUDIT_PATH, "rb") as f_in:
            with gzip.open(archive_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        
        # Vider le fichier actuel
        _AUDIT_PATH.write_text("")
        
        # Nettoyer les anciennes archives
        _cleanup_old_archives()
        _logger.info(f"[audit] Archive créée: {archive_name}")
    except Exception as e:
        _logger.error(f"[audit] Erreur archivage: {e}")


def _cleanup_old_archives():
    """Supprime les archives plus anciennes que retention_days."""
    _load_config()
    retention_days = _config.get("retention_days", 90)
    cutoff = datetime.now() - timedelta(days=retention_days)
    
    try:
        deleted = 0
        for archive in _AUDIT_ARCHIVE_DIR.glob("audit_*.jsonl.gz"):
            if archive.stat().st_mtime < cutoff.timestamp():
                archive.unlink()
                deleted += 1
        if deleted > 0:
            _logger.info(f"[audit] Nettoyage: {deleted} archives supprimées")
    except Exception as e:
        _logger.warning(f"[audit] Erreur nettoyage archives: {e}")


def read_audit_log(
    limit: int = 100,
    offset: int = 0,
    event_type: Optional[str] = None,
    profile: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    search: Optional[str] = None
) -> Dict[str, Any]:
    """
    Lit et filtre les événements du log d'audit.
    
    Args:
        limit: Nombre max d'événements à retourner
        offset: Position de départ
        event_type: Filtrer par type d'événement
        profile: Filtrer par profil
        date_from: Date de début (YYYY-MM-DD)
        date_to: Date de fin (YYYY-MM-DD)
        search: Recherche texte dans les données
    """
    events = []
    total = 0
    
    if not _AUDIT_PATH.exists():
        return {"events": [], "total": 0, "filtered": 0}
    
    try:
        with open(_AUDIT_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                
                total += 1
                
                # Filtres
                if event_type and entry.get("event") != event_type:
                    continue
                if profile and entry.get("profile") != profile:
                    continue
                if date_from and entry.get("date", "") < date_from:
                    continue
                if date_to and entry.get("date", "") > date_to:
                    continue
                if search and search.lower() not in json.dumps(entry).lower():
                    continue
                
                events.append(entry)
        
        # Trier par timestamp décroissant
        events.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        # Pagination
        filtered_count = len(events)
        events = events[offset:offset + limit]
        
        return {
            "events": events,
            "total": total,
            "filtered": filtered_count,
            "limit": limit,
            "offset": offset
        }
    
    except Exception as e:
        return {"events": [], "total": 0, "filtered": 0, "error": str(e)}


def get_audit_stats(days: int = 30) -> Dict[str, Any]:
    """Retourne des statistiques sur les événements d'audit."""
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    stats = {
        "period_days": days,
        "total_events": 0,
        "by_event_type": {},
        "by_profile": {},
        "by_date": {},
        "success_rate": 0.0
    }
    
    success_count = 0
    failure_count = 0
    
    if not _AUDIT_PATH.exists():
        return stats
    
    try:
        with open(_AUDIT_PATH, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue
                
                entry_date = entry.get("date", "")
                if entry_date < cutoff_date:
                    continue
                
                stats["total_events"] += 1
                
                event_type = entry.get("event", "unknown")
                stats["by_event_type"][event_type] = stats["by_event_type"].get(event_type, 0) + 1
                
                profile = entry.get("profile") or "unknown"
                stats["by_profile"][profile] = stats["by_profile"].get(profile, 0) + 1
                
                stats["by_date"][entry_date] = stats["by_date"].get(entry_date, 0) + 1
                
                if event_type == "checkout_success":
                    success_count += 1
                elif event_type == "checkout_failure":
                    failure_count += 1
        
        total_checkouts = success_count + failure_count
        if total_checkouts > 0:
            stats["success_rate"] = round(success_count / total_checkouts * 100, 2)
        
        return stats
    
    except Exception as e:
        stats["error"] = str(e)
        return stats


def export_audit_log(
    format: str = "json",
    event_type: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None
) -> Dict[str, Any]:
    """
    Exporte le log d'audit en JSON ou CSV.
    
    Returns:
        Dict avec 'content' (str) et 'filename'
    """
    result = read_audit_log(
        limit=100000,
        event_type=event_type,
        date_from=date_from,
        date_to=date_to
    )
    
    events = result.get("events", [])
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if format == "csv":
        # Export CSV
        if not events:
            return {"content": "timestamp,event,profile,urls\n", "filename": f"audit_{timestamp}.csv"}
        
        headers = ["timestamp", "event", "profile", "urls"]
        lines = [",".join(headers)]
        
        for event in events:
            row = [
                event.get("timestamp", ""),
                event.get("event", ""),
                event.get("profile", ""),
                ";".join(event.get("urls", []) or [])
            ]
            lines.append(",".join(f'"{v}"' for v in row))
        
        return {"content": "\n".join(lines), "filename": f"audit_{timestamp}.csv"}
    
    else:
        # Export JSON
        return {
            "content": json.dumps(events, indent=2, ensure_ascii=False),
            "filename": f"audit_{timestamp}.json"
        }


def clear_audit_log(archive_first: bool = True) -> Dict[str, Any]:
    """Efface le log d'audit (avec archivage optionnel)."""
    if archive_first and _AUDIT_PATH.exists():
        _archive_current()
    elif _AUDIT_PATH.exists():
        _AUDIT_PATH.write_text("")
    
    return {"success": True, "archived": archive_first}


def list_archives() -> List[Dict[str, Any]]:
    """Liste les archives disponibles."""
    archives = []
    
    if not _AUDIT_ARCHIVE_DIR.exists():
        return archives
    
    for archive in sorted(_AUDIT_ARCHIVE_DIR.glob("audit_*.jsonl.gz"), reverse=True):
        try:
            stat = archive.stat()
            archives.append({
                "name": archive.name,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat()
            })
        except Exception:
            pass
    
    return archives


# ========== Hooks ==========

def _before_run(profile_name=None, urls=None, config=None, **kwargs):
    """Log le démarrage d'un run."""
    _append(
        "run_start",
        profile=profile_name,
        urls=urls,
        config_name=config.get("_name") if isinstance(config, dict) else None
    )


def _after_run(profile_name=None, urls=None, duration_ms=None, **kwargs):
    """Log la fin d'un run."""
    _append(
        "run_end",
        profile=profile_name,
        urls=urls,
        duration_ms=duration_ms
    )


def _on_success(profile_name=None, urls=None, duration_ms=None, **kwargs):
    """Log un checkout réussi."""
    _append(
        "checkout_success",
        profile=profile_name,
        urls=urls,
        duration_ms=duration_ms
    )


def _on_failure(profile_name=None, urls=None, error=None, phase=None, step=None, **kwargs):
    """Log un checkout échoué."""
    _append(
        "checkout_failure",
        profile=profile_name,
        urls=urls,
        error=str(error) if error else None,
        phase=phase,
        step=step
    )


def _on_phase_start(phase_name=None, profile_name=None, **kwargs):
    """Log le début d'une phase."""
    _append("phase_start", phase=phase_name, profile=profile_name)


def _on_phase_end(phase_name=None, profile_name=None, success=None, **kwargs):
    """Log la fin d'une phase."""
    _append("phase_end", phase=phase_name, profile=profile_name, success=success)


def _config_loaded(config=None, **kwargs):
    """Log le chargement d'une config."""
    if isinstance(config, dict):
        _append(
            "config_loaded",
            config_name=config.get("_name"),
            domains=config.get("domains", [])
        )


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    register_hook("before_run", _before_run)
    register_hook("after_run", _after_run)
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)
    register_hook("before_phase", _on_phase_start)
    register_hook("after_phase", _on_phase_end)
    register_hook("config_loaded", _config_loaded)


# Export
__all__ = [
    "read_audit_log",
    "get_audit_stats",
    "export_audit_log",
    "clear_audit_log",
    "list_archives",
    "register"
]