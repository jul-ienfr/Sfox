#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox v33 - Checkout System
Chaque profil a une identité FIXE et RECONNAISSABLE
Support des commandes groupées (URLs séparées par virgule)
"""

import json
import re
import threading
import datetime
import sys
import os
import time
import hashlib
import gc  # OPTIMISATION: Pour libérer la mémoire après les phases longues
import ctypes  # OPTIMISATION: Import au niveau module
import traceback  # OPTIMISATION: Import au niveau module
from pathlib import Path
from typing import Dict, Any, Optional, List

# OPTIMISATION: Regex pré-compilées au niveau module
_LIMITED_EDITION_PATTERN = re.compile(r'(\d+)\s*-?(pcs|pièces)', re.IGNORECASE)

from core import Colors, UI_WIDTH, PROFILES_DIR, display_profiles, print_header, print_separator, resize_console
from core import BASE_DIR, DATA_DIR, SITE_CONFIGS_DIR

try:
    from addons_loader import load_addons, emit_hook, get_i18n_message
except ImportError:
    def load_addons():
        return []
    def get_i18n_message(key, default=None):
        return default if default is not None else key
    def emit_hook(*args, **kwargs):
        pass


# ========== GESTION FINGERPRINT PAR NAVIGATEUR ==========
def get_fingerprint_for_browser(fingerprint: dict, browser_type: str = "camoufox") -> dict:
    """
    Extrait le fingerprint adapté au navigateur choisi.
    
    Nouvelle structure supportée:
    {
        "common": { ... },      # Valeurs partagées
        "chrome": { ... },      # Spécifique Chrome
        "camoufox": { ... }     # Spécifique Camoufox/Firefox
    }
    
    Ancienne structure (rétro-compatible):
    { "userAgent": "...", ... }  # Retourné tel quel
    """
    if not fingerprint:
        return {}
    
    # Nouvelle structure avec common/chrome/camoufox
    if "common" in fingerprint or "chrome" in fingerprint or "camoufox" in fingerprint:
        common = fingerprint.get("common", {})
        browser_specific = fingerprint.get(browser_type, {})
        
        # Merger common + browser_specific (browser_specific a priorité)
        merged = {}
        merged.update(common)
        merged.update(browser_specific)
        
        # Gérer les sous-objets (screen, window)
        for key in ["screen", "window"]:
            if key in common or key in browser_specific:
                merged[key] = {}
                if key in common:
                    merged[key].update(common[key])
                if key in browser_specific:
                    merged[key].update(browser_specific[key])
        
        return merged
    
    # Ancienne structure - retourner tel quel
    return fingerprint


# ========== CONFIGURATION GLOBALE ==========
class AppConfig:
    """Configuration globale (data/settings.json)"""
    SCRIPT_DIR = BASE_DIR  # alias pour compatibilité
    DATA = {}

    @classmethod
    def load(cls):
        """Charge la configuration depuis data/settings.json"""
        config_path = DATA_DIR / "settings.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                cls.DATA = json.load(f)
        else:
            print(f"{Colors.RED}[FATAL] Fichier de configuration data/settings.json manquant.{Colors.RESET}")
            sys.exit(1)

    @classmethod
    def get(cls, key: str, default=None):
        """Clé de premier niveau uniquement (ex. 'launcher', 'typing_behavior')."""
        return cls.DATA.get(key, default)

    @classmethod
    def get_nested(cls, *keys, default=None):
        """
        Accès à une clé imbriquée (ex. get_nested('launcher', 'console_cols', default=80)).
        Retourne default si un maillon est absent.
        """
        data = cls.DATA
        for key in keys:
            if not isinstance(data, dict) or key not in data:
                return default
            data = data[key]
        return data

    @classmethod
    def set_nested(cls, *keys, value):
        """
        Modifie une clé imbriquée (ex. set_nested('checkout', 'test_mode', value=True)).
        """
        data = cls.DATA
        for key in keys[:-1]:
            if key not in data:
                data[key] = {}
            data = data[key]
        data[keys[-1]] = value

    @classmethod
    def save(cls):
        """Sauvegarde la configuration dans data/settings.json"""
        config_path = DATA_DIR / "settings.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(cls.DATA, f, indent=2, ensure_ascii=False)

    @classmethod
    def toggle_test_mode(cls) -> bool:
        """Bascule le mode test et retourne le nouvel état."""
        current = cls.get_nested('checkout', 'test_mode', default=False)
        new_value = not current
        cls.set_nested('checkout', 'test_mode', value=new_value)
        cls.save()
        return new_value

    @classmethod
    def get_timeout(cls, key: str, default: Any) -> Any:
        """Récupère un timeout depuis le profil de vitesse actif."""
        active_profile = cls.get("active_speed_profile", "rapide")
        profiles = cls.get("speed_profiles", {})
        timeouts = profiles.get(active_profile, {}).get("timeouts", {})
        return timeouts.get(key, default)

    @classmethod
    def get_test_mode(cls) -> bool:
        """Retourne l'état du mode test."""
        return cls.get_nested('checkout', 'test_mode', default=False)

    @classmethod
    def get_speed_profile(cls, profile_name: str) -> dict:
        """
        Retourne un profil de vitesse par nom ('rapide', 'moyen', 'lent').
        Retourne un dict vide si le profil n'existe pas.
        """
        return cls.get_nested('speed_profiles', profile_name, default={})

    @classmethod
    def get_default_speed_profile_name(cls) -> str:
        """Retourne le nom du profil de vitesse par défaut."""
        return cls.get('default_speed_profile', 'moyen')

    @classmethod
    def get_merged_speed_config(cls, site_config: dict) -> dict:
        """
        Fusionne les paramètres de vitesse selon cette priorité :
        1. Paramètres explicites du site (typing_behavior, click_behavior, etc.)
        2. Profil de vitesse spécifié par le site (speed_profile)
        3. Profil de vitesse par défaut (default_speed_profile)
        4. Paramètres globaux restants (typing_behavior sans vitesse, etc.)
        
        Retourne un dict avec typing_behavior, click_behavior, touch_behavior, engine_settings
        """
        # Déterminer le profil de vitesse à utiliser
        site_speed_profile = site_config.get('speed_profile', '')
        default_profile_name = cls.get_default_speed_profile_name()
        profile_name = site_speed_profile if site_speed_profile else default_profile_name
        
        # Charger le profil de vitesse
        speed_profile = cls.get_speed_profile(profile_name)
        
        # Construire les configs de base depuis le profil de vitesse
        result = {
            'typing_behavior': {},
            'click_behavior': {},
            'touch_behavior': {},
            'engine_settings': {}
        }
        
        # 1. Appliquer les valeurs du profil de vitesse
        if speed_profile:
            # Mapping des clés du profil vers les clés de config
            if 'typing' in speed_profile:
                result['typing_behavior'].update(speed_profile['typing'])
            if 'click' in speed_profile:
                result['click_behavior'].update(speed_profile['click'])
            if 'touch' in speed_profile:
                result['touch_behavior'].update(speed_profile['touch'])
            if 'engine' in speed_profile:
                result['engine_settings'].update(speed_profile['engine'])
        
        # 2. Appliquer les paramètres globaux restants (non-vitesse)
        global_typing = cls.get('typing_behavior', {})
        global_click = cls.get('click_behavior', {})
        global_touch = cls.get('touch_behavior', {})
        global_engine = cls.get('engine_settings', {})
        
        # Fusionner sans écraser les valeurs du profil de vitesse
        for k, v in global_typing.items():
            if k not in result['typing_behavior']:
                result['typing_behavior'][k] = v
        for k, v in global_click.items():
            if k not in result['click_behavior']:
                result['click_behavior'][k] = v
        for k, v in global_touch.items():
            if k not in result['touch_behavior']:
                result['touch_behavior'][k] = v
        for k, v in global_engine.items():
            if k not in result['engine_settings']:
                result['engine_settings'][k] = v
        
        # 3. Appliquer les overrides explicites du site (priorité maximale)
        site_typing = site_config.get('typing_behavior', {})
        site_click = site_config.get('click_behavior', {})
        site_touch = site_config.get('touch_behavior', {})
        site_engine = site_config.get('engine_settings', {})
        
        result['typing_behavior'].update(site_typing)
        result['click_behavior'].update(site_click)
        result['touch_behavior'].update(site_touch)
        result['engine_settings'].update(site_engine)
        
        # Ajouter le nom du profil utilisé pour debug
        result['_speed_profile_used'] = profile_name
        
        return result

# ========== LOGGER ==========
class Logger:
    def __init__(self, profile_name: str):
        self.profile = profile_name
        self.log_dir = PROFILES_DIR / profile_name / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = self.log_dir / f"{ts}.log"

    def write(self, tag: str, msg: str, color: str = ""):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        color_code = getattr(Colors, color.upper(), "") if color else ""
        reset = Colors.RESET if color else ""
        line = f"[{timestamp}] [{tag}] {msg}"
        print(f"{color_code}{line}{reset}")
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(line + "\n")

# ========== FINGERPRINT (partagé avec Profile.py) ==========
from fingerprint import generate_stable_fingerprint, get_webgl_windows, get_webgl_macos, get_webgl_linux

# ========== PROFILE MANAGER ==========
class ProfileManager:
    def __init__(self, profile_name: str, device_key: str = None):
        """
        Charge un profil.
        - profile_name: nom du dossier du profil
        - device_key: pour les profils unifiés, "desktop" ou "mobile"
        """
        self.name = profile_name
        self.device_key = device_key
        self.path = PROFILES_DIR / profile_name
        self.data_file = self.path / "metadata.json"

        if not self.data_file.exists():
            raise FileNotFoundError(f"Profile {profile_name} not found")

        with open(self.data_file, 'r', encoding='utf-8') as f:
            self.data = json.load(f)
        
        # Nettoyer les données parasites des anciennes versions
        self._clean_legacy_data()
        
        # Déterminer si c'est un profil unifié
        self.is_unified = "devices" in self.data
        
        if self.is_unified:
            # Profil unifié : extraire les données du device spécifié
            if not device_key:
                device_key = "desktop"  # Par défaut
            self.device_key = device_key
            
            devices = self.data.get("devices", {})
            device_data = devices.get(device_key, {})
            
            # Reconstituer la structure "classique" pour la compatibilité RUNTIME (pas sauvegardé)
            self.fingerprint = device_data.get("fingerprint")
            if not self.fingerprint:
                # Générer un fingerprint si manquant
                temp_identity = self.data.get("identity", {}).copy()
                temp_identity["device_type"] = device_key
                temp_identity["os"] = device_data.get("os", "windows" if device_key == "desktop" else "android")
                self.fingerprint = generate_stable_fingerprint(temp_identity)
                self.data["devices"][device_key]["fingerprint"] = self.fingerprint
                self.save()
            
            # Créer une vue "identity" RUNTIME avec les infos du device (pas sauvegardé dans self.data)
            self.identity = self.data.get("identity", {}).copy()
            self.identity["device_type"] = device_data.get("device_type", device_key)
            self.identity["os"] = device_data.get("os", "windows" if device_key == "desktop" else "android")
            self.identity["screen"] = device_data.get("screen", "1920x1080")
            self.identity["locale"] = device_data.get("locale", "fr-FR")
            
            # NE PAS modifier self.data avec les données runtime pour les profils unifiés
            # self.fingerprint et self.identity sont des attributs d'instance pour le runtime
        else:
            # Ancien format : profil simple
            if "fingerprint" not in self.data:
                self.data["fingerprint"] = generate_stable_fingerprint(self.data.get("identity", {}))
                self.save()
            else:
                # Mise à jour des profils existants : champs manquants
                fp = self.data["fingerprint"]
                screen = fp.get("screen", {})
                ident = self.data.get("identity", {})
                is_mobile = ident.get("device_type") == "mobile" or "Android" in (fp.get("userAgent") or "")
                needs_regen = (
                    "availWidth" not in screen or "availHeight" not in screen or "maxTouchPoints" not in fp
                    or "deviceMemory" not in fp
                    or "webGl:vendor" not in fp or "webGl:renderer" not in fp
                )
                if needs_regen:
                    self.data["fingerprint"] = generate_stable_fingerprint(self.data.get("identity", {}))
                    self.save()
            
            # Pour ancien format, les attributs pointent vers self.data
            self.identity = self.data.get("identity", {})
            self.fingerprint = self.data.get("fingerprint", {})

        self.update_last_used()
    
    def _clean_legacy_data(self):
        """Nettoie les données parasites des anciennes versions."""
        needs_save = False
        
        # Si c'est un profil unifié, supprimer le fingerprint à la racine
        if "devices" in self.data and "fingerprint" in self.data:
            del self.data["fingerprint"]
            needs_save = True
        
        # Nettoyer les champs device-specific de identity pour les profils unifiés
        if "devices" in self.data:
            identity = self.data.get("identity", {})
            for field in ["device_type", "os", "screen", "locale"]:
                if field in identity:
                    del identity[field]
                    needs_save = True
        
        if needs_save:
            self.save()

    def save(self):
        """Sauvegarde les modifications"""
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def update_last_used(self):
        now = datetime.datetime.now().isoformat()
        if self.is_unified and self.device_key:
            # Pour les profils unifiés, mettre à jour le last_used du device
            if "devices" in self.data and self.device_key in self.data["devices"]:
                self.data["devices"][self.device_key]["last_used"] = now
        else:
            self.data["last_used"] = now
        self.save()

    def add_order_to_history(self, site_domain: str, product_urls: list, status: str = "completed", ip: str = None):
        """
        Ajoute une commande à l'historique du profil.
        
        Args:
            site_domain: Domaine du site (ex: "norev.com")
            product_urls: Liste des URLs des produits commandés
            status: Statut de la commande ("completed", "failed", "test")
            ip: Adresse IP utilisée
        """
        now = datetime.datetime.now().isoformat()
        
        # Initialiser l'historique s'il n'existe pas
        if "order_history" not in self.data:
            self.data["order_history"] = []
        
        # Créer l'entrée de commande
        order_entry = {
            "date": now,
            "site": site_domain,
            "products": product_urls if isinstance(product_urls, list) else [product_urls],
            "device": self.device_key or "unknown",
            "status": status
        }
        
        # Ajouter l'IP si fournie
        if ip:
            order_entry["ip"] = ip
        
        # Ajouter au début de l'historique (plus récent en premier)
        self.data["order_history"].insert(0, order_entry)
        
        # Limiter l'historique aux 50 dernières commandes
        self.data["order_history"] = self.data["order_history"][:50]
        
        self.save()

    def get_order_history(self, site_filter: str = None) -> list:
        """
        Retourne l'historique des commandes, optionnellement filtré par site.
        
        Args:
            site_filter: Si fourni, ne retourne que les commandes de ce site
        """
        history = self.data.get("order_history", [])
        if site_filter:
            history = [o for o in history if o.get("site") == site_filter]
        return history

    def has_ordered_on_site(self, site_domain: str) -> bool:
        """Vérifie si ce profil a déjà commandé sur ce site."""
        return any(o.get("site") == site_domain for o in self.data.get("order_history", []))

    def last_order_on_site(self, site_domain: str) -> dict:
        """Retourne la dernière commande sur ce site, ou None."""
        for order in self.data.get("order_history", []):
            if order.get("site") == site_domain:
                return order
        return None

    @staticmethod
    def list_profiles():
        """Liste tous les profils disponibles. Gère les profils unifiés (devices) et anciens."""
        profiles = []
        if not PROFILES_DIR.is_dir():
            return []
        for p in PROFILES_DIR.iterdir():
            if not p.is_dir() or not (p / "metadata.json").exists():
                continue
            try:
                with open(p / "metadata.json", 'r', encoding='utf-8') as f:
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
                        last_used = dev_data.get("last_used") or "Jamais"
                        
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
                            "device_key": dev_key,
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
                    # Ancien format : profil simple
                    screen_str = ident.get("screen", "1920x1080")
                    device_type = ident.get("device_type", "desktop")
                    if device_type != "mobile" and ident.get("os") == "android":
                        device_type = "mobile"
                    if device_type != "mobile" and "x" in screen_str:
                        try:
                            w, h = map(int, screen_str.split("x"))
                            if w <= 500 and h <= 1000:
                                device_type = "mobile"
                        except ValueError:
                            pass
                    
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
                        "device_key": None,
                        "country": ident.get("country", "??"),
                        "entity": ident.get("entity_type", "individual"),
                        "last_used": data.get("last_used") or "Jamais",
                        "screen": screen_str,
                        "device_type": device_type,
                        "has_card": "OK" if data.get("payment", {}).get("card_number") else "NO",
                        "has_proxy": "YES" if data.get("proxy", {}).get("enabled") else "NO",
                        "is_real": is_real,
                        "is_unified": False,
                        "extra_info": extra_info
                    })
            except (OSError, json.JSONDecodeError) as e:
                print(f"{Colors.YELLOW}[!] Profil ignoré '{p.name}': {e}{Colors.RESET}", file=sys.stderr)
                continue
        return sorted(profiles, key=lambda x: (x["name"], x.get("device_key") or ""))

# ========== UTILS ==========
def load_json(path: Path) -> Dict[str, Any]:
    """Charge un fichier JSON"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def load_site_config(url: str) -> Optional[Dict[str, Any]]:
    """Charge la config JSON selon l'URL"""
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.replace("www.", "")

    for config_file in SITE_CONFIGS_DIR.glob("*.json"):
        try:
            config = load_json(config_file)
            if any(d in domain for d in config.get("domains", [])):
                return config
        except (OSError, json.JSONDecodeError) as e:
            print(f"{Colors.YELLOW}[!] Impossible de charger {config_file.name}: {e}{Colors.RESET}", file=sys.stderr)
            continue
    return None

def clean_digits(value: Any) -> str:
    """Garde uniquement les chiffres"""
    return ''.join(c for c in str(value) if c.isdigit())

def resolve_template(template: str, data: Dict[str, Any]) -> str:
    """Résout les templates {first_name} {last_name}"""
    result = str(template)
    for key, val in data.items():
        result = result.replace(f"{{{key}}}", str(val))
    return result

def load_country_codes() -> Dict[str, str]:
    """Charge les codes pays -> noms depuis data/countries.json (cache partagé avec engine)."""
    from core import get_country_map_raw
    raw = get_country_map_raw()
    result = {}
    for code, val in raw.items():
        if isinstance(val, dict):
            result[code] = val.get("name", code)
        else:
            result[code] = str(val)
    if result:
        return result
    return {
        "FR": "France", "US": "United States", "TR": "Turkey", "DE": "Germany",
        "ES": "Spain", "IT": "Italy", "GB": "United Kingdom", "CA": "Canada"
    }

def load_urls_from_file() -> List[str]:
    """
    Charge les URLs depuis data/urls.txt
    Garde les lignes intactes (les virgules seront traitées plus tard)
    """
    urls_file = DATA_DIR / "urls.txt"
    if not urls_file.exists():
        return []
    try:
        with open(urls_file, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip() and not line.startswith('#')]
    except (OSError, IOError) as e:
        print(f"{Colors.YELLOW}[!] Impossible de lire urls.txt: {e}{Colors.RESET}", file=sys.stderr)
        return []

def parse_url_line(line: str) -> List[str]:
    """
    Parse une ligne d'URL pour détecter les commandes groupées
    Sépare par virgule et nettoie chaque URL
    """
    if ',' in line:
        # Commande groupée : plusieurs URLs séparées par virgule
        urls = [url.strip() for url in line.split(',') if url.strip()]
        return urls
    else:
        # Commande simple : une seule URL
        return [line.strip()]

LAST_RUN_FILE = DATA_DIR / "last_run.json"

def save_last_run(selected_profiles: List[str], urls: List[str], url_line_indices: Optional[List[int]] = None) -> None:
    """Enregistre le dernier profil + URLs (+ indices de lignes urls.txt) pour l'option 'Relancer dernier'."""
    try:
        LAST_RUN_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = {"profiles": selected_profiles, "urls": urls}
        if url_line_indices is not None:
            data["url_line_indices"] = url_line_indices
        with open(LAST_RUN_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except (OSError, IOError):
        pass

def load_last_run():
    """Charge le dernier profil + URLs. Retourne (selected_profiles, urls, url_line_indices) ou None si absent/invalide."""
    for path in (LAST_RUN_FILE, Path.cwd() / "last_run.json"):
        if not path.exists():
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            profiles = data.get("profiles")
            urls = data.get("urls")
            if not profiles or not urls:
                continue
            url_line_indices = data.get("url_line_indices")
            return (list(profiles), list(urls), url_line_indices if url_line_indices is not None else None)
        except (OSError, IOError, json.JSONDecodeError):
            continue
    return None

def clear_last_run_if_profiles_deleted(deleted_profile_names: List[str]) -> None:
    """Supprime l'historique 'Relancer dernier' si un des profils supprimés était dedans."""
    if not deleted_profile_names:
        return
    if not LAST_RUN_FILE.exists():
        return
    try:
        with open(LAST_RUN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        saved = set(data.get("profiles") or [])
        if saved & set(deleted_profile_names):
            LAST_RUN_FILE.unlink()
    except (OSError, IOError, json.JSONDecodeError):
        pass

def ensure_urls_txt_exists():
    """Crée data/urls.txt s'il n'existe pas"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    urls_path = DATA_DIR / "urls.txt"
    if not urls_path.exists():
        default_content = """# URLs pour checkout automatique
# Ajoute tes URLs ici (une par ligne)
# Les lignes commençant par # sont ignorées
# Pour commander plusieurs articles ensemble, sépare les URLs par une virgule

https://ko-fi.com/daijro/shop
https://www.paytr.com/odeme/test
"""
        with open(urls_path, 'w', encoding='utf-8') as f:
            f.write(default_content)
        print(f"{Colors.GREEN}[√] Fichier urls.txt créé avec URLs par défaut{Colors.RESET}\n")

def get_timezone_from_country(country_code: str) -> str:
    """Retourne le timezone selon le pays (utilise si identity.timezone non défini)."""
    timezones = {
        "FR": "Europe/Paris", "US": "America/New_York", "TR": "Europe/Istanbul",
        "DE": "Europe/Berlin", "ES": "Europe/Madrid", "IT": "Europe/Rome",
        "GB": "Europe/London", "CA": "America/Toronto", "BE": "Europe/Brussels",
        "CH": "Europe/Zurich", "NL": "Europe/Amsterdam", "PT": "Europe/Lisbon"
    }
    return timezones.get(country_code.upper() if country_code else "", "Europe/Paris")


def get_timezone_for_profile(ident: dict) -> str:
    """Timezone du profil : identity.timezone (ex. pour proxy) ou déduit du pays. Cohérence IP / JS."""
    return ident.get("timezone") or get_timezone_from_country(ident.get("country", "FR"))

def get_public_ip_via_proxy(proxy_str: str, url: str, timeout: float = 10.0) -> Optional[str]:
    """Récupère l'IP publique vue via le proxy (pour cohérence WebRTC : pas de fuite d'IP réelle)."""
    try:
        from urllib.request import Request, urlopen, ProxyHandler, build_opener
        proxy_handler = ProxyHandler({"http": proxy_str, "https": proxy_str})
        opener = build_opener(proxy_handler)
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip() or None
    except Exception:
        return None


def get_public_ip_no_proxy(timeout: float = 8.0) -> Optional[str]:
    """Récupère l'IP publique de la machine (sans proxy) pour cohérence timezone / IP."""
    try:
        url = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        from urllib.request import Request, urlopen
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip() or None
    except Exception:
        return None


def get_timezone_from_ip(ip: str, timeout: float = 5.0) -> Optional[str]:
    """Récupère le timezone (TZ identifier) pour une IP via ip-api.com (gratuit, pas de clé)."""
    if not ip or not ip.strip():
        return None
    try:
        from urllib.request import Request, urlopen
        url = f"http://ip-api.com/json/{ip.strip()}?fields=timezone"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("timezone") or None
    except Exception:
        return None

def _desktop_webgl_for_platform(profile_seed: str = "") -> tuple:
    """Fallback : (os, webgl_config) pour desktop quand le fingerprint n'a pas encore webGl (anciens profils)."""
    seed = hash(profile_seed) & 0x7FFFFFFF
    if sys.platform == "win32":
        lst = get_webgl_windows()
        os_name = "windows"
    elif sys.platform == "darwin":
        lst = get_webgl_macos()
        os_name = "macos"
    else:
        lst = get_webgl_linux()
        os_name = "linux"
    if not lst:
        return (os_name, ("Unknown", "Unknown"))
    idx = seed % len(lst)
    return (os_name, lst[idx])


def _get_headless_value(browser_cfg: dict):
    """Retourne la valeur headless pour Camoufox : False, True, ou 'virtual' (Xvfb sur Linux uniquement)."""
    raw = browser_cfg.get("headless", False)
    if raw == "virtual":
        if sys.platform.startswith("linux"):
            return "virtual"
        print(f"{Colors.YELLOW}[i] headless='virtual' est réservé à Linux (Xvfb). Sous {sys.platform}, utilisation headless=True.{Colors.RESET}", file=sys.stderr)
        return True
    if raw in (True, "true", "yes", 1):
        return True
    return False

def get_proxy_string(proxy_data: Any) -> Optional[str]:
    """Convertit les données proxy en format Camoufox.
    Supporte le nouveau format: {enabled, type, address, username, password}
    """
    if not proxy_data:
        return None

    if isinstance(proxy_data, str):
        if not proxy_data.startswith("http"):
            return f"http://{proxy_data}"
        return proxy_data

    if isinstance(proxy_data, dict):
        # Nouveau format avec enabled/type/address
        if "enabled" in proxy_data:
            if not proxy_data.get("enabled", False):
                return None  # Proxy désactivé
            
            proxy_type = proxy_data.get("type", "http")
            address = proxy_data.get("address", "")
            if not address:
                return None
            
            username = proxy_data.get("username", "")
            password = proxy_data.get("password", "")
            
            # Construire l'URL du proxy
            if username and password:
                # Format: type://user:pass@host:port
                return f"{proxy_type}://{username}:{password}@{address}"
            else:
                return f"{proxy_type}://{address}"
        
        # Ancien format avec "server"
        server = proxy_data.get("server")
        if server:
            if not server.startswith("http"):
                return f"http://{server}"
            return server

    return None

def _move_browser_window_top_right() -> None:
    """Place la fenêtre du navigateur (Firefox/Camoufox) le plus en haut à droite possible. Windows uniquement."""
    if sys.platform != "win32":
        return
    try:
        # OPTIMISATION: ctypes importé au niveau module
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        SM_CXSCREEN = 0
        screen_width = user32.GetSystemMetrics(SM_CXSCREEN)
        found_hwnd = []

        def enum_cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, buf, 256)
                if buf.value == "MozillaWindowClass":
                    found_hwnd.append(hwnd)
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        if not found_hwnd:
            return
        hwnd = found_hwnd[0]
        class RECT(ctypes.Structure):
            _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                        ("right", wintypes.LONG), ("bottom", wintypes.LONG)]
        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return
        w = rect.right - rect.left
        # Coller en haut à droite : bord droit de la fenêtre = bord droit de l'écran, bord haut = 0
        new_x = max(0, screen_width - w)
        new_y = 0
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        user32.SetWindowPos(hwnd, None, new_x, new_y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
    except Exception:
        pass


# Design unifié — print_header, print_separator, display_profiles importés depuis common
def wrap_text(text: str, max_width: int = 76, indent: str = "    ") -> List[str]:
    """Découpe un texte long en plusieurs lignes"""
    if len(text) <= max_width:
        return [text]

    lines = []
    while len(text) > max_width:
        # Trouver le dernier espace avant max_width
        split_pos = text.rfind('/', 0, max_width)
        if split_pos == -1 or split_pos < max_width // 2:
            split_pos = max_width

        lines.append(text[:split_pos + 1])
        text = indent + text[split_pos + 1:]

    if text:
        lines.append(text)

    return lines

def display_urls(url_lines: List[str]):
    """
    Affiche la liste des URLs disponibles avec détection des commandes groupées
    Affiche les URLs complètes sur plusieurs lignes si nécessaire
    """
    print_header("URLs disponibles")

    for idx, line in enumerate(url_lines, 1):
        urls_in_line = parse_url_line(line)

        if len(urls_in_line) > 1:
            print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.MAGENTA}Commande groupée ({len(urls_in_line)} articles){Colors.RESET}")
            for i, url in enumerate(urls_in_line, 1):
                wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 12, indent="       ")
                for j, wrapped in enumerate(wrapped_lines):
                    if j == 0:
                        print(f"       {Colors.WHITE}Article {i}: {wrapped}{Colors.RESET}")
                    else:
                        print(f"       {wrapped}")
        else:
            url = urls_in_line[0]
            wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 10, indent="  ")
            for j, wrapped in enumerate(wrapped_lines):
                if j == 0:
                    print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.WHITE}{wrapped}{Colors.RESET}")
                else:
                    print(f"    {wrapped}")

    print_separator()
    print(f"{Colors.YELLOW}  Numero(s) de commande (ex: 1 ou 1,3,5)   [N] URL manuelle   [O] Ouvrir le navigateur seul   [Entree] Quitter{Colors.RESET}")
    print_separator()

# ========== EXECUTION ==========
def _emit_step_failure(page, step_name, phase, s_data, config, merged_config, logger, user_callback=None):
    """Émet le hook on_step_failure pour les add-ons, puis délègue à user_callback si fourni.
    Retourne 'retry'|'skip'|'stop' (défaut: 'stop')."""
    emit_hook("on_step_failure", page=page, step_name=step_name, phase=phase, s_data=s_data, config=config, merged_config=merged_config, logger=logger)
    if user_callback:
        try:
            return user_callback(page, step_name, phase, s_data, config, merged_config, logger) or "stop"
        except Exception:
            return "stop"
    return "stop"


def execute_profile(profile_name: str, urls: List[str], device_key: str = None, on_step_failed_callback=None) -> bool:
    """Exécute un checkout avec identité FIXE du profil.
    - device_key: pour les profils unifiés, "desktop" ou "mobile"
    - on_step_failed_callback: optionnel, pour mode hybride (apprentissage sur blocage)
    """
    # Callback passé à run_injection : émet le hook on_step_failure puis délègue à l'éventuel callback utilisateur
    def _step_failure_callback(page, step_name, phase, s_data, config, merged_config, logger):
        return _emit_step_failure(page, step_name, phase, s_data, config, merged_config, logger, on_step_failed_callback)

    # Variable pour stocker le résultat avant la fermeture du navigateur
    # (la fermeture peut échouer sur Windows/libuv sans que le processus ait échoué)
    _checkout_success = None
    
    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[KO] {e}{Colors.RESET}")
        return False

    logger = Logger(profile_name)

    main_url = urls[0]
    config = load_site_config(main_url)
    if not config:
        logger.write("ERR", f"Pas de configuration pour {main_url}", "RED")
        return False

    emit_hook("config_loaded", config=config)
    emit_hook("before_run", profile_name=profile_name, urls=urls, config=config)
    # Proxy override (addon-proxy peut avoir défini config["_proxy_override"])
    proxy_override = config.get("_proxy_override")

    site_settings = config.get("settings", {})
    max_pieces = site_settings.get("max_limited_edition_pieces")
    if max_pieces is not None:
        for url in urls:
            # OPTIMISATION: Utilise la regex pré-compilée
            match = _LIMITED_EDITION_PATTERN.search(url)
            if match:
                pieces_in_url = int(match.group(1))
                logger.write("INFO", f"URL '{url.split('/')[-1]}' indique une édition limitée : {pieces_in_url} pièces", "MAGENTA")
                if pieces_in_url > max_pieces:
                    logger.write("SKIP", f"Le nombre de pièces ({pieces_in_url}) dépasse le maximum autorisé ({max_pieces}). Arrêt.", "YELLOW")
                    return True

    schedule_config = config.get("schedule", {})
    if schedule_config.get("enabled", False):
        start_at_str = schedule_config.get("start_at")
        if start_at_str:
            try:
                start_at = datetime.datetime.fromisoformat(start_at_str.replace("Z", "+00:00"))
                now = datetime.datetime.now(datetime.timezone.utc)

                if start_at > now:
                    wait_seconds = (start_at - now).total_seconds()
                    logger.write("WAIT", f"Démarrage programmé à {start_at_str}. Attente de {wait_seconds:.0f} secondes...", "YELLOW")
                    time.sleep(wait_seconds)
                    logger.write("GO", "Heure de démarrage atteinte. Lancement du processus !", "GREEN")
                else:
                    logger.write("INFO", "Heure de démarrage déjà passée, lancement immédiat.", "CYAN")
            except ValueError:
                logger.write("ERR", f"Format de date invalide dans schedule.start_at: '{start_at_str}'", "RED")
                return False

    country_codes = load_country_codes()

    logger.write("==", f"PROFIL: {profile_name}", "MAGENTA")
    if len(urls) > 1:
        logger.write("==", f"COMMANDE GROUPÉE: {len(urls)} articles", "MAGENTA")
    for i, url in enumerate(urls, 1):
        logger.write("==", f"Article #{i}: {url}", "MAGENTA")

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    # Adapter le fingerprint pour Camoufox (nouvelle structure common/chrome/camoufox)
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")

    entity_type = ident.get("entity_type", "perso").lower()
    entity_label = "PRO" if entity_type in ("company", "pro") else "PERSO"
    logger.write("INFO", f"Type: {entity_label}", "MAGENTA")
    logger.write("INFO", f"Fingerprint: {fingerprint.get('userAgent', 'N/A')[:50]}...", "CYAN")

    # Assurer que le chemin système inclut le répertoire du script pour l'import de 'engine'
    sys.path.insert(0, str(BASE_DIR))
    try:
        from injection_engine import run_injection, signal_checkout_done, StopRequested
    except ImportError:
        logger.write("ERR", "Module 'injection_engine.py' introuvable. Assurez-vous qu'il est dans src/.", "RED")
        return False

    try:
        country = ident.get("country", "FR")

        screen_config = fingerprint.get("screen", {})
        window_config = fingerprint.get("window", {})

        is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")

        proxy_str = (proxy_override if proxy_override else get_proxy_string(pm.data.get("proxy")))
        timezone = get_timezone_for_profile(ident)
        camoufox_config = {
            "navigator.userAgent": fingerprint.get("userAgent"),
            "navigator.platform": fingerprint.get("platform"),
            "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
            "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
            "screen.width": screen_config.get("width", 1920),
            "screen.height": screen_config.get("height", 1080),
            "screen.availWidth": screen_config.get("availWidth", 1920),
            "screen.availHeight": screen_config.get("availHeight", 1040),
            "screen.colorDepth": screen_config.get("colorDepth", 24),
            "screen.pixelDepth": screen_config.get("pixelDepth", 24),
            "window.outerWidth": window_config.get("outerWidth", 1920),
            "window.outerHeight": window_config.get("outerHeight", 1080),
            "window.innerWidth": window_config.get("innerWidth", 1900),
            "window.innerHeight": window_config.get("innerHeight", 980),
            "window.devicePixelRatio": fingerprint.get("devicePixelRatio", 1.0),
            "locale:language": ident.get("locale", "fr-FR").split('-')[0],
            "locale:region": country,
        }
        # Camoufox ne supporte pas navigator.deviceMemory dans config → on ne l'injecte pas
        if not proxy_str:
            # Cohérence IP / timezone : le site voit l'IP réelle, on aligne le timezone JS sur cette IP.
            public_ip = get_public_ip_no_proxy()
            if public_ip:
                tz = get_timezone_from_ip(public_ip)
                camoufox_config["timezone"] = tz or timezone
                if tz:
                    logger.write("INFO", f"Timezone (IP machine): {tz}", "CYAN")
            else:
                camoufox_config["timezone"] = timezone
        if fingerprint.get("webGl:vendor"):
            camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
        if fingerprint.get("webGl:renderer"):
            camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]

        # Variable pour stocker l'IP utilisée (pour enregistrement dans le profil)
        used_ip = None
        
        if proxy_str:
            logger.write("INFO", f"Proxy: {proxy_str}", "CYAN")
            ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
            ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
            webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
            if webrtc_ip:
                used_ip = webrtc_ip
                camoufox_config["webrtc:ipv4"] = webrtc_ip
                logger.write("INFO", f"WebRTC IPv4 forcé: {webrtc_ip}", "CYAN")
                tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
                camoufox_config["timezone"] = tz_from_ip or timezone
                if tz_from_ip:
                    logger.write("INFO", f"Timezone (IP): {tz_from_ip}", "CYAN")
            else:
                camoufox_config["timezone"] = timezone
        else:
            # Sans proxy, utiliser l'IP publique directe
            used_ip = public_ip
        
        # Enregistrer l'IP utilisée dans le profil
        if used_ip:
            pm.data["last_ip"] = used_ip
            pm.data["last_ip_date"] = datetime.datetime.now().isoformat()
            pm.save()
            logger.write("INFO", f"IP enregistrée: {used_ip}", "CYAN")

        logger.write("INFO", f"Identite FIXE chargee (generee le {fingerprint.get('generated_at', 'N/A')[:10]})", "GREEN")

        # Chemin du fichier cookies pour ce profil (séparé par device pour profils unifiés)
        if pm.is_unified and pm.device_key:
            cookies_path = pm.path / f"cookies_{pm.device_key}.json"
        else:
            cookies_path = pm.path / "cookies.json"
        console_topmost_stop = threading.Event()

        # Import paresseux : Camoufox/Playwright ne sont chargés qu'au moment du lancement du navigateur
        from camoufox.sync_api import Camoufox

        browser_cfg = AppConfig.get("browser") or {}
        block_images = browser_cfg.get("block_images", False)
        headless = _get_headless_value(browser_cfg)
        humanize_val = browser_cfg.get("humanize", True)
        # Tous les profils : os + webgl_config depuis le fingerprint (fixe par profil) pour ne pas fuiter le GPU réel.
        camoufox_kw = dict(
            headless=headless,
            humanize=humanize_val,
            geoip=bool(proxy_str),
            proxy=proxy_str,
            config=camoufox_config,
            i_know_what_im_doing=True,
            block_images=block_images,
        )
        if is_mobile:
            camoufox_kw["os"] = "linux"
            camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
        else:
            if fingerprint.get("webGl:vendor") and fingerprint.get("webGl:renderer"):
                os_from_ident = (ident.get("os") or "windows").lower()
                os_platform = "macos" if os_from_ident == "macos" else ("windows" if os_from_ident == "windows" else "linux")
                camoufox_kw["os"] = os_platform
                camoufox_kw["webgl_config"] = (fingerprint["webGl:vendor"], fingerprint["webGl:renderer"])
            else:
                os_platform, webgl_platform = _desktop_webgl_for_platform(pm.name)
                camoufox_kw["os"] = os_platform
                camoufox_kw["webgl_config"] = webgl_platform
        with Camoufox(**camoufox_kw) as browser:
            inner_w = window_config.get("innerWidth", 1900)
            inner_h = window_config.get("innerHeight", 980)
            record_video_dir = config.get("_record_video_dir")
            if is_mobile:
                # Contexte mobile : touch, viewport = fingerprint (cohérence smartphone)
                ctx_kw = {"viewport": {"width": inner_w, "height": inner_h}, "has_touch": True}
                if record_video_dir:
                    ctx_kw["record_video_dir"] = record_video_dir
                context = browser.new_context(**ctx_kw)
                page = context.new_page()
            else:
                if record_video_dir:
                    context = browser.new_context(
                        viewport={"width": inner_w, "height": inner_h},
                        record_video_dir=record_video_dir,
                    )
                    page = context.new_page()
                else:
                    page = browser.new_page()
                    page.set_viewport_size({"width": inner_w, "height": inner_h})

            # Fenêtre navigateur le plus en haut à droite possible (Windows) — court délai pour création fenêtre
            try:
                page.wait_for_load_state("domcontentloaded", timeout=AppConfig.get_timeout("domcontentloaded_timeout_ms", 3000))
            except Exception:
                pass
            time.sleep(0.15)
            _move_browser_window_top_right()

            # Option : garder la console au premier plan pendant le checkout (app_config launcher.console_always_on_top)
            launcher_cfg = (AppConfig.DATA or {}).get("launcher", {})
            if sys.platform == "win32" and launcher_cfg.get("console_always_on_top", False):
                def _keep_console_on_top():
                    try:
                        # OPTIMISATION: ctypes importé au niveau module
                        kernel32 = ctypes.windll.kernel32
                        user32 = ctypes.windll.user32
                        HWND_TOPMOST = -1
                        SWP_NOMOVE, SWP_NOSIZE, SWP_NOACTIVATE = 0x0002, 0x0001, 0x0010
                        while not console_topmost_stop.wait(2):
                            hwnd = kernel32.GetConsoleWindow()
                            if hwnd:
                                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                    except Exception:
                        pass
                t = threading.Thread(target=_keep_console_on_top, daemon=True)
                t.start()

            try:
                # Charger les cookies existants si présents (avant toute navigation)
                had_cookies_before_navigation = False
                if cookies_path.exists():
                    try:
                        with open(cookies_path, 'r', encoding='utf-8') as f:
                            storage_state = json.load(f)
                        if storage_state.get("cookies"):
                            page.context.add_cookies(storage_state["cookies"])
                            had_cookies_before_navigation = True
                            logger.write("OK", f"Cookies chargés ({len(storage_state['cookies'])} cookies)", "GREEN")
                    except Exception as e:
                        logger.write("WARN", f"Impossible de charger les cookies : {e}", "YELLOW")

                logger.write("INFO", f"Navigation vers {main_url}", "CYAN")
                
                # Retry logic configurable : settings globaux + surcharge par site
                global_retry = AppConfig.get("global_settings", {}).get("retry", {})
                site_retry = config.get("retry", {})  # Surcharge par site si définie
                
                nav_max_attempts = site_retry.get("navigation_max_attempts", 
                                    global_retry.get("navigation_max_attempts", 
                                    global_retry.get("max_attempts", 3)))
                nav_delay = site_retry.get("delay_between_attempts_sec",
                             global_retry.get("delay_between_attempts_sec", 2))
                nav_timeout = config.get("settings", {}).get("navigation_timeout_ms",
                               global_retry.get("navigation_timeout_ms", 60000))
                
                navigation_success = False
                for attempt in range(1, nav_max_attempts + 1):
                    try:
                        # OPTIMISATION: domcontentloaded est plus rapide que load (défaut)
                        # Un humain commence à interagir dès que la page est visible, pas quand toutes les images sont chargées
                        page.goto(main_url, timeout=nav_timeout, wait_until="domcontentloaded")
                        navigation_success = True
                        break
                    except Exception as nav_error:
                        if attempt < nav_max_attempts:
                            logger.write("WARN", f"Tentative {attempt}/{nav_max_attempts} échouée, rechargement...", "YELLOW")
                            try:
                                page.reload(timeout=AppConfig.get_timeout("page_reload_timeout_ms", 30000), wait_until="domcontentloaded")
                            except:
                                pass
                            time.sleep(nav_delay)
                        else:
                            logger.write("ERR", f"Échec navigation après {nav_max_attempts} tentatives : {nav_error}", "RED")
                            raise nav_error
                
                if not navigation_success:
                    raise Exception(f"Navigation échouée après {nav_max_attempts} tentatives")

                # Mode hybride : forcer profil LENT pour permettre observation et intervention
                if on_step_failed_callback:
                    config["speed_profile"] = "lent"
                    logger.write("INFO", "Mode hybride : profil vitesse LENT (observation / intervention)", "CYAN")

                try:
                    test_mode = AppConfig.get_test_mode()
                    success = run_injection(page, pm, config, logger, country_codes, AppConfig, urls, had_cookies_before_navigation, test_mode, on_step_failed_callback=_step_failure_callback)
                except StopRequested:
                    logger.write("STOP", "Arrêt demandé (touche S).", "YELLOW")
                    success = False

                # Sauvegarder les cookies à la fin de la session
                try:
                    cookies = page.context.cookies()
                    storage_state = {"cookies": cookies, "origins": []}
                    with open(cookies_path, 'w', encoding='utf-8') as f:
                        json.dump(storage_state, f, indent=2, ensure_ascii=False)
                    logger.write("OK", f"Cookies sauvegardés ({len(cookies)} cookies)", "GREEN")
                except Exception as e:
                    logger.write("WARN", f"Impossible de sauvegarder les cookies : {e}", "YELLOW")

                if success:
                    logger.write("OK", "Processus termine avec succes", "GREEN")
                    # Enregistrer la commande dans l'historique du profil
                    try:
                        site_domain = config.get("domains", ["unknown"])[0] if config else "unknown"
                        test_mode = AppConfig.get_test_mode()
                        status = "test" if test_mode else "completed"
                        last_ip = pm.data.get("last_ip")
                        pm.add_order_to_history(site_domain, urls, status=status, ip=last_ip)
                        logger.write("OK", get_i18n_message("checkout_saved_history", "Commande enregistrée dans l'historique ({site})").format(site=site_domain), "GREEN")
                    except Exception as e:
                        logger.write("WARN", get_i18n_message("checkout_history_fail", "Impossible d'enregistrer l'historique : {msg}").format(msg=e), "YELLOW")
                else:
                    logger.write("KO", get_i18n_message("checkout_errors_done", "Processus terminé avec erreurs"), "RED")

                _checkout_success = success
                emit_hook("after_run", success=success, profile_name=profile_name, urls=urls)
                emit_hook("on_checkout_success" if success else "on_checkout_failure", profile_name=profile_name, urls=urls)
                return success
            finally:
                console_topmost_stop.set()

    except Exception as e:
        # Erreur de fermeture du navigateur (Windows/libuv) : ne pas considérer comme échec
        # si le processus de checkout avait réussi
        is_browser_close_error = "Browser.close" in str(e) or "Connection closed" in str(e)
        if is_browser_close_error and _checkout_success is True:
            logger.write("WARN", get_i18n_message("checkout_browser_close_ignored", "Erreur de fermeture navigateur (ignorée)"), "YELLOW")
            emit_hook("after_run", success=True, profile_name=profile_name, urls=urls)
            emit_hook("on_checkout_success", profile_name=profile_name, urls=urls)
            return True
        
        logger.write("ERR", get_i18n_message("checkout_fatal_error", "Erreur fatale : {msg}").format(msg=e), "RED")
        # OPTIMISATION: traceback importé au niveau module
        traceback.print_exc()
        success = _checkout_success if _checkout_success is not None else False
        emit_hook("after_run", success=success, profile_name=profile_name, urls=urls)
        emit_hook("on_checkout_failure", profile_name=profile_name, urls=urls)
        return success

# ========== TEST FINGERPRINT ==========
def run_fingerprint_test(profile_name: str, device_key: str = None) -> None:
    """Ouvre le profil avec Camoufox et navigue vers l'URL de test fingerprint (browserscan, pixelscan, etc.)."""
    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[!] {e}{Colors.RESET}")
        return

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    # Adapter le fingerprint pour Camoufox (nouvelle structure common/chrome/camoufox)
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")
    country = ident.get("country", "FR")
    screen_config = fingerprint.get("screen", {})
    window_config = fingerprint.get("window", {})

    is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")
    proxy_str = get_proxy_string(pm.data.get("proxy"))

    camoufox_config = {
        "navigator.userAgent": fingerprint.get("userAgent"),
        "navigator.platform": fingerprint.get("platform"),
        "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
        "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
        "screen.width": screen_config.get("width", 1920),
        "screen.height": screen_config.get("height", 1080),
        "screen.availWidth": screen_config.get("availWidth", 1920),
        "screen.availHeight": screen_config.get("availHeight", 1040),
        "screen.colorDepth": screen_config.get("colorDepth", 24),
        "screen.pixelDepth": screen_config.get("pixelDepth", 24),
        "window.outerWidth": window_config.get("outerWidth", 1920),
        "window.outerHeight": window_config.get("outerHeight", 1080),
        "window.innerWidth": window_config.get("innerWidth", 1900),
        "window.innerHeight": window_config.get("innerHeight", 980),
        "window.devicePixelRatio": fingerprint.get("devicePixelRatio", 1.0),
        "locale:language": ident.get("locale", "fr-FR").split('-')[0],
        "locale:region": country,
    }
    # Camoufox ne supporte pas navigator.deviceMemory dans config → on ne l'injecte pas
    if not proxy_str:
        # Cohérence IP / timezone : le site voit l'IP réelle, on aligne le timezone JS sur cette IP.
        public_ip = get_public_ip_no_proxy()
        if public_ip:
            tz = get_timezone_from_ip(public_ip)
            if tz:
                camoufox_config["timezone"] = tz
            else:
                camoufox_config["timezone"] = get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)
    if fingerprint.get("webGl:vendor"):
        camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
    if fingerprint.get("webGl:renderer"):
        camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]

    if proxy_str:
        ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
        webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
        if webrtc_ip:
            camoufox_config["webrtc:ipv4"] = webrtc_ip
            tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
            camoufox_config["timezone"] = tz_from_ip or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)

    test_url = (AppConfig.DATA or {}).get("global_settings", {}).get("fingerprint_test_url", "https://www.browserscan.net")
    browser_cfg = AppConfig.get("browser") or {}
    headless = _get_headless_value(browser_cfg)
    humanize_val = browser_cfg.get("humanize", True)
    block_images = browser_cfg.get("block_images", False)

    from camoufox.sync_api import Camoufox

    # Tous les profils : os + webgl_config depuis le fingerprint (fixe par profil) pour ne pas fuiter le GPU réel.
    camoufox_kw = dict(
        headless=headless,
        humanize=humanize_val,
        geoip=bool(proxy_str),
        proxy=proxy_str,
        config=camoufox_config,
        i_know_what_im_doing=True,
        block_images=block_images,
    )
    if is_mobile:
        camoufox_kw["os"] = "linux"
        camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
    else:
        if fingerprint.get("webGl:vendor") and fingerprint.get("webGl:renderer"):
            os_from_ident = (ident.get("os") or "windows").lower()
            os_platform = "macos" if os_from_ident == "macos" else ("windows" if os_from_ident == "windows" else "linux")
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = (fingerprint["webGl:vendor"], fingerprint["webGl:renderer"])
        else:
            os_platform, webgl_platform = _desktop_webgl_for_platform(profile_name)
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = webgl_platform

    inner_w = window_config.get("innerWidth", 1900)
    inner_h = window_config.get("innerHeight", 980)
    print(f"{Colors.CYAN}[*] Ouverture du profil '{profile_name}' ({'Mobile' if is_mobile else 'Desktop'}) vers {test_url}{Colors.RESET}\n")
    with Camoufox(**camoufox_kw) as browser:
        if is_mobile:
            context = browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            page = context.new_page()
        else:
            page = browser.new_page()
            page.set_viewport_size({"width": inner_w, "height": inner_h})
        page.goto(test_url, timeout=AppConfig.get_timeout("page_goto_timeout_ms", 60000))
        if not sys.platform.startswith("linux") or headless != "virtual":
            try:
                page.wait_for_load_state("domcontentloaded", timeout=AppConfig.get_timeout("domcontentloaded_timeout_ms", 10000))
            except Exception:
                pass
            _move_browser_window_top_right()
        print(f"{Colors.GREEN}[OK] Consultez les résultats du test sur la page.{Colors.RESET}")
        print(f"{Colors.YELLOW}     Appuyez sur ENTRÉE pour fermer le navigateur...{Colors.RESET}\n")
        input()
    print(f"{Colors.CYAN}[*] Navigateur fermé.{Colors.RESET}\n")


# ========== SESSION LIBRE (navigateur sans URL / sans checkout) ==========
def run_browser_only(profile_name: str, device_key: str = None) -> None:
    """Ouvre le profil dans un navigateur sans URL : session libre, l'utilisateur navigue comme il veut."""
    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[!] {e}{Colors.RESET}")
        return

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    # Adapter le fingerprint pour Camoufox (nouvelle structure common/chrome/camoufox)
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")
    country = ident.get("country", "FR")
    screen_config = fingerprint.get("screen", {})
    window_config = fingerprint.get("window", {})

    is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")
    proxy_str = get_proxy_string(pm.data.get("proxy"))

    camoufox_config = {
        "navigator.userAgent": fingerprint.get("userAgent"),
        "navigator.platform": fingerprint.get("platform"),
        "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
        "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
        "screen.width": screen_config.get("width", 1920),
        "screen.height": screen_config.get("height", 1080),
        "screen.availWidth": screen_config.get("availWidth", 1920),
        "screen.availHeight": screen_config.get("availHeight", 1040),
        "screen.colorDepth": screen_config.get("colorDepth", 24),
        "screen.pixelDepth": screen_config.get("pixelDepth", 24),
        "window.outerWidth": window_config.get("outerWidth", 1920),
        "window.outerHeight": window_config.get("outerHeight", 1080),
        "window.innerWidth": window_config.get("innerWidth", 1900),
        "window.innerHeight": window_config.get("innerHeight", 980),
        "window.devicePixelRatio": fingerprint.get("devicePixelRatio", 1.0),
        "locale:language": ident.get("locale", "fr-FR").split('-')[0],
        "locale:region": country,
    }
    if not proxy_str:
        public_ip = get_public_ip_no_proxy()
        if public_ip:
            tz = get_timezone_from_ip(public_ip)
            camoufox_config["timezone"] = tz or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)
    if fingerprint.get("webGl:vendor"):
        camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
    if fingerprint.get("webGl:renderer"):
        camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]

    if proxy_str:
        ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
        webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
        if webrtc_ip:
            camoufox_config["webrtc:ipv4"] = webrtc_ip
            tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
            camoufox_config["timezone"] = tz_from_ip or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)

    browser_cfg = AppConfig.get("browser") or {}
    headless = _get_headless_value(browser_cfg)
    humanize_val = browser_cfg.get("humanize", True)
    block_images = browser_cfg.get("block_images", False)

    from camoufox.sync_api import Camoufox

    camoufox_kw = dict(
        headless=headless,
        humanize=humanize_val,
        geoip=bool(proxy_str),
        proxy=proxy_str,
        config=camoufox_config,
        i_know_what_im_doing=True,
        block_images=block_images,
    )
    if is_mobile:
        camoufox_kw["os"] = "linux"
        camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
    else:
        if fingerprint.get("webGl:vendor") and fingerprint.get("webGl:renderer"):
            os_from_ident = (ident.get("os") or "windows").lower()
            os_platform = "macos" if os_from_ident == "macos" else ("windows" if os_from_ident == "windows" else "linux")
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = (fingerprint["webGl:vendor"], fingerprint["webGl:renderer"])
        else:
            os_platform, webgl_platform = _desktop_webgl_for_platform(profile_name)
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = webgl_platform

    inner_w = window_config.get("innerWidth", 1900)
    inner_h = window_config.get("innerHeight", 980)
    
    # Chemin du fichier cookies (séparé par device pour profils unifiés)
    if pm.is_unified and pm.device_key:
        cookies_path = pm.path / f"cookies_{pm.device_key}.json"
    else:
        cookies_path = pm.path / "cookies.json"

    print(f"{Colors.CYAN}[*] Ouverture du profil '{profile_name}' en session libre ({'Mobile' if is_mobile else 'Desktop'}){Colors.RESET}\n")
    with Camoufox(**camoufox_kw) as browser:
        if is_mobile:
            context = browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            page = context.new_page()
        else:
            page = browser.new_page()
            page.set_viewport_size({"width": inner_w, "height": inner_h})
        try:
            page.wait_for_load_state("domcontentloaded", timeout=AppConfig.get_timeout("domcontentloaded_timeout_ms", 2000))
        except Exception:
            pass
        time.sleep(0.1)
        _move_browser_window_top_right()

        if cookies_path.exists():
            try:
                with open(cookies_path, 'r', encoding='utf-8') as f:
                    storage_state = json.load(f)
                if storage_state.get("cookies"):
                    page.context.add_cookies(storage_state["cookies"])
                    print(f"{Colors.GREEN}[OK] Cookies chargés.{Colors.RESET}")
            except Exception:
                pass

        page.goto("about:blank", timeout=AppConfig.get_timeout("about_blank_timeout_ms", 10000))
        print(f"{Colors.GREEN}[OK] Navigateur ouvert. Session libre : naviguez comme vous voulez.{Colors.RESET}")
        print(f"{Colors.YELLOW}     Appuyez sur ENTRÉE dans cette console pour fermer le navigateur.{Colors.RESET}\n")
        input()

        try:
            cookies = page.context.cookies()
            storage_state = {"cookies": cookies, "origins": []}
            with open(cookies_path, 'w', encoding='utf-8') as f:
                json.dump(storage_state, f, indent=2, ensure_ascii=False)
            print(f"{Colors.GREEN}[OK] Cookies sauvegardés.{Colors.RESET}")
        except Exception:
            pass

    print(f"{Colors.CYAN}[*] Navigateur fermé.{Colors.RESET}\n")

# ========== MENU PRINCIPAL ==========
def main():
    """Menu principal avec couleurs optimisé pour Windows CMD"""
    if sys.platform == "win32":
        os.system("chcp 65001 > nul")
        os.system("cls")
    else:
        os.system("clear")

    AppConfig.load()
    ensure_urls_txt_exists()
    load_addons()

    # Mode test fingerprint : --fingerprint-test ou -t
    if "--fingerprint-test" in sys.argv or "-t" in sys.argv:
        profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
        if not profiles:
            print(f"\n{Colors.RED}[!] Aucun profil dans profiles/{Colors.RESET}")
            sys.exit(1)
        print_header("Test fingerprint - Selection du profil")
        print(f"\n{Colors.BOLD}{Colors.YELLOW}  SELECTION DU PROFIL{Colors.RESET}\n")
        display_profiles(profiles)
        print(f"\n  {Colors.RED}[0]{Colors.RESET} Quitter")
        print_separator()
        try:
            choice = input(f"\n{Colors.CYAN}  Numero du profil a tester : {Colors.RESET}").strip()
            if choice == "0":
                sys.exit(0)
            idx = int(choice)
            if idx < 1 or idx > len(profiles):
                raise IndexError("hors limite")
            selected_name = profiles[idx - 1]["name"]
        except (ValueError, IndexError):
            print(f"{Colors.RED}[!] Choix invalide.{Colors.RESET}")
            sys.exit(1)
        run_fingerprint_test(selected_name)
        sys.exit(0)

    profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])

    if not profiles:
        print(f"\n{Colors.RED}[!] Aucun profil dans profiles/{Colors.RESET}")
        sys.exit(1)

    # Redimensionner la console selon le nombre de profils
    # Profils Real_ = 2 lignes, autres = 1 ligne + header/footer
    real_count = sum(1 for p in profiles if p.get("name", "").startswith("Real_"))
    other_count = len(profiles) - real_count
    lines_needed = (real_count * 2) + other_count + 18
    # Largeur minimale de 105 pour les lignes Real_ avec détails
    min_width = 105 if real_count > 0 else 90
    resize_console(lines_needed, min_width)

    print_header("Checkout - Selection profil et commande")
    print()

    # Boucle pour permettre la bascule du mode test avec [T]
    while True:
        # Afficher l'état du mode test
        test_mode = AppConfig.get_test_mode()
        if test_mode:
            print(f"{Colors.BOLD}{Colors.YELLOW}  SELECTION DU PROFIL{Colors.RESET}   {Colors.YELLOW}[MODE TEST]{Colors.RESET} Pause avant validation\n")
        else:
            # Gros avertissement MODE RÉEL bien visible
            print(f"{Colors.RED}  {'='*70}{Colors.RESET}")
            print(f"{Colors.RED}{Colors.BOLD}  !!!  ATTENTION : MODE REEL - PAIEMENTS REELS ACTIFS  !!!{Colors.RESET}")
            print(f"{Colors.RED}  {'='*70}{Colors.RESET}")
            print(f"{Colors.YELLOW}  Appuyez sur [T] pour passer en mode TEST si necessaire{Colors.RESET}\n")
        
        display_profiles(profiles)

        print(f"\n  {Colors.GREEN}[A]{Colors.RESET} Tous   {Colors.GREEN}[P]{Colors.RESET} Plusieurs (ex: 1,2,3)   {Colors.GREEN}[L]{Colors.RESET} Relancer dernier")
        print(f"  {Colors.MAGENTA}[M]{Colors.RESET} Modifier profil   {Colors.CYAN}[T]{Colors.RESET} Mode Test   {Colors.RED}[0]{Colors.RESET} Quitter")
        print_separator()

        choice = input(f"\n{Colors.CYAN}  Choix profil : {Colors.RESET}").strip()
        
        # Bascule mode test
        if choice.upper() == "T":
            new_state = AppConfig.toggle_test_mode()
            if new_state:
                print(f"\n{Colors.YELLOW}[MODE TEST] Active - Le checkout s'arretera avant la validation du paiement{Colors.RESET}")
            else:
                print(f"\n{Colors.GREEN}[MODE REEL] Active - Le checkout validera le paiement automatiquement{Colors.RESET}")
            time.sleep(1)
            # Réafficher le menu
            os.system('cls' if os.name == 'nt' else 'clear')
            print_header("Checkout - Selection profil et commande")
            print()
            continue
        
        # Modifier un profil
        if choice.upper() == "M":
            # Importer et lancer le mode édition
            from profile_manager import mode_edit
            mode_edit()
            # Réafficher le menu après modification
            os.system('cls' if os.name == 'nt' else 'clear')
            print_header("Checkout - Selection profil et commande")
            print()
            # Recharger les profils (ils ont peut-être changé)
            profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
            continue
        
        break  # Sortir de la boucle si ce n'est pas [T] ou [M]

    used_last_run = False
    try:

        if choice == "0":
            print(f"{Colors.YELLOW}Au revoir !{Colors.RESET}")
            sys.exit(0)

        if choice.upper() == "L":
            last = load_last_run()
            if not last:
                print(f"{Colors.RED}[!] Aucun dernier lancement enregistré.{Colors.RESET}")
                print(f"{Colors.YELLOW}     Choisissez un profil (ex: 3), puis un numéro de commande dans urls.txt (ex: 2).{Colors.RESET}")
                print(f"{Colors.YELLOW}     Après un run complet, [L] relancera ce même couple profil + site.{Colors.RESET}")
                sys.exit(1)
            saved_profiles, saved_urls, saved_line_indices = last
            # Convertir les dicts en noms si nécessaire (compatibilité ancien format)
            saved_profile_names = []
            for p in saved_profiles:
                if isinstance(p, dict):
                    saved_profile_names.append(p.get("name", ""))
                else:
                    saved_profile_names.append(str(p))
            profile_names = {p["name"] for p in profiles}
            invalid_profiles = [n for n in saved_profile_names if n not in profile_names]
            if invalid_profiles:
                print(f"{Colors.RED}[!] Option invalide : le(s) profil(s) ont été supprimés ({', '.join(invalid_profiles)}). Relance impossible.{Colors.RESET}")
                sys.exit(1)
            if saved_line_indices:
                url_lines = load_urls_from_file()
                if not url_lines:
                    print(f"{Colors.RED}[!] Option invalide : urls.txt est vide ou absent. Les URLs ont changé, relance impossible.{Colors.RESET}")
                    sys.exit(1)
                current_urls = []
                for idx in saved_line_indices:
                    if idx < 1 or idx > len(url_lines):
                        print(f"{Colors.RED}[!] Option invalide : les URLs ont été modifiées (urls.txt). Relance impossible.{Colors.RESET}")
                        sys.exit(1)
                    current_urls.extend(parse_url_line(url_lines[idx - 1]))
                if current_urls != saved_urls:
                    print(f"{Colors.RED}[!] Option invalide : les URLs ont été modifiées (urls.txt). Relance impossible.{Colors.RESET}")
                    sys.exit(1)
            # Convertir les anciens formats (strings) en dicts
            selected_profiles = []
            for sp in saved_profiles:
                if isinstance(sp, str):
                    selected_profiles.append({"name": sp, "device_key": None})
                else:
                    selected_profiles.append(sp)
            urls = saved_urls
            used_last_run = True
            first_name = selected_profiles[0]["name"] if isinstance(selected_profiles[0], dict) else selected_profiles[0]
            if len(selected_profiles) == 1 and len(urls) == 1:
                print(f"\n{Colors.GREEN}[OK] Relance: profil '{first_name}', site: {urls[0]}{Colors.RESET}")
            elif len(selected_profiles) == 1:
                print(f"\n{Colors.GREEN}[OK] Relance: profil '{first_name}', {len(urls)} site(s):{Colors.RESET}")
                for u in urls[:5]:
                    print(f"       {u}")
                if len(urls) > 5:
                    print(f"       ... et {len(urls) - 5} autre(s)")
            else:
                profile_names = [p["name"] if isinstance(p, dict) else p for p in selected_profiles]
                print(f"\n{Colors.GREEN}[OK] Relance: {len(selected_profiles)} profil(s) ({', '.join(profile_names)}), {len(urls)} site(s):{Colors.RESET}")
                print(f"       {urls[0]}" + (f" (+{len(urls)-1} autre(s))" if len(urls) > 1 else ""))
        elif choice.upper() == "A":
            selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")} for p in profiles]
            print(f"\n{Colors.GREEN}[OK] {len(selected_profiles)} profil(s) selectionne(s){Colors.RESET}")
        elif choice.upper() == "P" or "," in choice:
            # "P" ou "1,2" ou "3, 5, 7" : plusieurs profils
            if choice.upper() == "P":
                indices_str = input(f"{Colors.CYAN}  Indices (ex: 1,3,5) : {Colors.RESET}").strip()
            else:
                indices_str = choice
            selected_indices = [int(i.strip()) for i in indices_str.split(",") if i.strip()]
            selected_profiles = [{"name": profiles[i - 1]["name"], "device_key": profiles[i - 1].get("device_key")} for i in selected_indices if 1 <= i <= len(profiles)]
            if not selected_profiles:
                print(f"{Colors.RED}[!] Aucun indice valide (ex: 1,2,3){Colors.RESET}")
                sys.exit(1)
            print(f"\n{Colors.GREEN}[OK] {len(selected_profiles)} profil(s) selectionne(s){Colors.RESET}")
        else:
            idx = int(choice)
            if idx < 1 or idx > len(profiles):
                raise IndexError("hors limite")
            p = profiles[idx - 1]
            selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")}]
            display_name = f"{p['name']}[{p.get('device_key', 'default')}]" if p.get("device_key") else p["name"]
            print(f"\n{Colors.GREEN}[OK] Profil '{display_name}'{Colors.RESET}")

    except (ValueError, IndexError):
        print(f"{Colors.RED}[!] Choix invalide (un numero, 1,2,3, A, L ou 0){Colors.RESET}")
        sys.exit(1)

    url_line_indices = None
    if not used_last_run:
        url_lines = load_urls_from_file()
        if url_lines:
            display_urls(url_lines)
            url_choice = input(f"\n{Colors.CYAN}  Choix commande : {Colors.RESET}").strip()
            if not url_choice:
                print(f"{Colors.YELLOW}Aucune selection. Au revoir !{Colors.RESET}")
                sys.exit(0)
            if url_choice.upper() == "O":
                run_browser_only(selected_profiles[0])
                print(f"{Colors.YELLOW}Appuyez sur ENTRÉE pour quitter...{Colors.RESET}")
                input()
                sys.exit(0)
            if url_choice.upper() == "N":
                url_input = input(f"{Colors.CYAN}  URL(s) (sep. par virgule) : {Colors.RESET}").strip()
                urls = parse_url_line(url_input) if url_input else []
            else:
                try:
                    line_indices = [int(i.strip()) for i in url_choice.split(',')]
                    urls = []
                    for line_idx in line_indices:
                        if 1 <= line_idx <= len(url_lines):
                            line_urls = parse_url_line(url_lines[line_idx - 1])
                            urls.extend(line_urls)
                    if not urls:
                        print(f"{Colors.RED}[!] Aucune URL valide sélectionnée{Colors.RESET}")
                        sys.exit(1)
                    url_line_indices = line_indices
                    if len(urls) > 1:
                        print(f"\n{Colors.GREEN}[√] COMMANDE GROUPÉE: {len(urls)} article(s) sélectionné(s):{Colors.RESET}")
                    else:
                        print(f"\n{Colors.GREEN}[√] 1 article sélectionné:{Colors.RESET}")
                    for i, u in enumerate(urls, 1):
                        print(f"  {Colors.WHITE}→ Article {i}: {u}{Colors.RESET}")
                except ValueError:
                    print(f"{Colors.RED}[!] Format invalide. Utilisez des numéros (ex: 1,3,5), [N] URL manuelle ou [O] Ouvrir le navigateur seul.{Colors.RESET}")
                    sys.exit(1)
        else:
            print(f"\n{Colors.YELLOW}[i] Fichier 'urls.txt' vide ou non trouvé.{Colors.RESET}")
            print_separator()
            url_input = input(f"\n{Colors.CYAN}{Colors.BOLD}>>> Entrez l'URL ou [O] Ouvrir le navigateur seul : {Colors.RESET}").strip()
            if url_input.strip().upper() == "O":
                run_browser_only(selected_profiles[0])
                print(f"{Colors.YELLOW}Appuyez sur ENTRÉE pour quitter...{Colors.RESET}")
                input()
                sys.exit(0)
            urls = parse_url_line(url_input) if url_input else []

    if not urls:
        print(f"{Colors.RED}[!] Aucune URL fournie{Colors.RESET}")
        sys.exit(1)

    for u in urls:
        if not u.startswith("http"):
            print(f"{Colors.RED}[!] URL invalide : '{u}' (doit commencer par http:// ou https://){Colors.RESET}")
            sys.exit(1)

    save_last_run(selected_profiles, urls, url_line_indices)

    # EXECUTION
    print_header("DEMARRAGE DES PROCESSUS")

    results = []
    for profile_info in selected_profiles:
        profile_name = profile_info["name"] if isinstance(profile_info, dict) else profile_info
        device_key = profile_info.get("device_key") if isinstance(profile_info, dict) else None
        display_name = f"{profile_name}[{device_key}]" if device_key else profile_name
        print(f"\n{Colors.CYAN}{Colors.BOLD}[>>] Traitement : {display_name}{Colors.RESET}")
        success = execute_profile(profile_name, urls, device_key)
        results.append((display_name, success))
        # OPTIMISATION: Libérer la mémoire après chaque profil traité
        gc.collect()

    # RESUME
    print_header("RÉSUMÉ FINAL")

    success_count = sum(1 for _, success in results if success)
    total_count = len(results)

    for profile_name, success in results:
        status_icon = "√" if success else "✗"
        status_color = Colors.GREEN if success else Colors.RED
        print(f"{status_color}{Colors.BOLD}[{status_icon}] {profile_name}{Colors.RESET}")

    print_separator()
    print(f"\n{Colors.BOLD}{Colors.CYAN}{get_i18n_message('success_count_label', 'Succès : {count}/{total}').format(count=success_count, total=total_count)}{Colors.RESET}")
    print(f"\n{Colors.YELLOW}{get_i18n_message('press_enter_quit', 'Appuyez sur ENTRÉE pour quitter...')}{Colors.RESET}")
    # Libérer les listeners pause (getch) pour que Entrée et Ctrl+C fonctionnent
    try:
        from injection_engine import signal_checkout_done
        signal_checkout_done()
        time.sleep(0.25)
    except Exception:
        pass
    input()

if __name__ == "__main__":
    main()
