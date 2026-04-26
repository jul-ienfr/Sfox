#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Universal Field Scanner - Runtime DOM analysis for unknown e-commerce sites.

Scans the current page to detect:
- Form input fields (email, name, address, phone, etc.)
- Action buttons (Add to Cart, Continue, Pay, etc.)
- Payment iframes (Stripe, Mollie, PayPal, Adyen, etc.)

Used by injection_engine.py in universal_mode to dynamically populate
selectors without a pre-recorded site_config.json.
"""

import re
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field as dataclass_field

# Ajouter src au path
sys.path.insert(0, str(Path(__file__).parent))

from field_patterns import (
    AUTOCOMPLETE_MAP,
    FIELD_MAPPING_PATTERNS,
    INTERACTION_MAP,
    BUTTON_PATTERNS,
    PAYMENT_IFRAME_PATTERNS,
    PAYMENT_IFRAME_FIELD_MAP,
    PAYMENT_IFRAME_ATTR_PATTERNS,
)

import unicodedata


def _normalize(text: str) -> str:
    """Remove accents and normalize text for matching."""
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).lower()


# ========== JS SCRIPTS ==========

# Script to scan all visible form fields on the page
SCAN_FIELDS_JS = """() => {
    const results = [];
    const seen = new Set();

    // Helper: get associated label text for an element
    function getLabel(el) {
        // 1. Explicit label via for attribute
        if (el.id) {
            const label = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
            if (label) return label.textContent.trim();
        }
        // 2. Parent label
        const parentLabel = el.closest('label');
        if (parentLabel) {
            // Get text without child input text
            const clone = parentLabel.cloneNode(true);
            clone.querySelectorAll('input, select, textarea').forEach(c => c.remove());
            return clone.textContent.trim();
        }
        // 3. aria-label
        if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
        // 4. aria-labelledby
        const labelledBy = el.getAttribute('aria-labelledby');
        if (labelledBy) {
            const ref = document.getElementById(labelledBy);
            if (ref) return ref.textContent.trim();
        }
        // 5. Previous sibling text
        const prev = el.previousElementSibling;
        if (prev && (prev.tagName === 'LABEL' || prev.tagName === 'SPAN')) {
            return prev.textContent.trim();
        }
        return '';
    }

    // Helper: check if element is visible
    function isVisible(el) {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    }

    // Helper: build a robust selector for an element
    function buildSelector(el) {
        // Priority 1: id
        if (el.id && !el.id.match(/\\d{5,}/)) {
            return '#' + CSS.escape(el.id);
        }
        // Priority 2: name attribute
        if (el.name) {
            return el.tagName.toLowerCase() + '[name="' + el.name + '"]';
        }
        // Priority 3: data-testid
        const testid = el.getAttribute('data-testid');
        if (testid) {
            return '[data-testid="' + testid + '"]';
        }
        // Priority 4: type + placeholder
        if (el.type && el.placeholder) {
            return el.tagName.toLowerCase() + '[type="' + el.type + '"][placeholder*="' + el.placeholder.substring(0, 30) + '"]';
        }
        // Priority 5: aria-label
        const aria = el.getAttribute('aria-label');
        if (aria) {
            return el.tagName.toLowerCase() + '[aria-label="' + aria.substring(0, 40) + '"]';
        }
        // Fallback: tag + nth-of-type
        const parent = el.parentElement;
        if (parent) {
            const siblings = Array.from(parent.querySelectorAll(':scope > ' + el.tagName.toLowerCase()));
            const idx = siblings.indexOf(el);
            if (idx >= 0) {
                const parentSel = parent.id ? '#' + CSS.escape(parent.id) : parent.tagName.toLowerCase();
                return parentSel + ' > ' + el.tagName.toLowerCase() + ':nth-of-type(' + (idx + 1) + ')';
            }
        }
        return el.tagName.toLowerCase();
    }

    // Scan inputs, selects, textareas
    const formElements = document.querySelectorAll(
        'input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="reset"]):not([type="image"]), ' +
        'select, textarea'
    );

    formElements.forEach(el => {
        if (!isVisible(el)) return;

        const selector = buildSelector(el);
        if (seen.has(selector)) return;
        seen.add(selector);

        results.push({
            selector: selector,
            tag: el.tagName,
            type: el.type || '',
            name: el.name || '',
            id: el.id || '',
            autocomplete: el.getAttribute('autocomplete') || '',
            placeholder: el.placeholder || '',
            label: getLabel(el),
            ariaLabel: el.getAttribute('aria-label') || '',
            required: el.required || false,
            value: el.value || '',
            disabled: el.disabled || false,
            readonly: el.readOnly || false,
        });
    });

    return results;
}"""

# Script to scan all visible buttons
SCAN_BUTTONS_JS = """() => {
    const results = [];
    const seen = new Set();

    function isVisible(el) {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
        const rect = el.getBoundingClientRect();
        return rect.width >= 30 && rect.height >= 20;
    }

    function buildSelector(el) {
        if (el.id && !el.id.match(/\\d{5,}/)) return '#' + CSS.escape(el.id);
        const testid = el.getAttribute('data-testid');
        if (testid) return '[data-testid="' + testid + '"]';
        if (el.name) return el.tagName.toLowerCase() + '[name="' + el.name + '"]';
        const text = (el.textContent || '').trim().substring(0, 40);
        if (text && text.length >= 2) {
            return el.tagName.toLowerCase() + ':has-text("' + text.replace(/"/g, '\\\\"') + '")';
        }
        if (el.type === 'submit') return el.tagName.toLowerCase() + '[type="submit"]';
        return el.tagName.toLowerCase();
    }

    // All button-like elements
    const buttons = document.querySelectorAll(
        'button, input[type="submit"], input[type="button"], a[role="button"], [role="button"]'
    );

    buttons.forEach(el => {
        if (!isVisible(el) || el.disabled) return;

        const selector = buildSelector(el);
        if (seen.has(selector)) return;
        seen.add(selector);

        const rect = el.getBoundingClientRect();
        results.push({
            selector: selector,
            tag: el.tagName,
            type: el.type || '',
            text: (el.textContent || el.value || '').trim().substring(0, 100),
            name: el.name || '',
            id: el.id || '',
            ariaLabel: el.getAttribute('aria-label') || '',
            href: el.getAttribute('href') || '',
            formAction: el.getAttribute('formaction') || '',
            rect: { x: rect.x, y: rect.y, width: rect.width, height: rect.height, bottom: rect.bottom },
        });
    });

    // Sort by vertical position (top to bottom)
    results.sort((a, b) => a.rect.y - b.rect.y);

    return results;
}"""

# Script to scan iframes for payment gateways (enhanced with visibility + class/data attributes)
SCAN_IFRAMES_JS = """() => {
    const results = [];

    function isVisible(el) {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
        const rect = el.getBoundingClientRect();
        // Payment iframes can be very small (e.g. 1x1 for tracking), filter those
        return rect.width >= 10 && rect.height >= 10;
    }

    document.querySelectorAll('iframe').forEach(el => {
        if (!isVisible(el)) return;

        const src = el.getAttribute('src') || '';
        const name = el.getAttribute('name') || '';
        const id = el.id || '';
        const title = el.getAttribute('title') || '';
        const testid = el.getAttribute('data-testid') || '';
        const className = el.className || '';
        const ariaLabel = el.getAttribute('aria-label') || '';
        const parentTestid = el.parentElement ? (el.parentElement.getAttribute('data-testid') || '') : '';
        const parentClass = el.parentElement ? (el.parentElement.className || '') : '';
        const parentId = el.parentElement ? (el.parentElement.id || '') : '';

        // Collect all data-* attributes for broader matching
        let dataAttrs = '';
        for (const attr of el.attributes) {
            if (attr.name.startsWith('data-')) {
                dataAttrs += attr.name + '=' + attr.value + ' ';
            }
        }

        // Build selector - prioritize unique identifiers
        let selector = 'iframe';
        if (id) selector = 'iframe#' + CSS.escape(id);
        else if (name) selector = 'iframe[name="' + name + '"]';
        else if (testid) selector = 'iframe[data-testid="' + testid + '"]';
        else if (src) {
            // Truncate src for selector but keep it safe
            const safeSrc = src.substring(0, 60).replace(/"/g, '\\\\"');
            selector = 'iframe[src*="' + safeSrc + '"]';
        }

        const rect = el.getBoundingClientRect();
        results.push({
            selector: selector,
            src: src,
            name: name,
            id: id,
            title: title,
            testid: testid,
            className: className,
            ariaLabel: ariaLabel,
            dataAttrs: dataAttrs,
            parentTestid: parentTestid,
            parentClass: parentClass,
            parentId: parentId,
            rect: { width: rect.width, height: rect.height },
        });
    });

    return results;
}"""


# ========== FIELD CLASSIFICATION ==========

def classify_field(descriptor: Dict[str, str]) -> Tuple[str, int]:
    """
    Classify a form field descriptor into a standard field name.

    Returns:
        Tuple of (field_name, confidence_score) where confidence is 0-100.
    """
    autocomplete = descriptor.get("autocomplete", "").strip().lower()
    name = descriptor.get("name", "").strip().lower()
    field_id = descriptor.get("id", "").strip().lower()
    placeholder = descriptor.get("placeholder", "").strip()
    label = descriptor.get("label", "").strip()
    field_type = descriptor.get("type", "").strip().lower()
    aria_label = descriptor.get("ariaLabel", "").strip()

    # Priority 1: HTML autocomplete attribute (most reliable)
    if autocomplete and autocomplete in AUTOCOMPLETE_MAP:
        return AUTOCOMPLETE_MAP[autocomplete], 95

    # Also check partial autocomplete matches
    for ac_key, field_name in AUTOCOMPLETE_MAP.items():
        if ac_key in autocomplete:
            return field_name, 90

    # Priority 2: input type attribute
    if field_type == "email":
        return "email", 90
    if field_type == "tel":
        return "phone", 85
    if field_type == "password":
        return "password", 85

    # Priority 3: Pattern matching on name/id/label/placeholder/aria-label
    search_text = _normalize(f"{name} {field_id} {label} {placeholder} {aria_label}")

    best_match = None
    best_score = 0

    for field_name, patterns in FIELD_MAPPING_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, search_text, re.IGNORECASE):
                # Score based on where the match was found
                score = 60  # base
                if re.search(pattern, _normalize(name), re.IGNORECASE):
                    score = 85  # name attribute match
                elif re.search(pattern, _normalize(field_id), re.IGNORECASE):
                    score = 80  # id attribute match
                elif re.search(pattern, _normalize(placeholder), re.IGNORECASE):
                    score = 75  # placeholder match
                elif re.search(pattern, _normalize(label), re.IGNORECASE):
                    score = 70  # label match
                elif re.search(pattern, _normalize(aria_label), re.IGNORECASE):
                    score = 70  # aria-label match

                if score > best_score:
                    best_score = score
                    best_match = field_name

    if best_match:
        return best_match, best_score

    # Fallback: generate a name from available info
    if name:
        return name[:30], 30
    if field_id:
        return field_id[:30], 25

    return "field_unknown", 10


def classify_button(descriptor: Dict[str, Any]) -> Tuple[str, int]:
    """
    Classify a button into a standard action name.

    Returns:
        Tuple of (button_type, confidence_score) where confidence is 0-100.
    """
    text = _normalize(descriptor.get("text", ""))
    name = _normalize(descriptor.get("name", ""))
    aria_label = _normalize(descriptor.get("ariaLabel", ""))
    href = descriptor.get("href", "").lower()
    form_action = descriptor.get("formAction", "").lower()

    search_text = f"{text} {name} {aria_label}"

    best_match = None
    best_score = 0

    for button_type, patterns in BUTTON_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, search_text, re.IGNORECASE):
                score = 90 if re.search(pattern, text, re.IGNORECASE) else 70
                if score > best_score:
                    best_score = score
                    best_match = button_type

    # Check href for navigation buttons
    if not best_match and href:
        if "checkout" in href or "commande" in href:
            return "proceed_checkout", 75
        if "cart" in href or "panier" in href:
            return "add_to_cart", 70
        if "payment" in href or "paiement" in href:
            return "go_to_payment", 70

    # Check form action
    if not best_match and form_action:
        if "cart" in form_action:
            return "add_to_cart", 80

    # Check type="submit" as weak signal
    if not best_match and descriptor.get("type") == "submit":
        return "continue", 50

    if best_match:
        return best_match, best_score

    return "unknown_button", 10


def classify_iframe(descriptor: Dict[str, str]) -> Tuple[Optional[str], int]:
    """
    Classify an iframe as a payment gateway.

    Returns:
        Tuple of (gateway_name, confidence) or (None, 0) if not a payment iframe.
    """
    src = descriptor.get("src", "").lower()
    name = descriptor.get("name", "").lower()
    title = descriptor.get("title", "").lower()
    testid = descriptor.get("testid", "").lower()
    parent_testid = descriptor.get("parentTestid", "").lower()
    class_name = descriptor.get("className", "").lower()
    aria_label = descriptor.get("ariaLabel", "").lower()
    data_attrs = descriptor.get("dataAttrs", "").lower()
    parent_class = descriptor.get("parentClass", "").lower()
    parent_id = descriptor.get("parentId", "").lower()

    # Primary search: src URL (most reliable)
    src_text = src
    # Secondary search: all other attributes
    attr_text = f"{name} {title} {testid} {parent_testid} {class_name} {aria_label} {data_attrs} {parent_class} {parent_id}"
    full_text = f"{src_text} {attr_text}"

    # 1. Match by URL src patterns (highest confidence)
    for gateway, patterns in PAYMENT_IFRAME_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, src_text, re.IGNORECASE):
                return gateway, 95

    # 2. Match by attribute-only patterns (e.g. name/id/data-testid for embedded iframes)
    for gateway, patterns in PAYMENT_IFRAME_ATTR_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, attr_text, re.IGNORECASE):
                return gateway, 85

    # 3. Generic name/id matching for "card", "payment", "stripe", "braintree"
    generic_payment_patterns = [
        (r"stripe", "stripe"),
        (r"braintree", "braintree"),
        (r"adyen", "adyen"),
        (r"mollie", "mollie"),
        (r"paypal", "paypal"),
    ]
    id_name_text = f"{name} {descriptor.get('id', '').lower()} {class_name}"
    for pattern, gateway in generic_payment_patterns:
        if re.search(pattern, id_name_text, re.IGNORECASE):
            return gateway, 75

    # 4. Very generic: id/name containing "card" or "payment"
    if re.search(r"card|payment", id_name_text, re.IGNORECASE):
        # Cannot determine provider, return generic
        return "unknown_payment", 50

    return None, 0


def _classify_iframe_field_type(
    descriptor: Dict[str, str], provider: str
) -> Tuple[str, int]:
    """
    Determine what payment field an iframe represents (cardNumber, expiryDate, cvv).

    Uses provider-specific patterns from PAYMENT_IFRAME_FIELD_MAP matched against
    the iframe's src, name, id, title, data-testid, and parent attributes.

    Args:
        descriptor: Raw iframe data from the JS scanner.
        provider: Detected payment provider (e.g. "stripe", "mollie").

    Returns:
        Tuple of (field_type, confidence). field_type is one of
        "cardNumber", "expiryDate", "cvv", or "unknown".
    """
    src = descriptor.get("src", "").lower()
    name = descriptor.get("name", "").lower()
    iframe_id = descriptor.get("id", "").lower()
    title = descriptor.get("title", "").lower()
    testid = descriptor.get("testid", "").lower()
    parent_testid = descriptor.get("parentTestid", "").lower()
    class_name = descriptor.get("className", "").lower()
    aria_label = descriptor.get("ariaLabel", "").lower()
    data_attrs = descriptor.get("dataAttrs", "").lower()
    parent_class = descriptor.get("parentClass", "").lower()
    parent_id = descriptor.get("parentId", "").lower()

    search_text = (
        f"{src} {name} {iframe_id} {title} {testid} {parent_testid} "
        f"{class_name} {aria_label} {data_attrs} {parent_class} {parent_id}"
    )

    # Try provider-specific field map first
    field_patterns = PAYMENT_IFRAME_FIELD_MAP.get(provider, [])
    for pattern, field_type in field_patterns:
        if re.search(pattern, search_text, re.IGNORECASE):
            return field_type, 90

    # Generic fallback patterns
    generic_field_patterns = [
        (r"card.?number|cc.?number|credit.?card.?num|cardNumber", "cardNumber"),
        (r"expir|validity|mm.?yy|expiryDate|card.?expiry", "expiryDate"),
        (r"cvv|cvc|csc|cvx|security.?code|verif", "cvv"),
    ]
    for pattern, field_type in generic_field_patterns:
        if re.search(pattern, search_text, re.IGNORECASE):
            return field_type, 70

    return "unknown", 30


# ========== MAIN SCANNER FUNCTIONS ==========

def scan_page_fields(page) -> List[Dict[str, Any]]:
    """
    Scan the current page for form fields and classify them.

    Args:
        page: Playwright Page object

    Returns:
        List of detected fields with:
        - field_name: Standard name (email, first_name, etc.)
        - selector: CSS selector to target the element
        - interaction: How to interact (input, dropdown, etc.)
        - confidence: Detection confidence (0-100)
    """
    try:
        raw_fields = page.evaluate(SCAN_FIELDS_JS)
    except Exception:
        return []

    results = []
    used_names = set()

    for descriptor in raw_fields:
        if descriptor.get("disabled") or descriptor.get("readonly"):
            continue

        field_name, confidence = classify_field(descriptor)

        # Skip low-confidence detections
        if confidence < 40:
            continue

        # Determine interaction type
        tag = descriptor.get("tag", "").upper()
        field_type = descriptor.get("type", "").lower()

        if tag == "SELECT":
            interaction = "dropdown"
        elif field_type in ("checkbox", "radio"):
            interaction = "input"
        else:
            interaction = "input"

        # Handle duplicate names
        original_name = field_name
        counter = 1
        while field_name in used_names:
            counter += 1
            field_name = f"{original_name}_{counter}"
        used_names.add(field_name)

        results.append({
            "field_name": field_name,
            "selector": descriptor.get("selector", ""),
            "interaction": interaction,
            "confidence": confidence,
            "type": field_type,
            "tag": tag,
            "_raw": descriptor,
        })

    # Sort by confidence (highest first)
    results.sort(key=lambda x: -x["confidence"])

    return results


def scan_page_buttons(page) -> List[Dict[str, Any]]:
    """
    Scan the current page for clickable buttons and classify them.

    Returns:
        List of detected buttons with:
        - button_type: Standard type (add_to_cart, continue, submit_order, etc.)
        - selector: CSS selector
        - text: Button text content
        - confidence: Detection confidence (0-100)
    """
    try:
        raw_buttons = page.evaluate(SCAN_BUTTONS_JS)
    except Exception:
        return []

    results = []

    for descriptor in raw_buttons:
        button_type, confidence = classify_button(descriptor)

        if confidence < 30:
            continue

        results.append({
            "button_type": button_type,
            "selector": descriptor.get("selector", ""),
            "text": descriptor.get("text", ""),
            "confidence": confidence,
            "position_y": descriptor.get("rect", {}).get("y", 0),
            "_raw": descriptor,
        })

    # Sort by confidence (highest first)
    results.sort(key=lambda x: -x["confidence"])

    return results


def scan_payment_iframes(page) -> List[Dict[str, Any]]:
    """
    Scan the page for payment gateway iframes and identify individual card fields.

    Detects iframes from Stripe, Mollie, Adyen, PayPal, Braintree, Payline,
    and PayTR using URL src patterns, data-testid, name/id attributes, and
    parent element clues.

    For each detected iframe, attempts to classify which card field it
    represents (cardNumber, expiryDate, cvv) using provider-specific patterns.

    Returns:
        List of detected payment iframes with:
        - provider: Payment gateway name (stripe, mollie, paypal, etc.)
        - iframe_selector: CSS selector for the iframe element
        - field_type: Card field type (cardNumber, expiryDate, cvv, or unknown)
        - confidence: Detection confidence (0-100)
        - gateway: Alias for provider (backwards compatibility)
        - selector: Alias for iframe_selector (backwards compatibility)
        - src: The iframe src URL
    """
    try:
        raw_iframes = page.evaluate(SCAN_IFRAMES_JS)
    except Exception:
        return []

    results = []

    for descriptor in raw_iframes:
        gateway, gateway_confidence = classify_iframe(descriptor)

        if gateway and gateway_confidence >= 50:
            # Determine which card field this iframe represents
            field_type, field_confidence = _classify_iframe_field_type(
                descriptor, gateway
            )

            # Overall confidence is the minimum of gateway and field detection
            overall_confidence = min(gateway_confidence, field_confidence)

            results.append({
                # New standard keys
                "provider": gateway,
                "iframe_selector": descriptor.get("selector", ""),
                "field_type": field_type,
                "confidence": overall_confidence,
                # Backwards-compatible keys
                "gateway": gateway,
                "selector": descriptor.get("selector", ""),
                "src": descriptor.get("src", ""),
                "_raw": descriptor,
            })

    # Sort by provider then field_type for predictable ordering
    field_order = {"cardNumber": 0, "expiryDate": 1, "cvv": 2, "unknown": 3}
    results.sort(
        key=lambda x: (x["provider"], field_order.get(x["field_type"], 99))
    )

    return results


def find_best_button(page, button_type: str) -> Optional[Dict[str, Any]]:
    """
    Find the best matching button of a given type on the current page.

    Args:
        page: Playwright Page object
        button_type: One of 'add_to_cart', 'proceed_checkout', 'continue', 'submit_order', etc.

    Returns:
        The best matching button dict, or None if not found.
    """
    buttons = scan_page_buttons(page)

    for btn in buttons:
        if btn["button_type"] == button_type and btn["confidence"] >= 50:
            return btn

    return None


def build_universal_selectors(page) -> Dict[str, Dict[str, Any]]:
    """
    Build a complete selectors dict compatible with site_config.json format.

    Scans the page for all fields and returns a dict ready to be used
    by injection_engine's run_injection().

    Returns:
        Dict mapping field_name -> {"selector": str, "interaction": str, ...}
    """
    fields = scan_page_fields(page)
    buttons = scan_page_buttons(page)

    selectors = {}

    # Add form fields
    for field in fields:
        if field["confidence"] >= 60:
            selectors[field["field_name"]] = {
                "selector": field["selector"],
                "interaction": field["interaction"],
                "_auto_detected": True,
                "_confidence": field["confidence"],
            }

    # Add the best action buttons
    button_priority = [
        "add_to_cart", "proceed_checkout", "continue",
        "go_to_shipping", "go_to_payment", "submit_order"
    ]

    for btn_type in button_priority:
        for btn in buttons:
            if btn["button_type"] == btn_type and btn["confidence"] >= 50:
                key = f"{btn_type}_button"
                if key not in selectors:
                    selectors[key] = {
                        "selector": btn["selector"],
                        "interaction": "button",
                        "_auto_detected": True,
                        "_confidence": btn["confidence"],
                        "wait_after": 2.0,
                    }
                break  # Only take the best match per type

    return selectors
