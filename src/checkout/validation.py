#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Checkout Validation Module (P1 items)
Verifications pre/post checkout et detection panier vide :
- #5  : Wait navigation apres payment submit
- #13 : Validation pre-checkout
- #14 : Post-checkout verification
- #32 : Detection panier vide mid-checkout
- #46 : Blocage requetes inutiles
"""

import re
import time
import logging
from typing import Optional, Dict, Any, List, Tuple

_logger = logging.getLogger("checkout.validation")


# ─────────────────────────────────────────────────────────
# #5 - Wait navigation apres payment submit
# ─────────────────────────────────────────────────────────

def wait_for_post_payment_navigation(page, config: Dict[str, Any], logger=None, timeout_ms=30000) -> Dict[str, Any]:
    """Attend la navigation post-paiement et verifie le resultat.

    Verifie en boucle :
    - Si l'URL a change (navigation classique)
    - Si des selecteurs de confirmation sont presents (SPA)
    - Si des messages d'erreur sont apparus

    Returns:
        {"status": "success"|"failed"|"timeout", "order_id": str, "url": str}
    """
    confirmation_selectors = config.get("confirmation_selectors", [
        "#order-confirmation", ".order-confirmation", ".woocommerce-order",
        "[class*='success']", "[class*='thank']", "[data-testid*='confirm']",
        ".checkout-success", "#checkout-complete",
    ])

    error_selectors = [
        ".error-message", ".alert-danger", "[class*='declined']",
        "[class*='refused']", "[class*='echec']", "[class*='failed']",
    ]

    start_url = page.url
    deadline = time.time() + timeout_ms / 1000
    result = {"status": "timeout", "order_id": "", "url": ""}

    while time.time() < deadline:
        current_url = page.url

        # 1. Navigation detectee
        if current_url != start_url:
            result["url"] = current_url
            # Verifier confirmation
            for sel in confirmation_selectors:
                try:
                    if page.query_selector(sel):
                        result["status"] = "success"
                        if logger:
                            logger.write("OK", f"Confirmation detectee: {sel[:40]}", "GREEN")
                        # Chercher le numero de commande
                        result["order_id"] = _extract_order_id(page)
                        return result
                except Exception:
                    continue

        # 2. SPA : pas de navigation mais confirmation dans le DOM
        for sel in confirmation_selectors:
            try:
                if page.query_selector(sel):
                    result["status"] = "success"
                    result["url"] = current_url
                    result["order_id"] = _extract_order_id(page)
                    if logger:
                        logger.write("OK", f"Confirmation SPA: {sel[:40]}", "GREEN")
                    return result
            except Exception:
                continue

        # 3. Erreur detectee
        for sel in error_selectors:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    text = (el.text_content() or "")[:200]
                    result["status"] = "failed"
                    result["url"] = current_url
                    if logger:
                        logger.write("ERR", f"Erreur post-paiement: {text[:80]}", "RED")
                    return result
            except Exception:
                continue

        time.sleep(1)

    if logger:
        logger.write("WARN", f"Timeout post-paiement ({timeout_ms/1000:.0f}s)", "YELLOW")
    return result


def _extract_order_id(page) -> str:
    """Extrait le numero de commande de la page de confirmation."""
    try:
        body = page.evaluate("document.body.innerText || ''")
        patterns = [
            r'(?:order|commande|ref[eé]rence|confirmation)\s*(?:#|n[°o]?\.?\s*)?\s*[:=]?\s*(\w{4,20})',
            r'#(\d{5,12})',
        ]
        for pat in patterns:
            match = re.search(pat, body, re.IGNORECASE)
            if match:
                return match.group(1)
    except Exception:
        pass
    return ""


# ─────────────────────────────────────────────────────────
# #13 - Validation pre-checkout
# ─────────────────────────────────────────────────────────

def pre_checkout_validation(page, config: Dict[str, Any], logger=None) -> Dict[str, Any]:
    """Validation rapide avant de lancer le checkout.

    Verifie :
    - Status de la page (pas d'erreur HTTP)
    - Presence des selecteurs principaux
    - Pas de message "rupture de stock"

    Returns:
        {"ready": bool, "warnings": list, "errors": list}
    """
    result = {"ready": True, "warnings": [], "errors": []}

    # 1. Verifier le titre de la page (erreurs HTTP)
    try:
        title = (page.title() or "").lower()
        url = page.url
        http_errors = ["404", "403", "500", "502", "503", "not found", "access denied", "server error", "forbidden"]
        for err in http_errors:
            if err in title:
                result["errors"].append(f"Page en erreur: {title[:60]}")
                result["ready"] = False
                break
        if "about:blank" in url:
            result["errors"].append("Navigation echouee (about:blank)")
            result["ready"] = False
    except Exception as e:
        result["warnings"].append(f"Impossible de verifier le titre: {e}")

    # 2. Verifier la presence de selecteurs (5 premiers)
    selectors = config.get("selectors", {})
    tested = 0
    found = 0
    for field_name, s_data in list(selectors.items())[:5]:
        sel = s_data.get("selector", "")
        if not sel:
            continue
        tested += 1
        try:
            if page.query_selector(sel):
                found += 1
        except Exception:
            pass

    if tested > 0:
        match_rate = found / tested
        if match_rate < 0.3:
            result["warnings"].append(f"Seulement {found}/{tested} selecteurs trouves ({match_rate:.0%})")
        if match_rate == 0:
            result["errors"].append("Aucun selecteur trouve - config probablement obsolete")
            result["ready"] = False

    # 3. Verifier pas de rupture de stock
    stock_check = _check_stock_status(page)
    if stock_check:
        result["errors"].append(f"Rupture de stock: {stock_check}")
        result["ready"] = False

    if logger:
        if result["ready"]:
            logger.write("OK", f"Pre-validation OK ({found}/{tested} selectors)", "GREEN")
        else:
            for err in result["errors"]:
                logger.write("ERR", f"Pre-validation: {err}", "RED")
        for warn in result["warnings"]:
            logger.write("WARN", f"Pre-validation: {warn}", "YELLOW")

    return result


# ─────────────────────────────────────────────────────────
# #14 - Post-checkout verification
# ─────────────────────────────────────────────────────────

def post_checkout_verification(page, config: Dict[str, Any], logger=None) -> Dict[str, Any]:
    """Verification apres le checkout : confirmer le resultat.

    Returns:
        {"status": "success"|"failed"|"unknown", "order_id": str, "reason": str}
    """
    result = {"status": "unknown", "order_id": "", "reason": ""}

    # 1. Chercher les selecteurs de confirmation
    confirmation_selectors = config.get("confirmation_selectors", [
        "#order-confirmation", ".order-confirmation", ".woocommerce-order",
        "[class*='success']", "[class*='thank']", ".checkout-success",
    ])

    for sel in confirmation_selectors:
        try:
            el = page.query_selector(sel)
            if el:
                result["status"] = "success"
                result["order_id"] = _extract_order_id(page)
                if logger:
                    logger.write("OK", f"Commande confirmee (#{result['order_id'] or 'N/A'})", "GREEN")
                return result
        except Exception:
            continue

    # 2. Detecter les erreurs
    try:
        body_text = (page.evaluate("document.body.innerText || ''") or "").lower()
        error_patterns = [
            "declined", "refused", "refusé", "refusee", "echec", "échoué",
            "paiement refusé", "payment declined", "payment failed",
            "carte invalide", "invalid card", "insufficient funds",
        ]
        for pat in error_patterns:
            if pat in body_text:
                result["status"] = "failed"
                result["reason"] = pat
                if logger:
                    logger.write("ERR", f"Paiement echoue: {pat}", "RED")
                return result
    except Exception:
        pass

    # 3. Verifier l'URL pour des indices
    try:
        url = page.url.lower()
        if any(kw in url for kw in ["success", "confirm", "thank", "merci", "complete"]):
            result["status"] = "success"
            result["order_id"] = _extract_order_id(page)
        elif any(kw in url for kw in ["error", "fail", "decline", "refused"]):
            result["status"] = "failed"
            result["reason"] = "URL indique un echec"
    except Exception:
        pass

    if result["status"] == "unknown" and logger:
        logger.write("WARN", "Impossible de determiner le resultat du checkout", "YELLOW")

    return result


# ─────────────────────────────────────────────────────────
# #32 - Detection panier vide mid-checkout
# ─────────────────────────────────────────────────────────

EMPTY_CART_PATTERNS = {
    "fr": ["panier vide", "votre panier est vide", "aucun article", "plus disponible",
           "rupture de stock", "épuisé", "indisponible", "plus en stock"],
    "en": ["cart is empty", "your cart is empty", "no items", "out of stock",
           "sold out", "unavailable", "no longer available"],
    "de": ["warenkorb ist leer", "ausverkauft", "nicht verfügbar"],
    "tr": ["sepetiniz boş", "stokta yok", "tükendi"],
}

# Aplatir tous les patterns
_ALL_CART_PATTERNS = []
for patterns in EMPTY_CART_PATTERNS.values():
    _ALL_CART_PATTERNS.extend(patterns)


def check_cart_still_valid(page, logger=None) -> Optional[str]:
    """Verifie que le panier est toujours valide (pas vide, pas en rupture).

    Returns:
        Message d'erreur si le panier est invalide, None si OK.
    """
    try:
        body_text = (page.evaluate("document.body.innerText || ''") or "").lower()
    except Exception:
        return None

    for pattern in _ALL_CART_PATTERNS:
        if pattern in body_text:
            if logger:
                logger.write("FATAL", f"Panier invalide: '{pattern}'", "RED")
            return pattern

    # Verifier prix = 0
    try:
        price_selectors = ["[class*='total']", "[class*='order-total']", "[data-testid*='total']", ".cart-total"]
        for sel in price_selectors:
            el = page.query_selector(sel)
            if el:
                text = (el.text_content() or "").strip()
                amounts = re.findall(r'[\d,.]+', text)
                if amounts:
                    amount = amounts[-1].replace(",", ".")
                    try:
                        if float(amount) == 0:
                            if logger:
                                logger.write("FATAL", "Prix total = 0 (panier vide?)", "RED")
                            return "prix_zero"
                    except ValueError:
                        pass
                break
    except Exception:
        pass

    return None


def _check_stock_status(page) -> Optional[str]:
    """Verifie si un produit est en rupture de stock sur la page."""
    stock_patterns = ["rupture de stock", "out of stock", "sold out", "épuisé", "indisponible", "unavailable"]
    try:
        body_text = (page.evaluate("document.body.innerText || ''") or "").lower()
        for pat in stock_patterns:
            if pat in body_text:
                return pat
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────
# #46 - Blocage requetes inutiles
# ─────────────────────────────────────────────────────────

BLOCKED_PATTERNS = [
    "google-analytics.com", "googletagmanager.com", "facebook.com/tr",
    "connect.facebook.net", "hotjar.com", "clarity.ms", "fullstory.com",
    "doubleclick.net", "bat.bing.com", "criteo.com", "adservice.google",
    "pixel.quantserve", "cdn.taboola.com", "amazon-adsystem.com",
    "ads.linkedin.com", "snap.licdn.com", "tiktok.com/i18n",
    "pinterest.com/ct", "sharethis.com", "addthis.com",
]

# Patterns a ne JAMAIS bloquer
ESSENTIAL_PATTERNS = [
    "stripe.com", "adyen.com", "paypal.com", "braintreegateway.com",
    "mollie.com", "checkout.com", "squareup.com", "payline.com",
    "recaptcha", "hcaptcha", "cloudflare",
]


def setup_request_blocking(page, enabled=True, logger=None) -> Dict[str, int]:
    """Configure le blocage des requetes inutiles (analytics, tracking, pub).

    Returns:
        Dict avec compteur de requetes bloquees.
    """
    stats = {"blocked": 0, "allowed": 0}

    if not enabled:
        return stats

    def _route_handler(route):
        url = route.request.url.lower()
        # Ne jamais bloquer les essentiels
        if any(ess in url for ess in ESSENTIAL_PATTERNS):
            stats["allowed"] += 1
            route.continue_()
            return
        # Bloquer les patterns connus
        if any(blk in url for blk in BLOCKED_PATTERNS):
            stats["blocked"] += 1
            route.abort("blockedbyclient")
            return
        stats["allowed"] += 1
        route.continue_()

    try:
        page.route("**/*", _route_handler)
        if logger:
            logger.write("OPT", f"Blocage tracking active ({len(BLOCKED_PATTERNS)} patterns)", "CYAN")
    except Exception as e:
        if logger:
            logger.write("WARN", f"Blocage tracking echoue: {e}", "YELLOW")

    return stats
