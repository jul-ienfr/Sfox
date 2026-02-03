#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI pour addon-test-selectors : valide un site_config (sélecteurs présents, phases).
Usage: python scripts/validate_selectors.py <site_config.json> [--json]
       python scripts/validate_selectors.py <site_config.json> --live [URL] [--no-headless]
--live : ouvre un navigateur et vérifie les sélecteurs sur la page (URL = premier domaine si omis).
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_INIT = ROOT / "addons" / "addon-test-selectors" / "__init__.py"


def main():
    argv = [a for a in sys.argv[1:] if a not in ("--json", "--live", "--no-headless")]
    as_json = "--json" in sys.argv
    live = "--live" in sys.argv
    headless = "--no-headless" not in sys.argv
    url = argv[1] if live and len(argv) > 1 else None
    if live and url and url.startswith("--"):
        url = None
    config_path = argv[0] if argv else ""
    if not config_path:
        print("Usage: python scripts/validate_selectors.py <site_config.json> [--json] [--live [URL]] [--no-headless]", file=sys.stderr)
        sys.exit(2)
    spec = importlib.util.spec_from_file_location("addon_test_selectors", ADDON_INIT)
    if not spec or not spec.loader:
        print("Erreur: addon-test-selectors introuvable", file=sys.stderr)
        sys.exit(1)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if live:
        result = mod.validate_config_live(config_path, url=url, headless=headless)
    else:
        result = mod.validate_config(config_path)
    if as_json:
        import json
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        if not result.get("ok"):
            for e in result.get("errors", []):
                print(f"ERREUR: {e}", file=sys.stderr)
            sys.exit(1)
        if result.get("live"):
            print(f"URL: {result.get('live_url', '?')}")
        for pr in result.get("phase_results", []):
            status = "OK" if pr.get("ok") else "KO"
            print(f"  {pr.get('phase', '?')}: {pr.get('steps', 0)} steps [{status}]")
            for sr in pr.get("step_results", []):
                f = "✓" if sr.get("found") else "✗"
                print(f"    {f} {sr.get('step', '?')}: {sr.get('selector', '')[:60]}...")
        print("Validation OK.")
    sys.exit(0 if result.get("ok") else 1)


if __name__ == "__main__":
    main()
