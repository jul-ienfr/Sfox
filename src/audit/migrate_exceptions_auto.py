#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de migration automatique - Applique les corrections dans les fichiers.
Phase 1: Ajouter l'import + garder les except Exception pour test.
Phase 2: Migrer progressivement les except Exception critiques.
"""

import sys
from pathlib import Path
import fileinput

# Fix encodage console Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


def add_exception_imports_to_file(file_path: Path, dry_run: bool = True) -> bool:
    """
    Ajoute l'import des exceptions personnalisées au début du fichier.
    
    Args:
        file_path: Chemin du fichier
        dry_run: Si True, affiche les modifications sans les appliquer
        
    Returns:
        True si des modifications ont été faites
    """
    content = file_path.read_text(encoding='utf-8')
    lines = content.split('\n')
    
    # Vérifier si l'import existe déjà
    has_core_exceptions = any('from core.exceptions import' in line or 'from core import' in line for line in lines[:50])
    
    if has_core_exceptions:
        print(f"  [SKIP] {file_path.name} - import déjà présent")
        return False
    
    # Trouver la position d'insertion (après les autres imports)
    insert_pos = 0
    for i, line in enumerate(lines):
        if line.startswith('import ') or line.startswith('from '):
            insert_pos = i + 1
        elif line.strip() and not line.startswith('#') and insert_pos > 0:
            break
    
    # Générer l'import
    import_line = "from core.exceptions import (\n    CheckoutError, SelectorNotFound, ElementNotVisible, TimeoutError as CheckoutTimeoutError,\n    IframeNotFoundError, DropdownError\n)"
    
    if dry_run:
        print(f"  [DRY-RUN] {file_path.name} - ajouterait import à la ligne {insert_pos}")
        return True
    else:
        lines.insert(insert_pos, import_line)
        file_path.write_text('\n'.join(lines), encoding='utf-8')
        print(f"  [OK] {file_path.name} - import ajouté")
        return True


def apply_phase1_migration(source_dir: Path, dry_run: bool = True) -> dict:
    """
    Phase 1: Ajoute les imports des exceptions personnalisées.
    Ne touche PAS encore aux except Exception.
    
    Args:
        source_dir: Dossier source
        dry_run: Si True, n'applique pas les modifications
        
    Returns:
        Dictionnaire avec les statistiques
    """
    print("=" * 80)
    print("PHASE 1 - AJOUT DES IMPORTS")
    print("=" * 80)
    
    if dry_run:
        print("[MODE DRY-RUN] Affichage des modifications sans les appliquer\n")
    else:
        print("[MODE APPLICATION] Les fichiers seront modifiés\n")
    
    # Fichiers prioritaires
    priority_files = [
        "injection_engine.py",
        "checkout_runner.py",
        "site_recorder.py",
        "hybrid_checkout.py",
        "dropdown_helper.py",
    ]
    
    stats = {
        "total": 0,
        "modified": 0,
        "skipped": 0
    }
    
    for filename in priority_files:
        file_path = source_dir / filename
        if file_path.exists():
            stats["total"] += 1
            modified = add_exception_imports_to_file(file_path, dry_run)
            if modified:
                stats["modified"] += 1
            else:
                stats["skipped"] += 1
    
    print(f"\n" + "=" * 80)
    print(f"Fichiers analysés: {stats['total']}")
    print(f"Imports ajoutés: {stats['modified']}")
    print(f"Déjà présents: {stats['skipped']}")
    print("=" * 80)
    
    return stats


def main():
    """Point d'entrée principal."""
    BASE_DIR = Path(__file__).parent.parent.parent
    SRC_DIR = BASE_DIR / "src"
    
    import sys
    dry_run = "--apply" not in sys.argv
    
    if dry_run:
        print("\n⚠️  MODE DRY-RUN - Les fichiers ne seront PAS modifiés")
        print("    Pour appliquer: python migrate_exceptions_auto.py --apply\n")
    else:
        print("\n✅ MODE APPLICATION - Les fichiers seront modifiés!\n")
    
    # Phase 1: Ajouter les imports
    apply_phase1_migration(SRC_DIR, dry_run)
    
    if dry_run:
        print("\n💡 Pour appliquer les modifications:")
        print("   python src/audit/migrate_exceptions_auto.py --apply")
    else:
        print("\n✅ Phase 1 terminée!")
        print("   Prochaine étape: Migration progressive des except Exception")
        print("   (À faire manuellement pour garantir le bon fonctionnement)")


if __name__ == "__main__":
    main()
