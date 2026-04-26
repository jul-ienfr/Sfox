#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Autocomplete (section 38) : champs avec autocomplete navigateur.

Fonctionnalites:
- Detection des champs avec autocomplete active
- Gestion des dropdowns d'autocompletion
- Selection intelligente des suggestions
- Support pour Google Places, adresses, etc.
- Timing adaptatif pour l'apparition des suggestions
"""

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Any, Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "autocomplete_config.json"
_logger = setup_logger("addon-autocomplete")

# Champs connus avec autocomplete
AUTOCOMPLETE_FIELDS = {
    "address": {
        "names": ["address", "street", "rue", "adresse", "direccion", "strasse"],
        "autocomplete_attr": ["street-address", "address-line1", "address-line2"],
        "wait_after_fill_ms": 1200,
        "has_dropdown": True
    },
    "city": {
        "names": ["city", "ville", "ciudad", "stadt", "town", "locality"],
        "autocomplete_attr": ["address-level2"],
        "wait_after_fill_ms": 1000,
        "has_dropdown": True
    },
    "postal_code": {
        "names": ["postal", "zip", "postcode", "code_postal", "plz", "cp"],
        "autocomplete_attr": ["postal-code"],
        "wait_after_fill_ms": 800,
        "has_dropdown": True
    },
    "country": {
        "names": ["country", "pays", "pais", "land"],
        "autocomplete_attr": ["country", "country-name"],
        "wait_after_fill_ms": 600,
        "has_dropdown": True
    },
    "name": {
        "names": ["name", "nom", "nombre", "firstname", "lastname", "prenom"],
        "autocomplete_attr": ["name", "given-name", "family-name"],
        "wait_after_fill_ms": 500,
        "has_dropdown": False
    },
    "email": {
        "names": ["email", "mail", "courriel"],
        "autocomplete_attr": ["email"],
        "wait_after_fill_ms": 600,
        "has_dropdown": True
    },
    "phone": {
        "names": ["phone", "tel", "telephone", "mobile", "telefon"],
        "autocomplete_attr": ["tel", "tel-national"],
        "wait_after_fill_ms": 500,
        "has_dropdown": False
    }
}

# Selecteurs pour les dropdowns d'autocomplete
DROPDOWN_SELECTORS = {
    "google_places": [
        ".pac-container",
        ".pac-item",
        "[class*='pac-']"
    ],
    "browser_autocomplete": [
        "[role='listbox']",
        "[role='option']",
        ".autocomplete-suggestions",
        ".ui-autocomplete",
        "[class*='autocomplete']",
        "[class*='suggestion']"
    ],
    "address_lookup": [
        ".address-suggestions",
        ".address-dropdown",
        "[data-autocomplete]"
    ]
}

# Configuration
_config = {
    "enabled": True,
    "wait_after_fill_min_ms": 600,
    "wait_after_fill_max_ms": 1500,
    "select_first_suggestion": True,
    "escape_to_close_dropdown": True,
    "tab_to_select": False,
    "custom_field_mappings": {}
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


def is_autocomplete_field(field_name: str, field_attrs: Dict = None) -> bool:
    """
    Detecte si un champ est susceptible d'avoir de l'autocomplete.
    
    Args:
        field_name: Nom du champ (id, name, placeholder, etc.)
        field_attrs: Attributs HTML du champ
    
    Returns:
        True si le champ semble avoir de l'autocomplete
    """
    field_lower = field_name.lower() if field_name else ""
    
    # Verifier le nom du champ
    for field_type, config in AUTOCOMPLETE_FIELDS.items():
        for pattern in config["names"]:
            if pattern in field_lower:
                return True
    
    # Verifier l'attribut autocomplete
    if field_attrs:
        autocomplete_attr = field_attrs.get("autocomplete", "").lower()
        if autocomplete_attr and autocomplete_attr != "off":
            return True
    
    return False


def get_field_type(field_name: str, field_attrs: Dict = None) -> Optional[str]:
    """
    Identifie le type de champ autocomplete.
    
    Returns:
        Type de champ (address, city, postal_code, etc.) ou None
    """
    field_lower = field_name.lower() if field_name else ""
    
    for field_type, config in AUTOCOMPLETE_FIELDS.items():
        for pattern in config["names"]:
            if pattern in field_lower:
                return field_type
        
        # Verifier l'attribut autocomplete
        if field_attrs:
            autocomplete_attr = field_attrs.get("autocomplete", "").lower()
            if autocomplete_attr in config.get("autocomplete_attr", []):
                return field_type
    
    return None


def get_wait_time(field_type: str) -> int:
    """
    Retourne le temps d'attente recommande apres remplissage.
    """
    if field_type in AUTOCOMPLETE_FIELDS:
        return AUTOCOMPLETE_FIELDS[field_type]["wait_after_fill_ms"]
    return _config.get("wait_after_fill_min_ms", 600)


def get_dropdown_selectors() -> List[str]:
    """
    Retourne tous les selecteurs pour detecter les dropdowns.
    """
    selectors = []
    for category in DROPDOWN_SELECTORS.values():
        selectors.extend(category)
    return list(dict.fromkeys(selectors))


def mark_autocomplete_fields(selectors: Dict) -> Dict:
    """
    Marque les champs avec autocomplete_aware dans un dict de selecteurs.
    
    Args:
        selectors: Dict des selecteurs de la config
    
    Returns:
        Dict enrichi avec autocomplete_aware
    """
    for step_name, step_config in selectors.items():
        if isinstance(step_config, dict):
            field_type = get_field_type(step_name)
            if field_type:
                step_config["autocomplete_aware"] = True
                step_config["wait_after_fill"] = get_wait_time(field_type)
                step_config["has_dropdown"] = AUTOCOMPLETE_FIELDS.get(field_type, {}).get("has_dropdown", False)
    
    return selectors


def generate_typing_behavior(field_type: str = None) -> Dict[str, Any]:
    """
    Genere un comportement de saisie adapte a l'autocomplete.
    """
    _load_config()
    
    base_wait = get_wait_time(field_type) if field_type else _config["wait_after_fill_min_ms"]
    
    return {
        "typing_delay_min": 50,
        "typing_delay_max": 150,
        "wait_after_fill_min": base_wait,
        "wait_after_fill_max": base_wait + 500,
        "pause_after_each_char": False,
        "clear_before_fill": True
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


def _on_config_loaded(config=None, **kwargs):
    """Hook: enrichir la config avec les parametres autocomplete."""
    if not config:
        return
    
    _load_config()
    
    # Marquer les champs autocomplete
    selectors = config.get("selectors", {})
    if selectors:
        config["selectors"] = mark_autocomplete_fields(selectors)
    
    # Ajouter les parametres de typing si pas presents
    exec_settings = config.get("execution_settings", {})
    if "typing_behavior" not in exec_settings:
        exec_settings["typing_behavior"] = generate_typing_behavior()
    else:
        # Merger avec les valeurs autocomplete
        typing = exec_settings["typing_behavior"]
        if "wait_after_fill_min_autocomplete" not in typing:
            typing["wait_after_fill_min_autocomplete"] = _config["wait_after_fill_min_ms"]
        if "wait_after_fill_max_autocomplete" not in typing:
            typing["wait_after_fill_max_autocomplete"] = _config["wait_after_fill_max_ms"]
    
    config["execution_settings"] = exec_settings


def register(register_hook):
    """Enregistrement add-on."""
    _load_config()
    register_hook("config_loaded", _on_config_loaded)


# Export
__all__ = [
    "is_autocomplete_field",
    "get_field_type",
    "get_wait_time",
    "get_dropdown_selectors",
    "mark_autocomplete_fields",
    "generate_typing_behavior",
    "get_config",
    "update_config",
    "register",
    "AUTOCOMPLETE_FIELDS",
    "DROPDOWN_SELECTORS"
]
