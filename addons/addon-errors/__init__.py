#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Errors : Analyse d'erreurs, patterns, suggestions de fix, timeline.
Centralise la gestion et l'analyse des erreurs du système.
"""

import json
import logging
import re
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
_logger = setup_logger("addon-errors")
_ERRORS_FILE = _DATA_DIR / "checkout_errors.json"
_PATTERNS_FILE = _DATA_DIR / "error_patterns.json"
_config: Dict[str, Any] = {}

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "retention_days": 30,
    "auto_categorize": True,
    "suggest_fixes": True,
    "max_errors": 1000,
    "group_similar": True
}

# ========== Catégories d'erreurs ==========

ERROR_CATEGORIES = {
    "network": {
        "name": "Réseau",
        "icon": "🌐",
        "patterns": ["timeout", "connection", "network", "dns", "ssl", "certificate"]
    },
    "captcha": {
        "name": "CAPTCHA",
        "icon": "🤖",
        "patterns": ["captcha", "recaptcha", "hcaptcha", "challenge"]
    },
    "payment": {
        "name": "Paiement",
        "icon": "💳",
        "patterns": ["payment", "card", "declined", "cvv", "expir", "3ds", "secure"]
    },
    "selector": {
        "name": "Sélecteur",
        "icon": "🔍",
        "patterns": ["selector", "element", "not found", "locator", "xpath", "css"]
    },
    "stock": {
        "name": "Stock",
        "icon": "📦",
        "patterns": ["out of stock", "sold out", "unavailable", "épuisé", "rupture"]
    },
    "bot_detection": {
        "name": "Anti-Bot",
        "icon": "🛡️",
        "patterns": ["bot", "detected", "blocked", "banned", "suspicious", "cloudflare"]
    },
    "auth": {
        "name": "Authentification",
        "icon": "🔐",
        "patterns": ["login", "session", "expired", "unauthorized", "forbidden"]
    },
    "validation": {
        "name": "Validation",
        "icon": "⚠️",
        "patterns": ["invalid", "required", "format", "validation", "missing"]
    },
    "unknown": {
        "name": "Inconnu",
        "icon": "❓",
        "patterns": []
    }
}

# ========== Suggestions de fix ==========

FIX_SUGGESTIONS = {
    "network": [
        "Vérifier la connexion Internet",
        "Essayer avec un autre proxy",
        "Augmenter le timeout dans les settings",
        "Vérifier si le site est accessible"
    ],
    "captcha": [
        "Vérifier les crédits du service CAPTCHA",
        "Essayer un autre provider (2captcha, anticaptcha)",
        "Augmenter le délai de résolution",
        "Vérifier la clé API CAPTCHA"
    ],
    "payment": [
        "Vérifier les informations de la carte",
        "Essayer avec une autre carte",
        "Vérifier si la carte supporte 3D Secure",
        "Utiliser un profil avec adresse correspondante"
    ],
    "selector": [
        "Mettre à jour la configuration du site",
        "Lancer le Site Recorder pour capturer les nouveaux sélecteurs",
        "Vérifier si le site a changé son interface",
        "Utiliser l'outil de lint pour valider les sélecteurs"
    ],
    "stock": [
        "Le produit est en rupture de stock",
        "Configurer des alertes de restock",
        "Surveiller le produit avec le Sniper"
    ],
    "bot_detection": [
        "Utiliser un fingerprint différent",
        "Activer le mode stealth avancé",
        "Réduire la vitesse du checkout",
        "Utiliser un proxy résidentiel"
    ],
    "auth": [
        "Re-capturer les cookies de session",
        "Vérifier les identifiants du compte",
        "La session a peut-être expiré"
    ],
    "validation": [
        "Vérifier les données du profil",
        "Compléter les champs manquants",
        "Vérifier le format des données (email, téléphone)"
    ],
    "unknown": [
        "Consulter les logs détaillés",
        "Regarder la capture d'écran de l'erreur",
        "Vérifier la vidéo du checkout"
    ]
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration."""
    global _config
    config_path = _DATA_DIR / "addon_errors_config.json"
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
    config_path = _DATA_DIR / "addon_errors_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config errors: {e}")
        return False


# ========== Gestion des erreurs ==========

def _load_errors() -> List[Dict[str, Any]]:
    """Charge les erreurs depuis le fichier."""
    if not _ERRORS_FILE.exists():
        return []
    try:
        with open(_ERRORS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("errors", [])
    except Exception:
        return []


def _save_errors(errors: List[Dict[str, Any]]) -> bool:
    """Sauvegarde les erreurs."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_ERRORS_FILE, "w", encoding="utf-8") as f:
            json.dump({"errors": errors}, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde errors: {e}")
        return False


def categorize_error(error_message: str, error_type: str = None) -> str:
    """Catégorise une erreur basée sur son message."""
    message_lower = error_message.lower()
    
    for category, info in ERROR_CATEGORIES.items():
        if category == "unknown":
            continue
        for pattern in info["patterns"]:
            if pattern in message_lower:
                return category
    
    return "unknown"


def get_fix_suggestions(category: str) -> List[str]:
    """Retourne les suggestions de fix pour une catégorie."""
    return FIX_SUGGESTIONS.get(category, FIX_SUGGESTIONS["unknown"])


def add_error(error: Dict[str, Any]) -> Dict[str, Any]:
    """Ajoute une nouvelle erreur."""
    errors = _load_errors()
    config = _load_config()
    
    # Ajouter métadonnées
    error["id"] = f"err_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    error["timestamp"] = error.get("timestamp", datetime.now().isoformat())
    
    # Catégoriser automatiquement
    if config.get("auto_categorize") and not error.get("category"):
        error["category"] = categorize_error(error.get("message", ""))
    
    # Ajouter suggestions
    if config.get("suggest_fixes"):
        error["suggestions"] = get_fix_suggestions(error.get("category", "unknown"))
    
    errors.insert(0, error)
    
    # Limiter le nombre d'erreurs
    max_errors = config.get("max_errors", 1000)
    if len(errors) > max_errors:
        errors = errors[:max_errors]
    
    _save_errors(errors)
    return error


def get_errors(
    category: str = None,
    site: str = None,
    period: str = "7d",
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Récupère les erreurs avec filtres."""
    errors = _load_errors()
    
    # Filtrer par période
    if period != "all":
        days = {"24h": 1, "7d": 7, "30d": 30, "90d": 90}.get(period, 7)
        cutoff = datetime.now() - timedelta(days=days)
        errors = [e for e in errors if _parse_date(e.get("timestamp", "")) >= cutoff]
    
    # Filtrer par catégorie
    if category:
        errors = [e for e in errors if e.get("category") == category]
    
    # Filtrer par site
    if site:
        errors = [e for e in errors if site.lower() in e.get("site", "").lower()]
    
    # Pagination
    return errors[offset:offset + limit]


def get_error_by_id(error_id: str) -> Optional[Dict[str, Any]]:
    """Récupère une erreur par son ID."""
    errors = _load_errors()
    for error in errors:
        if error.get("id") == error_id:
            return error
    return None


def mark_resolved(error_id: str) -> bool:
    """Marque une erreur comme résolue."""
    errors = _load_errors()
    for error in errors:
        if error.get("id") == error_id:
            error["resolved"] = True
            error["resolved_at"] = datetime.now().isoformat()
            _save_errors(errors)
            return True
    return False


def delete_error(error_id: str) -> bool:
    """Supprime une erreur."""
    errors = _load_errors()
    original_len = len(errors)
    errors = [e for e in errors if e.get("id") != error_id]
    if len(errors) < original_len:
        _save_errors(errors)
        return True
    return False


def clear_errors(before_date: str = None) -> int:
    """Supprime les erreurs anciennes."""
    errors = _load_errors()
    original_count = len(errors)
    
    if before_date:
        cutoff = _parse_date(before_date)
        if cutoff:
            errors = [e for e in errors if _parse_date(e.get("timestamp", "")) >= cutoff]
    else:
        errors = []
    
    _save_errors(errors)
    return original_count - len(errors)


# ========== Analyse des patterns ==========

def get_patterns() -> List[Dict[str, Any]]:
    """Identifie les patterns d'erreurs fréquentes."""
    errors = _load_errors()
    
    # Grouper par message normalisé
    patterns = defaultdict(lambda: {"count": 0, "sites": set(), "last_seen": None, "category": None})
    
    for error in errors:
        # Normaliser le message
        message = error.get("message", "Unknown error")
        # Retirer les valeurs spécifiques (IDs, timestamps, etc.)
        normalized = re.sub(r'\b[0-9a-f]{8,}\b', 'XXX', message)
        normalized = re.sub(r'\b\d+\b', 'N', normalized)
        normalized = normalized[:100]  # Limiter la longueur
        
        patterns[normalized]["count"] += 1
        patterns[normalized]["sites"].add(error.get("site", "unknown"))
        patterns[normalized]["category"] = error.get("category", "unknown")
        
        ts = error.get("timestamp")
        if ts and (not patterns[normalized]["last_seen"] or ts > patterns[normalized]["last_seen"]):
            patterns[normalized]["last_seen"] = ts
    
    result = []
    for message, data in patterns.items():
        if data["count"] >= 2:  # Seulement les patterns récurrents
            result.append({
                "message": message,
                "count": data["count"],
                "sites": list(data["sites"]),
                "sites_count": len(data["sites"]),
                "category": data["category"],
                "last_seen": data["last_seen"],
                "suggestions": get_fix_suggestions(data["category"])
            })
    
    return sorted(result, key=lambda x: x["count"], reverse=True)


def get_timeline() -> List[Dict[str, Any]]:
    """Retourne la timeline des erreurs par jour."""
    errors = _load_errors()
    
    by_day = defaultdict(lambda: {"total": 0, "by_category": defaultdict(int)})
    
    for error in errors:
        ts = _parse_date(error.get("timestamp", ""))
        if ts:
            day = ts.strftime("%Y-%m-%d")
            by_day[day]["total"] += 1
            by_day[day]["by_category"][error.get("category", "unknown")] += 1
    
    result = []
    for day, data in sorted(by_day.items()):
        result.append({
            "date": day,
            "total": data["total"],
            "by_category": dict(data["by_category"])
        })
    
    return result


def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques globales des erreurs."""
    errors = _load_errors()
    
    total = len(errors)
    resolved = sum(1 for e in errors if e.get("resolved"))
    
    # Par catégorie
    by_category = defaultdict(int)
    for error in errors:
        by_category[error.get("category", "unknown")] += 1
    
    # Erreurs récentes (24h)
    cutoff_24h = datetime.now() - timedelta(hours=24)
    recent = sum(1 for e in errors if _parse_date(e.get("timestamp", "")) >= cutoff_24h)
    
    # Erreurs critiques (non résolues)
    critical = sum(1 for e in errors if not e.get("resolved") and e.get("category") in ["payment", "bot_detection"])
    
    return {
        "total": total,
        "resolved": resolved,
        "unresolved": total - resolved,
        "recent_24h": recent,
        "critical": critical,
        "by_category": dict(by_category)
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
    
    return None


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("errors", __name__, url_prefix="/api/errors")
    
    @bp.route("/", methods=["GET"])
    def api_list():
        category = request.args.get("category")
        site = request.args.get("site")
        period = request.args.get("period", "7d")
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))
        return jsonify(get_errors(category, site, period, limit, offset))
    
    @bp.route("/<error_id>", methods=["GET"])
    def api_get(error_id):
        error = get_error_by_id(error_id)
        if error:
            return jsonify(error)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/", methods=["POST"])
    def api_add():
        data = request.get_json() or {}
        error = add_error(data)
        return jsonify(error), 201
    
    @bp.route("/<error_id>/resolve", methods=["POST"])
    def api_resolve(error_id):
        success = mark_resolved(error_id)
        return jsonify({"success": success})
    
    @bp.route("/<error_id>", methods=["DELETE"])
    def api_delete(error_id):
        success = delete_error(error_id)
        return jsonify({"success": success})
    
    @bp.route("/clear", methods=["POST"])
    def api_clear():
        data = request.get_json() or {}
        count = clear_errors(data.get("before_date"))
        return jsonify({"deleted": count})
    
    @bp.route("/patterns", methods=["GET"])
    def api_patterns():
        return jsonify(get_patterns())
    
    @bp.route("/timeline", methods=["GET"])
    def api_timeline():
        return jsonify(get_timeline())
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        return jsonify(get_stats())
    
    @bp.route("/categories", methods=["GET"])
    def api_categories():
        return jsonify(ERROR_CATEGORIES)
    
    @bp.route("/suggestions/<category>", methods=["GET"])
    def api_suggestions(category):
        return jsonify(get_fix_suggestions(category))

except ImportError:
    bp = None


# ========== Hooks ==========

def on_checkout_failed(error: Dict[str, Any]) -> None:
    """Hook appelé quand un checkout échoue."""
    add_error({
        "message": error.get("message", "Checkout failed"),
        "site": error.get("site", error.get("url", "unknown")),
        "profile": error.get("profile"),
        "screenshot": error.get("screenshot"),
        "details": error.get("details", {})
    })


def on_error(error: Dict[str, Any]) -> None:
    """Hook générique pour les erreurs."""
    add_error(error)


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("on_checkout_failure", on_checkout_failed)
        register_hook("on_error", on_error)
