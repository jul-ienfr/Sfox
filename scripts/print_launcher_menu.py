#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Affiche le menu Launcher dans la locale courante (env LOCALE ou fr).
Usage : python scripts/print_launcher_menu.py
Utile pour documentation ou launcher Python. Nécessite addon-i18n (addons/addons.json).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# Charger addon-i18n
_addon_init = ROOT / "addons" / "addon-i18n" / "__init__.py"
if _addon_init.exists():
    import importlib.util
    spec = importlib.util.spec_from_file_location("addon_i18n", _addon_init)
    if spec and spec.loader:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _get = mod.get_message
    else:
        _get = lambda k, locale=None: k
else:
    _get = lambda k, locale=None: k

locale = os.environ.get("LOCALE", "fr")

def msg(key, default=None):
    return _get(key, locale) or default or key

print()
print("  " + "=" * 76)
print("  " + msg("menu_title", "CAMOUFOX - MENU PRINCIPAL").center(76))
print("  " + "=" * 76)
print()
print("  " + msg("menu_profiles", "PROFILS"))
print("  " + "-" * 76)
print("    [1]  " + msg("menu_1"))
print("    [2]  " + msg("menu_2"))
print()
print("  " + msg("menu_checkout", "CHECKOUT"))
print("  " + "-" * 76)
print("    [3]  " + msg("menu_3"))
print("    [4]  " + msg("menu_4"))
print("    [4H] " + msg("menu_4h"))
print()
print("  " + msg("menu_config", "FICHIERS / CONFIG"))
print("  " + "-" * 76)
print("    [5]  " + msg("menu_5"))
print("    [5D] " + msg("menu_5d"))
print()
print("  " + msg("menu_maintenance", "MAINTENANCE / TEST"))
print("  " + "-" * 76)
print("    [6]  " + msg("menu_6"))
print("    [7]  " + msg("menu_7"))
print("    [8]  " + msg("menu_8"))
print()
print("  " + msg("menu_tools", "OUTILS"))
print("  " + "-" * 76)
print("    [9]  " + msg("menu_9"))
print("    [10] " + msg("menu_10"))
print("    [11] " + msg("menu_11"))
print("    [12] " + msg("menu_12"))
print("    [13] " + msg("menu_13"))
print("    [14] " + msg("menu_14"))
print("    [15] " + msg("menu_15"))
print()
print("    [0]  " + msg("menu_quit", "Quitter"))
print("  " + "=" * 76)
print()
print("   " + msg("prompt_choice", "Votre choix : "), end="")
