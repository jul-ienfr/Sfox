#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de génération de documentation automatique - Section 77
Génère documentation markdown depuis les configs.
"""

import json
from pathlib import Path
from typing import Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent


def generate_config_doc(config_path: str, output_path: str = None) -> str:
    """
    Génère documentation markdown depuis un site_config.
    
    Args:
        config_path: Chemin vers site_config.json
        output_path: Chemin sortie (optionnel)
    
    Returns:
        Documentation markdown
    """
    path = Path(config_path)
    if not path.is_absolute():
        path = BASE_DIR / config_path
    
    if not path.exists():
        return f"# Erreur\n\nConfig introuvable: {config_path}"
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        return f"# Erreur\n\nJSON invalide: {e}"
    
    # Générer documentation
    doc = []
    site_name = path.stem
    
    # En-tête
    doc.append(f"# Configuration {site_name}")
    doc.append(f"\n**Version**: {config.get('config_version', 'Non spécifiée')}")
    doc.append(f"**Speed Profile**: {config.get('speed_profile', 'Non spécifié')}\n")
    
    # Domaines
    domains = config.get("domains", [])
    doc.append(f"## Domaines ({len(domains)})")
    for domain in domains:
        doc.append(f"- {domain}")
    
    # Phases
    phases_order = config.get("phases_order", [])
    injection_phases = config.get("injection_phases", {})
    doc.append(f"\n## Phases ({len(phases_order)})")
    
    for phase in phases_order:
        steps = injection_phases.get(phase, [])
        doc.append(f"\n### {phase} ({len(steps)} steps)")
        for step in steps:
            doc.append(f"- `{step}`")
    
    # Sélecteurs
    selectors = config.get("selectors", {})
    doc.append(f"\n## Sélecteurs ({len(selectors)})")
    
    for step_name, selector_data in list(selectors.items())[:10]:  # Limiter à 10
        interaction = selector_data.get("interaction", "N/A")
        selector = selector_data.get("selector", "N/A")
        doc.append(f"\n### {step_name}")
        doc.append(f"- **Interaction**: `{interaction}`")
        doc.append(f"- **Sélecteur**: `{selector}`")
        
        # Alternatives
        alts = selector_data.get("selector_alt", [])
        if alts:
            doc.append(f"- **Alternatives**: {len(alts)}")
    
    if len(selectors) > 10:
        doc.append(f"\n*... et {len(selectors) - 10} autres sélecteurs*")
    
    # Méthodes de paiement
    payment_methods = config.get("payment_methods", {})
    if payment_methods:
        doc.append(f"\n## Méthodes de Paiement ({len(payment_methods)})")
        for pm_name, pm_data in payment_methods.items():
            pm_type = pm_data.get("type", "N/A")
            doc.append(f"- **{pm_name}**: {pm_type}")
    
    # Paramètres d'exécution
    execution_settings = config.get("execution_settings", {})
    if execution_settings:
        doc.append("\n## Paramètres d'Exécution")
        for key, value in execution_settings.items():
            doc.append(f"- **{key}**: `{value}`")
    
    # Statistiques
    doc.append("\n## Statistiques")
    doc.append(f"- **Total steps**: {sum(len(steps) for steps in injection_phases.values())}")
    doc.append(f"- **Total sélecteurs**: {len(selectors)}")
    doc.append(f"- **Phases**: {len(phases_order)}")
    
    markdown = "\n".join(doc)
    
    # Sauvegarder si path spécifié
    if output_path:
        out_path = Path(output_path)
        if not out_path.is_absolute():
            out_path = BASE_DIR / output_path
        
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(markdown)
        print(f"✅ Documentation générée: {out_path}")
    
    return markdown


def generate_all_docs(output_dir: str = "docs/configs"):
    """Générer docs pour tous les site_configs."""
    site_configs_dir = BASE_DIR / "site_configs"
    if not site_configs_dir.exists():
        print("❌ Répertoire site_configs/ manquant")
        return 1
    
    output_path = Path(output_dir)
    if not output_path.is_absolute():
        output_path = BASE_DIR / output_dir
    
    output_path.mkdir(parents=True, exist_ok=True)
    
    generated = 0
    for config_file in site_configs_dir.glob("*.json"):
        output_file = output_path / f"{config_file.stem}.md"
        generate_config_doc(str(config_file), str(output_file))
        generated += 1
    
    print(f"\n✅ {generated} documentations générées dans {output_path}")
    return 0


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
        output = sys.argv[2] if len(sys.argv) > 2 else None
        doc = generate_config_doc(config_path, output)
        if not output:
            print(doc)
    else:
        sys.exit(generate_all_docs())
