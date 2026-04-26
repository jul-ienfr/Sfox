#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Codes promo / coupon (section 40).

Fonctionnalites:
- Gestion des codes promo dans les profils
- Application automatique des codes
- Validation des codes appliques
- Historique des codes utilises
- Recherche de codes promo (optionnel)
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "promo_coupon_config.json"
_HISTORY_PATH = _DATA_DIR / "promo_history.json"
_logger = setup_logger("addon-promo-coupon")

# Selecteurs communs pour les champs promo
PROMO_SELECTORS = {
    "input": [
        "[id*='promo']",
        "[id*='coupon']",
        "[id*='discount']",
        "[name*='promo']",
        "[name*='coupon']",
        "[name*='discount']",
        "[placeholder*='promo']",
        "[placeholder*='coupon']",
        "[placeholder*='code']",
        ".promo-input",
        ".coupon-input",
        "#promoCode",
        "#couponCode",
        "#discountCode"
    ],
    "apply_button": [
        "[id*='promo'][type='submit']",
        "[id*='coupon'][type='submit']",
        "button[class*='promo']",
        "button[class*='coupon']",
        ".apply-promo",
        ".apply-coupon",
        "[data-action='apply-promo']",
        "button:has-text('Apply')",
        "button:has-text('Appliquer')",
        "button:has-text('Valider')"
    ],
    "remove_button": [
        "[class*='remove-promo']",
        "[class*='remove-coupon']",
        ".remove-discount",
        "[data-action='remove-promo']",
        "button:has-text('Remove')",
        "button:has-text('Supprimer')"
    ],
    "success_indicator": [
        "[class*='promo-success']",
        "[class*='coupon-applied']",
        "[class*='discount-applied']",
        ".promo-valid",
        "[data-promo-status='valid']"
    ],
    "error_indicator": [
        "[class*='promo-error']",
        "[class*='coupon-error']",
        "[class*='invalid-code']",
        ".promo-invalid",
        "[data-promo-status='invalid']"
    ]
}

# Configuration
_config = {
    "enabled": True,
    "auto_apply": True,
    "skip_if_not_found": True,
    "retry_on_failure": False,
    "validate_after_apply": True,
    "clear_input_before_fill": True,
    "domain_codes": {},
    "default_codes": []
}

# Historique en memoire
_history: List[Dict] = []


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


def _load_history():
    """Charge l'historique."""
    global _history
    if _HISTORY_PATH.exists():
        try:
            with open(_HISTORY_PATH, "r", encoding="utf-8") as f:
                _history = json.load(f)
        except Exception:
            pass


def _save_history():
    """Sauvegarde l'historique."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        # Garder les 1000 derniers
        with open(_HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(_history[-1000:], f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_promo_code(profile: Dict, domain: str = None) -> Optional[str]:
    """
    Retourne le code promo a utiliser.
    
    Priorite:
    1. Code dans le profil (identity.promo_code)
    2. Code par domaine (config.domain_codes)
    3. Code par defaut (config.default_codes)
    """
    _load_config()
    
    # Code dans le profil
    identity = profile.get("identity", {})
    if identity.get("promo_code"):
        return identity["promo_code"]
    
    # Code par domaine
    if domain:
        domain_codes = _config.get("domain_codes", {})
        if domain in domain_codes:
            codes = domain_codes[domain]
            if codes:
                return codes[0] if isinstance(codes, list) else codes
    
    # Codes par defaut
    default_codes = _config.get("default_codes", [])
    if default_codes:
        return default_codes[0]
    
    return None


def get_input_selector(domain: str = None) -> str:
    """
    Retourne le selecteur pour le champ de saisie du code.
    """
    return ", ".join(PROMO_SELECTORS["input"][:5])


def get_apply_button_selector(domain: str = None) -> str:
    """
    Retourne le selecteur pour le bouton d'application.
    """
    return ", ".join(PROMO_SELECTORS["apply_button"][:5])


def add_domain_code(domain: str, code: str) -> Dict[str, Any]:
    """
    Ajoute un code promo pour un domaine specifique.
    """
    _load_config()
    
    if "domain_codes" not in _config:
        _config["domain_codes"] = {}
    
    if domain not in _config["domain_codes"]:
        _config["domain_codes"][domain] = []
    
    if code not in _config["domain_codes"][domain]:
        _config["domain_codes"][domain].append(code)
    
    _save_config()
    return {"success": True, "domain": domain, "code": code}


def remove_domain_code(domain: str, code: str = None) -> Dict[str, Any]:
    """
    Supprime un code promo pour un domaine.
    """
    _load_config()
    
    domain_codes = _config.get("domain_codes", {})
    if domain not in domain_codes:
        return {"success": False, "error": "Domain not found"}
    
    if code:
        if code in domain_codes[domain]:
            domain_codes[domain].remove(code)
    else:
        del domain_codes[domain]
    
    _save_config()
    return {"success": True}


def add_to_history(domain: str, code: str, success: bool, profile: str = None) -> None:
    """
    Ajoute une entree a l'historique.
    """
    _load_history()
    
    _history.append({
        "domain": domain,
        "code": code,
        "success": success,
        "profile": profile,
        "timestamp": datetime.now().isoformat()
    })
    
    _save_history()


def get_history(domain: str = None, limit: int = 100) -> List[Dict]:
    """
    Retourne l'historique des codes utilises.
    """
    _load_history()
    
    history = _history
    if domain:
        history = [h for h in history if h.get("domain") == domain]
    
    return list(reversed(history[-limit:]))


def get_success_rate(domain: str = None) -> Dict[str, Any]:
    """
    Retourne le taux de succes des codes promo.
    """
    _load_history()
    
    history = _history
    if domain:
        history = [h for h in history if h.get("domain") == domain]
    
    if not history:
        return {"total": 0, "success": 0, "failure": 0, "rate": 0.0}
    
    success = sum(1 for h in history if h.get("success"))
    total = len(history)
    
    return {
        "total": total,
        "success": success,
        "failure": total - success,
        "rate": round(success / total * 100, 2)
    }


def generate_promo_steps(domain: str = None) -> Dict[str, Any]:
    """
    Genere les steps de config pour appliquer un code promo.
    """
    return {
        "promo_code_input": {
            "selector": get_input_selector(domain),
            "action": "fill",
            "skip_if_not_found": True,
            "clear_before_fill": True,
            "description": "Promo code input field"
        },
        "promo_code_apply_button": {
            "selector": get_apply_button_selector(domain),
            "action": "click",
            "skip_if_not_found": True,
            "wait_after": 2000,
            "description": "Apply promo code button"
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


def _on_config_loaded(config=None, profile=None, **kwargs):
    """Hook: enrichir la config avec les parametres promo."""
    if not config:
        return
    
    _load_config()
    
    if not _config.get("enabled", True):
        return
    
    # Verifier si on a un code promo
    domains = config.get("domains", [])
    domain = domains[0].split("/")[0] if domains else None
    
    promo_code = get_promo_code(profile or {}, domain) if profile else None
    
    if not promo_code and not _config.get("auto_apply"):
        return
    
    # Ajouter les selecteurs promo si pas presents
    selectors = config.setdefault("selectors", {})
    if "promo_code_input" not in selectors:
        selectors.update(generate_promo_steps(domain))
    
    # Configurer le skip_if_not_found
    if _config.get("skip_if_not_found"):
        for step_name in ["promo_code_input", "promo_code_apply_button"]:
            if step_name in selectors:
                selectors[step_name]["skip_if_not_found"] = True


def _on_checkout_success(profile=None, url=None, **kwargs):
    """Hook: enregistrer le succes du code promo."""
    if not profile:
        return
    
    domain = url.split("/")[2] if url and "://" in url else None
    code = get_promo_code(profile, domain)
    
    if code and domain:
        add_to_history(domain, code, True, profile.get("name"))


def _on_checkout_failure(profile=None, url=None, error=None, **kwargs):
    """Hook: enregistrer l'échec pour analytics (le code peut ne pas être la cause directe)."""
    import logging
    logger = logging.getLogger("addon-promo-coupon")
    
    if not profile or not url:
        return
    
    try:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc if url else ""
        profile_name = profile.get("name") if isinstance(profile, dict) else str(profile)
        
        # Récupérer le code promo qui était configuré pour ce profil/domaine
        code = get_promo_code(profile, domain)
        
        if code:
            # Log pour analyse (sans marquer comme échec du code promo spécifiquement)
            logger.info(f"[promo-coupon] Checkout échoué avec code '{code}' sur {domain} "
                       f"(profil={profile_name}, erreur={error})")
            
            # Ajouter à l'historique avec flag 'checkout_failed' pour stats
            history_entry = {
                "domain": domain,
                "code": code,
                "profile": profile_name,
                "timestamp": datetime.now().isoformat(),
                "checkout_failed": True,
                "promo_success": None,  # Inconnu car checkout a échoué
                "error": str(error)[:200] if error else None
            }
            
            # Charger et mettre à jour l'historique
            global _history
            _history.append(history_entry)
            _history = _history[-1000:]  # Limiter taille
            
            try:
                history_path = _BASE_DIR / "data" / "addon_promo_history.json"
                with open(history_path, "w", encoding="utf-8") as f:
                    json.dump(_history, f, ensure_ascii=False, indent=2)
            except Exception as e:
                logger.warning(f"[promo-coupon] Erreur sauvegarde historique: {e}")
        else:
            logger.debug(f"[promo-coupon] Checkout échoué sans code promo - {domain}")
    
    except Exception as e:
        logger.warning(f"[promo-coupon] Erreur hook _on_checkout_failure: {e}")


def register(register_hook):
    """Enregistrement add-on avec hooks complets."""
    _load_config()
    register_hook("config_loaded", _on_config_loaded)
    register_hook("on_checkout_success", _on_checkout_success)
    register_hook("on_checkout_failure", _on_checkout_failure)


# Export
__all__ = [
    "get_promo_code",
    "get_input_selector",
    "get_apply_button_selector",
    "add_domain_code",
    "remove_domain_code",
    "add_to_history",
    "get_history",
    "get_success_rate",
    "generate_promo_steps",
    "get_config",
    "update_config",
    "register",
    "PROMO_SELECTORS"
]
