#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vérification compatibilité profil/site - Section 41
Vérifie si un profil est compatible avec un site_config.
"""

import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_profile(profile_name: str):
    """Charger les données du profil."""
    profile_dir = BASE_DIR / "profiles" / profile_name
    if not profile_dir.exists():
        return None
    
    metadata_file = profile_dir / "metadata.json"
    if not metadata_file.exists():
        return None
    
    try:
        with open(metadata_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError:
        return None


def load_site_config(site_name: str):
    """Charger la config du site."""
    config_file = BASE_DIR / "site_configs" / f"{site_name}.json"
    if not config_file.exists():
        return None
    
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError:
        return None


def check_country_compatibility(profile, site_config):
    """Vérifier compatibilité pays."""
    profile_country = profile.get("identity", {}).get("country", "")
    site_domains = site_config.get("domains", [])
    
    # Vérifier si le site est spécifique à un pays
    for domain in site_domains:
        if any(cc in domain.lower() for cc in [".fr", ".uk", ".de", ".us", ".es", ".it"]):
            site_country = domain.split(".")[-1].upper()
            if profile_country and profile_country != site_country:
                return False, f"Pays profil ({profile_country}) ≠ site ({site_country})"
    
    return True, "OK"


def check_currency_compatibility(profile, site_config):
    """Vérifier compatibilité devise."""
    profile_currency = profile.get("identity", {}).get("currency", "")
    
    # Si le site a une devise préférée
    site_currency = site_config.get("settings", {}).get("preferred_currency", "")
    
    if site_currency and profile_currency and profile_currency != site_currency:
        return False, f"Devise profil ({profile_currency}) ≠ site ({site_currency})"
    
    return True, "OK"


def check_payment_methods(profile, site_config):
    """Vérifier compatibilité méthodes paiement."""
    profile_cards = profile.get("payment_profiles", {})
    site_payment_methods = site_config.get("payment_methods", {})
    
    if not profile_cards:
        return True, "OK (pas de cartes dans profil)"
    
    # Vérifier si le site accepte les cartes
    has_card_payment = any(
        pm.get("type") == "card" 
        for pm in site_payment_methods.values()
    )
    
    if not has_card_payment:
        return False, "Site n'accepte pas les cartes"
    
    return True, "OK"


def check_compatibility(profile_name: str, site_name: str):
    """Vérifier compatibilité complète."""
    profile = load_profile(profile_name)
    if not profile:
        print(f"❌ Profil introuvable: {profile_name}")
        return False
    
    site_config = load_site_config(site_name)
    if not site_config:
        print(f"❌ Config introuvable: {site_name}")
        return False
    
    print(f"🔍 Compatibilité: {profile_name} ↔ {site_name}\n")
    
    checks = [
        ("Pays", check_country_compatibility),
        ("Devise", check_currency_compatibility),
        ("Paiement", check_payment_methods),
    ]
    
    all_ok = True
    for name, check_func in checks:
        ok, msg = check_func(profile, site_config)
        status = "✅" if ok else "❌"
        print(f"{status} {name}: {msg}")
        if not ok:
            all_ok = False
    
    return all_ok


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python check_profile_site_compatibility.py <profile> <site>")
        print("Exemple: python check_profile_site_compatibility.py mon_profil norev")
        sys.exit(1)
    
    profile_name = sys.argv[1]
    site_name = sys.argv[2]
    
    compatible = check_compatibility(profile_name, site_name)
    sys.exit(0 if compatible else 1)
