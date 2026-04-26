#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Fingerprint : Gestion des fingerprints.
Génération, rotation, tests anti-détection, comparaison.
"""

import json
import logging
import hashlib
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-fingerprint")
_PROFILES_DIR = _BASE_DIR / "profiles"
_SRC_DIR = _BASE_DIR / "src"
_config: Dict[str, Any] = {}

# Ajouter src au path pour les imports
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "rotation_mode": "session",  # session, daily, weekly, checkout
    "auto_generate": True,
    "test_on_generate": False,
    "default_device": "desktop",
    "preserve_identity": True
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration."""
    global _config
    config_path = _DATA_DIR / "addon_fingerprint_config.json"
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
    config_path = _DATA_DIR / "addon_fingerprint_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config fingerprint: {e}")
        return False


# ========== Gestion des fingerprints ==========

def get_fingerprint(profile_name: str, device: str = "desktop") -> Optional[Dict[str, Any]]:
    """Récupère le fingerprint d'un profil."""
    profile_path = _PROFILES_DIR / profile_name
    
    # Chercher dans fingerprint.json
    fingerprint_file = profile_path / "fingerprint.json"
    if fingerprint_file.exists():
        try:
            with open(fingerprint_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    
    # Chercher dans metadata.json
    metadata_file = profile_path / "metadata.json"
    if metadata_file.exists():
        try:
            with open(metadata_file, "r", encoding="utf-8") as f:
                metadata = json.load(f)
                
                # Format unifié avec devices
                if "devices" in metadata and device in metadata["devices"]:
                    return metadata["devices"][device].get("fingerprint", {})
                
                return metadata.get("fingerprint", {})
        except Exception:
            pass
    
    return None


def save_fingerprint(profile_name: str, fingerprint: Dict[str, Any]) -> bool:
    """Sauvegarde un fingerprint pour un profil."""
    profile_path = _PROFILES_DIR / profile_name
    fingerprint_file = profile_path / "fingerprint.json"
    
    try:
        profile_path.mkdir(parents=True, exist_ok=True)
        
        # Ajouter métadonnées
        fingerprint["_generated_at"] = datetime.now().isoformat()
        fingerprint["_generator"] = "addon-fingerprint"
        
        with open(fingerprint_file, "w", encoding="utf-8") as f:
            json.dump(fingerprint, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde fingerprint: {e}")
        return False


def generate_fingerprint(
    profile_name: str = None,
    identity: Dict[str, Any] = None,
    device_type: str = "desktop"
) -> Dict[str, Any]:
    """Génère un nouveau fingerprint."""
    try:
        from fingerprint import generate_stable_fingerprint
        
        # Si un profil est spécifié, charger son identité
        if profile_name and not identity:
            metadata_file = _PROFILES_DIR / profile_name / "metadata.json"
            if metadata_file.exists():
                with open(metadata_file, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                    identity = metadata.get("identity", {})
        
        if not identity:
            identity = {}
        
        # Ajouter le type de device
        identity["device_type"] = device_type
        
        # Générer
        fingerprint = generate_stable_fingerprint(identity)
        
        # Sauvegarder si profil spécifié
        if profile_name:
            save_fingerprint(profile_name, fingerprint)
        
        return {"success": True, "fingerprint": fingerprint}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def rotate_fingerprint(profile_name: str, device_type: str = "desktop") -> Dict[str, Any]:
    """Génère un nouveau fingerprint en rotation."""
    result = generate_fingerprint(profile_name, device_type=device_type)
    
    if result.get("success"):
        # Logger la rotation
        _log_rotation(profile_name, result.get("fingerprint", {}))
    
    return result


def _log_rotation(profile_name: str, fingerprint: Dict[str, Any]) -> None:
    """Enregistre une rotation dans l'historique."""
    history_file = _DATA_DIR / "fingerprint_rotations.json"
    
    try:
        history = []
        if history_file.exists():
            with open(history_file, "r", encoding="utf-8") as f:
                history = json.load(f)
        
        history.insert(0, {
            "profile": profile_name,
            "timestamp": datetime.now().isoformat(),
            "user_agent": fingerprint.get("navigator", {}).get("userAgent", "")[:100]
        })
        
        # Garder les 500 dernières rotations
        history = history[:500]
        
        with open(history_file, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_rotation_history(profile_name: str = None, limit: int = 50) -> List[Dict[str, Any]]:
    """Récupère l'historique des rotations."""
    history_file = _DATA_DIR / "fingerprint_rotations.json"
    
    if not history_file.exists():
        return []
    
    try:
        with open(history_file, "r", encoding="utf-8") as f:
            history = json.load(f)
        
        if profile_name:
            history = [h for h in history if h.get("profile") == profile_name]
        
        return history[:limit]
    except Exception:
        return []


# ========== Comparaison de fingerprints ==========

def compare_fingerprints(fp1: Dict[str, Any], fp2: Dict[str, Any]) -> Dict[str, Any]:
    """Compare deux fingerprints et retourne les différences."""
    differences = []
    similarities = []
    
    def compare_dict(d1: dict, d2: dict, path: str = ""):
        keys = set(d1.keys()) | set(d2.keys())
        
        for key in keys:
            current_path = f"{path}.{key}" if path else key
            v1 = d1.get(key)
            v2 = d2.get(key)
            
            if v1 == v2:
                if not isinstance(v1, dict):
                    similarities.append({
                        "path": current_path,
                        "value": str(v1)[:100] if v1 else None
                    })
            elif isinstance(v1, dict) and isinstance(v2, dict):
                compare_dict(v1, v2, current_path)
            else:
                differences.append({
                    "path": current_path,
                    "value1": str(v1)[:100] if v1 else None,
                    "value2": str(v2)[:100] if v2 else None
                })
    
    compare_dict(fp1, fp2)
    
    total = len(differences) + len(similarities)
    similarity_score = len(similarities) / total * 100 if total > 0 else 0
    
    return {
        "similarity_score": round(similarity_score, 1),
        "differences_count": len(differences),
        "similarities_count": len(similarities),
        "differences": differences[:50],  # Limiter
        "key_differences": [d for d in differences if d["path"] in [
            "navigator.userAgent", "screen.width", "screen.height",
            "webgl.vendor", "webgl.renderer", "navigator.platform"
        ]]
    }


def compare_profiles(profile1: str, profile2: str) -> Dict[str, Any]:
    """Compare les fingerprints de deux profils."""
    fp1 = get_fingerprint(profile1)
    fp2 = get_fingerprint(profile2)
    
    if not fp1:
        return {"error": f"Fingerprint not found for {profile1}"}
    if not fp2:
        return {"error": f"Fingerprint not found for {profile2}"}
    
    result = compare_fingerprints(fp1, fp2)
    result["profile1"] = profile1
    result["profile2"] = profile2
    
    return result


# ========== Tests anti-détection ==========

def get_detection_score(fingerprint: Dict[str, Any]) -> Dict[str, Any]:
    """Calcule un score anti-détection basé sur le fingerprint."""
    score = 100
    issues = []
    
    navigator = fingerprint.get("navigator", {})
    screen = fingerprint.get("screen", {})
    webgl = fingerprint.get("webgl", {})
    
    # Vérifications
    
    # User-Agent cohérent
    ua = navigator.get("userAgent", "")
    platform = navigator.get("platform", "")
    
    if "Windows" in ua and platform != "Win32":
        score -= 20
        issues.append("User-Agent/Platform mismatch")
    
    if "Mac" in ua and "Mac" not in platform:
        score -= 20
        issues.append("User-Agent/Platform mismatch (Mac)")
    
    # Résolution réaliste
    width = screen.get("width", 0)
    height = screen.get("height", 0)
    
    common_resolutions = [
        (1920, 1080), (1366, 768), (1536, 864), (1440, 900),
        (1280, 720), (2560, 1440), (3840, 2160)
    ]
    
    if (width, height) not in common_resolutions:
        score -= 10
        issues.append(f"Unusual screen resolution: {width}x{height}")
    
    # WebGL présent
    if not webgl.get("vendor") or not webgl.get("renderer"):
        score -= 15
        issues.append("Missing WebGL information")
    
    # Timezone cohérente
    timezone = fingerprint.get("timezone", {})
    if not timezone.get("name"):
        score -= 5
        issues.append("Missing timezone")
    
    # Plugins
    plugins_count = len(navigator.get("plugins", []))
    if plugins_count == 0:
        score -= 10
        issues.append("No plugins detected (suspicious)")
    
    # Languages
    languages = navigator.get("languages", [])
    if len(languages) == 0:
        score -= 10
        issues.append("No languages configured")
    
    # Canvas
    if not fingerprint.get("canvas"):
        score -= 5
        issues.append("Missing canvas fingerprint")
    
    score = max(0, score)
    
    return {
        "score": score,
        "grade": "A" if score >= 90 else "B" if score >= 70 else "C" if score >= 50 else "D" if score >= 30 else "F",
        "issues": issues,
        "recommendations": _get_recommendations(issues)
    }


def _get_recommendations(issues: List[str]) -> List[str]:
    """Génère des recommandations basées sur les problèmes."""
    recommendations = []
    
    for issue in issues:
        if "mismatch" in issue.lower():
            recommendations.append("Régénérer le fingerprint pour assurer la cohérence OS/navigateur")
        elif "resolution" in issue.lower():
            recommendations.append("Utiliser une résolution d'écran commune (1920x1080, 1366x768)")
        elif "webgl" in issue.lower():
            recommendations.append("Activer WebGL dans le profil")
        elif "plugin" in issue.lower():
            recommendations.append("Ajouter des plugins réalistes au fingerprint")
        elif "language" in issue.lower():
            recommendations.append("Configurer au moins une langue (ex: fr-FR, en-US)")
    
    return list(set(recommendations))  # Dédupliquer


def test_fingerprint(profile_name: str) -> Dict[str, Any]:
    """Teste le fingerprint d'un profil."""
    fingerprint = get_fingerprint(profile_name)
    
    if not fingerprint:
        return {"error": f"Fingerprint not found for {profile_name}"}
    
    return get_detection_score(fingerprint)


# ========== Devices ==========

DEVICE_PRESETS = {
    "desktop_windows": {
        "device_type": "desktop",
        "platform": "Win32",
        "screen": {"width": 1920, "height": 1080},
        "ua_hint": "Windows NT 10.0"
    },
    "desktop_mac": {
        "device_type": "desktop",
        "platform": "MacIntel",
        "screen": {"width": 2560, "height": 1440},
        "ua_hint": "Macintosh"
    },
    "mobile_iphone": {
        "device_type": "mobile",
        "platform": "iPhone",
        "screen": {"width": 390, "height": 844},
        "ua_hint": "iPhone"
    },
    "mobile_android": {
        "device_type": "mobile",
        "platform": "Linux armv8l",
        "screen": {"width": 412, "height": 915},
        "ua_hint": "Android"
    },
    "tablet_ipad": {
        "device_type": "tablet",
        "platform": "iPad",
        "screen": {"width": 1024, "height": 1366},
        "ua_hint": "iPad"
    }
}


def get_device_presets() -> Dict[str, Any]:
    """Retourne les presets de devices."""
    return DEVICE_PRESETS


def generate_for_device(profile_name: str, device_preset: str) -> Dict[str, Any]:
    """Génère un fingerprint pour un preset de device spécifique."""
    if device_preset not in DEVICE_PRESETS:
        return {"error": f"Unknown device preset: {device_preset}"}
    
    preset = DEVICE_PRESETS[device_preset]
    
    return generate_fingerprint(
        profile_name=profile_name,
        identity=preset,
        device_type=preset.get("device_type", "desktop")
    )


# ========== Stats ==========

def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques des fingerprints."""
    profiles_with_fp = 0
    profiles_without_fp = 0
    by_device = {"desktop": 0, "mobile": 0, "tablet": 0, "unknown": 0}
    
    if _PROFILES_DIR.exists():
        for profile in _PROFILES_DIR.iterdir():
            if profile.is_dir():
                fp = get_fingerprint(profile.name)
                if fp:
                    profiles_with_fp += 1
                    # Détecter le type de device
                    nav = fp.get("navigator", {})
                    ua = nav.get("userAgent", "").lower()
                    
                    if "mobile" in ua or "android" in ua or "iphone" in ua:
                        by_device["mobile"] += 1
                    elif "ipad" in ua or "tablet" in ua:
                        by_device["tablet"] += 1
                    else:
                        by_device["desktop"] += 1
                else:
                    profiles_without_fp += 1
    
    rotations = get_rotation_history(limit=100)
    
    return {
        "profiles_with_fingerprint": profiles_with_fp,
        "profiles_without_fingerprint": profiles_without_fp,
        "coverage_percent": round(profiles_with_fp / (profiles_with_fp + profiles_without_fp) * 100, 1) if (profiles_with_fp + profiles_without_fp) > 0 else 0,
        "by_device_type": by_device,
        "rotations_last_24h": sum(1 for r in rotations if r.get("timestamp", "").startswith(datetime.now().strftime("%Y-%m-%d"))),
        "total_rotations": len(rotations)
    }


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("fingerprint", __name__, url_prefix="/api/fingerprint")
    
    @bp.route("/<profile_name>", methods=["GET"])
    def api_get(profile_name):
        device = request.args.get("device", "desktop")
        fp = get_fingerprint(profile_name, device)
        if fp:
            return jsonify(fp)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/generate", methods=["POST"])
    def api_generate():
        data = request.get_json() or {}
        result = generate_fingerprint(
            profile_name=data.get("profile"),
            identity=data.get("identity"),
            device_type=data.get("device_type", "desktop")
        )
        return jsonify(result)
    
    @bp.route("/rotate/<profile_name>", methods=["POST"])
    def api_rotate(profile_name):
        data = request.get_json() or {}
        result = rotate_fingerprint(profile_name, data.get("device_type", "desktop"))
        return jsonify(result)
    
    @bp.route("/compare", methods=["POST"])
    def api_compare():
        data = request.get_json() or {}
        
        if data.get("profile1") and data.get("profile2"):
            result = compare_profiles(data["profile1"], data["profile2"])
        elif data.get("fp1") and data.get("fp2"):
            result = compare_fingerprints(data["fp1"], data["fp2"])
        else:
            return jsonify({"error": "Missing profiles or fingerprints"}), 400
        
        return jsonify(result)
    
    @bp.route("/test/<profile_name>", methods=["GET"])
    def api_test(profile_name):
        return jsonify(test_fingerprint(profile_name))
    
    @bp.route("/test/creepjs", methods=["POST"])
    def api_test_creepjs():
        # Placeholder - nécessiterait un navigateur headless
        return jsonify({
            "status": "not_implemented",
            "message": "CreepJS test requires browser automation"
        })
    
    @bp.route("/test/sannysoft", methods=["POST"])
    def api_test_sannysoft():
        # Placeholder
        return jsonify({
            "status": "not_implemented",
            "message": "Sannysoft test requires browser automation"
        })
    
    @bp.route("/history", methods=["GET"])
    def api_history():
        profile = request.args.get("profile")
        limit = int(request.args.get("limit", 50))
        return jsonify(get_rotation_history(profile, limit))
    
    @bp.route("/devices", methods=["GET"])
    def api_devices():
        return jsonify(get_device_presets())
    
    @bp.route("/generate-for-device", methods=["POST"])
    def api_generate_for_device():
        data = request.get_json() or {}
        result = generate_for_device(
            data.get("profile"),
            data.get("device_preset")
        )
        return jsonify(result)
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        return jsonify(get_stats())
    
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

def before_checkout(context: Dict[str, Any]) -> Dict[str, Any]:
    """Hook avant checkout - rotation si nécessaire."""
    config = _load_config()
    
    if config.get("rotation_mode") == "checkout":
        profile = context.get("profile")
        if profile:
            rotate_fingerprint(profile)
    
    return context


def on_profile_create(profile: Dict[str, Any]) -> None:
    """Hook création de profil - génération auto si activé."""
    config = _load_config()
    
    if config.get("auto_generate"):
        profile_name = profile.get("name")
        if profile_name:
            generate_fingerprint(profile_name)


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("before_checkout", before_checkout)
        register_hook("on_profile_create", on_profile_create)
