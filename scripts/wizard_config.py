#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wizard de configuration - Section 106
Interface interactive pour créer une nouvelle config.
"""

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def prompt(question: str, default: str = None):
    """Afficher question et récupérer réponse."""
    if default:
        prompt_text = f"{question} [{default}]: "
    else:
        prompt_text = f"{question}: "
    
    response = input(prompt_text).strip()
    return response or default


def prompt_choice(question: str, choices: list):
    """Afficher choix et récupérer sélection."""
    print(f"\n{question}")
    for i, choice in enumerate(choices, 1):
        print(f"  {i}. {choice}")
    
    while True:
        try:
            choice_num = int(input("Choisir (numéro): "))
            if 1 <= choice_num <= len(choices):
                return choices[choice_num - 1]
        except ValueError:
            pass
        print("❌ Choix invalide")


def wizard_config():
    """Wizard interactif pour créer une config."""
    print("=" * 60)
    print("🧙 Wizard Création Configuration Checkout")
    print("=" * 60)
    
    config = {
        "config_version": "1.0",
        "speed_profile": "rapide"
    }
    
    # Domaines
    print("\n📍 DOMAINES")
    domain = prompt("Domaine principal (ex: example.com)")
    if domain:
        config["domains"] = [domain]
    
    # Plateforme
    print("\n🏪 PLATEFORME")
    platform = prompt_choice(
        "Plateforme e-commerce:",
        ["Shopify", "WooCommerce", "PrestaShop", "Magento", "Autre"]
    )
    config["platform"] = platform.lower()
    
    # Pays
    print("\n🌍 PAYS")
    country = prompt("Code pays (ex: FR, US, DE)", "FR")
    config["country"] = country
    
    # Speed profile
    print("\n⚡ VITESSE")
    speed = prompt_choice(
        "Profil de vitesse:",
        ["Rapide (urgent, drops)", "Moyen (normal)", "Lent (sûr, stable)"]
    ).split()[0].lower()
    config["speed_profile"] = speed
    
    # Phases
    print("\n📋 PHASES")
    phases_input = prompt(
        "Phases (séparées par virgules, ex: panier, livraison, paiement)",
        "panier,livraison,paiement"
    )
    
    phases = [p.strip() for p in phases_input.split(",")]
    config["phases_order"] = phases
    config["injection_phases"] = {phase: [] for phase in phases}
    
    # Méthodes de paiement
    print("\n💳 PAIEMENT")
    payment_methods = prompt_choice(
        "Méthodes de paiement principales:",
        [
            "Carte (Visa/Mastercard)",
            "PayPal",
            "Apple Pay / Google Pay",
            "Virement bancaire",
            "Plusieurs (mixte)"
        ]
    )
    
    config["settings"] = {
        "payment_method_preference": payment_methods.lower()
    }
    
    # Sélecteurs
    print("\n🎯 SÉLECTEURS")
    print("(Optionnel: vous pouvez ajouter les sélecteurs plus tard)")
    config["selectors"] = {}
    config["execution_settings"] = {
        "phase_ready_timeout_ms": 10000,
        "phase_element_wait_ms": 1000,
        "final_phase_wait": 5000
    }
    
    # Résumé
    print("\n" + "=" * 60)
    print("📝 RÉSUMÉ")
    print("=" * 60)
    print(f"Domaine: {config['domains'][0]}")
    print(f"Plateforme: {config['platform']}")
    print(f"Pays: {config['country']}")
    print(f"Vitesse: {config['speed_profile']}")
    print(f"Phases: {', '.join(config['phases_order'])}")
    print(f"Paiement: {config['settings']['payment_method_preference']}")
    
    # Sauvegarder
    save = prompt("\nSauvegarder cette config? (o/n)", "o")
    if save.lower() == "o":
        site_name = prompt("Nom du site (sans .json)")
        if site_name:
            config_dir = BASE_DIR / "site_configs"
            config_dir.mkdir(exist_ok=True)
            
            config_path = config_dir / f"{site_name}.json"
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            
            print(f"\n✅ Config créée: {config_path}")
            return 0
    
    print("\n❌ Config non sauvegardée")
    return 1


if __name__ == "__main__":
    import sys
    sys.exit(wizard_config())
