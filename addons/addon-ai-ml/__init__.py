#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on AI/ML : Intelligence Artificielle et Machine Learning pour Camoufox Optimizer.

Fonctionnalités:
- Prédictions ML (succès checkout basé sur historique)
- Recommandations profils/configs
- Détection d'anomalies
- Analyse de patterns
- Assistant IA (chatbot)

Note: Utilise des modèles simples sans dépendances lourdes (sklearn optionnel).
"""

import json
import logging
import math
import random
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-ai-ml")
_BASE_DIR = _ADDON_DIR.parent.parent
_DATA_DIR = _BASE_DIR / "data"
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_MODEL_PATH = _DATA_DIR / "ai_ml_model.json"
_logger = logging.getLogger("addon-ai-ml")

# État du modèle
_model_state: Dict[str, Any] = {
    "trained": False,
    "last_training": None,
    "accuracy": 0.0,
    "feature_weights": {},
    "predictions_count": 0
}


def _load_metrics() -> Dict:
    """Charge les métriques historiques."""
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            _logger.warning(f"[ai-ml] Erreur chargement métriques: {e}")
    return {"runs": [], "success_count": 0, "failure_count": 0}


def _load_model() -> Dict:
    """Charge le modèle sauvegardé."""
    global _model_state
    if _MODEL_PATH.exists():
        try:
            with open(_MODEL_PATH, "r", encoding="utf-8") as f:
                _model_state = json.load(f)
                _logger.debug(f"[ai-ml] Modèle chargé (trained={_model_state.get('trained')})")
        except Exception as e:
            _logger.warning(f"[ai-ml] Erreur chargement modèle: {e}")
    return _model_state


def _save_model():
    """Sauvegarde le modèle."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_MODEL_PATH, "w", encoding="utf-8") as f:
            json.dump(_model_state, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ============================================================================
# Prédictions ML
# ============================================================================

def train_model() -> Dict[str, Any]:
    """
    Entraîne le modèle de prédiction basé sur l'historique.
    Utilise une régression logistique simplifiée.
    """
    global _model_state
    
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    if len(runs) < 10:
        return {
            "success": False,
            "error": "Pas assez de données (minimum 10 runs)",
            "runs_count": len(runs)
        }
    
    # Extraire les features
    feature_stats = defaultdict(lambda: {"success": 0, "total": 0})
    
    for run in runs:
        profile = run.get("profile", "unknown")
        status = run.get("status", "")
        url = (run.get("urls") or [""])[0]
        domain = url.split("/")[2] if url and len(url.split("/")) > 2 else "unknown"
        
        # Stats par profil
        feature_stats[f"profile:{profile}"]["total"] += 1
        if status == "success":
            feature_stats[f"profile:{profile}"]["success"] += 1
        
        # Stats par domaine
        feature_stats[f"domain:{domain}"]["total"] += 1
        if status == "success":
            feature_stats[f"domain:{domain}"]["success"] += 1
    
    # Calculer les poids (probabilités de succès)
    weights = {}
    for feature, stats in feature_stats.items():
        if stats["total"] > 0:
            weights[feature] = stats["success"] / stats["total"]
    
    # Calculer l'accuracy sur les données
    correct = 0
    for run in runs:
        prediction = predict_success(
            run.get("profile", ""),
            (run.get("urls") or [""])[0],
            weights
        )
        actual = run.get("status") == "success"
        if (prediction > 0.5) == actual:
            correct += 1
    
    accuracy = correct / len(runs) if runs else 0
    
    _model_state = {
        "trained": True,
        "last_training": datetime.now().isoformat(),
        "accuracy": round(accuracy, 4),
        "feature_weights": weights,
        "predictions_count": 0,
        "training_samples": len(runs)
    }
    _save_model()
    
    return {
        "success": True,
        "accuracy": accuracy,
        "features_count": len(weights),
        "training_samples": len(runs)
    }


def predict_success(profile: str, url: str, weights: Dict = None) -> float:
    """
    Prédit la probabilité de succès d'un checkout.
    
    Returns:
        Probabilité entre 0 et 1
    """
    if weights is None:
        _load_model()
        weights = _model_state.get("feature_weights", {})
    
    if not weights:
        return 0.5  # Pas de modèle, retourne 50%
    
    domain = url.split("/")[2] if url and len(url.split("/")) > 2 else "unknown"
    
    # Combiner les probabilités
    profile_weight = weights.get(f"profile:{profile}", 0.5)
    domain_weight = weights.get(f"domain:{domain}", 0.5)
    
    # Moyenne pondérée
    prediction = (profile_weight * 0.6 + domain_weight * 0.4)
    
    _model_state["predictions_count"] = _model_state.get("predictions_count", 0) + 1
    
    return round(prediction, 4)


def get_predictions_batch(items: List[Dict]) -> List[Dict]:
    """Prédit le succès pour plusieurs items."""
    results = []
    for item in items:
        prob = predict_success(item.get("profile", ""), item.get("url", ""))
        results.append({
            "profile": item.get("profile"),
            "url": item.get("url"),
            "success_probability": prob,
            "recommendation": "GO" if prob > 0.6 else "CAUTION" if prob > 0.4 else "AVOID"
        })
    return results


# ============================================================================
# Recommandations
# ============================================================================

def get_recommendations(url: str = None, limit: int = 5) -> Dict[str, Any]:
    """
    Génère des recommandations de profils/configs.
    """
    _load_model()
    weights = _model_state.get("feature_weights", {})
    
    if not weights:
        return {
            "success": False,
            "error": "Modèle non entraîné",
            "recommendations": []
        }
    
    # Extraire les profils et leurs scores
    profiles = []
    for feature, weight in weights.items():
        if feature.startswith("profile:"):
            profile_name = feature.replace("profile:", "")
            profiles.append({
                "profile": profile_name,
                "score": weight,
                "recommendation": "Excellent" if weight > 0.7 else "Bon" if weight > 0.5 else "À améliorer"
            })
    
    # Trier par score
    profiles.sort(key=lambda x: x["score"], reverse=True)
    
    return {
        "success": True,
        "recommendations": profiles[:limit],
        "best_profile": profiles[0] if profiles else None
    }


def recommend_config_for_url(url: str) -> Dict[str, Any]:
    """Recommande une configuration pour une URL donnée."""
    domain = url.split("/")[2] if url and len(url.split("/")) > 2 else "unknown"
    
    _load_model()
    weights = _model_state.get("feature_weights", {})
    
    domain_score = weights.get(f"domain:{domain}", 0.5)
    
    return {
        "url": url,
        "domain": domain,
        "historical_success_rate": domain_score,
        "recommendation": "Utiliser profil à haut taux de succès" if domain_score < 0.5 else "Configuration standard OK",
        "suggested_settings": {
            "timeout": 30 if domain_score < 0.5 else 20,
            "retry_count": 3 if domain_score < 0.5 else 1,
            "delay_between_actions": 1.5 if domain_score < 0.5 else 0.5
        }
    }


# ============================================================================
# Détection d'anomalies
# ============================================================================

def detect_anomalies(window_hours: int = 24) -> Dict[str, Any]:
    """
    Détecte les anomalies dans les patterns de checkout.
    """
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    if len(runs) < 20:
        return {
            "success": False,
            "error": "Pas assez de données pour la détection d'anomalies",
            "anomalies": []
        }
    
    anomalies = []
    
    # Calculer le taux de succès moyen
    success_count = sum(1 for r in runs if r.get("status") == "success")
    avg_rate = success_count / len(runs)
    
    # Analyser les runs récents
    cutoff = datetime.now() - timedelta(hours=window_hours)
    recent_runs = []
    
    for run in runs:
        try:
            started = run.get("started_at", "")
            if started:
                run_time = datetime.fromisoformat(started.replace("Z", "+00:00"))
                if run_time.replace(tzinfo=None) > cutoff:
                    recent_runs.append(run)
        except Exception:
            pass
    
    if recent_runs:
        recent_success = sum(1 for r in recent_runs if r.get("status") == "success")
        recent_rate = recent_success / len(recent_runs)
        
        # Détecter baisse significative
        if recent_rate < avg_rate * 0.7:
            anomalies.append({
                "type": "success_rate_drop",
                "severity": "high",
                "message": f"Taux de succès en baisse: {recent_rate:.1%} vs moyenne {avg_rate:.1%}",
                "recent_rate": recent_rate,
                "average_rate": avg_rate
            })
        
        # Détecter pic d'échecs
        recent_failures = len(recent_runs) - recent_success
        if recent_failures > 5 and recent_rate < 0.3:
            anomalies.append({
                "type": "failure_spike",
                "severity": "critical",
                "message": f"{recent_failures} échecs récents détectés",
                "failures": recent_failures
            })
    
    return {
        "success": True,
        "anomalies": anomalies,
        "analyzed_runs": len(recent_runs),
        "window_hours": window_hours
    }


# ============================================================================
# Analyse de patterns
# ============================================================================

def analyze_patterns() -> Dict[str, Any]:
    """
    Analyse les patterns dans les données de checkout.
    """
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    if not runs:
        return {"success": False, "error": "Aucune donnée", "patterns": []}
    
    patterns = []
    
    # Pattern par heure
    hour_stats = defaultdict(lambda: {"success": 0, "total": 0})
    for run in runs:
        try:
            started = run.get("started_at", "")
            if started:
                hour = datetime.fromisoformat(started.replace("Z", "+00:00")).hour
                hour_stats[hour]["total"] += 1
                if run.get("status") == "success":
                    hour_stats[hour]["success"] += 1
        except Exception:
            pass
    
    # Trouver la meilleure heure
    best_hour = max(hour_stats.keys(), key=lambda h: hour_stats[h]["success"] / max(hour_stats[h]["total"], 1)) if hour_stats else None
    if best_hour is not None:
        patterns.append({
            "type": "best_hour",
            "value": best_hour,
            "description": f"Meilleur taux de succès à {best_hour}h",
            "success_rate": hour_stats[best_hour]["success"] / hour_stats[best_hour]["total"]
        })
    
    # Pattern par jour de semaine
    day_stats = defaultdict(lambda: {"success": 0, "total": 0})
    for run in runs:
        try:
            started = run.get("started_at", "")
            if started:
                day = datetime.fromisoformat(started.replace("Z", "+00:00")).strftime("%A")
                day_stats[day]["total"] += 1
                if run.get("status") == "success":
                    day_stats[day]["success"] += 1
        except Exception:
            pass
    
    best_day = max(day_stats.keys(), key=lambda d: day_stats[d]["success"] / max(day_stats[d]["total"], 1)) if day_stats else None
    if best_day:
        patterns.append({
            "type": "best_day",
            "value": best_day,
            "description": f"Meilleur jour: {best_day}",
            "success_rate": day_stats[best_day]["success"] / day_stats[best_day]["total"]
        })
    
    return {
        "success": True,
        "patterns": patterns,
        "total_runs_analyzed": len(runs)
    }


# ============================================================================
# Assistant IA (Chatbot simple)
# ============================================================================

def chat(message: str) -> Dict[str, Any]:
    """
    Assistant IA simple basé sur des règles.
    """
    message_lower = message.lower()
    
    # Charger les stats
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    success_count = sum(1 for r in runs if r.get("status") == "success")
    total = len(runs)
    rate = success_count / total if total else 0
    
    # Réponses basées sur les mots-clés
    if any(word in message_lower for word in ["stats", "statistiques", "résultats"]):
        return {
            "response": f"📊 Statistiques actuelles:\n"
                       f"- Total runs: {total}\n"
                       f"- Succès: {success_count}\n"
                       f"- Taux de réussite: {rate:.1%}",
            "type": "stats"
        }
    
    if any(word in message_lower for word in ["conseil", "recommandation", "suggestion"]):
        reco = get_recommendations(limit=3)
        if reco.get("recommendations"):
            profiles = ", ".join([r["profile"] for r in reco["recommendations"][:3]])
            return {
                "response": f"💡 Je recommande ces profils: {profiles}\n"
                           f"Basé sur l'analyse de {total} runs.",
                "type": "recommendation"
            }
    
    if any(word in message_lower for word in ["anomalie", "problème", "erreur"]):
        anomalies = detect_anomalies()
        if anomalies.get("anomalies"):
            return {
                "response": f"⚠️ {len(anomalies['anomalies'])} anomalie(s) détectée(s):\n" +
                           "\n".join([f"- {a['message']}" for a in anomalies["anomalies"]]),
                "type": "anomaly"
            }
        return {
            "response": "✅ Aucune anomalie détectée. Tout semble normal!",
            "type": "anomaly"
        }
    
    if any(word in message_lower for word in ["prédiction", "prévoir", "chance"]):
        return {
            "response": f"🔮 Pour une prédiction, j'ai besoin du profil et de l'URL.\n"
                       f"Utilisez l'API /api/ai/predict avec les paramètres.",
            "type": "help"
        }
    
    if any(word in message_lower for word in ["aide", "help", "commandes"]):
        return {
            "response": "🤖 Je peux vous aider avec:\n"
                       "- 'stats' - Voir les statistiques\n"
                       "- 'conseil' - Obtenir des recommandations\n"
                       "- 'anomalie' - Détecter les problèmes\n"
                       "- 'prédiction' - Prédire le succès",
            "type": "help"
        }
    
    return {
        "response": f"🤖 Je suis l'assistant IA. Votre taux de succès actuel est de {rate:.1%}. "
                   f"Tapez 'aide' pour voir ce que je peux faire.",
        "type": "default"
    }


# ============================================================================
# API et Hooks
# ============================================================================

def get_model_status() -> Dict[str, Any]:
    """Retourne le statut du modèle ML."""
    _load_model()
    return {
        "trained": _model_state.get("trained", False),
        "last_training": _model_state.get("last_training"),
        "accuracy": _model_state.get("accuracy", 0),
        "features_count": len(_model_state.get("feature_weights", {})),
        "predictions_count": _model_state.get("predictions_count", 0)
    }


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_model()


# Export des fonctions
__all__ = [
    "train_model",
    "predict_success",
    "get_predictions_batch",
    "get_recommendations",
    "recommend_config_for_url",
    "detect_anomalies",
    "analyze_patterns",
    "chat",
    "get_model_status",
    "register"
]
