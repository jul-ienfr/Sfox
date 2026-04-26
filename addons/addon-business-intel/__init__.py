#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Business Intelligence : Analytics business et reporting exécutif.

Fonctionnalités:
- Analyse financière (ROI, coûts)
- Business metrics (CLV, conversion)
- Forecasting & scénarios
- Executive dashboards
- KPIs personnalisés
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import defaultdict
import math

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_BI_CONFIG_PATH = _DATA_DIR / "business_intel_config.json"
_logger = setup_logger("addon-business-intel")

# Configuration par défaut
_config: Dict[str, Any] = {
    "currency": "EUR",
    "cost_per_run": 0.05,
    "revenue_per_success": 10.0,
    "target_success_rate": 0.75,
    "target_daily_runs": 100
}


def _load_metrics() -> Dict:
    """Charge les métriques."""
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            _logger.warning(f"[business-intel] Erreur chargement métriques: {e}")
    return {"runs": [], "success_count": 0, "failure_count": 0}


def _load_config():
    """Charge la configuration."""
    global _config
    if _BI_CONFIG_PATH.exists():
        try:
            with open(_BI_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception as e:
            _logger.warning(f"[business-intel] Erreur chargement config: {e}")


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_BI_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ============================================================================
# Analyse Financière
# ============================================================================

def calculate_roi(period_days: int = 30) -> Dict[str, Any]:
    """
    Calcule le ROI (Return on Investment) sur une période.
    """
    _load_config()
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    # Filtrer par période
    cutoff = datetime.now() - timedelta(days=period_days)
    period_runs = []
    
    for run in runs:
        try:
            started = run.get("started_at", "")
            if started:
                run_time = datetime.fromisoformat(started.replace("Z", "+00:00"))
                if run_time.replace(tzinfo=None) > cutoff:
                    period_runs.append(run)
        except Exception:
            pass
    
    total_runs = len(period_runs)
    success_count = sum(1 for r in period_runs if r.get("status") == "success")
    
    # Calculs financiers
    total_cost = total_runs * _config.get("cost_per_run", 0.05)
    total_revenue = success_count * _config.get("revenue_per_success", 10.0)
    profit = total_revenue - total_cost
    
    roi = ((total_revenue - total_cost) / total_cost * 100) if total_cost > 0 else 0
    
    return {
        "success": True,
        "period_days": period_days,
        "total_runs": total_runs,
        "success_count": success_count,
        "financials": {
            "currency": _config.get("currency", "EUR"),
            "total_cost": round(total_cost, 2),
            "total_revenue": round(total_revenue, 2),
            "profit": round(profit, 2),
            "roi_percent": round(roi, 2)
        },
        "metrics": {
            "cost_per_run": _config.get("cost_per_run"),
            "revenue_per_success": _config.get("revenue_per_success"),
            "success_rate": round(success_count / total_runs * 100, 2) if total_runs else 0
        }
    }


def cost_analysis(period_days: int = 30) -> Dict[str, Any]:
    """
    Analyse détaillée des coûts.
    """
    _load_config()
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    # Coûts par profil
    profile_costs = defaultdict(lambda: {"runs": 0, "cost": 0})
    
    for run in runs:
        profile = run.get("profile", "unknown")
        profile_costs[profile]["runs"] += 1
        profile_costs[profile]["cost"] += _config.get("cost_per_run", 0.05)
    
    # Top 5 profils les plus coûteux
    sorted_profiles = sorted(
        profile_costs.items(),
        key=lambda x: x[1]["cost"],
        reverse=True
    )[:5]
    
    return {
        "success": True,
        "total_cost": sum(p["cost"] for p in profile_costs.values()),
        "cost_per_run": _config.get("cost_per_run"),
        "top_costly_profiles": [
            {"profile": name, **data}
            for name, data in sorted_profiles
        ]
    }


# ============================================================================
# Business Metrics
# ============================================================================

def get_kpis() -> Dict[str, Any]:
    """
    Calcule les KPIs business principaux.
    """
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    total = len(runs)
    success = sum(1 for r in runs if r.get("status") == "success")
    
    # KPIs
    success_rate = success / total * 100 if total else 0
    target_rate = _config.get("target_success_rate", 0.75) * 100
    
    # Calcul de la vélocité (runs par jour)
    if runs:
        try:
            dates = []
            for r in runs:
                started = r.get("started_at", "")
                if started:
                    dates.append(datetime.fromisoformat(started.replace("Z", "+00:00")))
            
            if len(dates) >= 2:
                span_days = (max(dates) - min(dates)).days or 1
                velocity = total / span_days
            else:
                velocity = total
        except Exception:
            velocity = 0
    else:
        velocity = 0
    
    return {
        "success": True,
        "kpis": {
            "total_runs": total,
            "success_count": success,
            "success_rate": round(success_rate, 2),
            "target_success_rate": target_rate,
            "rate_vs_target": round(success_rate - target_rate, 2),
            "daily_velocity": round(velocity, 2),
            "target_velocity": _config.get("target_daily_runs", 100)
        },
        "status": {
            "success_rate": "on_track" if success_rate >= target_rate else "below_target",
            "velocity": "on_track" if velocity >= _config.get("target_daily_runs", 100) else "below_target"
        }
    }


def conversion_funnel() -> Dict[str, Any]:
    """
    Analyse du funnel de conversion.
    """
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    total = len(runs)
    
    # Étapes du funnel (simulées)
    stages = {
        "initiated": total,
        "page_loaded": int(total * 0.95),
        "form_filled": int(total * 0.85),
        "payment_started": int(total * 0.70),
        "completed": sum(1 for r in runs if r.get("status") == "success")
    }
    
    # Calcul des taux de conversion entre étapes
    funnel = []
    prev_count = None
    for stage, count in stages.items():
        rate = (count / prev_count * 100) if prev_count else 100
        funnel.append({
            "stage": stage,
            "count": count,
            "conversion_rate": round(rate, 2),
            "drop_off": prev_count - count if prev_count else 0
        })
        prev_count = count
    
    return {
        "success": True,
        "funnel": funnel,
        "overall_conversion": round(stages["completed"] / stages["initiated"] * 100, 2) if stages["initiated"] else 0
    }


# ============================================================================
# Forecasting
# ============================================================================

def forecast(days_ahead: int = 30) -> Dict[str, Any]:
    """
    Prévisions basées sur les données historiques.
    """
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    if len(runs) < 7:
        return {"success": False, "error": "Pas assez de données pour les prévisions (min 7 jours)"}
    
    # Calculer les tendances
    daily_counts = defaultdict(int)
    daily_success = defaultdict(int)
    
    for run in runs:
        try:
            started = run.get("started_at", "")
            if started:
                date = datetime.fromisoformat(started.replace("Z", "+00:00")).date()
                daily_counts[str(date)] += 1
                if run.get("status") == "success":
                    daily_success[str(date)] += 1
        except Exception:
            pass
    
    if not daily_counts:
        return {"success": False, "error": "Impossible de calculer les tendances"}
    
    # Moyenne mobile
    values = list(daily_counts.values())
    avg_daily = sum(values) / len(values)
    
    success_values = list(daily_success.values())
    avg_success = sum(success_values) / len(success_values) if success_values else 0
    
    # Prévisions simples (linéaires)
    forecasts = []
    for i in range(days_ahead):
        future_date = datetime.now() + timedelta(days=i+1)
        forecasts.append({
            "date": future_date.strftime("%Y-%m-%d"),
            "predicted_runs": round(avg_daily),
            "predicted_success": round(avg_success),
            "confidence": 0.8 - (i * 0.01)  # Confiance décroissante
        })
    
    return {
        "success": True,
        "days_ahead": days_ahead,
        "forecasts": forecasts,
        "summary": {
            "total_predicted_runs": round(avg_daily * days_ahead),
            "total_predicted_success": round(avg_success * days_ahead),
            "predicted_revenue": round(avg_success * days_ahead * _config.get("revenue_per_success", 10), 2)
        }
    }


def scenario_analysis(scenarios: List[Dict] = None) -> Dict[str, Any]:
    """
    Analyse de scénarios what-if.
    """
    if scenarios is None:
        scenarios = [
            {"name": "Optimiste", "success_rate_modifier": 1.2, "volume_modifier": 1.3},
            {"name": "Base", "success_rate_modifier": 1.0, "volume_modifier": 1.0},
            {"name": "Pessimiste", "success_rate_modifier": 0.8, "volume_modifier": 0.7}
        ]
    
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    total = len(runs)
    success = sum(1 for r in runs if r.get("status") == "success")
    base_rate = success / total if total else 0.5
    
    results = []
    for scenario in scenarios:
        projected_runs = total * scenario.get("volume_modifier", 1.0)
        projected_rate = min(1.0, base_rate * scenario.get("success_rate_modifier", 1.0))
        projected_success = projected_runs * projected_rate
        
        cost = projected_runs * _config.get("cost_per_run", 0.05)
        revenue = projected_success * _config.get("revenue_per_success", 10)
        
        results.append({
            "scenario": scenario.get("name"),
            "projected_runs": round(projected_runs),
            "projected_success_rate": round(projected_rate * 100, 2),
            "projected_success": round(projected_success),
            "projected_cost": round(cost, 2),
            "projected_revenue": round(revenue, 2),
            "projected_profit": round(revenue - cost, 2)
        })
    
    return {
        "success": True,
        "scenarios": results
    }


# ============================================================================
# Executive Dashboard
# ============================================================================

def executive_summary() -> Dict[str, Any]:
    """
    Génère un résumé exécutif complet.
    """
    roi = calculate_roi(30)
    kpis = get_kpis()
    forecast_data = forecast(7)
    
    return {
        "success": True,
        "generated_at": datetime.now().isoformat(),
        "period": "Last 30 days",
        "highlights": {
            "roi": roi.get("financials", {}).get("roi_percent", 0),
            "profit": roi.get("financials", {}).get("profit", 0),
            "success_rate": kpis.get("kpis", {}).get("success_rate", 0),
            "daily_velocity": kpis.get("kpis", {}).get("daily_velocity", 0)
        },
        "status": kpis.get("status", {}),
        "7_day_forecast": forecast_data.get("summary", {}),
        "recommendations": _generate_recommendations(roi, kpis)
    }


def _generate_recommendations(roi: Dict, kpis: Dict) -> List[str]:
    """Génère des recommandations basées sur les données."""
    recommendations = []
    
    success_rate = kpis.get("kpis", {}).get("success_rate", 0)
    target_rate = kpis.get("kpis", {}).get("target_success_rate", 75)
    
    if success_rate < target_rate:
        recommendations.append(f"📉 Taux de succès ({success_rate}%) sous la cible ({target_rate}%). Optimisez les configurations.")
    
    roi_percent = roi.get("financials", {}).get("roi_percent", 0)
    if roi_percent < 100:
        recommendations.append(f"💰 ROI faible ({roi_percent}%). Réduisez les coûts ou augmentez les conversions.")
    
    velocity = kpis.get("kpis", {}).get("daily_velocity", 0)
    target_velocity = kpis.get("kpis", {}).get("target_velocity", 100)
    
    if velocity < target_velocity * 0.8:
        recommendations.append(f"🚀 Volume ({velocity}/jour) sous la cible. Augmentez l'activité.")
    
    if not recommendations:
        recommendations.append("✅ Tous les indicateurs sont dans les objectifs!")
    
    return recommendations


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
    "calculate_roi",
    "cost_analysis",
    "get_kpis",
    "conversion_funnel",
    "forecast",
    "scenario_analysis",
    "executive_summary",
    "get_config",
    "update_config",
    "register"
]
