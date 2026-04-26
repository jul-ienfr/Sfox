#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Session Utilities Module (P1 items)
Utilitaires de session pour le checkout :
- #33 : Screenshot manager
- #35 : Rapport de fin de run structure
- #53 : Session keepalive pendant attente longue
- #56 : Verification prix avant paiement
- #58 : Selection methode de livraison
"""

import re
import time
import threading
import random
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List

_logger = logging.getLogger("checkout.session_utils")


# ─────────────────────────────────────────────────────────
# #33 - Screenshot manager
# ─────────────────────────────────────────────────────────

class ScreenshotManager:
    """Gestionnaire de screenshots avec limite et rotation."""

    def __init__(self, output_dir: str, site_name: str, max_screenshots: int = 50):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.site_name = site_name
        self.max_screenshots = max_screenshots
        self._count = 0
        self._paths: List[str] = []

    def capture(self, page, event_type: str, logger=None) -> Optional[str]:
        """Capture un screenshot avec nommage structure.

        Returns:
            Chemin du screenshot ou None si limite atteinte.
        """
        if self._count >= self.max_screenshots:
            if logger:
                logger.write("WARN", f"Limite screenshots atteinte ({self.max_screenshots})", "YELLOW")
            return None

        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"{self.site_name}_{timestamp}_{event_type}.png"
        filepath = self.output_dir / filename

        try:
            page.screenshot(path=str(filepath), full_page=True, timeout=5000)
            self._count += 1
            self._paths.append(str(filepath))
            if logger:
                logger.write("SCREENSHOT", f"Capture: {filename}", "CYAN")
            return str(filepath)
        except Exception as e:
            if logger:
                logger.write("WARN", f"Screenshot echoue: {e}", "YELLOW")
            return None

    def on_error(self, page, phase: str, step: str, logger=None) -> Optional[str]:
        """Capture un screenshot sur erreur."""
        return self.capture(page, f"error_{phase}_{step}", logger)

    def on_phase_complete(self, page, phase: str, logger=None) -> Optional[str]:
        """Capture un screenshot en fin de phase."""
        return self.capture(page, f"phase_{phase}_done", logger)

    def cleanup_old(self, keep_last: int = 20):
        """Supprime les anciens screenshots, garde les N derniers."""
        if len(self._paths) <= keep_last:
            return
        to_remove = self._paths[:-keep_last]
        for path in to_remove:
            try:
                Path(path).unlink(missing_ok=True)
            except Exception:
                pass
        self._paths = self._paths[-keep_last:]

    @property
    def count(self) -> int:
        return self._count

    @property
    def paths(self) -> List[str]:
        return list(self._paths)


# ─────────────────────────────────────────────────────────
# #35 - Rapport de fin de run structure
# ─────────────────────────────────────────────────────────

def print_checkout_report(logger, analytics: Dict[str, Any], screenshot_path: str = ""):
    """Affiche un rapport structure en fin de run.

    Args:
        logger: Logger pour l'affichage
        analytics: Dict avec les metriques du run
        screenshot_path: Chemin du dernier screenshot
    """
    if not logger:
        return

    site = analytics.get("site", "unknown")
    status = analytics.get("status", "unknown")
    duration = analytics.get("duration_sec", 0)
    psp = analytics.get("psp", "native")
    phases_done = analytics.get("phases_completed", 0)
    phases_total = analytics.get("phases_total", 0)
    fields_ok = analytics.get("fields_ok", 0)
    fields_failed = analytics.get("fields_failed", 0)
    fields_skipped = analytics.get("fields_skipped", 0)
    fields_healed = analytics.get("fields_healed", 0)
    retries = analytics.get("retries", 0)
    js_errors = analytics.get("js_errors", 0)
    order_id = analytics.get("order_id", "")

    color = "GREEN" if status == "success" else "RED"

    logger.write("===", "=" * 50, color)
    logger.write("===", f"RAPPORT CHECKOUT - {site}", color)
    logger.write("===", "=" * 50, color)
    logger.write(">>>", f"Statut      : {status.upper()}", color)
    logger.write(">>>", f"Duree       : {duration:.1f}s", "CYAN")
    logger.write(">>>", f"PSP         : {psp}", "CYAN")
    logger.write(">>>", f"Phases      : {phases_done}/{phases_total}", "CYAN")
    logger.write(">>>", f"Champs OK   : {fields_ok}", "GREEN")
    if fields_failed > 0:
        logger.write(">>>", f"Champs FAIL : {fields_failed}", "RED")
    if fields_skipped > 0:
        logger.write(">>>", f"Champs SKIP : {fields_skipped}", "YELLOW")
    if fields_healed > 0:
        logger.write(">>>", f"Selecteurs healed : {fields_healed}", "YELLOW")
    if retries > 0:
        logger.write(">>>", f"Retries     : {retries}", "YELLOW")
    if js_errors > 0:
        logger.write(">>>", f"Erreurs JS  : {js_errors}", "YELLOW")
    if order_id:
        logger.write(">>>", f"Commande    : #{order_id}", "GREEN")
    if screenshot_path:
        logger.write(">>>", f"Screenshot  : {screenshot_path}", "CYAN")
    logger.write("===", "=" * 50, color)


# ─────────────────────────────────────────────────────────
# #53 - Session keepalive pendant attente longue
# ─────────────────────────────────────────────────────────

class SessionKeepAlive:
    """Thread daemon qui maintient la session active pendant les attentes longues."""

    def __init__(self, page, interval_sec: int = 90, logger=None):
        self.page = page
        self.interval = interval_sec
        self.logger = logger
        self._stop_event = threading.Event()
        self._thread = None

    def start(self):
        """Demarre le keepalive."""
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        if self.logger:
            self.logger.write("KEEPALIVE", f"Session keepalive active (interval={self.interval}s)", "CYAN")

    def stop(self):
        """Arrete le keepalive."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)
        self._thread = None

    def _run(self):
        while not self._stop_event.wait(self.interval):
            try:
                self._ping()
            except Exception:
                pass

    def _ping(self):
        """Micro-interaction pour maintenir la session."""
        try:
            # Mouvement souris aleatoire
            self.page.mouse.move(
                random.randint(100, 800),
                random.randint(100, 600)
            )
        except Exception:
            pass


# ─────────────────────────────────────────────────────────
# #56 - Verification prix avant paiement
# ─────────────────────────────────────────────────────────

PRICE_SELECTORS = [
    "[class*='total']", "[class*='order-total']", "[class*='grand-total']",
    "[data-testid*='total']", ".cart-total", ".summary-total",
    "#order-total", ".checkout-total", "[class*='amount-total']",
]


def verify_price_before_payment(page, config: Dict[str, Any], logger=None) -> Dict[str, Any]:
    """Verifie le prix total avant de valider le paiement.

    Returns:
        {"ok": bool, "price": str, "reason": str}
    """
    result = {"ok": True, "price": "", "reason": ""}

    expected_range = config.get("settings", {}).get("expected_price_range", {})
    min_price = expected_range.get("min", 0)
    max_price = expected_range.get("max", 99999)

    # Chercher le prix total
    for sel in PRICE_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                text = (el.text_content() or "").strip()
                # Extraire les nombres
                amounts = re.findall(r'[\d]+[.,]?\d*', text.replace(" ", ""))
                if amounts:
                    price_str = amounts[-1].replace(",", ".")
                    try:
                        price = float(price_str)
                        result["price"] = f"{price:.2f}"

                        if price < min_price:
                            result["ok"] = False
                            result["reason"] = f"Prix {price:.2f} < min {min_price}"
                        elif price > max_price:
                            result["ok"] = False
                            result["reason"] = f"Prix {price:.2f} > max {max_price}"

                        if logger:
                            if result["ok"]:
                                logger.write("PRICE", f"Prix verifie: {price:.2f}", "GREEN")
                            else:
                                logger.write("PRICE", f"Prix hors limites: {result['reason']}", "RED")
                        return result
                    except ValueError:
                        continue
        except Exception:
            continue

    result["reason"] = "prix_non_trouve"
    if logger:
        logger.write("WARN", "Prix non trouve sur la page", "YELLOW")
    return result


# ─────────────────────────────────────────────────────────
# #58 - Selection methode de livraison
# ─────────────────────────────────────────────────────────

SHIPPING_METHOD_SELECTORS = [
    "input[type='radio'][name*='shipping']",
    "input[type='radio'][name*='livraison']",
    "input[type='radio'][name*='delivery']",
    "[class*='shipping-method'] input[type='radio']",
    "[class*='delivery-option'] input[type='radio']",
    ".shipping-option input[type='radio']",
]

SHIPPING_PREFERENCE_ORDER = ["standard", "economy", "economique", "relay", "relais", "express", "priority"]


def select_shipping_method(page, config: Dict[str, Any], logger=None) -> bool:
    """Selectionne la methode de livraison selon la preference.

    Priority:
    1. Config explicite (shipping_method_preference)
    2. Preference par type (standard > economy > relay > express)
    3. Premiere option disponible

    Returns:
        True si une methode a ete selectionnee.
    """
    preference = config.get("settings", {}).get("shipping_method_preference", "")

    # Chercher les radio buttons de livraison
    for sel in SHIPPING_METHOD_SELECTORS:
        try:
            options = page.query_selector_all(sel)
            if not options:
                continue

            if len(options) == 1:
                # Une seule option : la selectionner
                if not options[0].is_checked():
                    options[0].click(timeout=2000)
                    if logger:
                        logger.write("SHIP", "Methode de livraison unique selectionnee", "GREEN")
                return True

            # Preference explicite
            if preference:
                for opt in options:
                    try:
                        label_text = opt.evaluate("el => { const l = el.labels?.[0] || el.closest('label'); return l ? l.textContent : ''; }") or ""
                        opt_val = opt.get_attribute("value") or ""
                        if preference.lower() in label_text.lower() or preference.lower() in opt_val.lower():
                            opt.click(timeout=2000)
                            if logger:
                                logger.write("SHIP", f"Livraison selectionnee: {label_text[:40]}", "GREEN")
                            return True
                    except Exception:
                        continue

            # Preference par ordre
            for pref in SHIPPING_PREFERENCE_ORDER:
                for opt in options:
                    try:
                        label_text = opt.evaluate("el => { const l = el.labels?.[0] || el.closest('label'); return l ? l.textContent : ''; }") or ""
                        if pref in label_text.lower():
                            opt.click(timeout=2000)
                            if logger:
                                logger.write("SHIP", f"Livraison auto: {label_text[:40]}", "GREEN")
                            return True
                    except Exception:
                        continue

            # Fallback : premiere option
            try:
                if not options[0].is_checked():
                    options[0].click(timeout=2000)
                if logger:
                    logger.write("SHIP", "Premiere methode de livraison selectionnee (fallback)", "YELLOW")
                return True
            except Exception:
                pass

        except Exception:
            continue

    return False
