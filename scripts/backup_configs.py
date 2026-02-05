#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sauvegarde (backup) des dossiers site_configs, data et/ou profiles (section 41).
À lancer depuis la racine du projet : python scripts/backup_configs.py [--data] [--profiles] [--out DIR]

Par défaut : copie site_configs/ vers backups/site_configs_YYYY-MM-DD_HH-MM-SS/
Avec --data : copie aussi data/ vers backups/data_YYYY-MM-DD_HH-MM-SS/
Avec --profiles : copie aussi profiles/ vers backups/profiles_YYYY-MM-DD_HH-MM-SS/
Avec --out DIR : écrit les backups dans DIR au lieu de backups/
"""
import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKUPS_DEFAULT = ROOT / "backups"


def backup_dir(src: Path, dest_parent: Path, label: str) -> bool:
    """Copie récursivement src vers dest_parent/label. Retourne True si OK."""
    if not src.is_dir():
        print(f"[WARN] {src} n'existe pas ou n'est pas un dossier, ignoré.", file=sys.stderr)
        return False
    dest = dest_parent / label
    try:
        shutil.copytree(src, dest, dirs_exist_ok=False)
        print(f"[OK] {src.name}/ -> {dest}")
        return True
    except Exception as e:
        print(f"[ERR] {e}", file=sys.stderr)
        return False


def main():
    ap = argparse.ArgumentParser(description="Backup site_configs (et optionnellement data, profiles)")
    ap.add_argument("--data", action="store_true", help="Inclure le dossier data/")
    ap.add_argument("--profiles", action="store_true", help="Inclure le dossier profiles/")
    ap.add_argument("--out", type=str, default=str(BACKUPS_DEFAULT), help="Dossier de destination (défaut: backups/)")
    args = ap.parse_args()

    now = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    dest_parent = Path(args.out)
    dest_parent.mkdir(parents=True, exist_ok=True)
    stamp_dir = dest_parent / now
    stamp_dir.mkdir(parents=True, exist_ok=True)

    ok = True
    ok &= backup_dir(ROOT / "site_configs", stamp_dir, "site_configs")
    if args.data:
        ok &= backup_dir(ROOT / "data", stamp_dir, "data")
    if args.profiles:
        ok &= backup_dir(ROOT / "profiles", stamp_dir, "profiles")

    print(f"\nSauvegarde dans {stamp_dir}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
