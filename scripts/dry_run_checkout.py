#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dry-run de checkout - Section 97
Simulation de checkout sans exécution réelle.
"""

import json
import sys
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent.parent


def simulate_step(step_name: str, selector_data: dict, phase: str):
    """Simuler l'exécution d'un step."""
    interaction = selector_data.get("interaction", "unknown")
    selector = selector_data.get("selector", "N/A")
    
    print(f"  [{phase}] {step_name}")
    print(f"    → Action: {interaction}")
    print(f"    → Sélecteur: {selector[:60]}...")
    
    # Simuler timing
    if interaction == "input":
        print(f"    → Simule: frappe humaine (50-150ms)")
    elif interaction == "click":
        print(f"    → Simule: clic avec scroll")
    elif interaction == "dropdown":
        print(f"    → Simule: sélection option")
    
    return True


def simulate_phase(phase_name: str, steps: list, selectors: dict):
    """Simuler l'exécution d'une phase."""
    print(f"\n{'='*60}")
    print(f"PHASE: {phase_name}")
    print(f"{'='*60}")
    
    success_count = 0
    for step in steps:
        if step in selectors:
            if simulate_step(step, selectors[step], phase_name):
                success_count += 1
        else:
            print(f"  ⚠️  {step}: sélecteur manquant")
    
    print(f"\n✅ Phase {phase_name}: {success_count}/{len(steps)} steps simulés")
    return success_count == len(steps)


def dry_run_checkout(config_path: str, profile_name: str = None):
    """
    Simuler un checkout complet.
    
    Args:
        config_path: Chemin vers site_config.json
        profile_name: Nom du profil (optionnel)
    """
    path = Path(config_path)
    if not path.is_absolute():
        path = BASE_DIR / config_path
    
    if not path.exists():
        print(f"❌ Config introuvable: {path}")
        return False
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        print(f"❌ JSON invalide: {e}")
        return False
    
    print("=" * 60)
    print("🔮 DRY-RUN CHECKOUT")
    print("=" * 60)
    print(f"Config: {path.stem}")
    print(f"Profil: {profile_name or 'Non spécifié'}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    
    # Domaines
    domains = config.get("domains", [])
    print(f"\n🌐 Domaines: {', '.join(domains)}")
    
    # Phases
    phases_order = config.get("phases_order", [])
    injection_phases = config.get("injection_phases", {})
    selectors = config.get("selectors", {})
    
    print(f"\n📋 Phases à exécuter: {len(phases_order)}")
    
    # Simuler chaque phase
    results = {}
    for phase in phases_order:
        steps = injection_phases.get(phase, [])
        success = simulate_phase(phase, steps, selectors)
        results[phase] = success
    
    # Résumé
    print("\n" + "=" * 60)
    print("📊 RÉSUMÉ DRY-RUN")
    print("=" * 60)
    
    total_phases = len(results)
    successful_phases = sum(1 for v in results.values() if v)
    
    for phase, success in results.items():
        status = "✅" if success else "❌"
        print(f"{status} {phase}")
    
    print(f"\nTotal: {successful_phases}/{total_phases} phases réussies")
    
    # Estimation temps
    total_steps = sum(len(injection_phases.get(p, [])) for p in phases_order)
    estimated_time = total_steps * 2  # ~2 secondes par step
    print(f"⏱️  Estimation temps réel: ~{estimated_time} secondes")
    
    # Avertissements
    print("\n⚠️  AVERTISSEMENTS:")
    
    # Vérifier sélecteurs manquants
    for phase in phases_order:
        steps = injection_phases.get(phase, [])
        for step in steps:
            if step not in selectors:
                print(f"  - Sélecteur manquant: {step} (phase {phase})")
    
    # Vérifier sélecteurs fragiles
    for step_name, selector_data in selectors.items():
        selector = selector_data.get("selector", "")
        if selector.startswith("//") or " > " in selector:
            print(f"  - Sélecteur fragile (XPath/CSS profond): {step_name}")
    
    return successful_phases == total_phases


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python dry_run_checkout.py <config> [profile]")
        print("Exemple: python dry_run_checkout.py site_configs/norev.json mon_profil")
        sys.exit(1)
    
    config_path = sys.argv[1]
    profile = sys.argv[2] if len(sys.argv) > 2 else None
    
    success = dry_run_checkout(config_path, profile)
    sys.exit(0 if success else 1)
