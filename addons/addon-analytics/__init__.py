#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Analytics : Stats, KPIs, graphiques, heatmaps, tendances.
Centralise toutes les métriques et analyses du système.
"""

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
from collections import defaultdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_ANALYTICS_PATH = _DATA_DIR / "addon_analytics_data.json"
_logger = setup_logger("addon-analytics")
_config: Dict[str, Any] = {}

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "retention_days": 90,
    "auto_refresh_interval": 30,
    "default_period": "7d",
    "kpis": ["success_rate", "total_runs", "avg_duration", "cost_per_checkout"],
    "cost_per_captcha": 0.003,
    "cost_per_proxy_request": 0.001
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration de l'addon."""
    global _config
    config_path = _DATA_DIR / "addon_analytics_config.json"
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
    config_path = _DATA_DIR / "addon_analytics_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config analytics: {e}")
        return False


# ========== Métriques Core ==========

def _load_metrics() -> Dict[str, Any]:
    """Charge les métriques depuis addon_monitoring_metrics.json."""
    data = {"runs": [], "success_count": 0, "failure_count": 0}
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass
    return data


def get_overview() -> Dict[str, Any]:
    """Retourne les statistiques globales."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    success = sum(1 for r in runs if r.get("status") == "success")
    failed = sum(1 for r in runs if r.get("status") in ("failed", "error"))
    total = len(runs)
    
    # Durées moyennes
    durations = [r.get("duration", 0) for r in runs if r.get("duration")]
    avg_duration = sum(durations) / len(durations) if durations else 0
    
    # Tendances (comparaison avec période précédente)
    now = datetime.now()
    week_ago = now - timedelta(days=7)
    two_weeks_ago = now - timedelta(days=14)
    
    this_week = [r for r in runs if _parse_date(r.get("timestamp", "")) >= week_ago]
    last_week = [r for r in runs if two_weeks_ago <= _parse_date(r.get("timestamp", "")) < week_ago]
    
    this_week_success = sum(1 for r in this_week if r.get("status") == "success")
    last_week_success = sum(1 for r in last_week if r.get("status") == "success")
    
    trend = 0
    if last_week_success > 0:
        trend = round((this_week_success - last_week_success) / last_week_success * 100, 1)
    
    return {
        "total_runs": total,
        "success_count": success,
        "failure_count": failed,
        "success_rate": round(success / total * 100, 1) if total > 0 else 0,
        "avg_duration": round(avg_duration, 2),
        "trend_percent": trend,
        "trend_direction": "up" if trend > 0 else "down" if trend < 0 else "stable"
    }


def get_stats_by_period(period: str = "7d") -> Dict[str, Any]:
    """Retourne les stats pour une période donnée."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    # Parser la période
    days = 7
    if period == "24h":
        days = 1
    elif period == "7d":
        days = 7
    elif period == "30d":
        days = 30
    elif period == "90d":
        days = 90
    elif period == "all":
        days = 9999
    
    cutoff = datetime.now() - timedelta(days=days)
    filtered = [r for r in runs if _parse_date(r.get("timestamp", "")) >= cutoff]
    
    success = sum(1 for r in filtered if r.get("status") == "success")
    failed = sum(1 for r in filtered if r.get("status") in ("failed", "error"))
    
    return {
        "period": period,
        "total": len(filtered),
        "success": success,
        "failed": failed,
        "success_rate": round(success / len(filtered) * 100, 1) if filtered else 0
    }


def get_stats_by_site() -> List[Dict[str, Any]]:
    """Retourne les stats groupées par site."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    by_site = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0, "durations": []})
    
    for run in runs:
        site = run.get("site", run.get("url", "unknown"))
        if "/" in site:
            # Extraire le domaine
            try:
                from urllib.parse import urlparse
                site = urlparse(site).netloc or site
            except Exception:
                pass
        
        by_site[site]["total"] += 1
        if run.get("status") == "success":
            by_site[site]["success"] += 1
        else:
            by_site[site]["failed"] += 1
        
        if run.get("duration"):
            by_site[site]["durations"].append(run["duration"])
    
    result = []
    for site, data in by_site.items():
        avg_dur = sum(data["durations"]) / len(data["durations"]) if data["durations"] else 0
        result.append({
            "site": site,
            "total": data["total"],
            "success": data["success"],
            "failed": data["failed"],
            "success_rate": round(data["success"] / data["total"] * 100, 1) if data["total"] > 0 else 0,
            "avg_duration": round(avg_dur, 2)
        })
    
    return sorted(result, key=lambda x: x["total"], reverse=True)


def get_stats_by_platform() -> List[Dict[str, Any]]:
    """Retourne les stats groupées par plateforme (Shopify, WooCommerce, etc.)."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    by_platform = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
    
    for run in runs:
        platform = run.get("platform", "unknown")
        by_platform[platform]["total"] += 1
        if run.get("status") == "success":
            by_platform[platform]["success"] += 1
        else:
            by_platform[platform]["failed"] += 1
    
    result = []
    for platform, data in by_platform.items():
        result.append({
            "platform": platform,
            "total": data["total"],
            "success": data["success"],
            "failed": data["failed"],
            "success_rate": round(data["success"] / data["total"] * 100, 1) if data["total"] > 0 else 0
        })
    
    return sorted(result, key=lambda x: x["total"], reverse=True)


def get_stats_by_gateway() -> List[Dict[str, Any]]:
    """Retourne les stats groupées par passerelle de paiement."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    by_gateway = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
    
    for run in runs:
        gateway = run.get("payment_gateway", "unknown")
        by_gateway[gateway]["total"] += 1
        if run.get("status") == "success":
            by_gateway[gateway]["success"] += 1
        else:
            by_gateway[gateway]["failed"] += 1
    
    result = []
    for gateway, data in by_gateway.items():
        result.append({
            "gateway": gateway,
            "total": data["total"],
            "success": data["success"],
            "failed": data["failed"],
            "success_rate": round(data["success"] / data["total"] * 100, 1) if data["total"] > 0 else 0
        })
    
    return sorted(result, key=lambda x: x["total"], reverse=True)


def get_heatmap_data() -> List[Dict[str, Any]]:
    """Retourne les données pour le heatmap d'activité (heure x jour)."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    # Matrice 7 jours x 24 heures
    heatmap = [[0 for _ in range(24)] for _ in range(7)]
    
    for run in runs:
        ts = _parse_date(run.get("timestamp", ""))
        if ts:
            day = ts.weekday()  # 0=Lundi, 6=Dimanche
            hour = ts.hour
            heatmap[day][hour] += 1
    
    # Convertir en format utilisable
    result = []
    days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
    for day_idx, day_data in enumerate(heatmap):
        for hour, count in enumerate(day_data):
            result.append({
                "day": days[day_idx],
                "day_index": day_idx,
                "hour": hour,
                "count": count
            })
    
    return result


def get_timeline_data(period: str = "7d", granularity: str = "day") -> List[Dict[str, Any]]:
    """Retourne les données pour les graphiques temporels."""
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    # Filtrer par période
    days = {"24h": 1, "7d": 7, "30d": 30, "90d": 90, "all": 9999}.get(period, 7)
    cutoff = datetime.now() - timedelta(days=days)
    filtered = [r for r in runs if _parse_date(r.get("timestamp", "")) >= cutoff]
    
    # Grouper par granularité
    grouped = defaultdict(lambda: {"success": 0, "failed": 0, "total": 0})
    
    for run in filtered:
        ts = _parse_date(run.get("timestamp", ""))
        if not ts:
            continue
        
        if granularity == "hour":
            key = ts.strftime("%Y-%m-%d %H:00")
        elif granularity == "day":
            key = ts.strftime("%Y-%m-%d")
        elif granularity == "week":
            key = ts.strftime("%Y-W%W")
        else:
            key = ts.strftime("%Y-%m-%d")
        
        grouped[key]["total"] += 1
        if run.get("status") == "success":
            grouped[key]["success"] += 1
        else:
            grouped[key]["failed"] += 1
    
    result = []
    for date, data in sorted(grouped.items()):
        result.append({
            "date": date,
            "success": data["success"],
            "failed": data["failed"],
            "total": data["total"],
            "success_rate": round(data["success"] / data["total"] * 100, 1) if data["total"] > 0 else 0
        })
    
    return result


def get_leaderboard(limit: int = 10) -> List[Dict[str, Any]]:
    """Retourne le leaderboard des meilleurs sites."""
    sites = get_stats_by_site()
    # Trier par taux de succès, puis par volume
    sorted_sites = sorted(sites, key=lambda x: (x["success_rate"], x["total"]), reverse=True)
    return sorted_sites[:limit]


def get_kpis() -> Dict[str, Any]:
    """Retourne les KPIs principaux."""
    overview = get_overview()
    config = _load_config()
    
    # Calculer le coût estimé
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    captcha_count = sum(1 for r in runs if r.get("captcha_solved"))
    cost = captcha_count * config.get("cost_per_captcha", 0.003)
    cost_per_checkout = cost / overview["total_runs"] if overview["total_runs"] > 0 else 0
    
    return {
        "success_rate": overview["success_rate"],
        "total_runs": overview["total_runs"],
        "avg_duration": overview["avg_duration"],
        "cost_total": round(cost, 2),
        "cost_per_checkout": round(cost_per_checkout, 4),
        "trend": overview["trend_percent"],
        "trend_direction": overview["trend_direction"]
    }


def calculate_cost(runs_count: int = None, captcha_count: int = None) -> Dict[str, float]:
    """Calcule les coûts estimés."""
    config = _load_config()
    
    if runs_count is None or captcha_count is None:
        metrics = _load_metrics()
        runs = metrics.get("runs", [])
        runs_count = len(runs)
        captcha_count = sum(1 for r in runs if r.get("captcha_solved"))
    
    captcha_cost = captcha_count * config.get("cost_per_captcha", 0.003)
    proxy_cost = runs_count * config.get("cost_per_proxy_request", 0.001)
    total = captcha_cost + proxy_cost
    
    return {
        "captcha_cost": round(captcha_cost, 2),
        "proxy_cost": round(proxy_cost, 2),
        "total_cost": round(total, 2),
        "cost_per_run": round(total / runs_count, 4) if runs_count > 0 else 0
    }


# ========== Helpers ==========

def _parse_date(date_str: str) -> Optional[datetime]:
    """Parse une date depuis plusieurs formats."""
    if not date_str:
        return None
    
    formats = [
        "%Y-%m-%dT%H:%M:%S.%f",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d"
    ]
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str[:26], fmt)
        except ValueError:
            continue
    
    # Essayer timestamp Unix
    try:
        ts = float(date_str)
        if ts > 1e12:
            ts = ts / 1000
        return datetime.fromtimestamp(ts)
    except (ValueError, TypeError):
        pass
    
    return None


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")
    
    @bp.route("/overview", methods=["GET"])
    def api_overview():
        return jsonify(get_overview())
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        period = request.args.get("period", "7d")
        return jsonify(get_stats_by_period(period))
    
    @bp.route("/by-site", methods=["GET"])
    def api_by_site():
        return jsonify(get_stats_by_site())
    
    @bp.route("/by-platform", methods=["GET"])
    def api_by_platform():
        return jsonify(get_stats_by_platform())
    
    @bp.route("/by-gateway", methods=["GET"])
    def api_by_gateway():
        return jsonify(get_stats_by_gateway())
    
    @bp.route("/heatmap", methods=["GET"])
    def api_heatmap():
        return jsonify(get_heatmap_data())
    
    @bp.route("/timeline", methods=["GET"])
    def api_timeline():
        period = request.args.get("period", "7d")
        granularity = request.args.get("granularity", "day")
        return jsonify(get_timeline_data(period, granularity))
    
    @bp.route("/leaderboard", methods=["GET"])
    def api_leaderboard():
        limit = int(request.args.get("limit", 10))
        return jsonify(get_leaderboard(limit))
    
    @bp.route("/kpis", methods=["GET"])
    def api_kpis():
        return jsonify(get_kpis())
    
    @bp.route("/cost", methods=["GET"])
    def api_cost():
        return jsonify(calculate_cost())
    
    @bp.route("/config", methods=["GET"])
    def api_get_config():
        return jsonify(_load_config())
    
    @bp.route("/config", methods=["POST"])
    def api_save_config():
        data = request.get_json() or {}
        success = _save_config(data)
        return jsonify({"success": success})

except ImportError:
    bp = None


# ========== Hooks ==========

def on_checkout_complete(result: Dict[str, Any]) -> None:
    """Hook appelé quand un checkout est terminé."""
    # Les métriques sont déjà enregistrées par addon-monitoring
    pass


def on_checkout_failed(error: Dict[str, Any]) -> None:
    """Hook appelé quand un checkout échoue."""
    pass


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("on_checkout_success", on_checkout_complete)
        register_hook("on_checkout_failure", on_checkout_failed)
