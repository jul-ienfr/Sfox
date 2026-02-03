#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lance le serveur API addon-api (health + status).
GET http://127.0.0.1:8765/health et GET http://127.0.0.1:8765/status
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
ADDON_INIT = ROOT / "addons" / "addon-api" / "__init__.py"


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
    spec = importlib.util.spec_from_file_location("addon_api", ADDON_INIT)
    if not spec or not spec.loader:
        print(_msg("api_error_addon", "Erreur: addon-api introuvable."), file=sys.stderr)
        return 1
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.run_api_server(host="127.0.0.1", port=8765)
    print(_msg("api_url_info", "API: http://127.0.0.1:8765/health et /status (thread daemon, Ctrl+C pour quitter)"))
    try:
        import time
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        if hasattr(mod, "stop_api_server") and callable(mod.stop_api_server):
            mod.stop_api_server()
    return 0


if __name__ == "__main__":
    sys.exit(main())
