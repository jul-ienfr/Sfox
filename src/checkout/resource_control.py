#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Resource Control Module (P3 items #48, #57)
- #48 : Blocage images/media/fonts pour performance
- #57 : Nettoyage storage entre runs
"""

import logging
from typing import Optional, Set

_logger = logging.getLogger("checkout.resource_control")

# Types de ressources a bloquer
_BLOCKED_TYPES = {"image", "media", "font"}
_BLOCKED_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".mp4", ".webm", ".ogg", ".mp3", ".wav",
    ".woff", ".woff2", ".ttf", ".eot",
}


def setup_image_blocking(page, block_types: Optional[Set[str]] = None) -> None:
    """Bloque le chargement des images/media/fonts via page.route.

    Args:
        page: Page Playwright.
        block_types: Types a bloquer (defaut: image, media, font).
    """
    types_to_block = block_types or _BLOCKED_TYPES

    def _route_handler(route):
        req = route.request
        if req.resource_type in types_to_block:
            route.abort()
            return
        # Fallback par extension
        url = req.url.lower().split("?")[0]
        for ext in _BLOCKED_EXTENSIONS:
            if url.endswith(ext):
                route.abort()
                return
        route.continue_()

    page.route("**/*", _route_handler)
    _logger.debug("Image blocking enabled (types: %s)", types_to_block)


def disable_image_blocking(page) -> None:
    """Desactive le blocage d'images (avant screenshot par exemple).

    Args:
        page: Page Playwright.
    """
    try:
        page.unroute("**/*")
        _logger.debug("Image blocking disabled")
    except Exception as e:
        _logger.debug("unroute error: %s", e)


# ─────────────────────────────────────────────────────────
# #57 - Storage cleanup
# ─────────────────────────────────────────────────────────

def clean_browser_state(context, page, logger=None) -> dict:
    """Nettoie l'etat du navigateur entre deux runs.

    Supprime cookies, localStorage, sessionStorage et service workers.

    Args:
        context: BrowserContext Playwright.
        page: Page Playwright.
        logger: Logger optionnel.

    Returns:
        Dict avec le nombre d'elements nettoyes.
    """
    result = {"cookies": 0, "local_storage": 0, "session_storage": 0, "service_workers": 0}

    # Cookies
    try:
        cookies = context.cookies()
        result["cookies"] = len(cookies)
        context.clear_cookies()
    except Exception as e:
        _logger.debug("clear_cookies error: %s", e)

    # localStorage
    try:
        ls_count = page.evaluate("() => { const n = localStorage.length; localStorage.clear(); return n; }")
        result["local_storage"] = ls_count or 0
    except Exception as e:
        _logger.debug("clear localStorage error: %s", e)

    # sessionStorage
    try:
        ss_count = page.evaluate("() => { const n = sessionStorage.length; sessionStorage.clear(); return n; }")
        result["session_storage"] = ss_count or 0
    except Exception as e:
        _logger.debug("clear sessionStorage error: %s", e)

    # Service workers
    try:
        sw_count = page.evaluate("""() => {
            if (!navigator.serviceWorker) return 0;
            return navigator.serviceWorker.getRegistrations().then(regs => {
                regs.forEach(r => r.unregister());
                return regs.length;
            });
        }""")
        result["service_workers"] = sw_count or 0
    except Exception as e:
        _logger.debug("unregister SW error: %s", e)

    total = sum(result.values())
    if logger and total > 0:
        logger.write("CLEAN", f"State nettoye: {result['cookies']} cookies, {result['local_storage']} localStorage, {result['session_storage']} sessionStorage", "CYAN")

    return result
