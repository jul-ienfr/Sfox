#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Click Handler - Interactions clic, tap, scroll et sélection de boutons.

Extrait depuis injection_engine.py pour modularisation.
Fonctions principales: human_click, click_or_tap, scroll_element_into_view.
"""

import time
import random
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from core.exceptions import (
    CheckoutError, SelectorNotFound, ElementNotVisible,
    CheckoutTimeoutError, IframeNotFoundError,
)
from checkout.resilience import SubmitGuard
from checkout.field_safety import is_element_clickable, try_close_overlay
from checkout.robustness import wait_for_element_stable

_logger = logging.getLogger("checkout.click_handler")

try:
    from playwright.sync_api import Page, Locator
except ImportError:
    Page = Any
    Locator = Any

Logger = Any

# Double-submit prevention guard
_submit_guard = SubmitGuard(cooldown_seconds=30)


def scroll_element_into_view(page: Page, locator: Locator, merged_config: Dict[str, Any]) -> None:
    """Fait défiler la page pour que l'élément soit visible, centré à l'écran."""
    engine_settings = merged_config.get("engine_settings", {})
    timeouts = engine_settings.get("timeouts", {})
    scroll_timeout = timeouts.get("scroll_into_view_ms", engine_settings.get("scroll_into_view_timeout_ms", 2000))
    iframe_scroll_timeout = timeouts.get("iframe_scroll_timeout_ms", min(scroll_timeout, 500))
    scroll_center = engine_settings.get("scroll_into_view_center", True)
    scroll_iframes = engine_settings.get("scroll_iframes_into_view", False)
    try:
        if scroll_iframes:
            for frame in page.frames:
                if frame != page.main_frame:
                    try:
                        frame.frame_element().scroll_into_view_if_needed(timeout=iframe_scroll_timeout)
                    except (IframeNotFoundError, CheckoutTimeoutError):
                        pass
        locator.scroll_into_view_if_needed(timeout=scroll_timeout)
        if scroll_center:
            try:
                locator.evaluate("el => el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' })")
            except Exception:
                pass
    except Exception:
        pass


def native_tap_with_offset(page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: int) -> bool:
    """Mobile: tap natif Playwright avec décalage aléatoire et timing variable."""
    tb = merged_config.get("touch_behavior", {})
    offset_max = max(1, int(tb.get("offset_px_max", 10)))
    before_min = max(0, int(tb.get("delay_before_tap_ms_min", 8)))
    before_max = max(before_min, int(tb.get("delay_before_tap_ms_max", 65)))
    after_min = max(0, int(tb.get("delay_after_tap_ms_min", 12)))
    after_max = max(after_min, int(tb.get("delay_after_tap_ms_max", 95)))
    try:
        box = locator.bounding_box(timeout=timeout)
        if not box:
            return False
        x = box["x"] + box["width"] / 2 + random.uniform(-offset_max, offset_max)
        y = box["y"] + box["height"] / 2 + random.uniform(-offset_max, offset_max)
        time.sleep(random.randint(before_min, before_max) / 1000.0)
        page.touchscreen.tap(x, y)
        time.sleep(random.randint(after_min, after_max) / 1000.0)
        return True
    except (SelectorNotFound, ElementNotVisible):
        return False


# Alias pour rétrocompatibilité
_native_tap_with_offset_and_variable_timing = native_tap_with_offset


def humanized_mouse_move_then_click(page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: int) -> bool:
    """Déplace la souris humanisée puis clique."""
    try:
        box = locator.bounding_box(timeout=timeout)
        if not box:
            return False
        viewport = page.viewport_size or {"width": 1280, "height": 720}
        offset_max = 12
        target_x = box["x"] + box["width"] / 2 + random.uniform(-offset_max, offset_max)
        target_y = box["y"] + box["height"] / 2 + random.uniform(-offset_max, offset_max)
        start_x = random.uniform(viewport["width"] * 0.25, viewport["width"] * 0.75)
        start_y = random.uniform(viewport["height"] * 0.25, viewport["height"] * 0.75)
        num_steps = random.randint(5, 10)
        waypoints: List[tuple] = []
        for i in range(num_steps + 1):
            t = i / num_steps
            jitter = 8 * (1 - abs(t - 0.5) * 2)
            x = start_x + (target_x - start_x) * t + random.uniform(-jitter, jitter)
            y = start_y + (target_y - start_y) * t + random.uniform(-jitter, jitter)
            waypoints.append((x, y))
        for x, y in waypoints:
            page.mouse.move(x, y)
            time.sleep(random.uniform(0.02, 0.07))
        page.mouse.click(target_x, target_y)
        return True
    except (SelectorNotFound, ElementNotVisible):
        return False


_humanized_mouse_move_then_click = humanized_mouse_move_then_click


def click_or_tap(page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: Optional[int] = None, force: bool = False) -> None:
    """Clic souris (desktop) ou tap natif (mobile)."""
    is_mobile = merged_config.get("_is_mobile", False)
    timeout = timeout or 5000
    if is_mobile:
        if native_tap_with_offset(page, locator, merged_config, timeout):
            return
    cb = merged_config.get("click_behavior", {})
    before_min = max(0, int(cb.get("delay_before_click_ms_min", 10)))
    before_max = max(before_min, int(cb.get("delay_before_click_ms_max", 70)))
    after_min = max(0, int(cb.get("delay_after_click_ms_min", 15)))
    after_max = max(after_min, int(cb.get("delay_after_click_ms_max", 90)))
    mouse_move_before = cb.get("mouse_move_before_click", False)
    if not is_mobile and mouse_move_before:
        time.sleep(random.randint(before_min, before_max) / 1000.0)
        if humanized_mouse_move_then_click(page, locator, merged_config, timeout):
            time.sleep(random.randint(after_min, after_max) / 1000.0)
            return
    time.sleep(random.randint(before_min, before_max) / 1000.0)
    locator.click(timeout=timeout, force=force)
    time.sleep(random.randint(after_min, after_max) / 1000.0)


_click_or_tap = click_or_tap


def human_click(page: Page, s_data: Dict[str, Any], logger: Logger, config: Dict[str, Any], merged_config: Dict[str, Any], current_url: str = "") -> bool:
    """Clique sur un bouton avec recherche dynamique."""
    from injection_engine import (
        _effective_selectors, find_element,
        _wait_for_selector_before, _get_timeout,
    )

    if not s_data:
        logger.write("ERR", "Données de sélecteur invalides pour human_click", "RED")
        return False
    selector, selector_alt_list = _effective_selectors(s_data, merged_config)
    if not selector:
        logger.write("ERR", "Données de sélecteur invalides pour human_click", "RED")
        return False

    product_selector_template = s_data.get("product_selector")
    nth = s_data.get("nth")

    try:
        element = find_element(page, selector, nth=nth, merged_config=merged_config)
        if not element and selector_alt_list:
            for i, alt in enumerate(selector_alt_list):
                element = find_element(page, alt, merged_config=merged_config)
                if element:
                    logger.write("DBG", f"  human_click: sélecteur principal échoué, alt[{i}]='{alt}' utilisé", "YELLOW")
                    break

        fallback_selectors = merged_config.get('fallback_selectors', {})

        if not element and ("paypal" in selector.lower() or "card" in selector.lower()):
            logger.write("..", "Recherche bouton avec methodes alternatives...", "YELLOW")
            alternative_selectors = fallback_selectors.get('paypal_card_button', [])
            for alt_sel in alternative_selectors:
                element = find_element(page, alt_sel, merged_config=merged_config)
                if element:
                    logger.write("OK", f"Trouve avec : {alt_sel}", "GREEN")
                    break

        if not element and ("pay" in selector.lower() or "submit" in selector.lower()):
            logger.write("..", "Recherche bouton Pay avec methodes alternatives...", "YELLOW")
            pay_button_selectors = fallback_selectors.get('paypal_pay_button', [])
            for pay_sel in pay_button_selectors:
                element = find_element(page, pay_sel, merged_config=merged_config)
                if element:
                    logger.write("OK", f"Bouton Pay trouve avec : {pay_sel}", "GREEN")
                    break

        is_pdp = bool(current_url and "/products/" in current_url)
        if product_selector_template and current_url and not is_pdp:
            product_handle = current_url.split('/')[-1].split('?')[0]
            product_selector = product_selector_template.replace('{product_handle}', product_handle)
            logger.write("..", f"Recherche conteneur produit : {product_selector}", "YELLOW")
            product_container = find_element(page, product_selector, merged_config=merged_config)
            if product_container:
                logger.write("OK", "Conteneur produit trouvé.", "GREEN")
                button_in_container = product_container.locator(selector)
                if button_in_container.count() > 0:
                    element = button_in_container.first
            else:
                logger.write("WARN", "Conteneur produit non trouvé, tentative avec le sélecteur global.", "YELLOW")

        if not element:
            _btn_label = selector[:60]
            if not s_data.get("skip_if_not_found"):
                logger.write("ERR", f"Bouton introuvable : {selector}", "RED")
                logger.write("DBG", f"  Sélecteurs essayés : principal='{selector}' + {len(selector_alt_list)} alt(s)", "CYAN")
                for i, alt in enumerate(selector_alt_list[:5]):
                    logger.write("DBG", f"  alt[{i}]='{alt}'", "CYAN")
            else:
                logger.write("SKIP", f"Bouton absent (skip_if_not_found) : {_btn_label}", "YELLOW")
            return False

        try:
            btn_info = element.evaluate("el => el.tagName + ' | text=' + (el.textContent||'').trim().substring(0,40) + ' | visible=' + (el.offsetParent !== null)")
            logger.write("DBG", f"  Bouton trouvé : {btn_info}", "GREEN")
        except Exception:
            pass

        click_config = merged_config.get('click_behavior', {})
        max_retries = click_config.get('click_max_retries', 3)
        retry_interval = click_config.get('click_retry_interval', 1)

        timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
        wait_before_sec = timeouts.get("wait_for_selector_before_sec", 3)
        _wait_for_selector_before(page, s_data, timeout_sec=wait_before_sec, merged_config=merged_config)
        click_timeout = timeouts.get("click_timeout_ms", merged_config.get("engine_settings", {}).get("click_timeout_ms", 2000))
        element_visible_wait_ms = timeouts.get("element_visible_wait_ms", 1500)
        force_click = s_data.get("force_click", False)
        scroll_element_into_view(page, element, merged_config)
        if not force_click:
            try:
                element.wait_for(state="visible", timeout=element_visible_wait_ms)
            except (ElementNotVisible, CheckoutTimeoutError):
                raise

        _clickable, _obscure_reason = is_element_clickable(page, element)
        if not _clickable:
            logger.write("OVERLAY", f"Element masque ({_obscure_reason}), tentative fermeture overlay", "YELLOW")
            if try_close_overlay(page, logger=logger):
                time.sleep(0.3)
                _clickable, _ = is_element_clickable(page, element)
            if not _clickable:
                logger.write("WARN", f"Element toujours masque apres fermeture overlay", "YELLOW")

        try:
            if not wait_for_element_stable(page, element, timeout_ms=2000):
                _logger.debug("Element not stable before click, proceeding anyway")
        except Exception:
            pass

        _is_payment_btn = any(kw in selector.lower() for kw in [
            "pay", "submit", "payer", "commander", "confirm", "place_order", "checkout",
        ])
        if _is_payment_btn and not _submit_guard.can_submit():
            logger.write("GUARD", f"Double-submit bloque ({_submit_guard.elapsed_since_submit:.0f}s depuis le dernier)", "YELLOW")
            return False

        if _is_payment_btn:
            _pending = config.get("_pending_request_tracker")
            if _pending and _pending.count > 0:
                logger.write("NET", f"{_pending.count} requete(s) en cours, attente avant submit...", "YELLOW")
                _pending.wait_for_idle(timeout_ms=5000)

        for attempt in range(max_retries):
            try:
                click_or_tap(page, element, merged_config, timeout=click_timeout, force=force_click)
                if _is_payment_btn:
                    _submit_guard.mark_submitted()
                logger.write("OK", "Clic effectue", "GREEN")
                return True
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.write("..", f"Retry clic (force=True) (tentative {attempt+2}/{max_retries})...", "YELLOW")
                    try:
                        click_or_tap(page, element, merged_config, timeout=click_timeout, force=True)
                        logger.write("OK", "Clic force effectue", "GREEN")
                        return True
                    except Exception:
                        pass
                    time.sleep(retry_interval)
                else:
                    logger.write("..", "Fallback dispatch_event('click') (iframe cross-origin)...", "YELLOW")
                    try:
                        element.dispatch_event("click")
                        logger.write("OK", "Clic dispatch_event effectue", "GREEN")
                        return True
                    except Exception as e_dispatch:
                        logger.write("ERR", f"Clic echoue (toutes methodes) : {e} / dispatch: {e_dispatch}", "RED")
                    return False

        return False

    except (SelectorNotFound, ElementNotVisible, CheckoutError) as e:
        logger.write("ERR", f"Erreur clic sur '{selector}': {e}", "RED")
        return False


def is_checkbox_checked(page: Page, selector: str, merged_config: Dict[str, Any] = None) -> bool:
    """Vérifie si une checkbox est cochée (multi-méthodes)."""
    from injection_engine import find_element

    try:
        el = find_element(page, selector, merged_config=merged_config)
        if not el:
            return False

        try:
            if el.get_attribute("type") == "checkbox":
                is_checked = el.is_checked()
                aria = el.get_attribute("aria-checked")
                if aria:
                    return aria.lower() == "true"
                return is_checked
        except Exception:
            pass

        target_id = el.get_attribute("for")
        if target_id:
            target_input = page.locator(f"input#{target_id}")
            if target_input.count() > 0:
                return target_input.first.is_checked()

        aria = el.get_attribute("aria-checked")
        if aria:
            return aria.lower() == "true"

        child_input = el.locator("input[type='checkbox']")
        if child_input.count() > 0:
            return child_input.first.is_checked()

        class_attr = el.get_attribute("class") or ""
        if "checked" in class_attr.lower() or "active" in class_attr.lower():
            return True

        return False
    except Exception:
        return False


def handle_pickup_point_selection(page: Page, logger: Logger, strategy_config: Dict[str, Any], merged_config: Dict[str, Any] = None) -> bool:
    """Gère la sélection d'un point relais (page principale + iframes)."""
    from injection_engine import _get_timeout, find_element

    if not strategy_config:
        logger.write("WARN", "Aucune stratégie de sélection de point relais définie.", "YELLOW")
        return True

    pickup_point_wait = _get_timeout(merged_config, "pickup_point_wait_ms", 1500)
    pickup_quick_fallback = _get_timeout(merged_config, "pickup_quick_fallback_ms", 1000)

    strategy = strategy_config.get("strategy", "first_available")
    list_container_selector = strategy_config.get("list_container_selector")
    list_container_selector_alt = strategy_config.get("list_container_selector_alt", [])
    if isinstance(list_container_selector_alt, str):
        list_container_selector_alt = [list_container_selector_alt]
    item_selector = strategy_config.get("item_selector")
    item_selector_alt = strategy_config.get("item_selector_alt", [])
    if isinstance(item_selector_alt, str):
        item_selector_alt = [item_selector_alt]
    item_name_selector = strategy_config.get("item_name_selector", "strong")
    preferred_names = strategy_config.get("preferred_names", [])
    fallback_to_first = strategy_config.get("fallback_to_first", True)
    wait_timeout_seconds = strategy_config.get("wait_for_list_timeout_seconds", pickup_point_wait / 1000)

    logger.write("..", f"Stratégie de sélection du point relais : '{strategy}'", "CYAN")
    if strategy == "first_available":
        logger.write("INFO", "Mode : premier point relais disponible", "CYAN")
    elif preferred_names:
        logger.write("INFO", f"Points préférés : {preferred_names}", "CYAN")

    time.sleep(min(strategy_config.get("wait_before_list_seconds", 2), 3))

    # PRIORITÉ 1 : JavaScript (plus rapide)
    js_container_sel = strategy_config.get("js_fallback_container_selector", "[role='dialog'], [role='listbox'], [class*='modal'], [class*='drawer']")
    try:
        js_result = page.evaluate("""([containerSelector, preferredNames, fallbackToFirst, strategyMode]) => {
            var root = document.body;
            var dialog = document.querySelector(containerSelector);
            if (dialog && dialog.offsetParent !== null) root = dialog;
            function isValidPickupName(text) {
                if (!text) return false;
                text = text.trim();
                if (text.includes('€') || text.includes('EUR')) return false;
                if (/^[\\d\\s,\\.]+$/.test(text)) return false;
                if (text.length < 3) return false;
                if (['Gratuit', 'Free', 'Total', 'Sous-total', 'Livraison'].includes(text)) return false;
                return true;
            }
            function findClickableAncestor(el, maxDepth) {
                var current = el.parentElement;
                for (var d = 1; d <= maxDepth && current && current !== document.body; d++) {
                    if (current.tagName === 'INPUT' && (current.type === 'radio' || current.type === 'checkbox')) return {el: current};
                    if (current.tagName === 'LABEL') return {el: current};
                    if (current.tagName === 'BUTTON' || ['button', 'option', 'radio', 'listitem'].includes(current.getAttribute('role'))) return {el: current};
                    if (current.tagName === 'DIV' && getComputedStyle(current).cursor === 'pointer') return {el: current};
                    current = current.parentElement;
                }
                return {el: el.parentElement && el.parentElement.parentElement ? el.parentElement.parentElement : el.parentElement};
            }
            var strongs = root.querySelectorAll("strong");
            var validStrongs = [];
            for (var i = 0; i < strongs.length; i++) {
                if (isValidPickupName(strongs[i].textContent)) validStrongs.push({el: strongs[i], text: strongs[i].textContent.trim()});
            }
            if (strategyMode !== 'first_available' && preferredNames && preferredNames.length > 0) {
                for (var p = 0; p < preferredNames.length; p++) {
                    var prefName = preferredNames[p].toLowerCase();
                    for (var i = 0; i < validStrongs.length; i++) {
                        if (validStrongs[i].text.toLowerCase().includes(prefName)) {
                            var clickable = findClickableAncestor(validStrongs[i].el, 8);
                            if (clickable.el && clickable.el.offsetParent !== null) {
                                clickable.el.click();
                                return {clicked: true, method: 'js_preferred', clickedText: validStrongs[i].text};
                            }
                        }
                    }
                }
                if (!fallbackToFirst) return {clicked: false, reason: 'no_preferred_found'};
            }
            for (var i = 0; i < validStrongs.length; i++) {
                var clickable = findClickableAncestor(validStrongs[i].el, 8);
                if (clickable.el && clickable.el.offsetParent !== null) {
                    clickable.el.click();
                    return {clicked: true, method: 'js_first_available', clickedText: validStrongs[i].text};
                }
            }
            return {clicked: false};
        }""", [js_container_sel, preferred_names, fallback_to_first, strategy])

        if js_result and js_result.get("clicked"):
            clicked_text = js_result.get("clickedText", "?")
            method = js_result.get("method", "?")
            logger.write("OK", f"Point relais sélectionné ({method}): {clicked_text}", "GREEN")
            return True
        elif js_result and js_result.get("reason") == "no_preferred_found":
            logger.write("WARN", "Aucun point relais préféré trouvé (pas de fallback)", "YELLOW")
            return False
    except Exception as e:
        logger.write("..", f"JS fallback: {e}", "YELLOW")

    # PRIORITÉ 2 : CSS selectors fallback
    all_list_selectors = [list_container_selector] + list_container_selector_alt if list_container_selector else list_container_selector_alt
    all_item_selectors = [item_selector] + item_selector_alt if item_selector else item_selector_alt
    overall_timeout_sec = int(strategy_config.get("overall_timeout_seconds", pickup_point_wait / 100))
    per_selector_timeout_ms = int(strategy_config.get("per_selector_timeout_ms", pickup_point_wait))
    timeout_ms = min(per_selector_timeout_ms, int(wait_timeout_seconds * 1000))
    quick_fallback_timeout_ms = int(strategy_config.get("quick_fallback_timeout_ms", pickup_quick_fallback))
    start_time = time.time()

    # Quick fallback selectors
    quick_fallback_selectors = strategy_config.get("quick_fallback_selectors", [])
    if strategy == "first_available" and quick_fallback_selectors:
        for quick_sel in quick_fallback_selectors:
            if time.time() - start_time > overall_timeout_sec:
                break
            try:
                loc = page.locator(quick_sel)
                if loc.count() > 0:
                    first = loc.first
                    first.wait_for(state="visible", timeout=quick_fallback_timeout_ms)
                    first.click()
                    logger.write("OK", "Point relais sélectionné (fallback rapide).", "GREEN")
                    return True
            except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                continue

    # Strong parent scopes
    strong_parent_scopes = strategy_config.get("strong_parent_scopes", [])
    if strategy == "first_available" and strong_parent_scopes:
        for scope in strong_parent_scopes:
            try:
                loc = page.locator(f"{scope} strong")
                if loc.count() == 0:
                    continue
                first_strong = loc.first
                first_strong.wait_for(state="visible", timeout=quick_fallback_timeout_ms)
                parent = first_strong.locator("xpath=..")
                if parent.count() > 0:
                    parent.first.click()
                    logger.write("OK", "Point relais sélectionné (clic parent strong).", "GREEN")
                    return True
            except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                continue

    def try_find_and_click(context, is_frame=False):
        for list_sel in all_list_selectors:
            if time.time() - start_time > overall_timeout_sec:
                return False
            if not list_sel:
                continue
            try:
                loc = context.locator(list_sel).first
                loc.wait_for(state="visible", timeout=timeout_ms)
                list_container = loc
                for item_sel in all_item_selectors:
                    if not item_sel:
                        continue
                    try:
                        items = list_container.locator(item_sel)
                        items.first.wait_for(state="visible", timeout=min(per_selector_timeout_ms, timeout_ms))
                        n = items.count()
                        if n == 0:
                            continue
                        if strategy == "prefer_list" and preferred_names:
                            for name in preferred_names:
                                safe_name = name.replace("'", "\\'")
                                target_point = items.filter(has=context.locator(f"{item_name_selector}:has-text('{safe_name}')"))
                                if target_point.count() > 0:
                                    logger.write("OK", f"Point relais préféré '{name}' trouvé.", "GREEN")
                                    target_point.first.scroll_into_view_if_needed()
                                    target_point.first.click()
                                    return True
                        logger.write("..", "Sélection du premier point relais disponible.", "YELLOW")
                        items.first.scroll_into_view_if_needed()
                        items.first.click()
                        logger.write("OK", "Liste des points relais chargée.", "GREEN")
                        return True
                    except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                        continue
            except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                continue
        return False

    if try_find_and_click(page):
        return True
    for frame in page.frames:
        if time.time() - start_time > overall_timeout_sec:
            break
        if frame == page.main_frame:
            continue
        try:
            if try_find_and_click(frame, is_frame=True):
                logger.write("OK", "Point relais sélectionné (iframe).", "GREEN")
                return True
        except (IframeNotFoundError, CheckoutTimeoutError):
            continue

    # Final fallback
    fallback_selectors = strategy_config.get("fallback_selectors", [])
    if strategy == "first_available" and fallback_selectors and time.time() - start_time < overall_timeout_sec:
        for fallback_sel in fallback_selectors:
            try:
                loc = page.locator(fallback_sel)
                if loc.count() == 0:
                    continue
                first = loc.first
                first.wait_for(state="visible", timeout=min(5000, quick_fallback_timeout_ms * 2))
                first.click()
                logger.write("OK", "Point relais sélectionné (fallback).", "GREEN")
                return True
            except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                continue

    elapsed = int(time.time() - start_time)
    logger.write("ERR", f"Point relais non sélectionné après {elapsed}s.", "RED")
    return False
