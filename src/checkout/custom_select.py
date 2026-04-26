#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Custom Select Handler Module (P3 item #52)
Support pour Select2, Chosen, Tom Select, Selectize.
"""

import time
import random
import logging
from typing import Optional, Dict, Any

_logger = logging.getLogger("checkout.custom_select")

# Patterns de detection des bibliotheques de select custom
SELECT_LIBRARY_PATTERNS = {
    "select2": {
        "container": ".select2-container",
        "open_click": ".select2-selection, .select2-choice",
        "search_input": ".select2-search__field, .select2-input",
        "option": ".select2-results__option, .select2-result-label",
        "active_class": "select2-container--open",
    },
    "chosen": {
        "container": ".chosen-container",
        "open_click": ".chosen-single, .chosen-choices",
        "search_input": ".chosen-search input",
        "option": ".active-result",
        "active_class": "chosen-container-active",
    },
    "tom_select": {
        "container": ".ts-wrapper, .tom-select",
        "open_click": ".ts-control",
        "search_input": ".ts-control input",
        "option": ".ts-dropdown .option",
        "active_class": "focus",
    },
    "selectize": {
        "container": ".selectize-control",
        "open_click": ".selectize-input",
        "search_input": ".selectize-input input",
        "option": ".selectize-dropdown-content .option",
        "active_class": "focus",
    },
}


def detect_select_library(page, field_selector: str) -> Optional[str]:
    """Detecte la bibliotheque de select custom utilisee.

    Args:
        page: Page Playwright.
        field_selector: Selecteur du <select> original.

    Returns:
        Nom de la bibliotheque ou None.
    """
    for lib_name, patterns in SELECT_LIBRARY_PATTERNS.items():
        try:
            # Verifier si un container de la lib existe pres du select
            found = page.evaluate(f"""(sel) => {{
                const select = document.querySelector(sel);
                if (!select) return false;
                // Chercher le container adjacent ou parent
                const parent = select.parentElement;
                if (!parent) return false;
                const container = parent.querySelector("{patterns['container'].split(',')[0].strip()}");
                if (container) return true;
                // Aussi verifier a cote du select
                const sibling = select.nextElementSibling;
                if (sibling && sibling.matches("{patterns['container'].split(',')[0].strip()}")) return true;
                return false;
            }}""", field_selector)
            if found:
                _logger.debug("Detected %s library for %s", lib_name, field_selector)
                return lib_name
        except Exception:
            continue
    return None


def handle_custom_select(page, field_selector: str, value: str, logger=None) -> bool:
    """Gere la selection dans un select custom (Select2, Chosen, etc.).

    Workflow : detect library > open dropdown > search > select option.

    Args:
        page: Page Playwright.
        field_selector: Selecteur du <select> original.
        value: Valeur a selectionner (texte ou valeur).
        logger: Logger optionnel.

    Returns:
        True si la selection a ete effectuee.
    """
    lib = detect_select_library(page, field_selector)
    if not lib:
        return False

    patterns = SELECT_LIBRARY_PATTERNS[lib]
    if logger:
        logger.write("SELECT", f"Custom select {lib} detecte, selection: {value[:30]}", "CYAN")

    try:
        # 1. Trouver et cliquer sur le container pour ouvrir
        container_sel = patterns["container"]
        for sel in container_sel.split(","):
            sel = sel.strip()
            container = page.query_selector(sel)
            if container:
                break
        else:
            # Chercher a cote du select original
            container = page.evaluate_handle(f"""(sel) => {{
                const select = document.querySelector(sel);
                if (!select) return null;
                return select.nextElementSibling || select.parentElement.querySelector("{patterns['container'].split(',')[0].strip()}");
            }}""", field_selector)
            if container:
                container = container.as_element()

        if not container:
            _logger.debug("No container found for %s", lib)
            return False

        # Ouvrir le dropdown
        for open_sel in patterns["open_click"].split(","):
            open_sel = open_sel.strip()
            try:
                open_btn = container.query_selector(open_sel)
                if open_btn:
                    open_btn.click()
                    time.sleep(random.uniform(0.2, 0.4))
                    break
            except Exception:
                continue
        else:
            container.click()
            time.sleep(0.3)

        # 2. Chercher dans le champ de recherche si disponible
        search_input = None
        for search_sel in patterns["search_input"].split(","):
            search_sel = search_sel.strip()
            try:
                search_input = page.query_selector(search_sel)
                if search_input and search_input.is_visible():
                    break
                search_input = None
            except Exception:
                continue

        if search_input:
            search_input.fill("")
            time.sleep(0.1)
            search_input.type(value, delay=random.uniform(30, 80))
            time.sleep(random.uniform(0.3, 0.6))

        # 3. Selectionner l'option correspondante
        for opt_sel in patterns["option"].split(","):
            opt_sel = opt_sel.strip()
            try:
                options = page.query_selector_all(opt_sel)
                for opt in options:
                    try:
                        text = opt.text_content().strip()
                        if value.lower() in text.lower():
                            opt.click()
                            time.sleep(0.2)
                            return True
                    except Exception:
                        continue
            except Exception:
                continue

        # 4. Fallback : selectionner la premiere option visible
        for opt_sel in patterns["option"].split(","):
            opt_sel = opt_sel.strip()
            try:
                first_opt = page.query_selector(opt_sel)
                if first_opt and first_opt.is_visible():
                    first_opt.click()
                    time.sleep(0.2)
                    _logger.debug("Fallback: selected first option for %s", lib)
                    return True
            except Exception:
                continue

    except Exception as e:
        _logger.debug("handle_custom_select error for %s: %s", lib, e)

    return False


def is_custom_select(page, field_selector: str) -> bool:
    """Verifie rapidement si un select utilise une bibliotheque custom."""
    return detect_select_library(page, field_selector) is not None
