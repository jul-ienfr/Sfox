#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module commun : couleurs, largeur UI, chemin profils, liste des noms de profils,
affichage unifié des profils (tableau). Utilisé par checkout_runner.py et profile_manager.py.
"""

import json
import re
import sys
from pathlib import Path
from typing import List, Any, Dict, Optional

# E7: Install log masking early to protect PII/card data in all log output
try:
    from log_masking import install_log_masking
    install_log_masking()
except ImportError:
    pass

# Import exceptions personnalisées
try:
    from core.exceptions import ConfigurationError
except ImportError:
    class ConfigurationError(Exception):
        pass

# OPTIMISATION: Regex pré-compilée pour enlever les codes ANSI
_ANSI_ESCAPE_PATTERN = re.compile(r"\033\[[0-9;]*m")

# Chemins centralisés (racine du projet = parent du dossier src)
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SITE_CONFIGS_DIR = BASE_DIR / "site_configs"
PROFILES_DIR = BASE_DIR / "profiles"
UI_CONFIG_FILE = DATA_DIR / "ui_config.json"

# Import du chargeur de configuration centralisé
try:
    from config_loader import (
        get_ui_config, get_ui_value, get_settings, get_setting,
        get_entity_label as _get_entity_label,
        get_device_label as _get_device_label,
        get_symbol, get_message
    )
    _USE_CONFIG_LOADER = True
except ImportError:
    _USE_CONFIG_LOADER = False

# Cache pour la configuration UI (fallback si config_loader non disponible)
_ui_config_cache: Optional[Dict[str, Any]] = None

def _load_ui_config() -> Dict[str, Any]:
    """Charge la configuration UI depuis le JSON (avec cache)."""
    if _USE_CONFIG_LOADER:
        return get_ui_config()
    
    global _ui_config_cache
    if _ui_config_cache is not None:
        return _ui_config_cache
    
    if UI_CONFIG_FILE.exists():
        try:
            with open(UI_CONFIG_FILE, 'r', encoding='utf-8') as f:
                _ui_config_cache = json.load(f)
        except (OSError, json.JSONDecodeError):
            _ui_config_cache = {}
    else:
        _ui_config_cache = {}
    
    return _ui_config_cache

def get_ui_width() -> int:
    """Retourne la largeur UI depuis la config."""
    if _USE_CONFIG_LOADER:
        return get_ui_value("display", "ui_width", 78)
    return _load_ui_config().get("display", {}).get("ui_width", 78)

def get_label(category: str, key: str, default: str = "") -> str:
    """Retourne un label depuis ui_config.json."""
    labels = _load_ui_config().get("labels", {})
    return labels.get(category, {}).get(key, default)

def get_entity_label(entity_type: str) -> str:
    """Retourne le label pour un type d'entité (perso/pro)."""
    if _USE_CONFIG_LOADER:
        return _get_entity_label(entity_type)
    entity_type = entity_type.lower()
    labels = _load_ui_config().get("labels", {}).get("entity_types", {})
    return labels.get(entity_type, "Perso")

def get_device_label(device_type: str) -> str:
    """Retourne le label pour un type de device."""
    if _USE_CONFIG_LOADER:
        return _get_device_label(device_type)
    labels = _load_ui_config().get("labels", {}).get("device_types", {})
    return labels.get(device_type, "PC")

# Affichage console (CMD Windows) - compatibilité avec l'ancien code
UI_WIDTH = 78  # Valeur par défaut, sera remplacée par get_ui_width() dans les fonctions


def _i18n(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (via addons_loader), sinon default."""
    try:
        from addons_loader import get_i18n_message
        return get_i18n_message(key, default) or default
    except (ImportError, ConfigurationError):
        return default
    except Exception:
        return default


def resize_console(lines_needed: int, min_cols: int = 80) -> bool:
    """
    Redimensionne la console selon le contenu à afficher.
    - lines_needed : nombre de lignes de contenu
    - min_cols : largeur minimale requise (sera comparée à settings.json)
    """
    try:
        from console_window import resize_for_content
        return resize_for_content(lines_needed, min_cols)
    except ImportError:
        return False

# Cache partagé pour data/countries.json (évite de charger 2 fois : checkout + engine)
_country_map_raw_cache: Optional[Dict[str, Any]] = None

def get_country_map_raw() -> Dict[str, Any]:
    """Charge une fois data/countries.json ; retourne le dict code -> {name, dial?, alpha3?}. Réduit la consommation mémoire."""
    global _country_map_raw_cache
    if _country_map_raw_cache is not None:
        return _country_map_raw_cache
    path = DATA_DIR / "countries.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                _country_map_raw_cache = json.load(f)
        except (OSError, json.JSONDecodeError):
            _country_map_raw_cache = {}
    else:
        _country_map_raw_cache = {}
    return _country_map_raw_cache


def load_country_codes() -> Dict[str, str]:
    """Charge les codes pays depuis countries.json. Retourne dict code -> nom pays."""
    raw = get_country_map_raw()
    return {code: info.get("name", code) if isinstance(info, dict) else str(info) for code, info in raw.items()}


# Cache pour les timezones par pays
_COUNTRY_TIMEZONES: Dict[str, str] = {
    "FR": "Europe/Paris",
    "BE": "Europe/Brussels",
    "CH": "Europe/Zurich",
    "DE": "Europe/Berlin",
    "ES": "Europe/Madrid",
    "IT": "Europe/Rome",
    "NL": "Europe/Amsterdam",
    "GB": "Europe/London",
    "US": "America/New_York",
    "CA": "America/Toronto",
    "TR": "Europe/Istanbul",
    "JP": "Asia/Tokyo",
    "CN": "Asia/Shanghai",
    "AU": "Australia/Sydney",
    "BR": "America/Sao_Paulo",
}


def get_timezone_for_profile(ident: Dict[str, Any]) -> str:
    """Retourne le fuseau horaire pour un profil basé sur son pays."""
    country = ident.get("country", "FR").upper()
    return _COUNTRY_TIMEZONES.get(country, "Europe/Paris")


class Colors:
    """Couleurs ANSI pour la console (compatible checkout + profile)."""
    # Chargement depuis la configuration si disponible, sinon valeurs par défaut
    _colors_loaded = False
    _colors_data = {}
    
    @classmethod
    def _load_colors(cls):
        if cls._colors_loaded:
            return
        if _USE_CONFIG_LOADER:
            cls._colors_data = get_ui_value("colors", default={})
        cls._colors_loaded = True
    
    @classmethod
    def _get(cls, name: str, default: str) -> str:
        cls._load_colors()
        return cls._colors_data.get(name, default)
    
    # Propriétés de classe avec valeurs par défaut hardcodées comme fallback
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    BLUE = "\033[94m"
    WHITE = "\033[97m"
    RESET = "\033[0m"
    BOLD = "\033[1m"
    # Alias pour compatibilité Profile (END = RESET, HEADER = MAGENTA)
    END = RESET
    HEADER = MAGENTA


def list_profile_names() -> List[str]:
    """
    Retourne la liste triée des noms de profils valides (dossier + metadata.json).
    En cas d'erreur d'accès sur un dossier, il est ignoré (pas de crash).
    """
    if not PROFILES_DIR.is_dir():
        return []
    names = []
    for p in PROFILES_DIR.iterdir():
        try:
            if p.is_dir() and (p / "metadata.json").exists():
                names.append(p.name)
        except OSError as e:
            import sys
            path = getattr(p, 'name', str(p))
            print(_i18n("common_access_denied", "[common] Accès refusé ou erreur sur '{path}': {err}").format(path=path, err=e), file=sys.stderr)
    return sorted(names)


def list_profiles_for_display() -> List[Dict[str, Any]]:
    """Liste tous les profils avec métadonnées. Gère les profils unifiés (devices) et anciens."""
    profiles = []
    if not PROFILES_DIR.is_dir():
        return []
    for p in PROFILES_DIR.iterdir():
        if not p.is_dir() or not (p / "metadata.json").exists():
            continue
        try:
            with open(p / "metadata.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            ident = data.get("identity", {})
            is_real = p.name.startswith("Real_")
            
            # Détecter si c'est un profil unifié (avec devices)
            devices = data.get("devices")
            if devices:
                # Profil unifié : créer une entrée par device
                for dev_key, dev_data in devices.items():
                    screen_str = dev_data.get("screen", "1920x1080")
                    device_type = dev_data.get("device_type", dev_key)
                    last_used = dev_data.get("last_used") or _i18n("last_used_never", "Jamais")
                    
                    # Infos supplémentaires pour profils Real_
                    extra_info = None
                    if is_real:
                        livraison = ident.get("livraison", {})
                        liv_type = livraison.get("type", "domicile")
                        liv_point = livraison.get("point_relais_preference", "")
                        payment_data = data.get("payment", {})
                        card_titre = payment_data.get("card_titre", "")
                        if not card_titre:
                            card_num = payment_data.get("card_number", "")
                            card_titre = f"****{card_num[-4:]}" if len(card_num) >= 4 else "????"
                        extra_info = {
                            "address": ident.get("address", ""),
                            "city": ident.get("city", ""),
                            "zip_code": ident.get("zip_code", ""),
                            "livraison_type": liv_type,
                            "livraison_point": liv_point,
                            "card_titre": card_titre
                        }
                    
                    profiles.append({
                        "name": p.name,
                        "display_name": f"{p.name}",
                        "device_key": dev_key,  # "desktop" ou "mobile"
                        "country": ident.get("country", "??"),
                        "entity": ident.get("entity_type", "individual"),
                        "last_used": last_used,
                        "screen": screen_str,
                        "device_type": device_type,
                        "has_card": "OK" if data.get("payment", {}).get("card_number") else "NO",
                        "has_proxy": "YES" if data.get("proxy", {}).get("enabled") else "NO",
                        "is_real": is_real,
                        "is_unified": True,
                        "extra_info": extra_info
                    })
            else:
                # Ancien format (profil simple)
                screen_str = ident.get("screen", "1920x1080")
                device_type = ident.get("device_type", "desktop")
                if device_type != "mobile" and ident.get("os") == "android":
                    device_type = "mobile"
                if device_type != "mobile" and "x" in screen_str:
                    try:
                        w, h = map(int, screen_str.split("x"))
                        if w <= 500 and h <= 1000:
                            device_type = "mobile"
                    except (ValueError, TypeError, AttributeError):
                        pass
                
                # Infos supplémentaires pour profils Real_
                extra_info = None
                if is_real:
                    livraison = ident.get("livraison", {})
                    liv_type = livraison.get("type", "domicile")
                    liv_point = livraison.get("point_relais_preference", "")
                    payment_data = data.get("payment", {})
                    # Chercher titre ou card_titre (reel.json utilise "titre")
                    card_titre = payment_data.get("titre", "") or payment_data.get("card_titre", "")
                    if not card_titre:
                        card_num = payment_data.get("card_number", "")
                        card_titre = f"****{card_num[-4:]}" if len(card_num) >= 4 else "????"
                    extra_info = {
                        "address": ident.get("address", ""),
                        "city": ident.get("city", ""),
                        "zip_code": ident.get("zip_code", ""),
                        "livraison_type": liv_type,
                        "livraison_point": liv_point,
                        "card_titre": card_titre
                    }
                
                profiles.append({
                    "name": p.name,
                    "display_name": p.name,
                    "device_key": None,
                    "country": ident.get("country", "??"),
                    "entity": ident.get("entity_type", "individual"),
                    "last_used": data.get("last_used") or _i18n("last_used_never", "Jamais"),
                    "screen": screen_str,
                    "device_type": device_type,
                    "has_card": "OK" if data.get("payment", {}).get("card_number") else "NO",
                    "has_proxy": "YES" if data.get("proxy", {}).get("enabled") else "NO",
                    "is_real": is_real,
                    "is_unified": False,
                    "extra_info": extra_info
                })
        except (OSError, json.JSONDecodeError) as e:
            print(_i18n("common_profile_ignored", "[common] Profil ignoré '{name}': {err}").format(name=p.name, err=e), file=sys.stderr)
            continue
    return sorted(profiles, key=lambda x: (x["name"], x.get("device_key") or ""))


def _visible_len(s: str) -> int:
    """Longueur visible (sans codes ANSI)."""
    # OPTIMISATION: Utilise la regex pré-compilée
    return len(_ANSI_ESCAPE_PATTERN.sub("", s))


def _pad_visible(s: str, width: int) -> str:
    """Pad à droite pour une largeur visible donnée."""
    return s + " " * max(0, width - _visible_len(s))


def print_header(title: str) -> None:
    """Titre avec trait de séparation (design unifié)."""
    width = get_ui_width()
    print(f"\n{Colors.BOLD}{Colors.CYAN}{title}{Colors.RESET}")
    print(f"{Colors.CYAN}{'-' * width}{Colors.RESET}")


def print_separator() -> None:
    """Séparateur."""
    width = get_ui_width()
    print(f"{Colors.CYAN}{'-' * width}{Colors.RESET}")


def display_profiles(profiles: List[Dict[str, Any]]) -> None:
    """Affiche la liste des profils en tableau (design unifié, colonnes depuis ui_config.json)."""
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
        entity_txt = get_entity_label(entity_raw)
        entity_pad = _pad_visible(entity_txt[:W_TYPE], W_TYPE)
        entity = f"{Colors.MAGENTA}{entity_pad}{Colors.RESET}" if entity_raw in ("company", "pro") else f"{Colors.CYAN}{entity_pad}{Colors.RESET}"

        card_txt = (p.get("has_card") or "")[:W_CARTE]
        card_pad = _pad_visible(card_txt, W_CARTE)
        card_status = f"{Colors.GREEN}{card_pad}{Colors.RESET}" if p.get("has_card") == "OK" else f"{Colors.RED}{card_pad}{Colors.RESET}"

        proxy_txt = (p.get("has_proxy") or "")[:W_PROXY]
        proxy_pad = _pad_visible(proxy_txt, W_PROXY)
        proxy_status = f"{Colors.GREEN}{proxy_pad}{Colors.RESET}" if p.get("has_proxy") == "YES" else f"{Colors.YELLOW}{proxy_pad}{Colors.RESET}"

        _never = _i18n("last_used_never", "Jamais")
        raw_last = p.get("last_used")
        if not raw_last or str(raw_last).strip() in ("Jamais", "Never"):
            last_used = _never
        else:
            raw = str(raw_last).strip().replace("\r", "").replace("\n", "")[:10]
            last_used = raw if raw else _never

        num_cell = _pad_visible(f"[{idx}]", W_NUM)
        
        # Pour les profils unifiés, afficher le nom avec le device
        profile_name = p.get("name") or ""
        if p.get("is_unified") and p.get("device_key"):
            dev_label = get_device_label(p.get("device_key", "desktop"))
            if dev_label == "Mobile":
                dev_label = "Mob"
            profile_name = f"{profile_name[:14]}[{dev_label}]"
        name_cell = _pad_visible(profile_name[:W_PROFIL], W_PROFIL)
        
        country_pad = _pad_visible((p.get("country") or "")[:W_PAYS], W_PAYS)
        screen_cell = _pad_visible((p.get("screen") or "")[:W_ECRAN], W_ECRAN)
        dev_txt = get_device_label(p.get("device_type", "desktop"))
        dev_pad = _pad_visible(dev_txt, W_DEV)
        dev_cell = f"{Colors.MAGENTA}{dev_pad}{Colors.RESET}" if p.get("device_type") == "mobile" else f"{Colors.CYAN}{dev_pad}{Colors.RESET}"
        last_cell = _pad_visible(last_used[:W_LAST], W_LAST)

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
