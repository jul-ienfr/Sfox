#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fingerprint_gen.py - Génération du fingerprint (hardware, écran, WebGL) par profil.
Partagé par Profile.py (création du profil) et checkout.py (lancement).
Chaque profil a un fingerprint FIXE dérivé de l'identité (seed).

COHÉRENCE COMPLÈTE PAR TIER (faible / moyen / élevé) :
- GPU, Résolution, RAM, CPU, devicePixelRatio, colorDepth, OS/UA sont tous alignés.
- Un GPU faible → ancien OS / ancienne version ; un GPU élevé → OS récent.
- Mobile : Android 10–12 (entrée), 11–13 (milieu), 13–15 (haut de gamme).

DONNÉES EXTERNALISÉES dans data/fingerprint_data.json
"""

import hashlib
import datetime
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional

# Chemin vers les données
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FINGERPRINT_DATA_FILE = DATA_DIR / "fingerprint_data.json"

# Cache des données fingerprint
_fingerprint_data_cache: Optional[Dict[str, Any]] = None


def _load_fingerprint_data() -> Dict[str, Any]:
    """Charge les données fingerprint depuis le JSON (avec cache)."""
    global _fingerprint_data_cache
    if _fingerprint_data_cache is not None:
        return _fingerprint_data_cache
    
    if FINGERPRINT_DATA_FILE.exists():
        try:
            with open(FINGERPRINT_DATA_FILE, 'r', encoding='utf-8') as f:
                _fingerprint_data_cache = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"[fingerprint] Erreur chargement {FINGERPRINT_DATA_FILE.name}: {e}")
            _fingerprint_data_cache = {}
    else:
        print(f"[fingerprint] Fichier {FINGERPRINT_DATA_FILE.name} introuvable, utilisation des valeurs par défaut")
        _fingerprint_data_cache = {}
    
    return _fingerprint_data_cache


# ========== EXPORTS POUR COMPATIBILITÉ ==========
# Ces fonctions/propriétés permettent aux autres modules d'accéder aux données WebGL
# sans avoir à charger directement le JSON

def get_webgl_windows() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Windows (pour compatibilité)."""
    data = _load_fingerprint_data()
    webgl_list = data.get("webgl", {}).get("windows", [])
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]

def get_webgl_macos() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL macOS (pour compatibilité)."""
    data = _load_fingerprint_data()
    webgl_list = data.get("webgl", {}).get("macos", [])
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]

def get_webgl_linux() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Linux (pour compatibilité)."""
    data = _load_fingerprint_data()
    webgl_list = data.get("webgl", {}).get("linux", [])
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]

def get_webgl_mobile() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Mobile (pour compatibilité)."""
    data = _load_fingerprint_data()
    webgl_list = data.get("webgl", {}).get("mobile", [])
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]




def _get_webgl_list(os_type: str, is_mobile: bool) -> List[Tuple[str, str]]:
    """Retourne la liste WebGL pour l'OS donné."""
    data = _load_fingerprint_data()
    webgl_data = data.get("webgl", {})
    
    if is_mobile:
        webgl_list = webgl_data.get("mobile", [])
    elif os_type == "windows":
        webgl_list = webgl_data.get("windows", [])
    elif os_type == "macos":
        webgl_list = webgl_data.get("macos", [])
    else:
        webgl_list = webgl_data.get("linux", [])
    
    # Convertir en tuples (vendor, renderer)
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]


def _get_tiers(os_type: str, is_mobile: bool) -> List[Dict[str, Any]]:
    """Retourne les tiers pour l'OS donné."""
    data = _load_fingerprint_data()
    tiers_data = data.get("tiers", {})
    
    if is_mobile:
        return tiers_data.get("mobile", [])
    elif os_type == "windows":
        return tiers_data.get("windows", [])
    elif os_type == "macos":
        return tiers_data.get("macos", [])
    else:
        return tiers_data.get("linux", [])


def _get_user_agents(os_type: str, tier_name: str) -> List[str]:
    """Retourne les user-agents pour l'OS et le tier donnés."""
    data = _load_fingerprint_data()
    ua_data = data.get("user_agents", {}).get(os_type, {})
    
    # Mapper tier_name vers la clé UA
    tier_map = {"low": "old", "mid": "mid", "high": "recent"}
    ua_key = tier_map.get(tier_name, "mid")
    
    return ua_data.get(ua_key, [])


def _get_platform(os_type: str, is_mobile: bool) -> str:
    """Retourne la plateforme pour l'OS donné."""
    data = _load_fingerprint_data()
    platforms = data.get("platforms", {})
    
    if is_mobile:
        return platforms.get("mobile", "Linux aarch64")
    return platforms.get(os_type, "Win32")


def _is_mobile_identity(ident: Dict[str, Any]) -> bool:
    """Détermine si le profil est mobile (smartphone)."""
    if ident.get("device_type") == "mobile":
        return True
    if ident.get("os", "").lower() == "android":
        return True
    return False


def _pick(seed: int, seq) -> Any:
    """Choisit un élément déterministe dans une séquence à partir du seed."""
    if not seq:
        return None
    return seq[seed % len(seq)]


def generate_stable_fingerprint(ident: Dict[str, Any]) -> Dict[str, Any]:
    """
    Génère un fingerprint FIXE basé sur l'identité du profil.
    TOUS les éléments sont cohérents par tier (faible/moyen/élevé) :
    GPU, résolution, RAM, CPU, devicePixelRatio, colorDepth, OS/User-Agent.
    Machine ancienne → ancien OS/UA ; machine récente → OS/UA récent.
    Mobile : Android 10–12 (entrée), 11–13 (milieu), 13–15 (haut de gamme).
    """
    seed_str = f"{ident.get('first_name')}{ident.get('last_name')}{ident.get('email')}"
    seed = int(hashlib.md5(seed_str.encode()).hexdigest()[:8], 16)

    is_mobile = _is_mobile_identity(ident)
    os_type = ident.get("os", "windows").lower()
    
    # Charger les tiers et WebGL
    tiers = _get_tiers(os_type, is_mobile)
    webgl_list = _get_webgl_list(os_type, is_mobile)
    
    # Sélectionner le tier basé sur le seed
    tier_idx = seed % len(tiers) if tiers else 0
    t = tiers[tier_idx] if tiers else {}
    
    # Charger les données fingerprint
    data = _load_fingerprint_data()
    
    if is_mobile:
        # Sélectionner GPU
        gpu_indices = t.get("gpu_indices", [0])
        gpu_idx = gpu_indices[seed % len(gpu_indices)]
        wv, wr = webgl_list[gpu_idx] if gpu_idx < len(webgl_list) else ("", "")
        
        # Résolution
        resolutions = t.get("resolutions", ["390x844"])
        res_str = _pick(seed + 1, resolutions)
        screen_width, screen_height = int(res_str.split("x")[0]), int(res_str.split("x")[1])
        
        # Android version
        android_versions = t.get("android_versions", [13])
        android_ver = _pick(seed + 2, android_versions)
        
        # User-Agent mobile
        ua_template = data.get("user_agents", {}).get("mobile_template", "Mozilla/5.0 (Android {version}; Mobile; rv:133.0) Gecko/133.0 Firefox/133.0")
        user_agent = ua_template.format(version=android_ver)
        
        platform = _get_platform(os_type, True)
        
        # Viewport (offset mobile)
        offsets = data.get("viewport_offsets", {}).get("mobile", {"width": 0, "height": -48})
        viewport_width = screen_width + offsets.get("width", 0)
        viewport_height = max(screen_height + offsets.get("height", -48), 600)
        
        # Hardware
        hardware_concurrency = _pick(seed + 3, t.get("cpu", [4]))
        device_memory = _pick(seed + 4, t.get("ram", [4]))
        device_pixel_ratio = _pick(seed + 5, t.get("dpr", [2.0]))
        max_touch_points = _pick(seed + 6, t.get("max_touch", [5]))
        color_depth = _pick(seed + 7, t.get("color_depth", [24]))
    else:
        # Desktop
        platform = _get_platform(os_type, False)
        
        # User-Agent
        tier_name = t.get("name", "mid")
        ua_tier = t.get("ua_tier", "mid")
        user_agents = _get_user_agents(os_type, tier_name)
        if not user_agents:
            user_agents = data.get("user_agents", {}).get(os_type, {}).get(ua_tier, [])
        user_agent = _pick(seed, user_agents) if user_agents else ""
        
        # GPU
        gpu_indices = t.get("gpu_indices", [0])
        gpu_idx = gpu_indices[seed % len(gpu_indices)]
        wv, wr = webgl_list[gpu_idx] if gpu_idx < len(webgl_list) else ("", "")
        
        # Résolution
        resolutions = t.get("resolutions", ["1920x1080"])
        res_str = _pick(seed + 1, resolutions)
        screen_width, screen_height = int(res_str.split("x")[0]), int(res_str.split("x")[1])
        
        # Viewport (offset desktop)
        offsets = data.get("viewport_offsets", {}).get("desktop", {"width": -20, "height": -100})
        viewport_width = screen_width + offsets.get("width", -20)
        viewport_height = screen_height + offsets.get("height", -100)
        
        # Hardware
        hardware_concurrency = _pick(seed + 3, t.get("cpu", [4]))
        device_memory = _pick(seed + 4, t.get("ram", [8]))
        device_pixel_ratio = _pick(seed + 5, t.get("dpr", [1.0]))
        max_touch_points = 0
        color_depth = _pick(seed + 7, t.get("color_depth", [24]))

    avail_width = screen_width
    avail_height = max(screen_height - 40, viewport_height)

    return {
        "userAgent": user_agent,
        "platform": platform,
        "screen": {
            "width": screen_width,
            "height": screen_height,
            "availWidth": avail_width,
            "availHeight": avail_height,
            "colorDepth": color_depth,
            "pixelDepth": color_depth,
        },
        "window": {
            "outerWidth": screen_width,
            "outerHeight": screen_height,
            "innerWidth": viewport_width,
            "innerHeight": viewport_height,
        },
        "hardwareConcurrency": hardware_concurrency,
        "deviceMemory": device_memory,
        "devicePixelRatio": device_pixel_ratio,
        "maxTouchPoints": max_touch_points,
        "webGl:vendor": wv,
        "webGl:renderer": wr,
        "generated_at": datetime.datetime.now().isoformat(),
    }
