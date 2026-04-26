#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Advanced Checkout Module (P1 items)
Fonctionnalites avancees pour le checkout :
- #29 : Machine a etats checkout
- #51 : Address autocomplete (Google Places / Algolia)
- #63 : BIN-to-PSP routing intelligent
- #64 : Iframe orchestration par PSP
"""

import re
import json
import time
import random
import logging
from enum import Enum
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

_logger = logging.getLogger("checkout.advanced")


# ─────────────────────────────────────────────────────────
# #29 - Machine a etats checkout
# ─────────────────────────────────────────────────────────

class CheckoutState(Enum):
    INIT = "init"
    CART = "cart"
    SHIPPING_INFO = "shipping_info"
    SHIPPING_METHOD = "shipping_method"
    BILLING_INFO = "billing_info"
    PAYMENT = "payment"
    REVIEW = "review"
    CONFIRM = "confirm"
    SUCCESS = "success"
    FAILED = "failed"


# Transitions autorisees
TRANSITIONS = {
    CheckoutState.INIT: [CheckoutState.CART, CheckoutState.SHIPPING_INFO],
    CheckoutState.CART: [CheckoutState.SHIPPING_INFO, CheckoutState.PAYMENT],
    CheckoutState.SHIPPING_INFO: [CheckoutState.SHIPPING_METHOD, CheckoutState.BILLING_INFO, CheckoutState.PAYMENT],
    CheckoutState.SHIPPING_METHOD: [CheckoutState.BILLING_INFO, CheckoutState.PAYMENT],
    CheckoutState.BILLING_INFO: [CheckoutState.PAYMENT, CheckoutState.REVIEW],
    CheckoutState.PAYMENT: [CheckoutState.REVIEW, CheckoutState.CONFIRM, CheckoutState.SUCCESS, CheckoutState.FAILED],
    CheckoutState.REVIEW: [CheckoutState.CONFIRM, CheckoutState.PAYMENT],
    CheckoutState.CONFIRM: [CheckoutState.SUCCESS, CheckoutState.FAILED],
}

# Mapping phase_N -> CheckoutState
_PHASE_TO_STATE = {
    "phase_1": CheckoutState.CART,
    "phase_2": CheckoutState.SHIPPING_INFO,
    "phase_3": CheckoutState.SHIPPING_METHOD,
    "phase_4": CheckoutState.BILLING_INFO,
    "phase_5": CheckoutState.PAYMENT,
    "phase_review": CheckoutState.REVIEW,
    "phase_payment": CheckoutState.PAYMENT,
    "phase_shipping": CheckoutState.SHIPPING_METHOD,
    "phase_livraison": CheckoutState.SHIPPING_METHOD,
}

# Selecteurs pour detecter la phase active
_STATE_DETECT_SELECTORS = {
    CheckoutState.CART: [
        "[class*='cart']", "#cart", ".basket", "[class*='basket']",
        "[data-testid*='cart']",
    ],
    CheckoutState.SHIPPING_INFO: [
        "input[name*='shipping'][name*='address']", "input[name*='livraison']",
        "#shipping-address", "[class*='shipping-form']",
        "input[name*='address_1']", "#checkout-address",
    ],
    CheckoutState.SHIPPING_METHOD: [
        "input[type='radio'][name*='shipping']", "input[type='radio'][name*='delivery']",
        "[class*='shipping-method']", "[class*='delivery-option']",
    ],
    CheckoutState.BILLING_INFO: [
        "input[name*='billing']", "#billing-address",
        "[class*='billing-form']",
    ],
    CheckoutState.PAYMENT: [
        "input[name*='card']", "iframe[name*='Stripe']", "[class*='payment-form']",
        ".adyen-checkout", "[data-testid*='payment']",
        "input[name*='cc_number']", "#card-number",
    ],
    CheckoutState.REVIEW: [
        "[class*='order-review']", "[class*='review-order']",
        "#order-review", "[class*='summary']",
    ],
    CheckoutState.SUCCESS: [
        "[class*='order-confirmation']", "[class*='thank']",
        "#order-confirmation", ".checkout-success",
    ],
}


class CheckoutStateMachine:
    """Machine a etats pour le flux checkout."""

    def __init__(self, config: Dict[str, Any] = None):
        self.state = CheckoutState.INIT
        self.history: List[CheckoutState] = []
        self.config = config or {}

    def can_transition(self, target: CheckoutState) -> bool:
        allowed = TRANSITIONS.get(self.state, [])
        return target in allowed

    def transition(self, target: CheckoutState, logger=None) -> bool:
        """Transition vers un nouvel etat.

        Returns:
            True si la transition est valide et effectuee.
        """
        if not self.can_transition(target):
            if logger:
                logger.write("STATE", f"Transition invalide: {self.state.value} -> {target.value}", "RED")
            return False
        self.history.append(self.state)
        self.state = target
        if logger:
            logger.write("STATE", f"{self.history[-1].value} -> {target.value}", "CYAN")
        return True

    def transition_for_phase(self, phase_name: str, logger=None) -> bool:
        """Transition basee sur le nom de phase (phase_1, phase_2, etc.)."""
        target = _PHASE_TO_STATE.get(phase_name)
        if not target:
            return True  # Phase inconnue, ne pas bloquer
        if target == self.state:
            return True  # Deja dans le bon etat
        # Permettre les sauts si la transition directe est invalide
        if not self.can_transition(target):
            # Essayer de sauter des etats intermediaires
            self.history.append(self.state)
            self.state = target
            if logger:
                logger.write("STATE", f"Saut direct vers {target.value} (phase={phase_name})", "YELLOW")
            return True
        return self.transition(target, logger=logger)

    def detect_current_state(self, page, logger=None) -> CheckoutState:
        """Detecte l'etat actuel en analysant le DOM."""
        # Verifier en ordre inverse (succes d'abord, puis payment, etc.)
        check_order = [
            CheckoutState.SUCCESS, CheckoutState.PAYMENT,
            CheckoutState.REVIEW, CheckoutState.BILLING_INFO,
            CheckoutState.SHIPPING_METHOD, CheckoutState.SHIPPING_INFO,
            CheckoutState.CART,
        ]
        for state in check_order:
            selectors = _STATE_DETECT_SELECTORS.get(state, [])
            for sel in selectors:
                try:
                    if page.query_selector(sel):
                        if state != self.state and logger:
                            logger.write("STATE", f"Etat detecte: {state.value} (via {sel[:40]})", "CYAN")
                        return state
                except Exception:
                    continue
        return self.state

    def handle_billing_same_as_shipping(self, page, logger=None) -> bool:
        """Gere le cas 'meme adresse de facturation' -> skip billing."""
        selectors = [
            "[name*='billing_same']", "[id*='same_as_shipping']",
            "[name*='same_address']", "[id*='bill_to_same']",
            "input[name*='ShipToBillAddr']",
        ]
        for sel in selectors:
            try:
                cb = page.query_selector(sel)
                if cb and cb.is_checked():
                    if logger:
                        logger.write("STATE", "Facturation = livraison, skip billing", "CYAN")
                    return True
            except Exception:
                continue
        return False

    @property
    def is_terminal(self) -> bool:
        return self.state in (CheckoutState.SUCCESS, CheckoutState.FAILED)

    def get_progress(self) -> Dict[str, Any]:
        """Retourne les metriques de progression."""
        all_states = list(CheckoutState)
        current_idx = all_states.index(self.state) if self.state in all_states else 0
        return {
            "state": self.state.value,
            "progress_pct": int((current_idx / max(len(all_states) - 1, 1)) * 100),
            "phases_done": len(self.history),
            "history": [s.value for s in self.history],
        }


# ─────────────────────────────────────────────────────────
# #51 - Address autocomplete (Google Places / Algolia)
# ─────────────────────────────────────────────────────────

AUTOCOMPLETE_DROPDOWN_SELECTORS = {
    "google_places": {
        "container": ".pac-container",
        "item": ".pac-item",
        "detect": "script[src*='maps.googleapis.com/maps/api/js']",
    },
    "algolia": {
        "container": ".ap-suggestions",
        "item": ".ap-suggestion",
        "detect": "script[src*='places.js'], script[src*='algoliasdk']",
    },
    "mapbox": {
        "container": ".mapboxgl-ctrl-geocoder--result",
        "item": ".mapboxgl-ctrl-geocoder--suggestion",
        "detect": "script[src*='mapbox']",
    },
    "generic": {
        "container": "[class*='autocomplete-list'], [class*='suggestions'], [role='listbox']",
        "item": "[class*='autocomplete-item'], [class*='suggestion'], [role='option']",
    },
}


def detect_autocomplete_provider(page) -> Optional[str]:
    """Detecte quel provider d'autocomplete est charge sur la page."""
    for provider, selectors in AUTOCOMPLETE_DROPDOWN_SELECTORS.items():
        if "detect" in selectors:
            try:
                if page.query_selector(selectors["detect"]):
                    return provider
            except Exception:
                continue
    return None


def handle_address_autocomplete(page, element, value: str, logger=None) -> bool:
    """Gere l'autocomplete adresse : saisir, attendre le dropdown, selectionner.

    Returns:
        True si une suggestion a ete selectionnee, False si remplissage normal.
    """
    try:
        element.click(timeout=2000)
    except Exception:
        return False

    # Taper les premiers mots pour declencher l'autocomplete
    words = value.split()
    partial = " ".join(words[:3]) if len(words) > 3 else value
    try:
        element.fill("")
        element.type(partial, delay=random.randint(60, 100))
    except Exception:
        return False

    # Attendre l'apparition du dropdown
    time.sleep(1.5)

    # Chercher le dropdown autocomplete
    for provider, selectors in AUTOCOMPLETE_DROPDOWN_SELECTORS.items():
        try:
            container = page.query_selector(selectors["container"])
            if container and container.is_visible():
                if logger:
                    logger.write("AUTOCOMPLETE", f"Dropdown {provider} detecte", "CYAN")
                # Selectionner la premiere suggestion
                first_item = page.query_selector(selectors["item"])
                if first_item and first_item.is_visible():
                    time.sleep(random.uniform(0.2, 0.4))
                    first_item.click(timeout=2000)
                    time.sleep(0.8)
                    if logger:
                        logger.write("AUTOCOMPLETE", "Premiere suggestion selectionnee", "GREEN")
                    return True
                # Fallback : fleche bas + Enter
                page.keyboard.press("ArrowDown")
                time.sleep(0.2)
                page.keyboard.press("Enter")
                time.sleep(0.8)
                if logger:
                    logger.write("AUTOCOMPLETE", "Suggestion selectionnee (ArrowDown+Enter)", "GREEN")
                return True
        except Exception:
            continue

    # Pas d'autocomplete detecte
    return False


def is_autocomplete_field(field_name: str, s_data: Dict[str, Any]) -> bool:
    """Determine si un champ est un champ d'adresse avec autocomplete."""
    if s_data.get("autocomplete_aware", False):
        return True
    address_patterns = ["address", "adresse", "street", "rue", "address_1", "address1"]
    fname = field_name.lower()
    return any(p in fname for p in address_patterns)


# ─────────────────────────────────────────────────────────
# #63 - BIN-to-PSP routing intelligent
# ─────────────────────────────────────────────────────────

class BINRouter:
    """Utilise le BIN de la carte pour optimiser le routage PSP."""

    def __init__(self, matrix_path: str = "data/bin_psp_matrix.json"):
        self._matrix: Dict[str, Any] = {}
        try:
            p = Path(matrix_path)
            if p.exists():
                with open(p, "r", encoding="utf-8") as f:
                    self._matrix = json.load(f)
        except Exception:
            pass

    @property
    def is_loaded(self) -> bool:
        return bool(self._matrix)

    def get_bin(self, card_number: str) -> str:
        """Extrait le BIN (6 premiers chiffres) d'un numero de carte."""
        digits = re.sub(r'\D', '', str(card_number))
        return digits[:6] if len(digits) >= 6 else ""

    def get_best_psp(self, card_number: str, available_psps: List[str] = None) -> Optional[Dict[str, Any]]:
        """Retourne le PSP optimal pour ce BIN.

        Returns:
            {"psp": str, "success_rate": float, "avg_time_ms": int} ou None
        """
        bin_prefix = self.get_bin(card_number)
        if not bin_prefix or not self._matrix:
            return None

        bin_data = self._matrix.get(bin_prefix, {})
        psp_rates = bin_data.get("psp_success_rates", {})
        if not psp_rates:
            return None

        best = None
        best_rate = -1
        for psp_name, data in psp_rates.items():
            if available_psps and psp_name not in available_psps:
                continue
            rate = data.get("success_rate", 0) if isinstance(data, dict) else float(data)
            if rate > best_rate:
                best_rate = rate
                avg_time = data.get("avg_time_ms", 0) if isinstance(data, dict) else 0
                best = {"psp": psp_name, "success_rate": rate, "avg_time_ms": avg_time}
        return best

    def get_3ds_behavior(self, card_number: str) -> str:
        """Retourne le comportement 3DS attendu pour ce BIN.

        Returns:
            'no_challenge' | 'sometimes_challenge' | 'always_challenge' | 'unknown'
        """
        bin_prefix = self.get_bin(card_number)
        if not bin_prefix or not self._matrix:
            return "unknown"
        bin_data = self._matrix.get(bin_prefix, {})
        return bin_data.get("3ds_behavior", "unknown")

    def expects_3ds(self, card_number: str) -> bool:
        """Retourne True si le BIN declenche probablement un challenge 3DS."""
        behavior = self.get_3ds_behavior(card_number)
        return behavior in ("always_challenge", "sometimes_challenge")


# ─────────────────────────────────────────────────────────
# #64 - Iframe orchestration par PSP
# ─────────────────────────────────────────────────────────

PSP_IFRAME_LAYOUTS = {
    "stripe_elements": {
        "detect": "iframe[name*='__privateStripeFrame']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "card-number", "input": "input[name='cardnumber']"},
            {"name": "expiry", "iframe_pattern": "card-expiry", "input": "input[name='exp-date']"},
            {"name": "cvc", "iframe_pattern": "card-cvc", "input": "input[name='cvc']"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 300,
    },
    "stripe_card_element": {
        "detect": "iframe[src*='elements-inner-card']",
        "fields": [
            {"name": "card_all", "iframe_pattern": "elements-inner-card",
             "input": "input[name='cardnumber']", "tab_between": True},
        ],
        "fill_order": ["card_all"],
    },
    "mollie_components": {
        "detect": "div[data-testid*='mollie-container'] iframe",
        "fields": [
            {"name": "card_number", "iframe_pattern": "cardNumber", "input": "input"},
            {"name": "card_holder", "iframe_pattern": "cardHolder", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiryDate", "input": "input"},
            {"name": "cvc", "iframe_pattern": "verificationCode", "input": "input"},
        ],
        "fill_order": ["card_number", "card_holder", "expiry", "cvc"],
        "inter_field_delay_ms": 400,
    },
    "braintree_hosted": {
        "detect": "iframe[id*='braintree-hosted-field']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "number", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiration", "input": "input"},
            {"name": "cvc", "iframe_pattern": "cvv", "input": "input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 350,
    },
    "adyen_web_components": {
        "detect": ".adyen-checkout__card",
        "uses_iframes": False,
        "fields": [
            {"name": "card_number", "selector": ".adyen-checkout__card__cardNumber__input input"},
            {"name": "expiry", "selector": ".adyen-checkout__card__exp-date__input input"},
            {"name": "cvc", "selector": ".adyen-checkout__card__cvc__input input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
    },
    "paypal_hosted_fields": {
        "detect": "iframe[title*='PayPal'], [data-funding-source='card']",
        "needs_activation": True,
        "activation_selector": "[data-funding-source='card']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "card-number", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiration-date", "input": "input"},
            {"name": "cvc", "iframe_pattern": "cvv", "input": "input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 500,
    },
}


def detect_psp_iframe_layout(page, logger=None) -> Tuple[Optional[str], Optional[Dict]]:
    """Detecte automatiquement le layout d'iframes PSP sur la page.

    Returns:
        (layout_name, layout_dict) ou (None, None)
    """
    for layout_name, layout in PSP_IFRAME_LAYOUTS.items():
        detect_sel = layout["detect"]
        try:
            el = page.query_selector(detect_sel)
            if el:
                if logger:
                    logger.write("PSP_IFRAME", f"Layout detecte: {layout_name}", "CYAN")
                return layout_name, layout
        except Exception:
            continue
    return None, None


def fill_psp_card_fields(page, card_data: Dict[str, str], layout: Dict[str, Any], logger=None) -> Dict[str, bool]:
    """Remplit les champs carte en suivant le layout PSP detecte.

    Args:
        page: Page Playwright
        card_data: {"card_number": "...", "card_name": "...", "card_expiry": "...", "card_cvc": "..."}
        layout: Layout PSP depuis PSP_IFRAME_LAYOUTS

    Returns:
        Dict {field_name: success} pour chaque champ.
    """
    results: Dict[str, bool] = {}

    # Activation si necessaire (ex: PayPal "Debit or Credit Card")
    if layout.get("needs_activation"):
        try:
            btn = page.query_selector(layout["activation_selector"])
            if btn and btn.is_visible():
                btn.click(timeout=3000)
                time.sleep(2.0)
                if logger:
                    logger.write("PSP_IFRAME", "Activation du formulaire carte", "CYAN")
        except Exception:
            pass

    card_values = {
        "card_number": card_data.get("card_number", ""),
        "card_holder": card_data.get("card_name", ""),
        "expiry": card_data.get("card_expiry", ""),
        "cvc": card_data.get("card_cvc", ""),
        "card_all": card_data.get("card_number", ""),
    }

    uses_iframes = layout.get("uses_iframes", True)

    for field_name in layout.get("fill_order", []):
        field = next((f for f in layout["fields"] if f["name"] == field_name), None)
        if not field:
            continue

        value = card_values.get(field_name, "")
        if not value:
            results[field_name] = False
            continue

        success = False

        if uses_iframes and "iframe_pattern" in field:
            success = _fill_iframe_field(page, field, value, logger)
        else:
            success = _fill_direct_field(page, field, value, logger)

        # Stripe card_all : envoyer Tab entre numero, expiry, cvc
        if field.get("tab_between") and success:
            _fill_stripe_single_element(page, card_data, logger)

        results[field_name] = success

        # Delai inter-champs
        delay = layout.get("inter_field_delay_ms", 200)
        time.sleep((delay + random.randint(0, 150)) / 1000.0)

    return results


def _fill_iframe_field(page, field: Dict, value: str, logger=None) -> bool:
    """Remplit un champ dans une iframe PSP."""
    pattern = field["iframe_pattern"]
    try:
        iframes = page.query_selector_all("iframe")
        target_frame = None
        for iframe in iframes:
            src = iframe.get_attribute("src") or ""
            name = iframe.get_attribute("name") or ""
            iframe_id = iframe.get_attribute("id") or ""
            if pattern in src or pattern in name or pattern in iframe_id:
                try:
                    iframe.scroll_into_view_if_needed()
                except Exception:
                    pass
                time.sleep(0.2)
                # Trouver la frame Playwright
                iframe_name = iframe.get_attribute("name")
                if iframe_name:
                    target_frame = page.frame(name=iframe_name)
                if not target_frame:
                    for f in page.frames:
                        f_url = f.url or ""
                        f_name = f.name or ""
                        if pattern in f_url or pattern in f_name:
                            target_frame = f
                            break
                break

        if target_frame:
            inp = target_frame.locator(field["input"])
            # #54 - Iframe focus : cliquer et verifier le focus avec retry
            _input_sel = field["input"]
            for _focus_attempt in range(3):
                inp.click(timeout=3000)
                time.sleep(0.15)
                try:
                    _has_focus = target_frame.evaluate(
                        f"() => document.activeElement?.matches('{_input_sel}')"
                    )
                    if _has_focus:
                        break
                except Exception:
                    pass
                time.sleep(0.3)
            for char in value:
                page.keyboard.type(char, delay=random.randint(50, 120))
            if logger:
                logger.write("PSP_IFRAME", f"{field['name']}: OK (iframe)", "GREEN")
            return True
        else:
            if logger:
                logger.write("PSP_IFRAME", f"{field['name']}: iframe introuvable ({pattern})", "RED")
    except Exception as e:
        if logger:
            logger.write("PSP_IFRAME", f"{field['name']}: erreur iframe: {e}", "RED")
    return False


def _fill_direct_field(page, field: Dict, value: str, logger=None) -> bool:
    """Remplit un champ direct (web component, pas iframe)."""
    sel = field.get("selector", field.get("input", ""))
    try:
        inp = page.query_selector(sel)
        if inp:
            inp.click(timeout=2000)
            time.sleep(0.1)
            inp.fill(value)
            if logger:
                logger.write("PSP_IFRAME", f"{field['name']}: OK (direct)", "GREEN")
            return True
        else:
            if logger:
                logger.write("PSP_IFRAME", f"{field['name']}: element introuvable ({sel[:40]})", "RED")
    except Exception as e:
        if logger:
            logger.write("PSP_IFRAME", f"{field['name']}: erreur direct: {e}", "RED")
    return False


def _fill_stripe_single_element(page, card_data: Dict[str, str], logger=None):
    """Stripe single card element : Tab entre card_number, expiry, cvc."""
    try:
        # Apres card_number, Tab vers expiry
        page.keyboard.press("Tab")
        time.sleep(0.3)
        expiry = card_data.get("card_expiry", "")
        if expiry:
            for char in expiry:
                page.keyboard.type(char, delay=random.randint(50, 100))
        # Tab vers CVC
        page.keyboard.press("Tab")
        time.sleep(0.3)
        cvc = card_data.get("card_cvc", "")
        if cvc:
            for char in cvc:
                page.keyboard.type(char, delay=random.randint(50, 100))
        if logger:
            logger.write("PSP_IFRAME", "Stripe single element: expiry+cvc via Tab", "GREEN")
    except Exception as e:
        if logger:
            logger.write("PSP_IFRAME", f"Stripe single element Tab error: {e}", "YELLOW")
