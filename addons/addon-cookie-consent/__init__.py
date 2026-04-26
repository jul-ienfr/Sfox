#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Cookie Consent (section 37) : bannières cookies / consentement GDPR.

Fonctionnalités:
- Détection automatique des bannières cookies courantes
- Bibliothèque de sélecteurs par framework (OneTrust, Cookiebot, etc.)
- Gestion intelligente du consentement
- Support multi-langues pour les boutons accept/reject
- Statistiques de détection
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
_CONFIG_PATH = _DATA_DIR / "cookie_consent_config.json"
_logger = setup_logger("addon-cookie-consent")

# Sélecteurs connus pour les frameworks de cookies populaires
COOKIE_FRAMEWORKS = {
    "onetrust": {
        "name": "OneTrust",
        "accept_selectors": [
            "#onetrust-accept-btn-handler",
            ".onetrust-accept-btn-handler",
            "[data-testid='banner-actions-accept-all']"
        ],
        "reject_selectors": [
            "#onetrust-reject-all-handler",
            ".onetrust-reject-all-handler"
        ],
        "settings_selectors": [
            "#onetrust-pc-btn-handler",
            ".ot-sdk-show-settings"
        ],
        "banner_selector": "#onetrust-banner-sdk"
    },
    "cookiebot": {
        "name": "Cookiebot",
        "accept_selectors": [
            "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
            "#CybotCookiebotDialogBodyButtonAccept"
        ],
        "reject_selectors": [
            "#CybotCookiebotDialogBodyButtonDecline"
        ],
        "settings_selectors": [
            "#CybotCookiebotDialogBodyButtonDetails"
        ],
        "banner_selector": "#CybotCookiebotDialog"
    },
    "trustarc": {
        "name": "TrustArc",
        "accept_selectors": [
            ".call[id*='accept']",
            "#truste-consent-button"
        ],
        "reject_selectors": [
            ".call[id*='decline']"
        ],
        "settings_selectors": [
            "#truste-show-consent"
        ],
        "banner_selector": "#truste-consent-track"
    },
    "quantcast": {
        "name": "Quantcast",
        "accept_selectors": [
            ".qc-cmp2-summary-buttons button[mode='primary']",
            ".qc-cmp-button"
        ],
        "reject_selectors": [
            ".qc-cmp2-summary-buttons button[mode='secondary']"
        ],
        "banner_selector": ".qc-cmp2-container"
    },
    "generic": {
        "name": "Generic",
        "accept_selectors": [
            "[id*='cookie'][id*='accept']",
            "[id*='cookie'][id*='agree']",
            "[class*='cookie'][class*='accept']",
            "[class*='consent'][class*='accept']",
            "button:has-text('Accept')",
            "button:has-text('Accepter')",
            "button:has-text('Akzeptieren')",
            "button:has-text('Aceptar')",
            "button:has-text('J\\'accepte')",
            "button:has-text('Tout accepter')",
            "button:has-text('Accept all')",
            "button:has-text('Accept All Cookies')",
            "a:has-text('OK')",
            "button:has-text('OK')",
            ".cc-accept",
            ".cc-allow",
            ".gdpr-accept",
            "[data-action='accept']",
            "[data-consent='accept']"
        ],
        "reject_selectors": [
            "[id*='cookie'][id*='reject']",
            "[id*='cookie'][id*='decline']",
            "[class*='cookie'][class*='reject']",
            "button:has-text('Reject')",
            "button:has-text('Refuser')",
            "button:has-text('Decline')",
            ".cc-deny",
            ".gdpr-reject"
        ],
        "banner_selector": "[id*='cookie'], [class*='cookie-banner'], [class*='gdpr'], [class*='consent-banner']"
    }
}

# Configuration
_config = {
    "auto_accept": True,
    "prefer_reject": False,
    "wait_for_banner_ms": 3000,
    "click_delay_ms": 500,
    "custom_selectors": [],
    "domain_overrides": {}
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


def get_accept_selectors(domain: str = None) -> List[str]:
    """
    Retourne les sélecteurs pour accepter les cookies.
    
    Args:
        domain: Domaine pour des sélecteurs spécifiques
    
    Returns:
        Liste de sélecteurs CSS
    """
    _load_config()
    selectors = []
    
    # Sélecteurs spécifiques au domaine
    if domain and domain in _config.get("domain_overrides", {}):
        override = _config["domain_overrides"][domain]
        selectors.extend(override.get("accept_selectors", []))
    
    # Sélecteurs personnalisés
    selectors.extend(_config.get("custom_selectors", []))
    
    # Sélecteurs de tous les frameworks
    for framework in COOKIE_FRAMEWORKS.values():
        selectors.extend(framework.get("accept_selectors", []))
    
    return list(dict.fromkeys(selectors))  # Dédupliquer


def get_reject_selectors(domain: str = None) -> List[str]:
    """
    Retourne les sélecteurs pour refuser les cookies.
    """
    _load_config()
    selectors = []
    
    if domain and domain in _config.get("domain_overrides", {}):
        override = _config["domain_overrides"][domain]
        selectors.extend(override.get("reject_selectors", []))
    
    for framework in COOKIE_FRAMEWORKS.values():
        selectors.extend(framework.get("reject_selectors", []))
    
    return list(dict.fromkeys(selectors))


def detect_cookie_framework(page_content: str) -> Optional[str]:
    """
    Détecte le framework de cookies utilisé sur une page.
    
    Args:
        page_content: Contenu HTML de la page
    
    Returns:
        Nom du framework détecté ou None
    """
    content_lower = page_content.lower()
    
    if "onetrust" in content_lower:
        return "onetrust"
    if "cookiebot" in content_lower or "cybot" in content_lower:
        return "cookiebot"
    if "trustarc" in content_lower or "truste" in content_lower:
        return "trustarc"
    if "quantcast" in content_lower or "qc-cmp" in content_lower:
        return "quantcast"
    
    return "generic"


def get_framework_selectors(framework: str) -> Dict[str, Any]:
    """
    Retourne les sélecteurs pour un framework spécifique.
    """
    return COOKIE_FRAMEWORKS.get(framework, COOKIE_FRAMEWORKS["generic"])


def add_domain_override(domain: str, accept_selectors: List[str] = None, 
                       reject_selectors: List[str] = None) -> Dict[str, Any]:
    """
    Ajoute des sélecteurs personnalisés pour un domaine.
    """
    _load_config()
    
    if "domain_overrides" not in _config:
        _config["domain_overrides"] = {}
    
    _config["domain_overrides"][domain] = {
        "accept_selectors": accept_selectors or [],
        "reject_selectors": reject_selectors or []
    }
    
    _save_config()
    return {"success": True, "domain": domain}


def get_config() -> Dict[str, Any]:
    """Retourne la configuration."""
    _load_config()
    return _config.copy()


def update_config(new_config: Dict) -> Dict[str, Any]:
    """Met à jour la configuration."""
    global _config
    _config.update(new_config)
    _save_config()
    return {"success": True}


def generate_cookie_step(domain: str = None) -> Dict[str, Any]:
    """
    Génère un step de config pour accepter les cookies.
    """
    selectors = get_accept_selectors(domain)
    
    return {
        "accept_cookies": {
            "action": "click",
            "selector": ", ".join(selectors[:5]),  # Limiter
            "skip_if_not_found": True,
            "wait_before": 1000,
            "description": "Accept cookie consent banner"
        }
    }


def _on_config_loaded(config=None, **kwargs):
    """Hook: enrichir la config avec des sélecteurs cookies."""
    if not config:
        return
    
    _load_config()
    
    # Ajouter les sélecteurs si pas déjà présents
    domains = config.get("domains", [])
    if domains:
        domain = domains[0].split("/")[0]
        selectors = config.get("selectors", {})
        
        if "accept_cookies" not in selectors:
            accept_sels = get_accept_selectors(domain)
            if accept_sels:
                selectors["accept_cookies"] = {
                    "selector": accept_sels[0],
                    "fallback_selectors": accept_sels[1:5],
                    "skip_if_not_found": True
                }


def register(register_hook):
    """Enregistrement add-on."""
    _load_config()
    register_hook("config_loaded", _on_config_loaded)


# Export
__all__ = [
    "get_accept_selectors",
    "get_reject_selectors",
    "detect_cookie_framework",
    "get_framework_selectors",
    "add_domain_override",
    "get_config",
    "update_config",
    "generate_cookie_step",
    "register",
    "COOKIE_FRAMEWORKS"
]
