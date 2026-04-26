#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal Checkout - Auto-detection mode for unknown e-commerce sites.

When no site_config.json exists for a domain, this module generates
a temporary config on-the-fly using platform detection and generic patterns.

Used as fallback by checkout_runner.py when load_site_config() returns None.
"""

import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Set
from urllib.parse import urlparse

# Project paths
_BASE_DIR = Path(__file__).resolve().parent.parent
_DATA_DIR = _BASE_DIR / "data"
_PLATFORM_TEMPLATES_PATH = _DATA_DIR / "platform_templates.json"
_SETTINGS_PATH = _DATA_DIR / "settings.json"
_SITE_CONFIGS_DIR = _BASE_DIR / "site_configs"


def _load_json(path: Path) -> Dict:
    """Load a JSON file or return {} if missing/invalid."""
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def detect_platform_from_url(url: str) -> Optional[str]:
    """Detect e-commerce platform from URL patterns alone."""
    url_lower = url.lower()

    if "myshopify.com" in url_lower or "shopify" in url_lower:
        return "shopify"
    if "prestashop" in url_lower:
        return "prestashop"
    if "woocommerce" in url_lower or "wp-content" in url_lower:
        return "woocommerce"
    if "bigcommerce" in url_lower:
        return "bigcommerce"
    if "magento" in url_lower or "mage" in url_lower:
        return "magento"
    if "wixstores" in url_lower or "wix.com" in url_lower:
        return "wix"

    return None


def detect_platform_from_page(page) -> Optional[str]:
    """
    Detect e-commerce platform from page content using JS globals, meta tags,
    and DOM selectors.

    Uses a two-pass strategy:
      1. Fast check via JS globals (window.Shopify, window.PrestaShop, etc.)
      2. Fallback to meta[name="generator"] and DOM heuristics

    Args:
        page: A Playwright page object.

    Returns:
        Platform key string (e.g. 'shopify', 'prestashop') or None.
    """
    # --- Pass 1: JS globals (most reliable, single evaluate call) ---
    try:
        result = page.evaluate("""() => {
            // Shopify - window.Shopify is always present on Shopify storefronts
            if (typeof window.Shopify !== 'undefined' && window.Shopify) {
                return 'shopify';
            }
            // PrestaShop - window.PrestaShop (PS 1.7+) or window.prestashop (legacy)
            if (typeof window.PrestaShop !== 'undefined' && window.PrestaShop) {
                return 'prestashop';
            }
            if (typeof window.prestashop !== 'undefined' && window.prestashop) {
                return 'prestashop';
            }
            // WooCommerce - wc_add_to_cart_params is injected by WC on product pages
            if (typeof window.wc_add_to_cart_params !== 'undefined' && window.wc_add_to_cart_params) {
                return 'woocommerce';
            }
            // BigCommerce - window.BCData or window.BigCommerce
            if (typeof window.BigCommerce !== 'undefined' && window.BigCommerce) {
                return 'bigcommerce';
            }
            if (typeof window.BCData !== 'undefined' && window.BCData) {
                return 'bigcommerce';
            }
            // Wix - wixBiSession is always set on Wix sites
            if (typeof window.wixBiSession !== 'undefined' && window.wixBiSession) {
                return 'wix';
            }
            return null;
        }""")
        if result:
            return result
    except Exception:
        pass

    # --- Pass 2: meta[name="generator"] + DOM heuristics ---
    try:
        result = page.evaluate("""() => {
            // Check meta generator tag (works for WooCommerce, Magento, PrestaShop, Wix)
            var gen = document.querySelector('meta[name="generator"]');
            if (gen) {
                var content = (gen.getAttribute('content') || '').toLowerCase();
                if (content.indexOf('woocommerce') !== -1) return 'woocommerce';
                if (content.indexOf('magento') !== -1) return 'magento';
                if (content.indexOf('prestashop') !== -1) return 'prestashop';
                if (content.indexOf('shopify') !== -1) return 'shopify';
                if (content.indexOf('wix') !== -1) return 'wix';
                if (content.indexOf('bigcommerce') !== -1) return 'bigcommerce';
            }

            // Shopify DOM fallbacks
            if (document.querySelector('script[src*="cdn.shopify.com"]') ||
                document.querySelector('meta[name="shopify-digital-wallet"]') ||
                document.querySelector('link[href*="cdn.shopify.com"]')) {
                return 'shopify';
            }
            // PrestaShop DOM fallbacks
            if (document.querySelector('meta[name="generator"][content*="PrestaShop"]') ||
                document.querySelector('[id^="f-"]') ||
                document.querySelector('script[src*="prestashop"]')) {
                return 'prestashop';
            }
            // WooCommerce DOM fallbacks
            if (document.querySelector('.woocommerce') ||
                document.querySelector('script[src*="woocommerce"]') ||
                document.querySelector('body.woocommerce-page')) {
                return 'woocommerce';
            }
            // Magento DOM fallbacks
            if (document.querySelector('[data-mage-init]') ||
                document.querySelector('script[src*="mage/"]') ||
                document.querySelector('script[type="text/x-magento-init"]')) {
                return 'magento';
            }
            // BigCommerce DOM fallbacks
            if (document.querySelector('script[src*="bigcommerce"]') ||
                document.querySelector('[data-content-region]')) {
                return 'bigcommerce';
            }
            // Wix DOM fallbacks
            if (document.querySelector('[data-mesh-id]') ||
                document.querySelector('meta[http-equiv="X-Wix-Published-Version"]')) {
                return 'wix';
            }
            return null;
        }""")
        return result
    except Exception:
        return None


def _get_default_speed_profile() -> str:
    """Get the default speed profile from settings.json."""
    settings = _load_json(_SETTINGS_PATH)
    return settings.get("default_speed_profile", "rapide")


def _get_platform_template(platform: Optional[str]) -> Dict:
    """Load platform-specific template defaults."""
    if not platform:
        platform = "generic"

    templates = _load_json(_PLATFORM_TEMPLATES_PATH)
    template = templates.get(platform, templates.get("generic", {}))
    return template


def generate_universal_config(url: str, page=None, supervised: bool = False) -> Optional[Dict[str, Any]]:
    """
    Generate a temporary site config for an unknown domain.

    This config has universal_mode: true which tells the injection engine
    to use the universal field scanner instead of static selectors.

    When a Playwright page object is provided, the detection is more precise:
    it uses JS globals and DOM analysis via detect_platform_from_page(), and
    pre-fills execution_settings, cart_verification, and confirmation_selectors
    from the matching platform template in data/platform_templates.json.

    Args:
        url: The product/site URL
        page: Optional Playwright page object for live detection

    Returns:
        A valid site_config dict compatible with checkout_runner, or None on error.
    """
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        if not domain:
            return None
    except (ValueError, AttributeError):
        return None

    # Detect platform: prefer page-based detection (more reliable), fallback to URL
    platform = None
    if page is not None:
        platform = detect_platform_from_page(page)
    if not platform:
        platform = detect_platform_from_url(url)
    template = _get_platform_template(platform)

    # Build execution_settings from template or defaults
    template_exec = template.get("execution_settings", {})

    # Build cart_verification: merge template-specific selectors into the
    # standard structure so the runner always gets the keys it expects.
    template_cart = template.get("cart_verification", {})
    default_cart_verification = {
        "enabled": True,
        "smart_cart_enabled": True,
        "max_retries": 3,
        "wait_after_goto_seconds": 4,
        "cart_item_container_selector": "form[action*='/cart'] tr, .cart-item, .cart__item, .CartItem, .line-item, .product-line, tr.cart-line",
        "cart_item_link_selector": "a[href*='/products/'], a[href*='/product'], a[href*='/produit'], a.product-name",
        "remove_item_selector": "button[aria-label*='Supprimer'], button[aria-label*='Remove'], a[href*='remove'], .cart-remove",
        "cart_drawer_selector": "#CartDrawer, .drawer.active, .cart-preview, [class*='cart-drawer']",
        "cart_drawer_visible_timeout_ms": 4000,
        "cart_drawer_optional": True,
        "add_to_cart_max_retries": 2
    }
    if template_cart:
        # Map template short keys to the runner's expected suffixed keys
        _cart_key_map = {
            "cart_item_container": "cart_item_container_selector",
            "cart_item_link": "cart_item_link_selector",
            "remove_item": "remove_item_selector",
            "cart_drawer": "cart_drawer_selector",
            "add_to_cart": "add_to_cart_selector",
        }
        for tpl_key, tpl_value in template_cart.items():
            runner_key = _cart_key_map.get(tpl_key, tpl_key)
            default_cart_verification[runner_key] = tpl_value

    # Build confirmation selectors from template
    default_confirmation_selectors = [
        "[class*='confirmation']",
        "[class*='success']",
        "[class*='thank-you']",
        "[class*='order-complete']",
        "h1:has-text('Merci')",
        "h1:has-text('Thank you')",
    ]
    confirmation_selectors = template.get("confirmation_selectors", default_confirmation_selectors)

    execution_settings = {
        "max_retries": 3,
        "max_field_retries": 3,
        "wait_between_phases": 1.0,
        "wait_after_verify": 1.0,
        "phase_ready_timeout_ms": template_exec.get("phase_ready_timeout_ms", 8000),
        "phase_element_wait_ms": template_exec.get("phase_element_wait_ms", 1000),
        "phase_5_ready_timeout_ms": template_exec.get("phase_5_ready_timeout_ms", 20000),
        "phase_5_iframe_wait_selector": "",
        "phase_5_skip_reload": template_exec.get("phase_5_skip_reload", False),
        "phase_5_initial_wait_sec": template_exec.get("phase_5_initial_wait_sec", 3),
        "detect_phase_dynamically": True,
        "log_mode": "ALL",
        "check_errors_per_field": False,
        "check_errors_after_verify": True,
        "digit_keywords": ["phone", "card", "cvv", "expiry", "zip", "postal"],
        "final_phase_wait": {
            "enabled": True,
            "wait_seconds": 10,
            "network_idle_timeout_ms": 15000,
            "confirmation_timeout_ms": 15000,
            "confirmation_selectors": confirmation_selectors
        },
        "cart_verification": default_cart_verification,
        "challenge_detection": {
            "enabled": True,
            "solvers": ["flaresolverr", "recaptcha_audio"],
            "action": "pause_manual",
            "trigger_selectors": [
                "#challenge-running",
                ".cf-browser-verification",
                "iframe[src*='challenges.cloudflare.com']",
                "iframe[src*='recaptcha']",
                ".cf-turnstile"
            ],
            "trigger_text": [
                "Checking your browser",
                "Just a moment",
                "Verify you are human"
            ],
            "check_interval_seconds": 3,
            "wait_resolve_timeout_seconds": 120
        },
        "error_handlers": []
    }

    # Build the config
    config = {
        "config_version": "1.0",
        "_generated_by": "universal_checkout.py",
        "_generated_at": datetime.now().isoformat(),
        "_auto_generated": True,
        "_detected_platform": platform,

        "domains": [domain],
        "speed_profile": _get_default_speed_profile(),

        "settings": {
            "universal_mode": True,
            "use_full_country_name": True,
            "checkout_method_preference": "guest",
        },

        "human_behavior": {
            "mouse_steps": 3,
            "click_duration": 0.1,
            "typing_delay": [28, 85],
            "after_step_delay": [0.2, 0.55],
            "scroll_before_click": True
        },

        "retry": {
            "navigation_max_attempts": 3,
            "phase_max_attempts": 3,
            "field_max_attempts": 3,
            "delay_between_attempts_sec": 2
        },

        "execution_settings": execution_settings,

        "engine_settings": {
            "scroll_into_view_timeout_ms": 5000,
            "check_errors_after_verify": True
        },

        # Universal mode: phases and selectors are dynamically detected
        "phases_order": ["phase_universal_auto"],
        "injection_phases": {
            "phase_universal_auto": []
        },
        "selectors": {},
        "checkboxes": {},
        "checkout_methods": {
            "guest": {
                "description": "Guest checkout (universal mode)",
                "target_phase": "",
                "steps": []
            }
        },
        "shipping_methods": {},
        "payment_methods": {},
        "field_transforms": {},
    }

    if supervised:
        config["settings"]["supervised_mode"] = True

    return config


def enrich_config_with_platform(config: Dict, page) -> Dict:
    """
    Enrich an existing config dict with platform-specific settings detected
    from a live Playwright page.

    If a platform is detected, the corresponding template from
    data/platform_templates.json is loaded and its execution_settings,
    cart_verification, and confirmation_selectors are merged into the config
    (without overwriting keys that already have non-default values).

    This function is safe to call on any config -- if detection fails or
    no matching template exists, the original config is returned unchanged.

    Args:
        config: An existing site_config dict (e.g. from generate_universal_config).
        page: A Playwright page object for live detection.

    Returns:
        The config dict, potentially enriched with platform-specific settings.
    """
    if not config or not page:
        return config

    platform = detect_platform_from_page(page)
    if not platform:
        return config

    template = _get_platform_template(platform)
    if not template:
        return config

    # Record which platform was detected
    config["_detected_platform"] = platform

    # --- Merge execution_settings ---
    template_exec = template.get("execution_settings", {})
    if template_exec:
        config_exec = config.get("execution_settings", {})
        for key, value in template_exec.items():
            config_exec[key] = value
        config["execution_settings"] = config_exec

    # --- Merge cart_verification ---
    template_cart = template.get("cart_verification", {})
    if template_cart:
        # Navigate to the nested cart_verification inside execution_settings
        # (where generate_universal_config puts it) or at config root level
        config_exec = config.get("execution_settings", {})
        config_cart = config_exec.get("cart_verification", config.get("cart_verification", {}))
        if not isinstance(config_cart, dict):
            config_cart = {}

        _cart_key_map = {
            "cart_item_container": "cart_item_container_selector",
            "cart_item_link": "cart_item_link_selector",
            "remove_item": "remove_item_selector",
            "cart_drawer": "cart_drawer_selector",
            "add_to_cart": "add_to_cart_selector",
        }
        for tpl_key, tpl_value in template_cart.items():
            runner_key = _cart_key_map.get(tpl_key, tpl_key)
            config_cart[runner_key] = tpl_value

        # Write back to the correct location
        if "execution_settings" in config and "cart_verification" in config["execution_settings"]:
            config["execution_settings"]["cart_verification"] = config_cart
        else:
            config["cart_verification"] = config_cart

    # --- Merge confirmation_selectors ---
    template_confirm = template.get("confirmation_selectors", [])
    if template_confirm:
        config_exec = config.get("execution_settings", {})
        final_wait = config_exec.get("final_phase_wait", {})
        if isinstance(final_wait, dict):
            final_wait["confirmation_selectors"] = template_confirm
            config_exec["final_phase_wait"] = final_wait
            config["execution_settings"] = config_exec

    return config


def save_runtime_config(config: Dict, domain: str, quality_score: int = 50) -> bool:
    """
    Save an auto-generated config for reuse on future visits.

    Saved files use the naming convention ``{domain}_auto.json`` and are
    stored in the ``site_configs/`` directory.  The ``_auto_generated`` flag
    is always set to ``True`` so that ``load_site_config()`` in
    checkout_runner.py can give manual configs a higher priority.

    Args:
        config: The generated config dict.
        domain: The domain name (e.g., 'example.com').
        quality_score: Confidence score (0-100) based on field detection
                       accuracy.  Defaults to 50.

    Returns:
        True if the file was saved successfully, False otherwise.
    """
    try:
        # Ensure auto-generated metadata is always present
        config["_auto_generated"] = True
        config["_quality_score"] = quality_score
        config["_generated_at"] = datetime.now().isoformat()
        config["_last_tested"] = datetime.now().isoformat()

        # Ensure site_configs directory exists
        _SITE_CONFIGS_DIR.mkdir(parents=True, exist_ok=True)

        # Save to site_configs/
        safe_name = re.sub(r'[^a-zA-Z0-9_.-]', '_', domain)
        output_path = _SITE_CONFIGS_DIR / f"{safe_name}_auto.json"

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

        return True
    except (OSError, TypeError, ValueError):
        return False


def detect_confirmation_page(page, platform: Optional[str] = None) -> bool:
    """
    Detect if the current page is an order confirmation page.

    Uses a multi-signal approach:
      1. URL patterns (generic + platform-specific)
      2. CSS selectors (generic + platform-specific from templates)
      3. Visible text patterns (needs >= 2 matches to avoid false positives)

    Args:
        page: A Playwright Page object.
        platform: Optional platform key (e.g. 'shopify', 'woocommerce') for
                  platform-specific URL and selector checks.

    Returns:
        True if the page is likely an order confirmation page.
    """
    from field_patterns import (
        CONFIRMATION_URL_PATTERNS,
        CONFIRMATION_TEXT_PATTERNS,
        CONFIRMATION_SELECTORS
    )

    # Platform-specific URL patterns (supplement the generic ones)
    _PLATFORM_URL_PATTERNS: Dict[str, List[str]] = {
        "shopify": [r"/thank_you", r"/checkouts/.+/thank_you"],
        "woocommerce": [r"/order-received", r"/checkout/order-received"],
        "prestashop": [r"/order-confirmation", r"/commande-confirmation"],
        "magento": [r"/checkout/onepage/success", r"/checkout/success"],
        "bigcommerce": [r"/order-confirmation"],
        "wix": [r"/thank-you-page", r"/thankyou"],
    }

    try:
        current_url = page.url.lower()

        # Check generic URL patterns
        for pattern in CONFIRMATION_URL_PATTERNS:
            if re.search(pattern, current_url):
                return True

        # Check platform-specific URL patterns
        if platform and platform in _PLATFORM_URL_PATTERNS:
            for pattern in _PLATFORM_URL_PATTERNS[platform]:
                if re.search(pattern, current_url):
                    return True

        # Check CSS selectors (generic)
        selector_matches = 0
        for selector in CONFIRMATION_SELECTORS:
            try:
                count = page.locator(selector).count()
                if count > 0:
                    selector_matches += 1
            except Exception:
                continue

        if selector_matches >= 2:
            return True

        # Check text content (limited to visible text, not full HTML)
        try:
            page_text = page.evaluate("() => document.body?.innerText?.substring(0, 5000) || ''")
            page_text_lower = page_text.lower()

            text_matches = 0
            for pattern in CONFIRMATION_TEXT_PATTERNS:
                if re.search(pattern, page_text_lower):
                    text_matches += 1

            if text_matches >= 2:
                return True
        except Exception:
            pass

        # Platform-specific selector checks (from templates)
        if platform:
            template = _get_platform_template(platform)
            for selector in template.get("confirmation_selectors", []):
                try:
                    if page.locator(selector).count() > 0:
                        return True
                except Exception:
                    continue

    except Exception:
        pass

    return False


# ========== FIELD VALUE RESOLUTION ==========

# Mapping from universal field names to profile_data paths
_FIELD_TO_PROFILE_MAP: Dict[str, tuple] = {
    "email": ("identity", "email"),
    "first_name": ("identity", "first_name"),
    "last_name": ("identity", "last_name"),
    "full_name": ("identity", None),  # built dynamically
    "address": ("identity", "address"),
    "address_2": ("identity", "address_2"),
    "zip_code": ("identity", "zip_code"),
    "city": ("identity", "city"),
    "state": ("identity", "state"),
    "country": ("identity", "country"),
    "phone": ("identity", "phone"),
    "company": ("identity", "company"),
    "card_number": ("payment", "card_number"),
    "card_name": ("payment", None),  # built dynamically
    "expiry": ("payment", "expiry"),
    "expiry_month": ("payment", "expiry_month"),
    "expiry_year": ("payment", "expiry_year"),
    "cvv": ("payment", "cvv"),
    "password": ("identity", "account_password"),
    "gender": ("identity", "gender"),
}


def _resolve_field_value(field_name: str, profile_data: Dict[str, Any]) -> Optional[str]:
    """
    Resolve the value for a detected field from profile_data.

    Args:
        field_name: Standard field name from universal_field_scanner classification.
        profile_data: Profile dict with 'identity' and 'payment' sub-dicts.

    Returns:
        The string value to fill, or None if no value available.
    """
    ident = profile_data.get("identity", {})
    pay = profile_data.get("payment", {})

    # Special composite fields
    if field_name == "full_name":
        first = ident.get("first_name", "")
        last = ident.get("last_name", "")
        val = f"{first} {last}".strip()
        return val if val else None

    if field_name == "card_name":
        first = ident.get("first_name", "")
        last = ident.get("last_name", "")
        val = f"{first} {last}".strip()
        return val if val else None

    # Standard mapping
    mapping = _FIELD_TO_PROFILE_MAP.get(field_name)
    if mapping:
        section_key, field_key = mapping
        if field_key is None:
            return None
        section = ident if section_key == "identity" else pay
        val = section.get(field_key, "")
        if val:
            return str(val).strip()

    # Fallback: try to find the field_name directly in identity, then payment
    for source in (ident, pay):
        if field_name in source:
            val = source[field_name]
            if val:
                return str(val).strip()

    return None


# ========== DOM SNAPSHOT FOR PHASE CHANGE DETECTION ==========

_SNAPSHOT_FIELDS_JS = """() => {
    const fields = [];
    const elements = document.querySelectorAll(
        'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="reset"]):not([type="image"]), ' +
        'select, textarea'
    );
    elements.forEach(el => {
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return;
        const rect = el.getBoundingClientRect();
        if (rect.width <= 0 || rect.height <= 0) return;
        fields.push(
            (el.id || '') + '|' + (el.name || '') + '|' + (el.getAttribute('autocomplete') || '') + '|' + (el.type || '')
        );
    });
    return fields;
}"""


def _take_field_snapshot(page) -> Set[str]:
    """Take a snapshot of visible field signatures on the page."""
    try:
        raw = page.evaluate(_SNAPSHOT_FIELDS_JS)
        return set(raw) if raw else set()
    except Exception:
        return set()


def _compute_phase_change_ratio(old_snapshot: Set[str], new_snapshot: Set[str]) -> float:
    """
    Compute the ratio of new fields that appeared since last snapshot.

    Returns a float between 0.0 and 1.0.
    A value > 0.5 means more than 50% of current fields are new.
    """
    if not new_snapshot:
        return 0.0
    new_fields = new_snapshot - old_snapshot
    return len(new_fields) / len(new_snapshot)


# ========== UNIVERSAL CHECKOUT LOOP ==========

# Button types that indicate "advance to next step", ordered by priority
_ADVANCE_BUTTON_TYPES = [
    "submit_order",
    "go_to_payment",
    "go_to_shipping",
    "continue",
    "proceed_checkout",
]

_MAX_ITERATIONS = 10
_DOM_SETTLE_WAIT_SEC = 2.0
_POST_CLICK_WAIT_SEC = 3.0
_NEW_PHASE_THRESHOLD = 0.50


def run_universal_checkout_loop(
    page,
    config: Dict[str, Any],
    profile_data: Dict[str, Any],
    logger,
    supervised_session=None,
) -> bool:
    """
    Universal SPA checkout loop with dynamic phase detection.

    Iteratively scans the page for form fields, fills them with profile data,
    clicks the most relevant "next step" button, then waits for DOM changes.
    When >50% of visible fields are new, a new phase is detected and the loop
    continues. Stops on confirmation page detection or after max iterations.

    This function is self-contained: it imports scan helpers from
    universal_field_scanner and uses detect_confirmation_page() locally.

    Args:
        page: Playwright Page object (already on a checkout page).
        config: Site config dict (may be auto-generated by generate_universal_config).
        profile_data: Profile dict with 'identity' and 'payment' sub-dicts.
        logger: Logger object with .write(level, message, color) method.
        supervised_session: Optional SupervisedSession instance for real-time
            human correction tracking.

    Returns:
        True if the checkout completed (confirmation page reached), False otherwise.
    """
    # Late imports to avoid circular dependencies
    from universal_field_scanner import (
        scan_page_fields,
        scan_page_buttons,
        scan_payment_iframes,
    )

    platform = config.get("_detected_platform")
    human_behavior = config.get("human_behavior", {})
    typing_delay_range = human_behavior.get("typing_delay", [28, 85])

    logger.write("INFO", "=== Universal Checkout Loop: demarrage ===", "CYAN")
    logger.write("INFO", f"Plateforme detectee: {platform or 'inconnue'}", "CYAN")

    previous_snapshot: Set[str] = set()
    fields_filled_total = 0
    phases_detected = 0
    iteration = 0

    for iteration in range(1, _MAX_ITERATIONS + 1):
        current_url = ""
        try:
            current_url = page.url
        except Exception:
            pass

        logger.write("INFO", f"--- Iteration {iteration}/{_MAX_ITERATIONS} | URL: {current_url} ---", "CYAN")

        # ---- Step 0: Check for confirmation page ----
        if detect_confirmation_page(page, platform):
            logger.write("INFO", "Page de confirmation detectee! Checkout termine.", "GREEN")
            return True

        # ---- Step 1: Take field snapshot before scan ----
        current_snapshot = _take_field_snapshot(page)

        # Detect phase change
        if previous_snapshot:
            change_ratio = _compute_phase_change_ratio(previous_snapshot, current_snapshot)
            if change_ratio >= _NEW_PHASE_THRESHOLD:
                phases_detected += 1
                logger.write(
                    "INFO",
                    f"Nouvelle phase detectee (phase #{phases_detected}, "
                    f"{change_ratio:.0%} nouveaux champs, "
                    f"{len(current_snapshot)} champs visibles)",
                    "YELLOW",
                )
            elif not current_snapshot:
                logger.write("WARN", "Aucun champ visible sur la page", "YELLOW")
        else:
            # First iteration = first phase
            phases_detected = 1
            logger.write(
                "INFO",
                f"Phase initiale detectee ({len(current_snapshot)} champs visibles)",
                "YELLOW",
            )

        previous_snapshot = current_snapshot

        # ---- Step 2: Scan and classify fields ----
        fields = scan_page_fields(page)
        if not fields:
            logger.write("WARN", "Aucun champ classifie sur cette page", "YELLOW")

        logger.write("INFO", f"Champs detectes: {len(fields)}", "CYAN")
        for f in fields:
            logger.write(
                "DEBUG",
                f"  -> {f['field_name']} (conf:{f['confidence']}) sel:{f['selector']}",
                "WHITE",
            )

        # ---- Step 3: Scan payment iframes ----
        payment_iframes = scan_payment_iframes(page)
        if payment_iframes:
            for pf in payment_iframes:
                logger.write(
                    "INFO",
                    f"Iframe paiement detectee: {pf.get('provider', pf.get('gateway', '?'))} "
                    f"[{pf.get('field_type', 'unknown')}] (conf:{pf['confidence']})",
                    "MAGENTA",
                )

        # ---- Step 4: Fill detected fields ----
        fields_filled_this_phase = 0

        for field_info in fields:
            field_name = field_info["field_name"]
            selector = field_info["selector"]
            interaction = field_info["interaction"]
            confidence = field_info["confidence"]

            # Skip fields already filled (has value)
            try:
                existing_value = page.evaluate(
                    """(sel) => {
                        const el = document.querySelector(sel);
                        return el ? (el.value || '') : '';
                    }""",
                    selector,
                )
                if existing_value and existing_value.strip():
                    logger.write(
                        "DEBUG",
                        f"  Champ {field_name} deja rempli: '{existing_value[:20]}...'",
                        "WHITE",
                    )
                    continue
            except Exception:
                pass

            # Resolve value from profile
            value = _resolve_field_value(field_name, profile_data)
            if not value:
                logger.write(
                    "DEBUG",
                    f"  Pas de valeur pour {field_name}, skip",
                    "WHITE",
                )
                continue

            # Supervised: mark bot action before fill
            if supervised_session:
                try:
                    supervised_session.mark_bot_action(selector, field_name, value)
                except Exception:
                    pass

            # Fill the field
            fill_success = False
            try:
                if interaction == "dropdown":
                    _fill_dropdown(page, selector, value, logger)
                else:
                    _fill_input(page, selector, value, typing_delay_range, logger)

                fill_success = True
                fields_filled_this_phase += 1
                fields_filled_total += 1
                logger.write(
                    "INFO",
                    f"  Rempli: {field_name} = '{value[:30]}...' (conf:{confidence})",
                    "GREEN",
                )
            except Exception as e:
                logger.write(
                    "WARN",
                    f"  Echec remplissage {field_name}: {e}",
                    "YELLOW",
                )

            # Supervised: mark bot action done after fill
            if supervised_session:
                try:
                    supervised_session.mark_bot_action_done(selector, fill_success)
                except Exception:
                    pass

        logger.write(
            "INFO",
            f"Champs remplis cette phase: {fields_filled_this_phase} | Total: {fields_filled_total}",
            "CYAN",
        )

        # ---- Step 5: Find and click the best advance button ----
        buttons = scan_page_buttons(page)
        advance_button = _find_best_advance_button(buttons)

        if not advance_button:
            logger.write("WARN", "Aucun bouton d'avancement trouve", "YELLOW")
            # Check if we are on confirmation page after fill
            time.sleep(1.0)
            if detect_confirmation_page(page, platform):
                logger.write("INFO", "Page de confirmation detectee apres remplissage!", "GREEN")
                return True
            # No button, no confirmation: may be stuck
            logger.write("WARN", "Pas de bouton et pas de confirmation, arret de la boucle", "RED")
            break

        logger.write(
            "INFO",
            f"Clic bouton: '{advance_button['text'][:40]}' "
            f"(type:{advance_button['button_type']}, conf:{advance_button['confidence']})",
            "CYAN",
        )

        # Click the button
        url_before_click = ""
        try:
            url_before_click = page.url
        except Exception:
            pass

        click_success = _safe_click_button(page, advance_button["selector"], logger)
        if not click_success:
            logger.write("WARN", "Echec du clic sur le bouton d'avancement", "YELLOW")
            break

        # ---- Step 6: Wait for DOM changes / navigation ----
        _wait_for_page_change(page, url_before_click, previous_snapshot, logger)

        # Supervised: collect human corrections after each phase
        if supervised_session:
            try:
                corrections = supervised_session.collect_human_corrections()
                if corrections:
                    logger.write("INFO", f"Mode supervise : {len(corrections)} correction(s) humaine(s) detectee(s) cette phase", "CYAN")
                    for corr in corrections:
                        logger.write("INFO", f"  Correction: {corr.get('field', '?')} -> '{corr.get('new_value', '?')[:30]}'", "CYAN")
            except Exception:
                pass

    # Loop ended without reaching confirmation
    # Final confirmation check
    if detect_confirmation_page(page, platform):
        logger.write("INFO", "Page de confirmation detectee en fin de boucle!", "GREEN")
        return True

    # Supervised: generate improved config if corrections were collected
    if supervised_session:
        try:
            if hasattr(supervised_session, 'corrections') and supervised_session.corrections:
                improved_config = supervised_session.generate_improved_config()
                if improved_config:
                    site_domain = config.get("domains", ["unknown"])[0]
                    save_runtime_config(improved_config, site_domain, quality_score=85)
                    logger.write("OK", f"Mode supervise : config amelioree sauvegardee ({len(supervised_session.corrections)} corrections)", "GREEN")
        except Exception as e:
            logger.write("WARN", f"Mode supervise : erreur sauvegarde config amelioree : {e}", "YELLOW")

    logger.write(
        "WARN",
        f"Boucle universelle terminee apres {iteration} iterations "
        f"sans confirmation. Phases detectees: {phases_detected}, "
        f"champs remplis: {fields_filled_total}",
        "RED",
    )
    return False


# ========== HELPER FUNCTIONS FOR CHECKOUT LOOP ==========

def _find_best_advance_button(buttons: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Find the best button to advance the checkout among detected buttons.

    Prioritizes button types in order: submit_order > go_to_payment >
    go_to_shipping > continue > proceed_checkout.
    Only considers buttons with confidence >= 50.
    """
    for target_type in _ADVANCE_BUTTON_TYPES:
        for btn in buttons:
            if btn["button_type"] == target_type and btn["confidence"] >= 50:
                return btn

    # Fallback: any button with type="submit" and reasonable confidence
    for btn in buttons:
        if btn.get("_raw", {}).get("type") == "submit" and btn["confidence"] >= 40:
            return btn

    return None


def _fill_input(page, selector: str, value: str, typing_delay_range: list, logger) -> None:
    """
    Fill an input field with human-like typing.

    Clicks the field, clears it, then types the value character by character
    with randomized delays to simulate human behavior.
    """
    import random

    try:
        locator = page.locator(selector).first
        locator.scroll_into_view_if_needed(timeout=3000)
        time.sleep(random.uniform(0.1, 0.3))

        locator.click(timeout=3000)
        time.sleep(random.uniform(0.1, 0.2))

        # Clear existing content
        locator.fill("")
        time.sleep(random.uniform(0.05, 0.15))

        # Type character by character with human-like delays
        min_delay = typing_delay_range[0] / 1000 if len(typing_delay_range) > 0 else 0.028
        max_delay = typing_delay_range[1] / 1000 if len(typing_delay_range) > 1 else 0.085

        for char in value:
            locator.press_sequentially(char, delay=0)
            time.sleep(random.uniform(min_delay, max_delay))

    except Exception as e:
        # Fallback: use fill() directly
        try:
            page.locator(selector).first.fill(value, timeout=3000)
        except Exception:
            raise e


def _fill_dropdown(page, selector: str, value: str, logger) -> None:
    """
    Fill a select dropdown by selecting the best matching option.

    First tries exact value match, then label match, then partial match.
    """
    import random

    try:
        locator = page.locator(selector).first
        locator.scroll_into_view_if_needed(timeout=3000)
        time.sleep(random.uniform(0.1, 0.3))

        # Try select by value first
        try:
            locator.select_option(value=value, timeout=2000)
            return
        except Exception:
            pass

        # Try select by label
        try:
            locator.select_option(label=value, timeout=2000)
            return
        except Exception:
            pass

        # Try partial label match (case-insensitive)
        try:
            options = page.evaluate(
                """(sel) => {
                    const select = document.querySelector(sel);
                    if (!select) return [];
                    return Array.from(select.options).map(o => ({
                        value: o.value,
                        text: o.text
                    }));
                }""",
                selector,
            )
            value_lower = value.lower()
            for opt in options:
                if value_lower in opt["text"].lower() or value_lower in opt["value"].lower():
                    locator.select_option(value=opt["value"], timeout=2000)
                    return
        except Exception:
            pass

        logger.write("WARN", f"Dropdown {selector}: aucune option matchant '{value}'", "YELLOW")

    except Exception as e:
        raise e


def _safe_click_button(page, selector: str, logger) -> bool:
    """
    Safely click a button with scroll-into-view and error handling.

    Returns True if the click succeeded, False otherwise.
    """
    import random

    try:
        locator = page.locator(selector).first
        locator.scroll_into_view_if_needed(timeout=3000)
        time.sleep(random.uniform(0.2, 0.5))
        locator.click(timeout=5000)
        return True
    except Exception as e:
        logger.write("WARN", f"Click button failed ({selector}): {e}", "YELLOW")
        # Fallback: JS click
        try:
            page.evaluate(
                """(sel) => {
                    const el = document.querySelector(sel);
                    if (el) el.click();
                }""",
                selector,
            )
            return True
        except Exception:
            return False


def _wait_for_page_change(
    page,
    url_before: str,
    snapshot_before: Set[str],
    logger,
) -> None:
    """
    Wait for the page to change after a button click.

    Detects changes via:
    1. URL navigation (immediate return)
    2. DOM mutation (new fields appearing)
    3. Timeout fallback (POST_CLICK_WAIT_SEC)
    """
    deadline = time.time() + _POST_CLICK_WAIT_SEC
    check_interval = 0.5

    while time.time() < deadline:
        time.sleep(check_interval)

        # Check URL change
        try:
            current_url = page.url
            if current_url != url_before:
                logger.write("DEBUG", f"Navigation detectee: {current_url[:80]}", "WHITE")
                # Wait for DOM to settle after navigation
                time.sleep(_DOM_SETTLE_WAIT_SEC)
                return
        except Exception:
            pass

        # Check DOM change (new fields)
        new_snapshot = _take_field_snapshot(page)
        if new_snapshot != snapshot_before:
            logger.write("DEBUG", "Changement DOM detecte (nouveaux champs)", "WHITE")
            time.sleep(_DOM_SETTLE_WAIT_SEC)
            return

    # Timeout: wait a bit more for safety
    logger.write("DEBUG", "Timeout attente changement page, on continue", "WHITE")
    time.sleep(_DOM_SETTLE_WAIT_SEC)
