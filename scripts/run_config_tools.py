#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Menu pour les outils addon-diff, addon-lint, addon-test-selectors.
Lancé depuis la racine du projet (ex. via Launcher.bat).
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
import importlib.util
from pathlib import Path

from common import _msg, load_addons_once, ensure_src_in_path

ROOT = Path(__file__).resolve().parent.parent


def _load_addon(name, module_name):
    init = ROOT / "addons" / name / "__init__.py"
    spec = importlib.util.spec_from_file_location(module_name, init)
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    ensure_src_in_path()
    load_addons_once()
    print()
    print("  " + "=" * 56)
    print("  " + _msg("config_tools_title", "OUTILS CONFIG (diff / lint / validate)"))
    print("  " + "=" * 56)
    print()
    print("    [1]  " + _msg("config_tools_1", "Diff : comparer deux site_config (avant / apres)"))
    print("    [2]  " + _msg("config_tools_2", "Lint : verifier une config (selecteurs, phases, doublons)"))
    print("    [3]  " + _msg("config_tools_3", "Validate : valider les selecteurs d'une config"))
    print("    [0]  " + _msg("config_tools_back", "Retour"))
    print()
    choice = input("  " + _msg("prompt_choice", "Votre choix :") + " ").strip()
    if choice == "0":
        return 0
    if choice == "1":
        old_p = input("  " + _msg("config_tools_old_file", "Ancien fichier (ex. site_configs/norev.json) :") + " ").strip()
        new_p = input("  " + _msg("config_tools_new_file", "Nouveau fichier (ex. site_configs/norev_new.json) :") + " ").strip()
        if not old_p or not new_p:
            print("  " + _msg("config_tools_cancel", "Annule."))
            return 0
        mod = _load_addon("addon-diff", "addon_diff")
        if not mod:
            print("  " + _msg("config_tools_error_addon", "Erreur: addon introuvable."), file=sys.stderr)
            return 1
        result = mod.diff_config(old_p, new_p, output_format="text")
        print()
        print(result)
        return 0
    if choice == "2":
        path = input("  " + _msg("config_tools_file_config", "Fichier config (ex. site_configs/kofi.json) :") + " ").strip()
        if not path:
            print("  " + _msg("config_tools_cancel", "Annule."))
            return 0
        mod = _load_addon("addon-lint", "addon_lint")
        if not mod:
            print("  " + _msg("config_tools_error_addon", "Erreur: addon introuvable."), file=sys.stderr)
            return 1
        ok, messages = mod.lint_config(path)
        print()
        for m in messages:
            print("  " + m)
        print()
        return 0 if ok else 1
    if choice == "3":
        path = input("  " + _msg("config_tools_file_config", "Fichier config (ex. site_configs/kofi.json) :") + " ").strip()
        if not path:
            print("  " + _msg("config_tools_cancel", "Annule."))
            return 0
        mod = _load_addon("addon-test-selectors", "addon_test_selectors")
        if not mod:
            print("  " + _msg("config_tools_error_addon", "Erreur: addon introuvable."), file=sys.stderr)
            return 1
        result = mod.validate_config(path)
        print()
        if not result.get("ok"):
            err_label = _msg("config_tools_error_label", "ERREUR:")
            for e in result.get("errors", []):
                print(f"  {err_label} {e}")
            return 1
        for pr in result.get("phase_results", []):
            status = "OK" if pr.get("ok") else "KO"
            print(f"  {pr.get('phase', '?')}: {pr.get('steps', 0)} steps [{status}]")
        print("  " + _msg("config_tools_validation_ok", "Validation OK."))
        return 0
    print("  " + _msg("prompt_invalid_choice", "Choix invalide."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
