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

# Configuration de l'addon
ADDON_NAME = "addon-log-viewer"
ADDON_VERSION = "1.0.0"

# Chemins relatifs depuis la racine du projet
_ROOT = Path(__file__).parent.parent.parent
_DATA_DIR = _ROOT / "data"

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
    "on_load",
    "on_unload"
]
