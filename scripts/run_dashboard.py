#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lance le serveur Dashboard (addon-dashboard).
Page web sur http://127.0.0.1:8766/ et API /api/status.
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
ADDON_INIT = ROOT / "addons" / "addon-dashboard" / "__init__.py"


def _msg(key: str, default: str) -> str:
    try:
        if str(SRC) not in sys.path:
            sys.path.insert(0, str(SRC))
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:
        return default


def main():
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))
    try:
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    spec = importlib.util.spec_from_file_location("addon_dashboard", ADDON_INIT)
    if not spec or not spec.loader:
        print(_msg("dashboard_error_addon", "Erreur: addon-dashboard introuvable."), file=sys.stderr)
        return 1
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print(_msg("dashboard_url_info", "Dashboard: http://127.0.0.1:8766/  (Ctrl+C pour arreter)"))
    mod.run_dashboard_server(host="127.0.0.1", port=8766)
    return 0


if __name__ == "__main__":
    sys.exit(main())
