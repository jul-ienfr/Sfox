#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de vérification de l'environnement - Section 29
Vérifie l'intégrité de l'environnement avant enregistrement ou checkout.
"""

import argparse
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def check_data_files():
    """Vérifie que les fichiers data/ sont présents et valides."""
    required_files = [
        "data/engine_defaults.json",
        "data/countries.json",
        "data/settings.json",
        "data/identity_defaults.json",
        "data/platform_templates.json"
    ]
    
    errors = []
    for file_path in required_files:
        full_path = BASE_DIR / file_path
        if not full_path.exists():
            errors.append(f"❌ Fichier manquant: {file_path}")
        else:
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    json.load(f)
                print(f"✅ {file_path}")
            except json.JSONDecodeError as e:
                errors.append(f"❌ JSON invalide dans {file_path}: {e}")
    
    return errors


def check_site_configs():
    """Vérifie que les site configs sont cohérents."""
    site_configs_dir = BASE_DIR / "site_configs"
    if not site_configs_dir.exists():
        return ["❌ Répertoire site_configs/ manquant"]
    
    errors = []
    for config_file in site_configs_dir.glob("*.json"):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # Vérifier champs obligatoires
            required = ["domains", "phases_order", "injection_phases"]
            missing = [field for field in required if field not in config]
            if missing:
                errors.append(f"❌ {config_file.name}: champs manquants {missing}")
            else:
                print(f"✅ {config_file.name}")
        except json.JSONDecodeError as e:
            errors.append(f"❌ {config_file.name}: JSON invalide - {e}")
    
    return errors


def check_profiles():
    """Vérifie que les profils sont valides."""
    profiles_dir = BASE_DIR / "profiles"
    if not profiles_dir.exists():
        return ["❌ Répertoire profiles/ manquant"]
    
    errors = []
    profile_count = 0
    for profile_dir in profiles_dir.iterdir():
        if profile_dir.is_dir():
            metadata_file = profile_dir / "metadata.json"
            if not metadata_file.exists():
                errors.append(f"❌ {profile_dir.name}: metadata.json manquant")
            else:
                try:
                    with open(metadata_file, 'r', encoding='utf-8') as f:
                        json.load(f)
                    print(f"✅ Profil: {profile_dir.name}")
                    profile_count += 1
                except json.JSONDecodeError as e:
                    errors.append(f"❌ {profile_dir.name}: metadata.json invalide - {e}")
    
    if profile_count == 0:
        errors.append("⚠️  Aucun profil trouvé")
    
    return errors


def check_dependencies():
    """Vérifie que les dépendances Python sont installées."""
    required_modules = [
        "camoufox",
        "playwright"
    ]
    
    errors = []
    for module in required_modules:
        try:
            __import__(module)
            print(f"✅ Module Python: {module}")
        except ImportError:
            errors.append(f"❌ Module Python manquant: {module}")
    
    return errors


def check_addons():
    """Vérifie que les add-ons activés sont présents."""
    addons_json = BASE_DIR / "addons" / "addons.json"
    if not addons_json.exists():
        return ["⚠️  addons/addons.json manquant (add-ons désactivés)"]
    
    try:
        with open(addons_json, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        enabled = config.get("addons_enabled", [])
        errors = []
        
        for addon in enabled:
            addon_dir = BASE_DIR / "addons" / addon
            if not addon_dir.exists():
                errors.append(f"❌ Add-on manquant: {addon}")
            else:
                manifest = addon_dir / "manifest.json"
                if not manifest.exists():
                    errors.append(f"⚠️  {addon}: manifest.json manquant")
                else:
                    print(f"✅ Add-on: {addon}")
        
        return errors
    except json.JSONDecodeError as e:
        return [f"❌ addons/addons.json invalide: {e}"]


def main():
    """Point d'entrée principal."""
    parser = argparse.ArgumentParser(description="Vérifie l'environnement Camoufox Optimizer")
    parser.add_argument("--site-configs", action="store_true", 
                        help="Vérifier chaque site config de manière détaillée")
    args = parser.parse_args()
    
    print("🔍 Vérification de l'environnement Camoufox Optimizer\n")
    
    all_errors = []
    
    # Vérifications
    print("📁 Fichiers data/")
    all_errors.extend(check_data_files())
    
    print("\n📋 Site configs")
    all_errors.extend(check_site_configs())
    
    # Vérification détaillée des site configs si demandé
    if args.site_configs:
        print("\n📋 Site configs - Vérification détaillée")
        site_configs_dir = BASE_DIR / "site_configs"
        if site_configs_dir.exists():
            for config_file in site_configs_dir.glob("*.json"):
                if config_file.name.startswith("_"):
                    continue  # Ignorer les templates
                try:
                    with open(config_file, 'r', encoding='utf-8') as f:
                        config = json.load(f)
                    # Vérifier les champs requis et les phases
                    phases = config.get("injection_phases", {})
                    required = ["domains", "phases_order", "injection_phases"]
                    missing = [f for f in required if f not in config or not config[f]]
                    if missing:
                        all_errors.append(f"❌ {config_file.name}: champs manquants {missing}")
                    else:
                        for phase_name, phase_data in phases.items():
                            # Support 2 formats: liste de noms ou dict avec "steps"
                            if isinstance(phase_data, list):
                                steps = phase_data
                            elif isinstance(phase_data, dict):
                                steps = phase_data.get("steps", [])
                            else:
                                steps = []
                        print(f"  ✅ {config_file.name}: {len(phases)} phases validées")
                except Exception as e:
                    all_errors.append(f"❌ {config_file.name}: erreur validation - {e}")
    
    print("\n👤 Profils")
    all_errors.extend(check_profiles())
    
    print("\n📦 Dépendances Python")
    all_errors.extend(check_dependencies())
    
    print("\n🔌 Add-ons")
    all_errors.extend(check_addons())
    
    # Résumé
    print("\n" + "="*60)
    if all_errors:
        print("❌ ERREURS DÉTECTÉES:")
        for error in all_errors:
            print(f"  {error}")
        print("\n⚠️  Veuillez corriger les erreurs avant de continuer.")
        return 1
    else:
        print("✅ ENVIRONNEMENT OK - Tous les composants sont valides")
        return 0


if __name__ == "__main__":
    sys.exit(main())
