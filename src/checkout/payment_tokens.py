#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Payment Token Management Module (P4 item #24)
Verification et refresh des tokens de session/paiement.
"""

import time
import logging
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.payment_tokens")

# Selecteurs de tokens courants
TOKEN_SELECTORS = [
    "input[name*='payment_token']",
    "input[name*='session_token']",
    "input[name*='csrf']",
    "input[name*='_token']",
    "input[name*='nonce']",
    "input[name*='authenticity_token']",
    "[data-token]",
    "[data-payment-session]",
    "input[name*='form_key']",
]


def check_payment_token_validity(page, logger=None) -> bool:
    """Verifie si les tokens de paiement/session sont encore valides.

    Args:
        page: Page Playwright.
        logger: Logger optionnel.

    Returns:
        True si les tokens sont presents et non vides.
    """
    for sel in TOKEN_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el:
                value = el.evaluate("el => el.value || el.getAttribute('data-token') || ''")
                if not value or value == "expired" or value == "null":
                    if logger:
                        logger.write("TOKEN", f"Token vide/expire detecte: {sel}", "YELLOW")
                    return False
        except Exception:
            continue
    return True


def refresh_payment_session(page, config: Dict[str, Any], logger=None) -> bool:
    """Tente de regenerer les tokens de paiement.

    Strategies :
    1. Re-selectionner la methode de paiement
    2. Cliquer sur "modifier" la section paiement
    3. Reload de la page (dernier recours)

    Args:
        page: Page Playwright.
        config: Configuration du site.
        logger: Logger optionnel.

    Returns:
        True si le refresh a ete effectue.
    """
    # Strategie 1 : re-selectionner la methode de paiement
    payment_sel = config.get("selectors", {}).get("payment_method", {}).get("selector", "")
    if payment_sel:
        try:
            el = page.query_selector(payment_sel)
            if el:
                el.click()
                time.sleep(2)
                if check_payment_token_validity(page):
                    if logger:
                        logger.write("TOKEN", "Tokens regeneres via re-selection paiement", "GREEN")
                    return True
        except Exception:
            pass

    # Strategie 2 : bouton modifier/editer
    edit_selectors = [
        "a:has-text('Modifier')", "a:has-text('Edit')",
        "button:has-text('Change')", ".edit-payment",
    ]
    for sel in edit_selectors:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                el.click()
                time.sleep(2)
                if check_payment_token_validity(page):
                    if logger:
                        logger.write("TOKEN", "Tokens regeneres via bouton edit", "GREEN")
                    return True
        except Exception:
            continue

    # Strategie 3 : reload (dernier recours)
    if logger:
        logger.write("TOKEN", "Reload page pour regenerer les tokens", "YELLOW")
    try:
        page.reload(wait_until="domcontentloaded", timeout=15000)
        time.sleep(2)
        return check_payment_token_validity(page)
    except Exception:
        pass

    return False


def get_token_values(page) -> Dict[str, str]:
    """Capture les valeurs actuelles des tokens.

    Returns:
        Dict {selector: value} des tokens trouves.
    """
    tokens = {}
    for sel in TOKEN_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el:
                value = el.evaluate("el => el.value || el.getAttribute('data-token') || ''")
                if value:
                    tokens[sel] = value
        except Exception:
            continue
    return tokens
