#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI pour addon-diff merge_config : fusionne deux fichiers site_config (base + override).
Usage: python scripts/merge_config.py <base.json> <override.json> [--out result.json]
Depuis la racine du projet. Sans --out, affiche le JSON fusionné sur stdout.
"""
import json
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_INIT = ROOT / "addons" / "addon-diff" / "__init__.py"


def main():
    args = sys.argv[1:]
    out_path = None
    filtered = []
    i = 0
    while i < len(args):
        if args[i] == "--out" and i + 1 < len(args):
            out_path = args[i + 1]
            i += 2
            continue
        filtered.append(args[i])
        i += 1
    if len(filtered) < 2:
        print("Usage: python scripts/merge_config.py <base.json> <override.json> [--out result.json]", file=sys.stderr)
        sys.exit(2)
    base_path, override_path = filtered[0], filtered[1]
    spec = importlib.util.spec_from_file_location("addon_diff", ADDON_INIT)
    if not spec or not spec.loader:
        print("Erreur: addon-diff introuvable", file=sys.stderr)
        sys.exit(1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.merge_config(base_path, override_path)
    if isinstance(result, str):
        print(result, file=sys.stderr)
        sys.exit(1)
    out = json.dumps(result, indent=2, ensure_ascii=False)
    if out_path:
        Path(out_path).write_text(out, encoding="utf-8")
    else:
        print(out)
    sys.exit(0)


if __name__ == "__main__":
    main()
