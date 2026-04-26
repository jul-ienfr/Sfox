#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Performance Monitor - Moniteur de performance système
Fournit des métriques en temps réel sur CPU, RAM, disque, réseau
"""

import psutil
import time
from datetime import datetime
from typing import Dict, Any, List

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-performance-monitor")

# Configuration de l'addon
ADDON_NAME = "addon-performance-monitor"
ADDON_VERSION = "1.0.0"

# Historique des métriques (garder les 100 derniers points)
_METRICS_HISTORY = []
_MAX_HISTORY = 100


def get_manifest() -> Dict[str, Any]:
    """Retourne le manifest de l'addon."""
    return {
        "name": "addon-performance-monitor",
        "display_name": "Performance Monitor",
        "version": "1.0.0",
        "description": "Moniteur de performance système en temps réel",
        "author": "Camoufox Team",
        "category": "system",
        "icon": "📊",
        "enabled": True,
        "hooks": {
            "dashboard.tabs": "register_tab",
            "api.routes": "register_routes"
        }
    }


def register_tab() -> Dict[str, Any]:
    """Enregistre l'onglet dans le dashboard."""
    return {
        "id": "performance-monitor",
        "label": "Performance",
        "icon": "📊",
        "order": 102,
        "component": "performance-monitor-tab"
    }


def register_routes() -> List[Dict[str, Any]]:
    """Enregistre les routes API de l'addon."""
    return [
        {
            "path": "/api/performance/current",
            "method": "GET",
            "handler": "get_current_metrics"
        },
        {
            "path": "/api/performance/history",
            "method": "GET",
            "handler": "get_metrics_history"
        },
        {
            "path": "/api/performance/stats",
            "method": "GET",
            "handler": "get_performance_stats"
        }
    ]


def get_current_metrics() -> Dict[str, Any]:
    """Retourne les métriques système actuelles."""
    try:
        # CPU
        cpu_percent = psutil.cpu_percent(interval=0.1)
        cpu_count = psutil.cpu_count()
        cpu_freq = psutil.cpu_freq()
        
        # Mémoire
        memory = psutil.virtual_memory()
        
        # Disque
        disk = psutil.disk_usage('/')
        
        # Réseau
        net_io = psutil.net_io_counters()
        
        # Processus
        process = psutil.Process()
        process_memory = process.memory_info()
        
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "cpu": {
                "percent": cpu_percent,
                "count": cpu_count,
                "frequency": cpu_freq.current if cpu_freq else 0
            },
            "memory": {
                "total": memory.total,
                "available": memory.available,
                "used": memory.used,
                "percent": memory.percent
            },
            "disk": {
                "total": disk.total,
                "used": disk.used,
                "free": disk.free,
                "percent": disk.percent
            },
            "network": {
                "bytes_sent": net_io.bytes_sent,
                "bytes_recv": net_io.bytes_recv,
                "packets_sent": net_io.packets_sent,
                "packets_recv": net_io.packets_recv
            },
            "process": {
                "pid": process.pid,
                "memory_rss": process_memory.rss,
                "memory_vms": process_memory.vms,
                "cpu_percent": process.cpu_percent()
            }
        }
        
        # Ajouter à l'historique
        _add_to_history(metrics)
        
        return {
            "success": True,
            "metrics": metrics
        }
    
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_metrics_history(limit: int = 100) -> Dict[str, Any]:
    """Retourne l'historique des métriques."""
    history = _METRICS_HISTORY[-limit:] if _METRICS_HISTORY else []
    
    return {
        "success": True,
        "history": history,
        "count": len(history)
    }


def get_performance_stats() -> Dict[str, Any]:
    """Retourne les statistiques de performance."""
    if not _METRICS_HISTORY:
        return {
            "success": True,
            "stats": {}
        }
    
    # Calculer les moyennes
    cpu_values = [m["cpu"]["percent"] for m in _METRICS_HISTORY]
    memory_values = [m["memory"]["percent"] for m in _METRICS_HISTORY]
    
    stats = {
        "cpu": {
            "avg": sum(cpu_values) / len(cpu_values),
            "max": max(cpu_values),
            "min": min(cpu_values)
        },
        "memory": {
            "avg": sum(memory_values) / len(memory_values),
            "max": max(memory_values),
            "min": min(memory_values)
        },
        "samples": len(_METRICS_HISTORY)
    }
    
    return {
        "success": True,
        "stats": stats
    }


def _add_to_history(metrics: Dict[str, Any]):
    """Ajoute des métriques à l'historique."""
    _METRICS_HISTORY.append(metrics)
    
    # Garder seulement les N derniers
    if len(_METRICS_HISTORY) > _MAX_HISTORY:
        _METRICS_HISTORY.pop(0)


def format_bytes(bytes_value: int) -> str:
    """Formate un nombre d'octets en unité lisible."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_value < 1024.0:
            return f"{bytes_value:.2f} {unit}"
        bytes_value /= 1024.0
    return f"{bytes_value:.2f} PB"


# Hooks pour l'intégration au système
def on_load():
    """Appelé au chargement de l'addon."""
    print(f"[{ADDON_NAME}] Performance Monitor loaded (v{ADDON_VERSION})")


def on_unload():
    """Appelé au déchargement de l'addon."""
    print(f"[{ADDON_NAME}] Performance Monitor unloaded")


# Export des fonctions publiques
__all__ = [
    "get_manifest",
    "register_tab",
    "register_routes",
    "get_current_metrics",
    "get_metrics_history",
    "get_performance_stats",
    "format_bytes",
    "on_load",
    "on_unload"
]
