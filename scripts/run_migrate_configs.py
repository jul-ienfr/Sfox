#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Menu pour migrer les site_configs (appliquer les paramètres par défaut manquants).
Lancé depuis la racine du projet (ex. via Launcher.bat).
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
from pathlib import Path

from common import _msg, load_addons_once, ensure_src_in_path


def main():
    ensure_src_in_path()
    load_addons_once()
    from auto_to_site_config import run_migration

    print()
    print("  " + "=" * 56)
    print("  " + _msg("migrate_title", "MIGRATION DES SITE_CONFIGS (defauts manquants)"))
    print("  " + "=" * 56)
    print()
    print("    [1]  " + _msg("migrate_1", "Apercu (dry-run) : afficher ce qui serait mis a jour"))
    print("    [2]  " + _msg("migrate_2", "Migrer vraiment : ecrire les fichiers"))
    print("    [0]  " + _msg("migrate_back", "Retour"))
    print()
    choice = input("  " + _msg("prompt_choice", "Votre choix :") + " ").strip()
    if choice == "0":
        return 0
    if choice == "1":
        return run_migration(dry_run=True)
    if choice == "2":
        return run_migration(dry_run=False)
    print("  " + _msg("prompt_invalid_choice", "Choix invalide."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
