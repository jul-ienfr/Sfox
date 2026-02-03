#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI pour addon-lint : vérifie un site_config (sélecteurs, phases, doublons).
Usage: python scripts/lint_config.py <site_config.json>
Depuis la racine du projet.
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_INIT = ROOT / "addons" / "addon-lint" / "__init__.py"


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/lint_config.py <site_config.json>", file=sys.stderr)
        sys.exit(2)
    config_path = sys.argv[1]
    spec = importlib.util.spec_from_file_location("addon_lint", ADDON_INIT)
    if not spec or not spec.loader:
        print("Erreur: addon-lint introuvable", file=sys.stderr)
        sys.exit(1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    ok, messages = mod.lint_config(config_path)
    for m in messages:
        print(m)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
