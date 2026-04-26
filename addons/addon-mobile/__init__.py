#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Mobile (section 39) : selecteurs alternatifs et comportements mobile.

Fonctionnalites:
- Detection automatique du mode mobile via le profil
- Selecteurs alternatifs pour interfaces mobiles
- Comportements tactiles (tap, swipe, scroll)
- Gestion des viewports mobiles
- Emulation d'appareils mobiles
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "mobile_config.json"
_logger = setup_logger("addon-mobile")

# Appareils mobiles predefinishttp://localhost/
MOBILE_DEVICES = {
    "iphone_14": {
        "name": "iPhone 14",
        "viewport": {"width": 390, "height": 844},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    },
    "iphone_14_pro_max": {
        "name": "iPhone 14 Pro Max",
        "viewport": {"width": 430, "height": 932},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    },
    "samsung_galaxy_s23": {
        "name": "Samsung Galaxy S23",
        "viewport": {"width": 360, "height": 780},
        "device_scale_factor": 3,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (Linux; Android 13; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Mobile Safari/537.36"
    },
    "pixel_7": {
        "name": "Google Pixel 7",
        "viewport": {"width": 412, "height": 915},
        "device_scale_factor": 2.625,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Mobile Safari/537.36"
    },
    "ipad_pro": {
        "name": "iPad Pro 12.9",
        "viewport": {"width": 1024, "height": 1366},
        "device_scale_factor": 2,
        "is_mobile": True,
        "has_touch": True,
        "user_agent": "Mozilla/5.0 (iPad; CPU OS 16_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Mobile/15E148 Safari/604.1"
    }
}

# Selecteurs mobiles communs (hamburger menus, bottom navs, etc.)
MOBILE_SELECTORS = {
    "hamburger_menu": [
        "[class*='hamburger']",
        "[class*='burger']",
        "[class*='mobile-menu']",
        ".nav-toggle",
        "#mobile-nav-toggle",
        "[aria-label*='menu']"
    ],
    "bottom_navigation": [
        "[class*='bottom-nav']",
        "[class*='mobile-footer']",
        ".tab-bar",
        "[role='tablist'][class*='bottom']"
    ],
    "mobile_close": [
        "[class*='close-mobile']",
        ".mobile-close",
        "[aria-label='Close']"
    ],
    "app_banner": [
        "[class*='app-banner']",
        "[class*='smart-banner']",
        ".app-download-banner"
    ]
}

# Configuration
_config = {
    "enabled": True,
    "default_device": "iphone_14",
    "tap_instead_of_click": True,
    "scroll_behavior": "smooth",
    "typing_delay_multiplier": 1.2,
    "wait_multiplier": 1.3,
    "auto_dismiss_app_banner": True,
    "selector_overrides": {}
}


def _load_config():
    """Charge la configuration."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                _config.update(json.load(f))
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


# Constante pour optimisation (O(1) au lieu de O(n))
_DEVICE_TYPES_MOBILE = {"mobile", "tablet", "phone"}

def is_mobile_profile(profile: Dict) -> bool:
    """
    Detecte si un profil est configure pour mobile.
    """
    device_type = profile.get("device_type", "").lower()
    if device_type in _DEVICE_TYPES_MOBILE:
        return True
    
    # Verifier le user agent
    user_agent = profile.get("user_agent", "").lower()
    mobile_indicators = ["mobile", "android", "iphone", "ipad", "ipod"]
    return any(ind in user_agent for ind in mobile_indicators)


def get_device_config(device_id: str = None) -> Dict[str, Any]:
    """
    Retourne la configuration d'un appareil mobile.
    """
    _load_config()
    device_id = device_id or _config.get("default_device", "iphone_14")
    return MOBILE_DEVICES.get(device_id, MOBILE_DEVICES["iphone_14"])


def list_devices() -> List[Dict[str, Any]]:
    """
    Liste tous les appareils mobiles disponibles.
    """
    return [
        {"id": device_id, **device_config}
        for device_id, device_config in MOBILE_DEVICES.items()
    ]


def get_mobile_selector(step_name: str, selectors: Dict) -> Optional[str]:
    """
    Retourne le selecteur mobile pour un step.
    """
    step_config = selectors.get(step_name, {})
    
    # Priorite: selector_mobile > selector
    mobile_sel = step_config.get("selector_mobile")
    if mobile_sel:
        return mobile_sel
    
    return step_config.get("selector")


def apply_mobile_overrides(selectors: Dict, domain: str = None) -> Dict:
    """
    Applique les selecteurs mobiles aux selectors.
    """
    _load_config()
    
    overrides = _config.get("selector_overrides", {})
    domain_overrides = overrides.get(domain, {}) if domain else {}
    
    for step_name, step_config in selectors.items():
        if isinstance(step_config, dict):
            # Appliquer les overrides de domaine
            if step_name in domain_overrides:
                step_config["selector_mobile"] = domain_overrides[step_name]
    
    return selectors


def get_typing_behavior_mobile() -> Dict[str, Any]:
    """
    Retourne les parametres de typing adaptes au mobile.
    """
    _load_config()
    multiplier = _config.get("typing_delay_multiplier", 1.2)
    
    return {
        "typing_delay_min": int(80 * multiplier),
        "typing_delay_max": int(180 * multiplier),
        "use_tap": True,
        "tap_and_hold_for_select": True
    }


def get_wait_behavior_mobile() -> Dict[str, Any]:
    """
    Retourne les parametres d'attente adaptes au mobile.
    """
    _load_config()
    multiplier = _config.get("wait_multiplier", 1.3)
    
    return {
        "wait_multiplier": multiplier,
        "scroll_wait_ms": int(500 * multiplier),
        "tap_wait_ms": int(300 * multiplier)
    }


def generate_dismiss_app_banner_step() -> Dict[str, Any]:
    """
    Genere un step pour fermer les bannieres d'app.
    """
    return {
        "dismiss_app_banner": {
            "action": "click",
            "selector": ", ".join(MOBILE_SELECTORS["mobile_close"]),
            "skip_if_not_found": True,
            "wait_before": 500,
            "description": "Dismiss app download banner"
        }
    }


def get_config() -> Dict[str, Any]:
    """Retourne la configuration."""
    _load_config()
    return _config.copy()


def update_config(new_config: Dict) -> Dict[str, Any]:
    """Met a jour la configuration."""
    global _config
    _config.update(new_config)
    _save_config()
    return {"success": True}


def add_selector_override(domain: str, step_name: str, selector: str) -> Dict[str, Any]:
    """
    Ajoute un override de selecteur mobile pour un domaine.
    """
    _load_config()
    
    if "selector_overrides" not in _config:
        _config["selector_overrides"] = {}
    if domain not in _config["selector_overrides"]:
        _config["selector_overrides"][domain] = {}
    
    _config["selector_overrides"][domain][step_name] = selector
    _save_config()
    
    return {"success": True}


def _on_config_loaded(config=None, profile=None, **kwargs):
    """Hook: enrichir la config avec les parametres mobiles."""
    if not config:
        return
    
    _load_config()
    
    # Detecter si c'est un profil mobile
    is_mobile = False
    if profile and is_mobile_profile(profile):
        is_mobile = True
    elif config.get("execution_settings", {}).get("is_mobile"):
        is_mobile = True
    
    if not is_mobile:
        return
    
    # Marquer la config comme mobile
    exec_settings = config.setdefault("execution_settings", {})
    exec_settings["is_mobile"] = True
    
    # Appliquer les comportements mobiles
    exec_settings["typing_behavior"] = {
        **exec_settings.get("typing_behavior", {}),
        **get_typing_behavior_mobile()
    }
    
    exec_settings["wait_behavior"] = {
        **exec_settings.get("wait_behavior", {}),
        **get_wait_behavior_mobile()
    }
    
    # Appliquer les overrides de selecteurs
    domains = config.get("domains", [])
    if domains:
        domain = domains[0].split("/")[0]
        config["selectors"] = apply_mobile_overrides(
            config.get("selectors", {}),
            domain
        )
    
    # Ajouter le step dismiss_app_banner si configure
    if _config.get("auto_dismiss_app_banner"):
        injection_phases = config.get("injection_phases", {})
        if "phase_1" in injection_phases:
            steps = injection_phases["phase_1"]
            if "dismiss_app_banner" not in steps:
                injection_phases["phase_1"] = ["dismiss_app_banner"] + steps
                config["selectors"].update(generate_dismiss_app_banner_step())


def register(register_hook):
    """Enregistrement add-on."""
    _load_config()
    register_hook("config_loaded", _on_config_loaded)


# Export
__all__ = [
    "is_mobile_profile",
    "get_device_config",
    "list_devices",
    "get_mobile_selector",
    "apply_mobile_overrides",
    "get_typing_behavior_mobile",
    "get_wait_behavior_mobile",
    "get_config",
    "update_config",
    "add_selector_override",
    "register",
    "MOBILE_DEVICES",
    "MOBILE_SELECTORS"
]
