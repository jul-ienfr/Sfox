#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox v33 - Checkout System
Chaque profil a une identité FIXE et RECONNAISSABLE
Support des commandes groupées (URLs séparées par virgule)
"""

import json
import re
import threading
import datetime
import sys
import os
import time
import gc  # OPTIMISATION: Pour libérer la mémoire après les phases longues
import ctypes  # OPTIMISATION: Import au niveau module
import traceback  # OPTIMISATION: Import au niveau module
from pathlib import Path
from typing import Dict, Any, Optional, List

# OPTIMISATION: Regex pré-compilées au niveau module
_LIMITED_EDITION_PATTERN = re.compile(r'(\d+)\s*-?(pcs|pièces)', re.IGNORECASE)
_PROXY_CREDS_PATTERN = re.compile(r'(://)[^@/]+:[^@/]+(@)')

# Position du bord droit de la console (set par hybrid_checkout pour positionner le navigateur)
_CONSOLE_RIGHT_EDGE = 0

import subprocess  # Production: subprocess au lieu de os.system

from core import Colors, UI_WIDTH, PROFILES_DIR, display_profiles, print_header, print_separator, resize_console
from core import BASE_DIR, DATA_DIR, SITE_CONFIGS_DIR

# Chemin vers le binaire Camoufox local (Navigateur/)
CAMOUFOX_LOCAL_PATH = BASE_DIR / "Navigateur" / "Camoufox" / "camoufox.exe"

# Imports des modules core avec vérification explicite (fail-fast si manquants)
try:
    from core.exceptions import CheckoutError, CheckoutTimeoutError, SelectorNotFound, ConfigurationError
    from core.result import Result, Ok, Err
except ImportError as _core_import_err:
    print(f"[CRITICAL] Missing core modules: {_core_import_err}")
    print("Please ensure src/core/ directory contains exceptions.py and result.py")
    import sys
    sys.exit(1)

try:
    from addons_loader import load_addons, emit_hook, get_i18n_message
except ImportError:
    def load_addons():
        return []
    def get_i18n_message(key, default=None):
        return default if default is not None else key
    def emit_hook(*args, **kwargs):
        pass


# ========== MODULE CHECKOUT - Import depuis les modules extraits ==========
# Ces fonctions sont maintenant importées depuis le module checkout modulaire
# Les définitions originales dans ce fichier peuvent être supprimées progressivement
try:
    from checkout import (
        # Progress tracking
        update_checkout_progress,
        get_checkout_progress,
        clear_checkout_progress,
        # Stealth
        pre_warm_page,
        apply_stealth_fingerprint,
        execute_stealth_behavior,
        # Fingerprint
        get_fingerprint_for_browser,
        # Utils
        load_json,
        load_site_config,
        clean_digits,
        resolve_template,
        load_country_codes,
        load_urls_from_file,
        parse_url_line,
        save_last_run,
        load_last_run,
        clear_last_run_if_profiles_deleted,
        ensure_urls_txt_exists,
        LAST_RUN_FILE,
        # Config helpers
        get_timezone_from_country,
        get_timezone_for_profile,
        get_public_ip_via_proxy,
        get_public_ip_no_proxy,
        get_timezone_from_ip,
        get_proxy_string,
        _build_base_camoufox_config,
        _add_webgl_to_config,
        _desktop_webgl_for_platform,
        _get_headless_value,
        # UI helpers
        wrap_text,
        display_urls as checkout_display_urls,
        # Browser helpers
        _move_browser_window_top_right,
    )
    _CHECKOUT_MODULE_AVAILABLE = True
except ImportError as e:
    # Fallback si le module checkout n'est pas disponible
    import logging as _log
    _log.getLogger(__name__).warning(
        "Module checkout non disponible: %s. Les fonctions locales seront utilisées.", e
    )
    _CHECKOUT_MODULE_AVAILABLE = False
    # Définir LAST_RUN_FILE localement comme fallback
    LAST_RUN_FILE = DATA_DIR / "last_run.json"
    # Les fonctions seront définies localement ci-dessous

# #43 - PageErrorMonitor : capture erreurs JS et reseau pour diagnostic
# #61 - PSP Detection : detection automatique du processeur de paiement
try:
    from checkout.resilience import PageErrorMonitor
    from checkout.psp_detection import detect_psp, get_psp_config
except ImportError:
    PageErrorMonitor = None
    detect_psp = None
    get_psp_config = None

# #13/#14/#32/#46 - Validation pre/post checkout, panier vide, blocage tracking
try:
    from checkout.validation import (
        pre_checkout_validation, post_checkout_verification,
        check_cart_still_valid, setup_request_blocking,
    )
except ImportError:
    pre_checkout_validation = None
    post_checkout_verification = None
    check_cart_still_valid = None
    setup_request_blocking = None

# #33/#35/#53 - Screenshot manager, rapport, keepalive
try:
    from checkout.session_utils import (
        print_checkout_report, SessionKeepAlive, verify_price_before_payment,
    )
except ImportError:
    print_checkout_report = None
    SessionKeepAlive = None
    verify_price_before_payment = None

# #29/#63 - State machine, BIN routing
try:
    from checkout.advanced import CheckoutStateMachine, BINRouter
except ImportError:
    CheckoutStateMachine = None
    BINRouter = None

# #65/#68/#69 - Payment method auto-selection, Shopify/PrestaShop handlers
try:
    from checkout.platform_handlers import (
        detect_available_payment_methods, select_payment_method,
        ShopifyHandler, PrestaShopHandler,
    )
except ImportError:
    detect_available_payment_methods = None
    select_payment_method = None
    ShopifyHandler = None
    PrestaShopHandler = None

# #6/#7/#9/#27/#45 - Robustness: backoff, page alive, HTTP errors, anti-bot, element stability
try:
    from checkout.robustness import (
        retry_with_backoff, check_page_alive, check_page_alive_with_recovery,
        HTTPErrorTracker, check_antibot_challenge, wait_for_antibot_resolution,
    )
except ImportError:
    retry_with_backoff = None
    check_page_alive = None
    check_page_alive_with_recovery = None
    HTTPErrorTracker = None
    check_antibot_challenge = None
    wait_for_antibot_resolution = None

# #25/#49/#50 - PSP redirect, timeout budget, pending requests
try:
    from checkout.network import PSPRedirectWatcher, PendingRequestTracker
    from checkout.timing import TimeoutBudget, HumanizedTiming
except ImportError:
    PSPRedirectWatcher = None
    PendingRequestTracker = None
    TimeoutBudget = None
    HumanizedTiming = None

# #55/#66/#67/#70 - reCAPTCHA v3, anti-fraud, country rules, WooCommerce
try:
    from checkout.robustness import detect_recaptcha_v3, check_recaptcha_v3_rejection
except ImportError:
    detect_recaptcha_v3 = None
    check_recaptcha_v3_rejection = None
try:
    from checkout.antifraud import adapt_behavior_for_antifraud, simulate_human_browsing
except ImportError:
    adapt_behavior_for_antifraud = None
    simulate_human_browsing = None
try:
    from checkout.country_rules import normalize_phone_for_country, get_country_rules
except ImportError:
    normalize_phone_for_country = None
    get_country_rules = None
try:
    from checkout.platform_handlers import WooCommerceHandler
except ImportError:
    WooCommerceHandler = None

# #8/#11/#12/#28 - Circuit breaker, adaptive timeouts, crash recovery, cookie consent
try:
    from checkout.resilience_ext import (
        CircuitBreaker, AdaptiveTimeouts, CheckoutState,
        dismiss_cookie_consent,
    )
except ImportError:
    CircuitBreaker = None
    AdaptiveTimeouts = None
    CheckoutState = None
    dismiss_cookie_consent = None

# #21/#34/#44/#47 - Country detect, funnel analytics, shadow DOM, memory
try:
    from checkout.country_rules import detect_selected_country
except ImportError:
    detect_selected_country = None
try:
    from checkout.analytics import CheckoutAnalytics
except ImportError:
    CheckoutAnalytics = None
try:
    from checkout.shadow_dom import has_shadow_dom
except ImportError:
    has_shadow_dom = None
try:
    from checkout.memory import MemoryManager
except ImportError:
    MemoryManager = None

# #48/#57 - Image blocking, storage cleanup
try:
    from checkout.resource_control import setup_image_blocking, clean_browser_state
except ImportError:
    setup_image_blocking = None
    clean_browser_state = None

# #52 - Select2/Chosen/Tom Select
try:
    from checkout.custom_select import is_custom_select, handle_custom_select
except ImportError:
    is_custom_select = None
    handle_custom_select = None

# #72 - Config auto-enrichment
try:
    from checkout.config_enrichment import ConfigAutoEnricher, load_enrichments
except ImportError:
    ConfigAutoEnricher = None
    load_enrichments = None

# #10/#24/#31/#36/#37 - OTP, payment tokens, snapshot, proxy rotation, pre-check
try:
    from checkout.otp_handler import detect_otp_page, wait_for_otp_supervised, inject_otp_code
except ImportError:
    detect_otp_page = None
    wait_for_otp_supervised = None
    inject_otp_code = None
try:
    from checkout.payment_tokens import check_payment_token_validity, refresh_payment_session
except ImportError:
    check_payment_token_validity = None
    refresh_payment_session = None
try:
    from checkout.snapshot import CheckoutSnapshot
except ImportError:
    CheckoutSnapshot = None
try:
    from checkout.connectivity import pre_check_connectivity, ProxyRotator
except ImportError:
    pre_check_connectivity = None
    ProxyRotator = None

# #15/#59 - Browser fallback, browser pool
try:
    from checkout.browser_pool import get_next_browser_fallback, should_fallback_browser, BrowserPool
except ImportError:
    get_next_browser_fallback = None
    should_fallback_browser = None
    BrowserPool = None

# #18/#19 - Prefetch selectors, frame cache
try:
    from checkout.prefetch import start_prefetch, check_prefetch_results, FrameCache
except ImportError:
    start_prefetch = None
    check_prefetch_results = None
    FrameCache = None


# Default timeouts (standardized)
_DEFAULT_DOM_TIMEOUT_MS = 5000
_DEFAULT_DOM_TIMEOUT_FP_MS = 2000  # Fingerprint test: intentionally faster

# ========== CHECKOUT PROGRESS TRACKING ==========
_checkout_progress = {}
_progress_lock = threading.Lock()


def update_checkout_progress(checkout_id: str, step: str, progress: int, message: str = "") -> None:
    """
    Met à jour la progression d'un checkout.
    Cette fonction peut être appelée depuis n'importe quelle phase du checkout.
    
    Args:
        checkout_id: Identifiant unique du checkout (typiquement profile_name + timestamp)
        step: Nom de l'étape actuelle (ex: "loading", "login", "cart", "payment", "confirmation")
        progress: Pourcentage de progression (0-100)
        message: Message optionnel pour l'UI
    """
    with _progress_lock:
        _checkout_progress[checkout_id] = {
            "step": step,
            "progress": progress,
            "message": message,
            "updated_at": datetime.datetime.now().isoformat()
        }
    # Émettre un hook pour que le dashboard puisse être notifié
    emit_hook("checkout_progress", checkout_id=checkout_id, step=step, progress=progress, message=message)


def get_checkout_progress(checkout_id: str) -> dict:
    """Récupère la progression d'un checkout."""
    with _progress_lock:
        return _checkout_progress.get(checkout_id, {"step": "unknown", "progress": 0})


def clear_checkout_progress(checkout_id: str) -> None:
    """Efface la progression d'un checkout terminé."""
    with _progress_lock:
        _checkout_progress.pop(checkout_id, None)


# ========== RESULT<T, E> PATTERN HELPERS ==========

class CheckoutSession:
    """
    Container pour le résultat d'un checkout réussi.
    
    Attrs:
        profile_name: Nom du profil utilisé
        url: URL traitée
        success: État du checkout
        message: Message de résultat
    """
    def __init__(self, profile_name: str, url: str, success: bool = True, message: str = ""):
        self.profile_name = profile_name
        self.url = url
        self.success = success
        self.message = message
    
    def __repr__(self) -> str:
        status = "OK" if self.success else "KO"
        return f"CheckoutSession({self.profile_name}, {self.url[:30]}..., {status})"


def validate_config(url: str) -> Result[dict, CheckoutError]:
    """
    Valide et charge la configuration pour une URL donnée.
    
    Args:
        url: L'URL du site
        
    Returns:
        Ok(config) si succès, Err(CheckoutError) si erreur
        
    Example:
        result = validate_config("https://example.com/product")
        if result.is_ok():
            config = result.unwrap()
        else:
            error = result.unwrap_err()
    """
    config = load_site_config(url)
    if not config:
        return Err(ConfigurationError(
            f"Pas de configuration pour {url}",
            {"url": url}
        ))
    return Ok(config)


def load_profile_manager(profile_name: str, device_key: str = None) -> Result['ProfileManager', CheckoutError]:
    """
    Charge un ProfileManager depuis le nom du profil.
    
    Args:
        profile_name: Nom du profil
        device_key: Optionnel, "desktop" ou "mobile"
        
    Returns:
        Ok(ProfileManager) si succès, Err(CheckoutError) si erreur
    """
    try:
        pm = ProfileManager(profile_name, device_key)
        return Ok(pm)
    except FileNotFoundError as e:
        return Err(ConfigurationError(
            f"Profil non trouvé: {profile_name}",
            {"profile_name": profile_name, "device_key": device_key, "details": str(e)}
        ))
    except Exception as e:
        return Err(CheckoutError(
            f"Erreur lors du chargement du profil {profile_name}: {e}",
            {"profile_name": profile_name, "exception": str(e)}
        ))


def run_checkout_with_result(profile_name: str, urls: List[str], device_key: str = None) -> Result[CheckoutSession, CheckoutError]:
    """
    Version Result-based de execute_profile.
    
    Cette fonction démontre l'utilisation du pattern Result<T, E> pour
    une gestion d'erreurs explicite et un chaînage fonctionnel.
    
    Args:
        profile_name: Nom du profil à utiliser
        urls: Liste des URLs à traiter
        device_key: Optionnel, "desktop" ou "mobile"
        
    Returns:
        Ok(CheckoutSession) si succès, Err(CheckoutError) si erreur
        
    Example:
        result = run_checkout_with_result("mon_profil", ["https://example.com/product"])
        
        # Pattern matching (Python 3.10+)
        match result:
            case Ok(session):
                print(f"Checkout réussi: {session}")
            case Err(error):
                print(f"Erreur: {error.message}")
        
        # Ou style classique
        if result.is_ok():
            session = result.unwrap()
        else:
            error = result.unwrap_err()
            logger.write("ERR", error.message, "RED")
    """
    # Chaînage avec and_then: chargement du profil -> validation config -> exécution
    pm_result = load_profile_manager(profile_name, device_key)
    
    if pm_result.is_err():
        return Err(pm_result.unwrap_err())
    
    pm = pm_result.unwrap()
    
    # Valider la configuration pour la première URL
    if not urls:
        return Err(ConfigurationError("Aucune URL fournie", {"profile_name": profile_name}))
    
    config_result = validate_config(urls[0])
    if config_result.is_err():
        return Err(config_result.unwrap_err())
    
    config = config_result.unwrap()
    
    # Lancer le checkout (version booléenne existante)
    try:
        success = execute_profile(profile_name, urls, device_key)
        session = CheckoutSession(
            profile_name=profile_name,
            url=urls[0],
            success=success,
            message="Checkout terminé avec succès" if success else "Checkout échoué"
        )
        return Ok(session)
    except CheckoutError as e:
        return Err(e)
    except Exception as e:
        return Err(CheckoutError(
            f"Erreur inattendue lors du checkout: {e}",
            {"profile_name": profile_name, "urls": urls}
        ))


# ========== PRE-WARM & STEALTH FUNCTIONALITY ==========
import random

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
        print(f"{Colors.YELLOW}[i] Stealth addon not loaded: {e}{Colors.RESET}")
    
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
                    except Exception as _prewarm_err:
                        logger.write("WARN", f"Pre-warm link visit skipped: {_prewarm_err}", "YELLOW")
                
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


# ========== GESTION FINGERPRINT PAR NAVIGATEUR ==========
def get_fingerprint_for_browser(fingerprint: dict, browser_type: str = "camoufox") -> dict:
    """
    Extrait le fingerprint adapté au navigateur choisi.
    
    Nouvelle structure supportée:
    {
        "common": { ... },      # Valeurs partagées
        "chrome": { ... },      # Spécifique Chrome
        "camoufox": { ... }     # Spécifique Camoufox/Firefox
    }
    
    Ancienne structure (rétro-compatible):
    { "userAgent": "...", ... }  # Retourné tel quel
    """
    if not fingerprint:
        return {}
    
    # Nouvelle structure avec common/chrome/camoufox
    if "common" in fingerprint or "chrome" in fingerprint or "camoufox" in fingerprint:
        common = fingerprint.get("common", {})
        browser_specific = fingerprint.get(browser_type, {})
        
        # Merger common + browser_specific (browser_specific a priorité)
        merged = {}
        merged.update(common)
        merged.update(browser_specific)
        
        # Gérer les sous-objets (screen, window)
        for key in ["screen", "window"]:
            if key in common or key in browser_specific:
                merged[key] = {}
                if key in common:
                    merged[key].update(common[key])
                if key in browser_specific:
                    merged[key].update(browser_specific[key])
        
        return merged
    
    # Ancienne structure - retourner tel quel
    return fingerprint


# ========== CONFIGURATION GLOBALE ==========
class AppConfig:
    """Configuration globale (data/settings.json)"""
    SCRIPT_DIR = BASE_DIR  # alias pour compatibilité
    DATA = {}

    @classmethod
    def load(cls):
        """Charge la configuration depuis data/settings.json"""
        config_path = DATA_DIR / "settings.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                cls.DATA = json.load(f)
        else:
            print(f"{Colors.RED}[FATAL] Fichier de configuration data/settings.json manquant.{Colors.RESET}")
            sys.exit(1)

    @classmethod
    def get(cls, key: str, default=None):
        """Clé de premier niveau uniquement (ex. 'launcher', 'typing_behavior')."""
        return cls.DATA.get(key, default)

    @classmethod
    def get_nested(cls, *keys, default=None):
        """
        Accès à une clé imbriquée (ex. get_nested('launcher', 'console_cols', default=80)).
        Retourne default si un maillon est absent.
        """
        data = cls.DATA
        for key in keys:
            if not isinstance(data, dict) or key not in data:
                return default
            data = data[key]
        return data

    @classmethod
    def set_nested(cls, *keys, value):
        """
        Modifie une clé imbriquée (ex. set_nested('checkout', 'test_mode', value=True)).
        """
        data = cls.DATA
        for key in keys[:-1]:
            if key not in data:
                data[key] = {}
            data = data[key]
        data[keys[-1]] = value

    @classmethod
    def save(cls):
        """Sauvegarde la configuration dans data/settings.json"""
        config_path = DATA_DIR / "settings.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(cls.DATA, f, indent=2, ensure_ascii=False)

    @classmethod
    def toggle_test_mode(cls) -> bool:
        """Bascule le mode test et retourne le nouvel état."""
        current = cls.get_nested('checkout', 'test_mode', default=False)
        new_value = not current
        cls.set_nested('checkout', 'test_mode', value=new_value)
        # Mutuellement exclusif avec preflight
        if new_value:
            cls.set_nested('checkout', 'preflight_mode', value=False)
        cls.save()
        return new_value

    @classmethod
    def toggle_preflight_mode(cls) -> bool:
        """Bascule le mode preflight et retourne le nouvel état."""
        current = cls.get_nested('checkout', 'preflight_mode', default=False)
        new_value = not current
        cls.set_nested('checkout', 'preflight_mode', value=new_value)
        # Mutuellement exclusif avec test_mode
        if new_value:
            cls.set_nested('checkout', 'test_mode', value=False)
        cls.save()
        return new_value

    @classmethod
    def get_timeout(cls, key: str, default: Any) -> Any:
        """Récupère un timeout depuis le profil de vitesse actif."""
        active_profile = cls.get("active_speed_profile", "rapide")
        profiles = cls.get("speed_profiles", {})
        timeouts = profiles.get(active_profile, {}).get("timeouts", {})
        return timeouts.get(key, default)

    @classmethod
    def get_test_mode(cls) -> bool:
        """Retourne l'état du mode test."""
        return cls.get_nested('checkout', 'test_mode', default=False)

    @classmethod
    def get_preflight_mode(cls) -> bool:
        """Retourne l'état du mode preflight (tout sauf validation finale)."""
        return cls.get_nested('checkout', 'preflight_mode', default=False)

    @classmethod
    def get_speed_profile(cls, profile_name: str) -> dict:
        """
        Retourne un profil de vitesse par nom ('rapide', 'moyen', 'lent').
        Retourne un dict vide si le profil n'existe pas.
        """
        return cls.get_nested('speed_profiles', profile_name, default={})

    @classmethod
    def get_default_speed_profile_name(cls) -> str:
        """Retourne le nom du profil de vitesse par défaut."""
        return cls.get('default_speed_profile', 'moyen')

    @classmethod
    def get_merged_speed_config(cls, site_config: dict) -> dict:
        """
        Fusionne les paramètres de vitesse selon cette priorité :
        1. Paramètres explicites du site (typing_behavior, click_behavior, etc.)
        2. Profil de vitesse spécifié par le site (speed_profile)
        3. Profil de vitesse par défaut (default_speed_profile)
        4. Paramètres globaux restants (typing_behavior sans vitesse, etc.)
        
        Retourne un dict avec typing_behavior, click_behavior, touch_behavior, engine_settings
        """
        # Déterminer le profil de vitesse à utiliser
        site_speed_profile = site_config.get('speed_profile', '')
        default_profile_name = cls.get_default_speed_profile_name()
        profile_name = site_speed_profile if site_speed_profile else default_profile_name
        
        # Charger le profil de vitesse
        speed_profile = cls.get_speed_profile(profile_name)
        
        # Construire les configs de base depuis le profil de vitesse
        result = {
            'typing_behavior': {},
            'click_behavior': {},
            'touch_behavior': {},
            'engine_settings': {}
        }
        
        # 1. Appliquer les valeurs du profil de vitesse
        if speed_profile:
            # Mapping des clés du profil vers les clés de config
            if 'typing' in speed_profile:
                result['typing_behavior'].update(speed_profile['typing'])
            if 'click' in speed_profile:
                result['click_behavior'].update(speed_profile['click'])
            if 'touch' in speed_profile:
                result['touch_behavior'].update(speed_profile['touch'])
            if 'engine' in speed_profile:
                result['engine_settings'].update(speed_profile['engine'])
        
        # 2. Appliquer les paramètres globaux restants (non-vitesse)
        global_typing = cls.get('typing_behavior', {})
        global_click = cls.get('click_behavior', {})
        global_touch = cls.get('touch_behavior', {})
        global_engine = cls.get('engine_settings', {})
        
        # Fusionner sans écraser les valeurs du profil de vitesse
        for k, v in global_typing.items():
            if k not in result['typing_behavior']:
                result['typing_behavior'][k] = v
        for k, v in global_click.items():
            if k not in result['click_behavior']:
                result['click_behavior'][k] = v
        for k, v in global_touch.items():
            if k not in result['touch_behavior']:
                result['touch_behavior'][k] = v
        for k, v in global_engine.items():
            if k not in result['engine_settings']:
                result['engine_settings'][k] = v
        
        # 3. Appliquer les overrides explicites du site (priorité maximale)
        site_typing = site_config.get('typing_behavior', {})
        site_click = site_config.get('click_behavior', {})
        site_touch = site_config.get('touch_behavior', {})
        site_engine = site_config.get('engine_settings', {})
        
        result['typing_behavior'].update(site_typing)
        result['click_behavior'].update(site_click)
        result['touch_behavior'].update(site_touch)
        result['engine_settings'].update(site_engine)
        
        # Ajouter le nom du profil utilisé pour debug
        result['_speed_profile_used'] = profile_name
        
        return result

# ========== LOGGER ==========
class Logger:
    def __init__(self, profile_name: str):
        self.profile = profile_name
        self.log_dir = PROFILES_DIR / profile_name / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = self.log_dir / f"{ts}.log"

    def write(self, tag: str, msg: str, color: str = ""):
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        color_code = getattr(Colors, color.upper(), "") if color else ""
        reset = Colors.RESET if color else ""
        line = f"[{timestamp}] [{tag}] {msg}"
        print(f"{color_code}{line}{reset}")
        with open(self.log_file, 'a', encoding='utf-8') as f:
            f.write(line + "\n")

# ========== FINGERPRINT (partagé avec Profile.py) ==========
from fingerprint import generate_stable_fingerprint, get_webgl_windows, get_webgl_macos, get_webgl_linux

# ========== PROFILE MANAGER ==========
class ProfileManager:
    def __init__(self, profile_name: str, device_key: str = None):
        """
        Charge un profil.
        - profile_name: nom du dossier du profil
        - device_key: pour les profils unifiés, "desktop" ou "mobile"
        """
        self.name = profile_name
        self.device_key = device_key
        self.path = PROFILES_DIR / profile_name
        self.data_file = self.path / "metadata.json"

        if not self.data_file.exists():
            raise FileNotFoundError(f"Profile {profile_name} not found")

        with open(self.data_file, 'r', encoding='utf-8') as f:
            self.data = json.load(f)
        
        # Nettoyer les données parasites des anciennes versions
        self._clean_legacy_data()
        
        # Déterminer si c'est un profil unifié
        self.is_unified = "devices" in self.data
        
        if self.is_unified:
            # Profil unifié : extraire les données du device spécifié
            if not device_key:
                device_key = "desktop"  # Par défaut
            self.device_key = device_key
            
            devices = self.data.get("devices", {})
            if device_key not in devices:
                available = list(devices.keys())
                raise ValueError(f"Device '{device_key}' not found in profile. Available: {available}")
            device_data = devices.get(device_key, {})

            # Reconstituer la structure "classique" pour la compatibilité RUNTIME (pas sauvegardé)
            self.fingerprint = device_data.get("fingerprint")
            if not self.fingerprint:
                # Générer un fingerprint si manquant
                temp_identity = self.data.get("identity", {}).copy()
                temp_identity["device_type"] = device_key
                temp_identity["os"] = device_data.get("os", "windows" if device_key == "desktop" else "android")
                self.fingerprint = generate_stable_fingerprint(temp_identity)
                self.data["devices"][device_key]["fingerprint"] = self.fingerprint
                self.save()
            
            # Créer une vue "identity" RUNTIME avec les infos du device (pas sauvegardé dans self.data)
            self.identity = self.data.get("identity", {}).copy()
            self.identity["device_type"] = device_data.get("device_type", device_key)
            self.identity["os"] = device_data.get("os", "windows" if device_key == "desktop" else "android")
            self.identity["screen"] = device_data.get("screen", "1920x1080")
            self.identity["locale"] = device_data.get("locale", "fr-FR")
            
            # NE PAS modifier self.data avec les données runtime pour les profils unifiés
            # self.fingerprint et self.identity sont des attributs d'instance pour le runtime
        else:
            # Ancien format : profil simple
            if "fingerprint" not in self.data:
                self.data["fingerprint"] = generate_stable_fingerprint(self.data.get("identity", {}))
                self.save()
            else:
                # Mise à jour des profils existants : champs manquants
                fp = self.data["fingerprint"]
                screen = fp.get("screen", {})
                ident = self.data.get("identity", {})
                is_mobile = ident.get("device_type") == "mobile" or "Android" in (fp.get("userAgent") or "")
                needs_regen = (
                    "availWidth" not in screen or "availHeight" not in screen or "maxTouchPoints" not in fp
                    or "deviceMemory" not in fp
                    or "webGl:vendor" not in fp or "webGl:renderer" not in fp
                )
                if needs_regen:
                    self.data["fingerprint"] = generate_stable_fingerprint(self.data.get("identity", {}))
                    self.save()
            
            # Pour ancien format, les attributs pointent vers self.data
            self.identity = self.data.get("identity", {})
            self.fingerprint = self.data.get("fingerprint", {})

        self.update_last_used()
    
    def _clean_legacy_data(self):
        """Nettoie les données parasites des anciennes versions."""
        needs_save = False
        
        # Si c'est un profil unifié, supprimer le fingerprint à la racine
        if "devices" in self.data and "fingerprint" in self.data:
            del self.data["fingerprint"]
            needs_save = True
        
        # Nettoyer les champs device-specific de identity pour les profils unifiés
        if "devices" in self.data:
            identity = self.data.get("identity", {})
            for field in ["device_type", "os", "screen", "locale"]:
                if field in identity:
                    del identity[field]
                    needs_save = True
        
        if needs_save:
            self.save()

    def save(self):
        """Sauvegarde les modifications"""
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    def update_last_used(self):
        now = datetime.datetime.now().isoformat()
        if self.is_unified and self.device_key:
            # Pour les profils unifiés, mettre à jour le last_used du device
            if "devices" in self.data and self.device_key in self.data["devices"]:
                self.data["devices"][self.device_key]["last_used"] = now
        else:
            self.data["last_used"] = now
        self.save()

    def add_order_to_history(self, site_domain: str, product_urls: list, status: str = "completed", ip: str = None):
        """
        Ajoute une commande à l'historique du profil.
        
        Args:
            site_domain: Domaine du site (ex: "norev.com")
            product_urls: Liste des URLs des produits commandés
            status: Statut de la commande ("completed", "failed", "test")
            ip: Adresse IP utilisée
        """
        now = datetime.datetime.now().isoformat()
        
        # Initialiser l'historique s'il n'existe pas
        if "order_history" not in self.data:
            self.data["order_history"] = []
        
        # Créer l'entrée de commande
        order_entry = {
            "date": now,
            "site": site_domain,
            "products": product_urls if isinstance(product_urls, list) else [product_urls],
            "device": self.device_key or "unknown",
            "status": status
        }
        
        # Ajouter l'IP si fournie
        if ip:
            order_entry["ip"] = ip
        
        # Ajouter au début de l'historique (plus récent en premier)
        self.data["order_history"].insert(0, order_entry)
        
        # Limiter l'historique aux 50 dernières commandes
        self.data["order_history"] = self.data["order_history"][:50]
        
        self.save()

    def get_order_history(self, site_filter: str = None) -> list:
        """
        Retourne l'historique des commandes, optionnellement filtré par site.
        
        Args:
            site_filter: Si fourni, ne retourne que les commandes de ce site
        """
        history = self.data.get("order_history", [])
        if site_filter:
            history = [o for o in history if o.get("site") == site_filter]
        return history

    def has_ordered_on_site(self, site_domain: str) -> bool:
        """Vérifie si ce profil a déjà commandé sur ce site."""
        return any(o.get("site") == site_domain for o in self.data.get("order_history", []))

    def last_order_on_site(self, site_domain: str) -> dict:
        """Retourne la dernière commande sur ce site, ou None."""
        for order in self.data.get("order_history", []):
            if order.get("site") == site_domain:
                return order
        return None

    @staticmethod
    def list_profiles():
        """Liste tous les profils disponibles. Délègue à core.list_profiles_for_display()."""
        from core import list_profiles_for_display
        return list_profiles_for_display()

# ========== UTILS ==========
def load_json(path: Path) -> Dict[str, Any]:
    """Charge un fichier JSON"""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)

def validate_site_config(config: Dict[str, Any], config_name: str = "") -> List[str]:
    """Valide les champs requis d'une site_config. Retourne la liste des erreurs."""
    errors = []
    required_fields = ["domains", "phases_order", "injection_phases", "selectors"]
    for field in required_fields:
        if field not in config:
            errors.append(f"Champ requis manquant: '{field}'")
    # Vérifier la cohérence phases_order / injection_phases
    phases_order = config.get("phases_order", [])
    injection_phases = config.get("injection_phases", {})
    for phase in phases_order:
        if phase not in injection_phases:
            errors.append(f"Phase '{phase}' dans phases_order mais absente de injection_phases")
    # Vérifier que les steps référencés existent dans selectors ou checkboxes
    selectors = config.get("selectors", {})
    checkboxes = config.get("checkboxes", {})
    for phase, steps in injection_phases.items():
        if not isinstance(steps, list):
            errors.append(f"injection_phases['{phase}'] devrait être une liste")
            continue
        for step in steps:
            if step not in selectors and step not in checkboxes:
                errors.append(f"Step '{step}' (phase '{phase}') absent de selectors et checkboxes")
    return errors


def load_site_config(url: str, supervised: bool = False) -> Optional[Dict[str, Any]]:
    """Charge la config JSON selon l'URL.

    Priorite: config manuelle > config auto-generee > fallback universel.
    """
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.replace("www.", "")

    manual_match = None
    auto_match = None

    for config_file in SITE_CONFIGS_DIR.glob("*.json"):
        try:
            config = load_json(config_file)
            if any(d in domain for d in config.get("domains", [])):
                if config.get("_auto_generated"):
                    auto_match = config
                else:
                    manual_match = config
                    break  # Config manuelle trouvee, prioritaire
        except (OSError, json.JSONDecodeError) as e:
            print(f"{Colors.YELLOW}[!] Impossible de charger {config_file.name}: {e}{Colors.RESET}", file=sys.stderr)
            continue

    # Priorite 1: config manuelle
    if manual_match:
        return manual_match
    # Priorite 2: config auto-generee
    if auto_match:
        return auto_match
    # Priorite 3: fallback universel
    try:
        from universal_checkout import generate_universal_config
        universal = generate_universal_config(url, supervised=supervised)
        if universal:
            return universal
    except ImportError:
        pass

    return None

def clean_digits(value: Any) -> str:
    """Garde uniquement les chiffres"""
    return ''.join(c for c in str(value) if c.isdigit())

def resolve_template(template: str, data: Dict[str, Any]) -> str:
    """Résout les templates {first_name} {last_name}"""
    result = str(template)
    for key, val in data.items():
        result = result.replace(f"{{{key}}}", str(val))
    return result

def load_country_codes() -> Dict[str, str]:
    """Charge les codes pays -> noms depuis data/countries.json (cache partagé avec engine)."""
    from core import get_country_map_raw
    raw = get_country_map_raw()
    result = {}
    for code, val in raw.items():
        if isinstance(val, dict):
            result[code] = val.get("name", code)
        else:
            result[code] = str(val)
    if result:
        return result
    return {
        "FR": "France", "US": "United States", "TR": "Turkey", "DE": "Germany",
        "ES": "Spain", "IT": "Italy", "GB": "United Kingdom", "CA": "Canada"
    }

def load_urls_from_file() -> List[str]:
    """
    Charge les URLs depuis data/urls.txt
    Garde les lignes intactes (les virgules seront traitées plus tard)
    """
    urls_file = DATA_DIR / "urls.txt"
    if not urls_file.exists():
        return []
    try:
        with open(urls_file, 'r', encoding='utf-8') as f:
            return [line.strip() for line in f if line.strip() and not line.startswith('#')]
    except (OSError, IOError) as e:
        print(f"{Colors.YELLOW}[!] Impossible de lire urls.txt: {e}{Colors.RESET}", file=sys.stderr)
        return []

def parse_url_line(line: str) -> List[str]:
    """
    Parse une ligne d'URL pour détecter les commandes groupées
    Sépare par virgule et nettoie chaque URL
    """
    if ',' in line:
        # Commande groupée : plusieurs URLs séparées par virgule
        urls = [url.strip() for url in line.split(',') if url.strip()]
        return urls
    else:
        # Commande simple : une seule URL
        return [line.strip()]

LAST_RUN_FILE = DATA_DIR / "last_run.json"

def save_last_run(selected_profiles: List[str], urls: List[str], url_line_indices: Optional[List[int]] = None) -> None:
    """Enregistre le dernier profil + URLs (+ indices de lignes urls.txt) pour l'option 'Relancer dernier'."""
    try:
        LAST_RUN_FILE.parent.mkdir(parents=True, exist_ok=True)
        data = {"profiles": selected_profiles, "urls": urls}
        if url_line_indices is not None:
            data["url_line_indices"] = url_line_indices
        with open(LAST_RUN_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except (OSError, IOError):
        pass

def load_last_run():
    """Charge le dernier profil + URLs. Retourne (selected_profiles, urls, url_line_indices) ou None si absent/invalide."""
    for path in (LAST_RUN_FILE, Path.cwd() / "last_run.json"):
        if not path.exists():
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            profiles = data.get("profiles")
            urls = data.get("urls")
            if not profiles or not urls:
                continue
            url_line_indices = data.get("url_line_indices")
            return (list(profiles), list(urls), url_line_indices if url_line_indices is not None else None)
        except (OSError, IOError, json.JSONDecodeError):
            continue
    return None

def clear_last_run_if_profiles_deleted(deleted_profile_names: List[str]) -> None:
    """Supprime l'historique 'Relancer dernier' si un des profils supprimés était dedans."""
    if not deleted_profile_names:
        return
    if not LAST_RUN_FILE.exists():
        return
    try:
        with open(LAST_RUN_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        saved = set(data.get("profiles") or [])
        if saved & set(deleted_profile_names):
            LAST_RUN_FILE.unlink()
    except (OSError, IOError, json.JSONDecodeError):
        pass

def ensure_urls_txt_exists():
    """Crée data/urls.txt s'il n'existe pas"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    urls_path = DATA_DIR / "urls.txt"
    if not urls_path.exists():
        default_content = """# URLs pour checkout automatique
# Ajoute tes URLs ici (une par ligne)
# Les lignes commençant par # sont ignorées
# Pour commander plusieurs articles ensemble, sépare les URLs par une virgule

https://ko-fi.com/daijro/shop
https://www.paytr.com/odeme/test
"""
        with open(urls_path, 'w', encoding='utf-8') as f:
            f.write(default_content)
        print(f"{Colors.GREEN}[√] Fichier urls.txt créé avec URLs par défaut{Colors.RESET}\n")

def get_timezone_from_country(country_code: str) -> str:
    """Retourne le timezone selon le pays (utilise si identity.timezone non défini)."""
    timezones = {
        "FR": "Europe/Paris", "US": "America/New_York", "TR": "Europe/Istanbul",
        "DE": "Europe/Berlin", "ES": "Europe/Madrid", "IT": "Europe/Rome",
        "GB": "Europe/London", "CA": "America/Toronto", "BE": "Europe/Brussels",
        "CH": "Europe/Zurich", "NL": "Europe/Amsterdam", "PT": "Europe/Lisbon"
    }
    return timezones.get(country_code.upper() if country_code else "", "Europe/Paris")


def get_timezone_for_profile(ident: dict) -> str:
    """Timezone du profil : identity.timezone (ex. pour proxy) ou déduit du pays. Cohérence IP / JS."""
    return ident.get("timezone") or get_timezone_from_country(ident.get("country", "FR"))

def get_public_ip_via_proxy(proxy_str: str, url: str, timeout: float = 10.0) -> Optional[str]:
    """Récupère l'IP publique vue via le proxy (pour cohérence WebRTC : pas de fuite d'IP réelle)."""
    try:
        from urllib.request import Request, ProxyHandler, build_opener
        proxy_handler = ProxyHandler({"http": proxy_str, "https": proxy_str})
        opener = build_opener(proxy_handler)
        req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip() or None
    except Exception:
        return None


def get_public_ip_no_proxy(timeout: float = 8.0) -> Optional[str]:
    """Récupère l'IP publique de la machine (sans proxy) pour cohérence timezone / IP."""
    try:
        url = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        from urllib.request import Request, urlopen
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
        with urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8").strip() or None
    except Exception:
        return None


def get_timezone_from_ip(ip: str, timeout: float = 5.0) -> Optional[str]:
    """Récupère le timezone (TZ identifier) pour une IP via ip-api.com (gratuit, pas de clé)."""
    if not ip or not ip.strip():
        return None
    try:
        from urllib.request import Request, urlopen
        url = f"http://ip-api.com/json/{ip.strip()}?fields=timezone"
        req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible)"})
        with urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("timezone") or None
    except Exception:
        return None

def _build_base_camoufox_config(fingerprint: dict, ident: dict, country: str) -> dict:
    """
    Construit la configuration de base pour Camoufox.
    
    Args:
        fingerprint: Fingerprint adapté au navigateur
        ident: Identité du profil
        country: Code pays
        
    Returns:
        Dict de configuration pour Camoufox
    """
    screen_config = fingerprint.get("screen", {})
    window_config = fingerprint.get("window", {})
    
    return {
        "navigator.userAgent": fingerprint.get("userAgent"),
        "navigator.platform": fingerprint.get("platform"),
        "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
        "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
        "screen.width": screen_config.get("width", 1920),
        "screen.height": screen_config.get("height", 1080),
        "screen.availWidth": screen_config.get("availWidth", 1920),
        "screen.availHeight": screen_config.get("availHeight", 1040),
        "screen.colorDepth": screen_config.get("colorDepth", 24),
        "screen.pixelDepth": screen_config.get("pixelDepth", 24),
        "window.outerWidth": window_config.get("outerWidth", 1920),
        "window.outerHeight": window_config.get("outerHeight", 1080),
        "window.innerWidth": window_config.get("innerWidth", 1900),
        "window.innerHeight": window_config.get("innerHeight", 980),
        "window.devicePixelRatio": fingerprint.get("devicePixelRatio", 1.0),
        "locale:language": ident.get("locale", "fr-FR").split('-')[0],
        "locale:region": country,
    }


def _add_webgl_to_config(camoufox_config: dict, fingerprint: dict) -> None:
    """Ajoute les infos WebGL au config Camoufox si présentes."""
    if fingerprint.get("webGl:vendor"):
        camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
    if fingerprint.get("webGl:renderer"):
        camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]


def _build_camoufox_kwargs(
    fingerprint: dict,
    ident: dict,
    proxy_str: Optional[str],
    camoufox_config: dict,
    browser_cfg: dict,
    profile_name: str = ""
) -> dict:
    """
    Construit les kwargs pour Camoufox.
    
    Args:
        fingerprint: Fingerprint adapté
        ident: Identité du profil
        proxy_str: Proxy formaté ou None
        camoufox_config: Config déjà construite
        browser_cfg: Config browser depuis AppConfig
        profile_name: Nom du profil pour seed WebGL
        
    Returns:
        Dict kwargs pour Camoufox()
    """
    headless = _get_headless_value(browser_cfg)
    humanize_val = browser_cfg.get("humanize", True)
    block_images = browser_cfg.get("block_images", False)
    
    is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")
    
    camoufox_kw = dict(
        headless=headless,
        humanize=humanize_val,
        geoip=bool(proxy_str),
        proxy=proxy_str,
        config=camoufox_config,
        i_know_what_im_doing=True,
        block_images=block_images,
    )
    
    if is_mobile:
        camoufox_kw["os"] = "linux"
        camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
    else:
        if fingerprint.get("webGl:vendor") and fingerprint.get("webGl:renderer"):
            os_from_ident = (ident.get("os") or "windows").lower()
            os_platform = "macos" if os_from_ident == "macos" else ("windows" if os_from_ident == "windows" else "linux")
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = (fingerprint["webGl:vendor"], fingerprint["webGl:renderer"])
        else:
            os_platform, webgl_platform = _desktop_webgl_for_platform(profile_name)
            camoufox_kw["os"] = os_platform
            camoufox_kw["webgl_config"] = webgl_platform
    
    return camoufox_kw


def _desktop_webgl_for_platform(profile_seed: str = "") -> tuple:
    """Fallback : (os, webgl_config) pour desktop quand le fingerprint n'a pas encore webGl (anciens profils)."""
    seed = hash(profile_seed) & 0x7FFFFFFF
    if sys.platform == "win32":
        lst = get_webgl_windows()
        os_name = "windows"
    elif sys.platform == "darwin":
        lst = get_webgl_macos()
        os_name = "macos"
    else:
        lst = get_webgl_linux()
        os_name = "linux"
    if not lst:
        return (os_name, ("Unknown", "Unknown"))
    idx = seed % len(lst)
    return (os_name, lst[idx])


def _get_headless_value(browser_cfg: dict):
    """Retourne la valeur headless pour Camoufox : False, True, ou 'virtual' (Xvfb sur Linux uniquement)."""
    raw = browser_cfg.get("headless", False)
    if raw == "virtual":
        if sys.platform.startswith("linux"):
            return "virtual"
        print(f"{Colors.YELLOW}[i] headless='virtual' est réservé à Linux (Xvfb). Sous {sys.platform}, utilisation headless=True.{Colors.RESET}", file=sys.stderr)
        return True
    if raw in (True, "true", "yes", 1):
        return True
    return False

def _mask_proxy_credentials(proxy_str: str) -> str:
    """Masque les credentials dans une URL proxy pour les logs. Ex: http://user:pass@host -> http://***:***@host"""
    if not proxy_str:
        return proxy_str
    return _PROXY_CREDS_PATTERN.sub(r'\1***:***\2', proxy_str)


def get_proxy_string(proxy_data: Any) -> Optional[str]:
    """Convertit les données proxy en format Camoufox.
    Supporte le nouveau format: {enabled, type, address, username, password}
    """
    if not proxy_data:
        return None

    if isinstance(proxy_data, str):
        if not proxy_data.startswith("http"):
            return f"http://{proxy_data}"
        return proxy_data

    if isinstance(proxy_data, dict):
        # Nouveau format avec enabled/type/address
        if "enabled" in proxy_data:
            if not proxy_data.get("enabled", False):
                return None  # Proxy désactivé
            
            proxy_type = proxy_data.get("type", "http")
            address = proxy_data.get("address", "")
            if not address:
                return None
            
            username = proxy_data.get("username", "")
            password = proxy_data.get("password", "")
            
            # Construire l'URL du proxy
            if username and password:
                # Format: type://user:pass@host:port
                return f"{proxy_type}://{username}:{password}@{address}"
            else:
                return f"{proxy_type}://{address}"
        
        # Ancien format avec "server"
        server = proxy_data.get("server")
        if server:
            if not server.startswith("http"):
                return f"http://{server}"
            return server

    return None

def _move_browser_window_top_right() -> None:
    """Place la fenêtre du navigateur à droite de la console (ou en haut à droite par défaut). Windows uniquement."""
    if sys.platform != "win32":
        return
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        screen_width = user32.GetSystemMetrics(0)
        found_hwnd = []

        def enum_cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, buf, 256)
                if buf.value == "MozillaWindowClass":
                    found_hwnd.append(hwnd)
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        if not found_hwnd:
            return
        hwnd = found_hwnd[0]

        SWP_NOACTIVATE = 0x0010
        if _CONSOLE_RIGHT_EDGE > 0:
            # Mode hybride : coller à droite de la console, pas de SWP_NOSIZE
            new_x = _CONSOLE_RIGHT_EDGE
            user32.SetWindowPos(hwnd, None, new_x, 0, 0, 0, 0x0001 | SWP_NOACTIVATE)
        else:
            # Mode standard : coller en haut à droite de l'écran
            class RECT(ctypes.Structure):
                _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                            ("right", wintypes.LONG), ("bottom", wintypes.LONG)]
            rect = RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            w = rect.right - rect.left
            new_x = max(0, screen_width - w)
            user32.SetWindowPos(hwnd, None, new_x, 0, 0, 0, 0x0001 | SWP_NOACTIVATE)
    except (OSError, ctypes.WinError, ValueError) as e:
        import logging as _log
        _log.getLogger(__name__).debug("Window positioning failed (non-fatal): %s", e)


# Design unifié — print_header, print_separator, display_profiles importés depuis common
def wrap_text(text: str, max_width: int = 76, indent: str = "    ") -> List[str]:
    """Découpe un texte long en plusieurs lignes"""
    if len(text) <= max_width:
        return [text]

    lines = []
    while len(text) > max_width:
        # Trouver le dernier espace avant max_width
        split_pos = text.rfind('/', 0, max_width)
        if split_pos == -1 or split_pos < max_width // 2:
            split_pos = max_width

        lines.append(text[:split_pos + 1])
        text = indent + text[split_pos + 1:]

    if text:
        lines.append(text)

    return lines

def display_urls(url_lines: List[str]):
    """
    Affiche la liste des URLs disponibles avec détection des commandes groupées
    Affiche les URLs complètes sur plusieurs lignes si nécessaire
    """
    print_header("URLs disponibles")

    for idx, line in enumerate(url_lines, 1):
        urls_in_line = parse_url_line(line)

        if len(urls_in_line) > 1:
            print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.MAGENTA}Commande groupée ({len(urls_in_line)} articles){Colors.RESET}")
            for i, url in enumerate(urls_in_line, 1):
                wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 12, indent="       ")
                for j, wrapped in enumerate(wrapped_lines):
                    if j == 0:
                        print(f"       {Colors.WHITE}Article {i}: {wrapped}{Colors.RESET}")
                    else:
                        print(f"       {wrapped}")
        else:
            url = urls_in_line[0]
            wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 10, indent="  ")
            for j, wrapped in enumerate(wrapped_lines):
                if j == 0:
                    print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.WHITE}{wrapped}{Colors.RESET}")
                else:
                    print(f"    {wrapped}")

    print_separator()
    print(f"{Colors.YELLOW}  Numero(s) de commande (ex: 1 ou 1,3,5)   [N] URL manuelle   [O] Ouvrir le navigateur seul   [Entree] Quitter{Colors.RESET}")
    print_separator()

# ========== EXECUTION ==========
def _emit_step_failure(page, step_name, phase, s_data, config, merged_config, logger, user_callback=None):
    """Émet le hook on_step_failure pour les add-ons, puis délègue à user_callback si fourni.
    Retourne 'retry'|'skip'|'stop' (défaut: 'stop')."""
    emit_hook("on_step_failure", page=page, step_name=step_name, phase=phase, s_data=s_data, config=config, merged_config=merged_config, logger=logger)
    if user_callback:
        try:
            return user_callback(page, step_name, phase, s_data, config, merged_config, logger) or "stop"
        except Exception:
            return "stop"
    return "stop"


# Timeout global pour une session checkout (secondes)
_MAX_CHECKOUT_SESSION_SECONDS = 600  # 10 minutes par défaut


class _CheckoutSessionTimeout(Exception):
    """Raised when the checkout session exceeds the maximum allowed duration."""
    pass


def execute_profile(profile_name: str, urls: List[str], device_key: str = None, on_step_failed_callback=None) -> bool:
    """Exécute un checkout avec identité FIXE du profil.
    - device_key: pour les profils unifiés, "desktop" ou "mobile"
    - on_step_failed_callback: optionnel, pour mode hybride (apprentissage sur blocage)
    """
    # Callback passé à run_injection : émet le hook on_step_failure puis délègue à l'éventuel callback utilisateur
    def _step_failure_callback(page, step_name, phase, s_data, config, merged_config, logger):
        return _emit_step_failure(page, step_name, phase, s_data, config, merged_config, logger, on_step_failed_callback)

    # Variable pour stocker le résultat avant la fermeture du navigateur
    # (la fermeture peut échouer sur Windows/libuv sans que le processus ait échoué)
    _checkout_success = None
    _session_start_time = time.monotonic()

    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[KO] {e}{Colors.RESET}")
        return False

    logger = Logger(profile_name)

    # Timeout global de session (configurable via settings.json)
    max_session_sec = (AppConfig.DATA or {}).get("global_settings", {}).get(
        "max_checkout_session_seconds", _MAX_CHECKOUT_SESSION_SECONDS
    )

    main_url = urls[0]
    config = load_site_config(main_url)
    if not config:
        logger.write("ERR", f"Pas de configuration pour {main_url}", "RED")
        return False

    # Validation de la config (warnings, non bloquants pour les configs auto/universelles)
    if not config.get("_auto_generated") and not config.get("settings", {}).get("universal_mode"):
        config_errors = validate_site_config(config)
        if config_errors:
            critical_errors = [e for e in config_errors if "selectors" in e.lower() or "phases_order" in e.lower()]
            non_critical_errors = [e for e in config_errors if e not in critical_errors]
            for err in non_critical_errors:
                logger.write("WARN", f"Config validation: {err}", "YELLOW")
            if critical_errors:
                for err in critical_errors:
                    logger.write("ERR", f"Config validation critique: {err}", "RED")
                return False

    # Log du mode utilise
    if config.get("settings", {}).get("universal_mode"):
        logger.write("INFO", "Mode universel active - detection automatique des champs", "CYAN")
        if config.get("settings", {}).get("supervised_mode"):
            logger.write("INFO", "Mode supervise : corrections en temps reel activees", "CYAN")
    elif config.get("_auto_generated"):
        logger.write("INFO", "Config auto-generee utilisee", "CYAN")

    emit_hook("config_loaded", config=config)
    emit_hook("before_run", profile_name=profile_name, urls=urls, config=config)
    
    # Générer un ID unique pour le suivi de progression
    checkout_id = f"{profile_name}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    update_checkout_progress(checkout_id, "initializing", 5, "Configuration chargée")
    
    # Proxy override (addon-proxy peut avoir défini config["_proxy_override"])
    proxy_override = config.get("_proxy_override")

    site_settings = config.get("settings", {})
    max_pieces = site_settings.get("max_limited_edition_pieces")
    if max_pieces is not None:
        for url in urls:
            # OPTIMISATION: Utilise la regex pré-compilée
            match = _LIMITED_EDITION_PATTERN.search(url)
            if match:
                pieces_in_url = int(match.group(1))
                logger.write("INFO", f"URL '{url.split('/')[-1]}' indique une édition limitée : {pieces_in_url} pièces", "MAGENTA")
                if pieces_in_url > max_pieces:
                    logger.write("SKIP", f"Le nombre de pièces ({pieces_in_url}) dépasse le maximum autorisé ({max_pieces}). Arrêt.", "YELLOW")
                    return True

    schedule_config = config.get("schedule", {})
    if schedule_config.get("enabled", False):
        start_at_str = schedule_config.get("start_at")
        if start_at_str:
            try:
                start_at = datetime.datetime.fromisoformat(start_at_str.replace("Z", "+00:00"))
                now = datetime.datetime.now(datetime.timezone.utc)

                if start_at > now:
                    wait_seconds = (start_at - now).total_seconds()
                    logger.write("WAIT", f"Démarrage programmé à {start_at_str}. Attente de {wait_seconds:.0f} secondes...", "YELLOW")
                    time.sleep(wait_seconds)
                    logger.write("GO", "Heure de démarrage atteinte. Lancement du processus !", "GREEN")
                else:
                    logger.write("INFO", "Heure de démarrage déjà passée, lancement immédiat.", "CYAN")
            except ValueError:
                logger.write("ERR", f"Format de date invalide dans schedule.start_at: '{start_at_str}'", "RED")
                return False

    country_codes = load_country_codes()

    logger.write("==", f"PROFIL: {profile_name}", "MAGENTA")
    if len(urls) > 1:
        logger.write("==", f"COMMANDE GROUPÉE: {len(urls)} articles", "MAGENTA")
    for i, url in enumerate(urls, 1):
        logger.write("==", f"Article #{i}: {url}", "MAGENTA")

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    # Adapter le fingerprint pour Camoufox (nouvelle structure common/chrome/camoufox)
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")

    entity_type = ident.get("entity_type", "perso").lower()
    entity_label = "PRO" if entity_type in ("company", "pro") else "PERSO"
    logger.write("INFO", f"Type: {entity_label}", "MAGENTA")
    logger.write("INFO", f"Fingerprint: {fingerprint.get('userAgent', 'N/A')[:50]}...", "CYAN")

    # Assurer que le chemin système inclut le répertoire du script pour l'import de 'engine'
    sys.path.insert(0, str(BASE_DIR))
    try:
        from injection_engine import run_injection, signal_checkout_done, StopRequested, _selector_healing_log
    except ImportError:
        logger.write("ERR", "Module 'injection_engine.py' introuvable. Assurez-vous qu'il est dans src/.", "RED")
        return False

    try:
        country = ident.get("country", "FR")
        window_config = fingerprint.get("window", {})
        is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")

        proxy_str = (proxy_override if proxy_override else get_proxy_string(pm.data.get("proxy")))
        timezone = get_timezone_for_profile(ident)
        
        # OPTIMISATION: Utilisation du helper pour construire la config de base
        camoufox_config = _build_base_camoufox_config(fingerprint, ident, country)
        _add_webgl_to_config(camoufox_config, fingerprint)
        
        # Apply stealth fingerprint if enabled (before proxy/timezone adjustments)
        camoufox_config = apply_stealth_fingerprint(
            camoufox_config,
            ident,
            AppConfig.DATA,
            logger
        )
        
        # Camoufox ne supporte pas navigator.deviceMemory dans config → on ne l'injecte pas
        if not proxy_str:
            # Cohérence IP / timezone : le site voit l'IP réelle, on aligne le timezone JS sur cette IP.
            public_ip = get_public_ip_no_proxy()
            if public_ip:
                tz = get_timezone_from_ip(public_ip)
                camoufox_config["timezone"] = tz or timezone
                if tz:
                    logger.write("INFO", f"Timezone (IP machine): {tz}", "CYAN")
            else:
                camoufox_config["timezone"] = timezone
        if fingerprint.get("webGl:vendor"):
            camoufox_config["webGl:vendor"] = fingerprint["webGl:vendor"]
        if fingerprint.get("webGl:renderer"):
            camoufox_config["webGl:renderer"] = fingerprint["webGl:renderer"]

        # Variable pour stocker l'IP utilisée (pour enregistrement dans le profil)
        used_ip = None
        
        if proxy_str:
            logger.write("INFO", f"Proxy: {_mask_proxy_credentials(proxy_str)}", "CYAN")
            ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
            ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
            webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
            if webrtc_ip:
                used_ip = webrtc_ip
                camoufox_config["webrtc:ipv4"] = webrtc_ip
                logger.write("INFO", f"WebRTC IPv4 forcé: {webrtc_ip}", "CYAN")
                tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
                camoufox_config["timezone"] = tz_from_ip or timezone
                if tz_from_ip:
                    logger.write("INFO", f"Timezone (IP): {tz_from_ip}", "CYAN")
            else:
                camoufox_config["timezone"] = timezone
        else:
            # Sans proxy, utiliser l'IP publique directe
            used_ip = public_ip
        
        # Enregistrer l'IP utilisée dans le profil
        if used_ip:
            pm.data["last_ip"] = used_ip
            pm.data["last_ip_date"] = datetime.datetime.now().isoformat()
            pm.save()
            logger.write("INFO", f"IP enregistrée: {used_ip}", "CYAN")

        logger.write("INFO", f"Identite FIXE chargee (generee le {fingerprint.get('generated_at', 'N/A')[:10]})", "GREEN")

        # Chemin du fichier cookies pour ce profil (séparé par device pour profils unifiés)
        if pm.is_unified and pm.device_key:
            cookies_path = pm.path / f"cookies_{pm.device_key}.json"
        else:
            cookies_path = pm.path / "cookies.json"
        console_topmost_stop = threading.Event()

        # Import paresseux : Camoufox/Playwright ne sont chargés qu'au moment du lancement du navigateur
        from camoufox.sync_api import Camoufox

        browser_cfg = AppConfig.get("browser") or {}
        block_images = browser_cfg.get("block_images", False)
        headless = _get_headless_value(browser_cfg)
        humanize_val = browser_cfg.get("humanize", True)
        # Tous les profils : os + webgl_config depuis le fingerprint (fixe par profil) pour ne pas fuiter le GPU réel.
        camoufox_kw = dict(
            headless=headless,
            humanize=humanize_val,
            geoip=bool(proxy_str),
            proxy=proxy_str,
            config=camoufox_config,
            i_know_what_im_doing=True,
            block_images=block_images,
        )
        if is_mobile:
            camoufox_kw["os"] = "linux"
            camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
        else:
            if fingerprint.get("webGl:vendor") and fingerprint.get("webGl:renderer"):
                os_from_ident = (ident.get("os") or "windows").lower()
                os_platform = "macos" if os_from_ident == "macos" else ("windows" if os_from_ident == "windows" else "linux")
                camoufox_kw["os"] = os_platform
                camoufox_kw["webgl_config"] = (fingerprint["webGl:vendor"], fingerprint["webGl:renderer"])
            else:
                os_platform, webgl_platform = _desktop_webgl_for_platform(pm.name)
                camoufox_kw["os"] = os_platform
                camoufox_kw["webgl_config"] = webgl_platform
        # Si console positionnée (hybrid mode), adapter la taille de la fenêtre navigateur
        if _CONSOLE_RIGHT_EDGE > 0 and not is_mobile:
            try:
                screen_w = ctypes.windll.user32.GetSystemMetrics(0)
                screen_h = ctypes.windll.user32.GetSystemMetrics(1)
                outer_w = screen_w - _CONSOLE_RIGHT_EDGE
                outer_h = screen_h
                camoufox_kw["window"] = (outer_w, outer_h)
            except Exception:
                pass

        # Binaire local (Navigateur/Camoufox/)
        if CAMOUFOX_LOCAL_PATH.exists():
            camoufox_kw["executable_path"] = str(CAMOUFOX_LOCAL_PATH)

        with Camoufox(**camoufox_kw) as browser:
            inner_w = window_config.get("innerWidth", 1900)
            inner_h = window_config.get("innerHeight", 980)
            # Adapter le viewport si la fenêtre est contrainte
            if _CONSOLE_RIGHT_EDGE > 0 and not is_mobile:
                try:
                    screen_w = ctypes.windll.user32.GetSystemMetrics(0)
                    outer_w = screen_w - _CONSOLE_RIGHT_EDGE
                    inner_w = max(outer_w - 40, 800)
                    inner_h = max(ctypes.windll.user32.GetSystemMetrics(1) - 130, 600)
                except Exception:
                    pass
            record_video_dir = config.get("_record_video_dir")
            if is_mobile:
                # Contexte mobile : touch, viewport = fingerprint (cohérence smartphone)
                ctx_kw = {"viewport": {"width": inner_w, "height": inner_h}, "has_touch": True}
                if record_video_dir:
                    ctx_kw["record_video_dir"] = record_video_dir
                context = browser.new_context(**ctx_kw)
                page = context.new_page()
            else:
                if record_video_dir:
                    context = browser.new_context(
                        viewport={"width": inner_w, "height": inner_h},
                        record_video_dir=record_video_dir,
                    )
                    page = context.new_page()
                else:
                    page = browser.new_page()
                    page.set_viewport_size({"width": inner_w, "height": inner_h})

            # #43 - PageErrorMonitor : capturer erreurs JS et reseau pour diagnostic
            _page_error_monitor = None
            if PageErrorMonitor is not None:
                try:
                    _page_error_monitor = PageErrorMonitor(page, logger=logger)
                except Exception as _pem_err:
                    logger.write("WARN", f"PageErrorMonitor init failed: {_pem_err}", "YELLOW")

            # #9 - HTTPErrorTracker : detecter 403/429/5xx pendant le checkout
            _http_error_tracker = None
            if HTTPErrorTracker is not None:
                try:
                    _http_error_tracker = HTTPErrorTracker(logger=logger)
                    _http_error_tracker.setup(page)
                    config["_http_error_tracker"] = _http_error_tracker
                except Exception as _het_err:
                    logger.write("WARN", f"HTTPErrorTracker init failed: {_het_err}", "YELLOW")

            # #25 - PSPRedirectWatcher : detecter redirections vers PSP hosted
            _psp_redirect_watcher = None
            if PSPRedirectWatcher is not None:
                try:
                    _psp_redirect_watcher = PSPRedirectWatcher(page, logger=logger)
                    config["_psp_redirect_watcher"] = _psp_redirect_watcher
                except Exception as _prw_err:
                    logger.write("WARN", f"PSPRedirectWatcher init failed: {_prw_err}", "YELLOW")

            # #50 - PendingRequestTracker : suivre les requetes en cours
            _pending_tracker = None
            if PendingRequestTracker is not None:
                try:
                    _pending_tracker = PendingRequestTracker(page, logger=logger)
                    config["_pending_request_tracker"] = _pending_tracker
                except Exception as _prt_err:
                    logger.write("WARN", f"PendingRequestTracker init failed: {_prt_err}", "YELLOW")

            # #4 - Handling popups/onglets paiement (PayPal, 3DS bank pages)
            _payment_popups = []

            def _on_popup(popup_page):
                """Capture les popups de paiement pour interaction."""
                try:
                    popup_url = popup_page.url or ""
                    _payment_popups.append(popup_page)
                    logger.write("POPUP", f"Nouvelle fenetre detectee: {popup_url[:80]}", "CYAN")
                    # Attendre le chargement de la popup
                    try:
                        popup_page.wait_for_load_state("domcontentloaded", timeout=15000)
                    except Exception:
                        pass
                    # Stocker dans la config pour que injection_engine puisse y acceder
                    config["_payment_popups"] = _payment_popups
                except Exception as _pop_err:
                    logger.write("WARN", f"Popup handler error: {_pop_err}", "YELLOW")

            try:
                page.context.on("page", _on_popup)
            except Exception as _pop_setup_err:
                logger.write("WARN", f"Popup listener setup failed: {_pop_setup_err}", "YELLOW")

            # #46 - Blocage requetes inutiles (analytics, tracking, pub)
            _block_tracking = (AppConfig.DATA or {}).get("global_settings", {}).get("block_tracking", False)
            if _block_tracking and setup_request_blocking is not None:
                try:
                    setup_request_blocking(page, enabled=True, logger=logger)
                except Exception as _blk_err:
                    logger.write("WARN", f"Request blocking failed: {_blk_err}", "YELLOW")

            # #5.6 - Crash recovery : détecter un crash navigateur et abort proprement
            _page_crashed = threading.Event()
            def _on_page_crash():
                _page_crashed.set()
                logger.write("ERROR", "Page crash détecté — checkout interrompu", "RED")
            try:
                page.on("crash", _on_page_crash)
                page.on("close", lambda: _page_crashed.set())
            except Exception as _crash_setup_err:
                logger.write("WARN", f"Crash handler setup failed: {_crash_setup_err}", "YELLOW")
            config["_page_crashed"] = _page_crashed

            # #5.5 - Health check : vérifier que navigator.webdriver est bien masqué (Camoufox stealth)
            try:
                _wd_value = page.evaluate("() => navigator.webdriver")
                if _wd_value:
                    logger.write("WARN", "navigator.webdriver=true détecté — stealth possiblement insuffisant", "YELLOW")
                else:
                    logger.write("DEBUG", "navigator.webdriver=false — stealth OK", "CYAN")
            except Exception:
                pass  # Page pas encore chargée, vérification différée

            # Fenêtre navigateur le plus en haut à droite possible (Windows) — court délai pour création fenêtre
            _dom_timeout = AppConfig.get_timeout("domcontentloaded_timeout_ms", _DEFAULT_DOM_TIMEOUT_MS)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=_dom_timeout)
            except (TimeoutError, Exception) as _dom_err:
                logger.write("WARN", f"Timeout domcontentloaded ({_dom_timeout}ms) avant positionnement fenêtre : {_dom_err}", "YELLOW")
            time.sleep(0.15)
            _move_browser_window_top_right()

            # Option : garder la console au premier plan pendant le checkout (app_config launcher.console_always_on_top)
            launcher_cfg = (AppConfig.DATA or {}).get("launcher", {})
            if sys.platform == "win32" and launcher_cfg.get("console_always_on_top", False):
                def _keep_console_on_top():
                    try:
                        # OPTIMISATION: ctypes importé au niveau module
                        kernel32 = ctypes.windll.kernel32
                        user32 = ctypes.windll.user32
                        HWND_TOPMOST = -1
                        SWP_NOMOVE, SWP_NOSIZE, SWP_NOACTIVATE = 0x0002, 0x0001, 0x0010
                        while not console_topmost_stop.wait(2):
                            hwnd = kernel32.GetConsoleWindow()
                            if hwnd:
                                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
                    except (OSError, ValueError) as e:
                        logger.write("WARN", f"Console topmost failed (non-fatal): {e}", "YELLOW")
                t = threading.Thread(target=_keep_console_on_top, daemon=True)
                t.start()

            try:
                # Charger les cookies existants si présents (avant toute navigation)
                had_cookies_before_navigation = False
                if cookies_path.exists():
                    try:
                        with open(cookies_path, 'r', encoding='utf-8') as f:
                            storage_state = json.load(f)
                        if storage_state.get("cookies"):
                            page.context.add_cookies(storage_state["cookies"])
                            had_cookies_before_navigation = True
                            logger.write("OK", f"Cookies chargés ({len(storage_state['cookies'])} cookies)", "GREEN")
                    except json.JSONDecodeError as e:
                        logger.write("ERR", f"Cookies corrompus ({cookies_path}) : {e}", "RED")
                    except Exception as e:
                        logger.write("ERR", f"Impossible de charger les cookies : {e}", "RED")

                logger.write("INFO", f"Navigation vers {main_url}", "CYAN")
                update_checkout_progress(checkout_id, "navigating", 15, f"Navigation vers {main_url}")
                
                # Retry logic configurable : settings globaux + surcharge par site
                global_retry = (AppConfig.get("global_settings") or {}).get("retry", {})
                site_retry = config.get("retry", {})  # Surcharge par site si définie
                
                nav_max_attempts = site_retry.get("navigation_max_attempts", 
                                    global_retry.get("navigation_max_attempts", 
                                    global_retry.get("max_attempts", 3)))
                nav_delay = site_retry.get("delay_between_attempts_sec",
                             global_retry.get("delay_between_attempts_sec", 2))
                nav_timeout = config.get("settings", {}).get("navigation_timeout_ms",
                               global_retry.get("navigation_timeout_ms", 60000))
                
                # #37 - Pre-check connectivity : verifier avant de naviguer
                if pre_check_connectivity is not None:
                    try:
                        _proxy_cfg = config.get("proxy")
                        _conn = pre_check_connectivity(main_url, proxy=_proxy_cfg, timeout=8, logger=logger)
                        if not _conn.get("dns"):
                            logger.write("ERR", f"DNS resolution echouee pour {main_url}", "RED")
                    except Exception:
                        pass

                navigation_success = False
                for attempt in range(1, nav_max_attempts + 1):
                    try:
                        # OPTIMISATION: domcontentloaded est plus rapide que load (défaut)
                        # Un humain commence à interagir dès que la page est visible, pas quand toutes les images sont chargées
                        page.goto(main_url, timeout=nav_timeout, wait_until="domcontentloaded")
                        navigation_success = True
                        break
                    except (TimeoutError, Exception) as nav_error:
                        if attempt < nav_max_attempts:
                            logger.write("WARN", f"Tentative {attempt}/{nav_max_attempts} échouée, rechargement...", "YELLOW")
                            _reload_timeout = AppConfig.get_timeout("page_reload_timeout_ms", 30000)
                            try:
                                page.reload(timeout=_reload_timeout, wait_until="domcontentloaded")
                            except (TimeoutError, Exception) as _reload_err:
                                logger.write("WARN", f"Timeout reload ({_reload_timeout}ms) tentative {attempt}/{nav_max_attempts} : {_reload_err}", "YELLOW")
                            time.sleep(nav_delay)
                        else:
                            logger.write("ERR", f"Échec navigation après {nav_max_attempts} tentatives : {nav_error}", "RED")
                            raise nav_error
                
                if not navigation_success:
                    raise CheckoutError(f"Navigation échouée après {nav_max_attempts} tentatives")

                # Validation post-navigation : vérifier que la page a bien chargé
                try:
                    page_title = page.title() or ""
                    page_url = page.url or ""
                    # Détecter les pages d'erreur courantes
                    error_indicators = ["404", "403", "500", "502", "503", "not found", "access denied", "server error"]
                    title_lower = page_title.lower()
                    if any(err in title_lower for err in error_indicators):
                        logger.write("WARN", f"Page potentiellement en erreur - titre: '{page_title}'", "YELLOW")
                    elif "about:blank" in page_url or not page_url.startswith("http"):
                        logger.write("WARN", f"Navigation incomplète - URL: {page_url}", "YELLOW")
                    else:
                        logger.write("OK", f"Page chargée: {page_title[:60]}", "GREEN")
                except Exception as _nav_check_err:
                    logger.write("WARN", f"Impossible de valider la navigation: {_nav_check_err}", "YELLOW")

                # #13 - Validation pre-checkout : verifier que la page est prete
                if pre_checkout_validation is not None:
                    try:
                        _pre_val = pre_checkout_validation(page, config, logger=logger)
                        if not _pre_val["ready"]:
                            for _err in _pre_val["errors"]:
                                logger.write("ERR", f"Pre-checkout: {_err}", "RED")
                    except Exception as _pv_err:
                        logger.write("WARN", f"Pre-checkout validation error: {_pv_err}", "YELLOW")

                # Pre-warm: simulate human browsing before checkout (configurable in settings.json)
                pre_warm_page(page, logger, config, AppConfig.DATA)

                # #61 - PSP Detection : identifier le processeur de paiement pour adapter la strategie
                if detect_psp is not None:
                    try:
                        psp_name, psp_confidence, psp_methods = detect_psp(page, logger=logger)
                        if psp_name != "native" and psp_confidence >= 40:
                            config["_detected_psp"] = psp_name
                            config["_psp_confidence"] = psp_confidence
                            config["_psp_config"] = get_psp_config(psp_name)
                            logger.write("PSP", f"Strategie adaptee pour {psp_name} (confiance {psp_confidence}%)", "GREEN")
                    except Exception as _psp_err:
                        logger.write("WARN", f"PSP detection failed: {_psp_err}", "YELLOW")

                # #29 - State machine : initialiser pour suivre le flux checkout
                if CheckoutStateMachine is not None:
                    _state_machine = CheckoutStateMachine(config)
                    config["_state_machine"] = _state_machine

                # #63 - BIN routing : identifier le PSP optimal pour cette carte
                if BINRouter is not None:
                    try:
                        _bin_router = BINRouter(str(DATA_DIR / "bin_psp_matrix.json"))
                        if _bin_router.is_loaded:
                            card_number = pm.data.get("card_number", "")
                            if card_number:
                                best_psp = _bin_router.get_best_psp(card_number)
                                if best_psp:
                                    config["_bin_best_psp"] = best_psp
                                    logger.write("BIN", f"PSP optimal pour BIN {card_number[:6]}: {best_psp['psp']} ({best_psp['success_rate']}%)", "CYAN")
                                if _bin_router.expects_3ds(card_number):
                                    config["_bin_expects_3ds"] = True
                                    logger.write("BIN", f"BIN {card_number[:6]}: 3DS probable", "YELLOW")
                    except Exception as _bin_err:
                        logger.write("WARN", f"BIN routing error: {_bin_err}", "YELLOW")

                # #68/#69 - Platform-specific handlers : detecter Shopify/PrestaShop et stocker le handler
                if ShopifyHandler is not None and ShopifyHandler.is_shopify(page):
                    _shopify = ShopifyHandler(page, logger=logger)
                    config["_platform_handler"] = _shopify
                    config["_detected_platform"] = "shopify"
                    _version = _shopify.detect_checkout_version()
                    config["_platform_version"] = _version
                    logger.write("PLATFORM", f"Shopify detecte (checkout {_version})", "CYAN")
                elif PrestaShopHandler is not None and PrestaShopHandler.is_prestashop(page):
                    _presta = PrestaShopHandler(page, logger=logger)
                    config["_platform_handler"] = _presta
                    config["_detected_platform"] = "prestashop"
                    _version = _presta.detect_version()
                    config["_platform_version"] = _version
                    logger.write("PLATFORM", f"PrestaShop detecte (v{_version})", "CYAN")
                elif WooCommerceHandler is not None and WooCommerceHandler.is_woocommerce(page):
                    _woo = WooCommerceHandler(page, logger=logger)
                    config["_platform_handler"] = _woo
                    config["_detected_platform"] = "woocommerce"
                    logger.write("PLATFORM", "WooCommerce detecte", "CYAN")

                # #55 - reCAPTCHA v3 : detecter la presence pour ajuster le comportement
                if detect_recaptcha_v3 is not None:
                    try:
                        _v3 = detect_recaptcha_v3(page)
                        if _v3:
                            config["_recaptcha_v3"] = True
                            logger.write("CAPTCHA", "reCAPTCHA v3 detecte (score silencieux)", "CYAN")
                    except Exception:
                        pass

                # #66 - Anti-fraud : adapter le comportement selon les systemes detectes
                if adapt_behavior_for_antifraud is not None:
                    _antifraud_systems = config.get("_detected_antifraud", [])
                    if _antifraud_systems:
                        adapt_behavior_for_antifraud(config, _antifraud_systems, logger=logger)
                        if simulate_human_browsing is not None:
                            try:
                                simulate_human_browsing(page, config, logger=logger)
                            except Exception:
                                pass

                # #67 - Country rules : stocker les regles du pays dans le config
                if get_country_rules is not None:
                    _country = config.get("country", (config.get("identity") or {}).get("country", ""))
                    if _country:
                        config["_country_rules"] = get_country_rules(_country)

                # #65 - Payment method auto-selection : detecter les methodes disponibles
                if detect_available_payment_methods is not None:
                    try:
                        _payment_methods = detect_available_payment_methods(page, logger=logger)
                        config["_available_payment_methods"] = _payment_methods
                    except Exception:
                        pass

                # #8 - Circuit breaker : initialiser pour ce run
                if CircuitBreaker is not None:
                    config["_circuit_breaker"] = CircuitBreaker(failure_threshold=5, reset_timeout=300)

                # #11 - Adaptive timeouts : initialiser le tracker
                if AdaptiveTimeouts is not None:
                    config["_adaptive_timeouts"] = AdaptiveTimeouts(base_timeout_ms=5000)

                # #12 - Checkout state : sauvegarder l'etat pour recovery
                if CheckoutState is not None:
                    config["_checkout_state"] = CheckoutState()

                # #28 - Cookie consent : fermer le bandeau avant de commencer
                if dismiss_cookie_consent is not None:
                    try:
                        dismiss_cookie_consent(page, logger=logger)
                    except Exception:
                        pass

                # #21 - Country detect : detecter le pays depuis le formulaire
                if detect_selected_country is not None:
                    try:
                        _detected_country = detect_selected_country(page)
                        if _detected_country:
                            config["_detected_country"] = _detected_country
                            logger.write("INFO", f"Pays detecte dans le formulaire : {_detected_country}", "CYAN")
                    except Exception:
                        pass

                # #34 - Funnel analytics : initialiser le tracker
                if CheckoutAnalytics is not None:
                    _site_name = config.get("site_name", config.get("name", ""))
                    _profile_name = pm.name if pm else ""
                    _psp_name = (config.get("_detected_psp") or {}).get("name", "")
                    config["_analytics"] = CheckoutAnalytics(site=_site_name, profile=_profile_name, psp=_psp_name)

                # #44 - Shadow DOM : detecter si la page utilise des shadow DOMs
                if has_shadow_dom is not None:
                    try:
                        if has_shadow_dom(page):
                            config["_has_shadow_dom"] = True
                            logger.write("INFO", "Shadow DOM detecte sur la page", "CYAN")
                    except Exception:
                        pass

                # #47 - Memory manager : initialiser le gestionnaire memoire
                if MemoryManager is not None:
                    config["_memory_manager"] = MemoryManager(warning_mb=512, critical_mb=1024)

                # #48 - Image blocking : bloquer images/media si configure
                if setup_image_blocking is not None and config.get("block_images", False):
                    try:
                        setup_image_blocking(page)
                        logger.write("PERF", "Blocage images/media active", "CYAN")
                    except Exception:
                        pass

                # #72 - Config enrichment : charger les enrichissements existants et initialiser le tracker
                if ConfigAutoEnricher is not None:
                    _site_domain = config.get("_site_domain", "")
                    if _site_domain:
                        config["_config_enricher"] = ConfigAutoEnricher(domain=_site_domain)
                        # Charger les enrichissements precedents
                        if load_enrichments is not None:
                            _existing = load_enrichments(_site_domain)
                            if _existing:
                                config["_auto_enrichments"] = _existing

                # #31 - Snapshot : initialiser le snapshot manager
                if CheckoutSnapshot is not None:
                    _site_name = config.get("site_name", config.get("name", "unknown"))
                    config["_snapshot"] = CheckoutSnapshot(site_name=_site_name)

                # #19 - Frame cache : initialiser le cache d'iframes
                if FrameCache is not None:
                    config["_frame_cache"] = FrameCache()

                # Mode hybride : forcer profil LENT pour permettre observation et intervention
                if on_step_failed_callback:
                    config["speed_profile"] = "lent"
                    logger.write("INFO", "Mode hybride : profil vitesse LENT (observation / intervention)", "CYAN")

                try:
                    # Vérifier le timeout global de session avant de lancer l'injection
                    elapsed = time.monotonic() - _session_start_time
                    if elapsed > max_session_sec:
                        raise _CheckoutSessionTimeout(
                            f"Session timeout: {elapsed:.0f}s > {max_session_sec}s max"
                        )

                    test_mode = AppConfig.get_test_mode()
                    preflight_mode = AppConfig.get_preflight_mode()
                    update_checkout_progress(checkout_id, "processing", 30, "Exécution du checkout...")

                    # #49 - TimeoutBudget : budget temps global pour le checkout
                    if TimeoutBudget is not None:
                        _timeout_budget = TimeoutBudget(total_seconds=max_session_sec)
                        config["_timeout_budget"] = _timeout_budget

                    # #26 - HumanizedTiming : variation realiste des delais
                    if HumanizedTiming is not None:
                        _speed = config.get("speed_profile", "moyen")
                        config["_humanized_timing"] = HumanizedTiming(speed_profile=_speed)

                    # #7 - Verifier que la page est vivante avant de lancer l'injection
                    if check_page_alive is not None:
                        _current_url = page.url or ""
                        if not check_page_alive(page):
                            logger.write("WARN", "Page non responsive avant injection, tentative recovery", "YELLOW")
                            if check_page_alive_with_recovery is not None:
                                check_page_alive_with_recovery(page, _current_url, logger=logger)

                    # #27 - Verifier absence de challenge anti-bot avant de demarrer
                    if check_antibot_challenge is not None:
                        _ab_check = check_antibot_challenge(page, logger=logger)
                        if _ab_check:
                            logger.write("WARN", f"Challenge {_ab_check['provider']} detecte, attente resolution...", "YELLOW")
                            if wait_for_antibot_resolution is not None:
                                wait_for_antibot_resolution(page, timeout_sec=60, logger=logger)

                    # #5.6 - Vérifier que le navigateur n'a pas crashé avant l'injection
                    if _page_crashed.is_set():
                        logger.write("ERROR", "Navigateur crashé avant l'injection — checkout abandonné", "RED")
                        raise CheckoutError("Browser crash detected before injection")

                    # #53 - Session keepalive : maintenir la session active pendant les operations longues
                    _keepalive = None
                    if SessionKeepAlive is not None:
                        _keepalive = SessionKeepAlive(page, interval_sec=90, logger=logger)
                        _keepalive.start()

                    try:
                        success = run_injection(page, pm, config, logger, country_codes, AppConfig, urls, had_cookies_before_navigation, test_mode, preflight_mode=preflight_mode, on_step_failed_callback=_step_failure_callback)
                    finally:
                        if _keepalive is not None:
                            _keepalive.stop()

                    # #14 - Post-checkout verification : confirmer le resultat
                    if success and post_checkout_verification is not None:
                        try:
                            _post_result = post_checkout_verification(page, config, logger=logger)
                            if _post_result["status"] == "failed":
                                logger.write("ERR", f"Post-verification: echec ({_post_result['reason']})", "RED")
                                success = False
                            elif _post_result["order_id"]:
                                logger.write("OK", f"Commande #{_post_result['order_id']}", "GREEN")
                        except Exception as _pv_err:
                            logger.write("WARN", f"Post-checkout verification error: {_pv_err}", "YELLOW")

                    # #34 - Funnel analytics : finaliser le run
                    _analytics = config.get("_analytics")
                    if _analytics:
                        try:
                            _summary = _analytics.finalize(success)
                            logger.write("ANALYTICS", f"Run: {_summary['result']} | {_summary['phases_completed']}/{_summary['phases_total']} phases | {_summary['fields_ok']}/{_summary['fields_total']} champs | {_summary['duration_ms']}ms", "CYAN")
                        except Exception:
                            pass

                    # #47 - Memory manager : resume final
                    _mem = config.get("_memory_manager")
                    if _mem:
                        try:
                            _mem_summary = _mem.get_summary()
                            if _mem_summary["delta_mb"] > 100:
                                logger.write("MEM", f"Delta memoire: +{_mem_summary['delta_mb']}MB ({_mem_summary['gc_collections']} GC)", "YELLOW")
                        except Exception:
                            pass

                    # #72 - Config enrichment : sauvegarder les enrichissements observes
                    _enricher = config.get("_config_enricher")
                    if _enricher:
                        try:
                            _enricher.save()
                        except Exception:
                            pass

                    if success:
                        update_checkout_progress(checkout_id, "completed", 100, "Checkout réussi!")
                    else:
                        update_checkout_progress(checkout_id, "failed", 100, "Checkout échoué")
                except _CheckoutSessionTimeout as timeout_err:
                    logger.write("ERR", f"Session expirée : {timeout_err}", "RED")
                    update_checkout_progress(checkout_id, "timeout", 100, str(timeout_err))
                    success = False
                except StopRequested:
                    logger.write("STOP", "Arrêt demandé (touche S).", "YELLOW")
                    success = False

                # Sauvegarder les cookies à la fin de la session
                _cookies_saved = False
                try:
                    cookies = page.context.cookies()
                    storage_state = {"cookies": cookies, "origins": []}
                    with open(cookies_path, 'w', encoding='utf-8') as f:
                        json.dump(storage_state, f, indent=2, ensure_ascii=False)
                    _cookies_saved = True
                    logger.write("OK", f"Cookies sauvegardés ({len(cookies)} cookies)", "GREEN")
                except Exception as e:
                    logger.write("ERR", f"Impossible de sauvegarder les cookies : {e}", "RED")

                if success:
                    _pf = AppConfig.get_preflight_mode()
                    if _pf:
                        logger.write("PREFLIGHT", "Preflight OK - tous les champs remplis, validation non effectuee", "GREEN")
                    else:
                        logger.write("OK", "Processus termine avec succes", "GREEN")
                    # Enregistrer la commande dans l'historique du profil
                    try:
                        site_domain = config.get("domains", ["unknown"])[0] if config else "unknown"
                        test_mode = AppConfig.get_test_mode()
                        status = "preflight" if _pf else ("test" if test_mode else "completed")
                        last_ip = pm.data.get("last_ip")
                        pm.add_order_to_history(site_domain, urls, status=status, ip=last_ip)
                        logger.write("OK", get_i18n_message("checkout_saved_history", "Commande enregistrée dans l'historique ({site})").format(site=site_domain), "GREEN")
                    except Exception as e:
                        logger.write("WARN", get_i18n_message("checkout_history_fail", "Impossible d'enregistrer l'historique : {msg}").format(msg=e), "YELLOW")
                else:
                    logger.write("KO", get_i18n_message("checkout_errors_done", "Processus terminé avec erreurs"), "RED")

                # #27 - Auto-healing : résumé des sélecteurs corrigés en runtime
                if _selector_healing_log:
                    logger.write("HEAL", f"{len(_selector_healing_log)} sélecteur(s) corrigé(s) en runtime :", "YELLOW")
                    for fname, info in _selector_healing_log.items():
                        logger.write("HEAL", f"  {fname}: '{info['primary'][:35]}' -> '{info['used'][:35]}' (x{info['count']})", "YELLOW")
                    # Proposer la mise à jour du config
                    try:
                        config_path = config.get("_source_path", "")
                        if config_path:
                            logger.write("HEAL", f"Mettre à jour {config_path} avec les sélecteurs corrigés ? Lancer scripts/update_healed_selectors.py", "CYAN")
                    except Exception:
                        pass
                    _selector_healing_log.clear()

                # #43 - PageErrorMonitor : resume des erreurs JS/reseau de la session
                if _page_error_monitor is not None:
                    try:
                        err_summary = _page_error_monitor.get_summary()
                        if err_summary["js_errors"] > 0 or err_summary["failed_requests"] > 0:
                            logger.write("DIAG", f"JS errors: {err_summary['js_errors']}, Network fails: {err_summary['failed_requests']}, Critical: {err_summary['has_critical']}", "YELLOW" if err_summary["has_critical"] else "CYAN")
                        _page_error_monitor.cleanup()
                    except Exception:
                        pass

                # #9 - HTTPErrorTracker : resume des erreurs HTTP de la session
                if _http_error_tracker is not None:
                    try:
                        _http_summary = _http_error_tracker.get_summary()
                        if _http_summary["total_errors"] > 0:
                            logger.write("DIAG", f"HTTP errors: {_http_summary['total_errors']}, Blocked: {_http_summary['blocked']}, Rate limited: {_http_summary['rate_limited']}", "YELLOW" if _http_summary["blocked"] else "CYAN")
                        _http_error_tracker.cleanup()
                    except Exception:
                        pass

                # #35 - Rapport de fin de run structure
                if print_checkout_report is not None:
                    try:
                        _run_duration = time.monotonic() - _session_start_time
                        _analytics = {
                            "site": config.get("domains", ["unknown"])[0] if config else "unknown",
                            "status": "success" if success else "failed",
                            "duration_sec": _run_duration,
                            "psp": config.get("_detected_psp", "native"),
                            "phases_completed": config.get("_phases_completed", 0),
                            "phases_total": config.get("_phases_total", 0),
                            "fields_ok": config.get("_fields_ok", 0),
                            "fields_failed": config.get("_fields_failed", 0),
                            "fields_skipped": config.get("_fields_skipped", 0),
                            "fields_healed": config.get("_fields_healed", 0),
                            "retries": config.get("_retries", 0),
                            "js_errors": err_summary["js_errors"] if _page_error_monitor and err_summary else 0,
                        }
                        print_checkout_report(logger, _analytics)
                    except Exception:
                        pass

                _checkout_success = success
                emit_hook("after_run", success=success, profile_name=profile_name, urls=urls)
                emit_hook("on_checkout_success" if success else "on_checkout_failure", profile_name=profile_name, urls=urls)
                return success
            finally:
                console_topmost_stop.set()
                clear_checkout_progress(checkout_id)

    except Exception as e:
        # Erreur de fermeture du navigateur (Windows/libuv) : ne pas considérer comme échec
        # si le processus de checkout avait réussi
        is_browser_close_error = "Browser.close" in str(e) or "Connection closed" in str(e)
        if is_browser_close_error and _checkout_success is True:
            logger.write("WARN", get_i18n_message("checkout_browser_close_ignored", "Erreur de fermeture navigateur (ignorée)"), "YELLOW")
            emit_hook("after_run", success=True, profile_name=profile_name, urls=urls)
            emit_hook("on_checkout_success", profile_name=profile_name, urls=urls)
            return True
        
        logger.write("ERR", get_i18n_message("checkout_fatal_error", "Erreur fatale : {msg}").format(msg=e), "RED")
        # OPTIMISATION: traceback importé au niveau module
        traceback.print_exc()
        success = _checkout_success if _checkout_success is not None else False
        emit_hook("after_run", success=success, profile_name=profile_name, urls=urls)
        emit_hook("on_checkout_failure", profile_name=profile_name, urls=urls)
        return success

# ========== TEST FINGERPRINT ==========
def run_fingerprint_test(profile_name: str, device_key: str = None) -> None:
    """Ouvre le profil avec Camoufox et navigue vers l'URL de test fingerprint (browserscan, pixelscan, etc.)."""
    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[!] {e}{Colors.RESET}")
        return

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")
    country = ident.get("country", "FR")
    window_config = fingerprint.get("window", {})
    is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")
    proxy_str = get_proxy_string(pm.data.get("proxy"))

    # OPTIMISATION: Utilisation des helpers pour construire la config
    camoufox_config = _build_base_camoufox_config(fingerprint, ident, country)
    _add_webgl_to_config(camoufox_config, fingerprint)
    
    # Gestion timezone selon proxy
    if not proxy_str:
        public_ip = get_public_ip_no_proxy()
        if public_ip:
            tz = get_timezone_from_ip(public_ip)
            camoufox_config["timezone"] = tz or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)
    else:
        ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
        webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
        if webrtc_ip:
            camoufox_config["webrtc:ipv4"] = webrtc_ip
            tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
            camoufox_config["timezone"] = tz_from_ip or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)

    test_url = (AppConfig.DATA or {}).get("global_settings", {}).get("fingerprint_test_url", "https://www.browserscan.net")
    browser_cfg = AppConfig.get("browser") or {}

    from camoufox.sync_api import Camoufox

    # OPTIMISATION: Utilisation du helper pour construire les kwargs
    camoufox_kw = _build_camoufox_kwargs(fingerprint, ident, proxy_str, camoufox_config, browser_cfg, profile_name)
    headless = camoufox_kw.get("headless")
    if CAMOUFOX_LOCAL_PATH.exists():
        camoufox_kw["executable_path"] = str(CAMOUFOX_LOCAL_PATH)

    inner_w = window_config.get("innerWidth", 1900)
    inner_h = window_config.get("innerHeight", 980)
    print(f"{Colors.CYAN}[*] Ouverture du profil '{profile_name}' ({'Mobile' if is_mobile else 'Desktop'}) vers {test_url}{Colors.RESET}\n")
    with Camoufox(**camoufox_kw) as browser:
        if is_mobile:
            context = browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            page = context.new_page()
        else:
            page = browser.new_page()
            page.set_viewport_size({"width": inner_w, "height": inner_h})
        page.goto(test_url, timeout=AppConfig.get_timeout("page_goto_timeout_ms", 60000))
        if not sys.platform.startswith("linux") or headless != "virtual":
            _dom_timeout_fp = AppConfig.get_timeout("domcontentloaded_timeout_ms", _DEFAULT_DOM_TIMEOUT_MS)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=_dom_timeout_fp)
            except (TimeoutError, Exception) as _dom_err:
                print(f"{Colors.YELLOW}[WARN] Timeout domcontentloaded ({_dom_timeout_fp}ms) fingerprint test : {_dom_err}{Colors.RESET}")
            _move_browser_window_top_right()
        print(f"{Colors.GREEN}[OK] Consultez les résultats du test sur la page.{Colors.RESET}")
        print(f"{Colors.YELLOW}     Appuyez sur ENTRÉE pour fermer le navigateur...{Colors.RESET}\n")
        input()
    print(f"{Colors.CYAN}[*] Navigateur fermé.{Colors.RESET}\n")


# ========== SESSION LIBRE (navigateur sans URL / sans checkout) ==========
def run_browser_only(profile_name: str, device_key: str = None) -> None:
    """Ouvre le profil dans un navigateur sans URL : session libre, l'utilisateur navigue comme il veut."""
    try:
        pm = ProfileManager(profile_name, device_key)
    except FileNotFoundError as e:
        print(f"{Colors.RED}[!] {e}{Colors.RESET}")
        return

    # Utiliser les attributs d'instance (compatibles profils unifiés et anciens)
    ident = pm.identity if hasattr(pm, 'identity') else pm.data.get("identity", {})
    raw_fingerprint = pm.fingerprint if hasattr(pm, 'fingerprint') else pm.data.get("fingerprint", {})
    fingerprint = get_fingerprint_for_browser(raw_fingerprint, "camoufox")
    country = ident.get("country", "FR")
    window_config = fingerprint.get("window", {})
    is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 or "Android" in (fingerprint.get("userAgent") or "")
    proxy_str = get_proxy_string(pm.data.get("proxy"))

    # OPTIMISATION: Utilisation des helpers pour construire la config
    camoufox_config = _build_base_camoufox_config(fingerprint, ident, country)
    _add_webgl_to_config(camoufox_config, fingerprint)
    
    # Gestion timezone selon proxy
    if not proxy_str:
        public_ip = get_public_ip_no_proxy()
        if public_ip:
            tz = get_timezone_from_ip(public_ip)
            camoufox_config["timezone"] = tz or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)
    else:
        ip_service = (AppConfig.DATA or {}).get("global_settings", {}).get("public_ip_service", "https://api.ipify.org?format=text")
        ip_timeout = (AppConfig.DATA or {}).get("global_settings", {}).get("default_timeouts", {}).get("public_ip_check", 10) / 1000.0
        webrtc_ip = get_public_ip_via_proxy(proxy_str, ip_service, timeout=ip_timeout)
        if webrtc_ip:
            camoufox_config["webrtc:ipv4"] = webrtc_ip
            tz_from_ip = get_timezone_from_ip(webrtc_ip, timeout=AppConfig.get_timeout("timezone_lookup_timeout_sec", 5.0))
            camoufox_config["timezone"] = tz_from_ip or get_timezone_for_profile(ident)
        else:
            camoufox_config["timezone"] = get_timezone_for_profile(ident)

    browser_cfg = AppConfig.get("browser") or {}

    from camoufox.sync_api import Camoufox

    # OPTIMISATION: Utilisation du helper pour construire les kwargs
    camoufox_kw = _build_camoufox_kwargs(fingerprint, ident, proxy_str, camoufox_config, browser_cfg, profile_name)
    if CAMOUFOX_LOCAL_PATH.exists():
        camoufox_kw["executable_path"] = str(CAMOUFOX_LOCAL_PATH)

    inner_w = window_config.get("innerWidth", 1900)
    inner_h = window_config.get("innerHeight", 980)

    # Chemin du fichier cookies (séparé par device pour profils unifiés)
    if pm.is_unified and pm.device_key:
        cookies_path = pm.path / f"cookies_{pm.device_key}.json"
    else:
        cookies_path = pm.path / "cookies.json"

    print(f"{Colors.CYAN}[*] Ouverture du profil '{profile_name}' en session libre ({'Mobile' if is_mobile else 'Desktop'}){Colors.RESET}\n")
    with Camoufox(**camoufox_kw) as browser:
        if is_mobile:
            context = browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            page = context.new_page()
        else:
            page = browser.new_page()
            page.set_viewport_size({"width": inner_w, "height": inner_h})
        _dom_timeout_free = AppConfig.get_timeout("domcontentloaded_timeout_ms", _DEFAULT_DOM_TIMEOUT_FP_MS)
        try:
            page.wait_for_load_state("domcontentloaded", timeout=_dom_timeout_free)
        except (TimeoutError, Exception) as _dom_err:
            print(f"{Colors.YELLOW}[WARN] Timeout domcontentloaded ({_dom_timeout_free}ms) session libre : {_dom_err}{Colors.RESET}")
        time.sleep(0.1)
        _move_browser_window_top_right()

        if cookies_path.exists():
            try:
                with open(cookies_path, 'r', encoding='utf-8') as f:
                    storage_state = json.load(f)
                if storage_state.get("cookies"):
                    page.context.add_cookies(storage_state["cookies"])
                    print(f"{Colors.GREEN}[OK] Cookies chargés.{Colors.RESET}")
            except (OSError, json.JSONDecodeError) as e:
                print(f"{Colors.YELLOW}[!] Impossible de charger les cookies : {e}{Colors.RESET}")

        page.goto("about:blank", timeout=AppConfig.get_timeout("about_blank_timeout_ms", 10000))
        print(f"{Colors.GREEN}[OK] Navigateur ouvert. Session libre : naviguez comme vous voulez.{Colors.RESET}")
        print(f"{Colors.YELLOW}     Appuyez sur ENTRÉE dans cette console pour fermer le navigateur.{Colors.RESET}\n")
        input()

        try:
            cookies = page.context.cookies()
            storage_state = {"cookies": cookies, "origins": []}
            with open(cookies_path, 'w', encoding='utf-8') as f:
                json.dump(storage_state, f, indent=2, ensure_ascii=False)
            print(f"{Colors.GREEN}[OK] Cookies sauvegardés.{Colors.RESET}")
        except (OSError, IOError) as e:
            print(f"{Colors.YELLOW}[!] Impossible de sauvegarder les cookies : {e}{Colors.RESET}")

    print(f"{Colors.CYAN}[*] Navigateur fermé.{Colors.RESET}\n")

# ========== MENU PRINCIPAL ==========
def main():
    """Menu principal avec couleurs optimisé pour Windows CMD"""
    if sys.platform == "win32":
        subprocess.run(["chcp", "65001"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=True)
        subprocess.run(["cls"], shell=True)
    else:
        subprocess.run(["clear"])

    AppConfig.load()
    ensure_urls_txt_exists()
    load_addons()

    # Mode test fingerprint : --fingerprint-test ou -t
    if "--fingerprint-test" in sys.argv or "-t" in sys.argv:
        profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
        if not profiles:
            print(f"\n{Colors.RED}[!] Aucun profil dans profiles/{Colors.RESET}")
            sys.exit(1)
        print_header("Test fingerprint - Selection du profil")
        print(f"\n{Colors.BOLD}{Colors.YELLOW}  SELECTION DU PROFIL{Colors.RESET}\n")
        display_profiles(profiles)
        print(f"\n  {Colors.RED}[0]{Colors.RESET} Quitter")
        print_separator()
        try:
            choice = input(f"\n{Colors.CYAN}  Numero du profil a tester : {Colors.RESET}").strip()
            if choice == "0":
                sys.exit(0)
            idx = int(choice)
            if idx < 1 or idx > len(profiles):
                raise IndexError("hors limite")
            selected_name = profiles[idx - 1]["name"]
        except (ValueError, IndexError):
            print(f"{Colors.RED}[!] Choix invalide.{Colors.RESET}")
            sys.exit(1)
        run_fingerprint_test(selected_name)
        sys.exit(0)

    profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])

    if not profiles:
        print(f"\n{Colors.RED}[!] Aucun profil dans profiles/{Colors.RESET}")
        sys.exit(1)

    # Redimensionner la console selon le nombre de profils
    # Profils Real_ = 2 lignes, autres = 1 ligne + header/footer
    real_count = sum(1 for p in profiles if p.get("name", "").startswith("Real_"))
    other_count = len(profiles) - real_count
    lines_needed = (real_count * 2) + other_count + 18
    # Largeur minimale de 105 pour les lignes Real_ avec détails
    min_width = 105 if real_count > 0 else 90
    resize_console(lines_needed, min_width)

    print_header("Checkout - Selection profil et commande")
    print()

    # Boucle pour permettre la bascule du mode test/preflight avec [T]/[F]
    while True:
        # Afficher l'état du mode
        test_mode = AppConfig.get_test_mode()
        preflight_mode = AppConfig.get_preflight_mode()
        if preflight_mode:
            print(f"{Colors.BOLD}{Colors.CYAN}  SELECTION DU PROFIL{Colors.RESET}   {Colors.CYAN}[MODE PREFLIGHT]{Colors.RESET} Tout sauf validation finale\n")
        elif test_mode:
            print(f"{Colors.BOLD}{Colors.YELLOW}  SELECTION DU PROFIL{Colors.RESET}   {Colors.YELLOW}[MODE TEST]{Colors.RESET} Pause avant validation\n")
        else:
            # Gros avertissement MODE RÉEL bien visible
            print(f"{Colors.RED}  {'='*70}{Colors.RESET}")
            print(f"{Colors.RED}{Colors.BOLD}  !!!  ATTENTION : MODE REEL - PAIEMENTS REELS ACTIFS  !!!{Colors.RESET}")
            print(f"{Colors.RED}  {'='*70}{Colors.RESET}")
            print(f"{Colors.YELLOW}  Appuyez sur [T] ou [F] pour changer de mode{Colors.RESET}\n")

        display_profiles(profiles)

        print(f"\n  {Colors.GREEN}[A]{Colors.RESET} Tous   {Colors.GREEN}[P]{Colors.RESET} Plusieurs (ex: 1,2,3)   {Colors.GREEN}[L]{Colors.RESET} Relancer dernier")
        print(f"  {Colors.MAGENTA}[M]{Colors.RESET} Modifier profil   {Colors.CYAN}[T]{Colors.RESET} Mode Test   {Colors.CYAN}[F]{Colors.RESET} Preflight   {Colors.RED}[0]{Colors.RESET} Quitter")
        print_separator()

        choice = input(f"\n{Colors.CYAN}  Choix profil : {Colors.RESET}").strip()

        # Bascule mode test
        if choice.upper() == "T":
            new_state = AppConfig.toggle_test_mode()
            if new_state:
                print(f"\n{Colors.YELLOW}[MODE TEST] Active - Le checkout s'arretera avant la validation du paiement{Colors.RESET}")
            else:
                print(f"\n{Colors.GREEN}[MODE REEL] Active - Le checkout validera le paiement automatiquement{Colors.RESET}")
            time.sleep(1)
            # Réafficher le menu
            subprocess.run(["cls"] if os.name == "nt" else ["clear"], shell=(os.name == "nt"))
            print_header("Checkout - Selection profil et commande")
            print()
            continue

        # Bascule mode preflight
        if choice.upper() == "F":
            new_state = AppConfig.toggle_preflight_mode()
            if new_state:
                print(f"\n{Colors.CYAN}[MODE PREFLIGHT] Active - Tout sauf la validation finale{Colors.RESET}")
            else:
                print(f"\n{Colors.GREEN}[MODE REEL] Active - Le checkout validera le paiement automatiquement{Colors.RESET}")
            time.sleep(1)
            subprocess.run(["cls"] if os.name == "nt" else ["clear"], shell=(os.name == "nt"))
            print_header("Checkout - Selection profil et commande")
            print()
            continue

        # Modifier un profil
        if choice.upper() == "M":
            # Importer et lancer le mode édition
            from profile_manager import mode_edit
            mode_edit()
            # Réafficher le menu après modification
            subprocess.run(["cls"] if os.name == "nt" else ["clear"], shell=(os.name == "nt"))
            print_header("Checkout - Selection profil et commande")
            print()
            # Recharger les profils (ils ont peut-être changé)
            profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
            continue
        
        break  # Sortir de la boucle si ce n'est pas [T] ou [M]

    used_last_run = False
    try:

        if choice == "0":
            print(f"{Colors.YELLOW}Au revoir !{Colors.RESET}")
            sys.exit(0)

        if choice.upper() == "L":
            last = load_last_run()
            if not last:
                print(f"{Colors.RED}[!] Aucun dernier lancement enregistré.{Colors.RESET}")
                print(f"{Colors.YELLOW}     Choisissez un profil (ex: 3), puis un numéro de commande dans urls.txt (ex: 2).{Colors.RESET}")
                print(f"{Colors.YELLOW}     Après un run complet, [L] relancera ce même couple profil + site.{Colors.RESET}")
                sys.exit(1)
            saved_profiles, saved_urls, saved_line_indices = last
            # Convertir les dicts en noms si nécessaire (compatibilité ancien format)
            saved_profile_names = []
            for p in saved_profiles:
                if isinstance(p, dict):
                    saved_profile_names.append(p.get("name", ""))
                else:
                    saved_profile_names.append(str(p))
            profile_names = {p["name"] for p in profiles}
            invalid_profiles = [n for n in saved_profile_names if n not in profile_names]
            if invalid_profiles:
                print(f"{Colors.RED}[!] Option invalide : le(s) profil(s) ont été supprimés ({', '.join(invalid_profiles)}). Relance impossible.{Colors.RESET}")
                sys.exit(1)
            if saved_line_indices:
                url_lines = load_urls_from_file()
                if not url_lines:
                    print(f"{Colors.RED}[!] Option invalide : urls.txt est vide ou absent. Les URLs ont changé, relance impossible.{Colors.RESET}")
                    sys.exit(1)
                current_urls = []
                for idx in saved_line_indices:
                    if idx < 1 or idx > len(url_lines):
                        print(f"{Colors.RED}[!] Option invalide : les URLs ont été modifiées (urls.txt). Relance impossible.{Colors.RESET}")
                        sys.exit(1)
                    current_urls.extend(parse_url_line(url_lines[idx - 1]))
                if current_urls != saved_urls:
                    print(f"{Colors.RED}[!] Option invalide : les URLs ont été modifiées (urls.txt). Relance impossible.{Colors.RESET}")
                    sys.exit(1)
            # Convertir les anciens formats (strings) en dicts
            selected_profiles = []
            for sp in saved_profiles:
                if isinstance(sp, str):
                    selected_profiles.append({"name": sp, "device_key": None})
                else:
                    selected_profiles.append(sp)
            urls = saved_urls
            used_last_run = True
            first_name = selected_profiles[0]["name"] if isinstance(selected_profiles[0], dict) else selected_profiles[0]
            if len(selected_profiles) == 1 and len(urls) == 1:
                print(f"\n{Colors.GREEN}[OK] Relance: profil '{first_name}', site: {urls[0]}{Colors.RESET}")
            elif len(selected_profiles) == 1:
                print(f"\n{Colors.GREEN}[OK] Relance: profil '{first_name}', {len(urls)} site(s):{Colors.RESET}")
                for u in urls[:5]:
                    print(f"       {u}")
                if len(urls) > 5:
                    print(f"       ... et {len(urls) - 5} autre(s)")
            else:
                profile_names = [p["name"] if isinstance(p, dict) else p for p in selected_profiles]
                print(f"\n{Colors.GREEN}[OK] Relance: {len(selected_profiles)} profil(s) ({', '.join(profile_names)}), {len(urls)} site(s):{Colors.RESET}")
                print(f"       {urls[0]}" + (f" (+{len(urls)-1} autre(s))" if len(urls) > 1 else ""))
        elif choice.upper() == "A":
            selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")} for p in profiles]
            print(f"\n{Colors.GREEN}[OK] {len(selected_profiles)} profil(s) selectionne(s){Colors.RESET}")
        elif choice.upper() == "P" or "," in choice:
            # "P" ou "1,2" ou "3, 5, 7" : plusieurs profils
            if choice.upper() == "P":
                indices_str = input(f"{Colors.CYAN}  Indices (ex: 1,3,5) : {Colors.RESET}").strip()
            else:
                indices_str = choice
            selected_indices = [int(i.strip()) for i in indices_str.split(",") if i.strip()]
            selected_profiles = [{"name": profiles[i - 1]["name"], "device_key": profiles[i - 1].get("device_key")} for i in selected_indices if 1 <= i <= len(profiles)]
            if not selected_profiles:
                print(f"{Colors.RED}[!] Aucun indice valide (ex: 1,2,3){Colors.RESET}")
                sys.exit(1)
            print(f"\n{Colors.GREEN}[OK] {len(selected_profiles)} profil(s) selectionne(s){Colors.RESET}")
        else:
            idx = int(choice)
            if idx < 1 or idx > len(profiles):
                raise IndexError("hors limite")
            p = profiles[idx - 1]
            selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")}]
            display_name = f"{p['name']}[{p.get('device_key', 'default')}]" if p.get("device_key") else p["name"]
            print(f"\n{Colors.GREEN}[OK] Profil '{display_name}'{Colors.RESET}")

    except (ValueError, IndexError):
        print(f"{Colors.RED}[!] Choix invalide (un numero, 1,2,3, A, L ou 0){Colors.RESET}")
        sys.exit(1)

    url_line_indices = None
    if not used_last_run:
        url_lines = load_urls_from_file()
        if url_lines:
            display_urls(url_lines)
            url_choice = input(f"\n{Colors.CYAN}  Choix commande : {Colors.RESET}").strip()
            if not url_choice:
                print(f"{Colors.YELLOW}Aucune selection. Au revoir !{Colors.RESET}")
                sys.exit(0)
            if url_choice.upper() == "O":
                run_browser_only(selected_profiles[0])
                print(f"{Colors.YELLOW}Appuyez sur ENTRÉE pour quitter...{Colors.RESET}")
                input()
                sys.exit(0)
            if url_choice.upper() == "N":
                url_input = input(f"{Colors.CYAN}  URL(s) (sep. par virgule) : {Colors.RESET}").strip()
                urls = parse_url_line(url_input) if url_input else []
            else:
                try:
                    line_indices = [int(i.strip()) for i in url_choice.split(',')]
                    urls = []
                    for line_idx in line_indices:
                        if 1 <= line_idx <= len(url_lines):
                            line_urls = parse_url_line(url_lines[line_idx - 1])
                            urls.extend(line_urls)
                    if not urls:
                        print(f"{Colors.RED}[!] Aucune URL valide sélectionnée{Colors.RESET}")
                        sys.exit(1)
                    url_line_indices = line_indices
                    if len(urls) > 1:
                        print(f"\n{Colors.GREEN}[√] COMMANDE GROUPÉE: {len(urls)} article(s) sélectionné(s):{Colors.RESET}")
                    else:
                        print(f"\n{Colors.GREEN}[√] 1 article sélectionné:{Colors.RESET}")
                    for i, u in enumerate(urls, 1):
                        print(f"  {Colors.WHITE}→ Article {i}: {u}{Colors.RESET}")
                except ValueError:
                    print(f"{Colors.RED}[!] Format invalide. Utilisez des numéros (ex: 1,3,5), [N] URL manuelle ou [O] Ouvrir le navigateur seul.{Colors.RESET}")
                    sys.exit(1)
        else:
            print(f"\n{Colors.YELLOW}[i] Fichier 'urls.txt' vide ou non trouvé.{Colors.RESET}")
            print_separator()
            url_input = input(f"\n{Colors.CYAN}{Colors.BOLD}>>> Entrez l'URL ou [O] Ouvrir le navigateur seul : {Colors.RESET}").strip()
            if url_input.strip().upper() == "O":
                run_browser_only(selected_profiles[0])
                print(f"{Colors.YELLOW}Appuyez sur ENTRÉE pour quitter...{Colors.RESET}")
                input()
                sys.exit(0)
            urls = parse_url_line(url_input) if url_input else []

    if not urls:
        print(f"{Colors.RED}[!] Aucune URL fournie{Colors.RESET}")
        sys.exit(1)

    for u in urls:
        if not u.startswith("http"):
            print(f"{Colors.RED}[!] URL invalide : '{u}' (doit commencer par http:// ou https://){Colors.RESET}")
            sys.exit(1)

    save_last_run(selected_profiles, urls, url_line_indices)

    # EXECUTION
    print_header("DEMARRAGE DES PROCESSUS")

    results = []
    for profile_info in selected_profiles:
        profile_name = profile_info["name"] if isinstance(profile_info, dict) else profile_info
        device_key = profile_info.get("device_key") if isinstance(profile_info, dict) else None
        display_name = f"{profile_name}[{device_key}]" if device_key else profile_name
        print(f"\n{Colors.CYAN}{Colors.BOLD}[>>] Traitement : {display_name}{Colors.RESET}")
        success = execute_profile(profile_name, urls, device_key)
        results.append((display_name, success))
        # OPTIMISATION: Libérer la mémoire après chaque profil traité
        gc.collect()

    # RESUME
    print_header("RÉSUMÉ FINAL")

    success_count = sum(1 for _, success in results if success)
    total_count = len(results)

    for profile_name, success in results:
        status_icon = "√" if success else "✗"
        status_color = Colors.GREEN if success else Colors.RED
        print(f"{status_color}{Colors.BOLD}[{status_icon}] {profile_name}{Colors.RESET}")

    print_separator()
    print(f"\n{Colors.BOLD}{Colors.CYAN}{get_i18n_message('success_count_label', 'Succès : {count}/{total}').format(count=success_count, total=total_count)}{Colors.RESET}")
    print(f"\n{Colors.YELLOW}{get_i18n_message('press_enter_quit', 'Appuyez sur ENTRÉE pour quitter...')}{Colors.RESET}")
    # Libérer les listeners pause (getch) pour que Entrée et Ctrl+C fonctionnent
    try:
        from injection_engine import signal_checkout_done
        signal_checkout_done()
        time.sleep(0.25)
    except Exception:
        pass
    input()

if __name__ == "__main__":
    main()
