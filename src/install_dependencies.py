#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Détection des dépendances manquantes ou défaillantes, installation ou réparation.
- Manquant → pip install --user
- Import en erreur (DLL, module corrompu, etc.) → pip install --user --force-reinstall
- Option --repair : réinstalle toutes les dépendances (utile si tout bug).
Utilise --user pour éviter les erreurs d'accès (WinError 5) sans droits admin.
"""

import os
import subprocess
import sys
from pathlib import Path


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        src = Path(__file__).resolve().parent
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:
        return default


# (nom pour import, nom pour pip) — obligatoires pour le projet
PIP_PACKAGES = [
    ("camoufox", "camoufox"),
    ("playwright", "playwright"),
    ("speech_recognition", "SpeechRecognition"),
    ("pydub", "pydub"),
    ("pytesseract", "pytesseract"),
    ("PIL", "Pillow"),
    ("requests", "requests"),
    ("flask", "flask"),
]



def _check_import(import_name: str):
    """
    Retourne: "ok" | "missing" | "broken".
    missing = ImportError/ModuleNotFoundError.
    broken = autre exception (DLL, attribut, module corrompu).
    """
    try:
        __import__(import_name)
        return "ok"
    except (ImportError, ModuleNotFoundError):
        return "missing"
    except Exception:
        return "broken"


def _playwright_firefox_installed() -> bool:
    local = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or ""
    if not local:
        return False
    ms_playwright = os.path.join(local, "ms-playwright")
    if not os.path.isdir(ms_playwright):
        return False
    try:
        for name in os.listdir(ms_playwright):
            if name.startswith("firefox-"):
                return True
    except OSError:
        pass
    return False


def main() -> int:
    try:
        src = Path(__file__).resolve().parent
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    repair_all = "--repair" in sys.argv or "-r" in sys.argv

    print()
    print("   " + _msg("install_check", "Verification des dependances Python..."))
    if repair_all:
        print("   " + _msg("install_repair_mode", "Mode REPARATION : reinstallation de toutes les dependances."))
    print()

    to_install = []   # manquant
    to_reinstall = [] # cassé (import lève autre chose qu'ImportError)

    for import_name, pip_name in PIP_PACKAGES:
        if repair_all:
            to_reinstall.append(pip_name)
            continue
        status = _check_import(import_name)
        if status == "ok":
            continue
        if status == "missing":
            to_install.append(pip_name)
        else:
            to_reinstall.append(pip_name)

    # Réinstallation (cassé ou --repair)
    if to_reinstall:
        lst = ", ".join(to_reinstall)
        print("   " + _msg("install_reinstall_list", "Reinstallation (dependance cassee ou mode --repair) : {list}").format(list=lst))
        print("   " + _msg("install_reinstall_cmd", "(pip install --user --force-reinstall)"))
        print()
        rc = subprocess.call(
            [sys.executable, "-m", "pip", "install", "--user", "--force-reinstall", "-q"] + to_reinstall,
            shell=False,
        )
        if rc != 0:
            print("   " + _msg("install_error_reinstall", "[ERREUR] pip install --force-reinstall a echoue."))
            print("   " + _msg("install_try_reinstall", "Essayez : pip install --user --force-reinstall {list}").format(list=" ".join(to_reinstall)))
            return 1
        print("   " + _msg("install_ok_reinstalled", "OK Reinstalle : {list}").format(list=lst))
        print()

    # Installation (manquant)
    if to_install:
        lst = ", ".join(to_install)
        print("   " + _msg("install_missing_list", "Manquant et installation : {list}").format(list=lst))
        print("   " + _msg("install_install_cmd", "(pip install --user)"))
        print()
        rc = subprocess.call(
            [sys.executable, "-m", "pip", "install", "--user", "-q"] + to_install,
            shell=False,
        )
        if rc != 0:
            print("   " + _msg("install_error_install", "[ERREUR] pip install a echoue."))
            print("   " + _msg("install_try_install", "Essayez : pip install --user {list}").format(list=" ".join(to_install)))
            return 1
        print("   " + _msg("install_ok_installed", "OK Installe : {list}").format(list=lst))
        print()
    elif not to_reinstall:
        print("   " + _msg("install_ok_all_present", "OK Toutes les bibliotheques obligatoires sont deja presentes."))
        print()

    # Firefox Playwright
    if repair_all:
        print("   " + _msg("install_firefox_reinstall", "Reinstallation Firefox Playwright..."))
        rc = subprocess.call(
            [sys.executable, "-m", "playwright", "install", "firefox"],
            shell=False,
        )
        if rc != 0:
            print("   " + _msg("install_error_firefox", "[ERREUR] playwright install firefox a echoue."))
            return 1
        print("   " + _msg("install_ok_firefox_reinstalled", "OK Firefox reinstalle."))
    elif _playwright_firefox_installed():
        print("   " + _msg("install_ok_firefox_present", "OK Firefox (navigateur Playwright) deja present."))
    else:
        print("   " + _msg("install_firefox_missing", "Firefox Playwright manquant. Installation..."))
        rc = subprocess.call(
            [sys.executable, "-m", "playwright", "install", "firefox"],
            shell=False,
        )
        if rc != 0:
            print("   " + _msg("install_error_firefox", "[ERREUR] playwright install firefox a echoue."))
            return 1
        print("   " + _msg("install_ok_firefox_installed", "OK Firefox installe."))

    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
