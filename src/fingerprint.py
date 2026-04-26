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

def _get_webgl_for_os(os_key: str) -> List[Tuple[str, str]]:
    """Fonction générique pour récupérer les WebGL d'un OS donné."""
    data = _load_fingerprint_data()
    webgl_list = data.get("webgl", {}).get(os_key, [])
    return [(w.get("vendor", ""), w.get("renderer", "")) for w in webgl_list]


def get_webgl_windows() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Windows (pour compatibilité)."""
    return _get_webgl_for_os("windows")


def get_webgl_macos() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL macOS (pour compatibilité)."""
    return _get_webgl_for_os("macos")


def get_webgl_linux() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Linux (pour compatibilité)."""
    return _get_webgl_for_os("linux")


def get_webgl_mobile() -> List[Tuple[str, str]]:
    """Retourne la liste WebGL Mobile (pour compatibilité)."""
    return _get_webgl_for_os("mobile")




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


def generate_random_fingerprint(os_type: str = "windows", is_mobile: bool = False, mobile: bool = None) -> Dict[str, Any]:
    """
    Génère un fingerprint aléatoire (non basé sur une identité).
    Utilisé pour les tests et les profils temporaires.
    
    Args:
        os_type: Type d'OS (windows, macos, linux)
        is_mobile: Si True, génère un fingerprint mobile
        mobile: Alias pour is_mobile (compatibilité tests)
    """
    import random
    import string
    
    # Compatibilité: accepter mobile= ou is_mobile=
    if mobile is not None:
        is_mobile = mobile
    
    # Générer une identité aléatoire pour le seed
    random_ident = {
        "first_name": "".join(random.choices(string.ascii_lowercase, k=6)),
        "last_name": "".join(random.choices(string.ascii_lowercase, k=8)),
        "email": f"{''.join(random.choices(string.ascii_lowercase, k=8))}@example.com",
        "os": os_type,
        "device_type": "mobile" if is_mobile else "desktop",
    }
    return generate_stable_fingerprint(random_ident)


def get_fingerprint_for_browser(browser_type: str = "camoufox", ident: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Retourne un fingerprint adapté au type de navigateur.
    Si ident est fourni, génère un fingerprint stable. Sinon, génère aléatoirement.
    """
    if ident:
        return generate_stable_fingerprint(ident)
    return generate_random_fingerprint()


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


# ========== FINGERPRINT ROTATION ==========

def rotate_fingerprint(
    current_fingerprint: Dict[str, Any],
    rotation_level: str = "partial",
    preserve_identity: bool = True
) -> Dict[str, Any]:
    """
    Rotate a fingerprint to create a new variant while optionally preserving identity coherence.
    
    Args:
        current_fingerprint: The current fingerprint to rotate
        rotation_level: How much to rotate
            - "minimal": Only change volatile values (user-agent minor version)
            - "partial": Change some hardware values (resolution, memory)
            - "full": Generate completely new fingerprint (different tier)
        preserve_identity: If True, maintain consistency within the same tier
        
    Returns:
        New rotated fingerprint
    """
    import random
    import copy
    
    if rotation_level == "full" or not preserve_identity:
        # Generate completely new random fingerprint
        is_mobile = current_fingerprint.get("maxTouchPoints", 0) > 0
        platform = current_fingerprint.get("platform", "Win32")
        os_type = "macos" if "Mac" in platform else ("linux" if "Linux" in platform and not is_mobile else "windows")
        return generate_random_fingerprint(os_type=os_type, is_mobile=is_mobile)
    
    # Copy current fingerprint
    new_fp = copy.deepcopy(current_fingerprint)
    
    if rotation_level == "minimal":
        # Only change user-agent minor version
        ua = new_fp.get("userAgent", "")
        if "Firefox/" in ua:
            # Increment Firefox minor version slightly
            import re
            match = re.search(r'Firefox/(\d+)\.(\d+)', ua)
            if match:
                major = match.group(1)
                minor = int(match.group(2))
                new_minor = (minor + random.randint(1, 3)) % 10
                new_ua = re.sub(r'Firefox/\d+\.\d+', f'Firefox/{major}.{new_minor}', ua)
                new_fp["userAgent"] = new_ua
    
    elif rotation_level == "partial":
        # Change some hardware values while staying in same tier
        data = _load_fingerprint_data()
        
        is_mobile = new_fp.get("maxTouchPoints", 0) > 0
        platform = new_fp.get("platform", "Win32")
        
        # Determine OS type
        if "Mac" in platform:
            os_type = "macos"
        elif "Linux" in platform and not is_mobile:
            os_type = "linux"
        elif is_mobile:
            os_type = "android"
        else:
            os_type = "windows"
        
        # Get current tier based on hardware
        current_memory = new_fp.get("deviceMemory", 8)
        current_cpu = new_fp.get("hardwareConcurrency", 4)
        
        # Determine tier (low/mid/high) based on current specs
        if current_memory <= 4 and current_cpu <= 4:
            tier_name = "low"
        elif current_memory >= 16 or current_cpu >= 8:
            tier_name = "high"
        else:
            tier_name = "mid"
        
        # Load tier data
        tiers = _get_tiers(os_type if os_type != "android" else "windows", is_mobile)
        tier = next((t for t in tiers if t.get("name") == tier_name), tiers[0] if tiers else {})
        
        # Rotate resolution within same tier
        resolutions = tier.get("resolutions", ["1920x1080"])
        if resolutions:
            new_res = random.choice(resolutions)
            w, h = map(int, new_res.split("x"))
            new_fp["screen"]["width"] = w
            new_fp["screen"]["height"] = h
            new_fp["screen"]["availWidth"] = w
            new_fp["screen"]["availHeight"] = h - 40
            
            # Update window to match
            offsets = data.get("viewport_offsets", {}).get("mobile" if is_mobile else "desktop", {})
            new_fp["window"]["outerWidth"] = w
            new_fp["window"]["outerHeight"] = h
            new_fp["window"]["innerWidth"] = w + offsets.get("width", -20 if not is_mobile else 0)
            new_fp["window"]["innerHeight"] = h + offsets.get("height", -100 if not is_mobile else -48)
        
        # Rotate WebGL within same tier
        webgl_list = _get_webgl_list(os_type if os_type != "android" else "windows", is_mobile)
        gpu_indices = tier.get("gpu_indices", [0])
        if webgl_list and gpu_indices:
            idx = random.choice(gpu_indices)
            if idx < len(webgl_list):
                new_fp["webGl:vendor"], new_fp["webGl:renderer"] = webgl_list[idx]
        
        # Slightly vary DPR if applicable
        dprs = tier.get("dpr", [1.0])
        if dprs:
            new_fp["devicePixelRatio"] = random.choice(dprs)
    
    # Update timestamp
    new_fp["generated_at"] = datetime.datetime.now().isoformat()
    new_fp["_rotated_from"] = current_fingerprint.get("generated_at", "unknown")
    new_fp["_rotation_level"] = rotation_level
    
    return new_fp


def get_fingerprint_variants(
    base_fingerprint: Dict[str, Any],
    count: int = 3,
    variation_level: str = "partial"
) -> List[Dict[str, Any]]:
    """
    Generate multiple fingerprint variants from a base fingerprint.
    
    Args:
        base_fingerprint: The base fingerprint to derive from
        count: Number of variants to generate
        variation_level: Level of variation ("minimal", "partial", "full")
        
    Returns:
        List of fingerprint variants
    """
    variants = []
    for i in range(count):
        variant = rotate_fingerprint(
            base_fingerprint, 
            rotation_level=variation_level,
            preserve_identity=(variation_level != "full")
        )
        variant["_variant_index"] = i
        variants.append(variant)
    return variants


def compare_fingerprints(fp1: Dict[str, Any], fp2: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare two fingerprints and return differences.
    
    Returns:
        Dictionary with comparison results
    """
    differences = []
    similarity_score = 0
    total_fields = 0
    
    def compare_dict(d1: Dict, d2: Dict, prefix: str = ""):
        nonlocal differences, similarity_score, total_fields
        
        all_keys = set(d1.keys()) | set(d2.keys())
        
        for key in all_keys:
            if key.startswith("_"):  # Skip metadata
                continue
                
            full_key = f"{prefix}.{key}" if prefix else key
            v1 = d1.get(key)
            v2 = d2.get(key)
            
            if isinstance(v1, dict) and isinstance(v2, dict):
                compare_dict(v1, v2, full_key)
            else:
                total_fields += 1
                if v1 == v2:
                    similarity_score += 1
                else:
                    differences.append({
                        "field": full_key,
                        "value1": v1,
                        "value2": v2
                    })
    
    compare_dict(fp1, fp2)
    
    return {
        "similarity_percent": (similarity_score / max(total_fields, 1)) * 100,
        "total_fields": total_fields,
        "matching_fields": similarity_score,
        "different_fields": len(differences),
        "differences": differences
    }


def get_fingerprint_hash(fingerprint: Dict[str, Any]) -> str:
    """
    Generate a unique hash for a fingerprint (for deduplication).
    
    Returns:
        MD5 hash string of key fingerprint values
    """
    # Key fields that define a fingerprint
    key_values = [
        str(fingerprint.get("userAgent", "")),
        str(fingerprint.get("platform", "")),
        str(fingerprint.get("screen", {}).get("width", "")),
        str(fingerprint.get("screen", {}).get("height", "")),
        str(fingerprint.get("hardwareConcurrency", "")),
        str(fingerprint.get("deviceMemory", "")),
        str(fingerprint.get("webGl:vendor", "")),
        str(fingerprint.get("webGl:renderer", "")),
    ]
    
    combined = "|".join(key_values)
    return hashlib.md5(combined.encode()).hexdigest()
