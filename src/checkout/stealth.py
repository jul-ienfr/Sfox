#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module stealth

Ce module contient les fonctions liées au mode stealth:
- Chargement de l'addon stealth
- Préchauffage de page (pre-warm)
- Application de fingerprint stealth
- Exécution de comportements stealth
"""

import random
import time
import sys
from typing import Dict, Any
from pathlib import Path

# BASE_DIR est défini dans core.py, à la racine de src
# On le calcule relativement pour éviter les imports circulaires
BASE_DIR = Path(__file__).resolve().parent.parent.parent


# ========== PRE-WARM & STEALTH FUNCTIONALITY ==========

# Import stealth addon functions (optional, graceful fallback)
_stealth_addon = None
_stealth_execute_prewarm = None
_stealth_execute_behavior = None
_stealth_apply_fingerprint = None
_stealth_get_config = None


def _load_stealth_addon():
    """Load stealth addon functions lazily."""
    global _stealth_addon, _stealth_execute_prewarm, _stealth_execute_behavior
    global _stealth_apply_fingerprint, _stealth_get_config
    
    if _stealth_addon is not None:
        return _stealth_addon
    
    try:
        from importlib import util as importlib_util
        addon_path = BASE_DIR.parent / "addons" / "addon-card-checker-stealth" / "__init__.py"
        if addon_path.exists():
            spec = importlib_util.spec_from_file_location("addon_stealth", addon_path)
            module = importlib_util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            _stealth_addon = module
            _stealth_execute_prewarm = getattr(module, 'execute_prewarm', None)
            _stealth_execute_behavior = getattr(module, 'execute_behavior', None)
            _stealth_apply_fingerprint = getattr(module, 'apply_fingerprint', None)
            _stealth_get_config = getattr(module, 'get_stealth_config', None)
            return module
    except Exception as e:
        print(f"[i] Stealth addon not loaded: {e}")
    
    _stealth_addon = False  # Mark as attempted but failed
    return None


def pre_warm_page(page, logger, config: Dict[str, Any], app_config_data: Dict[str, Any]) -> bool:
    """
    Pre-warm the page with human-like browsing behavior before checkout.
    
    This simulates a real user browsing the site before making a purchase,
    making the session appear more natural to anti-fraud systems.
    
    Uses stealth addon if available for advanced pre-warming.
    
    Args:
        page: Playwright page object
        logger: Logger instance
        config: Site configuration
        app_config_data: Global settings from data/settings.json
        
    Returns:
        True if pre-warm succeeded, False otherwise
    """
    # Check stealth mode settings first
    stealth_config = app_config_data.get("stealth_mode", {})
    stealth_enabled = stealth_config.get("enabled", False)
    stealth_prewarm = stealth_config.get("pre_warming", {})
    
    # Check pre_warm settings (legacy)
    pre_warm_settings = app_config_data.get("pre_warm", {})
    
    # Determine if pre-warm is enabled (stealth takes priority)
    if stealth_enabled and stealth_prewarm.get("enabled", True):
        # Use stealth addon for advanced pre-warming
        addon = _load_stealth_addon()
        if addon and _stealth_execute_prewarm:
            strategy_name = stealth_prewarm.get("strategy", "normal")
            try:
                # Map strategy name to enum
                PreWarmingStrategy = getattr(addon, 'PreWarmingStrategy')
                strategy_map = {
                    "minimal": PreWarmingStrategy.MINIMAL,
                    "normal": PreWarmingStrategy.NORMAL,
                    "thorough": PreWarmingStrategy.THOROUGH,
                    "realistic": PreWarmingStrategy.REALISTIC,
                }
                strategy = strategy_map.get(strategy_name, PreWarmingStrategy.NORMAL)
                
                # Generate and execute plan
                pre_warmer = getattr(addon, 'pre_warmer')
                plan = pre_warmer.get_warm_up_plan(strategy, config)
                
                if plan:
                    logger.write("INFO", f"Stealth pre-warming: {strategy_name} ({len(plan)} actions)", "CYAN")
                    return _stealth_execute_prewarm(page, plan, logger)
                else:
                    logger.write("INFO", "Stealth pre-warming: no plan generated", "CYAN")
                    return True
                    
            except Exception as e:
                logger.write("WARN", f"Stealth pre-warm failed, using fallback: {e}", "YELLOW")
                # Fall through to basic pre-warm
    
    # Check if basic pre-warm is enabled
    if not pre_warm_settings.get("enabled", False):
        return True  # Skip pre-warm but don't fail
    
    # Get strategy (can be overridden by site config)
    strategy = config.get("pre_warm_strategy", pre_warm_settings.get("strategy", "normal"))
    strategy_config = pre_warm_settings.get(strategy, pre_warm_settings.get("normal", {}))
    
    if not strategy_config:
        logger.write("WARN", f"Pre-warm strategy '{strategy}' not found, skipping", "YELLOW")
        return True
    
    logger.write("INFO", f"Pre-warming session (strategy: {strategy})", "CYAN")
    
    try:
        # Step 1: Scroll the page naturally
        scroll_count = random.randint(
            strategy_config.get("scroll_min", 1),
            strategy_config.get("scroll_max", 3)
        )
        
        for i in range(scroll_count):
            # Random scroll distance (10-50% of viewport)
            scroll_percent = random.uniform(0.1, 0.5)
            viewport_height = page.viewport_size.get("height", 900)
            scroll_amount = int(viewport_height * scroll_percent)
            
            page.mouse.wheel(0, scroll_amount)
            
            # Random pause between scrolls
            pause_min = strategy_config.get("pause_min_ms", 500)
            pause_max = strategy_config.get("pause_max_ms", 2000)
            time.sleep(random.uniform(pause_min / 1000, pause_max / 1000))
        
        # Step 2: Visit other pages (optional, for thorough strategies)
        visit_pages = strategy_config.get("visit_pages", 0)
        if visit_pages > 0:
            # Find internal links
            links = page.query_selector_all("a[href^='/'], a[href*='" + page.url.split('/')[2] + "']")
            if links:
                links_to_visit = random.sample(links, min(visit_pages, len(links)))
                original_url = page.url
                
                for link in links_to_visit:
                    try:
                        href = link.get_attribute("href")
                        if href and not any(x in href.lower() for x in ["logout", "signout", "cart", "checkout", "payment"]):
                            link.click()
                            page.wait_for_load_state("domcontentloaded", timeout=10000)
                            time.sleep(random.uniform(1, 3))
                            
                            # Scroll on this page too
                            page.mouse.wheel(0, random.randint(100, 400))
                            time.sleep(random.uniform(0.5, 1.5))
                    except Exception:
                        pass
                
                # Go back to original page
                page.goto(original_url, wait_until="domcontentloaded")
        
        # Step 3: Move mouse randomly (for all strategies)
        mouse_movements = strategy_config.get("mouse_movements", 3)
        viewport_width = page.viewport_size.get("width", 1200)
        viewport_height = page.viewport_size.get("height", 900)
        
        for _ in range(mouse_movements):
            x = random.randint(100, viewport_width - 100)
            y = random.randint(100, viewport_height - 100)
            page.mouse.move(x, y)
            time.sleep(random.uniform(0.1, 0.3))
        
        # Step 4: Final wait before checkout
        wait_before = strategy_config.get("wait_before_checkout_ms", 1000)
        time.sleep(wait_before / 1000)
        
        logger.write("OK", f"Pre-warm completed ({scroll_count} scrolls, {mouse_movements} mouse moves)", "GREEN")
        return True
        
    except Exception as e:
        logger.write("WARN", f"Pre-warm error (continuing anyway): {e}", "YELLOW")
        return True  # Don't fail the checkout if pre-warm fails


def apply_stealth_fingerprint(
    camoufox_config: Dict[str, Any],
    profile_identity: Dict[str, Any],
    app_config_data: Dict[str, Any],
    logger=None
) -> Dict[str, Any]:
    """
    Apply stealth fingerprint rotation if enabled.
    
    Args:
        camoufox_config: Existing Camoufox config dict
        profile_identity: Profile identity dict (with country, etc.)
        app_config_data: Global settings
        logger: Optional logger
        
    Returns:
        Updated Camoufox config
    """
    stealth_config = app_config_data.get("stealth_mode", {})
    if not stealth_config.get("enabled", False):
        return camoufox_config
    
    fp_config = stealth_config.get("fingerprint_rotation", {})
    if not fp_config.get("enabled", True):
        return camoufox_config
    
    addon = _load_stealth_addon()
    if not addon:
        return camoufox_config
    
    try:
        fingerprint_rotator = getattr(addon, 'fingerprint_rotator', None)
        apply_fp = _stealth_apply_fingerprint
        
        if fingerprint_rotator and apply_fp:
            # Get country from profile
            country = profile_identity.get("country", "FR")
            
            # Generate matching fingerprint
            if fp_config.get("match_card_country", True):
                profile = fingerprint_rotator.match_profile_to_card(country)
            else:
                profile = fingerprint_rotator.generate_profile(country)
            
            # Apply to config
            updated_config = apply_fp(None, profile, camoufox_config, logger)
            
            if logger:
                logger.write("INFO", f"Stealth fingerprint: {profile.platform} / {profile.timezone}", "CYAN")
            
            return updated_config
            
    except Exception as e:
        if logger:
            logger.write("WARN", f"Stealth fingerprint failed: {e}", "YELLOW")
    
    return camoufox_config


def execute_stealth_behavior(
    page,
    action_type: str,
    text: str = "",
    element=None,
    logger=None
) -> bool:
    """
    Execute a stealth behavior action during checkout.
    
    Args:
        page: Playwright page
        action_type: 'type', 'click', 'scroll'
        text: Text to type (for 'type' action)
        element: Target element
        logger: Optional logger
        
    Returns:
        True if successful
    """
    addon = _load_stealth_addon()
    if not addon or not _stealth_execute_behavior:
        return False  # Let caller use fallback
    
    try:
        behavior_sim = getattr(addon, 'behavior_simulator', None)
        return _stealth_execute_behavior(
            page,
            text=text,
            target_element=element,
            behavior_type=action_type,
            behavior_sim=behavior_sim,
            logger_instance=logger
        )
    except Exception:
        return False
