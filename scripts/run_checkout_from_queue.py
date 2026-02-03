#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Consomme un élément de la file addon-queue et lance le checkout pour ce profil/URLs.
Lancé depuis la racine du projet (ex. via Launcher.bat).
Les add-ons sont chargés avant le run pour que les hooks (monitoring, notifications, queue) soient actifs.
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
ADDON_QUEUE_INIT = ROOT / "addons" / "addon-queue" / "__init__.py"


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        if str(SRC) not in sys.path:
            sys.path.insert(0, str(SRC))
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:
        return default


def main():
    sys.path.insert(0, str(SRC))

    # Charger les add-ons (comme checkout_runner) pour que les hooks soient enregistrés
    try:
        from addons_loader import load_addons
        load_addons()
    except ImportError:
        pass

    # Récupérer le prochain élément de la file
    spec = importlib.util.spec_from_file_location("addon_queue", ADDON_QUEUE_INIT)
    if not spec or not spec.loader:
        print(_msg("queue_error_addon", "Erreur: addon-queue introuvable."), file=sys.stderr)
        return 1
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result = mod.pop_next()
    if result is None:
        print(_msg("queue_empty", "File vide. Ajoutez des elements dans data/addon_queue.json (cle 'items')."))
        return 0
    profile_name, urls = result
    if not urls:
        print(_msg("queue_item_no_urls", "Element sans URLs, ignore."))
        return 0
    print(_msg("queue_run_info", "File -> profil: {profile}, URLs: {count}").format(profile=profile_name, count=len(urls)))
    from checkout_runner import execute_profile
    success = execute_profile(profile_name, urls)
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
