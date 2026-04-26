#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OTP/SMS Handler Module (P4 item #10)
Gestion des codes OTP (3DS, SMS, email).
"""

import time
import re
import logging
import threading
from typing import Optional, Dict, Any

_logger = logging.getLogger("checkout.otp_handler")

# Selecteurs courants pour les champs OTP
OTP_FIELD_SELECTORS = [
    "input[name*='otp']",
    "input[name*='code']",
    "input[name*='verification']",
    "input[name*='pin']",
    "input[autocomplete='one-time-code']",
    "input[inputmode='numeric'][maxlength='6']",
    "input[inputmode='numeric'][maxlength='4']",
    "#otp-input",
    ".otp-input",
    "[data-testid*='otp']",
]

# Patterns de detection de page OTP
OTP_PAGE_PATTERNS = [
    "verification", "otp", "confirm", "code", "3ds",
    "secure", "authenticate", "sms",
]


def detect_otp_page(page) -> bool:
    """Detecte si la page courante demande un code OTP.

    Returns:
        True si un champ OTP est detecte.
    """
    # Verifier l'URL
    url = (page.url or "").lower()
    if any(p in url for p in OTP_PAGE_PATTERNS):
        return True

    # Verifier la presence d'un champ OTP
    for sel in OTP_FIELD_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                return True
        except Exception:
            continue

    return False


def find_otp_field(page):
    """Trouve le champ OTP sur la page.

    Returns:
        Element ou None.
    """
    for sel in OTP_FIELD_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                return el
        except Exception:
            continue

    # Chercher dans les iframes (3DS)
    for frame in page.frames[1:]:
        for sel in OTP_FIELD_SELECTORS:
            try:
                el = frame.query_selector(sel)
                if el and el.is_visible():
                    return el
            except Exception:
                continue

    return None


def wait_for_otp_supervised(timeout_seconds: int = 120, logger=None) -> str:
    """Mode supervise : attend que l'utilisateur entre le code OTP.

    Args:
        timeout_seconds: Timeout en secondes.
        logger: Logger optionnel.

    Returns:
        Code OTP saisi ou chaine vide si timeout.
    """
    if logger:
        logger.write("OTP", f"En attente du code OTP (timeout {timeout_seconds}s)...", "YELLOW")

    code = ""
    _event = threading.Event()

    def _input_thread():
        nonlocal code
        try:
            import sys
            if sys.platform == "win32":
                import msvcrt
                chars = []
                start = time.time()
                while time.time() - start < timeout_seconds and not _event.is_set():
                    if msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch in ('\r', '\n'):
                            break
                        chars.append(ch)
                    time.sleep(0.1)
                code = "".join(chars)
            else:
                # Linux/Mac: read with timeout via select
                import select
                print(f"[OTP] Entrez le code (timeout {timeout_seconds}s): ", end="", flush=True)
                rlist, _, _ = select.select([sys.stdin], [], [], timeout_seconds)
                if rlist:
                    code = sys.stdin.readline().strip()
        except Exception:
            pass
        _event.set()

    t = threading.Thread(target=_input_thread, daemon=True)
    t.start()
    t.join(timeout=timeout_seconds)
    _event.set()

    return code.strip()


def inject_otp_code(page, code: str, logger=None) -> bool:
    """Injecte un code OTP dans le champ detecte.

    Args:
        page: Page Playwright.
        code: Code OTP a injecter.
        logger: Logger optionnel.

    Returns:
        True si le code a ete injecte.
    """
    if not code:
        return False

    field = find_otp_field(page)
    if not field:
        if logger:
            logger.write("OTP", "Champ OTP introuvable", "RED")
        return False

    try:
        field.click()
        time.sleep(0.2)
        field.fill(code)
        time.sleep(0.3)

        # Chercher et cliquer le bouton de validation
        submit_selectors = [
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Verify')",
            "button:has-text('Confirm')",
            "button:has-text('Valider')",
            "button:has-text('Confirmer')",
        ]
        for sel in submit_selectors:
            try:
                btn = page.query_selector(sel)
                if btn and btn.is_visible():
                    btn.click()
                    if logger:
                        logger.write("OTP", f"Code {code} injecte et soumis", "GREEN")
                    return True
            except Exception:
                continue

        # Pas de bouton, essayer Enter
        field.press("Enter")
        if logger:
            logger.write("OTP", f"Code {code} injecte (Enter)", "GREEN")
        return True

    except Exception as e:
        _logger.debug("inject_otp_code error: %s", e)
        return False
