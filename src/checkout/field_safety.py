#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Field Safety Module (P1 items)
Fonctions de securite et validation pour les champs de checkout :
- #20 : Validation pre-injection des valeurs
- #22 : Nettoyage champs pre-remplis
- #30 : Degradation gracieuse (required vs optional)
- #42 : Honeypot field detection
- #41 : Element overlay detection
"""

import re
import time
import logging
from typing import Optional, Tuple, Dict, Any

_logger = logging.getLogger("checkout.field_safety")


# ─────────────────────────────────────────────────────────
# #20 - Validation pre-injection des valeurs
# ─────────────────────────────────────────────────────────

def luhn_check(card_number: str) -> bool:
    """Valide un numero de carte par l'algorithme de Luhn."""
    digits = re.sub(r'\D', '', str(card_number))
    if len(digits) < 13 or len(digits) > 19:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        n = int(d)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


_FIELD_VALIDATORS = {
    "email": lambda v: bool(re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', str(v))),
    "phone": lambda v: len(re.sub(r'\D', '', str(v))) >= 8,
    "zip": lambda v: len(str(v).strip()) >= 3,
    "postal_code": lambda v: len(str(v).strip()) >= 3,
    "card_number": luhn_check,
    "card_expiry": lambda v: bool(re.match(r'^\d{2}\s*/?\s*\d{2,4}$', str(v))),
    "card_exp_month": lambda v: 1 <= int(re.sub(r'\D', '', str(v)) or 0) <= 12,
    "card_exp_year": lambda v: int(re.sub(r'\D', '', str(v)) or 0) >= 24,
    "card_cvc": lambda v: 3 <= len(re.sub(r'\D', '', str(v))) <= 4,
    "cvv": lambda v: 3 <= len(re.sub(r'\D', '', str(v))) <= 4,
}


def validate_before_injection(field_name: str, value: Any) -> Tuple[bool, str]:
    """Valide une valeur avant injection dans un champ.

    Returns:
        (is_valid, error_message)
    """
    if value is None or str(value).strip() == "":
        return False, "valeur vide"

    # Chercher un validateur par nom de champ (match partiel)
    for pattern, validator in _FIELD_VALIDATORS.items():
        if pattern in field_name.lower():
            try:
                if not validator(value):
                    return False, f"validation {pattern} echouee pour '{str(value)[:20]}'"
            except (ValueError, TypeError):
                return False, f"erreur validation {pattern}"
            break

    return True, ""


# ─────────────────────────────────────────────────────────
# #22 - Nettoyage champs pre-remplis
# ─────────────────────────────────────────────────────────

def clear_field_before_injection(page, element, expected_value: str, logger=None) -> bool:
    """Nettoie un champ pre-rempli avant injection.

    Methode 1 : triple-click + Delete (selectionne tout le contenu)
    Methode 2 : Ctrl+A + Backspace (fallback)

    Returns:
        True si le champ est pret pour l'injection.
    """
    try:
        current_value = element.input_value()
    except Exception:
        current_value = ""

    if not current_value or current_value.strip() == "":
        return True  # Champ deja vide

    # Si la valeur est deja correcte, pas besoin de nettoyer
    if current_value.strip() == str(expected_value).strip():
        return True

    if logger:
        logger.write("CLEAR", f"Champ pre-rempli detecte: '{current_value[:30]}' -> nettoyage", "YELLOW")

    # Methode 1 : triple-click + Delete
    try:
        element.click(click_count=3, timeout=2000)
        time.sleep(0.05)
        page.keyboard.press("Delete")
        time.sleep(0.05)
        remaining = element.input_value()
        if not remaining or remaining.strip() == "":
            return True
    except Exception:
        pass

    # Methode 2 : Ctrl+A + Backspace
    try:
        element.click(timeout=2000)
        page.keyboard.press("Control+a")
        time.sleep(0.03)
        page.keyboard.press("Backspace")
        time.sleep(0.05)
        remaining = element.input_value()
        if not remaining or remaining.strip() == "":
            return True
    except Exception:
        pass

    # Methode 3 : element.clear()
    try:
        element.clear()
        return True
    except Exception:
        pass

    return False


# ─────────────────────────────────────────────────────────
# #30 - Degradation gracieuse (required vs optional)
# ─────────────────────────────────────────────────────────

def is_field_required(page, element, field_config: Dict[str, Any]) -> bool:
    """Determine si un champ est requis (HTML + config).

    Verifie :
    - Attribut HTML required
    - aria-required="true"
    - Asterisque dans le label
    - Config explicite skip_if_not_found
    """
    # Config explicite : si skip_if_not_found=True, le champ est optionnel
    if field_config.get("skip_if_not_found", False):
        return False

    # Config explicite : required=True dans s_data
    if field_config.get("required", None) is not None:
        return field_config["required"]

    # Detection HTML
    try:
        is_required = element.evaluate("""el => {
            if (el.required || el.getAttribute('aria-required') === 'true') return true;
            // Chercher asterisque dans le label associe
            const label = el.labels?.[0] || document.querySelector('label[for="' + el.id + '"]');
            if (label && /\\*/.test(label.textContent)) return true;
            // Chercher classe required sur le parent
            const parent = el.closest('.form-group, .form-field, .field');
            if (parent && parent.classList.contains('required')) return true;
            return false;
        }""")
        return bool(is_required)
    except Exception:
        # Par defaut, considerer comme optionnel si on ne peut pas determiner
        return False


# ─────────────────────────────────────────────────────────
# #41 - Element overlay detection
# ─────────────────────────────────────────────────────────

# Selecteurs pour fermer les overlays courants
OVERLAY_CLOSE_SELECTORS = [
    "button.close", "[aria-label='Close']", "[aria-label='Fermer']",
    ".modal-close", ".popup-close", ".overlay-close",
    "button[data-dismiss='modal']", ".close-button", ".btn-close",
    "[class*='dismiss']", "[class*='close-modal']",
]


def is_element_clickable(page, element) -> Tuple[bool, str]:
    """Verifie si un element est cliquable (pas masque par un overlay).

    Returns:
        (is_clickable, reason)
    """
    try:
        result = element.evaluate("""el => {
            const rect = el.getBoundingClientRect();
            if (rect.width === 0 || rect.height === 0) return {ok: false, reason: 'zero_size'};
            const cx = rect.left + rect.width / 2;
            const cy = rect.top + rect.height / 2;
            const top = document.elementFromPoint(cx, cy);
            if (!top) return {ok: false, reason: 'no_element_at_point'};
            if (el.contains(top) || top.contains(el) || el === top) return {ok: true, reason: ''};
            // Un autre element est au dessus
            const topTag = top.tagName + (top.className ? '.' + top.className.split(' ')[0] : '');
            return {ok: false, reason: 'obscured_by_' + topTag.substring(0, 50)};
        }""")
        return result.get("ok", True), result.get("reason", "")
    except Exception:
        return True, ""  # En cas d'erreur, supposer cliquable


def try_close_overlay(page, logger=None) -> bool:
    """Tente de fermer un overlay/modal bloquant.

    Returns:
        True si un overlay a ete ferme.
    """
    # 1. Boutons de fermeture
    for sel in OVERLAY_CLOSE_SELECTORS:
        try:
            btn = page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click(timeout=2000)
                if logger:
                    logger.write("OVERLAY", f"Overlay ferme via {sel[:40]}", "CYAN")
                time.sleep(0.3)
                return True
        except Exception:
            continue

    # 2. Touche Escape
    try:
        page.keyboard.press("Escape")
        time.sleep(0.3)
        if logger:
            logger.write("OVERLAY", "Escape envoye pour fermer overlay", "CYAN")
        return True
    except Exception:
        pass

    return False


# ─────────────────────────────────────────────────────────
# #42 - Honeypot field detection
# ─────────────────────────────────────────────────────────

HONEYPOT_NAME_PATTERNS = [
    "honeypot", "hp_", "hpfield", "trap", "bot_check",
    "confirm_email_address", "address2_confirm",
    "fax", "company_fax", "url_field", "website_url",
]


def is_honeypot(page, element, field_name: str) -> bool:
    """Detecte si un element est un honeypot anti-bot.

    Verifie :
    - Nom du champ suspect
    - Element cache (display:none, visibility:hidden, opacity:0)
    - Position hors ecran (left:-9999px)
    - Taille zero du parent
    - tabindex negatif
    - aria-hidden
    """
    # 1. Nom du champ suspect
    fname_lower = field_name.lower()
    if any(hp in fname_lower for hp in HONEYPOT_NAME_PATTERNS):
        return True

    # 2. Detection CSS/DOM
    try:
        is_hp = element.evaluate("""el => {
            const style = window.getComputedStyle(el);
            // Cache par CSS
            if (style.display === 'none' || style.visibility === 'hidden') return true;
            if (parseFloat(style.opacity) === 0) return true;
            // Position hors ecran
            const rect = el.getBoundingClientRect();
            if (rect.left < -5000 || rect.top < -5000) return true;
            // Taille zero
            if (rect.width === 0 && rect.height === 0) return true;
            // tabindex negatif
            if (el.tabIndex < 0) return true;
            // aria-hidden
            if (el.getAttribute('aria-hidden') === 'true') return true;
            // Parent cache avec height/width 0
            const parent = el.parentElement;
            if (parent) {
                const ps = window.getComputedStyle(parent);
                if (ps.display === 'none' || ps.overflow === 'hidden') {
                    const pr = parent.getBoundingClientRect();
                    if (pr.height === 0 || pr.width === 0) return true;
                }
            }
            // Pas de label associe (souvent signe de honeypot)
            const hasLabel = el.labels?.length > 0 || document.querySelector('label[for="' + el.id + '"]');
            const name = (el.name || '').toLowerCase();
            if (!hasLabel && /honey|trap|hp_|bot/.test(name)) return true;
            return false;
        }""")
        return bool(is_hp)
    except Exception:
        return False
