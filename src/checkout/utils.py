#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module utilitaires

Ce module contient les fonctions utilitaires générales.
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List

from core import Colors, DATA_DIR, SITE_CONFIGS_DIR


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
