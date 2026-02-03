#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI pour addon-diff : compare deux fichiers site_config (avant/après regen).
Usage: python scripts/diff_config.py <ancien.json> <nouveau.json> [--json]
Depuis la racine du projet.
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_INIT = ROOT / "addons" / "addon-diff" / "__init__.py"


def main():
    argv = [a for a in sys.argv[1:] if a != "--json"]
    as_json = "--json" in sys.argv
    if len(argv) < 2:
        print("Usage: python scripts/diff_config.py <ancien.json> <nouveau.json> [--json]", file=sys.stderr)
        sys.exit(2)
    old_path, new_path = argv[0], argv[1]
    spec = importlib.util.spec_from_file_location("addon_diff", ADDON_INIT)
    if not spec or not spec.loader:
        print("Erreur: addon-diff introuvable", file=sys.stderr)
        sys.exit(1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.diff_config(old_path, new_path, output_format="json" if as_json else "text")
    if isinstance(result, dict) and "error" in result:
        print(result["error"], file=sys.stderr)
        sys.exit(1)
    if as_json:
        import json
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(result)
    sys.exit(0)


if __name__ == "__main__":
    main()
