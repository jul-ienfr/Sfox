#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Audit complet du core - Analyse optimisée avec LLM.
Divise l'analyse en plusieurs requêtes optimisées pour économiser les tokens.
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# Fix encodage console Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Chemins
BASE_DIR = Path(__file__).parent.parent.parent
SRC_DIR = BASE_DIR / "src"
AUDIT_DIR = BASE_DIR / "audit_reports"
AUDIT_DIR.mkdir(exist_ok=True)

# Groupes de fichiers par criticité et interdépendances
AUDIT_GROUPS = {
    "core_infrastructure": {
        "description": "Infrastructure core - config, addons, utilitaires",
        "files": ["core.py", "config_loader.py", "addons_loader.py"],
        "focus": ["cache", "imports", "globals", "memory_leaks"]
    },
    "checkout_engine": {
        "description": "Moteur de checkout - phases, injection",
        "files": ["checkout_runner.py", "checkout_phases.py", "injection_engine.py"],
        "focus": ["performance", "error_handling", "timeouts", "race_conditions"]
    },
    "browser_interaction": {
        "description": "Interaction navigateur - fingerprint, human behavior",
        "files": ["fingerprint.py", "human_typing.py", "hybrid_checkout.py"],
        "focus": ["stealth", "timing", "anti_detection"]
    },
    "data_management": {
        "description": "Gestion des données - profils, site recorder",
        "files": ["profile_manager.py", "site_recorder.py", "site_health.py"],
        "focus": ["i/o", "persistence", "validation"]
    }
}


def read_files_content(filenames: list) -> dict:
    """Lit le contenu des fichiers spécifiés."""
    content = {}
    total_lines = 0
    for filename in filenames:
        file_path = SRC_DIR / filename
        if file_path.exists():
            text = file_path.read_text(encoding='utf-8')
            content[filename] = text
            total_lines += len(text.split('\n'))
    return content, total_lines


def generate_group_prompt(group_name: str, group_info: dict, files_content: dict) -> str:
    """Génère un prompt d'audit pour un groupe de fichiers."""
    
    focus_areas = "\n".join(f"  - {f}" for f in group_info["focus"])
    
    prompt = f"""# AUDIT CORE - {group_name.upper().replace('_', ' ')}

## Groupe: {group_info["description"]}
## Focus: {focus_areas}
## Fichiers: {len(files_content)}

## FORMAT DE RÉPONSE (JSON uniquement)

```json
{{
  "performance": {{
    "findings": [
      {{
        "severity": "critical|high|medium|low",
        "file": "nom_fichier.py",
        "line": 123,
        "function": "nom_fonction",
        "issue": "description courte",
        "impact": "impact mesurable",
        "fix": "solution concrète",
        "code_before": "code actuel",
        "code_after": "code corrigé"
      }}
    ],
    "summary": "résumé des gains"
  }},
  "reliability": {{
    "findings": [...],
    "summary": "..."
  }},
  "resources": {{
    "findings": [...],
    "summary": "..."
  }},
  "bugs": {{
    "findings": [...],
    "summary": "..."
  }},
  "quick_wins": [
    {{"fix": "description", "impact": "X%", "effort": "X minutes"}}
  ],
  "metrics": {{
    "total_findings": 0,
    "critical": 0,
    "high": 0,
    "medium": 0,
    "low": 0
  }}
}}
```

## CRITÈRES SPÉCIFIQUES

"""

    # Ajouter critères spécifiques au groupe
    if "performance" in group_name or "engine" in group_name:
        prompt += """
### Performance & Optimisation
- Cache inefficient ou absent
- Regex non pré-compilées
- Imports dans les fonctions
- String concatenation avec + dans loops
- Lookups O(n) sur listes/tuples au lieu de O(1) sur sets/dicts
- Calculs redondants
- time.sleep() inutile ou mal paramétré
"""
    elif "checkout" in group_name:
        prompt += """
### Fiabilité & Robustesse
- Try/except trop larges (bare except, Exception)
- Timeouts manquants ou trop longs
- Gestion d'erreur incomplète
- Edge cases non gérés (None, empty, invalid)
- Race conditions potentielles
- Resource leaks (fichiers, connections, pages)
"""
    elif "browser" in group_name or "stealth" in group_info.get("description", ""):
        prompt += """
### Stealth & Anti-Détection
- Patterns détectables (timing constant, mouse movement linéaire)
- Headers fingerprinting
- User-agent inconsistencies
- Canvas fingerprint leaks
- Timing patterns non-humains
"""
    elif "data" in group_name or "management" in group_name:
        prompt += """
### Gestion de Données & I/O
- Fichiers ouverts sans context manager
- Validation d'input manquante
- Path traversal vulnerabilities
- Data corruption possible
- Atomicité des opérations
"""

    # Ajouter le contenu des fichiers
    for filename, content in files_content.items():
        lines = len(content.split('\n'))
        prompt += f"\n### {filename} ({lines} lignes)\n```python\n{content}\n```\n"

    prompt += """

## INSTRUCTIONS IMPORTANTES

1. JSON SEULEMENT - Pas de texte avant/après
2. Priorité: Impact élevé + Effort faible (Quick Wins)
3. Chaque finding doit avoir une solution concrète
4. Estimez l'impact en % ou métrique (secondes, MB, etc.)
5. Vérifiez les imports circulaires et dépendances

Analysez maintenant.
"""
    return prompt


def save_group_prompt(group_name: str, prompt: str, timestamp: str) -> Path:
    """Sauvegarde le prompt d'un groupe."""
    filename = AUDIT_DIR / f"prompt_{group_name}_{timestamp}.txt"
    filename.write_text(prompt, encoding='utf-8')
    return filename


def generate_master_report() -> str:
    """Génère un rapport maître qui synthétisera les résultats."""
    return """# RAPPORT DE SYNTHÈSE - AUDIT DU CORE

## Instructions pour la synthèse

Une fois les audits par groupe terminés, générer un rapport consolidé avec:

1. Top 10 Quick Wins (impact élevé, effort faible)
2. Analyse comparative entre groupes
3. Recommandations d'architecture
4. Roadmap de priorisation
5. Métriques globales d'amélioration

## Template de sortie

```json
{{
  "executive_summary": {{
    "total_findings": 0,
    "critical_issues": 0,
    "estimated_speed_gain": "0%",
    "estimated_memory_reduction": "0%",
    "quick_wins_count": 0
  }},
  "top_10_quick_wins": [...],
  "roadmap": [
    {{"phase": "Phase 1 - Quick Wins", "duration": "1-2 jours", "tasks": [...]}}
  ],
  "architectural_recommendations": [...],
  "next_steps": [...]
}}
```
"""


def main():
    """Point d'entrée principal."""
    print("=" * 80)
    print("AUDIT COMPLET DU CORE - ANALYSE PAR GROUPES OPTIMISÉE")
    print("=" * 80)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    all_prompts = []
    total_files = 0
    total_lines = 0
    
    print("\n[1/5] Analyse des fichiers par groupes...")
    for group_name, group_info in AUDIT_GROUPS.items():
        print(f"\n  Groupe: {group_name}")
        print(f"    Description: {group_info['description']}")
        print(f"    Fichiers: {', '.join(group_info['files'])}")
    
    print("\n[2/5] Génération des prompts d'audit par groupe...")
    
    for group_name, group_info in AUDIT_GROUPS.items():
        files_content, lines = read_files_content(group_info["files"])
        total_files += len(files_content)
        total_lines += lines
        
        if files_content:
            prompt = generate_group_prompt(group_name, group_info, files_content)
            prompt_file = save_group_prompt(group_name, prompt, timestamp)
            all_prompts.append({
                "group": group_name,
                "file": prompt_file,
                "size_kb": len(prompt) // 1024,
                "tokens": len(prompt) // 4,
                "files": list(files_content.keys())
            })
            print(f"  [{group_name}] {len(files_content)} fichiers, {lines:,} lignes")
            print(f"    → {len(prompt):,} chars (~{len(prompt)//4:,} tokens)")
    
    print(f"\n[3/5] Statistiques globales:")
    print(f"  • Total fichiers analysés: {total_files}")
    print(f"  • Total lignes de code: {total_lines:,}")
    print(f"  • Nombre de groupes: {len(AUDIT_GROUPS)}")
    print(f"  • Prompts générés: {len(all_prompts)}")
    
    total_tokens = sum(p["tokens"] for p in all_prompts)
    total_size = sum(p["size_kb"] for p in all_prompts)
    print(f"  • Taille totale: {total_size} KB")
    print(f"  • Tokens estimés: ~{total_tokens:,}")
    
    print(f"\n[4/5] Prompts sauvegardés dans: {AUDIT_DIR}")
    for prompt_info in all_prompts:
        print(f"  • {prompt_info['file'].name}")
    
    # Créer le fichier de rapport maître
    master_report = AUDIT_DIR / f"master_report_{timestamp}.md"
    master_report.write_text(generate_master_report(), encoding='utf-8')
    print(f"\n  → Template rapport maître: {master_report.name}")
    
    print("\n[5/5] Prochaines étapes:")
    print("  1. Chaque prompt peut être analysé indépendamment par Claude")
    print("  2. Les résultats JSON seront sauvegardés dans audit_reports/")
    print("  3. Un script de synthèse générera le rapport final")
    
    print("\n" + "=" * 80)
    print("AUDIT PRÊT - " + str(len(all_prompts)) + " REQUÊTES AU LIEU DE 1 GROSSE")
    print("Économie d'API: Chaque requête est focalisée + cacheable")
    print("=" * 80)
    
    # Sauvegarder les métadonnées
    metadata = {
        "timestamp": timestamp,
        "total_files": total_files,
        "total_lines": total_lines,
        "groups": AUDIT_GROUPS,
        "prompts": [{k: v for k, v in p.items() if k != "file"} for p in all_prompts]
    }
    metadata_file = AUDIT_DIR / f"metadata_{timestamp}.json"
    metadata_file.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')
    
    return all_prompts


if __name__ == "__main__":
    prompts = main()
