#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Orchestration : Gestion multi-instances et load balancing.

Fonctionnalités:
- Dashboard multi-instances
- Load balancing entre instances
- Failover automatique
- Synchronisation d'état distribuée
- Health monitoring des instances
"""

import json
import logging
import time
import threading
import uuid
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-orchestration")
_DATA_DIR = _BASE_DIR / "data"
_INSTANCES_PATH = _DATA_DIR / "orchestration_instances.json"
_CONFIG_PATH = _DATA_DIR / "orchestration_config.json"
_logger = logging.getLogger("addon-orchestration")

# État global
_instances: Dict[str, Dict] = {}
_config: Dict[str, Any] = {
    "load_balancing": "round-robin",  # round-robin, least-connections, random
    "health_check_interval": 30,
    "failover_threshold": 3,
    "sync_enabled": True
}
_current_instance_index = 0
_lock = threading.Lock()


@dataclass
class Instance:
    """Représente une instance Camoufox."""
    id: str
    name: str
    host: str
    port: int
    status: str = "unknown"
    last_heartbeat: Optional[str] = None
    active_checkouts: int = 0
    total_checkouts: int = 0
    success_rate: float = 0.0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict[str, Any] = field(default_factory=dict)


def _load_instances():
    """Charge les instances depuis le fichier."""
    global _instances
    if _INSTANCES_PATH.exists():
        try:
            with open(_INSTANCES_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                _instances = data.get("instances", {})
        except Exception:
            pass


def _save_instances():
    """Sauvegarde les instances."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_INSTANCES_PATH, "w", encoding="utf-8") as f:
            json.dump({"instances": _instances}, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _load_config():
    """Charge la configuration."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception:
            pass


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ============================================================================
# Gestion des instances
# ============================================================================

def register_instance(name: str, host: str, port: int, metadata: Dict = None) -> Dict[str, Any]:
    """
    Enregistre une nouvelle instance.
    """
    instance_id = str(uuid.uuid4())[:8]
    
    instance = {
        "id": instance_id,
        "name": name,
        "host": host,
        "port": port,
        "status": "registered",
        "last_heartbeat": datetime.now().isoformat(),
        "active_checkouts": 0,
        "total_checkouts": 0,
        "success_rate": 0.0,
        "cpu_usage": 0.0,
        "memory_usage": 0.0,
        "created_at": datetime.now().isoformat(),
        "metadata": metadata or {}
    }
    
    with _lock:
        _instances[instance_id] = instance
        _save_instances()
    
    return {"success": True, "instance": instance}


def unregister_instance(instance_id: str) -> Dict[str, Any]:
    """
    Désenregistre une instance.
    """
    with _lock:
        if instance_id in _instances:
            del _instances[instance_id]
            _save_instances()
            return {"success": True, "message": f"Instance {instance_id} supprimée"}
        return {"success": False, "error": "Instance non trouvée"}


def get_instance(instance_id: str) -> Optional[Dict]:
    """Récupère une instance par ID."""
    return _instances.get(instance_id)


def list_instances(status: str = None) -> List[Dict]:
    """Liste toutes les instances."""
    instances = list(_instances.values())
    if status:
        instances = [i for i in instances if i.get("status") == status]
    return instances


def update_instance_status(instance_id: str, status: str, metrics: Dict = None) -> Dict[str, Any]:
    """
    Met à jour le statut d'une instance.
    """
    with _lock:
        if instance_id not in _instances:
            return {"success": False, "error": "Instance non trouvée"}
        
        _instances[instance_id]["status"] = status
        _instances[instance_id]["last_heartbeat"] = datetime.now().isoformat()
        
        if metrics:
            _instances[instance_id]["cpu_usage"] = metrics.get("cpu_usage", 0)
            _instances[instance_id]["memory_usage"] = metrics.get("memory_usage", 0)
            _instances[instance_id]["active_checkouts"] = metrics.get("active_checkouts", 0)
        
        _save_instances()
    
    return {"success": True, "instance": _instances[instance_id]}


def heartbeat(instance_id: str, metrics: Dict = None) -> Dict[str, Any]:
    """
    Reçoit un heartbeat d'une instance.
    """
    return update_instance_status(instance_id, "healthy", metrics)


# ============================================================================
# Load Balancing
# ============================================================================

def get_next_instance() -> Optional[Dict]:
    """
    Retourne la prochaine instance selon la stratégie de load balancing.
    """
    global _current_instance_index
    
    healthy_instances = [i for i in _instances.values() if i.get("status") == "healthy"]
    
    if not healthy_instances:
        return None
    
    strategy = _config.get("load_balancing", "round-robin")
    
    if strategy == "round-robin":
        with _lock:
            instance = healthy_instances[_current_instance_index % len(healthy_instances)]
            _current_instance_index += 1
        return instance
    
    elif strategy == "least-connections":
        return min(healthy_instances, key=lambda i: i.get("active_checkouts", 0))
    
    elif strategy == "random":
        import random
        return random.choice(healthy_instances)
    
    elif strategy == "weighted":
        # Pondéré par taux de succès
        return max(healthy_instances, key=lambda i: i.get("success_rate", 0))
    
    return healthy_instances[0]


def distribute_task(task: Dict) -> Dict[str, Any]:
    """
    Distribue une tâche à une instance.
    """
    instance = get_next_instance()
    
    if not instance:
        return {"success": False, "error": "Aucune instance disponible"}
    
    # Incrémenter le compteur
    with _lock:
        instance_id = instance["id"]
        if instance_id in _instances:
            _instances[instance_id]["active_checkouts"] += 1
            _instances[instance_id]["total_checkouts"] += 1
            _save_instances()
    
    return {
        "success": True,
        "instance": instance,
        "task_id": str(uuid.uuid4())[:8]
    }


def complete_task(instance_id: str, success: bool) -> Dict[str, Any]:
    """
    Marque une tâche comme terminée.
    """
    with _lock:
        if instance_id not in _instances:
            return {"success": False, "error": "Instance non trouvée"}
        
        instance = _instances[instance_id]
        instance["active_checkouts"] = max(0, instance.get("active_checkouts", 1) - 1)
        
        # Mettre à jour le taux de succès
        total = instance.get("total_checkouts", 1)
        current_successes = instance.get("success_rate", 0.5) * (total - 1)
        if success:
            current_successes += 1
        instance["success_rate"] = current_successes / total
        
        _save_instances()
    
    return {"success": True}


# ============================================================================
# Failover
# ============================================================================

def check_instance_health(instance_id: str) -> Dict[str, Any]:
    """
    Vérifie la santé d'une instance.
    """
    instance = _instances.get(instance_id)
    if not instance:
        return {"healthy": False, "error": "Instance non trouvée"}
    
    last_heartbeat = instance.get("last_heartbeat")
    if not last_heartbeat:
        return {"healthy": False, "reason": "Jamais de heartbeat"}
    
    try:
        hb_time = datetime.fromisoformat(last_heartbeat)
        threshold = _config.get("health_check_interval", 30) * 2
        
        if datetime.now() - hb_time > timedelta(seconds=threshold):
            return {"healthy": False, "reason": "Heartbeat timeout"}
    except Exception:
        pass
    
    return {"healthy": True, "status": instance.get("status")}


def trigger_failover(instance_id: str) -> Dict[str, Any]:
    """
    Déclenche un failover pour une instance.
    """
    with _lock:
        if instance_id not in _instances:
            return {"success": False, "error": "Instance non trouvée"}
        
        instance = _instances[instance_id]
        old_status = instance.get("status")
        instance["status"] = "failed"
        instance["failover_at"] = datetime.now().isoformat()
        
        # Récupérer les tâches actives
        active_tasks = instance.get("active_checkouts", 0)
        
        _save_instances()
    
    # Redistribuer les tâches
    redistributed = 0
    for _ in range(active_tasks):
        result = distribute_task({"type": "failover_recovery"})
        if result.get("success"):
            redistributed += 1
    
    return {
        "success": True,
        "instance_id": instance_id,
        "old_status": old_status,
        "tasks_redistributed": redistributed
    }


def auto_failover_check() -> Dict[str, Any]:
    """
    Vérifie toutes les instances et déclenche le failover si nécessaire.
    """
    failed_instances = []
    
    for instance_id, instance in list(_instances.items()):
        health = check_instance_health(instance_id)
        if not health.get("healthy") and instance.get("status") != "failed":
            trigger_failover(instance_id)
            failed_instances.append(instance_id)
    
    return {
        "checked": len(_instances),
        "failed": failed_instances
    }


# ============================================================================
# Synchronisation d'état
# ============================================================================

def sync_state() -> Dict[str, Any]:
    """
    Synchronise l'état entre les instances via HTTP.
    Envoie l'état local à toutes les instances distantes et reçoit leur état.
    """
    if not _config.get("sync_enabled", True):
        return {"success": False, "error": "Sync désactivée"}
    
    local_id = _config.get("instance_id", "local")
    state = {
        "timestamp": datetime.now().isoformat(),
        "instance_id": local_id,
        "instances": _instances,
        "config": {k: v for k, v in _config.items() if k not in ["sync_secret"]}
    }
    
    sync_results = {
        "local_id": local_id,
        "synced": [],
        "failed": [],
        "received_states": []
    }
    
    # Envoyer l'état à chaque instance distante
    for instance_id, instance in _instances.items():
        if instance_id == local_id:
            continue  # Ne pas se syncer avec soi-même
        
        endpoint = instance.get("endpoint", "")
        if not endpoint:
            continue
        
        sync_url = f"{endpoint.rstrip('/')}/api/orchestration/sync"
        
        try:
            import urllib.request
            import ssl
            
            # Préparer la requête
            data = json.dumps(state).encode("utf-8")
            req = urllib.request.Request(
                sync_url,
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "X-Sync-Secret": _config.get("sync_secret", ""),
                    "X-Instance-ID": local_id
                },
                method="POST"
            )
            
            # Ignorer les erreurs SSL pour les instances locales
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            
            with urllib.request.urlopen(req, timeout=5, context=ctx) as resp:
                response_data = json.loads(resp.read().decode("utf-8"))
                sync_results["synced"].append(instance_id)
                
                # Récupérer l'état distant si disponible
                if "state" in response_data:
                    remote_state = response_data["state"]
                    sync_results["received_states"].append({
                        "instance_id": instance_id,
                        "timestamp": remote_state.get("timestamp"),
                        "instances_count": len(remote_state.get("instances", {}))
                    })
                    
                    # Merger les instances distantes dans notre état
                    for remote_id, remote_inst in remote_state.get("instances", {}).items():
                        if remote_id not in _instances:
                            _instances[remote_id] = remote_inst
                            _instances[remote_id]["discovered_via"] = instance_id
                            
        except urllib.error.URLError as e:
            sync_results["failed"].append({
                "instance_id": instance_id,
                "error": f"Network error: {str(e)}"
            })
        except Exception as e:
            sync_results["failed"].append({
                "instance_id": instance_id,
                "error": str(e)
            })
    
    # Sauvegarder les instances mises à jour
    _save_instances()
    
    return {
        "success": len(sync_results["failed"]) == 0 or len(sync_results["synced"]) > 0,
        "state_size": len(json.dumps(state)),
        "instances_count": len(_instances),
        "synced_count": len(sync_results["synced"]),
        "failed_count": len(sync_results["failed"]),
        "details": sync_results
    }


def get_cluster_status() -> Dict[str, Any]:
    """
    Retourne le statut du cluster.
    """
    instances = list(_instances.values())
    healthy = [i for i in instances if i.get("status") == "healthy"]
    failed = [i for i in instances if i.get("status") == "failed"]
    
    total_checkouts = sum(i.get("total_checkouts", 0) for i in instances)
    active_checkouts = sum(i.get("active_checkouts", 0) for i in instances)
    avg_success_rate = sum(i.get("success_rate", 0) for i in instances) / len(instances) if instances else 0
    
    return {
        "total_instances": len(instances),
        "healthy_instances": len(healthy),
        "failed_instances": len(failed),
        "total_checkouts": total_checkouts,
        "active_checkouts": active_checkouts,
        "average_success_rate": round(avg_success_rate, 4),
        "load_balancing": _config.get("load_balancing"),
        "sync_enabled": _config.get("sync_enabled")
    }


# ============================================================================
# Configuration
# ============================================================================

def get_config() -> Dict[str, Any]:
    """Retourne la configuration."""
    return _config.copy()


def update_config(new_config: Dict) -> Dict[str, Any]:
    """Met à jour la configuration."""
    global _config
    _config.update(new_config)
    _save_config()
    return {"success": True, "config": _config}


# ============================================================================
# Hooks et initialisation
# ============================================================================

def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_instances()
    _load_config()


# Export
__all__ = [
    "register_instance",
    "unregister_instance",
    "get_instance",
    "list_instances",
    "update_instance_status",
    "heartbeat",
    "get_next_instance",
    "distribute_task",
    "complete_task",
    "check_instance_health",
    "trigger_failover",
    "auto_failover_check",
    "sync_state",
    "get_cluster_status",
    "get_config",
    "update_config",
    "register"
]
