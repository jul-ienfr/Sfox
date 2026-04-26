#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PSP Detection Module (#61, #62, #71)
Detection unifiee des Payment Service Providers et gestion 3DS.
"""

import time
import random
import logging
from typing import Optional, Tuple, Dict, Any, List

_logger = logging.getLogger("checkout.psp")


# ─────────────────────────────────────────────────────────
# #61 - PSP Detection
# ─────────────────────────────────────────────────────────

PSP_SIGNATURES = {
    "stripe": {
        "scripts": ["js.stripe.com", "stripe.js"],
        "globals": ["Stripe"],
        "iframes": ["__privateStripeFrame", "stripe.com"],
        "dom": ["[data-stripe]", ".StripeElement"],
    },
    "adyen": {
        "scripts": ["checkoutshopper-live.adyen.com", "adyen.com/checkoutshopper"],
        "globals": ["AdyenCheckout"],
        "iframes": ["adyen.com"],
        "dom": [".adyen-checkout__card", "[class*='adyen-checkout']"],
    },
    "mollie": {
        "scripts": ["js.mollie.com"],
        "globals": ["Mollie"],
        "iframes": ["mollie.com"],
        "dom": ["[data-mollie]", "[data-testid*='mollie']"],
    },
    "braintree": {
        "scripts": ["braintreegateway.com", "braintree-web"],
        "globals": ["braintree"],
        "iframes": ["braintreegateway"],
        "dom": ["[data-braintree]"],
    },
    "paypal": {
        "scripts": ["paypal.com/sdk", "paypalobjects.com"],
        "globals": ["paypal"],
        "iframes": ["paypal.com"],
        "dom": [".paypal-button", "[data-funding-source]"],
    },
    "checkout_com": {
        "scripts": ["checkout.com/frames", "cdn.checkout.com"],
        "globals": ["Frames"],
        "iframes": ["checkout.com"],
        "dom": ["[class*='cko-']"],
    },
    "square": {
        "scripts": ["squareup.com", "square.js"],
        "globals": ["Square", "SqPaymentForm"],
        "iframes": ["squareup.com"],
        "dom": ["[class*='sq-']"],
    },
    "payline": {
        "scripts": ["payment.payline.com"],
        "globals": ["Payline"],
        "iframes": ["PaylineWidget", "payline"],
        "dom": ["[id*='PaylineWidget']"],
    },
}

# Config optimale par PSP
PSP_CONFIGS = {
    "stripe": {
        "iframe_count": 3,
        "iframe_wait_ms": 3000,
        "field_fill_delay_ms": 150,
        "expects_3ds": True,
        "3ds_type": "iframe_redirect",
        "avg_response_ms": 1850,
    },
    "adyen": {
        "iframe_count": 0,
        "uses_web_components": True,
        "iframe_wait_ms": 2000,
        "field_fill_delay_ms": 100,
        "expects_3ds": True,
        "3ds_type": "modal_or_redirect",
        "avg_response_ms": 1650,
    },
    "mollie": {
        "iframe_count": 3,
        "iframe_wait_ms": 4000,
        "field_fill_delay_ms": 120,
        "expects_3ds": True,
        "3ds_type": "redirect",
        "avg_response_ms": 2100,
    },
    "braintree": {
        "iframe_count": 1,
        "iframe_wait_ms": 5000,
        "field_fill_delay_ms": 200,
        "expects_3ds": True,
        "3ds_type": "iframe_popup",
        "avg_response_ms": 2250,
    },
    "paypal": {
        "iframe_count": 1,
        "iframe_wait_ms": 8000,
        "field_fill_delay_ms": 150,
        "expects_popup": True,
        "popup_wait_ms": 15000,
    },
    "checkout_com": {
        "iframe_count": 3,
        "iframe_wait_ms": 3000,
        "field_fill_delay_ms": 120,
        "expects_3ds": True,
        "3ds_type": "iframe",
        "avg_response_ms": 1920,
    },
    "square": {
        "iframe_count": 1,
        "iframe_wait_ms": 4000,
        "field_fill_delay_ms": 120,
        "expects_3ds": False,
        "avg_response_ms": 2000,
    },
    "payline": {
        "iframe_count": 1,
        "iframe_wait_ms": 6000,
        "field_fill_delay_ms": 150,
        "expects_3ds": True,
        "3ds_type": "iframe",
        "avg_response_ms": 2500,
    },
}


def detect_psp(page, logger=None) -> Tuple[str, int, List[str]]:
    """Detecte le PSP sur la page courante.

    Returns:
        (psp_name, confidence_pct, detection_methods)
    """
    try:
        results = page.evaluate("""() => {
            const found = {};
            // 1. Scripts charges
            found.scripts = [...document.querySelectorAll('script[src]')].map(s => s.src.toLowerCase());
            // 2. Variables globales
            const globals = {};
            for (const key of ['Stripe', 'AdyenCheckout', 'Mollie', 'braintree', 'paypal', 'Frames', 'Square', 'SqPaymentForm', 'Payline']) {
                try { globals[key] = typeof window[key] !== 'undefined'; } catch(e) { globals[key] = false; }
            }
            found.globals = globals;
            // 3. Iframes
            found.iframes = [...document.querySelectorAll('iframe')].map(f => ({
                src: (f.src || '').toLowerCase(),
                name: (f.name || '').toLowerCase(),
                id: (f.id || '').toLowerCase()
            }));
            return found;
        }""")
    except Exception as e:
        _logger.debug("PSP detection evaluate failed: %s", e)
        return ("native", 0, [])

    best_match = None
    best_confidence = 0

    for psp_name, sigs in PSP_SIGNATURES.items():
        confidence = 0
        methods = []

        # Scripts
        for sig in sigs.get("scripts", []):
            if any(sig.lower() in s for s in results.get("scripts", [])):
                confidence += 40
                methods.append("script")
                break

        # Globals
        for g in sigs.get("globals", []):
            if results.get("globals", {}).get(g):
                confidence += 35
                methods.append("global")
                break

        # Iframes
        for pattern in sigs.get("iframes", []):
            pattern_l = pattern.lower()
            for iframe in results.get("iframes", []):
                if (pattern_l in iframe.get("src", "") or
                        pattern_l in iframe.get("name", "") or
                        pattern_l in iframe.get("id", "")):
                    confidence += 25
                    methods.append("iframe")
                    break
            if "iframe" in methods:
                break

        # DOM elements (check selecteurs directs)
        if confidence < 40:
            for sel in sigs.get("dom", []):
                try:
                    if page.query_selector(sel):
                        confidence += 20
                        methods.append("dom")
                        break
                except Exception:
                    continue

        if confidence > best_confidence:
            best_confidence = confidence
            best_match = (psp_name, min(confidence, 100), methods)

    if best_match:
        if logger:
            logger.write("PSP", f"Detecte: {best_match[0]} (confiance: {best_match[1]}%, via {', '.join(best_match[2])})", "CYAN")
        return best_match

    if logger:
        logger.write("PSP", "Aucun PSP reconnu - mode natif", "YELLOW")
    return ("native", 0, [])


def get_psp_config(psp_name: str) -> dict:
    """Retourne la configuration optimale pour un PSP."""
    return PSP_CONFIGS.get(psp_name, {
        "iframe_count": 0,
        "iframe_wait_ms": 3000,
        "field_fill_delay_ms": 100,
    })


# ─────────────────────────────────────────────────────────
# #62 - PSP Error Code Mapping
# ─────────────────────────────────────────────────────────

PSP_ERROR_MAPPINGS = {
    "stripe": {
        "card_declined": ("payment_refused", "retry_other_card"),
        "insufficient_funds": ("payment_refused", "retry_other_card"),
        "expired_card": ("card_invalid", "rotate_card"),
        "incorrect_cvc": ("card_invalid", "retry_same_card"),
        "processing_error": ("transient", "retry_after_delay"),
        "rate_limit": ("rate_limit", "backoff_exponential"),
        "authentication_required": ("3ds_required", "handle_3ds"),
        "card_not_supported": ("card_invalid", "rotate_card"),
    },
    "adyen": {
        "refused": ("payment_refused", "retry_other_card"),
        "acquirer error": ("transient", "retry_after_delay"),
        "blocked card": ("card_invalid", "rotate_card"),
        "card expired": ("card_invalid", "rotate_card"),
        "cvc declined": ("card_invalid", "retry_same_card"),
        "not enough balance": ("payment_refused", "retry_other_card"),
        "3d-secure": ("3ds_required", "handle_3ds"),
        "fraud": ("fraud_block", "abort_site"),
    },
    "mollie": {
        "failed": ("payment_refused", "retry_other_card"),
        "canceled": ("user_cancel", "retry_same_card"),
        "expired": ("timeout", "retry_after_delay"),
    },
    "braintree": {
        "processor_declined": ("payment_refused", "retry_other_card"),
        "gateway_rejected": ("fraud_block", "abort_site"),
        "authorization_expired": ("timeout", "retry_after_delay"),
    },
}


def map_psp_error(psp_name: str, error_text: str) -> dict:
    """Mappe une erreur PSP vers une categorie et action."""
    mappings = PSP_ERROR_MAPPINGS.get(psp_name, {})
    error_lower = error_text.lower()
    for code, (category, action) in mappings.items():
        if code.lower() in error_lower:
            return {
                "psp": psp_name,
                "code": code,
                "category": category,
                "action": action,
                "retryable": action.startswith("retry"),
            }
    return {
        "psp": psp_name,
        "code": "unknown",
        "category": "unknown",
        "action": "log_and_continue",
        "retryable": True,
    }


def should_rotate_card(psp_name: str, error_text: str) -> bool:
    """Decide si on doit changer de carte apres cette erreur."""
    result = map_psp_error(psp_name, error_text)
    return result["action"] in ("rotate_card", "retry_other_card")


def should_abort_site(psp_name: str, error_text: str) -> bool:
    """Decide si on doit abandonner ce site."""
    result = map_psp_error(psp_name, error_text)
    return result["action"] in ("abort_site", "abort")


# ─────────────────────────────────────────────────────────
# #71 - 3DS Challenge Detection
# ─────────────────────────────────────────────────────────

PSP_3DS_PATTERNS = {
    "stripe": {
        "detect": [
            "iframe[src*='stripe.com/3d']",
            "iframe[src*='hooks.stripe.com']",
        ],
        "type": "iframe",
    },
    "adyen": {
        "detect": [
            "iframe[src*='adyen.com/checkoutshopper']",
            ".adyen-checkout__threeds2",
        ],
        "type": "modal_or_redirect",
    },
    "mollie": {
        "detect": [],
        "type": "redirect",
        "redirect_patterns": ["mollie.com/checkout", "3dsecure"],
    },
    "braintree": {
        "detect": [
            "iframe[src*='songbirdstag']",
            "iframe[id*='Cardinal']",
        ],
        "type": "iframe_popup",
    },
}

# Patterns generiques de redirect 3DS
GENERIC_3DS_REDIRECT_PATTERNS = [
    "3dsecure", "3ds2", "acs.3ds", "authentication",
    "secure.payment", "3d-secure", "threedsecure",
]

# Selecteurs generiques de challenge 3DS
GENERIC_3DS_SELECTORS = [
    "iframe[src*='3ds']", "iframe[src*='secure']",
    "iframe[src*='challenge']", "iframe[src*='authenticate']",
    "#challengeFrame", ".cardinal-modal iframe",
    "[data-testid='3ds-iframe']",
]


def detect_3ds_challenge(page, psp_name="", logger=None) -> Optional[dict]:
    """Detecte si un challenge 3DS est apparu.

    Returns:
        dict avec type (iframe/redirect/popup) ou None si pas de 3DS.
    """
    # 1. Selecteurs specifiques au PSP
    psp_patterns = PSP_3DS_PATTERNS.get(psp_name, {})
    for sel in psp_patterns.get("detect", []):
        try:
            el = page.query_selector(sel)
            if el:
                if logger:
                    logger.write("3DS", f"Challenge detecte ({psp_name}): {sel[:50]}", "CYAN")
                return {"type": psp_patterns.get("type", "iframe"), "selector": sel, "psp": psp_name}
        except Exception:
            continue

    # 2. Selecteurs generiques
    for sel in GENERIC_3DS_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el:
                if logger:
                    logger.write("3DS", f"Challenge detecte (generique): {sel[:50]}", "CYAN")
                return {"type": "iframe", "selector": sel, "psp": psp_name or "unknown"}
        except Exception:
            continue

    # 3. Redirect 3DS (URL courante)
    try:
        current_url = page.url.lower()
        redirect_patterns = psp_patterns.get("redirect_patterns", GENERIC_3DS_REDIRECT_PATTERNS)
        for pattern in redirect_patterns:
            if pattern in current_url:
                if logger:
                    logger.write("3DS", f"Redirect 3DS detecte: {current_url[:60]}", "CYAN")
                return {"type": "redirect", "url": page.url, "psp": psp_name or "unknown"}
    except Exception:
        pass

    # 4. Popup 3DS
    try:
        pages = page.context.pages
        if len(pages) > 1:
            for p in pages:
                if p != page:
                    p_url = p.url.lower()
                    if any(pat in p_url for pat in GENERIC_3DS_REDIRECT_PATTERNS):
                        if logger:
                            logger.write("3DS", f"Popup 3DS detecte: {p.url[:60]}", "CYAN")
                        return {"type": "popup", "url": p.url, "psp": psp_name or "unknown"}
    except Exception:
        pass

    return None


def wait_for_3ds_completion(page, psp_name="", timeout_ms=120000, logger=None) -> bool:
    """Attend que le challenge 3DS soit complete.

    Verifie periodiquement si le challenge est toujours present.
    Retourne True si complete, False si timeout.
    """
    if logger:
        logger.write("3DS", f"Attente completion (timeout: {timeout_ms/1000:.0f}s)...", "YELLOW")

    start = time.time()
    deadline = start + timeout_ms / 1000

    while time.time() < deadline:
        challenge = detect_3ds_challenge(page, psp_name)
        if challenge is None:
            elapsed = time.time() - start
            if logger:
                logger.write("3DS", f"Challenge complete ({elapsed:.1f}s)", "GREEN")
            return True
        time.sleep(2)

    if logger:
        logger.write("3DS", "Timeout 3DS", "RED")
    return False
