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
import secrets
import string
import datetime
import json
import threading
import gc  # OPTIMISATION: Pour libérer la mémoire après les phases longues
import ctypes  # OPTIMISATION: Import au niveau module
import traceback  # OPTIMISATION: Import au niveau module
import tempfile  # OPTIMISATION: Import au niveau module
import urllib.request  # OPTIMISATION: Import au niveau module
import urllib.error  # OPTIMISATION: Import au niveau module
from pathlib import Path
from typing import Dict, Any, Optional, Set, List, Tuple
from urllib.parse import urlparse

# OPTIMISATION: msvcrt conditionnel (Windows uniquement)
if sys.platform == "win32":
    import msvcrt

# === Configuration auto FFmpeg et Tesseract ===
# Cherche dans installers/ du projet, puis emplacements par défaut
_BASE = Path(__file__).resolve().parent.parent
_INSTALLERS = _BASE / "installers"
_DEBUG_LOG = _BASE / "debug.log"  # Fichier de debug pour diagnostics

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
    """Attend qu'un des sélecteurs de wait_for_selector_before soit attaché. Retourne True si trouvé."""
    wait_for_before = s_data.get("wait_for_selector_before")
    if not wait_for_before:
        return True
    # Normaliser en liste
    selectors = wait_for_before if isinstance(wait_for_before, (list, tuple)) else [wait_for_before]
    
    # OPTIMISATION: Vérifier tous les sélecteurs en un seul appel JS
    found_selector = get_first_existing_selector(page, selectors)
    if found_selector:
        return True
    
    # Sinon attendre : si wait_for_selector_timeout explicite, l'utiliser ; sinon court délai
    wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)
    explicit_timeout_sec = s_data.get("wait_for_selector_timeout")
    timeout_ms = int(float(explicit_timeout_sec if explicit_timeout_sec is not None else wait_attached_ms / 1000) * 1000)
    # Si timeout explicite, l'utiliser tel quel (doc Playwright : attendre condition, pas hard wait)
    max_per_selector = timeout_ms if explicit_timeout_sec is not None else min(timeout_ms, wait_attached_ms)
    for wait_sel in selectors:
        try:
            page.wait_for_selector(wait_sel, state="attached", timeout=max_per_selector)
            return True
        except Exception:
            pass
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
            except Exception:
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
    except Exception:
        return False
    logger.write("CHALLENGE", "reCAPTCHA Audio (gratuit) : clic sur défi audio...", "CYAN")
    try:
        ch_frame.locator("button#recaptcha-audio-button").click()
    except Exception:
        return False
    time.sleep(1.5)
    try:
        audio_src = ch_frame.locator("#audio-source").get_attribute("src")
    except Exception:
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
            for frame in page.frames[1:]:  # Skip main frame (index 0)
                try:
                    frame_locators = frame.locator(selector)
                    fc = frame_locators.count()
                    for i in range(fc):
                        try:
                            # OPTIMISATION: Vérification sans timeout long
                            if frame_locators.nth(i).is_visible():
                                return frame_locators.nth(i)
                        except Exception:
                            continue
                except Exception:
                    continue
    except Exception:
        pass
    return None

# ========== VALUE EXTRACTION ==========

def _identity_country_code(ident: Dict, country_codes: Dict) -> str:
    """Retourne le code pays (2 lettres) depuis identity : 'FR', 'FRA', ou 'France'. L'indicatif (dial) peut être 1 à 4+ chiffres selon le pays. Alpha3 chargé depuis data/countries.json."""
    c = (ident.get("country") or "").strip()
    if len(c) == 2:
        return c.upper()
    if len(c) == 3:
        return _get_alpha3_to_alpha2().get(c.upper(), c.upper())
    for code, name in (country_codes or {}).items():
        if name and (name == c or (isinstance(c, str) and c.lower() == str(name).lower())):
            return code.upper()
    return "FR"


def _phone_national_for_paypal(phone: str, country_code: str) -> str:
    """Retourne le numéro national sans indicatif (PayPal affiche déjà l'indicatif). L'indicatif peut être 1, 2, 3 ou 4+ chiffres (ex. 1, 33, 1876)."""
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


def get_field_value(field_name: str, profile_data: Dict, selector_config: Dict, country_codes: Dict) -> str:
    """Récupère la valeur d'un champ depuis le profil (avec support address_street_only)"""
    
    ident = profile_data.get("identity", {})
    pay = profile_data.get("payment", {})
    
    # Cas spécial : address_street_only (pour Turquie)
    if selector_config.get("value_source") == "address_street_only":
        address = ident.get("address", "")
        # Extraire seulement la rue (avant la première virgule)
        if "," in address:
            return address.split(",")[0].strip()
        return address
    
    # Template (ex: "{address}, {zip_code} {city}, {country}")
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
    
    # Mapping classique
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
        "card_name": None,  # Construit dynamiquement
        "invoice_title": ("identity", "invoice_title"),
        "tax_office": ("identity", "tax_office"),
        "tax_number": ("identity", "tax_number"),
    }
    
    # card_name = prénom + nom
    if field_name == "card_name":
        return f"{ident.get('first_name', '')} {ident.get('last_name', '')}".strip()

    # gender : 1 = Monsieur, 2 = Madame (par défaut 1)
    if field_name == "gender":
        return str(ident.get("gender", "1")).strip()

    # expiry : certains profils ont "card_expiry", d'autres "expiry"
    if field_name == "expiry":
        return (pay.get("expiry") or pay.get("card_expiry") or "").strip()

    # donation_message = message personnalisé (Ko-fi etc.)
    if field_name == "donation_message":
        return (ident.get("donation_message") or ident.get("message") or "").strip()

    # phone_paypal : numéro national sans indicatif (PayPal affiche déjà le +33)
    if field_name == "phone_paypal":
        phone = ident.get("phone", "")
        country_code = _identity_country_code(ident, country_codes)
        return _phone_national_for_paypal(phone, country_code)

    # password / account_password : site_passwords[domain] ou account_password
    if field_name in ("password", "account_password"):
        site_domain = profile_data.get("_site_domain", "")
        if site_domain:
            site_passwords = ident.get("site_passwords", {})
            return site_passwords.get(site_domain, "") or ident.get("account_password", "")
        return ident.get("account_password", "")

    # state France (otto-models, PrestaShop) : "1 - France Metropolitaine" ou "2 - Corse"
    if field_name == "state":
        val = ident.get("state", "")
        country_code = _identity_country_code(ident, country_codes)
        if not val and country_code == "FR":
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

# ========== DROPDOWN PAYTR (TURQUIE) ==========
def handle_dropdown_paytr(page: Page, field_name: str, value: str, selector_config: Dict, logger: Logger, merged_config: Dict[str, Any]) -> bool:
    """Gestion spécifique des dropdowns PayTR (utilise la config JSON)"""
    try:
        dropdown_type = selector_config.get("dropdown_type")
        selector = selector_config.get("selector")
        search_input_selectors = selector_config.get("search_input_selectors", [])
        option_selector = selector_config.get("option_selector", "div[role='option']")
        wait_before = float(selector_config.get("wait_before", 1.0))
        wait_after = float(selector_config.get("wait_after", 2.0))
        
        logger.write("INFO", f"Ouverture dropdown {dropdown_type}", "CYAN")
        
        # Récupérer les timeouts du profil
        dropdown_label_wait = _get_timeout(merged_config, "dropdown_label_wait_ms", 500)
        dropdown_option_wait = _get_timeout(merged_config, "dropdown_option_wait_ms", 500)
        wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)
        
        # Attendre que le conteneur soit prêt (sélecteur uniquement, pas de timer)
        wait_for_before = selector_config.get("wait_for_selector_before")
        if wait_for_before:
            for wait_sel in (wait_for_before if isinstance(wait_for_before, (list, tuple)) else [wait_for_before]):
                # OPTIMISATION: D'abord vérifier existence
                try:
                    exists = page.evaluate(f"!!document.querySelector({repr(wait_sel)})")
                    if exists:
                        break
                except Exception:
                    pass
                try:
                    page.wait_for_selector(wait_sel, state="attached", timeout=wait_attached_ms)
                    break
                except Exception:
                    pass
        
        # ÉTAPE 1 : Cliquer sur le label pour ouvrir le dropdown
        try:
            label = page.locator(selector).first
            label.scroll_into_view_if_needed()
            label.wait_for(state="visible", timeout=dropdown_label_wait)
            
            # Cliquer sur le parent (le bouton)
            parent_button = label.locator("..").first
            
            # Si c'est le district, attendre qu'il soit enabled (poll sur la condition, pas de timer aveugle)
            if dropdown_type == "state":
                for attempt in range(15):
                    is_disabled = parent_button.get_attribute("disabled")
                    if is_disabled is None:
                        logger.write("..", f"Dropdown {dropdown_type} actif (tentative {attempt+1})", "YELLOW")
                        break
                    logger.write("..", f"Attente activation {dropdown_type} ({attempt+1}/15)...", "YELLOW")
                    time.sleep(0.5)  # intervalle de vérification uniquement
                else:
                    logger.write("ERR", f"Dropdown {dropdown_type} toujours disabled", "RED")
                    return False
            
            _click_or_tap(page, parent_button, merged_config)
            logger.write("..", f"Dropdown {dropdown_type} ouvert", "YELLOW")
        except Exception as e:
            logger.write("ERR", f"Impossible d'ouvrir dropdown {dropdown_type} : {e}", "RED")
            return False
        
        # ÉTAPE 2 : Chercher l'input de recherche
        search_input = None
        
        for input_selector in search_input_selectors:
            try:
                # OPTIMISATION: Vérification existence et visibilité en une seule évaluation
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
            except:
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
        
        # ÉTAPE 4 : Cliquer sur l'option (déjà visible)
        try:
            _click_or_tap(page, option, merged_config)
            logger.write(">>", f"{dropdown_type.capitalize()} : {value}", "CYAN")
        except:
            # Si pas trouvé, cliquer sur la première option visible
            try:
                first_option = page.locator(f"{option_selector}:visible").first
                _click_or_tap(page, first_option, merged_config)
                logger.write(">>", f"{dropdown_type.capitalize()} : {value} (première option)", "CYAN")
            except Exception as e:
                logger.write("ERR", f"Impossible de sélectionner {dropdown_type} : {e}", "RED")
                return False
        
        # Après sélection : attendre que le dropdown se ferme (option plus visible) ou court délai de stabilité
        try:
            option_loc = page.locator(option_selector).first
            option_loc.wait_for(state="hidden", timeout=int(wait_after * 1000))
        except Exception:
            pass
        return True
        
    except Exception as e:
        logger.write("ERR", f"Erreur dropdown PayTR ({dropdown_type}): {e}", "RED")
        # OPTIMISATION: traceback importé au niveau module
        traceback.print_exc()
        return False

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


# ========== SCROLL ==========
def scroll_element_into_view(page: Page, locator: Locator, merged_config: Dict[str, Any]) -> None:
    """Fait défiler la page pour que l'élément soit visible, idéalement centré à l'écran (formulaires toujours visibles).
    Systématique pour tous les sites ; un site peut désactiver via engine_settings (scroll_into_view_center / scroll_iframes_into_view: false)."""
    engine_settings = merged_config.get("engine_settings", {})
    # Utiliser le timeout du profil de vitesse si disponible
    timeouts = engine_settings.get("timeouts", {})
    scroll_timeout = timeouts.get("scroll_into_view_ms", engine_settings.get("scroll_into_view_timeout_ms", 2000))
    # OPTIMISATION: Timeout des iframes aussi depuis le profil (était hardcodé à 2000ms)
    iframe_scroll_timeout = timeouts.get("iframe_scroll_timeout_ms", min(scroll_timeout, 500))
    scroll_center = engine_settings.get("scroll_into_view_center", True)   # défaut True : centrage systématique
    scroll_iframes = engine_settings.get("scroll_iframes_into_view", False)  # OPTIMISATION: défaut False pour éviter délais
    try:
        if scroll_iframes:
            # OPTIMISATION: Limiter à 2 iframes max et utiliser timeout du profil
            iframe_count = 0
            for frame in page.frames:
                if frame != page.main_frame and iframe_count < 2:
                    try:
                        frame.frame_element().scroll_into_view_if_needed(timeout=iframe_scroll_timeout)
                    except Exception:
                        pass
                    iframe_count += 1
        locator.scroll_into_view_if_needed(timeout=scroll_timeout)
        if scroll_center:
            try:
                locator.evaluate("el => el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' })")
            except Exception:
                pass
    except Exception:
        pass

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
        if _check_phase_elements_exist(page, steps, sel, chk, min_visible=2, check_visibility=True):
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
                    except Exception:
                        pass  # Input pas encore prêt, on réessaie
            else:
                # Pour les éléments normaux : vérification rapide puis attente
                if element_exists_fast(page, first_check["selector"]):
                    loc = page.locator(first_check["selector"]).first
                    loc.wait_for(state="attached", timeout=phase_element_wait)
                    if _check_phase_elements_exist(page, steps, selectors, checkboxes, min_visible=min_visible, check_visibility=True):
                        logger.write("OK", "Contenu phase visible", "GREEN")
                        return True
        except Exception:
            pass
        
        time.sleep(0.2)  # Petit délai avant de réessayer
    
    logger.write("WARN", f"Timeout attente éléments phase ({timeout_sec}s)", "YELLOW")
    # Fallback: continuer quand même si la page semble chargée
    try:
        page.wait_for_load_state("domcontentloaded", timeout=phase_element_wait)
        logger.write("OK", "Page chargée (fallback)", "GREEN")
        return True
    except Exception:
        return False


def _extract_iframe_selector(compound_selector: str) -> str:
    """Extrait le sélecteur iframe seul depuis un sélecteur composé (ex: "iframe[id*='X'] input" -> "iframe[id*='X']").
    frame_locator() requiert uniquement le sélecteur de l'iframe, pas les descendants."""
    if not compound_selector or "iframe" not in compound_selector.lower():
        return compound_selector
    # Extraire iframe[attr] ou iframe#id ou iframe.class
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


# ========== IFRAME PAYMENT FILL (MOLLIE) ==========
def fill_iframe_input(page: Page, iframe_selector: str, value: str, field_name: str, logger: Logger, merged_config: Dict[str, Any]) -> bool:
    """
    Remplit un champ input à l'intérieur d'une iframe (Mollie, Stripe, etc.).
    - iframe_selector: sélecteur CSS de l'iframe (ex: "div[data-testid='mollie-container--cardNumber'] iframe")
    - value: valeur à saisir
    - Retourne True si succès, False sinon
    
    OPTIMISÉ:
    - Vérification rapide de l'existence de l'iframe avant interaction
    - Attente de visibilité de l'input (comportement humain)
    - Délais de retry configurables
    
    Note: Pour les dates d'expiration (expiry), le "/" est automatiquement supprimé
    car Mollie/Stripe ajoutent le séparateur automatiquement.
    """
    max_retries = 3
    
    # Récupérer les timeouts du profil de vitesse
    timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    iframe_wait_for_ms = timeouts.get("iframe_wait_for_ms", 2000)
    iframe_click_timeout_ms = timeouts.get("iframe_click_timeout_ms", 1500)
    iframe_retry_delay_sec = timeouts.get("iframe_retry_delay_sec", 0.3)
    iframe_after_click_min = timeouts.get("iframe_after_click_delay_min", 0.05)
    iframe_after_click_max = timeouts.get("iframe_after_click_delay_max", 0.1)
    
    # Nettoyer la valeur pour les champs d'expiration (Mollie ajoute le "/" automatiquement)
    clean_value = str(value)
    if "expiry" in field_name.lower() or "expirydate" in iframe_selector.lower():
        clean_value = clean_value.replace("/", "").replace("-", "").replace(" ", "")
    
    # Extraire le sélecteur iframe seul (frame_locator requiert uniquement l'iframe)
    iframe_only_sel = _extract_iframe_selector(iframe_selector)
    
    for attempt in range(max_retries):
        try:
            # 1. Attente explicite de l'iframe (bonne pratique Playwright)
            if not element_exists_fast(page, iframe_only_sel):
                if attempt < max_retries - 1:
                    logger.write("RETRY", f"{field_name} iframe non trouvée (tentative {attempt + 2}/{max_retries})", "YELLOW")
                    time.sleep(iframe_retry_delay_sec * 2)
                    continue
                else:
                    logger.write("ERR", f"Iframe '{field_name}' introuvable: {iframe_only_sel}", "RED")
                    return False
            
            # 2. Accéder au contenu via frame_locator (sélecteur iframe seul)
            frame = page.frame_locator(iframe_only_sel).first
            
            # 3. Trouver l'input à l'intérieur (généralement le seul input)
            input_locator = frame.locator("input").first
            
            # 4. Attendre que l'input soit visible (comportement humain: on voit le champ avant de taper)
            input_locator.wait_for(state="visible", timeout=iframe_wait_for_ms)
            
            # 5. Petit délai humain avant de cliquer (temps d'observation)
            time.sleep(random.uniform(0.05, 0.12))
            
            # 6. Cliquer sur l'input pour le focus
            input_locator.click(timeout=iframe_click_timeout_ms)
            time.sleep(random.uniform(iframe_after_click_min, iframe_after_click_max))
            
            # 7. Saisir la valeur caractère par caractère (humanisé)
            typing_behavior = merged_config.get("typing_behavior", {})
            delay_min = typing_behavior.get("delay_min_ms", 30)
            delay_max = typing_behavior.get("delay_max_ms", 80)
            
            for char in clean_value:
                input_locator.type(char, delay=0)
                time.sleep(random.uniform(delay_min, delay_max) / 1000.0)
            
            logger.write("OK", f"Champ iframe '{field_name}' rempli", "GREEN")
            return True
            
        except Exception as e:
            if attempt < max_retries - 1:
                logger.write("RETRY", f"{field_name} iframe (tentative {attempt + 2}/{max_retries})", "YELLOW")
                time.sleep(iframe_retry_delay_sec)
            else:
                logger.write("ERR", f"Echec iframe '{field_name}': {str(e)[:100]}", "RED")
    return False


# ========== INTERACTIONS ==========
def _native_tap_with_offset_and_variable_timing(
    page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: int
) -> bool:
    """
    Sur mobile : utilise UNIQUEMENT l'API native Playwright (touchscreen.tap) pour que les events
    aient isTrusted: true. Aucun dispatchEvent en JS (évite la détection via !e.isTrusted).
    - Décalage aléatoire par rapport au centre (évite tap toujours au centre).
    - Délais avant/après tap variables pour éviter un timing trop régulier (autre signal détectable).
    """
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
    except Exception:
        return False


def _humanized_mouse_move_then_click(
    page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: int
) -> bool:
    """
    Déplace la souris le long d'une trajectoire humanisée (quelques points intermédiaires)
    jusqu'à l'élément puis clique. Retourne True si le clic a été effectué, False en cas d'échec.
    """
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
    except Exception:
        return False


def _click_or_tap(page: Page, locator: Locator, merged_config: Dict[str, Any], timeout: Optional[int] = None, force: bool = False) -> None:
    """Clic souris (desktop) ou tap natif (mobile) : events trusted, décalage + timing variable (évite patterns détectables)."""
    is_mobile = merged_config.get("_is_mobile", False)
    timeout = timeout or 5000
    if is_mobile:
        if _native_tap_with_offset_and_variable_timing(page, locator, merged_config, timeout):
            return
        # Fallback si touch indisponible ou échec
    cb = merged_config.get("click_behavior", {})
    before_min = max(0, int(cb.get("delay_before_click_ms_min", 10)))
    before_max = max(before_min, int(cb.get("delay_before_click_ms_max", 70)))
    after_min = max(0, int(cb.get("delay_after_click_ms_min", 15)))
    after_max = max(after_min, int(cb.get("delay_after_click_ms_max", 90)))
    mouse_move_before = cb.get("mouse_move_before_click", False)
    if not is_mobile and mouse_move_before:
        time.sleep(random.randint(before_min, before_max) / 1000.0)
        if _humanized_mouse_move_then_click(page, locator, merged_config, timeout):
            time.sleep(random.randint(after_min, after_max) / 1000.0)
            return
    time.sleep(random.randint(before_min, before_max) / 1000.0)
    locator.click(timeout=timeout, force=force)
    time.sleep(random.randint(after_min, after_max) / 1000.0)

def secure_fill_input(page: Page, s_data: Dict[str, Any], value: Any, field_name: str, logger: Logger, full_identity: Dict[str, Any], config: Dict[str, Any], country_codes: Dict[str, str], merged_config: Dict[str, Any]) -> bool:
    """Remplit un champ avec retry et comportement humain.
    
    OPTIMISÉ:
    - Vérification rapide d'existence via count() (instantané)
    - Attente de visibilité avant interaction (comportement humain)
    - Retry intelligent avec possibilité de reload si champ critique absent
    """
    max_field_retries = config.get("execution_settings", {}).get("max_field_retries", 3)
    selector, selector_alt = _effective_selectors(s_data, merged_config)
    nth = s_data.get("nth")
    
    # Timeouts depuis profil de vitesse
    timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
    wait_before_sec = timeouts.get("wait_for_selector_before_sec", 3)
    element_visible_wait_ms = timeouts.get("element_visible_wait_ms", 1500)
    
    # Attendre un élément cible si configuré
    _wait_for_selector_before(page, s_data, timeout_sec=wait_before_sec, merged_config=merged_config)

    def _is_popup_or_newsletter_email(loc) -> bool:
        """Exclut les champs email dans popups/newsletters/modals (pas le formulaire checkout principal)."""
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

    def _find_field_element():
        """Cherche l'élément avec vérification rapide puis attente visible"""
        # 1. Vérification rapide d'existence (instantané)
        if not element_exists_fast(page, selector):
            # Pas dans le DOM, essayer les alternatives
            for alt_sel in selector_alt:
                if element_exists_fast(page, alt_sel):
                    el = find_element(page, alt_sel, merged_config=merged_config)
                    if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                        continue
                    if el:
                        return el
            return None
        
        # 2. Élément existe, le récupérer
        el = find_element(page, selector, nth=nth, merged_config=merged_config)
        if field_name == "email" and el and _is_popup_or_newsletter_email(el):
            el = None
        
        if not el and selector_alt:
            for alt_sel in selector_alt:
                el = find_element(page, alt_sel, merged_config=merged_config)
                if field_name == "email" and el and _is_popup_or_newsletter_email(el):
                    el = None
                if el:
                    break
        
        return el

    # Chercher l'élément avec retry et possibilité de reload
    el = None
    for find_attempt in range(2):  # 2 tentatives max pour trouver l'élément
        el = _find_field_element()
        if el:
            # 3. Attendre que l'élément soit visible (comportement humain: on voit avant d'agir)
            try:
                el.wait_for(state="visible", timeout=element_visible_wait_ms)
            except Exception:
                # Élément existe mais pas visible, peut-être en cours de chargement
                if find_attempt == 0:
                    time.sleep(0.3)  # Court délai humain d'observation
                    continue
            break
        elif find_attempt == 0 and not s_data.get("skip_if_not_found"):
            # Élément non trouvé, attendre un peu (peut-être en cours de chargement)
            time.sleep(0.2)
    
    if not el:
        if s_data.get("skip_if_not_found"):
            logger.write("SKIP", f"{field_name} (champ absent)", "YELLOW")
        else:
            logger.write("ERR", f"Echec remplissage '{field_name}': element introuvable avec le sélecteur '{selector}'", "RED")
        return False

    # phone_paypal : toujours utiliser le numéro national (sans indicatif), PayPal affiche déjà le +33
    final_value = value
    if field_name == "phone_paypal":
        final_value = get_field_value(field_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes) or value
    elif final_value is None or str(final_value).strip() == "":
        final_value = get_field_value(field_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes) or value
    final_value = _apply_field_transforms(field_name, final_value, config)
    if final_value is None or str(final_value).strip() == "":
        logger.write("SKIP", f"{field_name} (valeur vide)", "YELLOW")
        return True
    
    # Charge les paramètres de frappe depuis AppConfig (fusion globale + site)
    typing = merged_config.get('typing_behavior', {})
    is_mobile = merged_config.get('_is_mobile', False)
    if is_mobile:
        # Mobile : clavier virtuel plus lent (tap par caractère)
        delay_min = typing.get('delay_min_ms_mobile', 85)
        delay_max = typing.get('delay_max_ms_mobile', 220)
        wait_min = typing.get('wait_after_fill_min_mobile', 0.45)
        wait_max = typing.get('wait_after_fill_max_mobile', 1.0)
    else:
        delay_min = typing.get('delay_min_ms', 40)
        delay_max = typing.get('delay_max_ms', 110)
        wait_min = typing.get('wait_after_fill_min', 0.3)
        wait_max = typing.get('wait_after_fill_max', 0.7)
    # Section 38 : champs autocomplete (dropdown navigateur) — attente plus longue après fill
    if s_data.get("autocomplete_aware"):
        wait_min = typing.get('wait_after_fill_min_autocomplete', 0.6)
        wait_max = typing.get('wait_after_fill_max_autocomplete', 1.2)
    tab_after = typing.get('tab_after_fill', True)
    typo_rate = float(typing.get('typo_rate_mobile', typing.get('typo_rate', 0))) if is_mobile else float(typing.get('typo_rate', 0))
    
    # Timeout de clic depuis le profil de vitesse
    click_timeout = timeouts.get("click_timeout_ms", merged_config.get("engine_settings", {}).get("click_timeout_ms", 2000))
    for attempt in range(max_field_retries):
        try:
            _check_pause(merged_config, logger)
            scroll_element_into_view(page, el, merged_config)
            time.sleep(0.05)  # micro-stabilité après scroll
            _click_or_tap(page, el, merged_config, timeout=click_timeout, force=True)
            time.sleep(0.05)
            el.clear()
            
            text = str(final_value)
            if typo_rate > 0 and len(text) > 0:
                # Frappe caractère par caractère avec typos réalistes (faute puis correction)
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
                logger.write("RETRY", f"{field_name} (tentative {attempt+2}/{max_field_retries})", "YELLOW")
                time.sleep(0.2)
            else:
                logger.write("ERR", f"Echec '{field_name}': {e}", "RED")
                return False
    return False

def handle_dropdown_input(page: Page, s_data: Dict[str, Any], value: Any, field_name: str, logger: Logger, config: Dict[str, Any], merged_config: Dict[str, Any]) -> bool:
    """Gère les dropdowns avec recherche et sélection (version PayPal-compatible)"""
    if not value:
        logger.write("WARN", f"{field_name} : valeur vide", "YELLOW")
        return False
    
    selector, selector_alt = _effective_selectors(s_data, merged_config)
    el = find_element(page, selector, merged_config=merged_config)
    if not el and selector_alt:
        for alt_sel in selector_alt:
            el = find_element(page, alt_sel, merged_config=merged_config)
            if el:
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
        
        # Vérifier si c'est un vrai <select>
        tag_name = el.evaluate("el => el.tagName.toLowerCase()")
        
        if tag_name == "select":
            logger.write("..", f"{field_name} : Dropdown <select> detecte", "YELLOW")
            
            # Méthode 1 : Par label (texte visible comme "France")
            try:
                el.select_option(label=str(value))
                logger.write(">>", f"{field_name} : '{value}' (select by label)", "CYAN")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                return True
            except Exception as e1:
                logger.write("WARN", f"select_option(label) echoue : {e1}", "YELLOW")
            
            # Méthode 2 : Par value (code pays comme "FR")
            try:
                country_codes_map = {
                    "France": "FR", "United States": "US", "Turkey": "TR",
                    "Germany": "DE", "Spain": "ES", "Italy": "IT", "United Kingdom": "GB"
                }
                
                value_code = country_codes_map.get(str(value), str(value))
                el.select_option(value=value_code)
                logger.write(">>", f"{field_name} : '{value}' -> '{value_code}' (select by value)", "CYAN")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                return True
            except Exception as e2:
                logger.write("WARN", f"select_option(value) echoue : {e2}", "YELLOW")
            
            # Méthode 3 : Par index (chercher dans les options)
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
                    if str(value).lower() in opt['text'].lower() or str(value).upper() == opt['value'].upper():
                        el.select_option(index=opt['index'])
                        logger.write(">>", f"{field_name} : '{opt['text']}' (index {opt['index']})", "CYAN")
                        _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                        return True
                
                logger.write("ERR", f"Aucune option correspondant a '{value}'", "RED")
                return False
                
            except Exception as e3:
                logger.write("ERR", f"Methode index echouee : {e3}", "RED")
                return False
        
        # Si ce n'est pas un <select>, utiliser la méthode classique (type + clic)
        else:
            logger.write("..", f"{field_name} : Dropdown custom detecte, utilisation type+click", "YELLOW")
            _click_or_tap(page, el, merged_config, force=True)
            time.sleep(0.05)
            # FIXED: Utilisation de press_sequentially
            el.press_sequentially(str(value), delay=random.randint(delay_min + 20, delay_max + 20))
            logger.write(">>", f"{field_name} : '{value}' (typed)", "CYAN")
            _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
            
            # FIXED: Safe selector pour éviter crash sur apostrophes
            option_selector = f'*:has-text("{value}")'
            if page.locator(option_selector).count() > 0:
                _click_or_tap(page, page.locator(option_selector).last, merged_config, force=True)
                logger.write("OK", f"Option cliquee", "GREEN")
                return True
            
            logger.write("WARN", "Option non trouvee apres type", "YELLOW")
            return False
            
    except Exception as e:
        logger.write("ERR", f"Dropdown '{field_name}': {e}", "RED")
        # OPTIMISATION: traceback importé au niveau module
        traceback.print_exc()
        return False

def human_click(page: Page, s_data: Dict[str, Any], logger: Logger, config: Dict[str, Any], merged_config: Dict[str, Any], current_url: str = "") -> bool:
    """Clique sur un bouton avec recherche dynamique depuis AppConfig"""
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
        # #region agent log - capture working selectors
        # OPTIMISATION: json et os déjà importés au niveau module
        if element:
            try:
                _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                _debug_log_path = os.path.join(_root, ".cursor", "debug.log")
                os.makedirs(os.path.dirname(_debug_log_path), exist_ok=True)
                with open(_debug_log_path, "a", encoding="utf-8") as _f:
                    _f.write(json.dumps({"type": "SELECTOR_OK", "selector": selector, "used_alt": False}) + "\n")
            except: pass
        # #endregion
        if not element and selector_alt_list:
            for alt in selector_alt_list:
                element = find_element(page, alt, merged_config=merged_config)
                if element:
                    # #region agent log - capture working alt selectors
                    try:
                        _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
                        _debug_log_path = os.path.join(_root, ".cursor", "debug.log")
                        os.makedirs(os.path.dirname(_debug_log_path), exist_ok=True)
                        with open(_debug_log_path, "a", encoding="utf-8") as _f:
                            _f.write(json.dumps({"type": "SELECTOR_OK", "selector": alt, "used_alt": True, "original": selector}) + "\n")
                    except: pass
                    # #endregion
                    break
        
        # Charge les sélecteurs alternatifs depuis la config fusionnée
        fallback_selectors = merged_config.get('fallback_selectors', {})
        
        # Si non trouvé et c'est un bouton PayPal
        if not element and ("paypal" in selector.lower() or "card" in selector.lower()):
            logger.write("..", "Recherche bouton avec methodes alternatives...", "YELLOW")
            alternative_selectors = fallback_selectors.get('paypal_card_button', [])
            
            for alt_sel in alternative_selectors:
                element = find_element(page, alt_sel, merged_config=merged_config)
                if element:
                    logger.write("OK", f"Trouve avec : {alt_sel}", "GREEN")
                    break
        
        # Si c'est le bouton Pay final
        if not element and ("pay" in selector.lower() or "submit" in selector.lower()):
            logger.write("..", "Recherche bouton Pay avec methodes alternatives...", "YELLOW")
            pay_button_selectors = fallback_selectors.get('paypal_pay_button', [])
            
            for pay_sel in pay_button_selectors:
                element = find_element(page, pay_sel, merged_config=merged_config)
                if element:
                    logger.write("OK", f"Bouton Pay trouve avec : {pay_sel}", "GREEN")
                    break

        # --- NOUVELLE LOGIQUE PRODUCT_SELECTOR ---
        # Sur page produit (PDP), le bouton principal "Ajouter au panier" n'est pas dans un product-item
        # (le product_selector cible les listings / quick-add souvent cachés en mobile). On garde le sélecteur global.
        is_pdp = bool(current_url and "/products/" in current_url)
        if product_selector_template and current_url and not is_pdp:
            product_handle = current_url.split('/')[-1].split('?')[0]
            product_selector = product_selector_template.replace('{product_handle}', product_handle)
            logger.write("..", f"Recherche conteneur produit : {product_selector}", "YELLOW")
            product_container = find_element(page, product_selector, merged_config=merged_config)
            if product_container:
                logger.write("OK", "Conteneur produit trouvé.", "GREEN")
                # Cherche le bouton DANS le conteneur
                button_in_container = product_container.locator(selector)
                if button_in_container.count() > 0:
                    element = button_in_container.first
            else:
                logger.write("WARN", "Conteneur produit non trouvé, tentative avec le sélecteur global.", "YELLOW")
        
        if not element:
            # Ne pas afficher d'erreur si le bouton est optionnel (skip_if_not_found)
            if not s_data.get("skip_if_not_found"):
                logger.write("ERR", f"Bouton introuvable : {selector}", "RED")
            return False
        
        # Charge les paramètres de clic depuis la config fusionnée
        click_config = merged_config.get('click_behavior', {})
        max_retries = click_config.get('click_max_retries', 3)
        retry_interval = click_config.get('click_retry_interval', 1)
        
        # Attendre un élément cible si configuré (timeout depuis profil de vitesse)
        timeouts = merged_config.get("engine_settings", {}).get("timeouts", {})
        wait_before_sec = timeouts.get("wait_for_selector_before_sec", 3)
        _wait_for_selector_before(page, s_data, timeout_sec=wait_before_sec, merged_config=merged_config)
        click_timeout = timeouts.get("click_timeout_ms", merged_config.get("engine_settings", {}).get("click_timeout_ms", 2000))
        element_visible_wait_ms = timeouts.get("element_visible_wait_ms", 1500)
        force_click = s_data.get("force_click", False)
        # Scroll avant clic
        scroll_element_into_view(page, element, merged_config)
        # Attente visibilité sauf si force_click (ex: lien "hidden" dans modal Bootstrap)
        if not force_click:
            try:
                element.wait_for(state="visible", timeout=element_visible_wait_ms)
            except Exception as e_vis:
                raise
        
        # Clic (ou tap sur mobile) avec retry
        for attempt in range(max_retries):
            try:
                _click_or_tap(page, element, merged_config, timeout=click_timeout, force=force_click)
                logger.write("OK", "Clic effectue", "GREEN")
                return True
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.write("..", f"Retry clic (force=True) (tentative {attempt+2}/{max_retries})...", "YELLOW")
                    try:
                        _click_or_tap(page, element, merged_config, timeout=click_timeout, force=True)
                        logger.write("OK", "Clic force effectue", "GREEN")
                        return True
                    except:
                        pass
                    time.sleep(retry_interval)
                else:
                    logger.write("ERR", f"Clic echoue : {e}", "RED")
                    return False
        
        return False
        
    except Exception as e:
        logger.write("ERR", f"Erreur clic sur '{selector}': {e}", "RED")
        return False

def is_checkbox_checked(page: Page, selector: str, merged_config: Dict[str, Any] = None) -> bool:
    """Vérifie si une checkbox est cochée (multi-méthodes)"""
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
        except:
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
    except:
        return False

def handle_pickup_point_selection(page: Page, logger: Logger, strategy_config: Dict[str, Any], merged_config: Dict[str, Any] = None) -> bool:
    """Gère la sélection d'un point relais (page principale + iframes)."""
    # #region agent log - DEBUG ENTRY
    try:
        import json as _djson
        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
            _df.write(_djson.dumps({"hypothesisId":"A","location":"injection_engine.py:handle_pickup_point_selection:entry","message":"Entrée fonction pickup","data":{"strategy_config_keys":list(strategy_config.keys()) if strategy_config else None,"has_merged_config":merged_config is not None},"timestamp":int(time.time()*1000)}) + "\n")
    except: pass
    # #endregion
    if not strategy_config:
        logger.write("WARN", "Aucune stratégie de sélection de point relais définie.", "YELLOW")
        return True 

    # Récupérer les timeouts du profil de vitesse pour les fallbacks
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
    # #region agent log - DEBUG PARAMS
    try:
        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
            _df.write(_djson.dumps({"hypothesisId":"A","location":"injection_engine.py:handle_pickup_point_selection:params","message":"Paramètres extraits","data":{"strategy":strategy,"preferred_names":preferred_names,"fallback_to_first":fallback_to_first,"js_container_sel":strategy_config.get("js_fallback_container_selector")},"timestamp":int(time.time()*1000)}) + "\n")
    except: pass
    # #endregion
    
    logger.write("..", f"Stratégie de sélection du point relais : '{strategy}'", "CYAN")
    if strategy == "first_available":
        logger.write("INFO", "Mode : premier point relais disponible", "CYAN")
    elif preferred_names:
        logger.write("INFO", f"Points préférés : {preferred_names}", "CYAN")
        if fallback_to_first:
            logger.write("INFO", "Fallback : premier disponible si aucun préféré", "CYAN")
        else:
            logger.write("INFO", "Pas de fallback : échec si aucun préféré trouvé", "YELLOW")
    
    # Courte attente pour que la modale s'affiche (2 secondes max)
    time.sleep(min(strategy_config.get("wait_before_list_seconds", 2), 3))
    
    # PRIORITÉ 1 : Essayer IMMÉDIATEMENT avec JavaScript (plus rapide et robuste)
    # Cette approche détecte les points relais visibles sans dépendre de sélecteurs CSS spécifiques
    js_container_sel = strategy_config.get("js_fallback_container_selector", "[role='dialog'], [role='listbox'], [class*='modal'], [class*='drawer']")
    # #region agent log - DEBUG JS CALL
    try:
        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
            _df.write(_djson.dumps({"hypothesisId":"B","location":"injection_engine.py:handle_pickup_point_selection:before_js","message":"Avant appel JS","data":{"js_container_sel":js_container_sel,"preferred_names":preferred_names,"strategy":strategy},"timestamp":int(time.time()*1000)}) + "\n")
    except: pass
    # #endregion
    try:
        js_result = page.evaluate("""([containerSelector, preferredNames, fallbackToFirst, strategyMode]) => {
            var root = document.body;
            var dialog = document.querySelector(containerSelector);
            if (dialog && dialog.offsetParent !== null) root = dialog;
            
            // DEBUG: Tous les strongs trouvés
            var allStrongsRaw = Array.from(document.body.querySelectorAll("strong")).map(s => s.textContent.trim()).slice(0, 20);
            
            function isValidPickupName(text) {
                if (!text) return false;
                text = text.trim();
                if (text.includes('€') || text.includes('EUR')) return false;
                if (/^[\\d\\s,\\.]+$/.test(text)) return false;
                if (text.length < 3) return false;
                if (['Gratuit', 'Free', 'Total', 'Sous-total', 'Livraison'].includes(text)) return false;
                if (text.toLowerCase().includes('horaire')) return false;
                return true;
            }
            
            function findClickableAncestor(el, maxDepth) {
                var current = el.parentElement;
                var ancestorPath = [];
                for (var d = 1; d <= maxDepth && current && current !== document.body; d++) {
                    ancestorPath.push({tag: current.tagName, role: current.getAttribute('role'), cursor: getComputedStyle(current).cursor});
                    if (current.tagName === 'INPUT' && (current.type === 'radio' || current.type === 'checkbox')) return {el: current, path: ancestorPath};
                    if (current.tagName === 'LABEL') return {el: current, path: ancestorPath};
                    if (current.tagName === 'BUTTON' || ['button', 'option', 'radio', 'listitem'].includes(current.getAttribute('role'))) return {el: current, path: ancestorPath};
                    if (current.tagName === 'DIV' && getComputedStyle(current).cursor === 'pointer') return {el: current, path: ancestorPath};
                    current = current.parentElement;
                }
                return {el: el.parentElement && el.parentElement.parentElement ? el.parentElement.parentElement : el.parentElement, path: ancestorPath};
            }
            
            var strongs = root.querySelectorAll("strong");
            var validStrongs = [];
            var rejectedStrongs = [];
            for (var i = 0; i < strongs.length; i++) {
                var text = strongs[i].textContent;
                if (isValidPickupName(text)) {
                    validStrongs.push({el: strongs[i], text: text.trim()});
                } else {
                    rejectedStrongs.push(text ? text.trim() : '(empty)');
                }
            }
            
            var debugInfo = {
                dialogFound: !!dialog && dialog.offsetParent !== null,
                dialogSelector: containerSelector,
                validCount: validStrongs.length, 
                validTexts: validStrongs.slice(0,15).map(s => s.text),
                rejectedTexts: rejectedStrongs.slice(0,10),
                allStrongsRaw: allStrongsRaw,
                preferredNamesReceived: preferredNames,
                strategyModeReceived: strategyMode
            };
            
            // Si des noms préférés sont spécifiés et stratégie != first_available, les chercher d'abord
            if (strategyMode !== 'first_available' && preferredNames && preferredNames.length > 0) {
                var matchAttempts = [];
                for (var p = 0; p < preferredNames.length; p++) {
                    var prefName = preferredNames[p].toLowerCase();
                    for (var i = 0; i < validStrongs.length; i++) {
                        var domTextLower = validStrongs[i].text.toLowerCase();
                        var isMatch = domTextLower.includes(prefName);
                        matchAttempts.push({pref: prefName, dom: validStrongs[i].text, match: isMatch});
                        if (isMatch) {
                            var clickableResult = findClickableAncestor(validStrongs[i].el, 8);
                            var clickable = clickableResult.el;
                            if (clickable && clickable.offsetParent !== null) {
                                clickable.click();
                                return {clicked: true, method: 'js_preferred', clickedText: validStrongs[i].text, preferredIndex: p, debug: debugInfo, matchAttempts: matchAttempts, clickablePath: clickableResult.path};
                            } else {
                                matchAttempts.push({error: 'clickable_not_visible', clickable: clickable ? clickable.tagName : null, offsetParent: clickable ? !!clickable.offsetParent : null});
                            }
                        }
                    }
                }
                debugInfo.matchAttempts = matchAttempts;
                // Aucun préféré trouvé - vérifier fallback
                if (!fallbackToFirst) {
                    return {clicked: false, reason: 'no_preferred_found', debug: debugInfo};
                }
            }
            
            // Fallback ou first_available : cliquer sur le premier point valide
            for (var i = 0; i < validStrongs.length; i++) {
                var clickableResult = findClickableAncestor(validStrongs[i].el, 8);
                var clickable = clickableResult.el;
                if (clickable && clickable.offsetParent !== null) {
                    clickable.click();
                    return {clicked: true, method: 'js_first_available', clickedText: validStrongs[i].text, debug: debugInfo};
                }
            }
            
            return {clicked: false, debug: debugInfo};
        }""", [js_container_sel, preferred_names, fallback_to_first, strategy])
        
        # #region agent log - DEBUG JS RESULT
        try:
            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                _df.write(_djson.dumps({"hypothesisId":"BCDE","location":"injection_engine.py:handle_pickup_point_selection:js_result","message":"Résultat JS","data":{"js_result":js_result},"timestamp":int(time.time()*1000)}) + "\n")
        except: pass
        # #endregion
        if js_result:
            if js_result.get("clicked"):
                clicked_text = js_result.get("clickedText", "?")
                method = js_result.get("method", "?")
                if method == "js_preferred":
                    pref_idx = js_result.get("preferredIndex", 0)
                    logger.write("OK", f"Point relais préféré #{pref_idx+1} sélectionné : {clicked_text}", "GREEN")
                else:
                    logger.write("OK", f"Premier point relais disponible : {clicked_text}", "GREEN")
                return True
            elif js_result.get("reason") == "no_preferred_found":
                logger.write("WARN", "Aucun point relais préféré trouvé (pas de fallback configuré)", "YELLOW")
                return False
    except Exception as e:
        # #region agent log - DEBUG JS ERROR
        try:
            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                _df.write(_djson.dumps({"hypothesisId":"B","location":"injection_engine.py:handle_pickup_point_selection:js_error","message":"Erreur JS","data":{"error":str(e)},"timestamp":int(time.time()*1000)}) + "\n")
        except: pass
        # #endregion
        logger.write("..", f"JS fallback: {e}", "YELLOW")
    
    # PRIORITÉ 2 : Fallback - attendre les sélecteurs CSS (si JavaScript échoue)
    per_selector_initial_timeout = min(int(wait_timeout_seconds * 1000 / 8), 2500)
    all_list_sel = [list_container_selector] + (list_container_selector_alt if isinstance(list_container_selector_alt, (list, tuple)) else [list_container_selector_alt] if list_container_selector_alt else [])
    list_found = False
    for sel in all_list_sel:
        if not sel:
            continue
        try:
            page.wait_for_selector(sel, state="attached", timeout=per_selector_initial_timeout)
            list_found = True
            break
        except Exception:
            pass
    
    all_list_selectors = [list_container_selector] + list_container_selector_alt if list_container_selector else list_container_selector_alt
    all_item_selectors = [item_selector] + item_selector_alt if item_selector else item_selector_alt
    overall_timeout_sec = int(strategy_config.get("overall_timeout_seconds", pickup_point_wait / 100))  # Réduit
    per_selector_timeout_ms = int(strategy_config.get("per_selector_timeout_ms", pickup_point_wait))
    timeout_ms = min(per_selector_timeout_ms, int(wait_timeout_seconds * 1000))
    quick_fallback_timeout_ms = int(strategy_config.get("quick_fallback_timeout_ms", pickup_quick_fallback))
    start_time = time.time()

    js_container_sel = strategy_config.get("js_fallback_container_selector", "[role='dialog'], [role='listbox'], [class*='modal'], [class*='drawer']")
    js_list_sel = strategy_config.get("js_fallback_list_candidate_selector", "[class*='list'], [class*='item'], [class*='pickup'], [class*='relais']")

    # Fallback JavaScript : trouve et clique le premier point relais (sélecteurs depuis JSON)
    if strategy == "first_available" and js_container_sel:
        try:
            clicked = page.evaluate("""([containerSelector, listCandidateSelector]) => {
                var root = document.body;
                var dialog = document.querySelector(containerSelector);
                if (dialog) root = dialog;
                
                // Fonction pour vérifier si un texte ressemble à un nom de point relais (pas un prix)
                function isValidPickupName(text) {
                    if (!text) return false;
                    text = text.trim();
                    if (text.includes('€') || text.includes('EUR')) return false;
                    if (/^[\\d\\s,\\.]+$/.test(text)) return false;
                    if (text.length < 3) return false;
                    if (['Gratuit', 'Free', 'Total', 'Sous-total', 'Livraison'].includes(text)) return false;
                    if (text.toLowerCase().includes('horaire')) return false;
                    return true;
                }
                
                // Fonction pour trouver l'ancêtre cliquable (input, button, [role], ou élément avec onclick/cursor)
                // IMPORTANT: On commence depuis le PARENT de l'élément, et on cherche des éléments interactifs réels
                function findClickableAncestor(el, maxDepth) {
                    var current = el.parentElement;  // Commencer depuis le parent!
                    var ancestors = [];
                    var firstCursorPointer = null;
                    
                    for (var d = 1; d <= maxDepth && current && current !== document.body; d++) {
                        var info = {
                            tag: current.tagName,
                            role: current.getAttribute('role'),
                            classes: (current.className || '').toString().slice(0,80),
                            hasOnclick: !!current.onclick,
                            cursor: getComputedStyle(current).cursor,
                            depth: d
                        };
                        ancestors.push(info);
                        
                        // Priorité 1: input radio/checkbox
                        if (current.tagName === 'INPUT' && (current.type === 'radio' || current.type === 'checkbox')) {
                            return {el: current, depth: d, type: 'input_' + current.type, ancestors: ancestors};
                        }
                        // Priorité 2: label
                        if (current.tagName === 'LABEL') {
                            return {el: current, depth: d, type: 'label', ancestors: ancestors};
                        }
                        // Priorité 3: button ou [role='button'/'option'/'radio'/'listitem']
                        if (current.tagName === 'BUTTON' || ['button', 'option', 'radio', 'listitem'].includes(current.getAttribute('role'))) {
                            return {el: current, depth: d, type: 'button_or_role', ancestors: ancestors};
                        }
                        // Mémoriser le premier élément DIV avec cursor:pointer (souvent l'élément de liste cliquable)
                        if (!firstCursorPointer && current.tagName === 'DIV' && getComputedStyle(current).cursor === 'pointer') {
                            firstCursorPointer = {el: current, depth: d, type: 'div_cursor_pointer', ancestors: ancestors.slice()};
                        }
                        current = current.parentElement;
                    }
                    // Si on a trouvé un DIV avec cursor:pointer, l'utiliser
                    if (firstCursorPointer) {
                        return firstCursorPointer;
                    }
                    // Sinon, utiliser le grand-parent (depth 2) qui est souvent l'item de liste
                    var grandparent = el.parentElement && el.parentElement.parentElement;
                    if (grandparent && grandparent.offsetParent !== null) {
                        return {el: grandparent, depth: 2, type: 'grandparent_fallback', ancestors: ancestors};
                    }
                    return {el: el.parentElement, depth: 1, type: 'parent_fallback', ancestors: ancestors};
                }
                
                var strongs = root.querySelectorAll("strong");
                var validStrongs = [];
                for (var i = 0; i < strongs.length; i++) {
                    var text = strongs[i].textContent;
                    if (isValidPickupName(text)) {
                        validStrongs.push({el: strongs[i], text: text});
                    }
                }
                
                var debugInfo = {validCount: validStrongs.length, validTexts: validStrongs.slice(0,5).map(s => s.text)};
                
                // Cliquer sur le premier strong valide en trouvant le bon ancêtre cliquable
                for (var i = 0; i < validStrongs.length; i++) {
                    var clickable = findClickableAncestor(validStrongs[i].el, 8);
                    debugInfo.clickableInfo = {type: clickable.type, depth: clickable.depth, ancestors: clickable.ancestors};
                    if (clickable.el && clickable.el.offsetParent !== null) {
                        clickable.el.click();
                        return {clicked: true, method: 'smart_ancestor_' + clickable.type, dialogFound: !!dialog, clickedText: validStrongs[i].text, debug: debugInfo};
                    }
                }
                
                var opt = root.querySelector("[role='option']");
                if (opt && opt.offsetParent !== null) { opt.click(); return {clicked: true, method: 'option', dialogFound: !!dialog, debug: debugInfo}; }
                
                if (listCandidateSelector) {
                    var listCandidates = document.querySelectorAll(listCandidateSelector);
                    for (var j = 0; j < listCandidates.length; j++) {
                        var s = listCandidates[j].querySelector("strong");
                        if (s && isValidPickupName(s.textContent)) {
                            var clickable = findClickableAncestor(s, 8);
                            if (clickable.el && clickable.el.offsetParent !== null) {
                                clickable.el.click();
                                return {clicked: true, method: 'list_smart_' + clickable.type, dialogFound: !!dialog, clickedText: s.textContent, debug: debugInfo};
                            }
                        }
                    }
                }
                return {clicked: false, dialogFound: !!dialog, strongsCount: strongs.length, debug: debugInfo};
            }""", [js_container_sel, js_list_sel])
            if clicked and clicked.get("clicked"):
                clicked_text = clicked.get("clickedText", "?")
                method = clicked.get("method", "?")
                logger.write("OK", f"Point relais sélectionné ({method}): {clicked_text}", "GREEN")
                return True
        except Exception as e:
            logger.write("..", f"JS fallback point relais : {e}", "YELLOW")

    # Essai rapide : sélecteurs depuis JSON (quick_fallback_selectors)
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
            except Exception:
                continue
    # Dernier recours : premier <strong> dans un scope (strong_parent_scopes depuis JSON)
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
            except Exception:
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
                    except Exception as e:
                        continue
            except Exception as e:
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
        except Exception:
            continue

    # Fallback final : fallback_selectors depuis JSON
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
            except Exception:
                continue

    elapsed = int(time.time() - start_time)
    logger.write("ERR", f"Point relais non sélectionné après {elapsed}s (timeout {overall_timeout_sec}s).", "RED")
    # Snapshot DOM pour débogage (sélecteur depuis JSON dom_snapshot_selectors)
    snapshot_sel = strategy_config.get("dom_snapshot_selectors", "[role='dialog'], [class*='modal'], [class*='drawer']")
    try:
        dom_snapshot = page.evaluate("""(dialogSelector) => {
            var dialogs = document.querySelectorAll(dialogSelector);
            var strongs = document.querySelectorAll("strong");
            var opts = document.querySelectorAll("[role='option']");
            return {
                dialogs: dialogs.length,
                strongs: strongs.length,
                options: opts.length,
                firstStrongParentTag: strongs[0] ? (strongs[0].parentElement ? strongs[0].parentElement.tagName : null) : null,
                firstStrongText: strongs[0] ? (strongs[0].textContent || '').slice(0, 40) : null
            };
        }""", snapshot_sel)
        logger.write("..", f"DOM snapshot: {dom_snapshot}", "YELLOW")
    except Exception:
        pass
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

def _apply_field_transforms(field_name: str, value: Any, config: Dict[str, Any]) -> Any:
    """Applique les field_transforms du site (ex: zip 69000->69001, phone +33->0)."""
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

def compare_values(current_raw: str, expected_raw: Any, should_clean_digits: bool) -> bool:
    """Compare deux valeurs, en nettoyant les chiffres si nécessaire"""
    if should_clean_digits:
        c_curr = clean_digits(current_raw)
        c_exp = clean_digits(expected_raw)
        if not c_curr or not c_exp:
            return c_curr == c_exp
        return c_curr.endswith(c_exp) or c_exp.endswith(c_curr)
    return (current_raw or "").strip().lower() == str(expected_raw).strip().lower()

def _get_current_field_value(page: Page, s_data: Dict[str, Any], field_name: str, merged_config: Dict[str, Any] = None) -> Optional[str]:
    """Lit la valeur actuelle d'un champ (input ou select) sur la page. Retourne None si absent ou vide.
    Pour les iframes (Mollie/Stripe), vérifie les indicateurs de validation du conteneur parent.
    OPTIMISÉ: Utilise une méthode rapide sans attente pour la vérification des cookies."""
    selector, selector_alt = _effective_selectors(s_data, merged_config or {})
    
    # Pour les iframes de paiement : vérifier les indicateurs de validation Mollie/Stripe
    if "iframe" in selector.lower():
        return _check_iframe_field_status(page, selector, field_name)
    
    # Pour email : eviter les champs popup/newsletter (querySelector peut cibler le mauvais)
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


def _check_iframe_field_status(page: Page, iframe_selector: str, field_name: str) -> Optional[str]:
    """
    Vérifie l'état d'un champ iframe (Mollie/Stripe) via les indicateurs de validation.
    Retourne:
    - "__IFRAME_VALID__" si le champ semble valide (classes valid, filled, etc.)
    - "__IFRAME_ERROR__" si le champ a une erreur
    - "__IFRAME_EMPTY__" si le champ semble vide
    - "__IFRAME_UNKNOWN__" si impossible à déterminer
    """
    try:
        # Extraire le sélecteur du conteneur parent (sans "iframe")
        container_selector = iframe_selector.replace(" iframe", "").replace("iframe", "").strip()
        if not container_selector:
            # Fallback : chercher le div parent de l'iframe
            container_selector = iframe_selector
        
        # Vérifier les indicateurs de validation Mollie/Stripe sur le conteneur
        status = page.evaluate("""(containerSel) => {
            // Trouver le conteneur ou l'iframe
            let container = document.querySelector(containerSel);
            if (!container) {
                // Essayer de trouver l'iframe et remonter au parent
                const iframe = document.querySelector(containerSel + ' iframe') || document.querySelector(containerSel);
                container = iframe ? iframe.parentElement : null;
            }
            if (!container) return 'unknown';
            
            // Vérifier les classes et attributs sur le conteneur et ses parents
            const checkElement = (el) => {
                if (!el) return null;
                const classes = (el.className || '').toLowerCase();
                const attrs = {
                    ariaInvalid: el.getAttribute('aria-invalid'),
                    dataValid: el.getAttribute('data-valid'),
                    dataFilled: el.getAttribute('data-filled'),
                    dataError: el.getAttribute('data-error')
                };
                
                // Indicateurs d'erreur
                if (classes.includes('error') || classes.includes('invalid') || 
                    attrs.ariaInvalid === 'true' || attrs.dataError === 'true') {
                    return 'error';
                }
                
                // Indicateurs de validité
                if (classes.includes('valid') || classes.includes('--valid') ||
                    attrs.dataValid === 'true') {
                    return 'valid';
                }
                
                // Indicateurs de champ rempli
                if (classes.includes('filled') || classes.includes('--filled') ||
                    classes.includes('has-value') || attrs.dataFilled === 'true') {
                    return 'filled';
                }
                
                return null;
            };
            
            // Vérifier le conteneur et ses parents (jusqu'à 3 niveaux)
            let el = container;
            for (let i = 0; i < 4 && el; i++) {
                const status = checkElement(el);
                if (status) return status;
                el = el.parentElement;
            }
            
            // Vérifier aussi les enfants directs
            for (const child of container.children) {
                const status = checkElement(child);
                if (status) return status;
            }
            
            // Vérifier si l'iframe a du contenu (taille non nulle)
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

def _detect_field_error_message(page: Page, s_data: Dict[str, Any], field_name: str) -> Optional[str]:
    """
    Détecte les messages d'erreur affichés sous/près d'un champ.
    Cherche les éléments avec classes/attributs d'erreur (error, invalid, etc.) 
    à proximité du champ (siblings, parents, etc.).
    Retourne le message d'erreur si trouvé, None sinon.
    """
    selector = s_data.get("selector", "")
    if not selector:
        return None
    
    try:
        # Chercher le message d'erreur près du champ
        error_message = page.evaluate("""(fieldSelector) => {
            const field = document.querySelector(fieldSelector);
            if (!field) return null;
            
            // Sélecteurs communs pour les messages d'erreur
            const errorSelectors = [
                '.error', '.error-message', '.field-error', '.input-error',
                '.invalid-feedback', '.validation-error', '.form-error',
                '[class*="error"]', '[class*="invalid"]',
                '.help-block.text-danger', '.text-error', '.text-danger',
                '[role="alert"]', '[aria-invalid="true"] + *'
            ];
            
            // Chercher dans les siblings (frères) du champ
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
            
            // Chercher dans le parent du champ
            const checkParent = (el, depth = 0) => {
                if (!el || depth > 3) return null;
                const parent = el.parentElement;
                if (!parent) return null;
                
                for (const sel of errorSelectors) {
                    const errorEl = parent.querySelector(sel);
                    if (errorEl && errorEl !== el) {
                        const text = (errorEl.textContent || '').trim();
                        // Vérifier que c'est visible
                        const style = window.getComputedStyle(errorEl);
                        if (text && text.length < 200 && style.display !== 'none' && style.visibility !== 'hidden') {
                            return text;
                        }
                    }
                }
                
                // Remonter d'un niveau
                return checkParent(parent, depth + 1);
            };
            
            // Chercher aussi les éléments avec aria-describedby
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
            
            // Essayer siblings d'abord
            let error = checkSiblings(field);
            if (error) return error;
            
            // Puis parents
            error = checkParent(field);
            if (error) return error;
            
            // Vérifier aussi le label associé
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


def check_for_errors(page: Page, config: Dict[str, Any], logger: Logger, timing: str = "after_verify") -> Optional[str]:
    """Vérifie si une erreur est affichée sur la page (selon le timing configuré)"""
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
            if (error := find_error_in_context(page, handler["trigger_text"], handler)): return error
            for frame in page.frames:
                if (error := find_error_in_context(frame, handler["trigger_text"], handler)): return error
        except Exception:
            pass
    
    return None

def verify_and_retry_phase(page: Page, config: Dict[str, Any], logger: Logger, data_map: Dict[str, Any], full_identity: Dict[str, Any], filled_fields: List[str], active_rules: Set[str], country_codes: Dict[str, str], merged_config: Dict[str, Any], phase: str = "") -> bool:
    """Vérifie et corrige les champs avec logique intelligente pour les checkboxes.
    En mode hybride (on_step_failed_callback), si la vérification échoue après retries,
    demande à l'utilisateur de corriger manuellement au lieu d'arrêter."""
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
                        for field_name in linked_fields:
                            if field_name not in filled_fields:
                                continue
                            s_data = sel.get(field_name, {})
                            eff_sel, _ = _effective_selectors(s_data, merged_config)
                            el = find_element(page, eff_sel, merged_config=merged_config)
                            if el and el.is_editable():
                                current_val = el.input_value()
                                if not current_val or current_val.strip() == "":
                                    any_field_empty = True
                                    logger.write("!!", f"Champ {field_name} vide (lie a {rule_name})", "YELLOW")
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
            
            for field_name in filled_fields:
                if field_name in fields_to_retry:
                    continue
                s_data = sel.get(field_name, {})
                if s_data.get("skip_verify"):
                    continue
                if "password" in field_name.lower() or s_data.get("verify_as") == "skip":
                    continue
                is_dropdown = "dropdown" in s_data.get("interaction", "")
                if is_dropdown:
                    continue

                # D'abord vérifier s'il y a un message d'erreur sous le champ
                field_error_msg = _detect_field_error_message(page, s_data, field_name)
                if field_error_msg:
                    logger.write("!!", f"{field_name} : message d'erreur détecté → '{field_error_msg[:60]}'", "YELLOW")
                    fields_to_retry.append(field_name)
                    continue

                current_raw = _get_current_field_value(page, s_data, field_name, merged_config)
                if current_raw is None:
                    continue
                
                # Champs iframe (Mollie/Stripe) : vérifier via les indicateurs de validation
                if current_raw.startswith("__IFRAME_"):
                    if current_raw == "__IFRAME_ERROR__":
                        logger.write("!!", f"{field_name} iframe : erreur détectée", "YELLOW")
                        fields_to_retry.append(field_name)
                    elif current_raw == "__IFRAME_VALID__":
                        # Champ valide, continuer
                        pass
                    elif current_raw in ("__IFRAME_PRESENT__", "__IFRAME_UNKNOWN__"):
                        # Pas d'indicateur clair, on suppose OK si déjà rempli une fois
                        pass
                    continue
                
                if not current_raw or current_raw.strip() == "":
                    # Ré-évaluation immédiate sans attente fixe
                    current_raw = _get_current_field_value(page, s_data, field_name, merged_config) or ""

                expected_raw = get_field_value(field_name, {"identity": full_identity, "payment": full_identity, "_site_domain": merged_config.get("_site_domain", "")}, s_data, country_codes)
                expected_raw = _apply_field_transforms(field_name, expected_raw, config)

                if field_name == "phone_paypal":
                    country_code = _identity_country_code(full_identity, country_codes)
                    current_raw = _phone_national_for_paypal(current_raw, country_code) or current_raw

                # Champs PayPal en iframe : la lecture DOM renvoie souvent '' alors que le champ est bien rempli ; ne pas déclencher de correction
                if field_name.endswith("_paypal") and (not current_raw or current_raw.strip() == "") and expected_raw and str(expected_raw).strip():
                    continue

                should_clean_digits = s_data.get("verify_as") == "digits_only" or any(k in field_name.lower() for k in digit_keywords)
                is_match = compare_values(current_raw, expected_raw, should_clean_digits)

                if not is_match:
                    logger.write("!!", f"{field_name} incorrect : '{current_raw}' != '{expected_raw}'", "YELLOW")
                    fields_to_retry.append(field_name)
            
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
            
            for field_name in fields_to_retry:
                s_data = sel.get(field_name, {})
                linked_rule = s_data.get("linked_to_rule")
                if linked_rule in checkboxes_that_clear_fields:
                    fields_risky.append(field_name)
                else:
                    fields_safe.append(field_name)
            
            for field_name in fields_safe:
                value_to_retry = data_map.get(field_name)
                s_data = sel.get(field_name, {})
                selector, _ = _effective_selectors(s_data, merged_config)
                # Utiliser fill_iframe_input pour les champs iframe (Mollie/Stripe)
                if "iframe" in selector.lower():
                    fill_iframe_input(page, selector, value_to_retry, field_name, logger, merged_config)
                else:
                    secure_fill_input(page, s_data, value_to_retry, field_name, logger, full_identity, config, country_codes, merged_config)
            
            for rule_name in checkboxes_that_clear_fields:
                chk_data = checkboxes_config.get(rule_name)
                if chk_data:
                    logger.write("..", f"Re-coche (risky) : {rule_name}", "YELLOW")
                    human_click(page, chk_data, logger, config, merged_config)
                    _wait_after_selector(page, chk_data, "wait_for_selector_after", 0.2)
            
            for field_name in fields_risky:
                value_to_retry = data_map.get(field_name)
                s_data = sel.get(field_name, {})
                selector, _ = _effective_selectors(s_data, merged_config)
                # Utiliser fill_iframe_input pour les champs iframe (Mollie/Stripe)
                if "iframe" in selector.lower():
                    fill_iframe_input(page, selector, value_to_retry, field_name, logger, merged_config)
                else:
                    secure_fill_input(page, s_data, value_to_retry, field_name, logger, full_identity, config, country_codes, merged_config)
            
            # Court délai de stabilité DOM (pas d'attente fixe longue)
            time.sleep(0.2)
        
        # Échec après max_retries : en mode hybride, demander à l'utilisateur de corriger manuellement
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
            except Exception as cb_err:
                logger.write("WARN", f"Callback verification: {cb_err}", "YELLOW")
        
        # Afficher les champs qui posent encore problème
        if fields_to_retry:
            logger.write("ERR", f"Champs en erreur apres {max_retries} tentatives : {', '.join(fields_to_retry)}", "RED")
        if checkboxes_to_retry:
            logger.write("ERR", f"Checkboxes en erreur : {', '.join(checkboxes_to_retry)}", "RED")
        logger.write("ERR", "Echec verification - impossible de corriger les champs", "RED")
        return False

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
            pass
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
        pass
    
    if confirmation_selectors:
        found = False
        for sel in confirmation_selectors:
            try:
                page.wait_for_selector(sel, state="visible", timeout=confirmation_timeout_ms // max(1, len(confirmation_selectors)))
                logger.write("OK", f"Page de confirmation visible", "GREEN")
                found = True
                break
            except Exception:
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
def run_injection(page: Page, pm: 'ProfileManager', config: Dict[str, Any], logger: Logger, country_codes: Dict[str, str], app_config: 'AppConfig', urls: list[str], had_cookies_before_navigation: bool = False, test_mode: bool = False, on_step_failed_callback=None):
    """Fonction principale d'injection - Tout parametré depuis JSON.
    had_cookies_before_navigation: True si des cookies ont été chargés depuis le fichier avant toute navigation
    (sinon on ne va pas vérifier le panier au début, car sans cookies il est vide).
    test_mode: True pour s'arrêter avant la validation finale du paiement.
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

    navigation_state: Dict[str, Any] = {"last_goto_time": None}

    _start_pause_key_listener_if_needed(merged_config)
    
    # Installer le listener d'interactions utilisateur (pause auto si clic/scroll/frappe manuelle)
    if merged_config.get("engine_settings", {}).get("pause_on_key", False):
        _install_user_interaction_listener(page)

    # #region agent log - DEBUG CLICK RECORDER EN TEMPS RÉEL
    # Capturer les clics manuels en temps réel via les événements console
    def _on_console_message(msg):
        """Capture les messages console [CLICK_RECORDED] et les sauvegarde immédiatement."""
        try:
            text = msg.text
            # Log TOUS les messages console pour debug
            if '[CLICK' in text or 'CLICK' in text.upper():
                import json as _djson
                with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                    _df.write(_djson.dumps({"hypothesisId":"CONSOLE","location":"console_msg","message":"Message console capturé","data":{"text":text[:500]},"timestamp":int(time.time()*1000)}) + "\n")
            if text.startswith('[CLICK_RECORDED]'):
                import json as _djson
                click_json = text.replace('[CLICK_RECORDED]', '').strip()
                click_data = _djson.loads(click_json)
                with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                    _df.write(_djson.dumps({"hypothesisId":"CLICK","location":"manual_click","message":"Clic manuel enregistré","data":click_data,"timestamp":int(time.time()*1000)}) + "\n")
        except Exception as e:
            try:
                with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                    _df.write(_djson.dumps({"hypothesisId":"ERROR","location":"console_handler","message":"Erreur handler console","data":{"error":str(e)},"timestamp":int(time.time()*1000)}) + "\n")
            except: pass
    
    try:
        page.on("console", _on_console_message)
        # Utiliser add_init_script pour que le script soit exécuté sur CHAQUE page
        page.context.add_init_script("""() => {
            if (window._clickRecorderInstalled) return;
            window._clickRecorderInstalled = true;
            
            document.addEventListener('click', function(e) {
                const el = e.target;
                const path = [];
                let current = el;
                for (let i = 0; i < 6 && current && current !== document.body; i++) {
                    const info = {
                        tag: current.tagName,
                        id: current.id || null,
                        classes: Array.from(current.classList).slice(0, 5),
                        role: current.getAttribute('role'),
                        type: current.getAttribute('type'),
                        name: current.getAttribute('name'),
                        text: (current.textContent || '').trim().substring(0, 80)
                    };
                    path.push(info);
                    current = current.parentElement;
                }
                
                const clickData = {
                    ts: Date.now(),
                    tag: el.tagName,
                    id: el.id || null,
                    cls: Array.from(el.classList).slice(0, 5),
                    txt: (el.textContent || '').trim().substring(0, 100),
                    role: el.getAttribute('role'),
                    type: el.getAttribute('type'),
                    path: path
                };
                console.log('[CLICK_RECORDED]', JSON.stringify(clickData));
            }, true);
        }""")
        logger.write("DEBUG", "Enregistreur de clics TEMPS RÉEL installé", "MAGENTA")
        # Log confirmation dans le fichier debug
        try:
            import json as _djson
            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                _df.write(_djson.dumps({"hypothesisId":"SETUP","location":"click_recorder","message":"Enregistreur de clics installé avec succès","data":{"page_url":page.url},"timestamp":int(time.time()*1000)}) + "\n")
        except: pass
    except Exception as e:
        logger.write("DEBUG", f"Erreur installation enregistreur: {e}", "YELLOW")
        try:
            import json as _djson
            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                _df.write(_djson.dumps({"hypothesisId":"ERROR","location":"click_recorder_setup","message":"Erreur installation enregistreur","data":{"error":str(e)},"timestamp":int(time.time()*1000)}) + "\n")
        except: pass
    # #endregion

    # --- SURCHARGE DES PRÉFÉRENCES DE LIVRAISON DEPUIS LE PROFIL ---
    livraison_profil = ident.get("livraison", {})
    liv_type = livraison_profil.get("type", "").lower()
    # #region agent log - DEBUG LIVRAISON PROFIL
    try:
        import json as _djson
        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
            _df.write(_djson.dumps({"hypothesisId":"A","location":"injection_engine.py:run_injection:livraison_profil","message":"Données livraison du profil","data":{"livraison_profil":livraison_profil,"liv_type":liv_type},"timestamp":int(time.time()*1000)}) + "\n")
    except: pass
    # #endregion
    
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
                # #region agent log - DEBUG CONFIG PICKUP
                try:
                    import json as _djson
                    with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                        _df.write(_djson.dumps({"hypothesisId":"A","location":"injection_engine.py:run_checkout:config_pickup","message":"Config pickup avant modification","data":{"shipping_method":shipping_method,"liv_strategy":liv_strategy,"preferred_points":preferred_points,"strategy_config_before":strategy_config.get("preferred_names") if strategy_config else None},"timestamp":int(time.time()*1000)}) + "\n")
                except: pass
                # #endregion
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
                    # #region agent log - DEBUG CONFIG PICKUP AFTER
                    try:
                        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                            _df.write(_djson.dumps({"hypothesisId":"A","location":"injection_engine.py:run_checkout:config_pickup_after","message":"Config pickup après modification","data":{"strategy_final":strategy_config.get("strategy"),"preferred_names_final":strategy_config.get("preferred_names"),"fallback_final":strategy_config.get("fallback_to_first")},"timestamp":int(time.time()*1000)}) + "\n")
                    except: pass
                    # #endregion

    sel = config.get("selectors", {})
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
    except:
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

    data_map = {
        "quantity_input": str(config.get("settings", {}).get("quantity_to_inject", 1)),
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
        # Récupérer timeouts du profil
        wait_visible_ms = _get_timeout(merged_config, "wait_visible_ms", 600)
        wait_attached_ms = _get_timeout(merged_config, "wait_attached_ms", 800)
        scroll_timeout = _get_timeout(merged_config, "scroll_into_view_ms", 200)
        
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
                except Exception:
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
                except Exception:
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
                    except Exception:
                        continue
                if not found:
                    raise TimeoutError(f"Aucun des {n} elements correspondant a visible dans le delai.")
            logger.write("OK", "Page prete", "GREEN")
        except Exception as e:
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
                    except Exception:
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
            except Exception as e:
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
                                except Exception:
                                    time.sleep(0.3)
                        except Exception as e:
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
                                except Exception as e:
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
                                except Exception:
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
                    except Exception:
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
                                    except Exception:
                                        time.sleep(0.5)
                            except Exception as e:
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
            except Exception as e:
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
                page.goto(url, timeout=_get_global_timeout("page_goto_timeout_ms", 60000))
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
                        except Exception as e:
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
                        except Exception:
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

    phases_to_skip = get_phases_to_skip(config)
    checkout_method_pref = config.get("settings", {}).get("checkout_method_preference")
    
    # Compter les phases actives pour détecter la dernière (mode test)
    all_phases = get_phases_order(config)
    active_phases = [p for p in all_phases if p not in phases_to_skip]
    total_active_phases = len(active_phases)

    phase_idx = 0
    while phase_idx < len(all_phases):
        phase = all_phases[phase_idx]
        # Vérification pause au début de chaque phase
        _check_pause(merged_config, logger)
        
        if phase in phases_to_skip:
            logger.write("SKIP", f"Phase '{phase}' sautée par la méthode de checkout '{checkout_method_pref}'.", "YELLOW")
            phase_idx += 1
            continue

        if should_skip_cart_phase(phase, cart_phase_name, len(urls), cart_already_handled):
            logger.write("SKIP", f"Phase '{phase}' déjà gérée (panier + checkout).", "YELLOW")
            phase_idx += 1
            continue

        # Détection dynamique : si la phase attendue n'a pas ses éléments, chercher si on est sur une phase ultérieure (cookies, redirect)
        detect_dynamic = exec_settings.get("detect_phase_dynamically", False)
        if detect_dynamic and phase_idx > 0:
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

        logger.write("===", f"PHASE {phase.upper()}", "YELLOW")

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
                iframe_wait_sel = exec_settings.get("phase_5_iframe_wait_selector", "")
                if iframe_wait_sel:
                    logger.write("..", "Attente iframe paiement (explicite)...", "YELLOW")
                    try:
                        page.wait_for_selector(iframe_wait_sel, state="attached", timeout=payment_phase_timeout)
                        logger.write("OK", "Iframe paiement détectée", "GREEN")
                    except Exception as e:
                        logger.write("WARN", f"Timeout attente iframe: {e}", "YELLOW")
                elif exec_settings.get("phase_5_initial_wait_sec", 0):
                    wait_sec = float(exec_settings["phase_5_initial_wait_sec"])
                    logger.write("..", f"Attente iframe paiement ({wait_sec}s)...", "YELLOW")
                    time.sleep(wait_sec)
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
                        # #region agent log - DEBUG PICKUP ALREADY SELECTED
                        try:
                            import json as _djson
                            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                _df.write(_djson.dumps({"hypothesisId":"F","location":"injection_engine.py:phase3:pickup_already_check","message":"Vérification point déjà sélectionné","data":{"_pickup_already_selected":_pickup_already_selected,"step_name":step_name},"timestamp":int(time.time()*1000)}) + "\n")
                        except: pass
                        # #endregion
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
                            # #region agent log - DEBUG PREFERRED CHECK
                            try:
                                with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                    _df.write(_djson.dumps({"hypothesisId":"F","location":"injection_engine.py:phase3:is_preferred_check","message":"Comparaison point préféré","data":{"current_point":current_point,"preferred_names":preferred_names,"is_preferred_point":is_preferred_point,"indicator":indicator},"timestamp":int(time.time()*1000)}) + "\n")
                            except: pass
                            # #endregion
                            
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
                                # #region agent log - DEBUG CHANGE BUTTON
                                try:
                                    with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                        _df.write(_djson.dumps({"hypothesisId":"F","location":"injection_engine.py:phase3:change_button_result","message":"Résultat clic bouton Changer","data":{"change_button_clicked":change_button_clicked},"timestamp":int(time.time()*1000)}) + "\n")
                                except: pass
                                # #endregion
                                if change_button_clicked:
                                    time.sleep(2)  # Attendre l'ouverture de la modale
                                    # #region agent log - DEBUG AFTER CHANGE SLEEP
                                    try:
                                        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                            _df.write(_djson.dumps({"hypothesisId":"G","location":"injection_engine.py:phase3:after_change_sleep","message":"Après sleep, avant sélection","data":{"will_call_handle_pickup":True},"timestamp":int(time.time()*1000)}) + "\n")
                                    except: pass
                                    # #endregion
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
                                # #region agent log - DEBUG ACCEPT CURRENT
                                try:
                                    with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                        _df.write(_djson.dumps({"hypothesisId":"F","location":"injection_engine.py:phase3:accept_current","message":"Point accepté tel quel (pas de préférence ou nom non détecté)","data":{"current_point":current_point,"preferred_names":preferred_names},"timestamp":int(time.time()*1000)}) + "\n")
                                except: pass
                                # #endregion
                                if current_point:
                                    logger.write("OK", f"Point relais déjà sélectionné : {current_point}", "GREEN")
                                else:
                                    logger.write("OK", f"Point relais déjà configuré", "GREEN")
                                continue
                    except Exception as e:
                        logger.write("..", f"Vérification point relais: {e}", "YELLOW")
                    
                    # #region agent log - DEBUG BEFORE SELECTION
                    try:
                        with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                            _df.write(_djson.dumps({"hypothesisId":"H","location":"injection_engine.py:phase3:before_selection_attempt","message":"Avant tentative sélection point relais","data":{"step_name":step_name,"strategy_config_keys":list(strategy_config.keys()) if strategy_config else None},"timestamp":int(time.time()*1000)}) + "\n")
                    except: pass
                    # #endregion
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
                        # #region agent log - DEBUG CALL HANDLE_PICKUP
                        try:
                            with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                _df.write(_djson.dumps({"hypothesisId":"H","location":"injection_engine.py:phase3:calling_handle_pickup","message":"Appel handle_pickup_point_selection","data":{"attempt":attempt+1},"timestamp":int(time.time()*1000)}) + "\n")
                        except: pass
                        # #endregion
                        if handle_pickup_point_selection(page, logger, strategy_config, merged_config=merged_config):
                            selection_success = True
                            # #region agent log - DEBUG SELECTION SUCCESS
                            try:
                                with open(_DEBUG_LOG, "a", encoding="utf-8") as _df:
                                    _df.write(_djson.dumps({"hypothesisId":"H","location":"injection_engine.py:phase3:selection_success","message":"Sélection réussie","data":{"attempt":attempt+1},"timestamp":int(time.time()*1000)}) + "\n")
                            except: pass
                            # #endregion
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
        for step_name in steps:
            s_data = sel.get(step_name, {})
            # Ne pas remplir seulement si le site a choisi une méthode non-guest (shop_pay, paypal, etc.)
            # Si checkout_method_pref est absent ou "guest", on remplit (dont PayTR qui n'a pas cette clé)
            if checkout_method_pref is not None and checkout_method_pref != "guest":
                continue

            if step_name in config.get("logic_rules", {}):
                handle_logic_step(page, config, ident, step_name, logger, phase_active_rules, merged_config)
                continue
            if s_data.get("linked_to_rule") and s_data["linked_to_rule"] not in phase_active_rules:
                continue
            if s_data.get("skip_if_rule_active") and s_data["skip_if_rule_active"] in phase_active_rules:
                logger.write("SKIP", f"{step_name} (regle {s_data['skip_if_rule_active']} active)", "YELLOW")
                continue
            if step_name == "apply_promo_code":
                continue
            if "screenshot" in step_name:
                continue
            if ("button" in step_name or s_data.get("interaction") == "button") and s_data.get("execute_in_order"):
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
                        except Exception as cb_err:
                            logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                    if not click_ok:
                        logger.write("WARN", f"Click {step_name} non effectue (element introuvable)", "YELLOW")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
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
                    except Exception as cb_err:
                        logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                logger.write("KO", f"Echec remplissage '{step_name}'. Arret.", "RED")
                return False
            
            if check_errors_per_field:
                error_msg = check_for_errors(page, config, logger, "per_field")
                if error_msg:
                    take_process_screenshot(page, pm, site_name, f"error_{phase}_{step_name}", logger, merged_config)
                    return False
        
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
                        except Exception as cb_err:
                            logger.write("WARN", f"Callback on_step_failed: {cb_err}", "YELLOW")
                    if not click_result:
                        logger.write("WARN", f"Click {step_name} non effectue", "YELLOW")
                _wait_after_selector(page, s_data, "wait_for_selector_after", 0.2)
                
                if check_errors_after_verify:
                    error_msg = check_for_errors(page, config, logger, "after_verify")
                    if error_msg:
                        take_process_screenshot(page, pm, site_name, f"error_{phase}_{step_name}_clicked", logger, merged_config)
                        return False
        
        phase_idx += 1
    
    # Attente finale : laisser la page de confirmation/resultat se charger avant la capture
    _wait_for_final_page(page, config, logger, merged_config)
    
    take_process_screenshot(page, pm, site_name, "process_completed", logger, merged_config)
    
    # OPTIMISATION: Libérer la mémoire après le processus de checkout
    gc.collect()
    
    return True