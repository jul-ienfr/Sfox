#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Iframe Handler - Gestion des champs de paiement dans les iframes (Mollie, Stripe, etc.).

Extrait depuis injection_engine.py pour modularisation.
"""

import re
import time
import random
import logging
from typing import Any, Dict, Optional

from core.exceptions import IframeNotFoundError, ElementNotVisible, CheckoutTimeoutError

_logger = logging.getLogger("checkout.iframe_handler")

# Type hints uniquement pour éviter les imports circulaires
try:
    from playwright.sync_api import Page, Locator
except ImportError:
    Page = Any
    Locator = Any

Logger = Any  # Logger custom du projet


def extract_iframe_selector(compound_selector: str) -> str:
    """Extrait le sélecteur iframe seul depuis un sélecteur composé (ex: "iframe[id*='X'] input" -> "iframe[id*='X']").
    frame_locator() requiert uniquement le sélecteur de l'iframe, pas les descendants."""
    if not compound_selector or "iframe" not in compound_selector.lower():
        return compound_selector
    m = re.search(r"iframe\[[^\]]+\]", compound_selector, re.I)
    if m:
        return m.group(0)
    m = re.search(r"iframe\#[^\s,>+~]+", compound_selector, re.I)
    if m:
        return m.group(0)
    m = re.search(r"iframe\.[^\s,>+~]+", compound_selector, re.I)
    if m:
        return m.group(0)
    return compound_selector.split()[0] if " " in compound_selector else compound_selector


# Alias pour rétrocompatibilité
_extract_iframe_selector = extract_iframe_selector


def fill_iframe_input(page: Page, iframe_selector: str, value: str, field_name: str, logger: Logger, merged_config: Dict[str, Any]) -> bool:
    """
    Remplit un champ input à l'intérieur d'une iframe (Mollie, Stripe, etc.).
    - iframe_selector: sélecteur CSS de l'iframe
    - value: valeur à saisir
    - Retourne True si succès, False sinon
    """
    # Import local pour éviter circularité
    from injection_engine import element_exists_fast

    max_retries = 3

    timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    iframe_wait_for_ms = timeouts.get("iframe_wait_for_ms", 2000)
    iframe_click_timeout_ms = timeouts.get("iframe_click_timeout_ms", 1500)
    iframe_retry_delay_sec = timeouts.get("iframe_retry_delay_sec", 0.3)
    iframe_after_click_min = timeouts.get("iframe_after_click_delay_min", 0.05)
    iframe_after_click_max = timeouts.get("iframe_after_click_delay_max", 0.1)

    clean_value = str(value)
    if "expiry" in field_name.lower() or "expirydate" in iframe_selector.lower():
        clean_value = clean_value.replace("/", "").replace("-", "").replace(" ", "")

    iframe_only_sel = extract_iframe_selector(iframe_selector)

    for attempt in range(max_retries):
        try:
            if not element_exists_fast(page, iframe_only_sel):
                if attempt < max_retries - 1:
                    logger.write("RETRY", f"{field_name} iframe non trouvée (tentative {attempt + 2}/{max_retries})", "YELLOW")
                    time.sleep(iframe_retry_delay_sec * 2)
                    continue
                else:
                    logger.write("ERR", f"Iframe '{field_name}' introuvable: {iframe_only_sel}", "RED")
                    return False

            frame = page.frame_locator(iframe_only_sel).first
            input_locator = frame.locator("input").first
            input_locator.wait_for(state="visible", timeout=iframe_wait_for_ms)
            time.sleep(random.uniform(0.05, 0.12))
            input_locator.click(timeout=iframe_click_timeout_ms)
            time.sleep(random.uniform(iframe_after_click_min, iframe_after_click_max))

            typing_behavior = merged_config.get("typing_behavior", {})
            delay_min = typing_behavior.get("delay_min_ms", 30)
            delay_max = typing_behavior.get("delay_max_ms", 80)

            for char in clean_value:
                input_locator.type(char, delay=0)
                time.sleep(random.uniform(delay_min, delay_max) / 1000.0)

            logger.write("OK", f"Champ iframe '{field_name}' rempli", "GREEN")
            return True

        except (IframeNotFoundError, ElementNotVisible, CheckoutTimeoutError) as e:
            if attempt < max_retries - 1:
                logger.write("RETRY", f"{field_name} iframe (tentative {attempt + 2}/{max_retries})", "YELLOW")
                time.sleep(iframe_retry_delay_sec)
            else:
                logger.write("ERR", f"Echec iframe '{field_name}': {str(e)[:100]}", "RED")
    return False


def check_iframe_field_status(page: Page, iframe_selector: str, field_name: str) -> Optional[str]:
    """
    Vérifie l'état d'un champ iframe (Mollie/Stripe) via les indicateurs de validation.
    Retourne:
    - "__IFRAME_VALID__" si le champ semble valide
    - "__IFRAME_ERROR__" si le champ a une erreur
    - "__IFRAME_EMPTY__" si le champ semble vide
    - "__IFRAME_UNKNOWN__" si impossible à déterminer
    """
    try:
        container_selector = iframe_selector.replace(" iframe", "").replace("iframe", "").strip()
        if not container_selector:
            container_selector = iframe_selector

        status = page.evaluate("""(containerSel) => {
            let container = document.querySelector(containerSel);
            if (!container) {
                const iframe = document.querySelector(containerSel + ' iframe') || document.querySelector(containerSel);
                container = iframe ? iframe.parentElement : null;
            }
            if (!container) return 'unknown';

            const checkElement = (el) => {
                if (!el) return null;
                const classes = (el.className || '').toLowerCase();
                const attrs = {
                    ariaInvalid: el.getAttribute('aria-invalid'),
                    dataValid: el.getAttribute('data-valid'),
                    dataFilled: el.getAttribute('data-filled'),
                    dataError: el.getAttribute('data-error')
                };

                if (classes.includes('error') || classes.includes('invalid') ||
                    attrs.ariaInvalid === 'true' || attrs.dataError === 'true') {
                    return 'error';
                }

                if (classes.includes('valid') || classes.includes('--valid') ||
                    attrs.dataValid === 'true') {
                    return 'valid';
                }

                if (classes.includes('filled') || classes.includes('--filled') ||
                    classes.includes('has-value') || attrs.dataFilled === 'true') {
                    return 'filled';
                }

                return null;
            };

            let el = container;
            for (let i = 0; i < 4 && el; i++) {
                const status = checkElement(el);
                if (status) return status;
                el = el.parentElement;
            }

            for (const child of container.children) {
                const status = checkElement(child);
                if (status) return status;
            }

            const iframe = container.querySelector('iframe') || (container.tagName === 'IFRAME' ? container : null);
            if (iframe && iframe.offsetHeight > 10) {
                return 'present';
            }

            return 'unknown';
        }""", container_selector)

        if status == "error":
            return "__IFRAME_ERROR__"
        elif status == "valid" or status == "filled":
            return "__IFRAME_VALID__"
        elif status == "present":
            return "__IFRAME_PRESENT__"
        else:
            return "__IFRAME_UNKNOWN__"

    except Exception:
        return "__IFRAME_UNKNOWN__"


# Alias pour rétrocompatibilité avec injection_engine
_check_iframe_field_status = check_iframe_field_status
