#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de migration automatique des exceptions génériques vers exceptions personnalisées.
Génère un diff des modifications à appliquer.
"""

import sys
import re
from pathlib import Path

# Fix encodage console Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


# Mapping des patterns d'exceptions vers les nouvelles exceptions personnalisées
EXCEPTION_MIGRATION_RULES = {
    # Playwright timeout patterns
    r"wait_for.*timeout.*Exception": "from core.exceptions import TimeoutError as CheckoutTimeoutError",
    
    # Element not found patterns  
    r"selector.*not found.*Exception": "from core.exceptions import SelectorNotFound",
    
    # Iframe patterns
    r"iframe.*Exception": "from core.exceptions import IframeNotFoundError",
    
    # Dropdown patterns
    r"dropdown.*Exception": "from core.exceptions import DropdownError",
    
    # Network patterns
    r"page.*load.*Exception": "from core.exceptions import PageLoadError",
    r"navigation.*Exception": "from core.exceptions import NavigationError",
}


def analyze_exceptions_in_file(file_path: Path) -> dict:
    """Analyse un fichier pour trouver les except Exception à migrer."""
    
    content = file_path.read_text(encoding='utf-8')
    lines = content.split('\n')
    
    findings = {
        "total_except_exception": 0,
        "conservative_ok": 0,  # À garder tel quel (fallback gracieux)
        "should_migrate": [],   # À migrer
        "line_numbers": []
    }
    
    for i, line in enumerate(lines, 1):
        if 'except Exception' in line or 'except Exception:' in line:
            findings["total_except_exception"] += 1
            findings["line_numbers"].append(i)
            
            # Analyser le contexte pour décider si migration nécessaire
            context_start = max(0, i - 3)
            context_end = min(len(lines), i + 2)
            context = lines[context_start:context_end]
            
            context_str = '\n'.join(context)
            
            # Patterns qui indiquent un except Exception acceptable
            conservative_patterns = [
                r'load.*json.*Exception',     # Fallback sur fichier manquant OK
                r'get_i18n.*Exception',       # Fallback traduction OK
                r'load_addons.*Exception',    # Fallback addons OK
                r'# Fallback',                # Commentaire explicite
                r'# fallback',                # Commentaire explicte
                r'# optional',                # Code optionnel
            ]
            
            is_conservative = any(re.search(p, context_str, re.IGNORECASE) for p in conservative_patterns)
            
            if is_conservative:
                findings["conservative_ok"] += 1
            else:
                findings["should_migrate"].append({
                    "line": i,
                    "context": context,
                    "suggestion": _suggest_migration(context)
                })
    
    return findings


def _suggest_migration(context: list) -> str:
    """Suggère une migration basée sur le contexte."""
    context_str = '\n'.join(context)
    
    suggestions = {
        "wait_for": "Utiliser TimeoutError avec le sélecteur concerné",
        "selector": "Utiliser SelectorNotFound ou ElementNotVisible",
        "iframe": "Utiliser IframeNotFoundError",
        "dropdown": "Utiliser DropdownError",
        "network": "Utiliser NetworkError ou PageLoadError",
        "captcha": "Utiliser CaptchaError",
    }
    
    for keyword, suggestion in suggestions.items():
        if keyword in context_str.lower():
            return suggestion
    
    return "Analyser le contexte pour choisir l'exception appropriée"


def generate_migration_report(source_dir: Path) -> str:
    """Génère un rapport de migration pour tous les fichiers."""
    
    py_files = list(source_dir.glob("*.py"))
    
    report = ["# RAPPORT DE MIGRATION DES EXCEPTIONS\n"]
    report.append(f"**Date:** 6 février 2026\n")
    report.append(f"**Fichiers analysés:** {len(py_files)}\n")
    report.append("---\n\n")
    
    total_except = 0
    total_conservative = 0
    total_should_migrate = 0
    
    for py_file in sorted(py_files):
        if py_file.name == "migrate_exceptions.py":
            continue
            
        findings = analyze_exceptions_in_file(py_file)
        
        if findings["total_except_exception"] > 0:
            total_except += findings["total_except_exception"]
            total_conservative += findings["conservative_ok"]
            total_should_migrate += len(findings["should_migrate"])
            
            report.append(f"## {py_file.name}\n")
            report.append(f"- Total `except Exception`: {findings['total_except_exception']}\n")
            report.append(f"- Conservé (fallback OK): {findings['conservative_ok']}\n")
            report.append(f"- À migrer: {len(findings['should_migrate'])}\n\n")
            
            if findings["should_migrate"]:
                report.append("### Occurrences à migrer:\n")
                for item in findings["should_migrate"][:10]:  # Max 10 par fichier
                    report.append(f"- **Ligne {item['line']}:** {item['suggestion']}\n")
                if len(findings["should_migrate"]) > 10:
                    report.append(f"- ... et {len(findings['should_migrate']) - 10} autres\n")
                report.append("\n")
    
    # Résumé global
    report.append("---\n")
    report.append("## RÉSUMÉ GLOBAL\n")
    report.append(f"- Total `except Exception`: {total_except}\n")
    report.append(f"- Conservés (OK): {total_conservative}\n")
    report.append(f"- À migrer: {total_should_migrate}\n\n")
    
    # Recommandation
    report.append("## RECOMMANDATION\n")
    if total_should_migrate > 50:
        report.append("⚠️ **Nombre élevé de migrations.** Procéder par phases:\n")
        report.append("1. Priorité 1: injection_engine.py (logique critique)\n")
        report.append("2. Priorité 2: checkout_runner.py (user-facing)\n")
        report.append("3. Priorité 3: Autres fichiers (fallback gracieux)\n")
    else:
        report.append("✅ **Migration gérable.** Procéder fichier par fichier.\n")
    
    return "\n".join(report)


def generate_migration_patch(file_path: Path, line_number: int, new_exception: str) -> str:
    """Génère un patch pour une ligne spécifique."""
    content = file_path.read_text(encoding='utf-8')
    lines = content.split('\n')
    
    if line_number <= len(lines):
        original = lines[line_number - 1]
        # Remplacer except Exception: par l'exception spécifique
        modified = re.sub(r'except\s+Exception\s*:', f'except {new_exception}:', original)
        
        return f"Ligne {line_number}:\n- {original}\n+ {modified}"
    
    return ""


def main():
    """Point d'entrée principal."""
    BASE_DIR = Path(__file__).parent.parent.parent
    SRC_DIR = BASE_DIR / "src"
    AUDIT_DIR = BASE_DIR / "audit_reports"
    AUDIT_DIR.mkdir(exist_ok=True)
    
    print("=" * 80)
    print("ANALYSE DES EXCEPTIONS À MIGRER")
    print("=" * 80)
    
    report = generate_migration_report(SRC_DIR)
    
    # Afficher le résumé
    print("\n" + report)
    
    # Sauvegarder le rapport
    timestamp = __import__('datetime').datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = AUDIT_DIR / f"exception_migration_report_{timestamp}.md"
    report_file.write_text(report, encoding='utf-8')
    
    print(f"\nRapport sauvegardé: {report_file}")
    
    # Stats
    py_files = list(SRC_DIR.glob("*.py"))
    total_except = 0
    for py_file in py_files:
        if py_file.name != "migrate_exceptions.py":
            findings = analyze_exceptions_in_file(py_file)
            total_except += findings["total_except_exception"]
    
    print(f"\nTotal occurrences 'except Exception': {total_except}")
    print("=" * 80)


if __name__ == "__main__":
    main()
