#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module helpers de configuration

Ce module contient les fonctions liées à la configuration:
- Timezone
- Proxy
- Configuration Camoufox
"""

import json
import sys
from typing import Any, Optional

from core import Colors

# Import AppConfig depuis checkout_runner pour accès à la config globale
# Ce sera importé dynamiquement pour éviter les imports circulaires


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
        url = "https://api.ipify.org?format=text"  # Sera surchargé par AppConfig si disponible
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


def _build_base_camoufox_config(fingerprint: dict, ident: dict, country: str) -> dict:
    """
    Construit la configuration de base pour Camoufox.
    
    Args:
        fingerprint: Fingerprint adapté au navigateur
        ident: Identité du profil
        country: Code pays
        
    Returns:
        Dict de configuration pour Camoufox
    """
    screen_config = fingerprint.get("screen", {})
    window_config = fingerprint.get("window", {})
    
    return {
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


def _add_webgl_to_config(camoufox_config: dict, fingerprint: dict) -> None:
    """Ajoute les infos WebGL au config Camoufox si présentes."""
    if fingerprint.get("webGl:vendor"):
        camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
    if fingerprint.get("webGl:renderer"):
        camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]


def _desktop_webgl_for_platform(profile_seed: str = "") -> tuple:
    """Fallback : (os, webgl_config) pour desktop quand le fingerprint n'a pas encore webGl (anciens profils)."""
    from fingerprint import get_webgl_windows, get_webgl_macos, get_webgl_linux
    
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
