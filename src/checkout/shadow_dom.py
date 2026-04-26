#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shadow DOM Piercing Module (P3 item #44)
Recherche d'elements dans les shadow roots pour les composants web.
"""

import logging
from typing import Optional

_logger = logging.getLogger("checkout.shadow_dom")


def find_in_shadow_dom(page, selector: str, max_depth: int = 3):
    """Cherche un element dans les shadow DOMs de la page.

    Parcourt recursivement les shadow roots jusqu'a max_depth.

    Args:
        page: Page Playwright.
        selector: Selecteur CSS de l'element cherche.
        max_depth: Profondeur max de recherche dans les shadow roots.

    Returns:
        ElementHandle ou None.
    """
    try:
        handle = page.evaluate_handle(f"""(selector) => {{
            function searchShadow(root, sel, depth) {{
                if (depth <= 0) return null;
                // Chercher dans ce root
                const found = root.querySelector(sel);
                if (found) return found;
                // Parcourir les enfants avec shadowRoot
                const all = root.querySelectorAll('*');
                for (const el of all) {{
                    if (el.shadowRoot) {{
                        const result = searchShadow(el.shadowRoot, sel, depth - 1);
                        if (result) return result;
                    }}
                }}
                return null;
            }}
            return searchShadow(document, selector, {max_depth});
        }}""", selector)
        # evaluate_handle retourne un JSHandle, verifier s'il pointe vers un element
        if handle:
            el = handle.as_element()
            if el:
                return el
            handle.dispose()
    except Exception as e:
        _logger.debug("find_in_shadow_dom error: %s", e)
    return None


def find_element_with_shadow(page, selector: str, merged_config=None, max_depth: int = 3):
    """Recherche etendue : page normale > shadow DOM > iframes.

    Tente d'abord la recherche standard, puis explore les shadow roots.

    Args:
        page: Page Playwright.
        selector: Selecteur CSS.
        merged_config: Config fusionnee (non utilise ici mais coherent avec l'API).
        max_depth: Profondeur max pour shadow DOM.

    Returns:
        ElementHandle, Locator ou None.
    """
    # 1. Recherche normale sur la page
    try:
        exists = page.evaluate(f"!!document.querySelector({repr(selector)})")
        if exists:
            loc = page.locator(selector)
            if loc.count() > 0:
                return loc.first
    except Exception:
        pass

    # 2. Shadow DOM piercing
    shadow_el = find_in_shadow_dom(page, selector, max_depth=max_depth)
    if shadow_el:
        _logger.debug("Found '%s' in shadow DOM", selector[:60])
        return shadow_el

    # 3. Iframes (fallback leger, sans le parallele)
    try:
        for frame in page.frames[1:]:
            try:
                loc = frame.locator(selector)
                if loc.count() > 0:
                    for i in range(loc.count()):
                        if loc.nth(i).is_visible():
                            return loc.nth(i)
            except Exception:
                continue
    except Exception:
        pass

    return None


def has_shadow_dom(page) -> bool:
    """Detecte si la page utilise des shadow DOMs.

    Returns:
        True si au moins un element avec shadowRoot est trouve.
    """
    try:
        return page.evaluate("""() => {
            const all = document.querySelectorAll('*');
            for (const el of all) {
                if (el.shadowRoot) return true;
            }
            return false;
        }""")
    except Exception:
        return False
