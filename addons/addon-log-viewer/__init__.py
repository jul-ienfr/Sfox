#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Log Viewer - Visionneuse de logs en temps réel
Fournit une interface pour visualiser et filtrer les logs du système
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
import threading

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

# Configuration de l'addon
ADDON_NAME = "addon-log-viewer"
ADDON_VERSION = "1.0.0"

# Chemins utilisant les utilitaires communs
_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_ROOT = _BASE_DIR  # Alias pour compatibilité
_logger = setup_logger("addon-log-viewer")

# Stockage des logs en mémoire
_LOG_BUFFER = []
_LOG_LOCK = threading.Lock()
_MAX_LOGS = 1000  # Garder les 1000 derniers logs


def get_manifest() -> Dict[str, Any]:
    """Retourne le manifest de l'addon."""
    return {
        "name": "addon-log-viewer",
        "display_name": "Log Viewer",
        "version": "1.0.0",
        "description": "Visionneuse de logs en temps réel avec filtrage",
        "author": "Camoufox Team",
        "category": "system",
        "icon": "📋",
        "enabled": True,
        "hooks": {
            "dashboard.tabs": "register_tab",
            "api.routes": "register_routes"
        },
        "ui_components": [
            "log-viewer",
            "log-filter",
            "log-export"
        ]
    }


def register_tab() -> Dict[str, Any]:
    """Enregistre l'onglet dans le dashboard."""
    return {
        "id": "log-viewer",
        "label": "Logs",
        "icon": "📋",
        "order": 101,
        "component": "log-viewer-tab"
    }


def register_routes() -> List[Dict[str, Any]]:
    """Enregistre les routes API de l'addon."""
    return [
        {
            "path": "/api/logs/list",
            "method": "GET",
            "handler": "list_logs"
        },
        {
            "path": "/api/logs/filter",
            "method": "POST",
            "handler": "filter_logs"
        },
        {
            "path": "/api/logs/clear",
            "method": "POST",
            "handler": "clear_logs"
        },
        {
            "path": "/api/logs/export",
            "method": "GET",
            "handler": "export_logs"
        }
    ]


def add_log(level: str, message: str, source: str = "system", metadata: Optional[Dict] = None):
    """Ajoute un log au buffer."""
    with _LOG_LOCK:
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "level": level,
            "message": message,
            "source": source,
            "metadata": metadata or {}
        }
        _LOG_BUFFER.append(log_entry)
        
        # Garder seulement les N derniers logs
        if len(_LOG_BUFFER) > _MAX_LOGS:
            _LOG_BUFFER.pop(0)


def list_logs(limit: int = 100, offset: int = 0) -> Dict[str, Any]:
    """Liste les logs avec pagination."""
    with _LOG_LOCK:
        total = len(_LOG_BUFFER)
        logs = _LOG_BUFFER[offset:offset + limit]
        
        return {
            "logs": logs,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_more": (offset + limit) < total
        }


def filter_logs(level: Optional[str] = None, source: Optional[str] = None, 
                search: Optional[str] = None, limit: int = 100) -> Dict[str, Any]:
    """Filtre les logs selon les critères."""
    with _LOG_LOCK:
        filtered = _LOG_BUFFER.copy()
        
        # Filtrer par niveau
        if level:
            filtered = [log for log in filtered if log["level"].lower() == level.lower()]
        
        # Filtrer par source
        if source:
            filtered = [log for log in filtered if log["source"].lower() == source.lower()]
        
        # Rechercher par texte
        if search:
            search_lower = search.lower()
            filtered = [log for log in filtered 
                       if search_lower in log["message"].lower() or 
                       search_lower in log["source"].lower()]
        
        # Retourner les N derniers (ordre inverse = les plus récents en premier)
        filtered.reverse()
        filtered = filtered[:limit]
        
        return {
            "logs": filtered,
            "total": len(filtered),
            "limit": limit,
            "filters": {
                "level": level,
                "source": source,
                "search": search
            }
        }


def clear_logs() -> Dict[str, Any]:
    """Vide le buffer de logs."""
    with _LOG_LOCK:
        _LOG_BUFFER.clear()
    
    return {
        "success": True,
        "message": "Logs cleared"
    }


def export_logs(format: str = "json") -> Dict[str, Any]:
    """Exporte les logs dans le format spécifié."""
    with _LOG_LOCK:
        logs = _LOG_BUFFER.copy()
    
    if format == "json":
        return {
            "success": True,
            "format": "json",
            "data": logs,
            "count": len(logs)
        }
    
    elif format == "csv":
        # Convertir en CSV
        csv_lines = ["timestamp,level,source,message"]
        for log in logs:
            message = log["message"].replace(",", ";").replace("\n", " ")
            csv_lines.append(f'{log["timestamp"]},{log["level"]},{log["source"]},"{message}"')
        
        return {
            "success": True,
            "format": "csv",
            "data": "\n".join(csv_lines),
            "count": len(logs)
        }
    
    else:
        return {
            "success": False,
            "error": f"Unknown format: {format}"
        }


def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques des logs."""
    with _LOG_LOCK:
        if not _LOG_BUFFER:
            return {
                "total": 0,
                "by_level": {},
                "by_source": {}
            }
        
        by_level = {}
        by_source = {}
        
        for log in _LOG_BUFFER:
            level = log["level"]
            source = log["source"]
            
            by_level[level] = by_level.get(level, 0) + 1
            by_source[source] = by_source.get(source, 0) + 1
        
        return {
            "total": len(_LOG_BUFFER),
            "by_level": by_level,
            "by_source": by_source
        }


# Hooks pour l'intégration au système
def on_load():
    """Appelé au chargement de l'addon."""
    add_log("info", f"[{ADDON_NAME}] Log Viewer loaded (v{ADDON_VERSION})", ADDON_NAME)


def on_unload():
    """Appelé au déchargement de l'addon."""
    add_log("info", f"[{ADDON_NAME}] Log Viewer unloaded", ADDON_NAME)


def read_log_file(file_path: str, tail_lines: int = 100) -> Dict[str, Any]:
    """
    Lit un fichier de log depuis le système de fichiers.
    
    Args:
        file_path: Chemin vers le fichier log
        tail_lines: Nombre de lignes à lire depuis la fin
    
    Returns:
        Dict avec les lignes du fichier
    """
    path = Path(file_path)
    if not path.is_absolute():
        path = _DATA_DIR / file_path
    
    if not path.exists():
        return {"error": f"File not found: {file_path}"}
    
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        
        # Prendre les N dernières lignes
        lines = lines[-tail_lines:]
        
        # Parser les logs si possible
        parsed_logs = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Essayer de parser comme JSON
            if line.startswith("{"):
                try:
                    parsed_logs.append(json.loads(line))
                    continue
                except json.JSONDecodeError:
                    pass
            
            # Format texte standard
            parsed_logs.append({
                "raw": line,
                "timestamp": datetime.now().isoformat()
            })
        
        return {
            "success": True,
            "file": str(path),
            "lines": len(parsed_logs),
            "logs": parsed_logs
        }
    
    except Exception as e:
        return {"error": str(e)}


def list_log_files() -> Dict[str, Any]:
    """
    Liste tous les fichiers log disponibles.
    
    Returns:
        Dict avec la liste des fichiers
    """
    log_files = []
    
    # Chercher dans data/
    if _DATA_DIR.exists():
        for pattern in ["*.log", "*.jsonl", "*_log.json", "*_audit.jsonl"]:
            for f in _DATA_DIR.glob(pattern):
                log_files.append({
                    "name": f.name,
                    "path": str(f),
                    "size_bytes": f.stat().st_size,
                    "modified_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat()
                })
    
    return {
        "success": True,
        "files": sorted(log_files, key=lambda x: x["modified_at"], reverse=True)
    }


def register(register_hook):
    """Enregistrement add-on."""
    on_load()
    
    # Enregistrer les hooks si disponible
    if callable(register_hook):
        register_hook("after_run", lambda **kw: add_log(
            "info", f"Run completed: {kw.get('profile', 'unknown')}", "checkout"
        ))
        register_hook("on_checkout_success", lambda **kw: add_log(
            "success", f"Checkout success: {kw.get('profile', 'unknown')}", "checkout"
        ))
        register_hook("on_checkout_failure", lambda **kw: add_log(
            "error", f"Checkout failed: {kw.get('error', 'unknown')}", "checkout"
        ))


# Export des fonctions publiques
__all__ = [
    "get_manifest",
    "register_tab",
    "register_routes",
    "add_log",
    "list_logs",
    "filter_logs",
    "clear_logs",
    "export_logs",
    "get_stats",
    "read_log_file",
    "list_log_files",
    "register",
    "on_load",
    "on_unload"
]
