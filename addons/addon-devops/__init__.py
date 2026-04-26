#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on DevOps : Intégration CI/CD, Docker et outils de déploiement.

Fonctionnalités:
- CI/CD pipelines management
- Docker integration
- Kubernetes deployment (préparé)
- Monitoring système
- Health checks
- Deployment automation
"""

import json
import logging
import subprocess
import shutil
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "devops_config.json"
_DOCKERFILE_PATH = _BASE_DIR / "Dockerfile"
_logger = setup_logger("addon-devops")

# Configuration par défaut
_config: Dict[str, Any] = {
    "docker_enabled": True,
    "docker_image": "camoufox-optimizer",
    "docker_tag": "latest",
    "registry": "",
    "k8s_enabled": False,
    "k8s_namespace": "default",
    "health_check_interval": 60,
    "auto_deploy": False
}


def _load_config():
    """Charge la configuration."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception as e:
            _logger.warning(f"[devops] Erreur chargement config: {e}")


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, indent=2, ensure_ascii=False)
    except Exception as e:
        _logger.error(f"[devops] Erreur sauvegarde config: {e}")


def _run_command(cmd: List[str], timeout: int = 60) -> Dict[str, Any]:
    """Exécute une commande shell."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(_BASE_DIR)
        )
        return {
            "success": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "return_code": result.returncode
        }
    except subprocess.TimeoutExpired:
        return {"success": False, "error": "Command timeout"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================================
# Docker Integration
# ============================================================================

def check_docker() -> Dict[str, Any]:
    """Vérifie si Docker est disponible."""
    result = _run_command(["docker", "--version"])
    
    if result.get("success"):
        version = result.get("stdout", "").strip()
        return {
            "available": True,
            "version": version
        }
    
    return {"available": False, "error": "Docker not found"}


def docker_build(tag: str = None, no_cache: bool = False) -> Dict[str, Any]:
    """
    Construit l'image Docker.
    """
    if not _DOCKERFILE_PATH.exists():
        return {"success": False, "error": "Dockerfile not found"}
    
    _load_config()
    image_tag = tag or f"{_config.get('docker_image')}:{_config.get('docker_tag', 'latest')}"
    
    cmd = ["docker", "build", "-t", image_tag, "."]
    if no_cache:
        cmd.append("--no-cache")
    
    result = _run_command(cmd, timeout=600)  # 10 min timeout pour build
    
    if result.get("success"):
        return {
            "success": True,
            "image": image_tag,
            "output": result.get("stdout", "")[-2000:]  # Limiter la sortie
        }
    
    return {
        "success": False,
        "error": result.get("stderr", "Build failed"),
        "output": result.get("stdout", "")[-1000:]
    }


def docker_images() -> Dict[str, Any]:
    """Liste les images Docker locales."""
    result = _run_command(["docker", "images", "--format", "{{json .}}"])
    
    if not result.get("success"):
        return {"success": False, "error": result.get("error")}
    
    images = []
    for line in result.get("stdout", "").strip().split("\n"):
        if line:
            try:
                images.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    
    return {"success": True, "images": images}


def docker_containers() -> Dict[str, Any]:
    """Liste les containers Docker."""
    result = _run_command(["docker", "ps", "-a", "--format", "{{json .}}"])
    
    if not result.get("success"):
        return {"success": False, "error": result.get("error")}
    
    containers = []
    for line in result.get("stdout", "").strip().split("\n"):
        if line:
            try:
                containers.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    
    return {"success": True, "containers": containers}


def docker_run(
    image: str = None,
    name: str = None,
    ports: Dict[int, int] = None,
    env: Dict[str, str] = None,
    detach: bool = True
) -> Dict[str, Any]:
    """
    Lance un container Docker.
    """
    _load_config()
    image = image or f"{_config.get('docker_image')}:{_config.get('docker_tag', 'latest')}"
    
    cmd = ["docker", "run"]
    
    if detach:
        cmd.append("-d")
    
    if name:
        cmd.extend(["--name", name])
    
    if ports:
        for host_port, container_port in ports.items():
            cmd.extend(["-p", f"{host_port}:{container_port}"])
    
    if env:
        for key, value in env.items():
            cmd.extend(["-e", f"{key}={value}"])
    
    cmd.append(image)
    
    result = _run_command(cmd, timeout=120)
    
    if result.get("success"):
        container_id = result.get("stdout", "").strip()[:12]
        return {
            "success": True,
            "container_id": container_id,
            "image": image
        }
    
    return {"success": False, "error": result.get("stderr", "Run failed")}


def docker_stop(container: str) -> Dict[str, Any]:
    """Arrête un container."""
    result = _run_command(["docker", "stop", container])
    return {
        "success": result.get("success", False),
        "container": container,
        "error": result.get("stderr") if not result.get("success") else None
    }


def docker_logs(container: str, tail: int = 100) -> Dict[str, Any]:
    """Récupère les logs d'un container."""
    result = _run_command(["docker", "logs", "--tail", str(tail), container])
    return {
        "success": result.get("success", False),
        "logs": result.get("stdout", "") + result.get("stderr", ""),
        "error": result.get("error") if not result.get("success") else None
    }


def docker_push(image: str = None) -> Dict[str, Any]:
    """Push une image vers le registry."""
    _load_config()
    
    registry = _config.get("registry", "")
    if not registry:
        return {"success": False, "error": "No registry configured"}
    
    image = image or f"{_config.get('docker_image')}:{_config.get('docker_tag', 'latest')}"
    full_image = f"{registry}/{image}"
    
    # Tag l'image
    tag_result = _run_command(["docker", "tag", image, full_image])
    if not tag_result.get("success"):
        return {"success": False, "error": "Failed to tag image"}
    
    # Push
    result = _run_command(["docker", "push", full_image], timeout=300)
    
    return {
        "success": result.get("success", False),
        "image": full_image,
        "error": result.get("stderr") if not result.get("success") else None
    }


# ============================================================================
# CI/CD Pipeline
# ============================================================================

def run_pipeline(stages: List[str] = None) -> Dict[str, Any]:
    """
    Exécute un pipeline CI/CD simple.
    """
    if stages is None:
        stages = ["lint", "test", "build"]
    
    results = []
    overall_success = True
    
    for stage in stages:
        stage_result = {"stage": stage, "started_at": datetime.now().isoformat()}
        
        if stage == "lint":
            # Lancer le linting
            result = _run_command(["python", "-m", "py_compile", "src/__init__.py"])
            stage_result["success"] = result.get("success", False)
            stage_result["output"] = result.get("stdout", "")
        
        elif stage == "test":
            # Lancer les tests
            result = _run_command(
                ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py"],
                timeout=300
            )
            stage_result["success"] = result.get("success", False)
            stage_result["output"] = result.get("stdout", "")[-1000:]
        
        elif stage == "build":
            # Build Docker si disponible
            docker_check = check_docker()
            if docker_check.get("available"):
                build_result = docker_build()
                stage_result["success"] = build_result.get("success", False)
                stage_result["output"] = build_result.get("output", "")
            else:
                stage_result["success"] = True
                stage_result["output"] = "Docker not available, skipping build"
        
        else:
            stage_result["success"] = False
            stage_result["output"] = f"Unknown stage: {stage}"
        
        stage_result["finished_at"] = datetime.now().isoformat()
        results.append(stage_result)
        
        if not stage_result["success"]:
            overall_success = False
            break  # Stop pipeline on failure
    
    return {
        "success": overall_success,
        "stages": results,
        "total_stages": len(stages),
        "completed_stages": len(results)
    }


def get_pipeline_status() -> Dict[str, Any]:
    """Retourne le statut du pipeline."""
    # En production, ceci lirait depuis un fichier d'état
    return {
        "last_run": None,
        "status": "idle",
        "stages": ["lint", "test", "build"]
    }


# ============================================================================
# Health Checks
# ============================================================================

def system_health() -> Dict[str, Any]:
    """
    Vérifie la santé du système.
    """
    import platform
    
    health = {
        "timestamp": datetime.now().isoformat(),
        "status": "healthy",
        "checks": []
    }
    
    # Check Python
    health["checks"].append({
        "name": "python",
        "status": "ok",
        "version": platform.python_version()
    })
    
    # Check disk space
    try:
        total, used, free = shutil.disk_usage(_BASE_DIR)
        free_gb = free / (1024**3)
        health["checks"].append({
            "name": "disk_space",
            "status": "ok" if free_gb > 1 else "warning",
            "free_gb": round(free_gb, 2)
        })
        if free_gb < 1:
            health["status"] = "warning"
    except Exception:
        health["checks"].append({"name": "disk_space", "status": "error"})
    
    # Check Docker
    docker_status = check_docker()
    health["checks"].append({
        "name": "docker",
        "status": "ok" if docker_status.get("available") else "unavailable",
        "version": docker_status.get("version", "N/A")
    })
    
    # Check dependencies
    required_dirs = ["src", "tests", "addons", "data"]
    for dir_name in required_dirs:
        exists = (_BASE_DIR / dir_name).exists()
        health["checks"].append({
            "name": f"dir_{dir_name}",
            "status": "ok" if exists else "missing"
        })
        if not exists:
            health["status"] = "degraded"
    
    return health


def readiness_probe() -> Dict[str, Any]:
    """Probe de readiness pour K8s."""
    return {
        "ready": True,
        "timestamp": datetime.now().isoformat()
    }


def liveness_probe() -> Dict[str, Any]:
    """Probe de liveness pour K8s."""
    return {
        "alive": True,
        "timestamp": datetime.now().isoformat()
    }


# ============================================================================
# Configuration
# ============================================================================

def get_config() -> Dict[str, Any]:
    """Retourne la configuration."""
    _load_config()
    return _config.copy()


def update_config(new_config: Dict) -> Dict[str, Any]:
    """Met à jour la configuration."""
    global _config
    _config.update(new_config)
    _save_config()
    return {"success": True, "config": _config}


# ============================================================================
# Hooks
# ============================================================================

def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_config()


# Export
__all__ = [
    "check_docker",
    "docker_build",
    "docker_images",
    "docker_containers",
    "docker_run",
    "docker_stop",
    "docker_logs",
    "docker_push",
    "run_pipeline",
    "get_pipeline_status",
    "system_health",
    "readiness_probe",
    "liveness_probe",
    "get_config",
    "update_config",
    "register"
]
