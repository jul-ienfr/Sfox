#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Field Filler - Remplissage sécurisé de champs avec retry et comportement humain.

Extrait depuis injection_engine.py pour modularisation.
Fonctions principales: secure_fill_input, get_field_value, verify_and_retry_phase.
"""

import time
import random
import secrets
import string
import logging
from typing import Any, Dict, List, Optional, Set, Tuple, TYPE_CHECKING

from core.exceptions import (
    CheckoutError, ElementNotVisible, CheckoutTimeoutError,
)
from checkout.resilience import is_stale_error
from checkout.error_handler import ErrorAction
from checkout.field_safety import (
    validate_before_injection, clear_field_before_injection,
    is_field_required, is_honeypot,
)
from checkout.advanced import handle_address_autocomplete, is_autocomplete_field
from checkout.country_rules import normalize_phone_for_country

_logger = logging.getLogger("checkout.field_filler")

if TYPE_CHECKING:
    from checkout_runner import ProfileManager

try:
    from playwright.sync_api import Page, Locator
except ImportError:
    Page = Any
    Locator = Any

Logger = Any


# --- Helpers d'identité/téléphone ---

def _get_country_dial_codes() -> Dict[str, str]:
    """Retourne le mapping code pays -> indicatif téléphonique."""
    # Import local pour éviter circularité
    from injection_engine import _get_country_dial_codes as _orig
    return _orig()


def _get_alpha3_to_alpha2() -> Dict[str, str]:
    """Retourne le mapping alpha3 -> alpha2."""
    from injection_engine import _get_alpha3_to_alpha2 as _orig
    return _orig()


def identity_country_code(ident: Dict, country_codes: Dict) -> str:
    """Retourne le code pays (2 lettres) depuis identity."""
    c = (ident.get("country") or "").strip()
    if len(c) == 2:
        return c.upper()
    if len(c) == 3:
        return _get_alpha3_to_alpha2().get(c.upper(), c.upper())
    for code, name in (country_codes or {}).items():
        if name and (name == c or (isinstance(c, str) and c.lower() == str(name).lower())):
            return code.upper()
    return "FR"


# Alias pour rétrocompatibilité
_identity_country_code = identity_country_code


def phone_national_for_paypal(phone: str, country_code: str) -> str:
    """Retourne le numéro national sans indicatif (PayPal affiche déjà l'indicatif)."""
    if not phone or not isinstance(phone, str):
        return ""
    s = phone.strip()
    digits = "".join(ch for ch in s if ch.isdigit())
    dial_codes = _get_country_dial_codes()
    alpha2 = country_code.upper() if len(country_code) == 2 else _get_alpha3_to_alpha2().get(country_code.upper(), country_code.upper())
    dial = dial_codes.get(alpha2, "")
    if not dial:
        return s
    if digits.startswith(dial) and len(digits) > len(dial):
        national = digits[len(dial):]
        if alpha2 == "FR" and len(national) >= 9:
            return "0" + national[:9]
        return national
    if s.startswith("+") or s.startswith("00"):
        if digits.startswith(dial) and len(digits) > len(dial):
            national = digits[len(dial):]
            if alpha2 == "FR" and len(national) >= 9:
                return "0" + national[:9]
            return national
    return s


_phone_national_for_paypal = phone_national_for_paypal


def get_or_create_site_password(pm: 'ProfileManager', site_domain: str) -> str:
    """Retourne le mot de passe du site. Genere et sauvegarde si absent."""
    ident = pm.data.setdefault("identity", {})
    site_passwords = ident.setdefault("site_passwords", {})
    pwd = site_passwords.get(site_domain) or ident.get("account_password", "")
    if not pwd:
        alphabet = string.ascii_letters + string.digits + "!@#$%&*"
        pwd = ''.join(secrets.choice(alphabet) for _ in range(16))
        site_passwords[site_domain] = pwd
        pm.save()
    return pwd


# --- Résolution de valeur ---

def get_field_value(field_name: str, profile_data: Dict, selector_config: Dict, country_codes: Dict) -> str:
    """Récupère la valeur d'un champ depuis le profil (avec support address_street_only)."""
    ident = profile_data.get("identity", {})
    pay = profile_data.get("payment", {})

    if selector_config.get("value_source") == "address_street_only":
        address = ident.get("address", "")
        if "," in address:
            return address.split(",")[0].strip()
        return address

    if "value_template" in selector_config:
        template = selector_config["value_template"]
        country_code = ident.get("country", "")
        country_name = country_codes.get(country_code, country_code)
        data = {
            "first_name": ident.get("first_name", ""),
            "last_name": ident.get("last_name", ""),
            "address": ident.get("address", ""),
            "zip_code": ident.get("zip_code", ""),
            "city": ident.get("city", ""),
            "state": ident.get("state", ""),
            "country": country_name
        }
        result = template
        for key, val in data.items():
            result = result.replace(f"{{{key}}}", str(val))
        return result

    field_mapping = {
        "first_name": ("identity", "first_name"),
        "last_name": ("identity", "last_name"),
        "email": ("identity", "email"),
        "phone": ("identity", "phone"),
        "address": ("identity", "address"),
        "city": ("identity", "city"),
        "state": ("identity", "state"),
        "zip_code": ("identity", "zip_code"),
        "country": ("identity", "country"),
        "card_number": ("payment", "card_number"),
        "expiry": ("payment", "expiry"),
        "cvv": ("payment", "cvv"),
        "card_name": None,
        "invoice_title": ("identity", "invoice_title"),
        "tax_office": ("identity", "tax_office"),
        "tax_number": ("identity", "tax_number"),
    }

    if field_name == "card_name":
        return f"{ident.get('first_name', '')} {ident.get('last_name', '')}".strip()

    if field_name == "gender":
        return str(ident.get("gender", "1")).strip()

    if field_name == "expiry":
        return (pay.get("expiry") or pay.get("card_expiry") or "").strip()

    if field_name == "donation_message":
        return (ident.get("donation_message") or ident.get("message") or "").strip()

    if field_name == "phone_paypal":
        phone = ident.get("phone", "")
        cc = identity_country_code(ident, country_codes)
        return phone_national_for_paypal(phone, cc)

    if field_name == "phone":
        phone = ident.get("phone", "")
        if phone:
            # Note: config._detected_country vient du caller
            cc = identity_country_code(ident, country_codes)
            try:
                phone = normalize_phone_for_country(phone, cc)
            except Exception:
                pass
            return phone

    if field_name in ("password", "account_password"):
        site_domain = profile_data.get("_site_domain", "")
        if site_domain:
            site_passwords = ident.get("site_passwords", {})
            return site_passwords.get(site_domain, "") or ident.get("account_password", "")
        return ident.get("account_password", "")

    if field_name == "state":
        val = ident.get("state", "")
        cc = identity_country_code(ident, country_codes)
        if not val and cc == "FR":
            zip_code = ident.get("zip_code", "")
            z = "".join(c for c in str(zip_code or "") if c.isdigit())
            if z.startswith("20"):
                return "2 - Corse"
            return "1 - France Metropolitaine"
        return val or ""

    if field_name in field_mapping:
        mapping = field_mapping[field_name]
        if mapping:
            section, key = mapping
            return profile_data.get(section, {}).get(key, "")

    return ""


# --- Transformations ---

def apply_field_transforms(field_name: str, value: Any, config: Dict[str, Any]) -> Any:
    """Applique les field_transforms du site."""
    if value is None:
        return value
    transforms = config.get("field_transforms", {}).get(field_name)
    if not transforms:
        return value
    sval = str(value).strip()
    if isinstance(transforms, dict) and sval in transforms:
        return transforms[sval]
    if transforms == "phone_french_national":
        if sval.startswith("+33"):
            return "0" + sval[3:].replace(" ", "")
        if sval.startswith("0033"):
            return "0" + sval[4:].replace(" ", "")
    if transforms == "phone_french_national_with_spaces":
        digits = "".join(c for c in sval if c.isdigit())
        if digits.startswith("33") and len(digits) >= 11:
            digits = "0" + digits[2:11]
        elif not digits.startswith("0") and len(digits) >= 9:
            digits = ("0" + digits)[:10]
        digits = digits[:10]
        if len(digits) >= 10:
            return f"{digits[0:2]} {digits[2:4]} {digits[4:6]} {digits[6:8]} {digits[8:10]}"
    return value


_apply_field_transforms = apply_field_transforms


# --- Comparaison de valeurs ---

def compare_values(current_raw: str, expected_raw: Any, should_clean_digits: bool) -> bool:
    """Compare deux valeurs, en nettoyant les chiffres si nécessaire."""
    from injection_engine import clean_digits
    if should_clean_digits:
        c_curr = clean_digits(current_raw)
        c_exp = clean_digits(expected_raw)
        if not c_curr or not c_exp:
            return c_curr == c_exp
        return c_curr.endswith(c_exp) or c_exp.endswith(c_curr)
    return (current_raw or "").strip().lower() == str(expected_raw).strip().lower()


# --- Lecture de valeur courante ---

def get_current_field_value(page: Page, s_data: Dict[str, Any], field_name: str, merged_config: Dict[str, Any] = None) -> Optional[str]:
    """Lit la valeur actuelle d'un champ (input ou select) sur la page."""
    from injection_engine import _effective_selectors
    from checkout.iframe_handler import check_iframe_field_status

    selector, selector_alt = _effective_selectors(s_data, merged_config or {})

    if "iframe" in selector.lower():
        return check_iframe_field_status(page, selector, field_name)

    _read_script = """(args) => {
        const selector = args[0], skipPopup = args[1];
        const isPopup = (el) => {
            if (!el) return false;
            const cls = (el.className || '').toString().toLowerCase();
            const formCls = (el.closest('form')?.className || '').toString().toLowerCase();
            const modal = el.closest('[class*="modal"],[class*="popup"],[class*="newsletter"],[id*="popup"]');
            return /popup|newsletter|klaviyo/.test(cls + ' ' + formCls) || !!modal;
        };
        const isVisible = (el) => el && el.offsetParent && el.getBoundingClientRect().width > 0 && el.getBoundingClientRect().height > 0;
        const readVal = (el) => {
            const tag = el.tagName.toLowerCase();
            if (tag === 'select') {
                const selected = el.options[el.selectedIndex];
                return selected ? (selected.value || selected.textContent || '').trim() : null;
            }
            return (el.value || '').trim() || null;
        };
        const els = Array.from(document.querySelectorAll(selector));
        for (const el of els) {
            if (skipPopup && isPopup(el)) continue;
            if (!isVisible(el)) continue;
            return readVal(el);
        }
        const first = document.querySelector(selector);
        return (first && !skipPopup) ? readVal(first) : null;
    }"""
    try:
        result = page.evaluate(_read_script, [selector, field_name == "email"])
        if result is not None:
            return result
    except Exception:
        pass

    for alt_sel in selector_alt:
        try:
            result = page.evaluate(_read_script, [alt_sel, field_name == "email"])
            if result is not None:
                return result
        except Exception:
            continue

    return None


_get_current_field_value = get_current_field_value


# --- Détection d'erreurs de champ ---

def detect_field_error_message(page: Page, s_data: Dict[str, Any], field_name: str) -> Optional[str]:
    """Détecte les messages d'erreur affichés sous/près d'un champ."""
    selector = s_data.get("selector", "")
    if not selector:
        return None

    try:
        error_message = page.evaluate("""(fieldSelector) => {
            const field = document.querySelector(fieldSelector);
            if (!field) return null;

            const errorSelectors = [
                '.error', '.error-message', '.field-error', '.input-error',
                '.invalid-feedback', '.validation-error', '.form-error',
                '[class*="error"]', '[class*="invalid"]',
                '.help-block.text-danger', '.text-error', '.text-danger',
                '[role="alert"]', '[aria-invalid="true"] + *'
            ];

            const checkSiblings = (el) => {
                if (!el || !el.parentElement) return null;
                for (const sibling of el.parentElement.children) {
                    if (sibling === el) continue;
                    for (const sel of errorSelectors) {
                        if (sibling.matches && sibling.matches(sel)) {
                            const text = (sibling.textContent || '').trim();
                            if (text && text.length < 200) return text;
                        }
                        const errorEl = sibling.querySelector && sibling.querySelector(sel);
                        if (errorEl) {
                            const text = (errorEl.textContent || '').trim();
                            if (text && text.length < 200) return text;
                        }
                    }
                }
                return null;
            };

            const checkParent = (el, depth = 0) => {
                if (!el || depth > 3) return null;
                const parent = el.parentElement;
                if (!parent) return null;
                for (const sel of errorSelectors) {
                    const errorEl = parent.querySelector(sel);
                    if (errorEl && errorEl !== el) {
                        const text = (errorEl.textContent || '').trim();
                        const style = window.getComputedStyle(errorEl);
                        if (text && text.length < 200 && style.display !== 'none' && style.visibility !== 'hidden') {
                            return text;
                        }
                    }
                }
                return checkParent(parent, depth + 1);
            };

            const describedBy = field.getAttribute('aria-describedby');
            if (describedBy) {
                const descEl = document.getElementById(describedBy);
                if (descEl) {
                    const classes = (descEl.className || '').toLowerCase();
                    if (classes.includes('error') || classes.includes('invalid')) {
                        const text = (descEl.textContent || '').trim();
                        if (text && text.length < 200) return text;
                    }
                }
            }

            let error = checkSiblings(field);
            if (error) return error;
            error = checkParent(field);
            if (error) return error;
            const label = field.labels && field.labels[0];
            if (label) {
                error = checkSiblings(label);
                if (error) return error;
            }
            return null;
        }""", selector)

        return error_message if error_message else None
    except Exception:
        return None


_detect_field_error_message = detect_field_error_message


# --- Vérification d'erreurs page ---

def check_for_errors(page: Page, config: Dict[str, Any], logger: Logger, timing: str = "after_verify") -> Optional[str]:
    """Vérifie si une erreur est affichée sur la page."""
    error_handlers = config.get("execution_settings", {}).get("error_handlers", [])
    if not error_handlers:
        return None

    def find_error_in_context(context, trigger_text, handler):
        error_locator = context.locator(f"text=/{trigger_text}/i")
        if error_locator.count() > 0 and error_locator.first.is_visible():
            error_msg = f"Erreur detectee : '{trigger_text}'"
            target_field = handler.get("target_field")
            if target_field:
                error_msg += f" (champ: {target_field})"
            logger.write("ERR", error_msg, "RED")
            if handler.get("fatal_if_match", False):
                logger.write("FATAL", "Arret du processus", "RED")
                return error_msg
        return None

    for handler in error_handlers:
        if handler.get("check_timing", "after_verify") != timing or not handler.get("trigger_text"):
            continue
        try:
            if (error := find_error_in_context(page, handler["trigger_text"], handler)):
                return error
            for frame in page.frames:
                if (error := find_error_in_context(frame, handler["trigger_text"], handler)):
                    return error
        except Exception:
            pass

    return None


# --- secure_fill_input (fonction principale) ---

def secure_fill_input(page: Page, s_data: Dict[str, Any], value: Any, field_name: str, logger: Logger, full_identity: Dict[str, Any], config: Dict[str, Any], country_codes: Dict[str, str], merged_config: Dict[str, Any]) -> bool:
    """Remplit un champ avec retry et comportement humain."""
    # Imports locaux
    from injection_engine import (
        _effective_selectors, find_element, element_exists_fast,
        _wait_for_selector_before, _check_pause, _click_or_tap,
        scroll_element_into_view, _selector_healing_log, get_typo_char,
    )

    max_field_retries = config.get("execution_settings", {}).get("max_field_retries", 3)
    selector, selector_alt = _effective_selectors(s_data, merged_config)
    nth = s_data.get("nth")

    timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    wait_before_sec = timeouts.get("wait_for_selector_before_sec", 3)
    element_visible_wait_ms = timeouts.get("element_visible_wait_ms", 1500)

    _wait_for_selector_before(page, s_data, timeout_sec=wait_before_sec, merged_config=merged_config)

    def _is_popup_or_newsletter_email(loc) -> bool:
        try:
            return bool(loc.evaluate("""el => {
                const cls = (el.className || '').toString().toLowerCase();
                const formCls = (el.closest('form')?.className || '').toString().toLowerCase();
                const parentCls = (el.parentElement?.className || '').toString().toLowerCase();
                const modal = el.closest('[class*="modal"],[class*="popup"],[class*="newsletter"],[id*="popup"]');
                return /popup|newsletter|klaviyo/.test(cls + ' ' + formCls + ' ' + parentCls) || !!modal;
            }"""))
        except Exception:
            return False

    def _log_selector_healing(alt_sel_used):
        if field_name not in _selector_healing_log:
            _selector_healing_log[field_name] = {"primary": selector, "used": alt_sel_used, "count": 0}
            logger.write("HEAL", f"{field_name}: selector principal '{selector[:40]}' KO, alt '{alt_sel_used[:40]}' OK", "YELLOW")
        _selector_healing_log[field_name]["count"] += 1

    def _find_field_element():
        if not element_exists_fast(page, selector):
            for alt_sel in selector_alt:
                if element_exists_fast(page, alt_sel):
                    el = find_element(page, alt_sel, merged_config=merged_config)
                    if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                        continue
                    if el:
                        _log_selector_healing(alt_sel)
                        return el
            el = find_element(page, selector, nth=nth, merged_config=merged_config)
            if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                el = None
            if el:
                return el
            for alt_sel in selector_alt:
                el = find_element(page, alt_sel, merged_config=merged_config)
                if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                    continue
                if el:
                    _log_selector_healing(alt_sel)
                    return el
            return None

        el = find_element(page, selector, nth=nth, merged_config=merged_config)
        if field_name == "email" and el and _is_popup_or_newsletter_email(el):
            el = None
        if not el and selector_alt:
            for i, alt_sel in enumerate(selector_alt):
                el = find_element(page, alt_sel, merged_config=merged_config)
                if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                    el = None
                if el:
                    _log_selector_healing(alt_sel)
                    logger.write("DBG", f"  Sélecteur principal échoué pour '{field_name}', alt[{i}]='{alt_sel}' utilisé", "YELLOW")
                    break
        return el

    el = None
    for find_attempt in range(2):
        el = _find_field_element()
        if el:
            try:
                el.wait_for(state="visible", timeout=element_visible_wait_ms)
            except (ElementNotVisible, CheckoutTimeoutError):
                if find_attempt == 0:
                    time.sleep(0.3)
                    continue
            break
        elif find_attempt == 0 and not s_data.get("skip_if_not_found"):
            time.sleep(0.2)

    if not el:
        if s_data.get("skip_if_not_found"):
            logger.write("SKIP", f"{field_name} (champ absent)", "YELLOW")
            return False
        if not is_field_required(page, None, s_data):
            logger.write("SKIP", f"{field_name} (optionnel, introuvable)", "YELLOW")
            return False
        logger.write("ERR", f"Echec remplissage '{field_name}': element introuvable avec le sélecteur '{selector}'", "RED")
        logger.write("DBG", f"  Sélecteurs essayés : principal='{selector}' + {len(selector_alt)} alt(s)", "CYAN")
        for i, alt in enumerate(selector_alt[:5]):
            logger.write("DBG", f"  alt[{i}]='{alt}'", "CYAN")
        return False

    try:
        if is_honeypot(page, el, field_name):
            logger.write("HONEY", f"{field_name}: honeypot detecte, skip", "YELLOW")
            return True
    except Exception:
        pass

    try:
        matched_tag = el.evaluate("el => el.tagName + (el.id ? '#'+el.id : '') + (el.name ? '[name='+el.name+']' : '') + ' text=' + (el.textContent || '').substring(0,50)")
        logger.write("DBG", f"  '{field_name}' trouvé : <{matched_tag}>", "GREEN")
    except Exception:
        pass

    final_value = value
    if field_name == "phone_paypal":
        final_value = get_field_value(field_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes) or value
    elif final_value is None or str(final_value).strip() == "":
        final_value = get_field_value(field_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes) or value
    final_value = apply_field_transforms(field_name, final_value, config)
    if final_value is None or str(final_value).strip() == "":
        logger.write("SKIP", f"{field_name} (valeur vide)", "YELLOW")
        return True

    _valid, _valid_msg = validate_before_injection(field_name, final_value)
    if not _valid:
        if not is_field_required(page, el, s_data):
            logger.write("SKIP", f"{field_name}: {_valid_msg} (champ optionnel)", "YELLOW")
            return True
        logger.write("ERR", f"{field_name}: {_valid_msg}", "RED")
        return False

    clear_field_before_injection(page, el, str(final_value), logger=logger)

    typing = merged_config.get('typing_behavior', {})
    is_mobile = merged_config.get('_is_mobile', False)
    if is_mobile:
        delay_min = typing.get('delay_min_ms_mobile', 85)
        delay_max = typing.get('delay_max_ms_mobile', 220)
        wait_min = typing.get('wait_after_fill_min_mobile', 0.45)
        wait_max = typing.get('wait_after_fill_max_mobile', 1.0)
    else:
        delay_min = typing.get('delay_min_ms', 40)
        delay_max = typing.get('delay_max_ms', 110)
        wait_min = typing.get('wait_after_fill_min', 0.3)
        wait_max = typing.get('wait_after_fill_max', 0.7)
    if s_data.get("autocomplete_aware"):
        wait_min = typing.get('wait_after_fill_min_autocomplete', 0.6)
        wait_max = typing.get('wait_after_fill_max_autocomplete', 1.2)
    tab_after = typing.get('tab_after_fill', True)
    typo_rate = float(typing.get('typo_rate_mobile', typing.get('typo_rate', 0))) if is_mobile else float(typing.get('typo_rate', 0))

    if is_autocomplete_field(field_name, s_data):
        try:
            if handle_address_autocomplete(page, el, str(final_value), logger=logger):
                logger.write(">>", f"{field_name} : {str(final_value)} (autocomplete)", "CYAN")
                return True
        except Exception:
            pass

    click_timeout = timeouts.get("click_timeout_ms", merged_config.get("engine_settings", {}).get("click_timeout_ms", 2000))
    for attempt in range(max_field_retries):
        try:
            _check_pause(merged_config, logger)
            scroll_element_into_view(page, el, merged_config)
            time.sleep(0.05)
            _click_or_tap(page, el, merged_config, timeout=click_timeout, force=True)
            time.sleep(0.05)
            el.clear()

            text = str(final_value)
            if typo_rate > 0 and len(text) > 0:
                for i, char in enumerate(text):
                    if i > 0 and i % 8 == 0:
                        _check_pause(merged_config, logger)
                    delay = random.randint(delay_min, delay_max)
                    if i > 0 and random.random() < typo_rate:
                        wrong_char = get_typo_char(char)
                        if char.isupper() and wrong_char.isalpha():
                            wrong_char = wrong_char.upper()
                        el.press_sequentially(wrong_char, delay=delay)
                        time.sleep(random.uniform(0.08, 0.22))
                        page.keyboard.press("Backspace")
                        time.sleep(random.uniform(0.04, 0.12))
                    el.press_sequentially(char, delay=delay)
            else:
                for i, char in enumerate(text):
                    if i > 0 and i % 8 == 0:
                        _check_pause(merged_config, logger)
                    el.press_sequentially(char, delay=random.randint(delay_min, delay_max))

            if tab_after:
                page.keyboard.press("Tab")

            logger.write(">>", f"{field_name} : {str(final_value)}", "CYAN")
            time.sleep(random.uniform(wait_min, wait_max))
            return True
        except Exception as e:
            if attempt < max_field_retries - 1:
                if is_stale_error(e):
                    logger.write("STALE", f"{field_name}: element detache, re-fetch (tentative {attempt+2}/{max_field_retries})", "YELLOW")
                    time.sleep(0.2 * (attempt + 1))
                    el = _find_field_element()
                    if not el:
                        logger.write("ERR", f"Re-fetch echoue pour '{field_name}' apres stale", "RED")
                        return False
                else:
                    _eh = merged_config.get("_error_handler")
                    if _eh:
                        action = _eh.handle_error(e, phase="fill_field", step=field_name, page=page, selector=selector,
                                                  attempts=attempt + 1, max_attempts=max_field_retries)
                        if action == ErrorAction.STOP:
                            return False
                        if action == ErrorAction.SKIP:
                            return False
                    else:
                        logger.write("RETRY", f"{field_name} (tentative {attempt+2}/{max_field_retries})", "YELLOW")
                    time.sleep(0.2)
            else:
                _eh = merged_config.get("_error_handler")
                if _eh:
                    _eh.handle_error(e, phase="fill_field", step=field_name, page=page, selector=selector,
                                     attempts=max_field_retries, max_attempts=max_field_retries)
                else:
                    logger.write("ERR", f"Echec '{field_name}': {e}", "RED")
                return False
    return False


# --- verify_and_retry_phase ---

def verify_and_retry_phase(page: Page, config: Dict[str, Any], logger: Logger, data_map: Dict[str, Any], full_identity: Dict[str, Any], filled_fields: List[str], active_rules: Set[str], country_codes: Dict[str, str], merged_config: Dict[str, Any], phase: str = "") -> bool:
    """Vérifie et corrige les champs avec logique intelligente pour les checkboxes."""
    from injection_engine import (
        _effective_selectors, find_element, _wait_after_selector,
        is_checkbox_checked, human_click,
    )
    from checkout.iframe_handler import fill_iframe_input

    max_retries = merged_config.get("retry", {}).get("field_max_attempts", config.get("execution_settings", {}).get("max_retries", 3))
    sel = config.get("selectors", {})
    checkboxes_config = config.get("checkboxes", {})
    digit_keywords = config.get("execution_settings", {}).get("digit_keywords", ["phone", "card", "cvv", "expiry", "date", "tax"])
    engine_settings = merged_config.get('engine_settings', {})
    wait_after_click = float(engine_settings.get('wait_after_checkbox_click', 1.5))
    wait_after_verify_phase = float(engine_settings.get('wait_after_phase_verify', 1.0))
    callback = merged_config.get("on_step_failed_callback")
    max_callback_retries = 10

    callback_attempt = 0
    while callback_attempt <= max_callback_retries:
        for attempt in range(max_retries):
            fields_to_retry = []
            checkboxes_to_retry = []

            for rule_name in active_rules:
                chk_data = checkboxes_config.get(rule_name)
                if not chk_data:
                    continue
                verification_method = chk_data.get("verification_method", config.get("execution_settings", {}).get("checkbox_verification_method", "visual"))
                verify_by_fields = chk_data.get("verify_by_fields", False)

                if verify_by_fields or (chk_data.get("recheck_clears_fields", False) and verification_method == "fields"):
                    linked_fields = chk_data.get("linked_fields", [])
                    if linked_fields:
                        any_field_empty = False
                        for fn in linked_fields:
                            if fn not in filled_fields:
                                continue
                            s_data = sel.get(fn, {})
                            eff_sel, _ = _effective_selectors(s_data, merged_config)
                            el_chk = find_element(page, eff_sel, merged_config=merged_config)
                            if el_chk and el_chk.is_editable():
                                current_val = el_chk.input_value()
                                if not current_val or current_val.strip() == "":
                                    any_field_empty = True
                                    logger.write("!!", f"Champ {fn} vide (lie a {rule_name})", "YELLOW")
                                    break
                        if any_field_empty:
                            checkboxes_to_retry.append(rule_name)
                            fields_to_retry.extend([f for f in linked_fields if f not in fields_to_retry and f in filled_fields])
                        else:
                            logger.write("OK", f"Checkbox {rule_name} OK (champs remplis)", "GREEN")
                    continue

                chk_sel, _ = _effective_selectors(chk_data, merged_config)
                if not find_element(page, chk_sel, merged_config=merged_config):
                    continue
                if not is_checkbox_checked(page, chk_data["selector"], merged_config):
                    checkboxes_to_retry.append(rule_name)

            for fn in filled_fields:
                if fn in fields_to_retry:
                    continue
                s_data = sel.get(fn, {})
                if s_data.get("skip_verify"):
                    continue
                if "password" in fn.lower() or s_data.get("verify_as") == "skip":
                    continue
                is_dropdown = "dropdown" in s_data.get("interaction", "")
                if is_dropdown:
                    continue

                field_error_msg = detect_field_error_message(page, s_data, fn)
                if field_error_msg:
                    logger.write("!!", f"{fn} : message d'erreur détecté → '{field_error_msg[:60]}'", "YELLOW")
                    fields_to_retry.append(fn)
                    continue

                current_raw = get_current_field_value(page, s_data, fn, merged_config)
                if current_raw is None:
                    continue

                if current_raw.startswith("__IFRAME_"):
                    if current_raw == "__IFRAME_ERROR__":
                        logger.write("!!", f"{fn} iframe : erreur détectée", "YELLOW")
                        fields_to_retry.append(fn)
                    continue

                if not current_raw or current_raw.strip() == "":
                    current_raw = get_current_field_value(page, s_data, fn, merged_config) or ""

                expected_raw = get_field_value(fn, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes)
                expected_raw = apply_field_transforms(fn, expected_raw, config)

                if fn == "phone_paypal":
                    cc = identity_country_code(full_identity, country_codes)
                    current_raw = phone_national_for_paypal(current_raw, cc) or current_raw

                if fn.endswith("_paypal") and (not current_raw or current_raw.strip() == "") and expected_raw and str(expected_raw).strip():
                    continue

                should_clean_digits = s_data.get("verify_as") == "digits_only" or any(k in fn.lower() for k in digit_keywords)
                is_match = compare_values(current_raw, expected_raw, should_clean_digits)

                if not is_match:
                    logger.write("!!", f"{fn} incorrect : '{current_raw}' != '{expected_raw}'", "YELLOW")
                    fields_to_retry.append(fn)

            if not fields_to_retry and not checkboxes_to_retry:
                logger.write("OK", "Verification validee", "GREEN")
                return True

            all_errors = fields_to_retry + [f"{c} (checkbox)" for c in checkboxes_to_retry]
            logger.write("!!", f"Correction ({attempt+1}/{max_retries}): {', '.join(all_errors)}", "YELLOW")

            checkboxes_that_clear_fields = []
            safe_checkboxes = []
            for rule_name in checkboxes_to_retry:
                chk_data = checkboxes_config.get(rule_name)
                if chk_data and chk_data.get("recheck_clears_fields", False):
                    checkboxes_that_clear_fields.append(rule_name)
                else:
                    safe_checkboxes.append(rule_name)

            for rule_name in safe_checkboxes:
                chk_data = checkboxes_config.get(rule_name)
                if chk_data:
                    logger.write("..", f"Re-coche (safe) : {rule_name}", "YELLOW")
                    human_click(page, chk_data, logger, config, merged_config)
                    _wait_after_selector(page, chk_data, "wait_for_selector_after", 0.2)

            fields_safe = []
            fields_risky = []
            for fn in fields_to_retry:
                s_data = sel.get(fn, {})
                linked_rule = s_data.get("linked_to_rule")
                if linked_rule in checkboxes_that_clear_fields:
                    fields_risky.append(fn)
                else:
                    fields_safe.append(fn)

            for fn in fields_safe:
                value_to_retry = data_map.get(fn)
                s_data = sel.get(fn, {})
                sel_str, _ = _effective_selectors(s_data, merged_config)
                if "iframe" in sel_str.lower():
                    fill_iframe_input(page, sel_str, value_to_retry, fn, logger, merged_config)
                else:
                    secure_fill_input(page, s_data, value_to_retry, fn, logger, full_identity, config, country_codes, merged_config)

            for rule_name in checkboxes_that_clear_fields:
                chk_data = checkboxes_config.get(rule_name)
                if chk_data:
                    logger.write("..", f"Re-coche (risky) : {rule_name}", "YELLOW")
                    human_click(page, chk_data, logger, config, merged_config)
                    _wait_after_selector(page, chk_data, "wait_for_selector_after", 0.2)

            for fn in fields_risky:
                value_to_retry = data_map.get(fn)
                s_data = sel.get(fn, {})
                sel_str, _ = _effective_selectors(s_data, merged_config)
                if "iframe" in sel_str.lower():
                    fill_iframe_input(page, sel_str, value_to_retry, fn, logger, merged_config)
                else:
                    secure_fill_input(page, s_data, value_to_retry, fn, logger, full_identity, config, country_codes, merged_config)

            time.sleep(0.2)

        if callback and (fields_to_retry or checkboxes_to_retry) and callback_attempt < max_callback_retries:
            all_err = fields_to_retry + checkboxes_to_retry
            step_name = "verification_failed:" + ",".join(all_err)
            s_data = {"_verification_failed_fields": fields_to_retry, "_verification_failed_checkboxes": list(checkboxes_to_retry)}
            logger.write("APPRENTISSAGE", "Verification echouee - corrigez manuellement les elements ci-dessus puis [R]", "YELLOW")
            try:
                result = callback(page, step_name, phase, s_data, config, merged_config, logger)
                if result == "stop":
                    if fields_to_retry:
                        logger.write("ERR", f"Champs en erreur : {', '.join(fields_to_retry)}", "RED")
                    if checkboxes_to_retry:
                        logger.write("ERR", f"Checkboxes en erreur : {', '.join(checkboxes_to_retry)}", "RED")
                    return False
                if result == "retry":
                    callback_attempt += 1
                    continue
                if result == "skip":
                    logger.write("OK", "Utilisateur a corrige manuellement - verification consideree OK", "GREEN")
                    return True
            except (CheckoutError, Exception) as cb_err:
                logger.write("WARN", f"Callback verification: {cb_err}", "YELLOW")

        if fields_to_retry:
            logger.write("ERR", f"Champs en erreur apres {max_retries} tentatives : {', '.join(fields_to_retry)}", "RED")
        if checkboxes_to_retry:
            logger.write("ERR", f"Checkboxes en erreur : {', '.join(checkboxes_to_retry)}", "RED")
        logger.write("ERR", "Echec verification - impossible de corriger les champs", "RED")
        return False
