#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Monitoring : métriques (succès/échec) et surveillance dispo produit.
Stocke les runs dans data/addon_monitoring_metrics.json.
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timezone

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_metrics = {"runs": [], "success_count": 0, "failure_count": 0}
_logger = setup_logger("addon-monitoring")


def _load_metrics():
    global _metrics
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                _metrics = json.load(f)
        except Exception as e:
            _logger.warning(f"[monitoring] Erreur chargement métriques: {e}")
    _metrics.setdefault("runs", [])
    _metrics.setdefault("success_count", 0)
    _metrics.setdefault("failure_count", 0)


def _save_metrics():
    _BASE_DIR.mkdir(exist_ok=True)
    data_dir = _BASE_DIR / "data"
    data_dir.mkdir(exist_ok=True)
    try:
        with open(_METRICS_PATH, "w", encoding="utf-8") as f:
            json.dump(_metrics, f, indent=2, ensure_ascii=False)
    except Exception as e:
        _logger.error(f"[monitoring] CRITICAL - Erreur sauvegarde métriques: {e}")


def _before_run(profile_name=None, urls=None, config=None, **kwargs):
    _load_metrics()
    _metrics["runs"].append({
        "profile": profile_name,
        "urls": urls[:1] if urls else [],
        "started_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "status": "running",
    })
    # Garder les N derniers runs
    if len(_metrics["runs"]) > 500:
        _metrics["runs"] = _metrics["runs"][-500:]
    _save_metrics()


def _on_success(profile_name=None, urls=None, **kwargs):
    _load_metrics()
    _metrics["success_count"] = _metrics.get("success_count", 0) + 1
    if _metrics["runs"]:
        _metrics["runs"][-1]["status"] = "success"
        _metrics["runs"][-1]["finished_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    _save_metrics()


def _on_failure(profile_name=None, urls=None, **kwargs):
    _load_metrics()
    _metrics["failure_count"] = _metrics.get("failure_count", 0) + 1
    if _metrics["runs"]:
        _metrics["runs"][-1]["status"] = "failure"
        _metrics["runs"][-1]["finished_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    _save_metrics()


def _after_run(**kwargs):
    """Marque le dernier run comme terminé s'il est encore 'running' (crash, arrêt manuel, etc.)."""
    _load_metrics()
    if _metrics["runs"] and _metrics["runs"][-1].get("status") == "running":
        _metrics["runs"][-1]["status"] = "finished"
        _metrics["runs"][-1]["finished_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        _save_metrics()


def register(register_hook):
    register_hook("before_run", _before_run)
    register_hook("after_run", _after_run)
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)
