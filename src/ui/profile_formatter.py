#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Formatage et affichage des profils en tableau.
Gestion des en-têtes, séparateurs et affichage unifié.
"""

from typing import Any, Dict, List

from .colors import Colors
from .table import pad_visible


def _i18n(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (via addons_loader), sinon default."""
    try:
        from addons_loader import get_i18n_message
        return get_i18n_message(key, default) or default
    except ImportError:
        return default
    except Exception:
        return default


def _get_ui_width() -> int:
    """Retourne la largeur UI depuis la config."""
    try:
        from core import get_ui_width
        return get_ui_width()
    except ImportError:
        return 78


def _load_ui_config() -> Dict[str, Any]:
    """Charge la configuration UI."""
    try:
        from core import _load_ui_config as load_config
        return load_config()
    except ImportError:
        return {}


def _get_entity_label(entity_type: str) -> str:
    """Retourne le label pour un type d'entité."""
    try:
        from core import get_entity_label
        return get_entity_label(entity_type)
    except ImportError:
        return "Perso" if entity_type.lower() != "company" else "Pro"


def _get_device_label(device_type: str) -> str:
    """Retourne le label pour un type de device."""
    try:
        from core import get_device_label
        return get_device_label(device_type)
    except ImportError:
        return "PC" if device_type != "mobile" else "Mobile"


def print_header(title: str) -> None:
    """
    Affiche un titre avec trait de séparation (design unifié).
    
    Args:
        title: Titre à afficher
    """
    width = _get_ui_width()
    print(f"\n{Colors.BOLD}{Colors.CYAN}{title}{Colors.RESET}")
    print(f"{Colors.CYAN}{'-' * width}{Colors.RESET}")


def print_separator() -> None:
    """Affiche un séparateur horizontal."""
    width = _get_ui_width()
    print(f"{Colors.CYAN}{'-' * width}{Colors.RESET}")


def display_profiles(profiles: List[Dict[str, Any]]) -> None:
    """
    Affiche la liste des profils en tableau (design unifié).
    
    Les colonnes sont configurables via ui_config.json.
    Supporte les profils unifiés (avec devices desktop/mobile)
    et les profils Real_ avec informations supplémentaires.
    
    Args:
        profiles: Liste de dictionnaires de profils
    """
    # Charger les largeurs de colonnes depuis la config
    ui_config = _load_ui_config()
    cols = ui_config.get("display", {}).get("table_columns", {})
    W_NUM = cols.get("num", 3)
    W_PROFIL = cols.get("profile", 18)
    W_PAYS = cols.get("country", 5)
    W_TYPE = cols.get("type", 9)
    W_CARTE = cols.get("card", 6)
    W_PROXY = cols.get("proxy", 6)
    W_ECRAN = cols.get("screen", 10)
    W_DEV = cols.get("device", 5)
    W_LAST = cols.get("last_used", 10)
    
    print_separator()
    col_num = _i18n("table_col_num", "#")
    col_profile = _i18n("table_col_profile", "PROFIL")
    col_country = _i18n("table_col_country", "PAYS")
    col_type = _i18n("table_col_type", "TYPE")
    col_card = _i18n("table_col_card", "CARTE")
    col_proxy = _i18n("table_col_proxy", "PROXY")
    col_screen = _i18n("table_col_screen", "ECRAN")
    col_device = _i18n("table_col_device", "DEV")
    col_last = _i18n("table_col_last_used", "DERN. UTIL.")
    header = f"{col_num:<{W_NUM}} {col_profile:<{W_PROFIL}} {col_country:<{W_PAYS}} {col_type:<{W_TYPE}} {col_card:<{W_CARTE}} {col_proxy:<{W_PROXY}} {col_screen:<{W_ECRAN}} {col_device:<{W_DEV}} {col_last}"
    print(f"{Colors.BOLD}{Colors.WHITE}{header}{Colors.RESET}")
    print_separator()

    for idx, p in enumerate(profiles, 1):
        entity_raw = p.get("entity", "").lower()
        entity_txt = _get_entity_label(entity_raw)
        entity_pad = pad_visible(entity_txt[:W_TYPE], W_TYPE)
        entity = f"{Colors.MAGENTA}{entity_pad}{Colors.RESET}" if entity_raw in ("company", "pro") else f"{Colors.CYAN}{entity_pad}{Colors.RESET}"

        card_txt = (p.get("has_card") or "")[:W_CARTE]
        card_pad = pad_visible(card_txt, W_CARTE)
        card_status = f"{Colors.GREEN}{card_pad}{Colors.RESET}" if p.get("has_card") == "OK" else f"{Colors.RED}{card_pad}{Colors.RESET}"

        proxy_txt = (p.get("has_proxy") or "")[:W_PROXY]
        proxy_pad = pad_visible(proxy_txt, W_PROXY)
        proxy_status = f"{Colors.GREEN}{proxy_pad}{Colors.RESET}" if p.get("has_proxy") == "YES" else f"{Colors.YELLOW}{proxy_pad}{Colors.RESET}"

        _never = _i18n("last_used_never", "Jamais")
        raw_last = p.get("last_used")
        if not raw_last or str(raw_last).strip() in ("Jamais", "Never"):
            last_used = _never
        else:
            raw = str(raw_last).strip().replace("\r", "").replace("\n", "")[:10]
            last_used = raw if raw else _never

        num_cell = pad_visible(f"[{idx}]", W_NUM)
        
        # Pour les profils unifiés, afficher le nom avec le device
        profile_name = p.get("name") or ""
        if p.get("is_unified") and p.get("device_key"):
            dev_label = _get_device_label(p.get("device_key", "desktop"))
            if dev_label == "Mobile":
                dev_label = "Mob"
            profile_name = f"{profile_name[:14]}[{dev_label}]"
        name_cell = pad_visible(profile_name[:W_PROFIL], W_PROFIL)
        
        country_pad = pad_visible((p.get("country") or "")[:W_PAYS], W_PAYS)
        screen_cell = pad_visible((p.get("screen") or "")[:W_ECRAN], W_ECRAN)
        dev_txt = _get_device_label(p.get("device_type", "desktop"))
        dev_pad = pad_visible(dev_txt, W_DEV)
        dev_cell = f"{Colors.MAGENTA}{dev_pad}{Colors.RESET}" if p.get("device_type") == "mobile" else f"{Colors.CYAN}{dev_pad}{Colors.RESET}"
        last_cell = pad_visible(last_used[:W_LAST], W_LAST)

        print(f"{Colors.CYAN}{num_cell}{Colors.RESET} {name_cell} {Colors.YELLOW}{country_pad}{Colors.RESET} {entity} {card_status} {proxy_status} {screen_cell} {dev_cell} {last_cell}")
        
        # Ligne supplémentaire pour les profils Real_ unifiés
        # Afficher seulement après le desktop (premier device), avec symbole de connexion bidirectionnelle
        show_extra = p.get("is_real") and p.get("extra_info")
        if p.get("is_unified") and p.get("device_key") == "mobile":
            show_extra = False  # N'afficher qu'une fois, entre les deux devices
        
        if show_extra:
            ei = p["extra_info"]
            liv_type = ei.get("livraison_type", "domicile").lower()
            liv_point = ei.get("livraison_point", "")
            
            # Si livraison point relais : afficher le nom du point, sinon l'adresse
            if liv_type != "domicile" and liv_point:
                location = f"Point: {liv_point}"
                if len(location) > 40:
                    location = location[:37] + "..."
                liv_display = liv_type.capitalize()
            else:
                location = f"{ei.get('address', '')}, {ei.get('zip_code', '')} {ei.get('city', '')}"
                if len(location) > 40:
                    location = location[:37] + "..."
                liv_display = "Domicile"
            
            card = ei.get("card_titre", "????")
            # Symbole ╠═ pour indiquer connexion aux deux profils (haut et bas)
            if p.get("is_unified"):
                print(f"     {Colors.WHITE}╠═{Colors.RESET} {Colors.YELLOW}{location}{Colors.RESET} | {Colors.MAGENTA}{liv_display}{Colors.RESET} | {Colors.GREEN}{card}{Colors.RESET}")
            else:
                print(f"     {Colors.WHITE}└─{Colors.RESET} {Colors.YELLOW}{location}{Colors.RESET} | {Colors.MAGENTA}{liv_display}{Colors.RESET} | {Colors.GREEN}{card}{Colors.RESET}")

    print_separator()
