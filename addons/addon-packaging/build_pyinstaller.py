#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de build PyInstaller pour Camoufox Optimizer.
Génère un exécutable (dossier dist/) avec addons, site_configs et data inclus.

Usage (depuis la racine du projet) :
  python addons/addon-packaging/build_pyinstaller.py
  python addons/addon-packaging/build_pyinstaller.py --onefile

Prérequis : pip install pyinstaller
Sortie : dist/CamoufoxOptimizer/ (--onedir) ou dist/CamoufoxOptimizer.exe (--onefile).
Avec --onedir, le dossier contient l'exe + addons/, site_configs/, data/ (à placer à côté si --onefile).
"""

import subprocess
import sys
from pathlib import Path

_SCRIPT_DIR = Path(__file__).resolve().parent
# Racine du projet = parent de addons/
ROOT = _SCRIPT_DIR.parent.parent


def main() -> int:
    onefile = "--onefile" in sys.argv
    os_sep = ";" if sys.platform == "win32" else ":"
    add_data = [
        f"addons{os_sep}addons",
        f"site_configs{os_sep}site_configs",
        f"data{os_sep}data",
    ]
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        "CamoufoxOptimizer",
        "--clean",
        "--noconfirm",
        *(["--onefile"] if onefile else ["--onedir"]),
        *[f"--add-data={a}" for a in add_data],
        "--hidden-import=camoufox.sync_api",
        "--hidden-import=addons_loader",
        str(ROOT / "src" / "checkout_runner.py"),
    ]
    print("Build PyInstaller depuis:", ROOT)
    print("  onefile:", onefile)
    r = subprocess.run(args, cwd=str(ROOT))
    if r.returncode == 0:
        out = "dist/CamoufoxOptimizer.exe" if onefile else "dist/CamoufoxOptimizer/"
        print("  Sortie:", ROOT / out)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
