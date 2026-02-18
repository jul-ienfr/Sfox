#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox v33 - Injection Engine (VERSION CORRIGÉE)
Moteur d'injection avec support PayTR Turquie
"""

import re
import sys
import os
import time
import random
import datetime
import json
import threading
import gc  # OPTIMISATION: Pour libérer la mémoire après les phases longues
import ctypes  # OPTIMISATION: Import au niveau module
import logging  # Production: structured logging
import tempfile  # OPTIMISATION: Import au niveau module
import urllib.request  # OPTIMISATION: Import au niveau module
import urllib.error  # OPTIMISATION: Import au niveau module
from pathlib import Path
from typing import Dict, Any, Optional, Set, List, Tuple
from urllib.parse import urlparse
from core.exceptions import (
    CheckoutError, SelectorNotFound, ElementNotVisible, CheckoutTimeoutError,
    IframeNotFoundError
)
from checkout.resilience import is_stale_error, SubmitGuard
from checkout.error_handler import ErrorHandler, ErrorAction, CheckoutErrorContext
from checkout.field_safety import (
    validate_before_injection, clear_field_before_injection,
    is_field_required, is_honeypot, is_element_clickable, try_close_overlay,
)
from checkout.session_utils import verify_price_before_payment, select_shipping_method
from checkout.advanced import (
    handle_address_autocomplete, is_autocomplete_field,
    detect_psp_iframe_layout, fill_psp_card_fields,
)
from checkout.platform_handlers import select_payment_method as _select_payment_method
from checkout.robustness import (
    retry_with_backoff, check_page_alive, check_antibot_challenge,
    wait_for_antibot_resolution, wait_for_element_stable,
)
from checkout.network import find_element_parallel
from checkout.robustness import check_recaptcha_v3_rejection
from checkout.country_rules import normalize_phone_for_country, detect_selected_country
from checkout.resilience_ext import dismiss_cookie_consent
from checkout.shadow_dom import find_in_shadow_dom, has_shadow_dom
from checkout.prefetch import start_prefetch, check_prefetch_results
from checkout.otp_handler import detect_otp_page, wait_for_otp_supervised, inject_otp_code
from checkout.payment_tokens import check_payment_token_validity, refresh_payment_session
import logging as _stdlib_logging
_engine_logger = _stdlib_logging.getLogger("injection_engine")

# #39 - Double-submit prevention : garde global pour le bouton paiement
_submit_guard = SubmitGuard(cooldown_seconds=30)

# #16 - Auto-healing selecteurs : log des substitutions selector_alt
# Clé = field_name, Valeur = {"primary": selector, "used": alt_sel, "count": N}
_selector_healing_log: Dict[str, Dict[str, Any]] = {}


def _log_suppressed(context: str, error: Exception, level: str = "debug") -> None:
    """Log une exception supprimée pour diagnostic sans casser le flux."""
    getattr(_engine_logger, level)("Suppressed in %s: %s: %s", context, type(error).__name__, error)


# OPTIMISATION: msvcrt conditionnel (Windows uniquement)
if sys.platform == "win32":
    import msvcrt

# === Configuration auto FFmpeg et Tesseract ===
# Cherche dans installers/ du projet, puis emplacements par défaut
_BASE = Path(__file__).resolve().parent.parent
_INSTALLERS = _BASE / "installers"
_DEBUG_LOG = _BASE / "debug.log"  # Fichier de debug pour diagnostics
_logger = logging.getLogger("injection_engine")

# FFmpeg pour pydub (recaptcha audio)
_ffmpeg_paths = [
    _INSTALLERS / "ffmpeg.exe",
    Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
    Path(r"C:\Program Files\ffmpeg\bin\ffmpeg.exe"),
]
for _fp in _ffmpeg_paths:
    if _fp.exists():
        os.environ["PATH"] = str(_fp.parent) + os.pathsep + os.environ.get("PATH", "")
        break

# Tesseract pour pytesseract (captcha image)
_tesseract_paths = [
    _INSTALLERS / "tesseract.exe",
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
]
for _tp in _tesseract_paths:
    if _tp.exists():
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = str(_tp)
        except ImportError:
            pass
        break

# Indicatifs et alpha3 : chargés depuis data/countries.json (via common)
_country_dial_cache: Optional[Dict[str, str]] = None
_alpha3_to_alpha2_cache: Optional[Dict[str, str]] = None

# ── Timeout Convention ──────────────────────────────────────────────
# All internal timeouts are in MILLISECONDS unless the variable name
# ends with _sec or _seconds (used for urllib/time.sleep which expect seconds).
# Playwright API always expects milliseconds.
# ────────────────────────────────────────────────────────────────────

# ========== TIMEOUTS PAR DÉFAUT (Phase 2.3 - Robustesse) ==========
# Valeurs par défaut en millisecondes pour les opérations Playwright
DEFAULT_TIMEOUT_MS = 30000  # Timeout standard (30 secondes)
QUICK_TIMEOUT_MS = 5000     # Timeout pour opérations rapides (5 secondes)
LONG_TIMEOUT_MS = 60000     # Timeout pour opérations longues (60 secondes)
ELEMENT_WAIT_MS = 2000      # Attente élément visible (2 secondes)
DROPDOWN_WAIT_MS = 1500     # Attente dropdown (1.5 secondes)
PHASE_READY_TIMEOUT_MS = 15000  # Attente phase prête (15 secondes)
CONFIRMATION_TIMEOUT_MS = 10000 # Attente confirmation (10 secondes)

# Cache des timeouts globaux depuis settings.json
_global_timeouts_cache: Optional[Dict[str, Any]] = None

def _get_global_timeout(key: str, default: Any) -> Any:
    """Récupère un timeout depuis le profil de vitesse actif dans settings.json (cache global)."""
    global _global_timeouts_cache
    if _global_timeouts_cache is None:
        try:
            from config_loader import get_settings
            settings = get_settings()
            active_profile = settings.get("active_speed_profile", "rapide")
            profiles = settings.get("speed_profiles", {})
            _global_timeouts_cache = profiles.get(active_profile, {}).get("timeouts", {})
        except Exception:
            _global_timeouts_cache = {}
    return _global_timeouts_cache.get(key, default)


# Cache pour le profil de vitesse complet
_speed_profile_cache: Optional[Dict[str, Any]] = None

def get_speed_profile(profile_name: str = None) -> Dict[str, Any]:
    """
    Récupère le profil de vitesse complet depuis settings.json.
    
    Args:
        profile_name: Nom du profil (rapide, moyen, lent, stealth). 
                      Si None, utilise le profil actif.
    
    Returns:
        Dictionnaire avec tous les paramètres du profil
    """
    global _speed_profile_cache
    
    try:
        from config_loader import get_settings
        settings = get_settings()
        
        if profile_name is None:
            profile_name = settings.get("default_speed_profile", "rapide")
        
        profiles = settings.get("speed_profiles", {})
        profile = profiles.get(profile_name, profiles.get("moyen", {}))
        
        return profile
    except Exception as e:
        _log_suppressed("get_speed_profile", e, "warning")
        return {}


def get_typing_config(profile_name: str = None, is_mobile: bool = False) -> Dict[str, Any]:
    """
    Récupère la configuration de frappe pour le profil donné.
    
    Args:
        profile_name: Nom du profil de vitesse
        is_mobile: Si True, utilise les valeurs mobile
        
    Returns:
        Configuration de frappe avec delay_min, delay_max, typo_rate, etc.
    """
    profile = get_speed_profile(profile_name)
    typing = profile.get("typing", {})
    
    suffix = "_mobile" if is_mobile else ""
    
    return {
        "delay_min_ms": typing.get(f"delay_min_ms{suffix}", typing.get("delay_min_ms", 45)),
        "delay_max_ms": typing.get(f"delay_max_ms{suffix}", typing.get("delay_max_ms", 120)),
        "wait_after_fill_min": typing.get(f"wait_after_fill_min{suffix}", typing.get("wait_after_fill_min", 0.25)),
        "wait_after_fill_max": typing.get(f"wait_after_fill_max{suffix}", typing.get("wait_after_fill_max", 0.5)),
        "typo_rate": typing.get(f"typo_rate{suffix}", typing.get("typo_rate", 0.02)),
        "hesitation_rate": typing.get("hesitation_rate", 0.0),
        "backspace_correction_rate": typing.get("backspace_correction_rate", 0.0),
        "pause_between_words": typing.get("pause_between_words", False),
        "word_pause_min_ms": typing.get("word_pause_min_ms", 0),
        "word_pause_max_ms": typing.get("word_pause_max_ms", 0),
    }


def get_click_config(profile_name: str = None) -> Dict[str, Any]:
    """
    Récupère la configuration de clic pour le profil donné.
    """
    profile = get_speed_profile(profile_name)
    click = profile.get("click", {})
    
    return {
        "scroll_wait_before": click.get("scroll_wait_before", 0.25),
        "delay_before_click_ms_min": click.get("delay_before_click_ms_min", 15),
        "delay_before_click_ms_max": click.get("delay_before_click_ms_max", 60),
        "delay_after_click_ms_min": click.get("delay_after_click_ms_min", 20),
        "delay_after_click_ms_max": click.get("delay_after_click_ms_max", 70),
        "mouse_drift_enabled": click.get("mouse_drift_enabled", False),
        "mouse_drift_px_max": click.get("mouse_drift_px_max", 0),
        "micro_movements_enabled": click.get("micro_movements_enabled", False),
    }


def get_anti_detection_config(profile_name: str = None) -> Dict[str, Any]:
    """
    Récupère la configuration anti-détection pour le profil donné.
    """
    profile = get_speed_profile(profile_name)
    anti_detection = profile.get("anti_detection", {})
    
    return {
        "random_viewport_resize": anti_detection.get("random_viewport_resize", False),
        "periodic_scroll": anti_detection.get("periodic_scroll", False),
        "periodic_scroll_interval_sec": anti_detection.get("periodic_scroll_interval_sec", 60),
        "idle_mouse_movements": anti_detection.get("idle_mouse_movements", False),
        "idle_movement_interval_sec": anti_detection.get("idle_movement_interval_sec", 30),
        "tab_visibility_simulation": anti_detection.get("tab_visibility_simulation", False),
        "cookie_jar_warming": anti_detection.get("cookie_jar_warming", False),
    }


def apply_human_hesitation(page, typing_config: Dict[str, Any], text: str) -> None:
    """
    Applique des hésitations humaines pendant la frappe si configuré.
    
    Args:
        page: Page Playwright
        typing_config: Configuration de frappe
        text: Texte à taper
    """
    hesitation_rate = typing_config.get("hesitation_rate", 0)
    if hesitation_rate <= 0:
        return
    
    # Random hesitation based on rate
    if random.random() < hesitation_rate:
        hesitation_ms = random.randint(200, 800)
        time.sleep(hesitation_ms / 1000)


def apply_mouse_drift(page, target_x: int, target_y: int, config: Dict[str, Any]) -> Tuple[int, int]:
    """
    Applique une dérive de souris naturelle vers la cible.
    
    Args:
        page: Page Playwright
        target_x, target_y: Coordonnées cibles
        config: Configuration de clic
        
    Returns:
        Nouvelles coordonnées avec dérive appliquée
    """
    if not config.get("mouse_drift_enabled", False):
        return target_x, target_y
    
    drift_max = config.get("mouse_drift_px_max", 5)
    drift_x = random.randint(-drift_max, drift_max)
    drift_y = random.randint(-drift_max, drift_max)
    
    return target_x + drift_x, target_y + drift_y


def simulate_reading_pause(engine_config: Dict[str, Any]) -> None:
    """
    Simule une pause de lecture humaine si configuré.
    """
    if not engine_config.get("random_reading_pauses", False):
        return
    
    pause_min = engine_config.get("reading_pause_min_sec", 0.5)
    pause_max = engine_config.get("reading_pause_max_sec", 2.0)
    
    if random.random() < 0.3:  # 30% chance de pause
        pause = random.uniform(pause_min, pause_max)
        time.sleep(pause)

def _get_country_dial_codes() -> Dict[str, str]:
    """Charge code pays -> indicatif depuis data/countries.json (cache partagé avec checkout)."""
    global _country_dial_cache, _alpha3_to_alpha2_cache
    if _country_dial_cache is not None:
        return _country_dial_cache
    from core import get_country_map_raw
    raw = get_country_map_raw()
    _country_dial_cache = {}
    _alpha3_to_alpha2_cache = {}
    for code, val in raw.items():
        if isinstance(val, dict):
            if val.get("dial"):
                _country_dial_cache[code.upper()] = str(val["dial"])
            if val.get("alpha3"):
                _alpha3_to_alpha2_cache[str(val["alpha3"]).upper()] = code.upper()
    return _country_dial_cache

def _get_alpha3_to_alpha2() -> Dict[str, str]:
    """Charge alpha3 -> alpha2 depuis data/countries.json (ISO 3166-1)."""
    _get_country_dial_codes()
    return _alpha3_to_alpha2_cache or {}

# Pause par touche P ou Espace (sans Entrée) — Windows : GetAsyncKeyState (plus fiable que msvcrt depuis .bat)
_pause_flag = False
_stop_flag = False  # S = arrêt complet du processus
_pause_listener_started = False
_pause_listener_lock = threading.Lock()
_user_interaction_listener_installed = False
_checkout_done = False  # Mis à True à la fin du checkout pour que les listeners libèrent l'entrée clavier

VK_P = 0x50
VK_R = 0x52
VK_S = 0x53
VK_SPACE = 0x20


class StopRequested(Exception):
    """Levée quand l'utilisateur appuie sur S pour tout arrêter."""
    pass


def _on_user_interaction(event_type: str) -> None:
    """Callback appelé par le JavaScript quand l'utilisateur interagit manuellement avec la page."""
    global _pause_flag
    if not _pause_flag:
        _pause_flag = True
        print(f"\n  [PAUSE AUTO] Interaction manuelle détectée ({event_type}). R pour reprendre.\n", flush=True)


_USER_INTERACTION_SCRIPT = """
(() => {
    if (window.__camoufoxInteractionListenerInstalled) return;
    window.__camoufoxInteractionListenerInstalled = true;
    
    let lastInteractionTime = 0;
    const DEBOUNCE_MS = 500;  // Éviter les notifications répétées
    
    const notify = (eventType) => {
        const now = Date.now();
        if (now - lastInteractionTime < DEBOUNCE_MS) return;
        lastInteractionTime = now;
        if (typeof window.__camoufoxUserInteraction === 'function') {
            window.__camoufoxUserInteraction(eventType);
        }
    };
    
    // Détecter les clics (capture phase pour intercepter avant les handlers)
    document.addEventListener('mousedown', (e) => {
        // Ignorer si c'est un clic programmatique (pas de isTrusted ou coordonnées à 0)
        if (e.isTrusted && (e.screenX !== 0 || e.screenY !== 0)) {
            notify('clic');
        }
    }, true);
    
    // Détecter le scroll
    let scrollTimeout;
    window.addEventListener('scroll', (e) => {
        if (e.isTrusted) {
            clearTimeout(scrollTimeout);
            scrollTimeout = setTimeout(() => notify('scroll'), 100);
        }
    }, true);
    
    // Détecter la frappe clavier
    document.addEventListener('keydown', (e) => {
        if (e.isTrusted) {
            notify('frappe clavier');
        }
    }, true);
})();
"""


def _install_user_interaction_listener(page: "Page") -> None:
    """Installe un listener JavaScript pour détecter les interactions manuelles (clic, scroll, frappe)."""
    global _user_interaction_listener_installed
    if _user_interaction_listener_installed:
        return
    try:
        # Exposer la fonction Python au JavaScript
        page.expose_function("__camoufoxUserInteraction", _on_user_interaction)
        
        # Réinjecter le script à chaque chargement de page (après navigation)
        def on_load():
            try:
                page.evaluate(_USER_INTERACTION_SCRIPT)
            except Exception:
                pass
        
        page.on("load", lambda: on_load())
        
        # Injecter immédiatement pour la page actuelle
        try:
            page.evaluate(_USER_INTERACTION_SCRIPT)
        except Exception:
            pass
        
        _user_interaction_listener_installed = True
    except Exception:
        pass  # Peut échouer si déjà exposé


def _pause_key_listener_thread() -> None:
    """Thread daemon : détecte P/Espace (pause), R (reprendre), S (stop) via GetAsyncKeyState quand la console a le focus."""
    global _pause_flag, _stop_flag, _checkout_done
    if sys.platform != "win32":
        return
    try:
        # OPTIMISATION: ctypes importé au niveau module
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
    except Exception:
        return
    last_p = False
    last_space = False
    last_r = False
    last_s = False
    while not _checkout_done:
        try:
            time.sleep(0.1)
            console_hwnd = kernel32.GetConsoleWindow()
            if not console_hwnd:
                continue
            fg = user32.GetForegroundWindow()
            if fg != console_hwnd:
                last_p = False
                last_space = False
                last_r = False
                last_s = False
                continue
            p_down = (user32.GetAsyncKeyState(VK_P) & 0x8000) != 0
            space_down = (user32.GetAsyncKeyState(VK_SPACE) & 0x8000) != 0
            r_down = (user32.GetAsyncKeyState(VK_R) & 0x8000) != 0
            s_down = (user32.GetAsyncKeyState(VK_S) & 0x8000) != 0
            # S pour tout arrêter
            if s_down and not last_s:
                _stop_flag = True
                _print_pause_status("stop")
            # P ou Espace pour mettre en pause
            elif not _pause_flag and ((p_down and not last_p) or (space_down and not last_space)):
                _pause_flag = True
                _print_pause_status("pause")
            # R pour reprendre
            elif _pause_flag and (r_down and not last_r):
                _pause_flag = False
                _print_pause_status("resume")
            last_p = p_down
            last_space = space_down
            last_r = r_down
            last_s = s_down
        except Exception:
            pass  # garder le thread actif


def signal_checkout_done() -> None:
    """À appeler à la fin du checkout pour que les listeners libèrent l'entrée (Entrée / Ctrl+C)."""
    global _checkout_done
    _checkout_done = True


def _pause_getch_listener_thread() -> None:
    """Thread daemon (Windows) : p/Espace = pause, r = reprendre, s = stop, sans Entrée (msvcrt.getch)."""
    global _pause_flag, _stop_flag, _checkout_done
    # OPTIMISATION: msvcrt importé conditionnellement au niveau module
    if sys.platform != "win32":
        return
    while not _checkout_done:
        try:
            # Utiliser kbhit() pour ne pas bloquer indéfiniment et pouvoir vérifier _checkout_done
            if msvcrt.kbhit():
                c = msvcrt.getch()
                # S pour tout arrêter
                if c in (b"s", b"S"):
                    _stop_flag = True
                    _print_pause_status("stop")
                # P ou Espace pour mettre en pause
                elif c in (b"p", b"P", b" ") and not _pause_flag:
                    _pause_flag = True
                    _print_pause_status("pause")
                # R pour reprendre
                elif c in (b"r", b"R") and _pause_flag:
                    _pause_flag = False
                    _print_pause_status("resume")
            else:
                time.sleep(0.1)
        except (EOFError, KeyboardInterrupt):
            break
        except Exception:
            time.sleep(0.1)


def _pause_input_listener_thread() -> None:
    """Thread daemon : p + Entrée = pause, r + Entrée = reprendre, s + Entrée = stop (fallback si getch indisponible)."""
    global _pause_flag, _stop_flag
    while True:
        try:
            line = input().strip().lower()
            # S pour tout arrêter
            if line in ("s", "stop"):
                _stop_flag = True
                _print_pause_status("stop")
            # P pour mettre en pause
            elif line in ("p", "pause", " ") and not _pause_flag:
                _pause_flag = True
                _print_pause_status("pause")
            # R pour reprendre
            elif line in ("r", "resume") and _pause_flag:
                _pause_flag = False
                _print_pause_status("resume")
        except (EOFError, KeyboardInterrupt):
            break
        except Exception:
            pass


def _print_pause_help(use_enter: bool = False) -> None:
    """Affiche un rappel graphique des touches pause / reprendre / arrêt."""
    try:
        from checkout_runner import Colors
    except ImportError:
        Colors = type("Colors", (), {"CYAN": "", "YELLOW": "", "GREEN": "", "RED": "", "BOLD": "", "RESET": "", "WHITE": ""})()
    c = Colors
    sep = f"  {c.CYAN}{c.BOLD}{'═' * 44}{c.RESET}"
    print()
    print(sep)
    print(f"  {c.CYAN}{c.BOLD}  ⏸  Pause pendant la commande{c.RESET}")
    print(sep)
    print(f"  {c.WHITE}  Console :{c.RESET}")
    if use_enter:
        print(f"    {c.YELLOW}[P]{c.RESET} + Entrée  →  pause")
        print(f"    {c.GREEN}[R]{c.RESET} + Entrée  →  reprendre")
        print(f"    {c.RED}[S]{c.RESET} + Entrée  →  tout arrêter")
    else:
        print(f"    {c.YELLOW}[P]{c.RESET} ou {c.YELLOW}[Espace]{c.RESET}  →  pause")
        print(f"    {c.GREEN}[R]{c.RESET}  →  reprendre")
        print(f"    {c.RED}[S]{c.RESET}  →  tout arrêter")
    print(f"  {c.WHITE}  Navigateur :{c.RESET} clic, scroll ou frappe  →  pause automatique")
    print(sep)
    print(flush=True)


def _print_pause_status(status: str) -> None:
    """Affiche un message coloré selon l'état (pause / resume / stop)."""
    try:
        from checkout_runner import Colors
    except ImportError:
        Colors = type("C", (), {"YELLOW": "", "GREEN": "", "RED": "", "RESET": ""})()
    c = Colors
    if status == "pause":
        print(f"\n  {c.YELLOW}▶ [PAUSE] Pause activée. Appuyez sur R pour reprendre, S pour tout arrêter.{c.RESET}\n", flush=True)
    elif status == "resume":
        print(f"\n  {c.GREEN}▶ [REPRISE] Pause désactivée.{c.RESET}\n", flush=True)
    elif status == "stop":
        print(f"\n  {c.RED}▶ [STOP] Arrêt demandé (touche S).{c.RESET}\n", flush=True)


def _start_pause_key_listener_if_needed(merged_config: Dict[str, Any]) -> None:
    """Démarre P/Espace (GetAsyncKeyState) + getch (p/r sans Entrée) ou input() en secours."""
    global _pause_listener_started
    if not merged_config.get("engine_settings", {}).get("pause_on_key", False):
        return
    with _pause_listener_lock:
        if _pause_listener_started:
            return
        _pause_listener_started = True
        if sys.platform == "win32":
            t1 = threading.Thread(target=_pause_key_listener_thread, daemon=True)
            t1.start()
            # OPTIMISATION: msvcrt importé conditionnellement au niveau module (Windows)
            t2 = threading.Thread(target=_pause_getch_listener_thread, daemon=True)
            t2.start()
            _print_pause_help(use_enter=False)
        else:
            t2 = threading.Thread(target=_pause_input_listener_thread, daemon=True)
            t2.start()
            _print_pause_help(use_enter=True)


def _check_pause(merged_config: Dict[str, Any], logger: "Logger") -> None:
    """Bloque tant que l'utilisateur a mis en pause (R pour reprendre). Lève StopRequested si S (stop)."""
    global _pause_flag, _stop_flag
    if not merged_config.get("engine_settings", {}).get("pause_on_key", False):
        return
    if _stop_flag:
        raise StopRequested()
    if not _pause_flag:
        return
    # Afficher le message une seule fois
    logger.write("..", "En pause. Appuyez sur R pour reprendre, S pour tout arrêter.", "YELLOW")
    last_r = False
    while _pause_flag:
        if _stop_flag:
            raise StopRequested()
        # Sur Windows : détecter R dans le thread principal pour reprendre (plus fiable)
        if sys.platform == "win32":
            try:
                # OPTIMISATION: ctypes importé au niveau module
                u = ctypes.windll.user32
                r_down = (u.GetAsyncKeyState(VK_R) & 0x8000) != 0
                s_down = (u.GetAsyncKeyState(VK_S) & 0x8000) != 0
                if s_down:
                    _stop_flag = True
                    raise StopRequested()
                if r_down and not last_r:
                    _pause_flag = False
                    print("\n  [REPRISE] Pause désactivée.\n", flush=True)
                    break
                last_r = r_down
            except StopRequested:
                raise
            except Exception:
                pass
        time.sleep(0.3)

try:
    from playwright.sync_api import Page, Locator
except ImportError:
    print("[KO] Erreur : Playwright manquant")
    exit(1)

# Nettoyage des imports doublons
from checkout_runner import Colors, Logger, resolve_template, clean_digits, AppConfig, load_json
from human_typing import get_typo_char
from checkout_phases import (
    get_phases_order,
    get_phase_steps,
    get_cart_phase_info,
    get_phases_to_skip,
    should_skip_cart_phase,
    get_checkout_method_for_phase,
    get_shipping_method_for_phase,
    get_payment_method_for_phase,
    is_payment_click_only,
)

# ========== ATTENTE CONDITIONNELLE ==========
def _get_timeout(merged_config: Dict[str, Any], key: str, default: int) -> int:
    """Récupère un timeout depuis le profil de vitesse ou utilise la valeur par défaut."""
    if not merged_config:
        return default
    timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    return timeouts.get(key, default)


def _wait_for_selector_before(page: Page, s_data: Dict[str, Any], timeout_sec: float = 10, merged_config: Dict[str, Any] = None) -> bool:
    """Attend qu'un des sélecteurs de wait_for_selector_before soit attaché.
    Cherche dans la page principale ET dans les iframes (PayPal hosted fields, etc.).
    Retourne True si trouvé."""
    wait_for_before = s_data.get("wait_for_selector_before")
    if not wait_for_before:
        return True
    # Normaliser en liste
    selectors = wait_for_before if isinstance(wait_for_before, (list, tuple)) else [wait_for_before]

    # OPTIMISATION: Vérifier tous les sélecteurs en un seul appel JS (page principale)
    found_selector = get_first_existing_selector(page, selectors)
    if found_selector:
        return True

    # Vérifier immédiatement dans les iframes (PayPal hosted fields, etc.)
    for frame in page.frames[1:]:
        for sel in selectors:
            try:
                if frame.locator(sel).count() > 0:
                    _logger.debug(f"_wait_for_selector_before: FOUND '{sel}' in iframe '{(frame.name or '?')[:50]}'")
                    return True
            except Exception as e:
                _logger.debug(f"_wait_for_selector_before: iframe selector check échoué: {e}")

    # Calcul du timeout
    wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)
    explicit_timeout_sec = s_data.get("wait_for_selector_timeout")
    timeout_ms = int(float(explicit_timeout_sec if explicit_timeout_sec is not None else wait_attached_ms / 1000) * 1000)
    max_per_selector = timeout_ms if explicit_timeout_sec is not None else min(timeout_ms, wait_attached_ms)

    # Polling : chercher dans la page principale ET les iframes
    poll_interval = 0.5
    deadline = time.time() + max_per_selector / 1000
    while time.time() < deadline:
        # Page principale
        found = get_first_existing_selector(page, selectors)
        if found:
            return True
        # Iframes (PayPal hosted fields, Stripe, etc.)
        for frame in page.frames[1:]:
            for sel in selectors:
                try:
                    if frame.locator(sel).count() > 0:
                        _logger.debug(f"_wait_for_selector_before: FOUND '{sel}' in iframe '{(frame.name or '?')[:50]}'")
                        return True
                except Exception as e:
                    _logger.debug(f"_wait_for_selector_before: iframe selector check échoué: {e}")
        time.sleep(poll_interval)
    return False


def _wait_after_selector(page: Page, s_data: Dict[str, Any], key: str = "wait_for_selector_after", fallback_sec: float = 0.2, merged_config: Dict[str, Any] = None) -> None:
    """Après une action : attendre qu'un sélecteur soit visible si configuré, sinon court délai de stabilité."""
    wait_after_sel = s_data.get(key)
    if wait_after_sel:
        # Normaliser en liste
        selectors = wait_after_sel if isinstance(wait_after_sel, (list, tuple)) else [wait_after_sel]
        
        # OPTIMISATION: Vérifier tous les sélecteurs en un seul appel JS
        found_selector = get_first_existing_selector(page, selectors)
        if found_selector:
            return  # Élément existe, pas besoin d'attendre
        
        wait_visible_ms = _get_timeout(merged_config, "wait_visible_ms", 600)
        timeout_ms = int(float(s_data.get("wait_for_selector_after_timeout", wait_visible_ms / 1000)) * 1000)
        max_per_selector = min(timeout_ms, wait_visible_ms)
        for sel in selectors:
            try:
                page.wait_for_selector(sel, state="visible", timeout=max_per_selector)
                return
            except CheckoutTimeoutError:
                pass
    if fallback_sec > 0:
        time.sleep(fallback_sec)


def _effective_selectors(s_data: Dict[str, Any], merged_config: Dict[str, Any]) -> tuple:
    """Retourne (selector, selector_alt) en tenant compte du mode mobile (section 39 : selector_mobile, selector_alt_mobile)."""
    is_mobile = merged_config.get("_is_mobile", False)
    if is_mobile and (s_data.get("selector_mobile") or s_data.get("selector_alt_mobile")):
        sel = s_data.get("selector_mobile") or s_data.get("selector", "")
        alt = s_data.get("selector_alt_mobile") or s_data.get("selector_alt", [])
    else:
        sel = s_data.get("selector", "")
        alt = s_data.get("selector_alt", [])
    if isinstance(alt, str):
        alt = [alt]
    return (sel, alt)


def _is_challenge_page(page: Page, challenge_config: Dict[str, Any]) -> bool:
    """Détecte si la page affiche un challenge (Cloudflare, CAPTCHA, etc.)."""
    if not challenge_config or not challenge_config.get("enabled", True):
        return False
    trigger_selectors = challenge_config.get("trigger_selectors", [])
    if isinstance(trigger_selectors, str):
        trigger_selectors = [trigger_selectors]
    for sel in trigger_selectors:
        try:
            # OPTIMISATION: Vérification rapide avec evaluate au lieu de is_visible
            is_visible = page.evaluate(f"""(selector) => {{
                const el = document.querySelector(selector);
                if (!el) return false;
                const rect = el.getBoundingClientRect();
                return rect.width > 0 && rect.height > 0 && el.offsetParent !== null;
            }}""", sel)
            if is_visible:
                return True
        except Exception:
            continue
    trigger_text = challenge_config.get("trigger_text", [])
    if isinstance(trigger_text, str):
        trigger_text = [trigger_text]
    try:
        body_text = (page.locator("body").inner_text(timeout=_get_global_timeout("body_inner_text_ms", 2000)) or "").lower()
        title = (page.title() or "").lower()
        for snippet in trigger_text:
            if snippet.lower() in body_text or snippet.lower() in title:
                return True
    except Exception:
        pass
    return False


def _try_solve_flaresolverr(page: Page, logger: Logger, challenge_config: Dict[str, Any]) -> bool:
    """
    Tente de contourner Cloudflare "Checking your browser" via FlareSolverr (open-source).
    FlareSolverr lance un navigateur, résout le challenge, renvoie les cookies ; on les injecte puis recharge.
    Nécessite FlareSolverr en cours d'exécution (Docker ou binaire). 100% gratuit.
    """
    # OPTIMISATION: urllib.request et urllib.error importés au niveau module
    base_url = (challenge_config.get("flaresolverr_url") or "").strip() or "http://localhost:8191/v1"
    url_to_solve = page.url
    try:
        payload = json.dumps({
            "cmd": "request.get",
            "url": url_to_solve,
            "maxTimeout": 60000,
        }).encode("utf-8")
        req = urllib.request.Request(
            base_url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=_get_global_timeout("http_request_timeout_sec", 65)) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("status") != "ok":
            logger.write("WARN", f"FlareSolverr : {data.get('message', data)}", "YELLOW")
            return False
        solution = data.get("solution") or {}
        cookies_raw = solution.get("cookies") or []
        if not cookies_raw:
            logger.write("WARN", "FlareSolverr : aucun cookie retourné", "YELLOW")
            return False
        logger.write("CHALLENGE", "FlareSolverr a résolu Cloudflare, injection des cookies...", "CYAN")
        cookies_playwright = []
        for c in cookies_raw:
            cp = {
                "name": c.get("name"),
                "value": c.get("value"),
                "domain": c.get("domain", "").lstrip(".") or urlparse(url_to_solve).netloc,
                "path": c.get("path", "/"),
            }
            if c.get("expires") is not None and c.get("expires") != -1:
                cp["expires"] = int(c.get("expires"))
            if "httpOnly" in c:
                cp["httpOnly"] = bool(c["httpOnly"])
            if "secure" in c:
                cp["secure"] = bool(c["secure"])
            if cp.get("name") and cp.get("value") is not None:
                cookies_playwright.append(cp)
        if not cookies_playwright:
            return False
        page.context.add_cookies(cookies_playwright)
        page.reload(timeout=_get_global_timeout("page_reload_timeout_ms", 60000))
        page.wait_for_load_state("domcontentloaded", timeout=_get_global_timeout("domcontentloaded_timeout_ms", 5000))
        logger.write("OK", "Cookies FlareSolverr injectés, page rechargée.", "GREEN")
        time.sleep(1.0)
        return True
    except urllib.error.URLError as e:
        logger.write("WARN", f"FlareSolverr indisponible (lancez-le sur {base_url}) : {e}", "YELLOW")
        return False
    except Exception as e:
        logger.write("WARN", f"FlareSolverr : {e}", "YELLOW")
        return False


def _try_solve_recaptcha_audio(page: Page, logger: Logger, challenge_config: Dict[str, Any]) -> bool:
    """
    Tente de résoudre reCAPTCHA v2 via l'option Audio (méthode Buster) : STT gratuit (Google SpeechRecognition).
    Gratuit, open-source. Nécessite SpeechRecognition + pydub (pip install SpeechRecognition pydub).
    """
    try:
        import speech_recognition as sr
    except ImportError:
        logger.write("CHALLENGE", "recaptcha_audio : installez 'pip install SpeechRecognition pydub' (optionnel).", "YELLOW")
        return False
    try:
        ch_frame = page.frame_locator('iframe[title*="recaptcha challenge"], iframe[src*="recaptcha/api2/bframe"]')
        ch_frame.locator("button#recaptcha-audio-button").wait_for(state="visible", timeout=_get_global_timeout("recaptcha_button_wait_ms", 5000))
    except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
        return False
    logger.write("CHALLENGE", "reCAPTCHA Audio (gratuit) : clic sur défi audio...", "CYAN")
    try:
        ch_frame.locator("button#recaptcha-audio-button").click()
    except (SelectorNotFound, ElementNotVisible):
        return False
    time.sleep(1.5)
    try:
        audio_src = ch_frame.locator("#audio-source").get_attribute("src")
    except (SelectorNotFound, ElementNotVisible):
        return False
    if not audio_src:
        return False
    # OPTIMISATION: tempfile et urllib.request importés au niveau module
    req = urllib.request.Request(audio_src, headers={"User-Agent": page.evaluate("() => navigator.userAgent") or "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=_get_global_timeout("http_request_short_timeout_sec", 15)) as resp:
        audio_data = resp.read()
    ext = "mp3" if (len(audio_data) >= 3 and audio_data[:3] == b"ID3") or (audio_src or "").lower().endswith(".mp3") else "wav"
    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as f:
        f.write(audio_data)
        tmp_path = f.name
    try:
        try:
            from pydub import AudioSegment
            wav_path = tmp_path + ".wav"
            AudioSegment.from_mp3(tmp_path).export(wav_path, format="wav")
            Path(tmp_path).unlink(missing_ok=True)
            audio_path = wav_path
        except Exception:
            audio_path = tmp_path
        recognizer = sr.Recognizer()
        with sr.AudioFile(audio_path) as source:
            audio = recognizer.record(source)
        text = recognizer.recognize_google(audio, language="en-US")
        Path(audio_path).unlink(missing_ok=True)
        Path(tmp_path).unlink(missing_ok=True)
    except Exception as e:
        Path(tmp_path).unlink(missing_ok=True)
        logger.write("WARN", f"reCAPTCHA Audio STT : {e}", "YELLOW")
        return False
    if not text or not text.strip():
        return False
    logger.write("CHALLENGE", "reCAPTCHA Audio : texte reconnu, soumission...", "CYAN")
    try:
        ch_frame.locator("#audio-response").fill(text.strip())
        ch_frame.locator("#recaptcha-verify-button").click()
    except Exception as e:
        logger.write("WARN", f"reCAPTCHA Audio submit : {e}", "YELLOW")
        return False
    time.sleep(2.0)
    return True


def _try_solve_captcha_tesseract(page: Page, logger: Logger, challenge_config: Dict[str, Any]) -> bool:
    """
    Tente de résoudre un captcha image (texte déformé) via Tesseract OCR. Gratuit, open-source.
    Nécessite pytesseract + Tesseract OCR installé sur le système.
    """
    try:
        import pytesseract
        from PIL import Image
        import io
    except ImportError:
        logger.write("CHALLENGE", "tesseract : installez 'pip install pytesseract Pillow' et Tesseract OCR.", "YELLOW")
        return False
    img_selector = challenge_config.get("tesseract_image_selector") or "img[src*='captcha'], img[id*='captcha'], .captcha img, #captcha-image"
    try:
        # OPTIMISATION: Vérification rapide avec evaluate
        is_visible = page.evaluate(f"""(selector) => {{
            const el = document.querySelector(selector);
            if (!el) return false;
            const rect = el.getBoundingClientRect();
            return rect.width > 0 && rect.height > 0;
        }}""", img_selector)
        if not is_visible:
            return False
    except Exception:
        return False
    logger.write("CHALLENGE", "Captcha image (Tesseract OCR) : extraction et reconnaissance...", "CYAN")
    try:
        screenshot = page.locator(img_selector).first.screenshot()
        if not screenshot:
            return False
        img = Image.open(io.BytesIO(screenshot))
        text = pytesseract.image_to_string(img).strip().replace(" ", "").replace("\n", "")[:20]
        if not text:
            return False
    except Exception as e:
        logger.write("WARN", f"Tesseract OCR : {e}", "YELLOW")
        return False
    input_selector = challenge_config.get("tesseract_input_selector") or "input[name*='captcha'], input[id*='captcha'], #captcha-input, .captcha input[type='text']"
    try:
        if page.locator(input_selector).count() == 0:
            return False
        page.locator(input_selector).first.fill(text)
        logger.write("OK", f"Tesseract : texte injecté ({text[:8]}...)", "GREEN")
        time.sleep(0.5)
        return True
    except Exception as e:
        logger.write("WARN", f"Tesseract submit : {e}", "YELLOW")
        return False


def _try_solve_turnstile_2captcha(page: Page, logger: Logger, challenge_config: Dict[str, Any]) -> bool:
    """
    Tente de résoudre un Cloudflare Turnstile via 2captcha (librairie optionnelle).
    Retourne True si un token a été injecté avec succès, False sinon.
    """
    # OPTIMISATION: os déjà importé au niveau module
    api_key = challenge_config.get("api_key") or os.environ.get("CAPTCHA_API_KEY", "").strip()
    if not api_key:
        return False
    try:
        from twocaptcha import TwoCaptcha
    except ImportError:
        logger.write("CHALLENGE", "Résolution auto : installez 'pip install 2captcha-python' et définissez CAPTCHA_API_KEY.", "YELLOW")
        return False
    try:
        sitekey = page.evaluate("""() => {
            const el = document.querySelector('[data-sitekey]');
            if (el) return el.getAttribute('data-sitekey');
            const iframe = document.querySelector('iframe[src*="challenges.cloudflare.com"]');
            if (iframe && iframe.src) {
                const m = iframe.src.match(/sitekey=([^&]+)/);
                if (m) return m[1];
            }
            return null;
        }""")
        if not sitekey:
            return False
        logger.write("CHALLENGE", "Résolution automatique (2captcha) Turnstile en cours...", "YELLOW")
        solver = TwoCaptcha(api_key)
        result = solver.turnstile(
            sitekey=sitekey,
            url=page.url,
            useragent=page.evaluate("() => navigator.userAgent") or ""
        )
        if isinstance(result, dict):
            token = result.get("code") or result.get("token") or ""
        else:
            token = getattr(result, "code", None) or getattr(result, "token", None) or str(result) if result else ""
        if not token:
            return False
        injected = page.evaluate("""(token) => {
            const input = document.querySelector('input[name="cf-turnstile-response"]');
            if (!input) return false;
            input.value = token;
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
            const form = input.closest('form');
            if (form) form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
            return true;
        }""", token)
        if injected:
            logger.write("OK", "Token Turnstile injecté (2captcha), attente redirection...", "GREEN")
            time.sleep(2.0)
            return True
        return False
    except Exception as e:
        logger.write("WARN", f"2captcha / Turnstile : {e}", "YELLOW")
        return False


def _try_solve_addon_captcha(page: Page, logger: Logger, challenge_config: Dict[str, Any]) -> bool:
    """
    Tente de résoudre un reCAPTCHA v2 via addon-captcha (get_solver).
    Retourne True si un token a été injecté avec succès.
    """
    try:
        import importlib.util
        addon_init = _BASE / "addons" / "addon-captcha" / "__init__.py"
        if not addon_init.exists():
            return False
        spec = importlib.util.spec_from_file_location("addon_captcha", addon_init)
        if not spec or not spec.loader:
            return False
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        solver_fn = mod.get_solver()
        if not solver_fn:
            return False
        logger.write("CHALLENGE", "Résolution reCAPTCHA (addon-captcha / 2Captcha) en cours...", "YELLOW")
        ok = solver_fn(challenge_config, page)
        if ok:
            logger.write("OK", "Token reCAPTCHA injecté (addon-captcha), attente redirection...", "GREEN")
            time.sleep(2.0)
        return bool(ok)
    except Exception as e:
        logger.write("WARN", f"addon_captcha : {e}", "YELLOW")
        return False


def _handle_challenge(page: Page, logger: Logger, challenge_config: Dict[str, Any], config: Dict[str, Any]) -> bool:
    """
    Si un challenge est détecté, applique la chaîne de solvers (flaresolverr, 2captcha, etc.) puis action (pause_manual / wait_resolve).
    Retourne True pour continuer, False pour abandonner.
    """
    solvers = challenge_config.get("solvers") or challenge_config.get("solver")
    if isinstance(solvers, str):
        solvers = [solvers] if solvers and solvers != "manual" else []
    for solver in solvers:
        solver = (solver or "").strip().lower()
        if not solver or solver == "manual":
            continue
        if solver == "flaresolverr":
            if _try_solve_flaresolverr(page, logger, challenge_config):
                if not _is_challenge_page(page, challenge_config):
                    return True
            logger.write("CHALLENGE", "FlareSolverr n'a pas résolu, tentative suivante...", "YELLOW")
        elif solver == "recaptcha_audio":
            if _try_solve_recaptcha_audio(page, logger, challenge_config):
                if not _is_challenge_page(page, challenge_config):
                    return True
            logger.write("CHALLENGE", "reCAPTCHA Audio n'a pas résolu, tentative suivante...", "YELLOW")
        elif solver == "tesseract":
            if _try_solve_captcha_tesseract(page, logger, challenge_config):
                if not _is_challenge_page(page, challenge_config):
                    return True
            logger.write("CHALLENGE", "Tesseract n'a pas résolu, tentative suivante...", "YELLOW")
        elif solver == "2captcha":
            if _try_solve_turnstile_2captcha(page, logger, challenge_config):
                if not _is_challenge_page(page, challenge_config):
                    return True
            logger.write("CHALLENGE", "2captcha n'a pas résolu, tentative suivante...", "YELLOW")
        elif solver == "addon_captcha":
            if _try_solve_addon_captcha(page, logger, challenge_config):
                if not _is_challenge_page(page, challenge_config):
                    return True
            logger.write("CHALLENGE", "addon_captcha n'a pas résolu, tentative suivante...", "YELLOW")
    if solvers:
        logger.write("CHALLENGE", "Aucun solver auto n'a réussi, passage en manuel.", "YELLOW")

    action = challenge_config.get("action", "pause_manual")
    if action == "pause_manual":
        logger.write("CHALLENGE", "Challenge détecté (Cloudflare / CAPTCHA). Résolvez-le dans le navigateur, puis appuyez sur ENTRÉE ici pour continuer.", "YELLOW")
        try:
            input("\n  >> Challenge résolu ? Appuyez sur ENTRÉE pour reprendre... ")
        except (EOFError, KeyboardInterrupt):
            return False
        return True
    if action == "wait_resolve":
        timeout_sec = int(challenge_config.get("wait_resolve_timeout_seconds", 120))
        interval_sec = float(challenge_config.get("check_interval_seconds", 3))
        logger.write("CHALLENGE", f"Challenge détecté. Attente résolution (max {timeout_sec}s, vérif toutes les {interval_sec}s)...", "YELLOW")
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            time.sleep(interval_sec)
            if not _is_challenge_page(page, challenge_config):
                logger.write("OK", "Challenge résolu, reprise.", "GREEN")
                return True
        logger.write("WARN", "Timeout attente résolution du challenge.", "YELLOW")
        return True
    return True


def _check_and_handle_challenge(page: Page, logger: Logger, config: Dict[str, Any]) -> bool:
    """Vérifie si la page est un challenge ; si oui, applique l'action. Retourne False pour arrêter le flux."""
    challenge_config = config.get("execution_settings", {}).get("challenge_detection", {})
    if not challenge_config.get("enabled", False):
        return True
    if not _is_challenge_page(page, challenge_config):
        return True
    return _handle_challenge(page, logger, challenge_config, config)


# ========== DOM UTILS ==========

def element_exists_fast(page: Page, selector: str) -> bool:
    """
    Vérifie INSTANTANÉMENT si un élément existe dans le DOM (sans timeout).
    Utilise evaluate() pour une vérification JavaScript directe.
    USAGE: Vérification rapide avant d'utiliser des méthodes plus lentes.
    """
    try:
        return page.evaluate(f"!!document.querySelector({repr(selector)})")
    except Exception:
        return False

def elements_exist_fast_batch(page: Page, selectors: list) -> dict:
    """
    OPTIMISATION: Vérifie l'existence de plusieurs sélecteurs en un seul appel JavaScript.
    Beaucoup plus rapide que plusieurs appels séparés à element_exists_fast.
    
    Args:
        page: Page Playwright
        selectors: Liste de sélecteurs CSS à vérifier
        
    Returns:
        dict: {selector: bool} indiquant si chaque sélecteur existe
    """
    if not selectors:
        return {}
    try:
        # Vérifier tous les sélecteurs en un seul appel JS
        js_code = """(selectors) => {
            const results = {};
            for (const sel of selectors) {
                try {
                    results[sel] = !!document.querySelector(sel);
                } catch (e) {
                    results[sel] = false;
                }
            }
            return results;
        }"""
        return page.evaluate(js_code, selectors)
    except Exception:
        # Fallback : retourner tout à false
        return {sel: False for sel in selectors}

def get_first_existing_selector(page: Page, selectors: list) -> str:
    """
    OPTIMISATION: Trouve le premier sélecteur existant parmi une liste en un seul appel JS.
    
    Args:
        page: Page Playwright
        selectors: Liste de sélecteurs CSS à vérifier
        
    Returns:
        str: Le premier sélecteur trouvé, ou chaîne vide si aucun
    """
    if not selectors:
        return ""
    try:
        js_code = """(selectors) => {
            for (const sel of selectors) {
                try {
                    if (document.querySelector(sel)) return sel;
                } catch (e) {}
            }
            return "";
        }"""
        return page.evaluate(js_code, selectors)
    except Exception:
        return ""

def wait_for_element_ready(page: Page, selector: str, timeout_ms: int = 2000, state: str = "visible") -> bool:
    """
    Attend qu'un élément soit dans l'état spécifié (visible, attached, enabled).
    Retourne True si l'élément est prêt, False si timeout.
    
    États disponibles:
    - "attached": élément présent dans le DOM
    - "visible": élément rendu à l'écran (recommandé pour interaction humaine)
    - "hidden": élément caché ou absent
    
    USAGE: Attendre qu'un élément soit interactif avant de cliquer/remplir.
    """
    try:
        page.locator(selector).wait_for(state=state, timeout=timeout_ms)
        return True
    except Exception:
        return False

def check_element_actionable(page: Page, locator, timeout_ms: int = 1000) -> dict:
    """
    Vérifie si un élément est prêt pour une interaction (comme un humain qui observe avant d'agir).
    Retourne un dict avec les états de l'élément.
    
    USAGE: Diagnostic avant interaction pour éviter les erreurs.
    """
    result = {
        "exists": False,
        "visible": False,
        "enabled": False,
        "editable": False,
        "error": None
    }
    try:
        # Vérifier existence via count (instantané)
        result["exists"] = locator.count() > 0
        if not result["exists"]:
            return result
        
        # Vérifier visibilité (avec court timeout)
        try:
            result["visible"] = locator.is_visible()
        except Exception:
            result["visible"] = False
        
        # Vérifier état enabled
        try:
            result["enabled"] = locator.is_enabled()
        except Exception:
            result["enabled"] = False
        
        # Vérifier état editable (pour inputs)
        try:
            result["editable"] = locator.is_editable()
        except Exception:
            result["editable"] = False
            
    except Exception as e:
        result["error"] = str(e)
    
    return result

def smart_reload_if_needed(page: Page, critical_selectors: list, logger, max_reloads: int = 1) -> bool:
    """
    Recharge la page intelligemment si des éléments critiques sont absents.
    
    COMPORTEMENT HUMAIN: Un humain qui ne voit pas un formulaire attendu
    actualise la page (F5) pour réessayer.
    
    Args:
        page: Page Playwright
        critical_selectors: Liste de sélecteurs CSS d'éléments qui DOIVENT être présents
        logger: Logger pour les messages
        max_reloads: Nombre max de rechargements (défaut: 1)
    
    Returns:
        True si au moins un élément critique est trouvé, False sinon
    """
    for reload_attempt in range(max_reloads + 1):
        # OPTIMISATION: Vérifier tous les sélecteurs en un seul appel JS
        existence_results = elements_exist_fast_batch(page, critical_selectors)
        if any(existence_results.values()):
            return True
        
        # Aucun élément trouvé
        if reload_attempt < max_reloads:
            logger.write("..", f"Éléments critiques absents, actualisation de la page...", "YELLOW")
            try:
                # Reload avec domcontentloaded (plus rapide, comportement humain F5)
                page.reload(wait_until="domcontentloaded")
                # Petit délai humain pour laisser la page se stabiliser
                time.sleep(random.uniform(0.5, 1.0))
            except Exception as e:
                logger.write("WARN", f"Échec rechargement : {e}", "YELLOW")
                return False
        else:
            logger.write("WARN", "Éléments critiques toujours absents après rechargement", "YELLOW")
            return False
    
    return False

def find_element(page: Page, selector: str, nth: Optional[int] = None, merged_config: Dict[str, Any] = None, search_iframes: bool = True) -> Optional[Locator]:
    """Cherche un element dans la page principale ET dans toutes les iframes. nth=index 0-based si plusieurs correspondances (ex. Ko-fi mobile).
    Les timeouts sont configurables via merged_config (profil de vitesse).
    OPTIMISÉ: search_iframes=False pour éviter la recherche dans les iframes quand non nécessaire."""
    # Timeouts configurables depuis le profil de vitesse
    timeouts = {}
    if merged_config:
        timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    element_timeout = timeouts.get("find_element_timeout_ms", 1500)
    iframe_timeout = timeouts.get("find_element_iframe_timeout_ms", 800)

    # #11 - Adaptive timeouts : utiliser le timeout adapte si disponible
    _adaptive = (merged_config or {}).get("_adaptive_timeouts")
    if _adaptive:
        element_timeout = _adaptive.get_timeout()

    # #19 - Frame cache : essayer l'iframe memorisee d'abord
    _frame_cache = (merged_config or {}).get("_frame_cache")
    if _frame_cache and search_iframes:
        _hint = _frame_cache.get_frame_hint(selector)
        if _hint is not None:
            try:
                _frames = page.frames
                if _hint < len(_frames):
                    _cached_frame = _frames[_hint]
                    _cached_loc = _cached_frame.locator(selector)
                    if _cached_loc.count() > 0:
                        for _ci in range(_cached_loc.count()):
                            try:
                                if _cached_loc.nth(_ci).is_visible():
                                    return _cached_loc.nth(_ci)
                            except Exception:
                                continue
            except Exception:
                _frame_cache.invalidate(selector)

    _find_start = time.time()
    try:
        # 1. Page principale (rapide via evaluate)
        exists = page.evaluate(f"!!document.querySelector({repr(selector)})")
        if exists:
            locators = page.locator(selector)
            cnt = locators.count()
            if cnt > 0:
                if nth is not None and 0 <= nth < cnt:
                    return locators.nth(nth)
                # Retourner le premier visible ou le premier tout court
                for i in range(cnt):
                    try:
                        if locators.nth(i).is_visible():
                            return locators.nth(i)
                    except Exception:
                        continue
                # Aucun visible, retourner le premier
                return locators.first
        
        # 2. Iframes (seulement si demandé et élément non trouvé)
        if search_iframes:
            _all_frames = page.frames[1:]  # Skip main frame (index 0)
            _logger.debug(f"find_element: not on main page, searching {len(_all_frames)} iframe(s) for '{selector[:60]}'")
            for _fi, frame in enumerate(_all_frames):
                try:
                    _frame_url = frame.url[:80] if frame.url else "(empty)"
                    _frame_name = frame.name or "(no name)"
                    frame_locators = frame.locator(selector)
                    fc = frame_locators.count()
                    if fc > 0:
                        _logger.debug(f"  iframe[{_fi}] name='{_frame_name}' url={_frame_url} => FOUND {fc} match(es)!")
                    for i in range(fc):
                        try:
                            # OPTIMISATION: Vérification sans timeout long
                            if frame_locators.nth(i).is_visible():
                                _logger.debug(f"  iframe[{_fi}] match[{i}] is VISIBLE => returning")
                                # #19 - Frame cache : memoriser l'iframe
                                if _frame_cache:
                                    _frame_cache.record(selector, _fi + 1)
                                return frame_locators.nth(i)
                            else:
                                _logger.debug(f"  iframe[{_fi}] match[{i}] NOT visible, trying next")
                        except Exception as _vis_err:
                            _logger.debug(f"  iframe[{_fi}] match[{i}] visibility check error: {_vis_err}")
                            continue
                except Exception as _frame_err:
                    _logger.debug(f"  iframe[{_fi}] search error: {_frame_err}")
                    continue
            _logger.debug(f"find_element: {selector!r} non trouvé dans {len(_all_frames)} iframes")
            # #17 - Parallel iframe search fallback si 5+ iframes
            if len(_all_frames) >= 5:
                _logger.debug(f"find_element: trying parallel search across {len(_all_frames)} iframes")
                try:
                    _parallel_result = find_element_parallel(page, selector, timeout_ms=element_timeout, iframe_timeout_ms=iframe_timeout)
                    if _parallel_result:
                        _logger.debug(f"find_element: FOUND via parallel search for '{selector[:60]}'")
                        return _parallel_result
                except Exception as _par_err:
                    _logger.debug(f"find_element: parallel search error: {_par_err}")
        # #44 - Shadow DOM : chercher dans les shadow roots si la page en a
        if (merged_config or {}).get("_has_shadow_dom"):
            try:
                _shadow_el = find_in_shadow_dom(page, selector)
                if _shadow_el:
                    _logger.debug(f"find_element: FOUND in shadow DOM for '{selector[:60]}'")
                    return _shadow_el
            except Exception as _sh_err:
                _logger.debug(f"find_element: shadow DOM search error: {_sh_err}")
    except Exception as _main_err:
        _logger.debug(f"find_element EXCEPTION: {_main_err}")
    finally:
        # #11 - Adaptive timeouts : enregistrer le temps de recherche
        if _adaptive:
            _adaptive.record_response_time((time.time() - _find_start) * 1000)
    return None

# ========== RE-EXPORTS FROM EXTRACTED MODULES (Chantier 4) ==========
# Ces fonctions ont ete extraites dans des modules dedies sous checkout/.
# Les imports ci-dessous maintiennent la retrocompatibilite.

from checkout.iframe_handler import (
    _extract_iframe_selector,
    fill_iframe_input,
    _check_iframe_field_status,
)
from checkout.click_handler import (
    scroll_element_into_view,
    _native_tap_with_offset_and_variable_timing,
    _humanized_mouse_move_then_click,
    _click_or_tap,
    human_click,
    is_checkbox_checked,
    handle_pickup_point_selection,
)
from checkout.dropdown_handler import (
    handle_dropdown_paytr,
    handle_dropdown_input,
)
from checkout.field_filler import (
    _identity_country_code,
    _phone_national_for_paypal,
    get_or_create_site_password,
    get_field_value,
    secure_fill_input,
    _apply_field_transforms,
    compare_values,
    _get_current_field_value,
    _detect_field_error_message,
    check_for_errors,
    verify_and_retry_phase,
)

# ========== NAVIGATION INTERVAL ==========
def _wait_before_goto(merged_config: Dict[str, Any], navigation_state: Dict[str, Any]) -> None:
    """Attend le délai minimum entre deux navigations (évite vitesse inhumaine)."""
    interval = float(merged_config.get("global_settings", {}).get("min_navigation_interval_seconds", 0) or 0)
    if interval <= 0:
        return
    last = navigation_state.get("last_goto_time")
    if last is not None:
        elapsed = time.time() - last
        if elapsed < interval:
            time.sleep(interval - elapsed)


def _record_after_goto(navigation_state: Dict[str, Any]) -> None:
    """Enregistre l'heure du dernier goto pour respecter min_navigation_interval_seconds."""
    navigation_state["last_goto_time"] = time.time()


# ========== DETECTION DYNAMIQUE DE PHASE ==========
def _elements_visible_batch(page: Page, selectors: list) -> dict:
    """
    Vérifie si les éléments sont visibles (pas seulement présents dans le DOM).
    Utilise offsetParent et getBoundingClientRect pour exclure les éléments cachés.
    """
    if not selectors:
        return {}
    try:
        js_code = """(selectors) => {
            const results = {};
            for (const sel of selectors) {
                try {
                    const el = document.querySelector(sel);
                    if (!el) { results[sel] = false; continue; }
                    const rect = el.getBoundingClientRect();
                    const style = getComputedStyle(el);
                    const visible = el.offsetParent !== null &&
                        style.visibility !== 'hidden' &&
                        style.display !== 'none' &&
                        rect.width > 0 && rect.height > 0;
                    results[sel] = !!visible;
                } catch (e) {
                    results[sel] = false;
                }
            }
            return results;
        }"""
        return page.evaluate(js_code, selectors)
    except Exception:
        return {sel: False for sel in selectors}

def _check_phase_elements_exist(page: Page, steps: List[str], selectors: Dict[str, Any], checkboxes: Dict[str, Any], min_visible: int = 2, check_visibility: bool = True) -> bool:
    """
    Vérifie si au moins min_visible éléments de la phase sont présents (et visibles si check_visibility).
    Inclut les steps dans selectors ET checkboxes.
    """
    if not steps:
        return False
    sels_to_check = []
    merged = {**selectors, **checkboxes}
    for step_name in steps:
        s_data = merged.get(step_name, {})
        sel = s_data.get("selector", "")
        if sel and "iframe" not in sel.lower():
            sels_to_check.append(sel)
        elif sel and "iframe" in sel.lower():
            container = sel.replace(" iframe", "").strip()
            if container:
                sels_to_check.append(container)
    if not sels_to_check:
        return False
    sels_limited = sels_to_check[:6]
    if check_visibility:
        results = _elements_visible_batch(page, sels_limited)
    else:
        results = elements_exist_fast_batch(page, sels_limited)
    count = sum(1 for v in results.values() if v)
    return count >= min_visible

def detect_visible_phase(page: Page, config: Dict[str, Any], from_phase_idx: int, merged_config: Dict[str, Any] = None) -> Optional[Tuple[str, int]]:
    """
    Parcourt les phases en ORDRE INVERSE (de la dernière à from_phase_idx).
    Retourne la phase la plus avancée dont les éléments sont visibles.
    Permet de détecter si la page affiche une phase ultérieure (ex: cookies ont sauté des étapes).
    Sur PrestaShop one-page, plusieurs phases peuvent exister dans le DOM ; on prend la plus avancée visible.
    """
    from checkout_phases import get_phases_order, get_phase_steps, get_payment_method_for_phase
    all_phases = get_phases_order(config)
    sel = config.get("selectors", {})
    chk = config.get("checkboxes", {})
    # Parcourir de la fin vers le début pour détecter la phase la plus avancée
    for i in range(len(all_phases) - 1, from_phase_idx - 1, -1):
        phase_name = all_phases[i]
        steps = get_phase_steps(config, phase_name)
        payment_method = get_payment_method_for_phase(config, phase_name)
        if payment_method and payment_method.get("steps"):
            steps = payment_method.get("steps")
        if _check_phase_elements_exist(page, steps, sel, chk, min_visible=1, check_visibility=True):
            return (phase_name, i)
    return None

# ========== PHASE ELEMENTS READINESS ==========
def wait_for_phase_elements_ready(page: Page, steps: List[str], selectors: Dict[str, Any], logger: Logger, timeout_ms: int = 15000, allow_reload: bool = True, merged_config: Dict[str, Any] = None) -> bool:
    """
    Attend que les éléments nécessaires pour la phase soient prêts.
    Pour les iframes (Mollie/Stripe), attend que l'iframe ET son input interne soient visibles.
    Exige au moins phase_min_visible_elements éléments visibles (execution_settings), via _check_phase_elements_exist.
    
    OPTIMISÉ:
    - Vérification rapide d'existence avant attente
    - Reload intelligent si éléments absents (comportement humain: F5)
    
    Retourne True si au moins min_visible éléments sont prêts, False sinon.
    """
    if not steps:
        return True
    
    # min_visible configurable via execution_settings (plan robustesse phases)
    exec_settings = (merged_config or {}).get("execution_settings", {})
    min_visible = exec_settings.get("phase_min_visible_elements", 1)
    checkboxes = (merged_config or {}).get("checkboxes", {})
    
    # Récupérer timeouts du profil
    phase_element_wait = _get_timeout(merged_config, "phase_element_wait_ms", 800)
    phase_ready_timeout = _get_timeout(merged_config, "phase_ready_timeout_ms", 3000)
    # Si timeout_ms explicite est passé, l'utiliser
    if timeout_ms != 15000:
        phase_ready_timeout = timeout_ms
    
    start_time = time.time()
    timeout_sec = phase_ready_timeout / 1000.0
    
    # Collecter tous les sélecteurs de la phase (section 39 : mode mobile = selector_mobile)
    selectors_to_check = []
    for step_name in steps:
        s_data = selectors.get(step_name, {})
        selector, _ = _effective_selectors(s_data, merged_config or {})
        if selector:
            is_iframe = "iframe" in selector.lower()
            # Pour les iframes : extraire le sélecteur iframe seul (frame_locator requiert uniquement l'iframe)
            container_sel = _extract_iframe_selector(selector) if is_iframe else selector
            selectors_to_check.append({
                "step": step_name,
                "selector": container_sel,
                "container_selector": container_sel,
                "is_iframe": is_iframe
            })
    
    if not selectors_to_check:
        return True
    
    # 1. OPTIMISATION: Vérification rapide de tous les sélecteurs en un seul appel JS
    all_container_selectors = [c["container_selector"] for c in selectors_to_check]
    existence_results = elements_exist_fast_batch(page, all_container_selectors)
    any_exists = any(existence_results.values())
    
    # 2. Si rien n'existe et reload autorisé, tenter un rechargement
    if not any_exists and allow_reload:
        critical_selectors = all_container_selectors[:3]  # Les 3 premiers
        if smart_reload_if_needed(page, critical_selectors, logger, max_reloads=1):
            any_exists = True
    
    # Attendre que le premier élément soit prêt
    first_check = selectors_to_check[0]
    
    while (time.time() - start_time) < timeout_sec:
        try:
            if first_check["is_iframe"]:
                # Pour les iframes : vérifier que l'iframe existe ET que son input est accessible
                # D'abord vérification rapide
                if element_exists_fast(page, first_check["container_selector"]):
                    # Vérifier que l'input dans l'iframe est visible
                    frame = page.frame_locator(first_check["selector"]).first
                    try:
                        input_loc = frame.locator("input").first
                        input_loc.wait_for(state="visible", timeout=phase_element_wait)
                        if _check_phase_elements_exist(page, steps, selectors, checkboxes, min_visible=min_visible, check_visibility=True):
                            logger.write("OK", f"Éléments de paiement prêts", "GREEN")
                            return True
                    except (ElementNotVisible, CheckoutTimeoutError):
                        pass  # Input pas encore prêt, on réessaie
            else:
                # Pour les éléments normaux : vérification rapide puis attente
                if element_exists_fast(page, first_check["selector"]):
                    loc = page.locator(first_check["selector"]).first
                    loc.wait_for(state="attached", timeout=phase_element_wait)
                    if _check_phase_elements_exist(page, steps, selectors, checkboxes, min_visible=min_visible, check_visibility=True):
                        logger.write("OK", "Contenu phase visible", "GREEN")
                        return True
        except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
            pass
        
        time.sleep(0.2)  # Petit délai avant de réessayer
    
    logger.write("WARN", f"Timeout attente éléments phase ({timeout_sec}s)", "YELLOW")
    # Fallback: continuer quand même si la page semble chargée
    try:
        page.wait_for_load_state("domcontentloaded", timeout=phase_element_wait)
        logger.write("OK", "Page chargée (fallback)", "GREEN")
        return True
    except CheckoutTimeoutError:
        return False

def handle_logic_step(page: Page, config: Dict[str, Any], ident: Dict[str, Any], step_name: str, logger: Logger, active_rules: Set[str], merged_config: Dict[str, Any]):
    """Gère les règles conditionnelles (checkboxes dynamiques)"""
    if step_name not in config.get("logic_rules", {}):
        return
    rule = config["logic_rules"][step_name]
    sett = config.get("settings", {})
    p_country = str(ident.get("country", "")).upper().strip()
    should_run = False
    cond = rule["condition"]
    val = rule["value"]
    if cond == "setting_is":
        should_run = sett.get(val) is True
    elif cond == "entity_is":
        should_run = ident.get("entity_type") == val
    elif cond == "country_is":
        should_run = (p_country == str(val).upper())
    elif cond == "country_is_not":
        should_run = (p_country != str(val).upper())
    elif cond == "always":
        should_run = True
    elif cond == "settings_differ":
        should_run = str(sett.get(val[0], "")) != str(sett.get(val[1], ""))
    elif cond == "page_value_differs":
        # Compare une valeur affichée sur la page avec un setting
        # Approche robuste : lire TOUT le texte visible de la page, trouver le montant $ près de "Donation Amount"
        setting_key = rule.get("setting", "test_amount")
        setting_val = str(sett.get(setting_key, "")).strip()
        logger.write("DBG", f"page_value_differs: comparaison {setting_key}='{setting_val}' avec le texte visible...", "CYAN")
        page_val_found = None
        try:
            body_text = page.inner_text("body")
            # Chercher le montant $ près du texte "Donation Amount"
            idx = body_text.lower().find("donation amount")
            if idx >= 0:
                nearby = body_text[idx:idx + 300]
                amounts = re.findall(r'\$\s*([\d,]+(?:\.\d+)?)', nearby)
                if amounts:
                    page_val_found = amounts[0].replace(",", "").split(".")[0]
                    logger.write("DBG", f"  Trouvé près de 'Donation Amount': ${amounts[0]} -> entier='{page_val_found}'", "GREEN")
            # Fallback : premier montant $ sur toute la page
            if page_val_found is None:
                all_amounts = re.findall(r'\$\s*([\d,]+(?:\.\d+)?)', body_text)
                if all_amounts:
                    page_val_found = all_amounts[0].replace(",", "").split(".")[0]
                    logger.write("DBG", f"  Fallback premier $ sur la page: ${all_amounts[0]} -> entier='{page_val_found}'", "GREEN")
                else:
                    logger.write("DBG", f"  Aucun montant $ trouvé dans le texte de la page", "YELLOW")
        except Exception as e:
            logger.write("WARN", f"page_value_differs inner_text erreur: {e}", "YELLOW")
        if page_val_found is not None:
            should_run = (str(page_val_found) != setting_val)
            logger.write("INFO", f"page_value_differs: page='{page_val_found}' vs {setting_key}='{setting_val}' -> {'CHANGE (montant different)' if should_run else 'SKIP (montant identique)'}", "CYAN" if not should_run else "YELLOW")
        else:
            should_run = True
            logger.write("WARN", f"page_value_differs: impossible de lire le montant sur la page, on modifie par precaution", "YELLOW")
    if should_run:
        active_rules.add(step_name)
        chk_data = config.get("checkboxes", {}).get(step_name)
        if chk_data:
            engine_settings = merged_config.get('engine_settings', {})
            wait_after_click = float(chk_data.get("wait_after", engine_settings.get('wait_after_checkbox_click', 1.5)))

            logger.write("..", f"Coche requise : {step_name}", "YELLOW")
            if not is_checkbox_checked(page, chk_data["selector"], merged_config):
                human_click(page, chk_data, logger, config, merged_config)
                _wait_after_selector(page, chk_data, "wait_for_selector_after", 0.2)

def _wait_for_final_page(page: Page, config: Dict[str, Any], logger: Logger, merged_config: Dict[str, Any]) -> None:
    """
    Attend que la page finale (confirmation paiement ou résultat) soit chargée
    avant la capture d'écran "process_completed".
    - Attente du chargement HTML/JS (networkidle)
    - Délai fixe configurable (5-10 s par défaut)
    - Optionnel : attendre un sélecteur de confirmation (succès ou erreur)
    """
    exec_settings = config.get("execution_settings", {})
    final_wait = exec_settings.get("final_phase_wait", {})
    if not final_wait or final_wait.get("enabled", True) is False:
        # Comportement par défaut : au moins 5 s + networkidle
        try:
            page.wait_for_load_state("networkidle", timeout=_get_global_timeout("network_idle_timeout_ms", 10000))
        except Exception:
            pass  # networkidle can timeout on sites with persistent connections (PayPal, etc.)
        time.sleep(5)
        return

    wait_seconds = float(final_wait.get("wait_seconds", 7))
    network_timeout_ms = int(final_wait.get("network_idle_timeout_ms", 15000))
    confirmation_selectors = final_wait.get("confirmation_selectors", [])
    if isinstance(confirmation_selectors, str):
        confirmation_selectors = [confirmation_selectors]
    confirmation_timeout_ms = int(final_wait.get("confirmation_timeout_ms", 12000))

    logger.write("..", "Attente chargement page finale (confirmation / résultat)...", "YELLOW")

    try:
        page.wait_for_load_state("networkidle", timeout=network_timeout_ms)
    except Exception:
        pass  # networkidle can timeout on sites with persistent connections (PayPal, etc.)
    
    if confirmation_selectors:
        found = False
        for sel in confirmation_selectors:
            try:
                page.wait_for_selector(sel, state="visible", timeout=confirmation_timeout_ms // max(1, len(confirmation_selectors)))
                logger.write("OK", f"Page de confirmation visible", "GREEN")
                found = True
                break
            except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                continue
        if not found:
            logger.write("WARN", "Aucun sélecteur de confirmation trouvé, attente du délai fixe", "YELLOW")
    
    if wait_seconds > 0:
        time.sleep(wait_seconds)
        logger.write("OK", f"Attente finale ({wait_seconds}s) terminée", "GREEN")


def take_process_screenshot(page: Page, pm: 'ProfileManager', site_name: str, phase_name: str, logger: Logger, merged_config: Dict[str, Any]):
    """Prend un screenshot avec timestamp depuis AppConfig"""
    screenshot_config = merged_config.get('screenshots', {})
    if not screenshot_config.get('enabled', True):
        return
    
    try:
        ts_format = screenshot_config.get('timestamp_format', "%Y-%m-%d_%H-%M-%S")
        ts = datetime.datetime.now().strftime(ts_format)
        screenshot_dir = pm.path / "screenshots" / site_name
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{ts}_{phase_name}.png"
        screenshot_path = screenshot_dir / filename
        page.screenshot(path=str(screenshot_path))
        logger.write("IMG", f"Screenshot : {filename}", "CYAN")
    except Exception as e:
        logger.write("WARN", f"Screenshot echoue : {e}", "YELLOW")

# ========== MAIN INJECTION ==========
def run_injection(page: Page, pm: 'ProfileManager', config: Dict[str, Any], logger: Logger, country_codes: Dict[str, str], app_config: 'AppConfig', urls: list[str], had_cookies_before_navigation: bool = False, test_mode: bool = False, preflight_mode: bool = False, on_step_failed_callback=None):
    """Fonction principale d'injection - Tout parametré depuis JSON.
    had_cookies_before_navigation: True si des cookies ont été chargés depuis le fichier avant toute navigation
    (sinon on ne va pas vérifier le panier au début, car sans cookies il est vide).
    test_mode: True pour s'arrêter avant la validation finale du paiement.
    preflight_mode: True pour tout faire sauf la validation finale (skip automatique des boutons derniere phase).
    on_step_failed_callback: Optionnel, appelé quand une étape échoue. (page, step_name, phase, s_data, config, merged_config) -> 'retry'|'skip'|'stop'"""
    
    # --- LOGIQUE DE FUSION DES CONFIGURATIONS (avec profils de vitesse) ---
    # Utilise la nouvelle méthode de fusion qui prend en compte :
    # 1. Le profil de vitesse (rapide/moyen/lent) configuré dans settings.json
    # 2. L'éventuel override "speed_profile" dans le site_config
    # 3. Les paramètres explicites du site_config (priorité maximale)
    speed_config = app_config.get_merged_speed_config(config)
    
    merged_config = {}
    merged_config["global_settings"] = app_config.get("global_settings", {})
    merged_config["screenshots"] = {**app_config.get("screenshots", {}), **config.get("screenshots", {})}
    
    # Configuration retry : global + surcharge par site
    global_retry = app_config.get("global_settings", {}).get("retry", {})
    site_retry = config.get("retry", {})
    merged_config["retry"] = {
        "max_attempts": site_retry.get("max_attempts", global_retry.get("max_attempts", 3)),
        "delay_between_attempts_sec": site_retry.get("delay_between_attempts_sec", global_retry.get("delay_between_attempts_sec", 2)),
        "navigation_max_attempts": site_retry.get("navigation_max_attempts", global_retry.get("navigation_max_attempts", 3)),
        "phase_max_attempts": site_retry.get("phase_max_attempts", global_retry.get("phase_max_attempts", 3)),
        "field_max_attempts": site_retry.get("field_max_attempts", global_retry.get("field_max_attempts", 3))
    }
    
    # Appliquer la config de vitesse fusionnée
    merged_config["typing_behavior"] = speed_config["typing_behavior"]
    merged_config["click_behavior"] = speed_config["click_behavior"]
    merged_config["touch_behavior"] = speed_config["touch_behavior"]
    merged_config["engine_settings"] = speed_config["engine_settings"]
    
    # Log du profil de vitesse utilisé
    speed_profile_name = speed_config.get("_speed_profile_used", "moyen")
    speed_labels = {"rapide": "RAPIDE (geek)", "moyen": "MOYEN (lambda)", "lent": "LENT (débutant)"}
    logger.write("INFO", f"Profil vitesse : {speed_labels.get(speed_profile_name, speed_profile_name.upper())}", "CYAN")

    # Profil mobile : utiliser tap (touch) au lieu de click (souris) pour cohérence comportementale
    fp = pm.data.get("fingerprint", {})
    ident = pm.data.get("identity", {})
    merged_config["_is_mobile"] = (
        ident.get("device_type") == "mobile"
        or fp.get("maxTouchPoints", 0) > 0
        or "Android" in (fp.get("userAgent") or "")
    )
    if merged_config["_is_mobile"]:
        logger.write("INFO", "Profil mobile : interactions en mode touch (tap)", "CYAN")

    if on_step_failed_callback:
        merged_config["on_step_failed_callback"] = on_step_failed_callback

    # Mode debug verbeux : activé par log_mode=ALL, test_mode ou preflight_mode
    merged_config["_verbose"] = (
        config.get("execution_settings", {}).get("log_mode", "").upper() == "ALL"
        or test_mode
        or preflight_mode
    )

    # #2 - ErrorHandler centralise : classification + action (retry/skip/stop) pour chaque erreur
    merged_config["_error_handler"] = ErrorHandler(logger=logger, config=merged_config)

    navigation_state: Dict[str, Any] = {"last_goto_time": None}

    # Chantier 3: Resolve {{variable}} placeholders in site config
    try:
        from config.variable_resolver import VariableResolver
        _resolver = VariableResolver(strict=False)
        _resolver.resolve_config(config, pm.data)
    except Exception as _var_err:
        _logger.debug(f"Variable resolution skipped: {_var_err}")

    _start_pause_key_listener_if_needed(merged_config)
    
    # Installer le listener d'interactions utilisateur (pause auto si clic/scroll/frappe manuelle)
    if merged_config.get("engine_settings", {}).get("pause_on_key", False):
        _install_user_interaction_listener(page)


    # --- SURCHARGE DES PRÉFÉRENCES DE LIVRAISON DEPUIS LE PROFIL ---
    livraison_profil = ident.get("livraison", {})
    liv_type = livraison_profil.get("type", "").lower()
    
    if liv_type:
        # Mapper le type de livraison du profil vers la shipping_method_preference
        if liv_type == "domicile":
            # Livraison à domicile
            if "home_delivery" in config.get("shipping_methods", {}):
                config["settings"]["shipping_method_preference"] = "home_delivery"
                logger.write("INFO", f"Livraison profil : Domicile", "CYAN")
        elif liv_type == "point_relais":
            # Nouvelle structure : transporteur, strategy, preferred_points, fallback_to_first
            transporteur = livraison_profil.get("transporteur", "").lower()
            liv_strategy = livraison_profil.get("strategy", "preferred_list")  # first_available ou preferred_list
            preferred_points = livraison_profil.get("preferred_points", [])
            fallback_to_first = livraison_profil.get("fallback_to_first", True)
            
            # Compatibilité avec l'ancien format "point_relais_preference": "chronopost, Nom"
            old_pref = livraison_profil.get("point_relais_preference", "")
            if old_pref and not transporteur:
                parts = [p.strip() for p in old_pref.split(",", 1)]
                transporteur = parts[0].lower() if parts else ""
                if len(parts) > 1 and not preferred_points:
                    preferred_points = [parts[1]]
            
            # Mapper le transporteur vers la méthode de shipping
            shipping_method = None
            if "chronopost" in transporteur:
                shipping_method = "chronopost_pickup"
            elif "colissimo" in transporteur:
                shipping_method = "colissimo_pickup"
            elif "mondial" in transporteur or "relay" in transporteur:
                shipping_method = "mondial_relay_pickup"
            
            if shipping_method and shipping_method in config.get("shipping_methods", {}):
                config["settings"]["shipping_method_preference"] = shipping_method
                logger.write("INFO", f"Livraison profil : {transporteur.title()} - Point relais", "CYAN")
                
                # Configurer la stratégie de sélection du point relais
                method_config = config["shipping_methods"].get(shipping_method, {})
                strategy_config = method_config.get("pickup_point_strategy", {})
                if strategy_config:
                    if liv_strategy == "first_available":
                        # Toujours prendre le premier disponible
                        strategy_config["strategy"] = "first_available"
                        strategy_config["preferred_names"] = []
                        logger.write("INFO", f"Point relais : premier disponible", "CYAN")
                    else:
                        # preferred_list : liste de points préférés avec fallback
                        strategy_config["strategy"] = "prefer_list"
                        strategy_config["preferred_names"] = preferred_points
                        strategy_config["fallback_to_first"] = fallback_to_first
                        if preferred_points:
                            logger.write("INFO", f"Points relais préférés : {preferred_points}", "CYAN")
                        if fallback_to_first:
                            logger.write("INFO", f"Fallback : premier disponible si aucun préféré trouvé", "CYAN")

    sel = config.get("selectors", {})

    # --- MODE UNIVERSEL : enrichir les selecteurs via scan DOM ---
    _is_universal_mode = config.get("settings", {}).get("universal_mode", False)
    if _is_universal_mode:
        try:
            from universal_field_scanner import build_universal_selectors
            detected_sel = build_universal_selectors(page)
            if detected_sel:
                # Les selecteurs detectes sont fusionnes (les manuels ont priorite)
                for field_name, field_data in detected_sel.items():
                    if field_name not in sel:
                        sel[field_name] = field_data
                logger.write("OK", f"Mode universel : {len(detected_sel)} champs/boutons detectes", "GREEN")
            else:
                logger.write("WARN", "Mode universel : aucun champ detecte sur la page", "YELLOW")
        except ImportError:
            logger.write("WARN", "Module universal_field_scanner non disponible", "YELLOW")
        except Exception as e:
            logger.write("WARN", f"Erreur scan universel : {e}", "YELLOW")

    pay = pm.data.get("payment", {})
    country_code = ident.get("country", "").upper()
    
    country_for_paypal = country_codes.get(country_code, country_code)
    country_full_name = country_codes.get(country_code, country_code) if config.get("settings", {}).get("use_full_country_name") else country_code
    full_identity = {**ident, **pay, "country": country_full_name}
    site_domain = urlparse(urls[0]).netloc.replace("www.", "")
    site_name = site_domain.split('.')[0]
    merged_config["_site_domain"] = site_domain

    # Charger les données géo pour la Turquie (safe load)
    try:
        turkish_geo_data = load_json(SITE_CONFIGS_DIR / "paytr_turkish_geo.json")
    except Exception:
        turkish_geo_data = {}
        
    turkish_city_map = turkish_geo_data.get("turkish_city_map", {}) if turkish_geo_data else {}
    turkish_districts_map = turkish_geo_data.get("turkish_districts_map", {}) if turkish_geo_data else {}
    
    entity_type = ident.get("entity_type", "perso").lower()
    entity_label = "PRO" if entity_type in ("company", "pro") else "PERSO"
    logger.write("INFO", f"Type de profil : {entity_label}", "MAGENTA")
    
    # Logique de validation pour la ville et le district turcs
    profile_city = ident.get("city")
    profile_state = ident.get("state")
    
    mapped_city = turkish_city_map.get(profile_city, profile_city)
    
    mapped_state = profile_state.upper() if profile_state else ""
    if mapped_city in turkish_districts_map:
        valid_districts = turkish_districts_map[mapped_city]
        if mapped_state not in valid_districts:
            fallback_state = valid_districts[0] if valid_districts else ""
            logger.write("WARN", f"District '{profile_state}' invalide pour '{mapped_city}'. Utilisation de '{fallback_state}' par défaut.", "YELLOW")
            mapped_state = fallback_state

    # France (otto-models) : state = "1 - France Metropolitaine" ou "2 - Corse" selon code postal
    if not mapped_state and _identity_country_code(ident, country_codes) == "FR":
        zip_code = ident.get("zip_code", "")
        z = "".join(c for c in str(zip_code or "") if c.isdigit())
        mapped_state = "2 - Corse" if z.startswith("20") else "1 - France Metropolitaine"

    # Montant : test_amount (card checker) > default_amount (site config) > quantity_to_inject
    _settings = config.get("settings", {})
    _test_amount = _settings.get("test_amount", _settings.get("default_amount", ""))

    data_map = {
        "quantity_input": str(_settings.get("quantity_to_inject", 1)),
        "donation_amount": str(_test_amount) if _test_amount else "",
        "amount": str(_test_amount) if _test_amount else "",
        "first_name": ident.get("first_name"), "last_name": ident.get("last_name"),
        "email": ident.get("email"), "phone": ident.get("phone"),
        "address": ident.get("address"), "zip_code": ident.get("zip_code"),
        "city": mapped_city,
        "state": mapped_state,
        "country": country_full_name,
        "donation_message": ident.get("donation_message") or ident.get("message") or "",
        "promo_code": ident.get("promo_code") or "",
        "card_number": pay.get("card_number"), "expiry": pay.get("expiry") or pay.get("card_expiry"), "cvv": pay.get("cvv"),
        "card_name": f"{ident.get('first_name', '')} {ident.get('last_name', '')}".strip(),
        "invoice_title": ident.get("invoice_title"), "tax_office": ident.get("tax_office"), "tax_number": ident.get("tax_number"),
        "gender": "1",
        "country_paypal": country_for_paypal,
        "first_name_paypal": ident.get("first_name"),
        "last_name_paypal": ident.get("last_name"),
        "address_line_1_paypal": ident.get("address"),
        "address_line_2_paypal": "",
        "zip_code_paypal": ident.get("zip_code"),
        "city_paypal": ident.get("city"),
        "phone_paypal": ident.get("phone"),
        "email_paypal": ident.get("email"),
        "password": get_or_create_site_password(pm, site_domain),
        "account_password": get_or_create_site_password(pm, site_domain),
    }
    
    # phone_paypal : numéro national sans indicatif (PayPal affiche déjà le +33)
    _phone_national = get_field_value("phone_paypal", {"identity": full_identity, "payment": full_identity, "_site_domain": site_domain}, config.get("selectors", {}).get("phone_paypal", {}), country_codes)
    if _phone_national:
        data_map["phone_paypal"] = _phone_national

    exec_settings = config.get("execution_settings", {})
    start_cond = exec_settings.get("start_condition")
    engine_settings = merged_config.get('engine_settings', {})

    if start_cond:
        selector = start_cond.get("selector")
        nth_if_multiple = start_cond.get("nth_if_multiple")
        click_before = start_cond.get("click_before_start")
        # Récupérer timeouts du profil puis engine_settings du site
        wait_visible_ms = _get_timeout(merged_config, "wait_visible_ms", 600)
        wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)
        scroll_timeout = _get_timeout(merged_config, "scroll_into_view_ms",
                                      engine_settings.get("scroll_into_view_timeout_ms", 2000))
        
        if click_before:
            # Clic optionnel pour reveler le formulaire (ex. Ko-fi : bouton Donate)
            for click_sel in ([click_before] if isinstance(click_before, str) else click_before):
                try:
                    # OPTIMISATION: Vérification existence et visibilité en une seule évaluation
                    is_visible = page.evaluate(f"""(selector) => {{
                        const el = document.querySelector(selector);
                        if (!el) return false;
                        const rect = el.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0 && el.offsetParent !== null;
                    }}""", click_sel)
                    if not is_visible:
                        continue
                    loc = page.locator(click_sel).first
                    loc.click(timeout=wait_visible_ms * 2)
                    logger.write("..", f"Clic prealable : {click_sel[:50]}...", "YELLOW")
                    # Attendre que le formulaire apparaisse (sélecteur cible), pas de timer
                    page.wait_for_selector(selector, state="attached", timeout=wait_attached_ms * 2)
                    break
                except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError):
                    continue
        logger.write("..", f"Attente element : {selector}", "YELLOW")
        try:
            # OPTIMISATION: D'abord vérifier existence avec evaluate
            exists = element_exists_fast(page, selector)
            loc = page.locator(selector)
            n = loc.count()
            
            if not exists or n == 0:
                # Élément pas trouvé immédiatement, attendre avec timeout court
                page.wait_for_selector(selector, state="attached", timeout=wait_attached_ms * 3)
                loc = page.locator(selector)
                n = loc.count()
            
            if n == 0:
                page.wait_for_selector(selector, state="visible", timeout=wait_visible_ms * 5)
            elif nth_if_multiple is not None and 0 <= nth_if_multiple < n:
                # Config site (ex. Ko-fi mobile) : N-ième element, pas de scroll ici
                el = loc.nth(nth_if_multiple)
                el.wait_for(state="attached", timeout=wait_attached_ms * 2)
                try:
                    el.scroll_into_view_if_needed(timeout=scroll_timeout)
                except CheckoutTimeoutError:
                    pass
                time.sleep(0.05)
            else:
                # Plusieurs correspondances : scroll + attendre le premier qui devient visible
                per_elem = max(wait_visible_ms, wait_visible_ms * 5 // n)
                found = False
                for i in range(n):
                    try:
                        el = loc.nth(i)
                        el.scroll_into_view_if_needed(timeout=scroll_timeout)
                        el.wait_for(state="visible", timeout=per_elem)
                        found = True
                        break
                    except (ElementNotVisible, CheckoutTimeoutError):
                        continue
                if not found:
                    raise CheckoutTimeoutError(f"Aucun des {n} elements correspondant a visible dans le delai.")
            logger.write("OK", "Page prete", "GREEN")
        except (SelectorNotFound, ElementNotVisible, CheckoutTimeoutError) as e:
            if exec_settings.get("detect_phase_dynamically", False):
                logger.write("WARN", f"start_condition non trouvé ({e}), détection dynamique activée — on continue", "YELLOW")
            else:
                logger.write("ERR", f"Timeout : {e}", "RED")
                return False
    
    wait_between_phases = float(exec_settings.get("wait_between_phases", 2.0))
    check_errors_per_field = exec_settings.get("check_errors_per_field", False)
    check_errors_after_verify = exec_settings.get("check_errors_after_verify", True)
    wait_after_verify = float(exec_settings.get("wait_after_verify", 2.0))
    wait_after_add_to_cart = float(engine_settings.get('wait_after_button_click', 2.0))
    
    # --- LOGIQUE MULTI-PRODUITS (avec gestion intelligente du panier) ---
    cart_phase_name, add_to_cart_step, proceed_to_checkout_step = get_cart_phase_info(config)
    cart_already_handled = False  # True si smart_cart a déjà géré panier + checkout
    if cart_phase_name and len(urls) >= 1:
        logger.write("===", f"PHASE D'AJOUT AU PANIER ({len(urls)} produit(s))", "MAGENTA")
        
        # --- GESTION INTELLIGENTE DU PANIER (cookies persistants) ---
        cart_verif_config = exec_settings.get("cart_verification", {})
        smart_cart_enabled = cart_verif_config.get("smart_cart_enabled", True)
        item_container_selector = cart_verif_config.get("cart_item_container_selector")
        item_link_selector = cart_verif_config.get("cart_item_link_selector")
        remove_item_selector = cart_verif_config.get("remove_item_selector", "button[aria-label*='Supprimer'], button[aria-label*='Remove'], a[href*='remove'], .cart-remove, [data-action='remove']")
        
        # Ne pas vérifier le panier si on n'avait pas de cookies avant la navigation (panier forcément vide)
        if smart_cart_enabled and cart_verif_config.get("enabled", False) and item_link_selector and not had_cookies_before_navigation:
            logger.write("INFO", "Pas de cookies (session fraîche), vérification du panier ignorée", "CYAN")
        
        if smart_cart_enabled and cart_verif_config.get("enabled", False) and item_link_selector and had_cookies_before_navigation:
            cart_url = f"https://{site_name}.com/cart"
            logger.write("INFO", f"Vérification initiale du panier : {cart_url}", "CYAN")
            _wait_before_goto(merged_config, navigation_state)
            page.goto(cart_url, timeout=_get_global_timeout("page_goto_timeout_ms", 60000))
            _record_after_goto(navigation_state)
            page.wait_for_load_state("domcontentloaded")  # OPTIMISATION: plus rapide que networkidle
            if not _check_and_handle_challenge(page, logger, config):
                return False
            # Attendre que le panier soit rendu (sélecteur contenu), pas de timer
            cart_ready_wait = _get_timeout(merged_config, "cart_ready_wait_ms", 2000)
            cart_ready_sel = cart_verif_config.get("wait_for_cart_selector") or item_container_selector or item_link_selector
            if cart_ready_sel:
                # OPTIMISATION: D'abord vérifier existence
                if not element_exists_fast(page, cart_ready_sel):
                    try:
                        page.wait_for_selector(cart_ready_sel, state="attached", timeout=cart_ready_wait)
                    except CheckoutTimeoutError:
                        pass
            
            # Récupérer les URLs des articles actuellement dans le panier
            present_urls = set()
            present_items_data = []
            try:
                all_rows = page.locator(item_container_selector) if item_container_selector else page.locator(".cart-item, .line-item, tr")
                cart_items = all_rows.filter(has=page.locator(item_link_selector)) if item_link_selector else all_rows
                item_count = cart_items.count()
                
                for i in range(item_count):
                    link_element = cart_items.nth(i).locator(item_link_selector)
                    if link_element.count() > 0:
                        href = link_element.first.get_attribute('href')
                        if href:
                            full_href = f"https://{site_name}.com{href}" if href.startswith('/') else href
                            clean_href = full_href.split('?')[0].rstrip('/')
                            present_urls.add(clean_href)
                            present_items_data.append({"href": clean_href, "row": cart_items.nth(i)})
                
                if item_count > 0:
                    logger.write("INFO", f"Panier existant : {item_count} article(s) trouvé(s)", "CYAN")
            except (SelectorNotFound, CheckoutError) as e:
                logger.write("WARN", f"Impossible de lire le panier existant : {e}", "YELLOW")
            
            # Identifier les articles à garder, ajouter, supprimer
            desired_handles = set(url.split('?')[0].rstrip('/').split('/')[-1] for url in urls)
            present_handles = set(href.split('/')[-1] for href in present_urls)
            
            handles_to_keep = desired_handles & present_handles
            handles_to_add = desired_handles - present_handles
            handles_to_remove = present_handles - desired_handles
            
            if handles_to_keep:
                logger.write("OK", f"Articles déjà dans le panier : {len(handles_to_keep)}", "GREEN")
            
            # Supprimer les articles non désirés
            if handles_to_remove:
                logger.write("INFO", f"Suppression de {len(handles_to_remove)} article(s) non désiré(s)...", "YELLOW")
                for item_data in present_items_data:
                    item_handle = item_data["href"].split('/')[-1]
                    if item_handle in handles_to_remove:
                        try:
                            remove_btn = item_data["row"].locator(remove_item_selector).first
                            if remove_btn.is_visible():
                                remove_btn.click()
                                logger.write("OK", f"Article supprimé : {item_handle[:40]}...", "GREEN")
                                # Attendre que la ligne disparaisse ou court délai
                                try:
                                    item_data["row"].wait_for(state="hidden", timeout=_get_global_timeout("element_hidden_wait_ms", 5000))
                                except CheckoutTimeoutError:
                                    time.sleep(0.3)
                        except (SelectorNotFound, ElementNotVisible, CheckoutError) as e:
                            logger.write("WARN", f"Impossible de supprimer {item_handle[:30]}... : {e}", "YELLOW")
            
            # Ajouter uniquement les articles manquants
            if handles_to_add:
                logger.write("INFO", f"Ajout de {len(handles_to_add)} article(s) manquant(s)...", "CYAN")
                for url in urls:
                    _check_pause(merged_config, logger)
                    url_handle = url.split('?')[0].rstrip('/').split('/')[-1]
                    if url_handle in handles_to_add:
                        logger.write("INFO", f"Navigation vers produit : {url}", "CYAN")
                        _wait_before_goto(merged_config, navigation_state)
                        page.goto(url, timeout=_get_global_timeout("page_goto_timeout_ms", 60000))
                        _record_after_goto(navigation_state)
                        page.wait_for_load_state("domcontentloaded")  # OPTIMISATION
                        if not _check_and_handle_challenge(page, logger, config):
                            return False
                        # Logique d'attente avant achat
                        pre_purchase_wait_config = exec_settings.get("pre_purchase_wait", {})
                        if pre_purchase_wait_config.get("enabled", False):
                            wait_selector = pre_purchase_wait_config.get("wait_for_selector")
                            timeout = pre_purchase_wait_config.get("timeout_seconds", 3600)
                            if wait_selector:
                                logger.write("WAIT", f"Attente de la disponibilité du produit", "YELLOW")
                                try:
                                    element_to_wait_for = page.locator(wait_selector).first
                                    element_to_wait_for.wait_for(state="visible", timeout=timeout * 1000)
                                    element_to_wait_for.wait_for(state="enabled", timeout=timeout * 1000)
                                    logger.write("OK", "Produit disponible !", "GREEN")
                                except CheckoutTimeoutError as e:
                                    logger.write("ERR", f"Timeout produit non dispo : {e}", "RED")
                                    return False
                        
                        s_data = sel.get(add_to_cart_step, {})
                        wait_before_sec = float(s_data.get("wait_before", 1.0))
                        if wait_before_sec > 0:
                            time.sleep(wait_before_sec)
                        cart_drawer_sel = cart_verif_config.get("cart_drawer_selector")
                        drawer_timeout_ms = int(cart_verif_config.get("cart_drawer_visible_timeout_ms", 6000))
                        add_max_retries = int(cart_verif_config.get("add_to_cart_max_retries", 2))
                        cart_drawer_optional = cart_verif_config.get("cart_drawer_optional", False)
                        
                        # OPTIMISATION: Skip tiroir panier en mobile (souvent absent ou différent)
                        is_mobile = merged_config.get('_is_mobile', False)
                        cart_drawer_config = merged_config.get("speed_profile_data", {}).get("cart_drawer", {})
                        if is_mobile and cart_drawer_config.get("skip_on_mobile", True):
                            cart_drawer_optional = True
                            drawer_timeout_ms = cart_drawer_config.get("drawer_timeout_ms_mobile", 1000)
                        if not cart_drawer_sel:
                            drawer_selectors = []
                        elif isinstance(cart_drawer_sel, str):
                            drawer_selectors = [cart_drawer_sel]
                        else:
                            drawer_selectors = list(cart_drawer_sel)
                        add_ok = False
                        for add_attempt in range(1 + add_max_retries):
                            logger.write("GO", f"Click {add_to_cart_step}" + (f" (essai {add_attempt + 1}/{1 + add_max_retries})" if 1 + add_max_retries > 1 else ""), "CYAN")
                            human_click(page, s_data, logger, config, merged_config, current_url=url)
                            
                            # OPTIMISATION: Si pas de sélecteurs de tiroir OU tiroir optionnel, skip l'attente
                            if not drawer_selectors or cart_drawer_optional:
                                time.sleep(max(0.3, wait_after_add_to_cart))
                                logger.write("OK", "Clic effectue" + (" (tiroir optionnel)" if cart_drawer_optional and drawer_selectors else ""), "GREEN")
                                add_ok = True
                                break
                            
                            # Attendre le tiroir seulement si requis
                            time.sleep(0.3)
                            drawer_appeared = False
                            for dr_sel in drawer_selectors:
                                try:
                                    page.wait_for_selector(dr_sel, state="visible", timeout=drawer_timeout_ms)
                                    drawer_appeared = True
                                    break
                                except CheckoutTimeoutError:
                                    continue
                            if drawer_appeared:
                                add_ok = True
                                logger.write("OK", "Tiroir panier apparu", "GREEN")
                                break
                            # Diagnostic si tiroir non trouvé
                            if add_attempt < add_max_retries:
                                logger.write("..", "Tiroir panier non apparu, nouvel essai ajout au panier...", "YELLOW")
                                time.sleep(0.5)
                            else:
                                logger.write("WARN", "Tiroir panier non detecte apres tous les essais", "YELLOW")
                        if add_ok:
                            time.sleep(max(0.2, wait_after_add_to_cart))
                        _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
            else:
                logger.write("OK", "Tous les articles désirés sont déjà dans le panier.", "GREEN")
            
            # Aller au panier pour finaliser
            _wait_before_goto(merged_config, navigation_state)
            page.goto(cart_url, timeout=_get_global_timeout("page_goto_timeout_ms", 60000))
            _record_after_goto(navigation_state)
            page.wait_for_load_state("domcontentloaded")  # OPTIMISATION: plus rapide que networkidle
            if not _check_and_handle_challenge(page, logger, config):
                return False
            if cart_ready_sel:
                # OPTIMISATION: D'abord vérifier existence
                if not element_exists_fast(page, cart_ready_sel):
                    try:
                        page.wait_for_selector(cart_ready_sel, state="attached", timeout=cart_ready_wait)
                    except CheckoutTimeoutError:
                        pass
            time.sleep(0.5)
            
            # Vérification finale : uniquement les articles désirés, supprimer les autres avant paiement
            desired_handles_final = set(url.split('?')[0].rstrip('/').split('/')[-1] for url in urls)
            try:
                all_rows_f = page.locator(item_container_selector) if item_container_selector else page.locator(".cart-item, .line-item, tr")
                cart_items_f = all_rows_f.filter(has=page.locator(item_link_selector)) if item_link_selector else all_rows_f
                item_count_f = cart_items_f.count()
                present_urls_f = set()
                present_items_data_f = []
                for i in range(item_count_f):
                    link_el = cart_items_f.nth(i).locator(item_link_selector)
                    if link_el.count() > 0:
                        href = link_el.first.get_attribute('href')
                        if href:
                            full_href = f"https://{site_name}.com{href}" if href.startswith('/') else href
                            clean_href = full_href.split('?')[0].rstrip('/')
                            present_urls_f.add(clean_href)
                            present_items_data_f.append({"href": clean_href, "row": cart_items_f.nth(i)})
                present_handles_f = set(href.split('/')[-1] for href in present_urls_f)
                handles_to_remove_final = present_handles_f - desired_handles_final
                if handles_to_remove_final:
                    logger.write("INFO", f"Avant paiement : suppression de {len(handles_to_remove_final)} article(s) non désiré(s)...", "YELLOW")
                    for item_data in reversed(present_items_data_f):
                        item_handle = item_data["href"].split('/')[-1]
                        if item_handle in handles_to_remove_final:
                            try:
                                remove_btn = item_data["row"].locator(remove_item_selector).first
                                if remove_btn.is_visible():
                                    remove_btn.click()
                                    logger.write("OK", f"Article supprimé : {item_handle[:40]}...", "GREEN")
                                    try:
                                        item_data["row"].wait_for(state="hidden", timeout=_get_global_timeout("element_hidden_wait_ms", 5000))
                                    except CheckoutTimeoutError:
                                        time.sleep(0.5)
                            except (SelectorNotFound, ElementNotVisible, CheckoutError) as e:
                                logger.write("WARN", f"Impossible de supprimer {item_handle[:30]}... : {e}", "YELLOW")
                    time.sleep(0.8)
                present_after = set()
                try:
                    rows_after = page.locator(item_container_selector) if item_container_selector else page.locator(".cart-item, .line-item, tr")
                    items_after = rows_after.filter(has=page.locator(item_link_selector)) if item_link_selector else rows_after
                    for i in range(items_after.count()):
                        link_el = items_after.nth(i).locator(item_link_selector)
                        if link_el.count() > 0:
                            href = link_el.first.get_attribute('href')
                            if href:
                                full_href = f"https://{site_name}.com{href}" if href.startswith('/') else href
                                present_after.add(full_href.split('?')[0].rstrip('/').split('/')[-1])
                except Exception:
                    pass
                missing = desired_handles_final - present_after
                if missing:
                    logger.write("WARN", f"Après nettoyage : article(s) désiré(s) manquant(s) : {list(missing)[:5]}", "YELLOW")
                else:
                    logger.write("OK", f"Panier conforme : {len(desired_handles_final)} article(s) désiré(s) présents", "GREEN")
            except (SelectorNotFound, CheckoutError) as e:
                logger.write("WARN", f"Vérification finale du panier : {e}", "YELLOW")
            
            # Clic sur checkout
            if proceed_to_checkout_step:
                logger.write("GO", f"Click {proceed_to_checkout_step} pour finaliser le panier", "CYAN")
                s_data_proceed = sel.get(proceed_to_checkout_step, {})
                human_click(page, s_data_proceed, logger, config, merged_config, current_url=page.url)
                _wait_after_selector(page, s_data_proceed, "wait_for_selector_after", 0.2)
            cart_already_handled = True
        
        # --- LOGIQUE CLASSIQUE (sans gestion intelligente) ---
        else:
            for i, url in enumerate(urls):
                _check_pause(merged_config, logger)
                logger.write("INFO", f"Navigation vers produit {i+1}/{len(urls)}: {url}", "CYAN")
                _wait_before_goto(merged_config, navigation_state)
                # #6 - Exponential backoff : retry navigation en cas d'erreur reseau
                _goto_timeout = _get_global_timeout("page_goto_timeout_ms", 60000)
                try:
                    retry_with_backoff(
                        lambda: page.goto(url, timeout=_goto_timeout),
                        max_attempts=3, base_delay=2.0, max_delay=15.0,
                        logger=logger, context=f"navigation produit {i+1}",
                    )
                except Exception as _nav_err:
                    logger.write("ERR", f"Navigation impossible apres 3 tentatives: {_nav_err}", "RED")
                    return False
                _record_after_goto(navigation_state)
                page.wait_for_load_state("domcontentloaded")  # OPTIMISATION
                if not _check_and_handle_challenge(page, logger, config):
                    return False
                # --- LOGIQUE D'ATTENTE AVANT ACHAT ---
                pre_purchase_wait_config = exec_settings.get("pre_purchase_wait", {})
                if pre_purchase_wait_config.get("enabled", False):
                    wait_selector = pre_purchase_wait_config.get("wait_for_selector")
                    timeout_wait = pre_purchase_wait_config.get("timeout_seconds", 3600)
                    if wait_selector:
                        logger.write("WAIT", f"Attente de la disponibilité du produit", "YELLOW")
                        try:
                            element_to_wait_for = page.locator(wait_selector).first
                            element_to_wait_for.wait_for(state="visible", timeout=timeout_wait * 1000)
                            element_to_wait_for.wait_for(state="enabled", timeout=timeout_wait * 1000)
                            logger.write("OK", "Produit disponible !", "GREEN")
                        except CheckoutTimeoutError as e:
                            logger.write("ERR", f"Timeout produit non dispo : {e}", "RED")
                            take_process_screenshot(page, pm, site_name, "fail_pre_purchase_wait", logger, merged_config)
                            return False

                s_data = sel.get(add_to_cart_step, {})
                cart_verif_classic = exec_settings.get("cart_verification", {})
                wait_before_sec = float(s_data.get("wait_before", 1.0))
                if wait_before_sec > 0:
                    time.sleep(wait_before_sec)
                cart_drawer_sel = cart_verif_classic.get("cart_drawer_selector")
                drawer_timeout_ms = int(cart_verif_classic.get("cart_drawer_visible_timeout_ms", 6000))
                add_max_retries = int(cart_verif_classic.get("add_to_cart_max_retries", 2))
                cart_drawer_optional_cl = cart_verif_classic.get("cart_drawer_optional", False)
                
                # OPTIMISATION: Skip tiroir panier en mobile
                is_mobile = merged_config.get('_is_mobile', False)
                cart_drawer_config = merged_config.get("speed_profile_data", {}).get("cart_drawer", {})
                if is_mobile and cart_drawer_config.get("skip_on_mobile", True):
                    cart_drawer_optional_cl = True
                    drawer_timeout_ms = cart_drawer_config.get("drawer_timeout_ms_mobile", 1000)
                
                if not cart_drawer_sel:
                    drawer_selectors_cl = []
                elif isinstance(cart_drawer_sel, str):
                    drawer_selectors_cl = [cart_drawer_sel]
                else:
                    drawer_selectors_cl = list(cart_drawer_sel)
                add_ok_cl = False
                for add_attempt in range(1 + add_max_retries):
                    logger.write("GO", f"Click {add_to_cart_step}" + (f" (essai {add_attempt + 1}/{1 + add_max_retries})" if 1 + add_max_retries > 1 else ""), "CYAN")
                    human_click(page, s_data, logger, config, merged_config, current_url=url)
                    
                    # OPTIMISATION: Si pas de sélecteurs de tiroir OU tiroir optionnel, skip l'attente
                    if not drawer_selectors_cl or cart_drawer_optional_cl:
                        time.sleep(max(0.3, wait_after_add_to_cart))
                        logger.write("OK", "Clic effectue" + (" (tiroir optionnel)" if cart_drawer_optional_cl and drawer_selectors_cl else ""), "GREEN")
                        add_ok_cl = True
                        break
                    
                    # Attendre le tiroir seulement si requis
                    time.sleep(0.3)
                    drawer_appeared = False
                    for dr_sel in drawer_selectors_cl:
                        try:
                            page.wait_for_selector(dr_sel, state="visible", timeout=drawer_timeout_ms)
                            drawer_appeared = True
                            break
                        except CheckoutTimeoutError:
                            continue
                    if drawer_appeared:
                        add_ok_cl = True
                        logger.write("OK", "Tiroir panier apparu", "GREEN")
                        break
                    # Diagnostic si tiroir non trouvé
                    if add_attempt < add_max_retries:
                        logger.write("..", "Tiroir panier non apparu, nouvel essai ajout au panier...", "YELLOW")
                        time.sleep(0.5)
                    else:
                        logger.write("WARN", "Tiroir panier non detecte apres tous les essais", "YELLOW")
                if add_ok_cl:
                    time.sleep(max(0.2, wait_after_add_to_cart))
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
            
            cart_url = f"https://{site_name}.com/cart"
            logger.write("INFO", f"Navigation vers la page panier : {cart_url}", "CYAN")
            _wait_before_goto(merged_config, navigation_state)
            page.goto(cart_url, timeout=_get_global_timeout("page_goto_timeout_ms", 60000))
            _record_after_goto(navigation_state)
            page.wait_for_load_state("domcontentloaded")  # OPTIMISATION: plus rapide que networkidle
            if not _check_and_handle_challenge(page, logger, config):
                return False
            if proceed_to_checkout_step:
                logger.write("GO", f"Click {proceed_to_checkout_step} pour finaliser le panier", "CYAN")
                s_data_proceed = sel.get(proceed_to_checkout_step, {})
                human_click(page, s_data_proceed, logger, config, merged_config, current_url=page.url)
                _wait_after_selector(page, s_data_proceed, "wait_for_selector_after", 0.2)

    # --- MODE UNIVERSEL : utiliser la boucle SPA au lieu des phases statiques ---
    if _is_universal_mode:
        supervised = config.get("settings", {}).get("supervised_mode", False)
        if supervised:
            try:
                from supervised_mode import SupervisedSession, run_supervised_checkout
                session = SupervisedSession(page, config, {**ident, **pay}, logger)
                session.inject_supervised_script()
                logger.write("INFO", "Mode supervise active - vous pouvez corriger les champs en temps reel", "CYAN")
                result = run_supervised_checkout(page, config, {**ident, **pay}, logger)
                # Sauvegarder la config amelioree
                if session.corrections:
                    from supervised_mode import merge_supervised_corrections
                    improved = merge_supervised_corrections(config, session.corrections, site_domain)
                    try:
                        from universal_checkout import save_runtime_config
                        save_runtime_config(improved, site_domain, quality_score=90)
                        logger.write("OK", f"{len(session.corrections)} corrections apprises et sauvegardees", "GREEN")
                    except Exception:
                        pass
                return result
            except ImportError:
                logger.write("WARN", "Module supervised_mode non disponible, fallback universel", "YELLOW")
        try:
            from universal_checkout import run_universal_checkout_loop
            logger.write("===", "DEMARRAGE BOUCLE UNIVERSELLE (SPA)", "MAGENTA")
            profile_data = {**ident, **pay}
            result = run_universal_checkout_loop(page, config, profile_data, logger)
            if result:
                logger.write("OK", "Checkout universel termine avec succes", "GREEN")
                # Sauvegarder la config auto-generee pour reutilisation
                try:
                    from universal_checkout import save_runtime_config
                    save_runtime_config(config, site_domain, quality_score=70)
                except Exception:
                    pass
            return result
        except ImportError:
            logger.write("WARN", "Module universal_checkout non disponible, fallback vers boucle classique", "YELLOW")
        except Exception as e:
            logger.write("WARN", f"Erreur boucle universelle : {e}, fallback vers boucle classique", "YELLOW")

    phases_to_skip = get_phases_to_skip(config)
    checkout_method_pref = config.get("settings", {}).get("checkout_method_preference")

    # Compter les phases actives pour détecter la dernière (mode test)
    all_phases = get_phases_order(config)
    active_phases = [p for p in all_phases if p not in phases_to_skip]
    total_active_phases = len(active_phases)

    # #60 - Flux de phases par plateforme : adapter les comportements selon la plateforme detectee
    _platform = config.get("_detected_platform", "")
    if _platform:
        _platform_behaviors = {
            "shopify": {"detect_phase_dynamically": True, "phase_5_skip_reload": True, "phase_5_initial_wait_sec": 3},
            "prestashop": {"detect_phase_dynamically": False, "phase_5_skip_reload": False},
            "woocommerce": {"detect_phase_dynamically": True, "phase_5_skip_reload": True, "phase_5_initial_wait_sec": 2},
            "magento": {"detect_phase_dynamically": True, "phase_5_skip_reload": False},
            "bigcommerce": {"detect_phase_dynamically": True, "phase_5_skip_reload": True},
        }
        _pb = _platform_behaviors.get(_platform, {})
        for k, v in _pb.items():
            if k not in exec_settings or exec_settings[k] == exec_settings.get(f"_default_{k}"):
                exec_settings[k] = v
        if _pb:
            logger.write("INFO", f"Plateforme {_platform}: comportements adaptes ({', '.join(f'{k}={v}' for k,v in _pb.items())})", "CYAN")

    phase_idx = 0
    while phase_idx < len(all_phases):
        phase = all_phases[phase_idx]
        # Vérification pause au début de chaque phase
        _check_pause(merged_config, logger)

        # #49 - TimeoutBudget : verifier le budget temps restant
        _budget = config.get("_timeout_budget")
        if _budget and _budget.is_expired():
            logger.write("BUDGET", "Budget temps ecoule, abandon du checkout", "RED")
            return False

        # #26 - HumanizedTiming : pause inter-phase realiste
        _htiming = config.get("_humanized_timing")
        if _htiming and phase_idx > 0:
            _inter_pause = _htiming.inter_phase_pause()
            time.sleep(_inter_pause / 1000.0)

        # #7 - Verifier que la page est vivante au debut de chaque phase
        try:
            if not check_page_alive(page):
                logger.write("WARN", f"Page non responsive avant {phase}, tentative recovery", "YELLOW")
                from checkout.robustness import check_page_alive_with_recovery
                check_page_alive_with_recovery(page, page.url or "", logger=logger)
        except Exception:
            pass

        # #27 - Verifier absence de challenge anti-bot entre les phases
        try:
            _ab = check_antibot_challenge(page, logger=logger)
            if _ab:
                logger.write("WARN", f"Challenge {_ab['provider']} detecte avant {phase}", "YELLOW")
                wait_for_antibot_resolution(page, timeout_sec=45, logger=logger)
        except Exception:
            pass

        # #28 - Cookie consent : fermer le bandeau cookies s'il reapparait
        try:
            dismiss_cookie_consent(page, logger=logger)
        except Exception:
            pass

        # #8 - Circuit breaker : verifier si le circuit est ouvert (trop d'echecs)
        _cb = config.get("_circuit_breaker")
        if _cb and not _cb.can_proceed():
            logger.write("CIRCUIT", "Circuit ouvert, abandon du checkout", "RED")
            return False

        # #12 - Sauvegarder l'etat pour recovery potentielle
        _ckstate = config.get("_checkout_state")
        if _ckstate:
            _ckstate.update_from_page(page, phase_idx)

        # #34 - Funnel analytics : enregistrer le debut de la phase
        _analytics = config.get("_analytics")
        if _analytics:
            _analytics.record_phase_start(phase)

        # #47 - Memory management : gc.collect() entre les phases
        _mem_mgr = config.get("_memory_manager")
        if _mem_mgr and phase_idx > 0:
            _mem_mgr.collect_between_phases(phase_name=phase, logger=logger)
            if _mem_mgr.should_restart:
                logger.write("MEM", "Memoire critique, arret recommande", "RED")

        # #19 - Frame cache : invalider au changement de phase
        _fc = config.get("_frame_cache")
        if _fc:
            _fc.invalidate_phase()

        # #10 - OTP : detecter si la page demande un code OTP (3DS, SMS)
        try:
            if detect_otp_page(page):
                logger.write("OTP", "Page OTP detectee, mode supervise", "YELLOW")
                _otp_code = wait_for_otp_supervised(timeout_seconds=120, logger=logger)
                if _otp_code:
                    inject_otp_code(page, _otp_code, logger=logger)
                    time.sleep(2)
        except Exception:
            pass

        # #24 - Payment tokens : verifier la validite avant la phase paiement
        if phase in ("paiement", "payment", "pay"):
            try:
                if not check_payment_token_validity(page, logger=logger):
                    refresh_payment_session(page, config, logger=logger)
            except Exception:
                pass

        # #18 - Prefetch : verifier les selecteurs de la phase suivante en background
        _prefetch_thread = None
        _prefetch_results = None
        if phase_idx + 1 < len(active_phases):
            try:
                _next_phase = active_phases[phase_idx + 1]
                _next_steps = get_phase_steps(config, _next_phase)
                if _next_steps:
                    _prefetch_thread, _prefetch_results = start_prefetch(page, _next_steps)
            except Exception:
                pass

        if phase in phases_to_skip:
            logger.write("SKIP", f"Phase '{phase}' sautée par la méthode de checkout '{checkout_method_pref}'.", "YELLOW")
            phase_idx += 1
            continue

        if should_skip_cart_phase(phase, cart_phase_name, len(urls), cart_already_handled):
            logger.write("SKIP", f"Phase '{phase}' déjà gérée (panier + checkout).", "YELLOW")
            phase_idx += 1
            continue

        # Chantier 3: Check 'when' condition on phase
        _phase_config = config.get("injection_phases_config", {}).get(phase, {})
        _when_cond = _phase_config.get("when")
        if _when_cond:
            try:
                from config.condition_evaluator import ConditionEvaluator
                if not ConditionEvaluator().evaluate(_when_cond, page, pm.data):
                    logger.write("SKIP", f"Phase '{phase}' condition 'when' non remplie", "YELLOW")
                    phase_idx += 1
                    continue
            except Exception as _cond_err:
                _logger.debug(f"Condition evaluation error for {phase}: {_cond_err}")

        # Détection dynamique : si la phase attendue n'a pas ses éléments, chercher si on est sur une phase ultérieure (cookies, redirect)
        detect_dynamic = exec_settings.get("detect_phase_dynamically", False)
        if detect_dynamic:
            detected = detect_visible_phase(page, config, phase_idx, merged_config)
            if detected:
                detected_phase, detected_idx = detected
                if detected_idx > phase_idx:
                    for skip_i in range(phase_idx, detected_idx):
                        skip_phase_name = all_phases[skip_i]
                        if skip_phase_name not in phases_to_skip:
                            logger.write("SKIP", f"Phase '{skip_phase_name}' sautée (page en avance, éléments phase '{detected_phase}' détectés)", "CYAN")
                    phase = detected_phase
                    phase_idx = detected_idx
                    logger.write("INFO", f"Détection dynamique : phase courante = {phase.upper()}", "CYAN")

        # #21 - Detecter le pays depuis le formulaire si pas encore fait
        if not config.get("_detected_country") and phase in ("adresse", "address", "livraison", "shipping", "billing"):
            try:
                _dc = detect_selected_country(page)
                if _dc:
                    config["_detected_country"] = _dc
                    _engine_logger.debug("Country detected from form: %s", _dc)
            except Exception:
                pass

        logger.write("===", f"PHASE {phase.upper()}", "YELLOW")
        if merged_config.get("_verbose"):
            logger.write("DBG", f"URL courante : {page.url}", "CYAN")
            phase_steps = get_phase_steps(config, phase)
            logger.write("DBG", f"Steps à traiter ({len(phase_steps)}) : {phase_steps}", "CYAN")
            # --- PRE-FLIGHT DOM DUMP : log tous les éléments HTML, iframes, scripts, formulaires ---
            try:
                dom_dump = page.evaluate("""() => {
                    const result = { forms: [], iframes: [], scripts: [], inputs: [], buttons: [], selects: [], links_with_svg: [], modals: [], interesting: [] };
                    // Formulaires
                    document.querySelectorAll('form').forEach((f, i) => {
                        result.forms.push({ idx: i, action: (f.action||'').slice(0,120), method: f.method, id: f.id, class: f.className.slice(0,80) });
                    });
                    // Iframes
                    document.querySelectorAll('iframe').forEach((f, i) => {
                        result.iframes.push({ idx: i, src: (f.src||'').slice(0,150), id: f.id, name: f.name, width: f.width, height: f.height });
                    });
                    // Scripts (externes uniquement)
                    document.querySelectorAll('script[src]').forEach((s, i) => {
                        if (i < 20) result.scripts.push({ src: (s.src||'').slice(0,150) });
                    });
                    // Inputs
                    document.querySelectorAll('input, textarea').forEach((el, i) => {
                        if (i < 40) result.inputs.push({
                            tag: el.tagName, type: el.type||'', name: el.name||'', id: el.id||'',
                            placeholder: (el.placeholder||'').slice(0,50), class: (el.className||'').slice(0,60),
                            value: (el.value||'').slice(0,30), visible: el.offsetParent !== null
                        });
                    });
                    // Boutons
                    document.querySelectorAll('button, input[type="submit"], input[type="button"], a[role="button"]').forEach((el, i) => {
                        if (i < 30) result.buttons.push({
                            tag: el.tagName, type: el.type||'', id: el.id||'',
                            text: (el.textContent||'').trim().slice(0,60), class: (el.className||'').slice(0,60),
                            href: el.href ? el.href.slice(0,80) : undefined, visible: el.offsetParent !== null
                        });
                    });
                    // Selects
                    document.querySelectorAll('select').forEach((el, i) => {
                        const opts = Array.from(el.options).slice(0,5).map(o => o.text.slice(0,30));
                        if (i < 15) result.selects.push({ name: el.name, id: el.id, options_count: el.options.length, first_opts: opts });
                    });
                    // Liens avec SVG (icones cliquables type crayon)
                    document.querySelectorAll('a:has(svg), button:has(svg)').forEach((el, i) => {
                        if (i < 10) result.links_with_svg.push({
                            tag: el.tagName, href: (el.href||'').slice(0,80), class: (el.className||'').slice(0,60),
                            text: (el.textContent||'').trim().slice(0,40), svg_class: el.querySelector('svg') ? (el.querySelector('svg').getAttribute('class')||'') : ''
                        });
                    });
                    // Modals / dialogs
                    document.querySelectorAll('[role="dialog"], .modal, [class*="modal"], [class*="popup"], [class*="overlay"]').forEach((el, i) => {
                        if (i < 10) result.modals.push({
                            tag: el.tagName, id: el.id, class: (el.className||'').slice(0,80),
                            visible: el.offsetParent !== null || getComputedStyle(el).display !== 'none',
                            text_preview: (el.textContent||'').trim().slice(0,100)
                        });
                    });
                    // Éléments intéressants (montants, prix, totaux)
                    document.querySelectorAll('[class*="amount"], [class*="price"], [class*="total"], [class*="donation"]').forEach((el, i) => {
                        if (i < 15) result.interesting.push({
                            tag: el.tagName, class: (el.className||'').slice(0,80),
                            text: (el.textContent||'').trim().slice(0,60), id: el.id||''
                        });
                    });
                    return result;
                }""")
                logger.write("DBG", f"=== PRE-FLIGHT DOM DUMP ({phase.upper()}) ===", "MAGENTA")
                if dom_dump.get("forms"):
                    logger.write("DBG", f"  FORMS ({len(dom_dump['forms'])}):", "CYAN")
                    for f in dom_dump["forms"]:
                        logger.write("DBG", f"    [{f['idx']}] action={f['action']} method={f['method']} id={f['id']} class={f['class']}", "CYAN")
                if dom_dump.get("iframes"):
                    logger.write("DBG", f"  IFRAMES ({len(dom_dump['iframes'])}):", "CYAN")
                    for f in dom_dump["iframes"]:
                        logger.write("DBG", f"    [{f['idx']}] src={f['src']} id={f['id']} name={f['name']} {f['width']}x{f['height']}", "CYAN")
                if dom_dump.get("scripts"):
                    logger.write("DBG", f"  SCRIPTS externes ({len(dom_dump['scripts'])}):", "CYAN")
                    for s in dom_dump["scripts"][:10]:
                        logger.write("DBG", f"    {s['src']}", "CYAN")
                if dom_dump.get("inputs"):
                    logger.write("DBG", f"  INPUTS ({len(dom_dump['inputs'])}):", "CYAN")
                    for el in dom_dump["inputs"]:
                        vis = "V" if el.get("visible") else "H"
                        logger.write("DBG", f"    [{vis}] <{el['tag']}> type={el['type']} name={el['name']} id={el['id']} placeholder={el['placeholder']} class={el['class']}", "CYAN")
                if dom_dump.get("buttons"):
                    logger.write("DBG", f"  BUTTONS ({len(dom_dump['buttons'])}):", "CYAN")
                    for el in dom_dump["buttons"]:
                        vis = "V" if el.get("visible") else "H"
                        logger.write("DBG", f"    [{vis}] <{el['tag']}> text='{el['text']}' id={el['id']} class={el['class']}", "CYAN")
                if dom_dump.get("selects"):
                    logger.write("DBG", f"  SELECTS ({len(dom_dump['selects'])}):", "CYAN")
                    for el in dom_dump["selects"]:
                        logger.write("DBG", f"    name={el['name']} id={el['id']} options={el['options_count']} first={el['first_opts']}", "CYAN")
                if dom_dump.get("links_with_svg"):
                    logger.write("DBG", f"  LINKS/BUTTONS avec SVG ({len(dom_dump['links_with_svg'])}):", "CYAN")
                    for el in dom_dump["links_with_svg"]:
                        logger.write("DBG", f"    <{el['tag']}> href={el['href']} text='{el['text']}' svg_class={el['svg_class']} class={el['class']}", "CYAN")
                if dom_dump.get("modals"):
                    logger.write("DBG", f"  MODALS/DIALOGS ({len(dom_dump['modals'])}):", "CYAN")
                    for el in dom_dump["modals"]:
                        vis = "VISIBLE" if el.get("visible") else "HIDDEN"
                        logger.write("DBG", f"    [{vis}] <{el['tag']}> id={el['id']} class={el['class']} text={el['text_preview'][:60]}", "CYAN")
                if dom_dump.get("interesting"):
                    logger.write("DBG", f"  ELEMENTS INTERESSANTS - amount/price/total/donation ({len(dom_dump['interesting'])}):", "CYAN")
                    for el in dom_dump["interesting"]:
                        logger.write("DBG", f"    <{el['tag']}> class={el['class']} text='{el['text']}' id={el['id']}", "CYAN")
                logger.write("DBG", f"=== FIN PRE-FLIGHT DOM DUMP ===", "MAGENTA")
            except Exception as e:
                logger.write("WARN", f"Pre-Flight DOM dump erreur: {e}", "YELLOW")

        pause_between = merged_config.get("engine_settings", {}).get("pause_between_phases", False)
        if pause_between:
            try:
                input("\n  >> Pause avant la phase. Appuyez sur Entrée pour continuer... ")
            except (EOFError, KeyboardInterrupt):
                pass
        
        # Attendre que les éléments de la phase soient prêts (incl. phase_1 : popup, ajouter au panier, etc.)
        if True:
            logger.write("..", f"Attente contenu prêt pour {phase}", "YELLOW")
            phase_ready_timeout = exec_settings.get("phase_ready_timeout_ms", 15000)
            steps = get_phase_steps(config, phase)
            
            # Récupérer aussi les steps du paiement si c'est une phase de paiement
            payment_method = get_payment_method_for_phase(config, phase)
            if payment_method:
                payment_steps = payment_method.get("steps", [])
                steps = payment_steps if payment_steps else steps
            
            # Phase paiement (Payline/Mollie/Stripe) : pas de reload (iframe charge asynchrone), attente explicite iframe
            is_payment_phase = phase in ("phase_5", "phase_payment") or (payment_method is not None)
            payment_phase_timeout = exec_settings.get("phase_5_ready_timeout_ms", phase_ready_timeout)
            allow_reload = not (is_payment_phase and exec_settings.get("phase_5_skip_reload", False))
            if is_payment_phase:
                # #23 - Strategie par PSP : adapter les timeouts et delais selon le PSP detecte
                _detected_psp = config.get("_detected_psp", "")
                _psp_config = config.get("_psp_config", {})
                if _detected_psp and _psp_config:
                    psp_iframe_wait = _psp_config.get("iframe_wait_ms", payment_phase_timeout)
                    psp_fill_delay = _psp_config.get("field_fill_delay_ms", 100)
                    payment_phase_timeout = max(payment_phase_timeout, psp_iframe_wait)
                    merged_config.setdefault("typing_behavior", {})["delay_min_ms"] = max(psp_fill_delay - 20, 30)
                    merged_config["typing_behavior"]["delay_max_ms"] = psp_fill_delay + 50
                    logger.write("PSP", f"Timeouts adaptes pour {_detected_psp}: iframe={psp_iframe_wait}ms, fill_delay={psp_fill_delay}ms", "CYAN")

                # #65 - Payment method auto-selection : selectionner carte si pas deja fait
                try:
                    if _select_payment_method is not None:
                        _selected = _select_payment_method(page, config, logger=logger)
                        if _selected:
                            config["_selected_payment_method"] = _selected
                            time.sleep(1.0)  # Laisser le formulaire se charger
                except Exception as _pm_err:
                    logger.write("WARN", f"Payment method selection error: {_pm_err}", "YELLOW")

                # #56 - Verification prix avant paiement
                try:
                    _price_result = verify_price_before_payment(page, config, logger=logger)
                    if not _price_result["ok"]:
                        logger.write("PRICE", f"ALERTE PRIX: {_price_result['reason']}", "RED")
                        if config.get("settings", {}).get("abort_on_price_mismatch", False):
                            logger.write("PRICE", "Abandon checkout (abort_on_price_mismatch=True)", "RED")
                            take_process_screenshot(page, pm, site_name, "price_mismatch", logger, merged_config)
                            return False
                except Exception as _price_err:
                    logger.write("WARN", f"Price verification error: {_price_err}", "YELLOW")

                # #69 - PrestaShop CGV : cocher les conditions generales avant paiement
                _platform_handler = config.get("_platform_handler")
                if _platform_handler and config.get("_detected_platform") == "prestashop":
                    try:
                        _platform_handler.handle_cgv_checkbox()
                    except Exception:
                        pass

                iframe_wait_sel = exec_settings.get("phase_5_iframe_wait_selector", "")
                if iframe_wait_sel:
                    logger.write("..", "Attente iframe paiement (explicite)...", "YELLOW")
                    try:
                        page.wait_for_selector(iframe_wait_sel, state="attached", timeout=payment_phase_timeout)
                        logger.write("OK", "Iframe paiement détectée", "GREEN")
                    except (IframeNotFoundError, CheckoutTimeoutError) as e:
                        logger.write("WARN", f"Timeout attente iframe: {e}", "YELLOW")
                elif exec_settings.get("phase_5_initial_wait_sec", 0):
                    wait_sec = float(exec_settings["phase_5_initial_wait_sec"])
                    logger.write("..", f"Attente iframe paiement ({wait_sec}s)...", "YELLOW")
                    time.sleep(wait_sec)

                # #64 - Iframe orchestration : detecter le layout PSP pour auto-fill
                try:
                    _psp_layout_name, _psp_layout = detect_psp_iframe_layout(page, logger=logger)
                    if _psp_layout:
                        merged_config["_psp_iframe_layout"] = _psp_layout
                        merged_config["_psp_iframe_layout_name"] = _psp_layout_name
                except Exception:
                    pass

            ready_timeout = payment_phase_timeout if is_payment_phase else phase_ready_timeout
            
            # Attendre que la page soit chargée (load ou domcontentloaded) avant de vérifier les éléments (toutes phases, y compris phase 1)
            load_state = exec_settings.get("phase_wait_load_state", "domcontentloaded")
            try:
                page.wait_for_load_state(load_state, timeout=min(10000, phase_ready_timeout))
            except Exception:
                pass

            # Utiliser la nouvelle fonction d'attente intelligente
            if not wait_for_phase_elements_ready(page, steps, sel, logger, ready_timeout, allow_reload=allow_reload, merged_config=merged_config):
                # Fallback : attendre le chargement réseau
                try:
                    page.wait_for_load_state("domcontentloaded", timeout=phase_ready_timeout)  # OPTIMISATION
                    logger.write("OK", "Page chargée (fallback)", "GREEN")
                except Exception as e:
                    logger.write("WARN", f"Timeout page ready : {e}", "YELLOW")
        
        # Vérification pause après chargement de la phase
        _check_pause(merged_config, logger)
        
        # --- VÉRIFICATION ERREURS AVANT PHASE (ex: produit épuisé) ---
        error_msg = check_for_errors(page, config, logger, "before_phase")
        if error_msg:
            logger.write("FATAL", f"Erreur détectée avant {phase}: {error_msg}", "RED")
            take_process_screenshot(page, pm, site_name, f"error_{phase}_before", logger, merged_config)
            return False
        
        # --- CHECKOUT METHODS ---
        method_to_execute = get_checkout_method_for_phase(config, phase)
        if method_to_execute:
            logger.write("===", f"APPLICATION CHECKOUT : {checkout_method_pref}", "MAGENTA")
            checkout_steps = method_to_execute.get("steps", [])
            
            # Si la méthode n'a pas d'étapes (ex: 'guest'), on ne fait rien et on continue
            if not checkout_steps:
                logger.write("INFO", "Mode 'guest' sélectionné, passage au remplissage standard.", "CYAN")
            else:
                # Sinon, on exécute les clics (ex: 'shop_pay', 'paypal')
                for step_name in checkout_steps:
                    s_data = sel.get(step_name, {})
                    if not human_click(page, s_data, logger, config, merged_config):
                        return False # Arrêt si le clic échoue
                phase_idx += 1
                continue  # chemin exclusif

        phase_active_rules = set()
        steps = get_phase_steps(config, phase)
        filled_fields_in_phase = []

        # ===== DEBUG PHASE =====
        logger.write("===", f"[DEBUG] PHASE '{phase}' | steps={steps} | page_url={page.url[:100]}", "MAGENTA")
        _logger.debug(f"=== PHASE={phase} steps={steps} url={page.url[:100]}")
        # Dump page structure: iframes, buttons, inputs
        try:
            _dump = page.evaluate("""() => {
                const result = {iframes: [], buttons: [], inputs: [], paypal: []};
                document.querySelectorAll('iframe').forEach((f, i) => {
                    result.iframes.push({i, src: (f.src||'').substring(0,120), id: f.id, name: f.name, w: f.offsetWidth, h: f.offsetHeight});
                });
                document.querySelectorAll('button, [role=button], input[type=submit], a[class*=btn]').forEach((b, i) => {
                    if (i < 15) result.buttons.push({tag: b.tagName, text: (b.textContent||'').trim().substring(0,50), cls: (b.className||'').substring(0,60), visible: b.offsetParent !== null});
                });
                document.querySelectorAll('input[type=text], input[type=number], input[type=tel], input[type=email], input[name]').forEach((inp, i) => {
                    if (i < 15) result.inputs.push({name: inp.name, type: inp.type, ph: (inp.placeholder||'').substring(0,40), visible: inp.offsetParent !== null});
                });
                document.querySelectorAll('[data-funding], [class*=paypal], [id*=paypal]').forEach((p, i) => {
                    if (i < 10) result.paypal.push({tag: p.tagName, id: p.id, cls: (p.className||'').substring(0,60), funding: p.dataset?.funding || ''});
                });
                return result;
            }""")
            _logger.debug(f"PAGE-DUMP iframes={_dump.get('iframes', [])}")
            _logger.debug(f"PAGE-DUMP buttons={_dump.get('buttons', [])}")
            _logger.debug(f"PAGE-DUMP inputs={_dump.get('inputs', [])}")
            _logger.debug(f"PAGE-DUMP paypal={_dump.get('paypal', [])}")
            logger.write("DBG", f"[PAGE] iframes={len(_dump.get('iframes',[]))} buttons={len(_dump.get('buttons',[]))} inputs={len(_dump.get('inputs',[]))} paypal={len(_dump.get('paypal',[]))}", "CYAN")
        except Exception as _de:
            _logger.debug(f"PAGE-DUMP error: {_de}")
        # Debug Playwright frames (accès cross-origin) + dump inputs des iframes PayPal card
        try:
            _pw_frames = page.frames
            _logger.debug(f"PLAYWRIGHT-FRAMES total={len(_pw_frames)}")
            for _fi, _fr in enumerate(_pw_frames):
                _fr_url = _fr.url[:100] if _fr.url else "(empty)"
                _fr_name = _fr.name or "(no name)"
                _logger.debug(f"  frame[{_fi}] name='{_fr_name}' url={_fr_url}")
                # Dump inputs des iframes PayPal card-fields
                if "card-field" in _fr_url or "card_form" in (_fr_name or ""):
                    try:
                        _inputs = _fr.evaluate("""() => {
                            var result = [];
                            document.querySelectorAll('input, select, textarea, button').forEach(function(el, i) {
                                if (i < 20) result.push({
                                    tag: el.tagName,
                                    name: el.name || '',
                                    id: el.id || '',
                                    type: el.type || '',
                                    ph: (el.placeholder || '').substring(0, 40),
                                    cls: (el.className || '').substring(0, 60),
                                    aria: el.getAttribute('aria-label') || '',
                                    auto: el.getAttribute('autocomplete') || '',
                                    visible: el.offsetParent !== null
                                });
                            });
                            return result;
                        }""")
                        _logger.debug(f"  IFRAME-DUMP frame[{_fi}] inputs={_inputs}")
                    except Exception as _id_err:
                        _logger.debug(f"  IFRAME-DUMP frame[{_fi}] error: {_id_err}")
        except Exception as _fe:
            _logger.debug(f"PLAYWRIGHT-FRAMES error: {_fe}")

        # Appliquer les regles logiques liees aux champs (ex: write_message pour donation_message)
        logic_rules = config.get("logic_rules", {})
        for step_name in steps:
            _check_pause(merged_config, logger)
            s_data = sel.get(step_name, {})
            rule_name = s_data.get("linked_to_rule")
            if rule_name and rule_name in logic_rules and rule_name not in phase_active_rules:
                handle_logic_step(page, config, ident, rule_name, logger, phase_active_rules, merged_config)
        
        # --- LIVRAISON ---
        method_to_execute = get_shipping_method_for_phase(config, phase)
        # #58 - Selection methode de livraison generique (fallback si pas de config explicite)
        if not method_to_execute and phase in ("phase_3", "phase_shipping", "phase_livraison"):
            try:
                if select_shipping_method(page, config, logger=logger):
                    logger.write("SHIP", "Methode de livraison selectionnee (auto-detect)", "GREEN")
            except Exception as _ship_err:
                logger.write("WARN", f"Auto-select shipping error: {_ship_err}", "YELLOW")
        if method_to_execute:
            logger.write("===", f"APPLICATION LIVRAISON : {config.get('settings', {}).get('shipping_method_preference', '')}", "MAGENTA")
            all_steps_succeeded = True
            shipping_steps = method_to_execute.get("steps", [])
            strategy_config = method_to_execute.get("pickup_point_strategy")
            for step_name in shipping_steps:
                s_data = sel.get(step_name, {})
                is_open_map = strategy_config and step_name == strategy_config.get("open_map_step_name") if strategy_config else False
                if not s_data:
                    continue
                if is_open_map:
                    # Vérifier si le point relais est déjà configuré (texte "Changer de point..." visible)
                    try:
                        _pickup_already_selected = page.evaluate("""() => {
                            const bodyText = (document.body.innerText || '').toLowerCase();
                            // Indicateurs fiables : "changer de point relais/retrait", "modifier le point...", etc.
                            const changePatterns = [
                                'changer de point de retrait',
                                'changer de point relais',
                                'changer le point de retrait',
                                'changer le point relais', 
                                'modifier le point de retrait',
                                'modifier le point relais',
                                'modifier votre point de retrait',
                                'modifier votre point relais',
                                'change pickup point',
                                'edit pickup point'
                            ];
                            for (const pattern of changePatterns) {
                                if (bodyText.includes(pattern)) {
                                    // Extraire le nom du point sélectionné si possible
                                    var pointName = null;
                                    // Mots à exclure (prix, livraison, etc.)
                                    var excludeWords = ['gratuit', 'free', 'offert', 'livraison', 'expédition', 
                                                        'chronopost', 'colissimo', 'mondial relay', 'pickup',
                                                        'horaires', 'horaire', 'ouverture', 'fermé', 'total'];
                                    // Chercher un élément avec le nom du point (souvent dans un <strong> près du bouton "Changer")
                                    var strongs = document.querySelectorAll('strong');
                                    for (var s of strongs) {
                                        var text = (s.textContent || '').trim();
                                        var textLower = text.toLowerCase();
                                        // Exclure les prix et textes génériques
                                        if (text && !text.includes('€') && text.length > 2 && text.length < 50) {
                                            // Vérifier que ce n'est pas un mot exclu
                                            var isExcluded = excludeWords.some(w => textLower === w || textLower.includes(w + ' '));
                                            if (!isExcluded && !/^\\d/.test(text)) {  // Exclure aussi les textes commençant par un chiffre
                                                pointName = text;
                                                break;
                                            }
                                        }
                                    }
                                    return {alreadySelected: true, indicator: pattern, pointName: pointName};
                                }
                            }
                            return {alreadySelected: false};
                        }""")
                        if _pickup_already_selected and _pickup_already_selected.get("alreadySelected"):
                            current_point = _pickup_already_selected.get('pointName', '')
                            indicator = _pickup_already_selected.get('indicator', '')
                            
                            # Vérifier si le point actuel correspond à un des points préférés
                            preferred_names = strategy_config.get("preferred_names", [])
                            is_preferred_point = False
                            if current_point and preferred_names:
                                current_lower = current_point.lower()
                                for pref in preferred_names:
                                    if pref.lower() in current_lower or current_lower in pref.lower():
                                        is_preferred_point = True
                                        break
                            
                            if is_preferred_point:
                                # Le point actuel est le bon → sauter l'étape
                                logger.write("OK", f"Point relais préféré déjà sélectionné : {current_point}", "GREEN")
                                continue
                            elif preferred_names and current_point:
                                # Le point actuel n'est PAS le bon → on doit le changer
                                logger.write("INFO", f"Point actuel '{current_point}' ≠ préféré(s) {preferred_names}", "YELLOW")
                                logger.write("..", "Changement du point relais...", "CYAN")
                                # Cliquer sur "Changer de point de retrait" pour ouvrir la sélection
                                change_button_clicked = page.evaluate("""() => {
                                    const buttons = document.querySelectorAll('button, a, [role="button"]');
                                    for (const btn of buttons) {
                                        const text = (btn.textContent || '').toLowerCase();
                                        if (text.includes('changer') && (text.includes('point') || text.includes('retrait') || text.includes('relais'))) {
                                            btn.click();
                                            return true;
                                        }
                                    }
                                    return false;
                                }""")
                                if change_button_clicked:
                                    time.sleep(2)  # Attendre l'ouverture de la modale
                                    # CORRECTION: Appeler directement la sélection après avoir ouvert la modale
                                    if handle_pickup_point_selection(page, logger, strategy_config, merged_config=merged_config):
                                        logger.write("OK", "Point relais préféré sélectionné après changement", "GREEN")
                                        continue  # Passer à l'étape suivante
                                    else:
                                        logger.write("WARN", "Échec sélection point relais après changement", "YELLOW")
                                else:
                                    logger.write("WARN", "Bouton 'Changer' non trouvé, tentative sélection normale", "YELLOW")
                            else:
                                # Pas de préférence spécifique ou pas de nom détecté → accepter le point actuel
                                if current_point:
                                    logger.write("OK", f"Point relais déjà sélectionné : {current_point}", "GREEN")
                                else:
                                    logger.write("OK", f"Point relais déjà configuré", "GREEN")
                                continue
                    except (SelectorNotFound, CheckoutError) as e:
                        logger.write("..", f"Vérification point relais: {e}", "YELLOW")
                    
                    logger.write("..", "Tentative sélection point relais...", "CYAN")
                    selection_success = False
                    # Retry configurable : site > stratégie > global
                    pickup_max_retries = strategy_config.get("selection_max_retries", 
                                          merged_config.get("retry", {}).get("phase_max_attempts", 3))
                    for attempt in range(pickup_max_retries):
                        logger.write("GO", f"Click (livraison, {attempt + 1}/{pickup_max_retries}) : {step_name}", "CYAN")
                        if not human_click(page, s_data, logger, config, merged_config):
                            time.sleep(0.5)
                            continue
                        _wait_after_selector(page, s_data, "wait_for_selector_after", 0.3, merged_config=merged_config)
                        if handle_pickup_point_selection(page, logger, strategy_config, merged_config=merged_config):
                            selection_success = True
                            break
                        logger.write("WARN", f"Echec sélection point relais ({attempt + 1})", "YELLOW")
                    if not selection_success:
                        all_steps_succeeded = False
                else:
                    # Tenter le clic sur l'étape de livraison
                    logger.write("GO", f"Click (livraison) : {step_name}", "CYAN")
                    click_ok = human_click(page, s_data, logger, config, merged_config)
                    if not click_ok:
                        # Si le clic échoue, vérifier si c'est parce que l'élément n'existe pas (déjà configuré?)
                        sel_eff, _ = _effective_selectors(s_data, merged_config)
                        el = find_element(page, sel_eff, merged_config=merged_config)
                        if not el:
                            logger.write("WARN", f"Élément '{step_name}' non trouvé, peut-être déjà configuré", "YELLOW")
                            # Continuer au lieu d'échouer
                            continue
                        all_steps_succeeded = False
                        break
            if all_steps_succeeded:
                logger.write("OK", "Méthode de livraison appliquée", "GREEN")
                continue
            logger.write("KO", "Échec application livraison.", "RED")
            return False

        # --- PAIEMENT ---
        payment_method_to_execute = get_payment_method_for_phase(config, phase)
        if payment_method_to_execute:
            logger.write("===", f"APPLICATION PAIEMENT : {config.get('settings', {}).get('payment_method_preference', '')}", "MAGENTA")
            payment_steps = payment_method_to_execute.get("steps", [])
            steps = payment_steps

            if is_payment_click_only(config, payment_method_to_execute):
                for step_name in payment_steps:
                    s_data = sel.get(step_name, {})
                    if not human_click(page, s_data, logger, config, merged_config):
                        return False
                    _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                continue

        # REMPLISSAGE DES CHAMPS
        _phase_debug_filled = []
        _phase_debug_skipped = []
        _phase_debug_failed = []
        for step_name in steps:
            s_data = sel.get(step_name, {})
            # Debug TOUJOURS actif pour chaque step
            interaction = s_data.get("interaction", "input")
            _sel_main = s_data.get("selector", "")
            _sel_alts_count = len(s_data.get("selector_alt", []))
            _skip_nf = s_data.get("skip_if_not_found", False)
            logger.write("DBG", f"[STEP] '{step_name}' | phase={phase} | type={interaction} | sel='{_sel_main[:80]}' | alts={_sel_alts_count} | skip_not_found={_skip_nf}", "CYAN")
            _logger.debug(f"STEP={step_name} phase={phase} interaction={interaction} skip_nf={_skip_nf}")
            # Ne pas remplir seulement si le site a choisi une méthode non-guest (shop_pay, paypal, etc.)
            # Si checkout_method_pref est absent ou "guest", on remplit (dont PayTR qui n'a pas cette clé)
            if checkout_method_pref is not None and checkout_method_pref != "guest":
                continue

            # --- SKIP DIRECT : comparaison montant page vs test_amount (bypass logic_rules) ---
            if s_data.get("skip_if_page_amount_matches"):
                _skip_setting = s_data.get("skip_if_page_amount_matches_setting", "test_amount")
                _skip_expected = str(config.get("settings", {}).get(_skip_setting, "")).strip()
                if _skip_expected:
                    try:
                        _body = page.inner_text("body")
                        _amounts = re.findall(r'\$\s*([\d,]+(?:\.\d+)?)', _body)
                        if _amounts:
                            _page_int = _amounts[0].replace(",", "").split(".")[0]
                            if _page_int == _skip_expected:
                                logger.write("SKIP", f"{step_name} → montant page ${_amounts[0]} = {_skip_setting}={_skip_expected} (identique)", "GREEN")
                                continue
                            else:
                                logger.write("INFO", f"{step_name} → montant page ${_amounts[0]} ({_page_int}) ≠ {_skip_setting}={_skip_expected} → execution", "YELLOW")
                    except Exception as _e:
                        logger.write("WARN", f"skip_if_page_amount_matches erreur: {_e}", "YELLOW")

            if step_name in config.get("logic_rules", {}):
                handle_logic_step(page, config, ident, step_name, logger, phase_active_rules, merged_config)
                continue
            if s_data.get("linked_to_rule") and s_data["linked_to_rule"] not in phase_active_rules:
                logger.write("SKIP", f"{step_name} (regle '{s_data['linked_to_rule']}' non active → montant identique)", "YELLOW")
                continue
            if s_data.get("skip_if_rule_active") and s_data["skip_if_rule_active"] in phase_active_rules:
                logger.write("SKIP", f"{step_name} (regle {s_data['skip_if_rule_active']} active)", "YELLOW")
                continue
            if step_name == "apply_promo_code":
                continue
            if "screenshot" in step_name:
                continue
            if ("button" in step_name or s_data.get("interaction") == "button") and s_data.get("execute_in_order"):
                # Appliquer wait_before si configuré (ex: attente chargement iframe PayPal)
                _wb = float(s_data.get("wait_before", 0))
                if _wb > 0:
                    logger.write("WAIT", f"wait_before={_wb}s avant {step_name}", "YELLOW")
                    _logger.debug(f"WAIT wait_before={_wb}s before {step_name}")
                    time.sleep(_wb)
                logger.write("GO", f"Click {step_name}", "CYAN")
                click_ok = human_click(page, s_data, logger, config, merged_config, current_url=page.url)
                if not click_ok:
                    callback = merged_config.get("on_step_failed_callback")
                    if callback:
                        try:
                            result = callback(page, step_name, phase, s_data, config, merged_config, logger)
                            if result == "stop":
                                return False
                            if result == "retry":
                                click_ok = human_click(page, s_data, logger, config, merged_config, current_url=page.url)
                            elif result == "skip":
                                click_ok = True  # utilisateur a fait l'action manuellement
                        except (CheckoutError, Exception) as cb_err:
                            logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                    if not click_ok:
                        logger.write("WARN", f"Click {step_name} non effectue (element introuvable)", "YELLOW")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                # Appliquer wait_after si configuré (ex: attente ouverture formulaire carte PayPal)
                _wa = float(s_data.get("wait_after", 0))
                if _wa > 0:
                    logger.write("WAIT", f"wait_after={_wa}s apres {step_name}", "YELLOW")
                    _logger.debug(f"WAIT wait_after={_wa}s after {step_name}")
                    time.sleep(_wa)
                continue
            if "button" in step_name or s_data.get("interaction") == "button":
                continue

            val = data_map.get(step_name)
            success = False
            
            # Vérifier si le champ est déjà rempli (cookies / session) pour éviter de réécrire
            interaction = s_data.get("interaction", "input")
            eff_sel, _ = _effective_selectors(s_data, merged_config)
            if interaction in ("input", "dropdown") and eff_sel:
                expected_raw = get_field_value(step_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes) or val
                expected_raw = _apply_field_transforms(step_name, expected_raw, config)
                current_raw = _get_current_field_value(page, s_data, step_name, merged_config)
                if current_raw is not None and expected_raw is not None and str(expected_raw).strip():
                    digit_keywords = config.get("execution_settings", {}).get("digit_keywords", ["phone", "zip", "postal", "cvv", "card_number", "expiry"])
                    should_clean_digits = s_data.get("verify_as") == "digits_only" or any(k in step_name.lower() for k in digit_keywords)
                    if compare_values(current_raw, expected_raw, should_clean_digits):
                        logger.write("SKIP", f"{step_name} déjà rempli (cookies)", "GREEN")
                        filled_fields_in_phase.append(step_name)
                        continue
            
            if s_data.get("skip_if_empty") and (val is None or str(val).strip() == ""):
                logger.write("SKIP", f"{step_name} (valeur vide, champ optionnel)", "YELLOW")
                continue
            if s_data.get("interaction") == "dropdown_paytr":
                value_for_dropdown = data_map.get(step_name)
                success = handle_dropdown_paytr(page, step_name, value_for_dropdown, s_data, logger, merged_config)
            elif s_data.get("interaction") == "dropdown":
                success = handle_dropdown_input(page, s_data, val, step_name, logger, config, merged_config)
            elif "iframe" in eff_sel.lower():
                # Champ dans une iframe (Mollie, Stripe, etc.)
                success = fill_iframe_input(page, eff_sel, val, step_name, logger, merged_config)
            else:
                success = secure_fill_input(page, s_data, val, step_name, logger, full_identity, config, country_codes, merged_config)
            
            if success:
                filled_fields_in_phase.append(step_name)
            else:
                if s_data.get("skip_if_not_found"):
                    continue
                # Self-healing: attempt to fix broken selectors/timeouts
                try:
                    from config.healing_integration import apply_healing
                    _heal_ctx = CheckoutErrorContext(
                        phase=phase, step=step_name,
                        error=SelectorNotFound(f"{step_name}"),
                        selector=eff_sel,
                    )
                    _heal_result = apply_healing(page, config, _heal_ctx)
                    if _heal_result.success:
                        logger.write("HEAL", f"{step_name}: {_heal_result.message}", "CYAN")
                        s_data = sel.get(step_name, s_data)
                        eff_sel, _ = _effective_selectors(s_data, merged_config)
                        if s_data.get("interaction") == "dropdown_paytr":
                            success = handle_dropdown_paytr(page, step_name, data_map.get(step_name), s_data, logger, merged_config)
                        elif s_data.get("interaction") == "dropdown":
                            success = handle_dropdown_input(page, s_data, val, step_name, logger, config, merged_config)
                        elif "iframe" in eff_sel.lower():
                            success = fill_iframe_input(page, eff_sel, val, step_name, logger, merged_config)
                        else:
                            success = secure_fill_input(page, s_data, val, step_name, logger, full_identity, config, country_codes, merged_config)
                        if success:
                            filled_fields_in_phase.append(step_name)
                            continue
                except Exception as _heal_err:
                    _logger.debug(f"Self-healing error for {step_name}: {_heal_err}")
                callback = merged_config.get("on_step_failed_callback")
                if callback:
                    try:
                        result = callback(page, step_name, phase, s_data, config, merged_config, logger)
                        if result == "skip":
                            continue
                        if result == "retry":
                            if s_data.get("interaction") == "dropdown_paytr":
                                success = handle_dropdown_paytr(page, step_name, data_map.get(step_name), s_data, logger, merged_config)
                            elif s_data.get("interaction") == "dropdown":
                                success = handle_dropdown_input(page, s_data, val, step_name, logger, config, merged_config)
                            elif "iframe" in eff_sel.lower():
                                success = fill_iframe_input(page, eff_sel, val, step_name, logger, merged_config)
                            else:
                                success = secure_fill_input(page, s_data, val, step_name, logger, full_identity, config, country_codes, merged_config)
                            if success:
                                filled_fields_in_phase.append(step_name)
                                continue
                        if result == "stop":
                            return False
                    except (CheckoutError, Exception) as cb_err:
                        logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                logger.write("KO", f"Echec remplissage '{step_name}'. Arret.", "RED")
                return False
            
            if check_errors_per_field:
                error_msg = check_for_errors(page, config, logger, "per_field")
                if error_msg:
                    take_process_screenshot(page, pm, site_name, f"error_{phase}_{step_name}", logger, merged_config)
                    return False
        
        # Résumé de phase (mode verbeux)
        if merged_config.get("_verbose"):
            total = len(steps)
            filled = len(filled_fields_in_phase)
            logger.write("DBG", f"Phase '{phase}' terminée : {filled}/{total} champs remplis | remplis={filled_fields_in_phase}", "CYAN")

        # Étendre la liste des champs à vérifier : tous les steps non-bouton (input/dropdown/checkbox), pas uniquement ceux remplis
        all_fillable_steps = []
        checkboxes_config = config.get("checkboxes", {})
        for s in steps:
            s_data = sel.get(s, {})
            interaction = (s_data.get("interaction") or "")
            if interaction in ("input", "dropdown", "dropdown_paytr", "type", "fill"):
                all_fillable_steps.append(s)
            elif s in checkboxes_config:
                all_fillable_steps.append(s)
        fields_to_verify = list(dict.fromkeys(filled_fields_in_phase + all_fillable_steps))
        if not verify_and_retry_phase(page, config, logger, data_map, full_identity, fields_to_verify, phase_active_rules, country_codes, merged_config, phase=phase):
            logger.write("!!", "Echec verification apres retries", "RED")
            take_process_screenshot(page, pm, site_name, f"fail_{phase}", logger, merged_config)
            return False
        
        if check_errors_after_verify:
            time.sleep(0.2)  # court délai stabilité DOM avant vérification erreurs
            error_msg = check_for_errors(page, config, logger, "after_verify")
            if error_msg:
                logger.write("!!", "Erreur persistante apres verification", "RED")
                take_process_screenshot(page, pm, site_name, f"error_{phase}_after_verify", logger, merged_config)
                return False
        
        take_process_screenshot(page, pm, site_name, phase, logger, merged_config)
        
        # CLICS BOUTONS FIN DE PHASE
        # Détecter si c'est la dernière phase active (pour mode test)
        is_last_active_phase = (phase in active_phases and active_phases.index(phase) == total_active_phases - 1)
        
        # Pour la phase de paiement, identifier les champs requis (non-boutons)
        payment_required_fields = []
        if payment_method_to_execute:
            for s in payment_method_to_execute.get("steps", []):
                s_d = sel.get(s, {})
                if s_d.get("interaction") != "button" and "button" not in s:
                    payment_required_fields.append(s)
        
        for step_name in steps:
            _check_pause(merged_config, logger)
            s_data = sel.get(step_name, {})
            # Debug boutons/screenshots
            _btn_interaction = s_data.get("interaction", "")
            _is_btn = "button" in step_name or _btn_interaction == "button"
            _is_ss = "screenshot" in step_name or _btn_interaction == "screenshot"
            logger.write("DBG", f"[BTN-LOOP] '{step_name}' | phase={phase} | is_btn={_is_btn} | is_screenshot={_is_ss} | interaction={_btn_interaction}", "CYAN")
            _logger.debug(f"BTN-LOOP step={step_name} phase={phase} is_btn={_is_btn} is_ss={_is_ss}")
            # --- SKIP DIRECT (2nd loop) : montant page vs test_amount ---
            if s_data.get("skip_if_page_amount_matches"):
                _skip_setting2 = s_data.get("skip_if_page_amount_matches_setting", "test_amount")
                _skip_expected2 = str(config.get("settings", {}).get(_skip_setting2, "")).strip()
                if _skip_expected2:
                    try:
                        _body2 = page.inner_text("body")
                        _amounts2 = re.findall(r'\$\s*([\d,]+(?:\.\d+)?)', _body2)
                        if _amounts2:
                            _page_int2 = _amounts2[0].replace(",", "").split(".")[0]
                            if _page_int2 == _skip_expected2:
                                logger.write("SKIP", f"{step_name} [2nd] → montant identique ${_amounts2[0]}", "GREEN")
                                continue
                    except Exception:
                        pass
            if step_name == "apply_promo_code":
                promo_val = (data_map.get("promo_code") or "").strip()
                if not promo_val:
                    logger.write("SKIP", "apply_promo_code (code vide)", "YELLOW")
                    continue
                s_in = sel.get("promo_code_input", {})
                s_btn = sel.get("promo_code_apply_button", {})
                # Section 40 : sélecteurs effectifs (mobile) et merged_config pour find_element
                sel_in, alt_in = _effective_selectors(s_in, merged_config) if s_in else ("", [])
                el_in = find_element(page, sel_in, merged_config=merged_config) if sel_in else None
                if not el_in and alt_in:
                    for alt in alt_in:
                        el_in = find_element(page, alt, merged_config=merged_config)
                        if el_in:
                            break
                if el_in:
                    el_in.fill(promo_val)
                    logger.write(">>", f"Code promo : {promo_val}", "CYAN")
                    sel_btn, alt_btn = _effective_selectors(s_btn, merged_config) if s_btn else ("", [])
                    el_btn = find_element(page, sel_btn, merged_config=merged_config) if sel_btn else None
                    if not el_btn and alt_btn:
                        for alt in alt_btn:
                            el_btn = find_element(page, alt, merged_config=merged_config)
                            if el_btn:
                                break
                    if el_btn:
                        _click_or_tap(page, el_btn, merged_config, timeout=_get_timeout(merged_config, "click_or_tap_timeout_ms", 5000))
                        logger.write("OK", "Code promo appliqué", "GREEN")
                        _wait_after_selector(page, s_btn, "wait_for_selector_after", 0.2)
                    else:
                        logger.write("WARN", "Bouton appliquer code promo introuvable", "YELLOW")
                else:
                    logger.write("SKIP", "Champ code promo introuvable", "YELLOW")
                continue
            is_btn = "button" in step_name or s_data.get("interaction") == "button"
            rule_ok = not s_data.get("linked_to_rule") or s_data["linked_to_rule"] in phase_active_rules
            if is_btn and not rule_ok:
                logger.write("SKIP", f"{step_name} (regle '{s_data.get('linked_to_rule')}' non active)", "YELLOW")
                continue
            if is_btn and rule_ok:
                if s_data.get("execute_in_order"):
                    continue
                
                # PROTECTION PAIEMENT : Ne pas cliquer sur pay_button si les champs requis ne sont pas remplis
                if "pay" in step_name.lower() and payment_required_fields:
                    missing_fields = [f for f in payment_required_fields if f not in filled_fields_in_phase]
                    if missing_fields:
                        logger.write("WARN", f"Champs de paiement non remplis : {missing_fields}", "YELLOW")
                        logger.write("ERR", "Impossible de valider le paiement sans les champs requis", "RED")
                        return False
                
                # MODE PREFLIGHT : skip les boutons de la derniere phase
                if preflight_mode and is_last_active_phase:
                    logger.write("PREFLIGHT", f"Bouton '{step_name}' NON clique (mode preflight)", "CYAN")
                    take_process_screenshot(page, pm, site_name, f"preflight_{phase}_{step_name}", logger, merged_config)
                    continue

                # MODE TEST : Pause avant le bouton final de la dernière phase
                if test_mode and is_last_active_phase:
                    logger.write("TEST", "=" * 50, "YELLOW")
                    logger.write("TEST", "MODE TEST - PAUSE AVANT VALIDATION PAIEMENT", "YELLOW")
                    logger.write("TEST", f"Bouton a cliquer : {step_name}", "YELLOW")
                    logger.write("TEST", "Verifiez la commande puis appuyez sur R pour valider", "YELLOW")
                    logger.write("TEST", "Appuyez sur S pour annuler et stopper", "YELLOW")
                    logger.write("TEST", "=" * 50, "YELLOW")
                    
                    # Forcer la pause
                    global _pause_flag
                    _pause_flag = True
                    _check_pause(merged_config, logger)
                
                logger.write("GO", f"Click {step_name}", "CYAN")
                click_result = human_click(page, s_data, logger, config, merged_config, current_url=page.url)
                if not click_result:
                    if s_data.get("skip_if_not_found"):
                        logger.write("SKIP", f"{step_name} (bouton absent, etape deja passee via cookies)", "YELLOW")
                        continue
                    callback = merged_config.get("on_step_failed_callback")
                    if callback:
                        try:
                            result = callback(page, step_name, phase, s_data, config, merged_config, logger)
                            if result == "stop":
                                return False
                            if result == "retry":
                                click_result = human_click(page, s_data, logger, config, merged_config, current_url=page.url)
                            if result == "skip":
                                continue
                        except (CheckoutError, Exception) as cb_err:
                            logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                    if not click_result:
                        logger.write("WARN", f"Click {step_name} non effectue", "YELLOW")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                
                if check_errors_after_verify:
                    error_msg = check_for_errors(page, config, logger, "after_verify")
                    if error_msg:
                        take_process_screenshot(page, pm, site_name, f"error_{phase}_{step_name}_clicked", logger, merged_config)
                        return False

                # #3 - Detection 3DS : apres clic sur bouton paiement, verifier si un challenge 3DS apparait
                if is_payment_phase and "pay" in step_name.lower() and click_result:
                    _detected_psp = config.get("_detected_psp", "")
                    _psp_config = config.get("_psp_config", {})
                    if _psp_config.get("expects_3ds", False):
                        try:
                            from checkout.psp_detection import detect_3ds_challenge, wait_for_3ds_completion
                            time.sleep(2)  # Laisser le temps au challenge de s'afficher
                            challenge = detect_3ds_challenge(page, psp_name=_detected_psp, logger=logger)
                            if challenge:
                                logger.write("3DS", f"Challenge {challenge['type']} detecte pour {_detected_psp}", "CYAN")
                                take_process_screenshot(page, pm, site_name, f"3ds_challenge_{_detected_psp}", logger, merged_config)
                                _3ds_timeout = _psp_config.get("avg_response_ms", 120000)
                                _3ds_timeout = max(_3ds_timeout * 2, 60000)  # Au moins 60s, double du temps moyen
                                completed = wait_for_3ds_completion(page, psp_name=_detected_psp, timeout_ms=_3ds_timeout, logger=logger)
                                if not completed:
                                    logger.write("3DS", "Timeout 3DS - verification manuelle requise", "RED")
                                    take_process_screenshot(page, pm, site_name, f"3ds_timeout_{_detected_psp}", logger, merged_config)
                        except ImportError:
                            pass
                        except Exception as _3ds_err:
                            logger.write("WARN", f"3DS detection error: {_3ds_err}", "YELLOW")

        # #55 - reCAPTCHA v3 : verifier si le score a cause un rejet silencieux
        if is_payment_phase and config.get("_recaptcha_v3"):
            try:
                time.sleep(1.5)
                if check_recaptcha_v3_rejection(page, logger=logger):
                    logger.write("CAPTCHA", "Rejet reCAPTCHA v3 detecte apres soumission", "RED")
                    take_process_screenshot(page, pm, site_name, f"recaptcha_v3_rejection_{phase}", logger, merged_config)
            except Exception:
                pass

        # #34 - Funnel analytics : marquer la phase comme terminee
        if _analytics:
            _analytics.record_phase_complete(phase, status="ok")

        # #18 - Prefetch : verifier les resultats du prefetch de la phase suivante
        if _prefetch_thread and _prefetch_results is not None:
            try:
                check_prefetch_results(_prefetch_thread, _prefetch_results, timeout=3.0, logger=logger)
            except Exception:
                pass

        # #31 - Snapshot : sauvegarder l'etat apres chaque phase
        _snapshot = config.get("_snapshot")
        if _snapshot:
            try:
                _completed = config.get("_checkout_state")
                _completed_fields = _completed.completed_fields if _completed else []
                _snapshot.save(page, phase_idx, _completed_fields, logger=logger)
            except Exception:
                pass

        phase_idx += 1

        # #32 - Detection panier vide entre les phases
        if phase_idx < len(active_phases):
            try:
                from checkout.validation import check_cart_still_valid as _cart_check
                if _cart_check is not None:
                    _cart_err = _cart_check(page, logger=logger)
                    if _cart_err:
                        logger.write("FATAL", f"Panier invalide entre phases: {_cart_err}", "RED")
                        take_process_screenshot(page, pm, site_name, f"cart_invalid_{phase}", logger, merged_config)
                        return False
            except ImportError:
                pass

        # Attente entre les phases (configurée via execution_settings.wait_between_phases)
        if phase_idx < len(active_phases) and wait_between_phases > 0:
            logger.write("WAIT", f"wait_between_phases={wait_between_phases}s", "YELLOW")
            _logger.debug(f"WAIT wait_between_phases={wait_between_phases}s before next phase")
            time.sleep(wait_between_phases)

    # Attente finale : laisser la page de confirmation/resultat se charger avant la capture
    _wait_for_final_page(page, config, logger, merged_config)
    
    take_process_screenshot(page, pm, site_name, "process_completed", logger, merged_config)
    
    # #16 - Auto-healing : resume des selecteurs qui ont necessite un fallback
    if _selector_healing_log:
        logger.write("HEAL", f"{len(_selector_healing_log)} champ(s) ont utilise un selecteur alternatif :", "YELLOW")
        # #72 - Enregistrer les succes/echecs de selecteurs pour enrichissement
        _enricher = config.get("_config_enricher")
        for fname, info in _selector_healing_log.items():
            logger.write("HEAL", f"  {fname}: '{info['primary'][:35]}' -> '{info['used'][:35]}' (x{info['count']})", "YELLOW")
            if _enricher:
                _enricher.record_field_selector_failure(fname, info["primary"])
                _enricher.record_field_selector_success(fname, info["used"])
        _selector_healing_log.clear()

    # #2 - ErrorHandler : resume des erreurs de la session
    _eh = merged_config.get("_error_handler")
    if _eh:
        err_sum = _eh.get_error_summary()
        if err_sum["total_errors"] > 0:
            logger.write("DIAG", f"Erreurs session: {err_sum['total_errors']} (par type: {err_sum['by_type']})", "CYAN")

    # OPTIMISATION: Libérer la mémoire après le processus de checkout
    gc.collect()

    return True