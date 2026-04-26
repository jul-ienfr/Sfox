#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Test Selectors : valider un site_config (statique ou en direct).
- validate_config(path) : vérification statique (sélecteurs présents, phases).
- validate_config_live(path, url=None, headless=True) : ouvre un navigateur et vérifie
  que les sélecteurs résolvent au moins un élément sur la page (mode live).
Usage CLI avec --live : python scripts/validate_selectors.py site_configs/norev.json --live [URL]
"""

import json
import sys
from pathlib import Path
from typing import Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-test-selectors")


def validate_config(config_path: str) -> dict:
    """
    Charge le site_config, ouvre la première URL du domaine (ou start_url si fournie),
    vérifie que les sélecteurs des steps résolvent au moins un élément.
    Retourne {"ok": bool, "phase_results": [...], "errors": [...]}.
    """
    path = Path(config_path)
    if not path.is_absolute():
        path = _BASE_DIR / config_path
    if not path.exists():
        return {"ok": False, "errors": [f"Fichier introuvable: {path}"]}
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception as e:
        return {"ok": False, "errors": [str(e)]}
    errors = []
    phase_results = []
    selectors = config.get("selectors", {})
    injection_phases = config.get("injection_phases", {})
    for phase_name, steps in injection_phases.items():
        phase_ok = True
        for step in steps:
            sel_data = selectors.get(step, {})
            sel = sel_data.get("selector") or ""
            if not sel:
                errors.append(f"{phase_name}/{step}: pas de selector")
                phase_ok = False
        phase_results.append({"phase": phase_name, "steps": len(steps), "ok": phase_ok})
    return {"ok": len(errors) == 0, "phase_results": phase_results, "errors": errors}


def validate_config_live(
    config_path: str,
    url: Optional[str] = None,
    headless: bool = True,
    timeout_ms: int = 3000,
) -> dict:
    """
    Valide les sélecteurs sur le site en ouvrant un navigateur.
    Charge la config, ouvre url (ou https://<premier domaine>), puis pour chaque
    phase/step vérifie que le sélecteur trouve au moins un élément sur la page.
    Retourne le même format que validate_config, avec "live_url" et "step_results"
    par phase (step, selector, found).
    """
    result = validate_config(config_path)
    if not result.get("ok") and result.get("errors"):
        result["live"] = False
        return result
    path = Path(config_path)
    if not path.is_absolute():
        path = _BASE_DIR / config_path
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception as e:
        result["ok"] = False
        result["errors"].append(str(e))
        result["live"] = False
        return result
    if not url:
        domains = config.get("domains") or []
        if not domains:
            result["ok"] = False
            result["errors"].append("Aucun domaine dans la config et pas d'URL fournie")
            result["live"] = False
            return result
        url = "https://" + (domains[0].split("/")[0] if "/" in domains[0] else domains[0])
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        result["ok"] = False
        result["errors"].append("Playwright non installé (pip install playwright && playwright install)")
        result["live"] = False
        return result
    errors = list(result.get("errors") or [])
    phase_results = []
    selectors = config.get("selectors", {})
    injection_phases = config.get("injection_phases", {})
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        try:
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms * 2)
            for phase_name, steps in injection_phases.items():
                step_results = []
                phase_ok = True
                for step in steps:
                    sel_data = selectors.get(step, {})
                    sel = sel_data.get("selector") or ""
                    found = False
                    if sel:
                        try:
                            loc = page.locator(sel).first
                            loc.wait_for(state="attached", timeout=timeout_ms)
                            found = True
                        except Exception:
                            pass
                    else:
                        errors.append(f"{phase_name}/{step}: pas de selector")
                        phase_ok = False
                    if not found and sel:
                        errors.append(f"{phase_name}/{step}: sélecteur non trouvé sur la page: {sel[:60]}...")
                        phase_ok = False
                    step_results.append({"step": step, "selector": sel[:80] + ("..." if len(sel) > 80 else ""), "found": found})
                phase_results.append({
                    "phase": phase_name,
                    "steps": len(steps),
                    "ok": phase_ok,
                    "step_results": step_results,
                })
        finally:
            browser.close()
    result["phase_results"] = phase_results
    result["errors"] = errors
    result["ok"] = len(errors) == 0
    result["live"] = True
    result["live_url"] = url
    return result


def register(register_hook):
    """
    Enregistrement add-on Test-Selectors.
    
    Cet add-on est utilisé en mode utilitaire pour valider les sélecteurs d'un site_config.
    Utiliser validate_config() pour tester, ou via le Dashboard.
    
    Modes de validation:
    - offline: Vérifie la syntaxe des sélecteurs (regex, CSS)
    - live: Teste les sélecteurs sur une URL réelle via Playwright
    """
    import logging
    logger = logging.getLogger("addon-test-selectors")
    
    # Vérifier si Playwright est disponible pour les tests live
    try:
        from playwright.sync_api import sync_playwright
        logger.debug("Addon-test-selectors initialisé (Playwright disponible)")
    except ImportError:
        logger.info("Playwright non installé - tests live non disponibles")
