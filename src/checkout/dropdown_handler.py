#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dropdown Handler - Gestion des listes déroulantes (select natif, custom, Radix UI, PayTR).

Consolide injection_engine.py dropdown functions + dropdown_helper.py.
"""

import time
import random
import logging
import traceback
from typing import Any, Dict, Optional

from core.exceptions import (
    CheckoutError, SelectorNotFound, ElementNotVisible,
    CheckoutTimeoutError, DropdownError,
)
from checkout.custom_select import is_custom_select, handle_custom_select

_logger = logging.getLogger("checkout.dropdown_handler")

try:
    from playwright.sync_api import Page, Locator
except ImportError:
    Page = Any
    Locator = Any

Logger = Any


# Cache des timeouts globaux depuis settings.json (ex-dropdown_helper)
_dropdown_timeouts_cache: Optional[dict] = None


def _get_dropdown_timeout(key: str, default: Any) -> Any:
    """Récupère un timeout depuis le profil de vitesse actif dans settings.json."""
    global _dropdown_timeouts_cache
    if _dropdown_timeouts_cache is None:
        try:
            from config_loader import get_settings
            settings = get_settings()
            active_profile = settings.get("active_speed_profile", "rapide")
            profiles = settings.get("speed_profiles", {})
            _dropdown_timeouts_cache = profiles.get(active_profile, {}).get("timeouts", {})
        except Exception:
            _dropdown_timeouts_cache = {}
    return _dropdown_timeouts_cache.get(key, default)


def handle_dropdown_paytr(page: Page, field_name: str, value: str, selector_config: Dict, logger: Logger, merged_config: Dict[str, Any]) -> bool:
    """Gestion spécifique des dropdowns PayTR (utilise la config JSON)."""
    # Imports locaux pour éviter la circularité
    from injection_engine import _click_or_tap, _get_timeout, element_exists_fast

    try:
        dropdown_type = selector_config.get("dropdown_type")
        selector = selector_config.get("selector")
        search_input_selectors = selector_config.get("search_input_selectors", [])
        option_selector = selector_config.get("option_selector", "div[role='option']")
        wait_before = float(selector_config.get("wait_before", 1.0))
        wait_after = float(selector_config.get("wait_after", 2.0))

        logger.write("INFO", f"Ouverture dropdown {dropdown_type}", "CYAN")

        dropdown_label_wait = _get_timeout(merged_config, "dropdown_label_wait_ms", 500)
        dropdown_option_wait = _get_timeout(merged_config, "dropdown_option_wait_ms", 500)
        wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)

        wait_for_before = selector_config.get("wait_for_selector_before")
        if wait_for_before:
            for wait_sel in (wait_for_before if isinstance(wait_for_before, (list, tuple)) else [wait_for_before]):
                try:
                    exists = page.evaluate(f"!!document.querySelector({repr(wait_sel)})")
                    if exists:
                        break
                except Exception:
                    pass
                try:
                    page.wait_for_selector(wait_sel, state="attached", timeout=wait_attached_ms)
                    break
                except CheckoutTimeoutError:
                    pass

        # ÉTAPE 1 : Cliquer sur le label pour ouvrir le dropdown
        try:
            label = page.locator(selector).first
            label.scroll_into_view_if_needed()
            label.wait_for(state="visible", timeout=dropdown_label_wait)
            parent_button = label.locator("..").first

            if dropdown_type == "state":
                for attempt in range(15):
                    is_disabled = parent_button.get_attribute("disabled")
                    if is_disabled is None:
                        logger.write("..", f"Dropdown {dropdown_type} actif (tentative {attempt+1})", "YELLOW")
                        break
                    logger.write("..", f"Attente activation {dropdown_type} ({attempt+1}/15)...", "YELLOW")
                    time.sleep(0.5)
                else:
                    logger.write("ERR", f"Dropdown {dropdown_type} toujours disabled", "RED")
                    return False

            _click_or_tap(page, parent_button, merged_config)
            logger.write("..", f"Dropdown {dropdown_type} ouvert", "YELLOW")
        except (SelectorNotFound, ElementNotVisible, DropdownError) as e:
            logger.write("ERR", f"Impossible d'ouvrir dropdown {dropdown_type} : {e}", "RED")
            return False

        # ÉTAPE 2 : Chercher l'input de recherche
        search_input = None
        for input_selector in search_input_selectors:
            try:
                is_visible = page.evaluate(f"""(selector) => {{
                    const el = document.querySelector(selector);
                    if (!el) return false;
                    const rect = el.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0 && el.offsetParent !== null;
                }}""", input_selector)
                if is_visible:
                    search_input = page.locator(input_selector).first
                    logger.write("..", f"Input trouvé : {input_selector}", "YELLOW")
                    break
            except (SelectorNotFound, ElementNotVisible):
                continue

        if not search_input:
            logger.write("ERR", f"Aucun input de recherche trouvé pour {dropdown_type}", "RED")
            return False

        # ÉTAPE 3 : Taper la valeur puis attendre que l'option soit visible
        search_input.fill("")
        search_input.fill(value)
        safe_value_selector = f'{option_selector}:has-text("{value}")'
        option = page.locator(safe_value_selector).first
        option.wait_for(state="visible", timeout=dropdown_option_wait)

        # ÉTAPE 4 : Cliquer sur l'option
        try:
            _click_or_tap(page, option, merged_config)
            logger.write(">>", f"{dropdown_type.capitalize()} : {value}", "CYAN")
        except (SelectorNotFound, ElementNotVisible):
            try:
                first_option = page.locator(f"{option_selector}:visible").first
                _click_or_tap(page, first_option, merged_config)
                logger.write(">>", f"{dropdown_type.capitalize()} : {value} (première option)", "CYAN")
            except (SelectorNotFound, ElementNotVisible, DropdownError) as e:
                logger.write("ERR", f"Impossible de sélectionner {dropdown_type} : {e}", "RED")
                return False

        try:
            option_loc = page.locator(option_selector).first
            option_loc.wait_for(state="hidden", timeout=int(wait_after * 1000))
        except CheckoutTimeoutError:
            pass
        return True

    except (DropdownError, CheckoutError) as e:
        logger.write("ERR", f"Erreur dropdown PayTR ({dropdown_type}): {e}", "RED")
        traceback.print_exc()
        return False


def handle_dropdown_input(page: Page, s_data: Dict[str, Any], value: Any, field_name: str, logger: Logger, config: Dict[str, Any], merged_config: Dict[str, Any]) -> bool:
    """Gère les dropdowns avec recherche et sélection (version PayPal-compatible)."""
    # Imports locaux pour éviter la circularité
    from injection_engine import (
        _effective_selectors, find_element, _wait_after_selector,
        _click_or_tap, scroll_element_into_view,
    )

    if not value:
        logger.write("WARN", f"{field_name} : valeur vide", "YELLOW")
        return False

    selector, selector_alt = _effective_selectors(s_data, merged_config)
    el = find_element(page, selector, merged_config=merged_config)
    if not el and selector_alt:
        for i, alt_sel in enumerate(selector_alt):
            el = find_element(page, alt_sel, merged_config=merged_config)
            if el:
                logger.write("DBG", f"  handle_dropdown: sélecteur principal échoué pour '{field_name}', alt[{i}]='{alt_sel}' utilisé", "YELLOW")
                break
    if not el:
        logger.write("ERR", f"{field_name} : element introuvable", "RED")
        return False

    typing = merged_config.get('typing_behavior', {})
    is_mobile = merged_config.get('_is_mobile', False)
    if is_mobile:
        delay_min = typing.get('delay_min_ms_mobile', 85)
        delay_max = typing.get('delay_max_ms_mobile', 220)
    else:
        delay_min = typing.get('delay_min_ms', 40)
        delay_max = typing.get('delay_max_ms', 110)
    scroll_element_into_view(page, el, merged_config)
    try:
        time.sleep(0.2)

        tag_name = el.evaluate("el => el.tagName.toLowerCase()")

        if tag_name == "select":
            logger.write("..", f"{field_name} : Dropdown <select> detecte", "YELLOW")
            val_str = str(value)
            is_short_code = len(val_str) <= 3 and val_str.isalpha()

            if is_short_code:
                try:
                    el.select_option(value=val_str)
                    logger.write(">>", f"{field_name} : '{val_str}' (select by value)", "CYAN")
                    _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                    return True
                except Exception as e1:
                    logger.write("WARN", f"select_option(value='{val_str}') echoue : {e1}", "YELLOW")

            try:
                el.select_option(label=val_str)
                logger.write(">>", f"{field_name} : '{val_str}' (select by label)", "CYAN")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                return True
            except Exception as e1:
                logger.write("WARN", f"select_option(label='{val_str}') echoue : {e1}", "YELLOW")

            if not is_short_code:
                try:
                    country_codes_map = {
                        "France": "FR", "United States": "US", "Turkey": "TR",
                        "Germany": "DE", "Spain": "ES", "Italy": "IT", "United Kingdom": "GB"
                    }
                    value_code = country_codes_map.get(val_str, val_str)
                    el.select_option(value=value_code)
                    logger.write(">>", f"{field_name} : '{val_str}' -> '{value_code}' (select by value)", "CYAN")
                    _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                    return True
                except Exception as e2:
                    logger.write("WARN", f"select_option(value='{value_code}') echoue : {e2}", "YELLOW")

            try:
                options = el.evaluate("""select => {
                    return Array.from(select.options).map((opt, idx) => ({
                        index: idx,
                        value: opt.value,
                        text: opt.text
                    }));
                }""")
                logger.write("..", f"Options disponibles : {len(options)}", "YELLOW")
                for opt in options:
                    if val_str.lower() in opt['text'].lower() or val_str.upper() == opt['value'].upper():
                        el.select_option(index=opt['index'])
                        logger.write(">>", f"{field_name} : '{opt['text']}' (index {opt['index']})", "CYAN")
                        _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                        return True
                logger.write("ERR", f"Aucune option correspondant a '{val_str}'", "RED")
                return False
            except Exception as e3:
                logger.write("ERR", f"Methode index echouee : {e3}", "RED")
                return False

        else:
            try:
                if handle_custom_select(page, selector, str(value), logger=logger):
                    _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                    return True
            except Exception:
                pass
            logger.write("..", f"{field_name} : Dropdown custom detecte, utilisation type+click", "YELLOW")
            _click_or_tap(page, el, merged_config, force=True)
            time.sleep(0.05)
            el.press_sequentially(str(value), delay=random.randint(delay_min + 20, delay_max + 20))
            logger.write(">>", f"{field_name} : '{value}' (typed)", "CYAN")
            _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)

            option_selector = f'*:has-text("{value}")'
            if page.locator(option_selector).count() > 0:
                _click_or_tap(page, page.locator(option_selector).last, merged_config, force=True)
                logger.write("OK", f"Option cliquee", "GREEN")
                return True

            logger.write("WARN", "Option non trouvee apres type", "YELLOW")
            return False

    except (DropdownError, CheckoutError) as e:
        logger.write("ERR", f"Dropdown '{field_name}': {e}", "RED")
        traceback.print_exc()
        return False


def handle_complex_dropdown(page, dropdown_settings: Dict, value_to_select: str) -> bool:
    """
    Gère les dropdowns interactifs (Radix UI / Shadcn) :
    1. Clique sur le bouton déclencheur.
    2. Attend l'apparition du champ de recherche et tape la valeur.
    3. Sélectionne l'option correspondante dans la liste.

    Migré depuis dropdown_helper.py.
    """
    try:
        trigger_sel = dropdown_settings.get("trigger_selector")
        search_sel = dropdown_settings.get("search_selector")
        option_sel = dropdown_settings.get("option_selector")

        trigger = page.locator(trigger_sel).first
        trigger.scroll_into_view_if_needed()
        trigger.click(force=True)

        search_input = page.locator(search_sel)
        search_input.wait_for(state="visible", timeout=_get_dropdown_timeout("dropdown_search_input_wait_ms", 5000))
        search_input.fill("")
        search_input.type(value_to_select, delay=100)

        target_option = page.locator(option_sel).filter(has_text=value_to_select).first
        target_option.wait_for(state="visible", timeout=_get_dropdown_timeout("dropdown_target_option_wait_ms", 5000))

        if target_option.is_visible():
            target_option.click()
            return True
        else:
            search_input.press("Enter")
            return True

    except (CheckoutTimeoutError, DropdownError) as e:
        _logger.error("Dropdown error (%s): %s", value_to_select, e)
        return False
    except Exception as e:
        raise DropdownError(f"Erreur inattendue dropdown ({value_to_select})") from e
