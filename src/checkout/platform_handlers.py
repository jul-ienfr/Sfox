#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Platform Handlers & Payment Method Selection (P1 items)
Gestion specifique par plateforme et selection methode de paiement :
- #65 : Payment method auto-selection
- #68 : Shopify-specific handling
- #69 : PrestaShop-specific handling
"""

import re
import time
import logging
from typing import Optional, Dict, Any, List

_logger = logging.getLogger("checkout.platform_handlers")


# ─────────────────────────────────────────────────────────
# #65 - Payment method auto-selection
# ─────────────────────────────────────────────────────────

PAYMENT_METHOD_SELECTORS = {
    "card": {
        "detect": [
            "input[value='card']", "input[value='credit_card']", "input[value='cc']",
            "[data-payment-method='card']", "[class*='payment-card']",
            "label[for*='card']", "label[for*='credit']",
            "input[value='credit-card']", "input[value='creditcard']",
        ],
    },
    "paypal": {
        "detect": [
            "input[value='paypal']", "[data-payment-method='paypal']",
            "[class*='paypal']", "label[for*='paypal']",
            "[data-funding-source='paypal']",
        ],
    },
    "apple_pay": {
        "detect": [
            "input[value='apple_pay']", "[data-payment-method='apple_pay']",
            ".apple-pay-button", "[class*='apple-pay']",
            "[data-pay-button='apple_pay']",
        ],
    },
    "google_pay": {
        "detect": [
            "input[value='google_pay']", "[data-payment-method='google_pay']",
            ".gpay-button", "[class*='google-pay']",
            "[data-pay-button='google_pay']",
        ],
    },
    "klarna": {
        "detect": [
            "input[value='klarna']", "[data-payment-method='klarna']",
            "[class*='klarna']", "label[for*='klarna']",
        ],
    },
    "ideal": {
        "detect": [
            "input[value='ideal']", "[data-payment-method='ideal']",
            "[class*='ideal']", "label[for*='ideal']",
        ],
    },
    "bancontact": {
        "detect": [
            "input[value='bancontact']", "[data-payment-method='bancontact']",
            "[class*='bancontact']",
        ],
    },
}

# Ordre de fallback quand aucune preference n'est configuree
_PAYMENT_METHOD_FALLBACK_ORDER = ["card", "paypal", "ideal", "bancontact", "klarna"]


def detect_available_payment_methods(page, logger=None) -> List[str]:
    """Detecte les methodes de paiement disponibles sur la page.

    Returns:
        Liste des noms de methodes detectees (ex: ["card", "paypal"])
    """
    available = []
    for method_name, config in PAYMENT_METHOD_SELECTORS.items():
        for sel in config["detect"]:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    available.append(method_name)
                    break
            except Exception:
                continue
    if logger:
        logger.write("PAYMENT", f"Methodes disponibles: {', '.join(available) or 'aucune detectee'}", "CYAN")
    return available


def select_payment_method(page, config: Dict[str, Any], logger=None) -> Optional[str]:
    """Selectionne la methode de paiement preferee parmi celles disponibles.

    Priority:
    1. Config explicite (payment_methods.preferred)
    2. Fallback order (card > paypal > ideal > bancontact > klarna)

    Returns:
        Nom de la methode selectionnee ou None.
    """
    preferred = config.get("payment_methods", {}).get("preferred", "card")
    order = [preferred] + [m for m in _PAYMENT_METHOD_FALLBACK_ORDER if m != preferred]

    for method in order:
        selectors = PAYMENT_METHOD_SELECTORS.get(method, {})
        for sel in selectors.get("detect", []):
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    el.click(timeout=2000)
                    time.sleep(0.5)
                    if logger:
                        logger.write("PAYMENT", f"Methode selectionnee: {method}", "GREEN")
                    return method
            except Exception:
                continue

    if logger:
        logger.write("PAYMENT", "Aucune methode selectionnee, formulaire par defaut", "YELLOW")
    return None


# ─────────────────────────────────────────────────────────
# #68 - Shopify-specific handling
# ─────────────────────────────────────────────────────────

class ShopifyHandler:
    """Gestion specifique du checkout Shopify."""

    def __init__(self, page, logger=None):
        self.page = page
        self.logger = logger

    def detect_checkout_version(self) -> str:
        """Detecte la version du checkout Shopify.

        Returns:
            'v2_extensibility' | 'v1_liquid' | 'shop_pay' | 'unknown'
        """
        try:
            return self.page.evaluate("""() => {
                if (document.querySelector('[id="checkout-main"]') ||
                    document.querySelector('[data-shopify-checkout]')) {
                    return 'v2_extensibility';
                }
                if (document.querySelector('.step__footer') ||
                    document.querySelector('[data-step]')) {
                    return 'v1_liquid';
                }
                if (document.querySelector('[data-shop-pay]') ||
                    window.location.href.includes('shop.app')) {
                    return 'shop_pay';
                }
                return 'unknown';
            }""")
        except Exception:
            return "unknown"

    def handle_cart_drawer(self) -> bool:
        """Gere le cart drawer (panier lateral) au lieu de la page /cart.

        Returns:
            True si le checkout a ete lance depuis le drawer.
        """
        drawer_selectors = [
            "#CartDrawer", "[class*='cart-drawer']", "[class*='mini-cart']",
            "[data-cart-drawer]", "[class*='slide-cart']",
        ]
        for sel in drawer_selectors:
            try:
                drawer = self.page.query_selector(sel)
                if drawer and drawer.is_visible():
                    checkout_btn = drawer.query_selector(
                        "a[href*='checkout'], button[name='checkout'], [class*='checkout']"
                    )
                    if checkout_btn and checkout_btn.is_visible():
                        checkout_btn.click(timeout=3000)
                        if self.logger:
                            self.logger.write("SHOPIFY", "Checkout depuis cart drawer", "GREEN")
                        time.sleep(2.0)
                        return True
            except Exception:
                continue
        return False

    def handle_discount_code(self, code: str) -> bool:
        """Applique un code de reduction Shopify.

        Returns:
            True si le code a ete applique.
        """
        discount_selectors = [
            "#discount-code", "input[name='discount']",
            "[data-discount-field]", "#checkout_reduction_code",
        ]
        for sel in discount_selectors:
            try:
                field = self.page.query_selector(sel)
                if field and field.is_visible():
                    field.fill(code)
                    apply_btn = self.page.query_selector(
                        "button[class*='discount'], [data-discount-apply], button[aria-label*='Apply']"
                    )
                    if apply_btn:
                        apply_btn.click(timeout=2000)
                        time.sleep(2.0)
                    if self.logger:
                        self.logger.write("SHOPIFY", f"Code promo applique: {code}", "GREEN")
                    return True
            except Exception:
                continue
        return False

    def handle_express_checkout(self) -> List[str]:
        """Detecte les options de checkout express disponibles.

        Returns:
            Liste des methodes express disponibles (ex: ["shop_pay", "apple_pay"])
        """
        available = []
        express_checks = {
            "shop_pay": "[data-pay-button='shop_pay'], [class*='shop-pay']",
            "apple_pay": "[data-pay-button='apple_pay'], .apple-pay-button",
            "google_pay": "[data-pay-button='google_pay'], .gpay-button",
        }
        for method, sel in express_checks.items():
            try:
                if self.page.query_selector(sel):
                    available.append(method)
            except Exception:
                continue
        if self.logger and available:
            self.logger.write("SHOPIFY", f"Express checkout: {', '.join(available)}", "CYAN")
        return available

    def wait_for_section_transition(self, target_section: str, timeout_ms: int = 10000) -> bool:
        """Attend la transition AJAX entre les sections du checkout Shopify.

        Args:
            target_section: 'information' | 'shipping' | 'payment'

        Returns:
            True si la section cible est visible.
        """
        section_selectors = {
            "information": "[data-step='contact_information']",
            "shipping": "[data-step='shipping_method']",
            "payment": "[data-step='payment_method']",
        }
        sel = section_selectors.get(target_section, "")
        if sel:
            try:
                self.page.wait_for_selector(sel, state="visible", timeout=timeout_ms)
                if self.logger:
                    self.logger.write("SHOPIFY", f"Section '{target_section}' chargee", "GREEN")
                return True
            except Exception:
                if self.logger:
                    self.logger.write("SHOPIFY", f"Timeout transition vers {target_section}", "YELLOW")
        return False

    @staticmethod
    def is_shopify(page) -> bool:
        """Detecte si le site utilise Shopify."""
        try:
            return page.evaluate("""() => {
                return !!(window.Shopify || document.querySelector('meta[name="shopify-checkout-api-token"]') ||
                         document.querySelector('link[href*="cdn.shopify.com"]'));
            }""")
        except Exception:
            return False


# ─────────────────────────────────────────────────────────
# #69 - PrestaShop-specific handling
# ─────────────────────────────────────────────────────────

class PrestaShopHandler:
    """Gestion specifique du checkout PrestaShop."""

    def __init__(self, page, logger=None):
        self.page = page
        self.logger = logger

    def detect_version(self) -> str:
        """Detecte la version PrestaShop.

        Returns:
            '8.x' | '1.7' | '1.6' | '1.7_modern' | 'unknown'
        """
        try:
            return self.page.evaluate("""() => {
                if (window.PrestaShop) {
                    const v = window.PrestaShop.prestashop_version || '';
                    if (v.startsWith('8.')) return '8.x';
                    if (v.startsWith('1.7')) return '1.7';
                    if (v.startsWith('1.6')) return '1.6';
                    return v || '1.7_inferred';
                }
                if (window.prestashop) return '1.7_modern';
                if (document.querySelector('[id^="uniform-"]')) return '1.6';
                return 'unknown';
            }""")
        except Exception:
            return "unknown"

    def handle_cgv_checkbox(self) -> bool:
        """Coche la case conditions generales de vente (obligatoire).

        Returns:
            True si la case a ete cochee.
        """
        cgv_selectors = [
            "#conditions-to-approve input[type='checkbox']",
            "input[name='conditions_to_approve[terms-and-conditions]']",
            "#cgv", "#conditions_to_approve",
            "input[name='cgv']", "input[id*='conditions']",
        ]
        for sel in cgv_selectors:
            try:
                cb = self.page.query_selector(sel)
                if cb:
                    if not cb.is_checked():
                        cb.click(timeout=2000)
                        if self.logger:
                            self.logger.write("PRESTASHOP", "CGV cochees", "GREEN")
                    return True
            except Exception:
                continue
        return False

    def handle_carrier_selection(self, preference: str = "cheapest") -> bool:
        """Selectionne le transporteur sur la page livraison.

        Args:
            preference: 'cheapest' | 'first' | nom du transporteur

        Returns:
            True si un transporteur a ete selectionne.
        """
        carriers = self.page.query_selector_all(
            ".delivery-option input[type='radio'], input[name='delivery_option']"
        )
        if not carriers:
            return False

        if preference == "cheapest":
            best = None
            best_price = float('inf')
            for carrier in carriers:
                try:
                    label = carrier.evaluate("""el => {
                        const row = el.closest('.delivery-option, tr, .carrier');
                        return row ? row.textContent : '';
                    }""")
                    prices = re.findall(r'(\d+[.,]\d+)', label or "")
                    if prices:
                        price = float(prices[0].replace(',', '.'))
                        if price < best_price:
                            best_price = price
                            best = carrier
                except Exception:
                    continue
            if best:
                try:
                    best.click(timeout=2000)
                    if self.logger:
                        self.logger.write("PRESTASHOP", f"Transporteur le moins cher: {best_price:.2f}", "GREEN")
                    return True
                except Exception:
                    pass

        # Fallback : premier transporteur
        try:
            if not carriers[0].is_checked():
                carriers[0].click(timeout=2000)
            if self.logger:
                self.logger.write("PRESTASHOP", "Premier transporteur selectionne (fallback)", "YELLOW")
            return True
        except Exception:
            pass
        return False

    def handle_ps_checkout_module(self) -> bool:
        """Detecte si le module ps_checkout est utilise (Stripe/PayPal natif PrestaShop).

        Returns:
            True si ps_checkout est detecte.
        """
        try:
            return self.page.evaluate("""() => {
                return !!(document.querySelector('#ps_checkout-hosted-fields') ||
                         document.querySelector('[data-module-name="ps_checkout"]') ||
                         window.ps_checkout);
            }""")
        except Exception:
            return False

    def confirm_address(self) -> bool:
        """Clique sur le bouton de confirmation d'adresse.

        Returns:
            True si le bouton a ete clique.
        """
        confirm_btns = [
            "button[name='confirm-addresses']",
            ".js-address-form button[type='submit']",
            "#delivery-address button.continue",
            "button[name='confirmDeliveryOption']",
        ]
        for sel in confirm_btns:
            try:
                btn = self.page.query_selector(sel)
                if btn and btn.is_visible():
                    btn.click(timeout=2000)
                    time.sleep(1.5)
                    if self.logger:
                        self.logger.write("PRESTASHOP", "Adresse confirmee", "GREEN")
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def is_prestashop(page) -> bool:
        """Detecte si le site utilise PrestaShop."""
        try:
            return page.evaluate("""() => {
                return !!(window.PrestaShop || window.prestashop ||
                         document.querySelector('[class*="prestashop"]') ||
                         document.querySelector('meta[name="generator"][content*="PrestaShop"]'));
            }""")
        except Exception:
            return False


# ─────────────────────────────────────────────────────────
# #70 - WooCommerce-specific handling
# ─────────────────────────────────────────────────────────

class WooCommerceHandler:
    """Gestion specifique du checkout WooCommerce."""

    def __init__(self, page, logger=None):
        self.page = page
        self.logger = logger

    def wait_for_ajax_update(self, timeout_ms: int = 5000) -> bool:
        """Attend que WooCommerce finisse de mettre a jour le formulaire.

        WooCommerce ajoute/enleve la classe 'processing' pendant les updates AJAX.

        Returns:
            True si l'update est termine.
        """
        try:
            self.page.wait_for_function("""() => {
                const form = document.querySelector('.woocommerce-checkout');
                return form && !form.classList.contains('processing');
            }""", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def handle_billing_shipping_toggle(self, same_address: bool = True):
        """Gere la case 'livrer a une adresse differente'.

        Args:
            same_address: True pour meme adresse (decocher), False pour adresse differente (cocher).
        """
        try:
            toggle = self.page.query_selector("#ship-to-different-address-checkbox")
            if toggle:
                if same_address and toggle.is_checked():
                    toggle.click()
                elif not same_address and not toggle.is_checked():
                    toggle.click()
                time.sleep(0.5)
                self.wait_for_ajax_update()
        except Exception:
            pass

    def handle_coupon(self, code: str) -> bool:
        """Applique un code coupon WooCommerce.

        Returns:
            True si le coupon a ete applique.
        """
        try:
            toggle_link = self.page.query_selector(".woocommerce-form-coupon-toggle a")
            if toggle_link:
                toggle_link.click()
                time.sleep(0.5)

            coupon_field = self.page.query_selector("#coupon_code")
            if coupon_field and coupon_field.is_visible():
                coupon_field.fill(code)
                apply_btn = self.page.query_selector("button[name='apply_coupon']")
                if apply_btn:
                    apply_btn.click()
                    time.sleep(2.0)
                    self.wait_for_ajax_update()
                    if self.logger:
                        self.logger.write("WOOCOMMERCE", f"Coupon applique: {code}", "GREEN")
                    return True
        except Exception:
            pass
        return False

    def select_payment_gateway(self, gateway: str = "stripe") -> bool:
        """Selectionne la passerelle de paiement WooCommerce.

        Args:
            gateway: Nom de la passerelle (stripe, paypal, cod, bacs).

        Returns:
            True si la passerelle a ete selectionnee.
        """
        gateway_map = {
            "stripe": "payment_method_stripe",
            "paypal": "payment_method_ppec_paypal",
            "cod": "payment_method_cod",
            "bacs": "payment_method_bacs",
            "cheque": "payment_method_cheque",
        }
        radio_id = gateway_map.get(gateway, f"payment_method_{gateway}")
        try:
            radio = self.page.query_selector(f"#{radio_id}")
            if radio:
                radio.click()
                time.sleep(0.5)
                self.wait_for_ajax_update()
                if self.logger:
                    self.logger.write("WOOCOMMERCE", f"Passerelle selectionnee: {gateway}", "GREEN")
                return True
        except Exception:
            pass
        return False

    def handle_terms_checkbox(self) -> bool:
        """Coche la case conditions generales de vente.

        Returns:
            True si la case a ete cochee.
        """
        try:
            terms_cb = self.page.query_selector("#terms")
            if terms_cb and not terms_cb.is_checked():
                terms_cb.click()
                if self.logger:
                    self.logger.write("WOOCOMMERCE", "CGV cochees", "GREEN")
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def is_woocommerce(page) -> bool:
        """Detecte si le site utilise WooCommerce."""
        try:
            return page.evaluate("""() => {
                return !!(document.querySelector('.woocommerce') ||
                         document.querySelector('form.woocommerce-checkout') ||
                         document.body.classList.contains('woocommerce') ||
                         window.wc_checkout_params);
            }""")
        except Exception:
            return False
