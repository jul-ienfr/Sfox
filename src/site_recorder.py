#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Site Recorder - Capture d'actions manuelles pour créer des configurations de sites

Ce script ouvre un navigateur (Camoufox par défaut, ou Chromium) et enregistre
toutes les actions manuelles (clics, frappes, navigations, scrolls) pour
faciliter la création de fichiers JSON de configuration pour de nouveaux sites.

Conformité plan §9 (Améliorations site_recorder) :
- Attente page : wait_for_load_state("domcontentloaded") avant injection du recorder.
- Camoufox par défaut et humanize=True à l'enregistrement (cohérence avec checkout).
- Données enrichies : session transmise à generate_site_config_from_session avec events complets.

Contrôles clavier :
- F1 : Marquer une nouvelle PHASE (pour découper le checkout en étapes)
- F2 : Analyser la page (IA) — suggère des sélecteurs CSS pour les champs détectés
- F4 : Marquer un point important (ajoute une note)
- ESC ou Ctrl+Q : Terminer et sauvegarder
"""

import sys
import json
import time
import threading
import datetime
import random
from pathlib import Path
from typing import Dict, Any, Optional, List
from urllib.parse import urlparse

# Ajouter le dossier src au path pour les imports
sys.path.insert(0, str(Path(__file__).parent))

# Import unifié depuis le package core
from core import (
    Colors, PROFILES_DIR, BASE_DIR, DATA_DIR,
    print_header, print_separator, resize_console, display_profiles,
    ConfigurationError, NetworkError, PageLoadError, CheckoutError,
    SelectorNotFound, ElementNotVisible, IframeNotFoundError, InjectionError
)
from core.exceptions import TimeoutError as CheckoutTimeoutError  # Alias pour éviter shadow du built-in

# Import recording_engine (module partagé avec hybrid_checkout)
from recording_engine import EventCapture, KeyboardListener, FrameInjector, MemoryGuard

# ========== AI ASSISTANT (graceful degradation) ==========
def _try_ai(func_name: str, *args, **kwargs):
    """Try AI assistance, return None if unavailable. Never blocks recording."""
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon("ai-assistant")
        if not ai or not ai.get("module"):
            return None
        module = ai["module"]
        if hasattr(module, '_is_available') and not module._is_available():
            return None
        func = getattr(module, func_name, None)
        if not func:
            return None
        return func(*args, **kwargs)
    except Exception:
        return None


# ========== BROWSER USE (graceful degradation) ==========
def _try_browser_use(func_name: str, *args, **kwargs):
    """Try Browser Use, return None if unavailable. Never blocks recording."""
    try:
        from addons_loader import addons_loader
        bu = addons_loader.get_addon("browser-use")
        if not bu or not bu.get("module"):
            return None
        module = bu["module"]
        if hasattr(module, "_is_available") and not module._is_available():
            return None
        func = getattr(module, func_name, None)
        if not func:
            return None
        return func(*args, **kwargs)
    except Exception:
        return None


# ========== CONFIGURATION ==========
RECORDINGS_DIR = BASE_DIR / "recordings"
LIEN_FILE = BASE_DIR / "lien.txt"
URLS_FILE = DATA_DIR / "urls.txt"

# Chemins vers les navigateurs locaux (Navigateur/)
CHROMIUM_STANDARD_PATH = BASE_DIR / "Navigateur" / "Chromium" / "chrome.exe"  # Chromium standard (capture fiable)
CHROMIUM_FINGERPRINT_PATH = BASE_DIR / "Navigateur" / "fingerprint-chromium" / "chrome.exe"  # fingerprint-chromium (anti-détection)
CAMOUFOX_LOCAL_PATH = BASE_DIR / "Navigateur" / "Camoufox" / "camoufox.exe"  # Camoufox anti-détection (Firefox)

# Alias pour compatibilité (utilisé par l'ancien code)
CHROMIUM_PATH = CHROMIUM_FINGERPRINT_PATH

# ========== I18N ==========
def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:  # Module optionnel, tout type d'erreur possible
        return default


# ========== THREAD-SAFE STATE ==========
class RecorderState:
    """Thread-safe state container for the recorder."""
    def __init__(self):
        self._lock = threading.Lock()
        self.stop_flag = False
        self.note_flag = False
        self.phase_marker_flag = False
        self.ai_analyze_flag = False
        self.phase_marker_count = 0
        self.event_counter = 0
        self.session_folder = None
        self.console_log_file = None
        self._event_capture = EventCapture()  # Dedup O(1) via recording_engine
        self._memory_guard = MemoryGuard()  # Purge auto via recording_engine
        self.session_data = {
            "site": "",
            "start_url": "",
            "session_date": "",
            "duration_seconds": 0,
            "profile_used": None,
            "profile_mode": "guest",
            "events": [],
            "notes": [],
            "phase_markers": []
        }

    @property
    def _seen_events(self):
        """Retrocompatibilite : expose le set interne de EventCapture."""
        return self._event_capture._seen

    def add_event(self, event_data):
        """Thread-safe event addition with O(1) dedup via EventCapture."""
        with self._lock:
            if not self._event_capture.register(event_data):
                return None  # Duplicate

            self.event_counter += 1
            event_data["id"] = self.event_counter
            self.session_data["events"].append(event_data)

            # Purge automatique via MemoryGuard
            self._memory_guard.check_and_purge(self.session_data["events"])

            return self.event_counter

    def set_stop(self):
        with self._lock:
            self.stop_flag = True

    def set_phase_marker(self):
        with self._lock:
            self.phase_marker_flag = True
            self.phase_marker_count += 1
            return self.phase_marker_count

    def set_note(self):
        with self._lock:
            self.note_flag = True

    def consume_phase_marker(self):
        """Returns True and resets flag if a phase marker was set."""
        with self._lock:
            if self.phase_marker_flag:
                self.phase_marker_flag = False
                return True, self.phase_marker_count
            return False, 0

    def consume_note(self):
        """Returns True and resets flag if a note was set."""
        with self._lock:
            if self.note_flag:
                self.note_flag = False
                return True
            return False

    def set_ai_analyze(self):
        with self._lock:
            self.ai_analyze_flag = True

    def consume_ai_analyze(self):
        """Returns True and resets flag if AI analyze was requested."""
        with self._lock:
            if self.ai_analyze_flag:
                self.ai_analyze_flag = False
                return True
            return False

    def reset(self):
        """Reset state for a new recording session."""
        with self._lock:
            self.stop_flag = False
            self.note_flag = False
            self.phase_marker_flag = False
            self.phase_marker_count = 0
            self.event_counter = 0
            self._event_capture.clear()
            self.session_data = {
                "site": "", "start_url": "", "session_date": "",
                "duration_seconds": 0, "profile_used": None,
                "profile_mode": "guest", "events": [],
                "notes": [], "phase_markers": []
            }

_state = RecorderState()


# ========== GÉNÉRATION DIRECTE SITE CONFIG ==========
def generate_site_config_from_session(session_path: Path, session_data: dict, page=None):
    """
    Génère directement le site_config.json depuis la session enregistrée.
    Combine session_to_auto + auto_to_site_config en une seule étape.

    Si page est fourni (objet Playwright Page encore ouvert), lance la validation
    live des sélecteurs après la sauvegarde (Sprint 3 Phase 2.6).
    """
    try:
        from addons_loader import load_addons
        load_addons()
    except Exception:  # Module optionnel, peut ne pas exister
        pass
    try:
        # Import des modules nécessaires
        from auto_to_site_config import (
            load_reference_configs,
            get_default_values,
            detect_phases,
            interactive_phase_editor,
            generate_site_config,
            save_site_config,
            validate_selectors_on_page,
            print_validation_summary,
            auto_fix_selectors,
            calculate_confidence_score,
            print_confidence_score
        )

        print(f"\n{Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"{Colors.CYAN}   {_msg('rec_title', 'GÉNÉRATION DU SITE CONFIG')}{Colors.RESET}")
        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}\n")

        # 1. Charger les configs de référence
        print(f"  {Colors.CYAN}{_msg('rec_step1', '[1/3] Chargement des configs de référence...')}{Colors.RESET}")
        reference_configs = load_reference_configs()
        if not reference_configs:
            print(f"  {Colors.RED}[!] {_msg('atsc_no_ref', 'Aucune config de référence trouvée.')}{Colors.RESET}")
            return
        defaults = get_default_values(reference_configs)

        # 2. Convertir session en format auto (en mémoire)
        print(f"  {Colors.CYAN}{_msg('rec_step2', '[2/3] Analyse de la session...')}{Colors.RESET}")

        # Adapter session_data au format attendu par auto_to_site_config
        # Le format session.json utilise "events", auto.json utilise "automated_actions"
        auto_data = {
            "site": session_data.get("site", "unknown"),
            "start_url": session_data.get("start_url", ""),
            "events": session_data.get("events", []),
            "_source_file": str(session_path)
        }

        # 3. Détecter les phases
        phases, method = detect_phases(auto_data)
        print(f"  {Colors.GREEN}[OK]{Colors.RESET} {_msg('rec_ok_phases', '{count} phases détectées (méthode: {method})').format(count=len(phases), method=method)}")

        # 4. Validation interactive
        phases = interactive_phase_editor(phases)
        if not phases:
            print(f"  {Colors.YELLOW}[!] {_msg('rec_no_phases', 'Aucune phase validée. Annulé.')}{Colors.RESET}")
            return

        # 5. Générer le config
        print(f"\n  {Colors.CYAN}{_msg('rec_step3', '[3/3] Génération du site_config...')}{Colors.RESET}")
        site_name = auto_data.get("site", "unknown")
        config = generate_site_config(auto_data, phases, defaults, site_name)

        # 6. Sauvegarder
        output_path = save_site_config(config, site_name)

        print(f"\n  {Colors.GREEN}{'='*60}{Colors.RESET}")
        print(f"  {Colors.GREEN}[OK] {_msg('rec_ok_config', 'Configuration générée !')}{Colors.RESET}")
        print(f"  {Colors.CYAN}    {_msg('rec_site', 'Site:')} {site_name}{Colors.RESET}")
        print(f"  {Colors.CYAN}    {_msg('rec_phases', 'Phases:')} {len(config['phases_order'])}{Colors.RESET}")
        print(f"  {Colors.CYAN}    {_msg('rec_selectors', 'Sélecteurs:')} {len(config['selectors'])}{Colors.RESET}")
        print(f"  {Colors.CYAN}    {_msg('rec_checkboxes', 'Checkboxes:')} {len(config['checkboxes'])}{Colors.RESET}")
        print(f"  {Colors.CYAN}    {_msg('rec_file', 'Fichier:')} {output_path}{Colors.RESET}")
        print(f"  {Colors.GREEN}{'='*60}{Colors.RESET}\n")

        # 7. Score de confiance (#26)
        try:
            confidence = calculate_confidence_score(config, auto_data)
            print_confidence_score(confidence)
        except Exception as e:
            print(f"  {Colors.YELLOW}[CONFIANCE] Erreur calcul score: {e}{Colors.RESET}")

        # 8. Validation live des sélecteurs sur la page (Sprint 3 Phase 2.6)
        if page is not None:
            try:
                # Vérifier que la page est encore ouverte et accessible
                if not page.is_closed():
                    print(f"  {Colors.CYAN}[VALIDATION] Validation des sélecteurs sur la page...{Colors.RESET}")
                    validation_result = validate_selectors_on_page(page, config)
                    print_validation_summary(validation_result)

                    # 9. Auto-fix des sélecteurs manquants (#12)
                    alternatives = validation_result.get("alternatives", [])
                    missing = validation_result.get("missing", 0)
                    if alternatives and missing > 0:
                        print(f"\n  {Colors.CYAN}[AUTO-FIX] {missing} sélecteur(s) manquant(s), {len(alternatives)} alternative(s) disponible(s)...{Colors.RESET}")
                        fix_count = auto_fix_selectors(config, validation_result, output_path)
                        if fix_count > 0:
                            # Recalculer le score de confiance après fix
                            try:
                                confidence = calculate_confidence_score(config, auto_data)
                                print(f"\n  {Colors.CYAN}[CONFIANCE] Score après auto-fix :{Colors.RESET}")
                                print_confidence_score(confidence)
                            except Exception:
                                pass
                    elif missing == 0:
                        print(f"  {Colors.GREEN}[AUTO-FIX] Tous les sélecteurs sont valides, aucune correction nécessaire.{Colors.RESET}")
                else:
                    print(f"  {Colors.YELLOW}[VALIDATION] Page fermée, validation live ignorée.{Colors.RESET}")
            except Exception as e:
                print(f"  {Colors.YELLOW}[VALIDATION] Erreur validation live: {e}{Colors.RESET}")
        
    except ImportError as e:
        print(f"  {Colors.RED}[!] {_msg('rec_module_not_found', 'Module auto_to_site_config non trouvé: {err}').format(err=e)}{Colors.RESET}")
        print("  " + Colors.YELLOW + "    " + _msg("rec_use_option_9", "Utilisez l'option 9 du menu pour générer manuellement.") + Colors.RESET)
    except ConfigurationError as e:
        print(f"  {Colors.RED}[!] {_msg('rec_error', 'Erreur de configuration: {err}').format(err=e)}{Colors.RESET}")
    except CheckoutError as e:
        print(f"  {Colors.RED}[!] {_msg('rec_error', 'Erreur lors de la génération: {err}').format(err=e)}{Colors.RESET}")
    except Exception as e:  # Catch-all pour erreurs inattendues (avec traceback)
        print(f"  {Colors.RED}[!] {_msg('rec_error', 'Erreur inattendue: {err}').format(err=e)}{Colors.RESET}")
        import traceback
        traceback.print_exc()


# ========== UTILITAIRES ==========
def get_url_from_lien_txt() -> Optional[str]:
    """Lit l'URL depuis lien.txt si le fichier existe."""
    if LIEN_FILE.exists():
        try:
            content = LIEN_FILE.read_text(encoding="utf-8").strip()
            if content and content.startswith("http"):
                return content.split()[0]  # Première URL
        except (OSError, UnicodeDecodeError):
            pass
    return None


def get_site_name(url: str) -> str:
    """Extrait le nom du site depuis l'URL."""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        return domain.split('.')[0] if domain else "unknown"
    except (ValueError, AttributeError):  # URL malformée ou None
        return "unknown"


def create_session_folder(site_name: str) -> Path:
    """Crée le dossier de session avec timestamps."""
    RECORDINGS_DIR.mkdir(exist_ok=True)
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    folder_name = f"{site_name}_{timestamp}"
    session_folder = RECORDINGS_DIR / folder_name
    session_folder.mkdir(exist_ok=True)
    return session_folder


# ========== DERNIÈRE SESSION ==========
LAST_RECORDER_FILE = DATA_DIR / "last_recorder.json"


def save_last_recorder_session(profile_name: Optional[str], device_key: Optional[str], url: str, browser_type: str = "camoufox"):
    """Sauvegarde la dernière combinaison profil + URL + navigateur utilisée."""
    try:
        data = {
            "profile_name": profile_name,
            "device_key": device_key,
            "url": url,
            "browser_type": browser_type,
            "timestamp": datetime.datetime.now().isoformat()
        }
        with open(LAST_RECORDER_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    except OSError:  # Erreur écriture fichier (permissions, disque plein)
        pass


def load_last_recorder_session() -> Optional[dict]:
    """Charge la dernière combinaison profil + URL utilisée."""
    try:
        if LAST_RECORDER_FILE.exists():
            with open(LAST_RECORDER_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except (OSError, json.JSONDecodeError):  # Fichier corrompu ou inaccessible
        pass
    return None


def find_emergency_sessions() -> List[Dict[str, Any]]:
    """Cherche les sessions interrompues (session_emergency.json) dans recordings/ (#49)."""
    results = []
    if not RECORDINGS_DIR.exists():
        return results
    for folder in sorted(RECORDINGS_DIR.iterdir(), reverse=True):
        if not folder.is_dir():
            continue
        emergency_file = folder / "session_emergency.json"
        if emergency_file.exists():
            try:
                with open(emergency_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                nb_events = len(data.get("events", []))
                last_url = ""
                for evt in reversed(data.get("events", [])):
                    if evt.get("page_url"):
                        last_url = evt["page_url"]
                        break
                results.append({
                    "path": str(emergency_file),
                    "folder": folder.name,
                    "events": nb_events,
                    "url": last_url,
                    "site": data.get("site", folder.name),
                })
            except (json.JSONDecodeError, OSError):
                continue
        if len(results) >= 5:  # Max 5 sessions affichées
            break
    return results


# ========== JAVASCRIPT LISTENERS ==========
# Import depuis module partagé (utilisé par hybrid_checkout.py également)
from recorder_script import CLICK_LISTENER_SCRIPT, CLICK_LISTENER_INIT_SCRIPT



# ========== KEYBOARD LISTENER ==========
# Utilise KeyboardListener de recording_engine avec callbacks specifiques au recorder

def _recorder_key_callback(action_name: str):
    """Callback pour les touches du recorder (F1, F2, F4, ESC)."""
    if action_name == "phase":
        count = _state.set_phase_marker()
        print(f"\n  {Colors.MAGENTA}[F1] ═══ MARQUEUR PHASE #{count} ═══{Colors.RESET}")
    elif action_name == "ai_analyze":
        _state.set_ai_analyze()
        print(f"\n  {Colors.CYAN}[F2] Analyse IA en cours...{Colors.RESET}")
    elif action_name == "note":
        _state.set_note()
        print(f"\n  {Colors.YELLOW}[F4] Note marquée{Colors.RESET}")
    elif action_name == "stop":
        _state.set_stop()
        print(f"\n  {Colors.RED}[STOP] Arrêt demandé{Colors.RESET}")

# Mapping touches du recorder
_RECORDER_KEY_MAP = {
    0x70: "phase",       # F1 = Marqueur de phase
    0x71: "ai_analyze",  # F2 = Analyse IA
    0x73: "note",        # F4 = Note
    0x1B: "stop",        # ESC = Arrêter
}

_keyboard_listener = KeyboardListener(
    key_map=_RECORDER_KEY_MAP,
    callback=_recorder_key_callback,
    debounce_ms=250,
    poll_interval=0.25,  # 4Hz polling - suffisant pour les raccourcis clavier
)


def keyboard_listener_thread():
    """Wrapper de compatibilite : lance le KeyboardListener de recording_engine."""
    _keyboard_listener.start()
    # Attendre que _state.stop_flag soit mis
    while not _state.stop_flag:
        time.sleep(0.25)
    _keyboard_listener.stop()


# ========== POSITIONNEMENT FENETRE ==========
def _compute_browser_geometry() -> tuple:
    """Calcule la position et taille de la fenêtre navigateur selon l'espace disponible.
    Returns: (x, y, outer_w, outer_h, viewport_w, viewport_h)
    """
    if sys.platform != "win32":
        return (0, 0, 1920, 1080, 1900, 980)
    try:
        import ctypes
        screen_w = ctypes.windll.user32.GetSystemMetrics(0)
        screen_h = ctypes.windll.user32.GetSystemMetrics(1)
    except Exception:
        return (0, 0, 1920, 1080, 1900, 980)

    console_right = getattr(_state, '_console_right_edge', 0)
    if console_right > 0:
        x = console_right
        outer_w = screen_w - console_right
        outer_h = screen_h
    else:
        x = 0
        outer_w = screen_w
        outer_h = screen_h
    # Viewport = espace intérieur (bordures fenêtre + scrollbar ~40px, barre titre+toolbar+taskbar ~130px)
    viewport_w = max(outer_w - 40, 800)
    viewport_h = max(outer_h - 130, 600)
    return (x, 0, outer_w, outer_h, viewport_w, viewport_h)


# ========== GESTION FINGERPRINT PAR NAVIGATEUR ==========
def get_fingerprint_for_browser(fingerprint: dict, browser_type: str) -> dict:
    """
    Extrait le fingerprint adapté au navigateur choisi.
    
    Nouvelle structure supportée:
    {
        "common": { ... },      # Valeurs partagées
        "chrome": { ... },      # Spécifique Chrome
        "camoufox": { ... }     # Spécifique Camoufox/Firefox
    }
    
    Ancienne structure (rétro-compatible):
    { "userAgent": "...", ... }  # Utilisé tel quel pour Camoufox, adapté pour Chrome
    """
    if not fingerprint:
        return {}
    
    # Nouvelle structure avec common/chrome/camoufox
    if "common" in fingerprint or "chrome" in fingerprint or "camoufox" in fingerprint:
        common = fingerprint.get("common", {})
        # nodriver et chromium-fp utilisent le même fingerprint que chrome
        fp_key = "chrome" if browser_type in ("nodriver", "chromium-fp", "chromium") else browser_type
        browser_specific = fingerprint.get(fp_key, {})
        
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
    
    # Ancienne structure (fingerprint simple)
    if browser_type == "camoufox":
        # Retourner tel quel pour Camoufox (c'est le format d'origine)
        return fingerprint
    
    # Pour Chrome, on doit adapter le fingerprint Firefox
    # Convertir le userAgent Firefox en userAgent Chrome
    chrome_fingerprint = fingerprint.copy()
    
    old_ua = fingerprint.get("userAgent", "")
    if "Firefox" in old_ua:
        # Générer un User-Agent Chrome compatible
        # Extraire les infos de base
        if "Windows NT 10.0" in old_ua:
            chrome_fingerprint["userAgent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
        elif "Android" in old_ua:
            chrome_fingerprint["userAgent"] = "Mozilla/5.0 (Linux; Android 11; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Mobile Safari/537.36"
        elif "Macintosh" in old_ua or "Mac OS" in old_ua:
            chrome_fingerprint["userAgent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
        else:
            chrome_fingerprint["userAgent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
    
    # Ajouter les propriétés spécifiques Chrome
    chrome_fingerprint["vendor"] = "Google Inc."
    chrome_fingerprint["productSub"] = "20030107"
    
    return chrome_fingerprint


def generate_chrome_fingerprint_from_camoufox(camoufox_fp: dict) -> dict:
    """Génère un fingerprint Chrome à partir d'un fingerprint Camoufox."""
    if not camoufox_fp:
        return {}
    
    chrome_fp = {}
    
    # Copier les valeurs communes
    for key in ["screen", "window", "hardwareConcurrency", "deviceMemory", 
                "devicePixelRatio", "maxTouchPoints", "platform"]:
        if key in camoufox_fp:
            chrome_fp[key] = camoufox_fp[key]
    
    # Générer le User-Agent Chrome
    old_ua = camoufox_fp.get("userAgent", "")
    if "Android" in old_ua:
        chrome_fp["userAgent"] = "Mozilla/5.0 (Linux; Android 11; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Mobile Safari/537.36"
    elif "Macintosh" in old_ua or "Mac OS" in old_ua:
        chrome_fp["userAgent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
    else:
        chrome_fp["userAgent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
    
    # Propriétés spécifiques Chrome
    chrome_fp["vendor"] = "Google Inc."
    chrome_fp["productSub"] = "20030107"
    
    # WebGL - adapter le format
    webgl_vendor = camoufox_fp.get("webGl:vendor", "")
    webgl_renderer = camoufox_fp.get("webGl:renderer", "")
    if webgl_vendor or webgl_renderer:
        # Chrome utilise un format légèrement différent
        chrome_fp["webGl:vendor"] = f"Google Inc. ({webgl_vendor})" if webgl_vendor else "Google Inc."
        chrome_fp["webGl:renderer"] = f"ANGLE ({webgl_vendor}, {webgl_renderer})" if webgl_renderer else ""
    
    return chrome_fp


# ========== RECORDER PRINCIPAL ==========
class SiteRecorder:
    def __init__(self, profile_name: Optional[str] = None, device_key: Optional[str] = None, browser_type: str = "camoufox"):
        self.profile_name = profile_name
        self.device_key = device_key
        self.browser_type = browser_type  # 'chromium', 'chromium-fp' ou 'camoufox' (défaut: cohérence avec checkout)
        self.pm = None
        self.page = None
        self.browser = None
        self.context = None
        self.start_time = None
        self.last_url = None
        self._playwright = None  # Pour Chromium
        self._cdp_session = None  # Session CDP pour Chrome (méthodes avancées)
        self._injection_fail_count = 0  # Compteur échecs injection CSP (#46)
        self._recent_network = {}  # Déduplication réseau (#36)
        self._screenshot_count = 0  # Screenshots automatiques (#20)
        self._max_screenshots = 20  # Limite pour éviter surcharge disque
        self._frame_injector = FrameInjector()  # Injection iframes via recording_engine
        
    def setup_profile(self):
        """Configure le profil si spécifié. Retourne le fingerprint adapté au navigateur."""
        if not self.profile_name:
            return None, {}
        
        from checkout_runner import ProfileManager
        try:
            self.pm = ProfileManager(self.profile_name, self.device_key)
            ident = self.pm.identity if hasattr(self.pm, 'identity') else self.pm.data.get("identity", {})
            raw_fingerprint = self.pm.fingerprint if hasattr(self.pm, 'fingerprint') else self.pm.data.get("fingerprint", {})
            
            # Obtenir le fingerprint adapté au navigateur choisi
            fingerprint = get_fingerprint_for_browser(raw_fingerprint, self.browser_type)
            
            # Afficher les infos
            if fingerprint:
                ua = fingerprint.get("userAgent", "")[:50]
                print(f"{Colors.CYAN}[*] Fingerprint chargé pour {self.browser_type.upper()}{Colors.RESET}")
                print(f"     UA: {ua}...")
            
            return ident, fingerprint
        except ConfigurationError as e:
            print(f"{Colors.RED}[!] Erreur configuration profil: {e}{Colors.RESET}")
            return None, {}
        except (OSError, json.JSONDecodeError, KeyError) as e:
            print(f"{Colors.RED}[!] Erreur chargement profil: {e}{Colors.RESET}")
            return None, {}
    
    def build_camoufox_config(self, ident: Dict, fingerprint: Dict) -> Dict:
        """Construit la configuration Camoufox avec parité checkout_runner."""
        if not fingerprint:
            return {}

        screen_config = fingerprint.get("screen", {})
        window_config = fingerprint.get("window", {})
        country = ident.get("country", "FR") if ident else "FR"

        config = {
            # Navigator (parité checkout_runner)
            "navigator.userAgent": fingerprint.get("userAgent"),
            "navigator.platform": fingerprint.get("platform"),
            "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
            "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
            # Screen
            "screen.width": screen_config.get("width", 1920),
            "screen.height": screen_config.get("height", 1080),
            "screen.availWidth": screen_config.get("availWidth", 1920),
            "screen.availHeight": screen_config.get("availHeight", 1040),
            "screen.colorDepth": screen_config.get("colorDepth", 24),
            "screen.pixelDepth": screen_config.get("pixelDepth", 24),
            # Window
            "window.outerWidth": window_config.get("outerWidth", 1920),
            "window.outerHeight": window_config.get("outerHeight", 1080),
            "window.innerWidth": window_config.get("innerWidth", 1900),
            "window.innerHeight": window_config.get("innerHeight", 980),
            "window.devicePixelRatio": fingerprint.get("devicePixelRatio", 1.0),
            # Locale
            "locale:language": ident.get("locale", "fr-FR").split('-')[0] if ident else "fr",
            "locale:region": country,
        }

        # WebGL (parité checkout_runner)
        if fingerprint.get("webGl:vendor"):
            config["webGl:vendor"] = fingerprint["webGl:vendor"]
        if fingerprint.get("webGl:renderer"):
            config["webGl:renderer"] = fingerprint["webGl:renderer"]

        # Timezone (parité checkout_runner) — depuis profil ou déduit du pays
        if ident:
            tz = ident.get("timezone")
            if not tz:
                from checkout.config_helpers import get_timezone_from_country
                tz = get_timezone_from_country(country)
            config["timezone"] = tz

        # Firefox performance prefs (Windows)
        config.update({
            "dom.ipc.processCount": 4,                    # Limiter les process (économie RAM)
            "gfx.webrender.all": True,                    # GPU rendering (perf Windows)
            "network.http.max-connections": 48,            # Plus de connexions parallèles
            "browser.cache.memory.enable": True,           # Cache mémoire actif
            "browser.cache.memory.capacity": 65536,        # 64MB cache mémoire
            "browser.sessionhistory.max_entries": 10,      # Limiter l'historique en RAM
            "layout.frame_rate": 30,                       # 30fps suffisant pour recorder (économie CPU)
            "image.mem.decode_bytes_at_a_time": 32768,     # Décodage images plus rapide
        })

        return {k: v for k, v in config.items() if v is not None}
    
    def handle_recorder_event(self, event_json: str):
        """Callback appelé directement par JavaScript via expose_function (M7)."""
        try:
            event_data = json.loads(event_json)
            event_data['_capture_method'] = 'M7-expose_function'
            self._process_event(event_data)
        except json.JSONDecodeError as e:
            print(f"{Colors.RED}[!] Erreur JSON événement: {e}{Colors.RESET}")
        except (KeyError, TypeError) as e:
            print(f"{Colors.RED}[!] Erreur traitement événement: {e}{Colors.RESET}")
    
    # ========== MÉTHODES CDP POUR CHROME (M1, M2, M5) ==========
    
    def _setup_cdp_for_chrome(self):
        """Configure toutes les méthodes CDP pour Chrome."""
        if self.browser_type not in ("chromium", "nodriver") or not self.page:
            return
        
        try:
            # Créer la session CDP (non disponible sur Firefox/Camoufox #123)
            try:
                self._cdp_session = self.page.context.new_cdp_session(self.page)
            except Exception as cdp_err:
                print(f"{Colors.YELLOW}[CDP] Session CDP non disponible sur ce navigateur: {cdp_err}{Colors.RESET}")
                return
            print(f"{Colors.GREEN}[M1] Session CDP créée{Colors.RESET}")
            
            # M1: Page.addScriptToEvaluateOnNewDocument - injection bas niveau
            try:
                self._cdp_session.send("Page.enable")
                self._cdp_session.send("Page.addScriptToEvaluateOnNewDocument", {
                    "source": CLICK_LISTENER_INIT_SCRIPT
                })
                print(f"{Colors.GREEN}[M1] CDP Page.addScriptToEvaluateOnNewDocument configuré{Colors.RESET}")
            except (InjectionError, NetworkError) as e:
                print(f"{Colors.YELLOW}[M1] Erreur CDP addScript: {e}{Colors.RESET}")
            
            # M2: Runtime.addBinding - binding persistant
            try:
                self._cdp_session.send("Runtime.enable")
                self._cdp_session.send("Runtime.addBinding", {"name": "_recorderBindingCDP"})
                self._cdp_session.on("Runtime.bindingCalled", self._on_cdp_binding_called)
                print(f"{Colors.GREEN}[M2] CDP Runtime.addBinding configuré{Colors.RESET}")
            except (InjectionError, NetworkError) as e:
                print(f"{Colors.YELLOW}[M2] Erreur CDP addBinding: {e}{Colors.RESET}")
            
            # M5: Écouter les appels console via CDP
            try:
                self._cdp_session.on("Runtime.consoleAPICalled", self._on_cdp_console)
                print(f"{Colors.GREEN}[M5] CDP Runtime.consoleAPICalled configuré{Colors.RESET}")
            except (InjectionError, NetworkError) as e:
                print(f"{Colors.YELLOW}[M5] Erreur CDP consoleAPI: {e}{Colors.RESET}")
            
        except (NetworkError, CheckoutError) as e:
            print(f"{Colors.RED}[CDP] Erreur création session CDP: {e}{Colors.RESET}")
    
    def _on_cdp_binding_called(self, event: dict):
        """Handler pour Runtime.bindingCalled (M2 - binding CDP persistant)."""
        try:
            if event.get("name") == "_recorderBindingCDP":
                payload = event.get("payload", "")
                if payload:
                    event_data = json.loads(payload)
                    event_data['_capture_method'] = 'M2-CDP-Binding'
                    self._process_event(event_data)
        except json.JSONDecodeError as e:
            print(f"{Colors.YELLOW}[M2] Erreur JSON binding CDP: {e}{Colors.RESET}")
        except (KeyError, TypeError) as e:
            print(f"{Colors.YELLOW}[M2] Erreur binding CDP: {e}{Colors.RESET}")
        except Exception as _e:
            print(f"  {Colors.YELLOW}[M2] Erreur inattendue CDP: {_e!r}{Colors.RESET}")

    def _on_cdp_console(self, event: dict):
        """Handler pour Runtime.consoleAPICalled (M5 - backup CDP)."""
        try:
            args = event.get("args", [])
            if not args:
                return
            
            # Chercher notre marqueur dans les arguments
            for arg in args:
                value = arg.get("value", "")
                if isinstance(value, str) and "[RECORDER_EVENT]" in value:
                    # Extraire le JSON
                    json_start = value.find('{')
                    if json_start != -1:
                        event_json = value[json_start:]
                        try:
                            event_data = json.loads(event_json)
                            event_data['_capture_method'] = 'M5-CDP-Console'

                            # Dedup handled by _state.add_event() inside _process_event
                            self._process_event(event_data)
                        except json.JSONDecodeError:
                            pass  # JSON malformé, ignorer
        except (KeyError, TypeError, AttributeError):
            pass  # Silencieux - événement CDP malformé
    
    def _process_event(self, event_data: dict):
        """Traite un événement capturé."""
        event_type = event_data.get('type', '')

        # Événement spécial: confirmation d'installation (pas de sauvegarde)
        if event_type == 'recorder_installed':
            self._display_event(event_data)
            return

        # Thread-safe event addition with O(1) dedup
        event_id = _state.add_event(event_data)
        if event_id is None:
            return  # Duplicate, skip display

        # Affichage en temps réel
        self._display_event(event_data)

        # #96 — AI hint overlay: pour form_scan, envoyer les hints AI au navigateur
        if event_type == 'form_scan' and self.page:
            self._inject_ai_field_hints(event_data)
    
    def _display_event(self, event_data: dict):
        """Affiche un événement dans la console."""
        event_type = event_data.get('type', 'unknown')
        timestamp = datetime.datetime.now().strftime('%H:%M:%S')
        
        print(f"\n  {Colors.CYAN}{'─'*70}{Colors.RESET}")
        print(f"  {Colors.WHITE}[{event_data.get('id', 0):03d}]{Colors.RESET} {Colors.YELLOW}{timestamp}{Colors.RESET} │ ", end="")
        
        if event_type == 'click':
            print(f"{Colors.GREEN}CLIC{Colors.RESET}")
            if event_data.get('element_text'):
                print(f"       {Colors.WHITE}Texte:{Colors.RESET} {event_data['element_text'][:60]}")
            print(f"       {Colors.WHITE}Sélecteur:{Colors.RESET} {event_data.get('selector', '')[:70]}")
            if event_data.get('selector_alternatives'):
                print(f"       {Colors.WHITE}Alternatives:{Colors.RESET}")
                for alt in event_data['selector_alternatives'][:3]:
                    print(f"         • {alt[:60]}")
            pos = event_data.get('position', {})
            print(f"       {Colors.WHITE}Position:{Colors.RESET} x={pos.get('x')}, y={pos.get('y')}")
        elif event_type == 'input':
            print(f"{Colors.BLUE}SAISIE{Colors.RESET}")
            print(f"       {Colors.WHITE}Champ:{Colors.RESET} {event_data.get('element_name') or event_data.get('element_id') or 'N/A'}")
            print(f"       {Colors.WHITE}Sélecteur:{Colors.RESET} {event_data.get('selector', '')[:70]}")
        elif event_type == 'change':
            print(f"{Colors.MAGENTA}CHANGEMENT{Colors.RESET}")
            print(f"       {Colors.WHITE}Valeur:{Colors.RESET} {event_data.get('new_value', '')[:50]}")
            print(f"       {Colors.WHITE}Sélecteur:{Colors.RESET} {event_data.get('selector', '')[:70]}")
        elif event_type == 'focus':
            print(f"{Colors.CYAN}FOCUS{Colors.RESET}")
            print(f"       {Colors.WHITE}Sélecteur:{Colors.RESET} {event_data.get('selector', '')[:70]}")
        elif event_type == 'scroll':
            print(f"{Colors.YELLOW}SCROLL{Colors.RESET}")
            print(f"       {Colors.WHITE}Position:{Colors.RESET} y={event_data.get('scroll_y')} ({event_data.get('scroll_percent')}%)")
        elif event_type == 'iframe_detected':
            print(f"{Colors.RED}IFRAME DÉTECTÉ{Colors.RESET}")
            print(f"       {Colors.WHITE}Source:{Colors.RESET} {event_data.get('iframe_src', '')[:60]}")
            if event_data.get('is_payment_iframe'):
                print(f"       {Colors.RED}⚠ IFRAME DE PAIEMENT{Colors.RESET}")
        elif event_type == 'recorder_installed':
            methods = event_data.get('methods_available', [])
            print(f"{Colors.GREEN}RECORDER INSTALLÉ{Colors.RESET}")
            print(f"       {Colors.WHITE}Page:{Colors.RESET} {event_data.get('page_url', '')[:60]}")
            print(f"       {Colors.WHITE}Méthodes JS:{Colors.RESET} {', '.join(methods) if methods else 'console.log uniquement'}")
            print(f"       {Colors.WHITE}Capturé via:{Colors.RESET} {event_data.get('_capture_method', 'inconnu')}")
            return
        else:
            print(f"{Colors.WHITE}{event_type.upper()}{Colors.RESET}")
            print(f"       {Colors.WHITE}Sélecteur:{Colors.RESET} {event_data.get('selector', '')[:70]}")
        
        # Afficher la méthode de capture (debug)
        capture_method = event_data.get('_capture_method', '')
        if capture_method:
            print(f"       {Colors.WHITE}Capturé via:{Colors.RESET} {Colors.CYAN}{capture_method}{Colors.RESET}")
    
    def _inject_ai_field_hints(self, form_scan_event: dict):
        """#96 — Inject AI field hints into browser overlay for ambiguous fields."""
        try:
            fields = form_scan_event.get("fields", [])
            if not fields:
                return
            # Build context for ambiguous fields (no clear name/autocomplete)
            ambiguous = []
            for f in fields[:20]:
                name = f.get("name") or f.get("id") or ""
                ac = f.get("autocomplete_hint") or ""
                if not ac and name:
                    ambiguous.append({"name": name, "label": f.get("label", ""), "type": f.get("type", "")})
            if not ambiguous:
                return
            ai_result = _try_ai("ai_infer_field_type", {"fields": ambiguous})
            if not ai_result or not isinstance(ai_result, dict):
                return
            hints = ai_result.get("hints", {})
            if not hints:
                # Single field response format
                fn = ai_result.get("field_name")
                if fn and ambiguous:
                    hints = {ambiguous[0].get("name", ""): fn}
            if hints:
                import json as _json
                js_hints = _json.dumps(hints)
                self.page.evaluate(f"() => {{ window._recorderAIHints = Object.assign(window._recorderAIHints || {{}}, {js_hints}); }}")
        except Exception:
            pass  # AI hints are best-effort, never block recording

    def on_console_message(self, msg):
        """Gère les messages console du navigateur - M6 méthode PRINCIPALE pour Chrome."""
        try:
            text = msg.text

            # Écrire les messages console dans le fichier log (sauf bruit CORS/SameSite)
            if _state.console_log_file and text:
                try:
                    log_type = msg.type if hasattr(msg, 'type') else 'log'
                    _skip_log = False
                    # Filtrer les erreurs navigateur non-pertinentes (CORS, SameSite, CSP)
                    if log_type in ('error', 'warning') and not text.startswith('[RECORDER'):
                        _noise_patterns = (
                            'Cross-Origin', 'cross-origin', 'CORS',
                            'SameSite', 'samesite',
                            'Content Security Policy', 'CSP',
                            'Blocked a frame with origin',
                            'net::ERR_', 'NS_ERROR_',
                            'Failed to load resource',
                            'Mixed Content',
                        )
                        if any(p in text for p in _noise_patterns):
                            _skip_log = True
                    if not _skip_log:
                        timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
                        _state.console_log_file.write(f"[{timestamp}] [{log_type.upper()}] {text}\n")
                        _state.console_log_file.flush()
                except (OSError, ValueError):  # Erreur écriture fichier
                    pass

            # Événements du recorder
            if '[RECORDER_EVENT]' in text:
                # Extraire le JSON (peut avoir ou non un espace après le préfixe)
                json_start = text.find('{')
                if json_start == -1:
                    return
                event_json = text[json_start:]

                try:
                    event_data = json.loads(event_json)
                except json.JSONDecodeError:
                    return

                # Ajouter le tag de méthode M6
                if '_capture_method' not in event_data:
                    event_data['_capture_method'] = 'M6-Console'

                # Dedup handled by _state.add_event() inside _process_event
                # Traiter l'événement
                self._process_event(event_data)

            elif text.startswith('[RECORDER]'):
                # Messages de debug du recorder
                print(f"  {Colors.CYAN}[JS]{Colors.RESET} {text}")

        except (AttributeError, TypeError):
            pass  # Message console malformé (msg.text None ou invalide)
        except Exception as _e:
            print(f"  {Colors.YELLOW}[M6] Erreur inattendue console: {_e!r}{Colors.RESET}")

    def on_navigation(self, frame):
        """Gère les changements de page."""
        try:
            if frame != self.page.main_frame:
                return

            new_url = self.page.url
            if new_url == self.last_url:
                return

            # Vérifier si c'est une navigation cross-origin (vers paiement externe)
            is_external = False
            external_domains = ['mollie.com', 'stripe.com', 'paypal.com', 'adyen.com', 'braintree']
            for domain in external_domains:
                if domain in new_url:
                    is_external = True
                    break

            # Vérifier si c'est une page checkout (SPA Shopify)
            is_checkout = '/checkout' in new_url or '/checkouts/' in new_url

            self.last_url = new_url

            # Attendre que la page charge - plus long pour checkout
            try:
                if self._is_page_alive():
                    self.page.wait_for_load_state("domcontentloaded", timeout=5000)
                    # Attendre un peu plus pour les SPA (Shopify checkout charge du JS)
                    if is_checkout:
                        time.sleep(2.0)  # Les checkouts Shopify ont besoin de plus de temps
                    else:
                        time.sleep(0.5)
            except Exception:  # Timeout, page fermée, navigation interrompue, etc.
                time.sleep(1.0)

            # Screenshot automatique à chaque navigation (#20)
            self._take_screenshot(f"nav_{urlparse(new_url).path.strip('/').replace('/', '_')[:30] or 'page'}")

            event_data = {
                "type": "navigation",
                "timestamp": int(time.time() * 1000),
                "url": new_url,
                "is_external_payment": is_external,
                "is_checkout": is_checkout
            }
            event_id = _state.add_event(event_data)

            # ===== AFFICHAGE EN TEMPS RÉEL =====
            display_id = event_id if event_id is not None else _state.event_counter
            timestamp = datetime.datetime.now().strftime('%H:%M:%S')
            print(f"\n  {Colors.CYAN}{'─'*70}{Colors.RESET}")
            nav_type = f"{Colors.RED}NAVIGATION EXTERNE{Colors.RESET}" if is_external else f"{Colors.BLUE}NAVIGATION{Colors.RESET}"
            if is_checkout:
                nav_type += f" {Colors.YELLOW}(CHECKOUT){Colors.RESET}"
            print(f"  {Colors.WHITE}[{display_id:03d}]{Colors.RESET} {Colors.YELLOW}{timestamp}{Colors.RESET} │ {nav_type}")
            print(f"       {Colors.WHITE}URL:{Colors.RESET} {new_url[:65]}")
            if len(new_url) > 65:
                print(f"            {new_url[65:130]}")

        except (CheckoutError, OSError):  # Erreur callback navigation - on ignore pour ne pas bloquer
            pass
        except Exception as _e:
            print(f"  {Colors.YELLOW}[NAV] Erreur inattendue navigation: {_e!r}{Colors.RESET}")
            return

        # M4: Injection unique après navigation (add_init_script persiste entre navigations)
        # Séparé du try principal pour ne pas masquer les erreurs d'enregistrement
        try:
            if not is_external:
                if self._is_page_alive():
                    # Vérifier si le script est déjà installé (via add_init_script)
                    is_installed = self.page.evaluate("() => window._recorderInstalled === true")
                    if not is_installed:
                        # Fallback: injection manuelle si add_init_script n'a pas fonctionné
                        self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        print(f"       {Colors.CYAN}[M4] Injection fallback (add_init_script absent){Colors.RESET}")
                    else:
                        print(f"       {Colors.CYAN}[M4] Script déjà présent (via add_init_script){Colors.RESET}")
        except (InjectionError, NetworkError) as e2:
            # Tentative d'injection en cas d'erreur de vérification
            try:
                if self._is_page_alive():
                    self.page.evaluate(CLICK_LISTENER_SCRIPT)
                    print(f"       {Colors.CYAN}[M4] Injection forcée après erreur{Colors.RESET}")
            except (InjectionError, NetworkError) as e3:
                print(f"       {Colors.YELLOW}[M4] Erreur injection: {e3}{Colors.RESET}")
        except Exception:
            pass  # Injection non-critique - ne pas bloquer le recorder

    def _launch_chromium_standard(self, fingerprint: dict, ident: dict, is_mobile: bool):
        """Lance Chromium standard avec Playwright - capture fiable + optimisations performance."""
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()

        # ===== GÉOMÉTRIE FENÊTRE : calculer AVANT le lancement =====
        geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()

        # ===== ARGUMENTS CHROME OPTIMISÉS =====
        chrome_args = [
            f"--window-position={geo_x},{geo_y}",
            f"--window-size={geo_w},{geo_h}",
            # Performance Windows
            "--disable-background-timer-throttling",    # Pas de throttle onglets background
            "--disable-renderer-backgrounding",         # Pas de pause renderer background
            "--disable-backgrounding-occluded-windows",  # Garder actif même si occulté
            "--disable-component-update",               # Pas de mises à jour composants
            "--no-first-run",                           # Pas de wizard premier lancement
            "--disable-default-apps",                   # Pas d'apps par défaut
            # Mémoire
            "--js-flags=--max-old-space-size=512",      # Limiter heap JS à 512MB
            "--disable-features=TranslateUI",           # Pas de traduction auto
            "--disable-ipc-flooding-protection",        # Pas de protection flood IPC
        ]

        # Anti-détection basique (pour Chromium standard)
        chrome_args.extend([
            "--disable-blink-features=AutomationControlled",  # Masquer webdriver
        ])

        # Block images si demandé
        if getattr(self, '_block_images', False):
            chrome_args.append("--blink-settings=imagesEnabled=false")

        # Proxy du profil
        proxy_str = self._get_profile_proxy(ident)
        if proxy_str:
            chrome_args.append(f"--proxy-server={proxy_str}")
            print(f"{Colors.CYAN}[*] Proxy Chromium: {proxy_str[:40]}...{Colors.RESET}")

        launch_args = {
            "headless": False,
            "args": chrome_args,
        }

        if CHROMIUM_STANDARD_PATH.exists():
            launch_args["executable_path"] = str(CHROMIUM_STANDARD_PATH)
            print(f"{Colors.CYAN}[*] Utilisation du Chromium custom: {CHROMIUM_STANDARD_PATH.name}{Colors.RESET}")
        else:
            print(f"{Colors.CYAN}[*] Utilisation du Chromium intégré de Playwright{Colors.RESET}")

        self.browser = self._playwright.chromium.launch(**launch_args)

        # ===== CRÉER LE CONTEXTE =====
        context_options = {}

        # Viewport depuis la géométrie (ou fingerprint mobile)
        if is_mobile:
            if fingerprint:
                window = fingerprint.get("window", {})
                viewport_w = window.get("innerWidth", 412)
                viewport_h = window.get("innerHeight", 867)
            else:
                viewport_w, viewport_h = 412, 867
            context_options["viewport"] = {"width": viewport_w, "height": viewport_h}
        else:
            context_options["viewport"] = {"width": vp_w, "height": vp_h}

        # NOTE: Pour le Site Recorder, on NE MET PAS is_mobile=True ni has_touch=True
        # car cela empêche la capture des clics souris physiques.

        # User-Agent personnalisé (pour cohérence avec le fingerprint)
        if fingerprint and fingerprint.get("userAgent"):
            context_options["user_agent"] = fingerprint["userAgent"]

        # Locale
        if ident:
            context_options["locale"] = ident.get("locale", "fr-FR")
            context_options["timezone_id"] = ident.get("timezone", "Europe/Paris")

        self.context = self.browser.new_context(**context_options)

        # NOTE: Ne PAS injecter le script ici - le faire dans run() APRÈS avoir configuré
        # expose_function et les listeners CDP pour que tout soit prêt

        self.page = self.context.new_page()

        # ===== CHARGER LES COOKIES DU PROFIL =====
        if self.pm:
            if self.pm.is_unified and self.pm.device_key:
                cookies_path = self.pm.path / f"cookies_{self.pm.device_key}.json"
            else:
                cookies_path = self.pm.path / "cookies.json"

            if cookies_path.exists():
                try:
                    with open(cookies_path, 'r', encoding='utf-8') as f:
                        storage_state = json.load(f)
                    if storage_state.get("cookies"):
                        self.context.add_cookies(storage_state["cookies"])
                        print(f"{Colors.GREEN}[OK] Cookies du profil chargés{Colors.RESET}")
                except (json.JSONDecodeError, OSError, KeyError) as e:
                    print(f"{Colors.YELLOW}[!] Impossible de charger les cookies: {e}{Colors.RESET}")

        # Afficher les infos
        print(f"{Colors.GREEN}[OK] Chromium Standard lancé (optimisé){Colors.RESET}")
        print(f"     Fenêtre: {geo_w}x{geo_h} @ ({geo_x},{geo_y})")
        print(f"     Viewport: {vp_w}x{vp_h}")
        if fingerprint:
            print(f"     UA: {(fingerprint.get('userAgent') or '')[:50]}...")
        if proxy_str:
            print(f"     Proxy: actif")

        return True
    
    def _launch_chromium_fingerprint(self, fingerprint: dict, ident: dict, is_mobile: bool):
        """Lance fingerprint-chromium avec Playwright + optimisations performance."""
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()

        # Générer un seed aléatoire pour le fingerprint de base
        fingerprint_seed = random.randint(1000, 999999)

        # ===== GÉOMÉTRIE FENÊTRE : calculer AVANT le lancement =====
        geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()

        # ===== CONSTRUIRE LES ARGUMENTS DE FINGERPRINT-CHROMIUM =====
        chrome_args = [
            f"--fingerprint={fingerprint_seed}",
            f"--window-position={geo_x},{geo_y}",
            f"--window-size={geo_w},{geo_h}",
            # Performance Windows
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
            "--disable-component-update",
            "--no-first-run",
            "--disable-default-apps",
            "--js-flags=--max-old-space-size=512",
            "--disable-features=TranslateUI",
        ]

        # Block images si demandé
        if getattr(self, '_block_images', False):
            chrome_args.append("--blink-settings=imagesEnabled=false")

        # Plateforme OS
        if fingerprint:
            platform = fingerprint.get("platform", "").lower()
            if "win" in platform:
                chrome_args.append("--fingerprint-platform=windows")
            elif "mac" in platform:
                chrome_args.append("--fingerprint-platform=macos")
            elif "linux" in platform:
                chrome_args.append("--fingerprint-platform=linux")
            else:
                chrome_args.append("--fingerprint-platform=windows")

            # CPU cores
            hw_concurrency = fingerprint.get("hardwareConcurrency")
            if hw_concurrency:
                chrome_args.append(f"--fingerprint-hardware-concurrency={hw_concurrency}")
        else:
            chrome_args.append("--fingerprint-platform=windows")

        # Timezone et langue depuis l'identité
        if ident:
            locale = ident.get("locale", "fr-FR")
            lang = locale.split("-")[0] if locale else "fr"
            chrome_args.append(f"--lang={locale}")
            chrome_args.append(f"--accept-lang={locale},{lang}")
            timezone = ident.get("timezone", "Europe/Paris")
            chrome_args.append(f"--timezone={timezone}")
        else:
            chrome_args.extend([
                "--lang=fr-FR",
                "--accept-lang=fr-FR,fr",
                "--timezone=Europe/Paris",
            ])

        # Proxy du profil
        proxy_str = self._get_profile_proxy(ident)
        if proxy_str:
            chrome_args.append(f"--proxy-server={proxy_str}")
            print(f"{Colors.CYAN}[*] Proxy fingerprint-chromium: {proxy_str[:40]}...{Colors.RESET}")

        # Lancer le navigateur fingerprint-chromium
        self.browser = self._playwright.chromium.launch(
            headless=False,
            executable_path=str(CHROMIUM_FINGERPRINT_PATH),
            args=chrome_args
        )

        # ===== CRÉER LE CONTEXTE AVEC LES BONNES OPTIONS =====
        context_options = {}

        # Viewport depuis la géométrie (ou fingerprint mobile)
        if is_mobile:
            if fingerprint:
                window = fingerprint.get("window", {})
                viewport_w = window.get("innerWidth", 412)
                viewport_h = window.get("innerHeight", 867)
            else:
                viewport_w, viewport_h = 412, 867
            context_options["viewport"] = {"width": viewport_w, "height": viewport_h}
        else:
            context_options["viewport"] = {"width": vp_w, "height": vp_h}

        if fingerprint:
            # Touch support
            max_touch = fingerprint.get("maxTouchPoints", 0)
            if max_touch > 0 or is_mobile:
                context_options["has_touch"] = True
                context_options["is_mobile"] = True

            # User-Agent personnalisé
            user_agent = fingerprint.get("userAgent")
            if user_agent:
                context_options["user_agent"] = user_agent

        # Locale
        if ident:
            context_options["locale"] = ident.get("locale", "fr-FR")
            context_options["timezone_id"] = ident.get("timezone", "Europe/Paris")

        self.context = self.browser.new_context(**context_options)

        # ===== INJECTER LE SCRIPT D'ÉCOUTE AVANT LA CRÉATION DE LA PAGE =====
        try:
            self.context.add_init_script(CLICK_LISTENER_INIT_SCRIPT)
            print(f"{Colors.CYAN}[*] Script d'écoute injecté dans le contexte (avant page){Colors.RESET}")
        except (InjectionError, NetworkError) as e:
            print(f"{Colors.YELLOW}[!] Injection script échouée (fingerprint-chromium): {e}{Colors.RESET}")

        self.page = self.context.new_page()

        # ===== CHARGER LES COOKIES DU PROFIL =====
        if self.pm:
            if self.pm.is_unified and self.pm.device_key:
                cookies_path = self.pm.path / f"cookies_{self.pm.device_key}.json"
            else:
                cookies_path = self.pm.path / "cookies.json"

            if cookies_path.exists():
                try:
                    with open(cookies_path, 'r', encoding='utf-8') as f:
                        storage_state = json.load(f)
                    if storage_state.get("cookies"):
                        self.context.add_cookies(storage_state["cookies"])
                        print(f"{Colors.GREEN}[OK] Cookies du profil chargés{Colors.RESET}")
                except (json.JSONDecodeError, OSError, KeyError) as e:
                    print(f"{Colors.YELLOW}[!] Impossible de charger les cookies: {e}{Colors.RESET}")

        # Afficher les infos
        print(f"{Colors.GREEN}[OK] fingerprint-chromium lancé (optimisé){Colors.RESET}")
        print(f"     Seed: {fingerprint_seed}")
        print(f"     Fenêtre: {geo_w}x{geo_h} @ ({geo_x},{geo_y})")
        print(f"     Viewport: {vp_w}x{vp_h}")
        if fingerprint:
            print(f"     Platform: {fingerprint.get('platform', 'N/A')}")
        if proxy_str:
            print(f"     Proxy: actif")

        return True
    
    def _launch_camoufox(self, fingerprint: dict, camoufox_config: dict, is_mobile: bool, ident: dict = None):
        """Lance Camoufox avec parité checkout_runner (os, webgl, proxy, geoip, Firefox prefs)."""
        from camoufox.sync_api import Camoufox

        camoufox_kw = {
            "headless": False,
            "humanize": True,  # plan §9.1 – mouvement souris similaire au checkout réel
            "config": camoufox_config if camoufox_config else None,
            "i_know_what_im_doing": True,
        }

        # ===== OS + WebGL (parité checkout_runner) =====
        if is_mobile:
            camoufox_kw["os"] = "linux"
            camoufox_kw["webgl_config"] = ("Mesa", "llvmpipe, or similar")
        else:
            # Déterminer l'OS depuis le fingerprint
            platform_str = (fingerprint.get("platform") or "").lower() if fingerprint else ""
            if "win" in platform_str:
                camoufox_kw["os"] = "windows"
            elif "mac" in platform_str:
                camoufox_kw["os"] = "macos"
            elif "linux" in platform_str:
                camoufox_kw["os"] = "linux"
            else:
                camoufox_kw["os"] = "windows"  # Défaut Windows

            # WebGL depuis le fingerprint
            webgl_vendor = fingerprint.get("webGl:vendor", "") if fingerprint else ""
            webgl_renderer = fingerprint.get("webGl:renderer", "") if fingerprint else ""
            if webgl_vendor and webgl_renderer:
                camoufox_kw["webgl_config"] = (webgl_vendor, webgl_renderer)
            else:
                # Fallback : WebGL cohérent avec l'OS
                try:
                    from checkout.config_helpers import _desktop_webgl_for_platform
                    _, webgl_platform = _desktop_webgl_for_platform(self.profile_name or "recorder")
                    camoufox_kw["webgl_config"] = webgl_platform
                except (ImportError, Exception):
                    pass

        # ===== Proxy + GeoIP (parité checkout_runner) =====
        proxy_str = self._get_profile_proxy(ident)
        if proxy_str:
            camoufox_kw["proxy"] = proxy_str
            camoufox_kw["geoip"] = True
            print(f"{Colors.CYAN}[*] Proxy configuré: {proxy_str[:40]}...{Colors.RESET}")

            # WebRTC IP cohérence (comme checkout_runner)
            try:
                from checkout.config_helpers import get_public_ip_via_proxy, get_timezone_from_ip
                webrtc_ip = get_public_ip_via_proxy(proxy_str, "https://api.ipify.org?format=text", timeout=8.0)
                if webrtc_ip and camoufox_config:
                    camoufox_config["webrtc:ipv4"] = webrtc_ip
                    tz_from_ip = get_timezone_from_ip(webrtc_ip)
                    if tz_from_ip:
                        camoufox_config["timezone"] = tz_from_ip
                        print(f"{Colors.CYAN}[*] Timezone via proxy: {tz_from_ip}{Colors.RESET}")
            except (ImportError, Exception):
                pass

        # ===== Block images (optionnel, accélère le recording) =====
        if getattr(self, '_block_images', False):
            camoufox_kw["block_images"] = True

        # ===== Exclude addons inutiles pendant l'enregistrement =====
        camoufox_kw["exclude_addons"] = ["ublock"]  # Pas de blocage pub pendant recording

        # ===== GÉOMÉTRIE : calculer AVANT le lancement pour passer window= =====
        geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()

        if not is_mobile:
            # Camoufox bloque le redimensionnement après lancement,
            # donc on doit passer la taille via le paramètre window=
            camoufox_kw["window"] = (geo_w, geo_h)

        # ===== Binaire local (Navigateur/Camoufox/) =====
        if CAMOUFOX_LOCAL_PATH.exists():
            camoufox_kw["executable_path"] = str(CAMOUFOX_LOCAL_PATH)

        # ===== Lancement =====
        self._camoufox = Camoufox(**{k: v for k, v in camoufox_kw.items() if v is not None})
        self.browser = self._camoufox.__enter__()

        if is_mobile:
            inner_w = fingerprint.get("window", {}).get("innerWidth", 400)
            inner_h = fingerprint.get("window", {}).get("innerHeight", 800)
            self.context = self.browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            self.page = self.context.new_page()
        else:
            # no_viewport=True : le viewport suit la taille de la fenêtre définie par window=
            self.context = self.browser.new_context(no_viewport=True)
            self.page = self.context.new_page()

        # Déplacer la fenêtre à la bonne position (Camoufox la centre par défaut)
        # Uniquement DÉPLACER, pas redimensionner (Camoufox bloque le resize)
        if sys.platform == "win32" and geo_x > 0:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            SWP_NOSIZE = 0x0001
            SWP_NOZORDER = 0x0004
            SWP_NOACTIVATE = 0x0010
            found_hwnd = [None]

            def enum_cb(hwnd, lparam):
                if not user32.IsWindowVisible(hwnd):
                    return True
                cn = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, cn, 256)
                if cn.value == "MozillaWindowClass":
                    found_hwnd[0] = hwnd
                    return False
                return True

            cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
            for attempt in range(5):
                time.sleep(0.3)
                user32.EnumWindows(cb_type(enum_cb), 0)
                if found_hwnd[0]:
                    # SWP_NOSIZE = garder la taille, changer uniquement la position
                    user32.SetWindowPos(found_hwnd[0], None, geo_x, 0, 0, 0,
                                        SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
                    break

        # Afficher les infos détaillées
        print(f"{Colors.GREEN}[OK] Camoufox lancé{Colors.RESET}")
        print(f"     OS: {camoufox_kw.get('os', 'auto')}")
        print(f"     Fenêtre: {geo_w}x{geo_h} @ ({geo_x},{geo_y})")
        if camoufox_kw.get("webgl_config"):
            print(f"     WebGL: {camoufox_kw['webgl_config'][0][:30]}")
        if proxy_str:
            print(f"     Proxy: actif (geoip=True)")
        return True

    def _get_profile_proxy(self, ident: dict) -> Optional[str]:
        """Récupère le proxy du profil si configuré."""
        if not self.pm or not ident:
            return None
        try:
            # Chercher le proxy dans la config du profil
            proxy_data = None
            if hasattr(self.pm, 'data'):
                proxy_data = self.pm.data.get("proxy") or self.pm.data.get("browser", {}).get("proxy")
            if not proxy_data and ident:
                proxy_data = ident.get("proxy")
            if proxy_data:
                from checkout.config_helpers import get_proxy_string
                return get_proxy_string(proxy_data)
        except (ImportError, Exception):
            pass
        return None

    def _launch_nodriver(self, fingerprint: dict, ident: dict, is_mobile: bool):
        """Lance nodriver (undetected-chromium) avec Playwright — anti-détection avancée Chrome."""
        from playwright.sync_api import sync_playwright

        self._playwright = sync_playwright().start()

        # ===== GÉOMÉTRIE FENÊTRE : calculer AVANT le lancement =====
        geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()

        # ===== ARGUMENTS NODRIVER / UNDETECTED CHROMIUM =====
        chrome_args = [
            f"--window-position={geo_x},{geo_y}",
            f"--window-size={geo_w},{geo_h}",
            # Anti-détection avancée
            "--disable-blink-features=AutomationControlled",
            "--exclude-switches=enable-automation",
            "--disable-infobars",
            # Performance Windows
            "--disable-background-timer-throttling",
            "--disable-renderer-backgrounding",
            "--disable-backgrounding-occluded-windows",
            "--disable-component-update",
            "--no-first-run",
            "--disable-default-apps",
            "--js-flags=--max-old-space-size=512",
            "--disable-features=TranslateUI",
            "--disable-ipc-flooding-protection",
            # GPU / Rendering (Windows)
            "--enable-gpu-rasterization",
            "--enable-zero-copy",
            "--ignore-gpu-blocklist",
            # Réseau
            "--disable-features=NetworkService",
        ]

        # Block images si demandé
        if getattr(self, '_block_images', False):
            chrome_args.append("--blink-settings=imagesEnabled=false")

        # Proxy du profil
        proxy_str = self._get_profile_proxy(ident)
        if proxy_str:
            chrome_args.append(f"--proxy-server={proxy_str}")
            print(f"{Colors.CYAN}[*] Proxy nodriver: {proxy_str[:40]}...{Colors.RESET}")

        # Langue/locale
        if ident:
            locale = ident.get("locale", "fr-FR")
            lang = locale.split("-")[0] if locale else "fr"
            chrome_args.extend([
                f"--lang={locale}",
                f"--accept-lang={locale},{lang}",
            ])

        # Chercher un Chromium dans Navigateur/ ou utiliser celui de Playwright
        nodriver_path = None
        # Priorité 1: fingerprint-chromium (déjà anti-détection)
        if CHROMIUM_FINGERPRINT_PATH.exists():
            nodriver_path = str(CHROMIUM_FINGERPRINT_PATH)
        # Priorité 2: Chromium standard
        elif CHROMIUM_STANDARD_PATH.exists():
            nodriver_path = str(CHROMIUM_STANDARD_PATH)

        launch_args = {
            "headless": False,
            "args": chrome_args,
        }
        if nodriver_path:
            launch_args["executable_path"] = nodriver_path
            print(f"{Colors.CYAN}[*] Nodriver avec: {Path(nodriver_path).parent.name}/{Colors.RESET}")
        else:
            print(f"{Colors.CYAN}[*] Nodriver avec Chromium Playwright{Colors.RESET}")

        self.browser = self._playwright.chromium.launch(**launch_args)

        # ===== CONTEXTE AVEC ANTI-DÉTECTION =====
        context_options = {}

        # Viewport depuis la géométrie (ou fingerprint mobile)
        if is_mobile:
            if fingerprint:
                window = fingerprint.get("window", {})
                viewport_w = window.get("innerWidth", 412)
                viewport_h = window.get("innerHeight", 867)
            else:
                viewport_w, viewport_h = 412, 867
            context_options["viewport"] = {"width": viewport_w, "height": viewport_h}
        else:
            context_options["viewport"] = {"width": vp_w, "height": vp_h}

        # User-Agent
        if fingerprint and fingerprint.get("userAgent"):
            context_options["user_agent"] = fingerprint["userAgent"]

        # Locale
        if ident:
            context_options["locale"] = ident.get("locale", "fr-FR")
            context_options["timezone_id"] = ident.get("timezone", "Europe/Paris")

        self.context = self.browser.new_context(**context_options)

        # ===== ANTI-DÉTECTION : Script d'initialisation avant toute page =====
        stealth_init = """
        // Masquer navigator.webdriver
        Object.defineProperty(navigator, 'webdriver', { get: () => undefined });

        // Masquer les propriétés Chrome automation
        if (window.chrome) {
            window.chrome.runtime = window.chrome.runtime || {};
        } else {
            window.chrome = { runtime: {} };
        }

        // Corriger navigator.plugins (vide = suspect)
        Object.defineProperty(navigator, 'plugins', {
            get: () => [
                { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
                { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: '' },
                { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' }
            ]
        });

        // Corriger navigator.languages (#137 - dynamique selon profil)
        if (!navigator.languages || navigator.languages.length === 0) {
            Object.defineProperty(navigator, 'languages', { get: () => __STEALTH_LANGUAGES__ });
        }

        // Masquer Permission query
        const originalQuery = window.Notification && Notification.permission
            ? Notification.permission : 'default';
        """
        # Remplacer le placeholder de langues par les vraies valeurs (#137)
        locale_str = ident.get("locale", "fr-FR") if ident else "fr-FR"
        lang_base = locale_str.split("-")[0] if "-" in locale_str else locale_str
        languages = [locale_str, lang_base, "en-US", "en"]
        stealth_init = stealth_init.replace("__STEALTH_LANGUAGES__", json.dumps(languages))
        try:
            self.context.add_init_script(stealth_init)
        except Exception:
            pass

        self.page = self.context.new_page()

        # ===== CHARGER LES COOKIES =====
        if self.pm:
            if self.pm.is_unified and self.pm.device_key:
                cookies_path = self.pm.path / f"cookies_{self.pm.device_key}.json"
            else:
                cookies_path = self.pm.path / "cookies.json"

            if cookies_path.exists():
                try:
                    with open(cookies_path, 'r', encoding='utf-8') as f:
                        storage_state = json.load(f)
                    if storage_state.get("cookies"):
                        self.context.add_cookies(storage_state["cookies"])
                        print(f"{Colors.GREEN}[OK] Cookies du profil chargés{Colors.RESET}")
                except (json.JSONDecodeError, OSError, KeyError) as e:
                    print(f"{Colors.YELLOW}[!] Impossible de charger les cookies: {e}{Colors.RESET}")

        # Afficher les infos
        print(f"{Colors.GREEN}[OK] Nodriver (undetected-chromium) lancé{Colors.RESET}")
        print(f"     Fenêtre: {geo_w}x{geo_h} @ ({geo_x},{geo_y})")
        print(f"     Viewport: {vp_w}x{vp_h}")
        print(f"     Anti-détection: webdriver masqué, plugins simulés")
        if fingerprint:
            print(f"     UA: {(fingerprint.get('userAgent') or '')[:50]}...")
        if proxy_str:
            print(f"     Proxy: actif")

        return True

    def _save_cookies(self):
        """Sauvegarde les cookies de la session dans le profil."""
        if not self.pm or not self.context:
            return
        
        try:
            # Récupérer les cookies du contexte
            cookies = self.context.cookies()
            
            if not cookies:
                print(f"{Colors.YELLOW}[!] Aucun cookie à sauvegarder{Colors.RESET}")
                return
            
            # Déterminer le chemin du fichier cookies
            if self.pm.is_unified and self.pm.device_key:
                cookies_path = self.pm.path / f"cookies_{self.pm.device_key}.json"
            else:
                cookies_path = self.pm.path / "cookies.json"
            
            # Charger les cookies existants pour merger
            existing_cookies = []
            if cookies_path.exists():
                try:
                    with open(cookies_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        existing_cookies = data.get("cookies", [])
                except (json.JSONDecodeError, OSError, KeyError):  # Fichier corrompu ou inaccessible
                    pass
            
            # Merger les cookies (nouveaux remplacent les anciens pour le même domaine/nom/path #136)
            cookies_dict = {}
            for c in existing_cookies:
                key = f"{c.get('domain', '')}|{c.get('name', '')}|{c.get('path', '/')}"
                cookies_dict[key] = c

            for c in cookies:
                key = f"{c.get('domain', '')}|{c.get('name', '')}|{c.get('path', '/')}"
                cookies_dict[key] = c
            
            merged_cookies = list(cookies_dict.values())
            
            # Sauvegarder
            storage_state = {"cookies": merged_cookies}
            with open(cookies_path, 'w', encoding='utf-8') as f:
                json.dump(storage_state, f, indent=2, ensure_ascii=False)
            
            print(f"{Colors.GREEN}[OK] Cookies sauvegardés ({len(merged_cookies)} cookies){Colors.RESET}")
            print(f"     Fichier: {cookies_path.name}")
            
        except (ConfigurationError, OSError) as e:
            print(f"{Colors.RED}[!] Erreur sauvegarde cookies: {e}{Colors.RESET}")
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            print(f"{Colors.RED}[!] Erreur inattendue sauvegarde cookies: {e}{Colors.RESET}")
    
    def _print_coverage_summary(self, session_data):
        """Affiche un résumé de couverture des champs détectés vs remplis."""
        import re as _re
        events = session_data.get("events", [])

        # Collecter les champs depuis form_scan
        scanned_fields = []
        for ev in events:
            if ev.get("type") == "form_scan":
                for field in ev.get("fields", []):
                    scanned_fields.append(field)

        # Collecter les champs remplis (input events avec value_entered)
        filled_selectors = set()
        filled_names = set()
        for ev in events:
            if ev.get("type") == "input" and (ev.get("value_entered") or ev.get("value_length", 0) > 0):
                if ev.get("selector"):
                    filled_selectors.add(ev["selector"])
                if ev.get("element_name"):
                    filled_names.add(ev["element_name"])
            elif ev.get("type") in ("change", "select") and ev.get("new_value"):
                if ev.get("selector"):
                    filled_selectors.add(ev["selector"])
                if ev.get("element_name"):
                    filled_names.add(ev["element_name"])

        # Collecter les iframes détectées
        iframes = [ev for ev in events if ev.get("type") == "iframe_detected"]
        payment_iframes = [f for f in iframes if f.get("is_payment_iframe")]
        cross_origin_iframes = [f for f in iframes if f.get("is_cross_origin")]

        # Collecter les sélecteurs fragiles (IDs dynamiques)
        fragile_selectors = []
        for ev in events:
            sel = ev.get("selector", "")
            if sel and _re.search(r"#[\w-]*\d{4,}", sel):
                alts = ev.get("selector_alternatives", [])
                better = next((a for a in alts if "[name=" in a or "data-testid" in a), None)
                if better:
                    fragile_selectors.append((sel, better))

        # Dropdown custom détectés
        custom_dropdowns = [ev for ev in events if ev.get("is_custom_dropdown")]

        print(f"\n{Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"{Colors.CYAN}   RÉSUMÉ DE COUVERTURE{Colors.RESET}")
        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}")

        if scanned_fields:
            filled_count = 0
            unfilled = []
            for field in scanned_fields:
                name = field.get("name", "")
                sel = field.get("selector", "")
                is_filled = name in filled_names or sel in filled_selectors
                if is_filled:
                    filled_count += 1
                else:
                    unfilled.append(field)

            print(f"\n  Champs détectés (form_scan) : {len(scanned_fields)}")
            print(f"  Champs remplis              : {filled_count}")
            print(f"  Champs manquants            : {len(unfilled)}")

            # Afficher les champs manquants
            for field in unfilled[:10]:
                label = field.get("label") or field.get("name") or field.get("selector", "?")
                req = " (requis)" if field.get("required") else ""
                print(f"  {Colors.YELLOW}[!!]{Colors.RESET} {label[:40]:<40}{req}")
        else:
            input_count = sum(1 for ev in events if ev.get("type") == "input")
            click_count = sum(1 for ev in events if ev.get("type") == "click")
            print(f"\n  Inputs capturés : {input_count}")
            print(f"  Clics capturés  : {click_count}")

        if fragile_selectors:
            print(f"\n  {Colors.YELLOW}Sélecteurs fragiles :{Colors.RESET}")
            for sel, better in fragile_selectors[:5]:
                print(f"  {Colors.YELLOW}[!]{Colors.RESET} {sel[:35]} -> utiliser {better[:35]}")

        if payment_iframes:
            print(f"\n  {Colors.CYAN}Iframes de paiement :{Colors.RESET}")
            for iframe in payment_iframes:
                src = (iframe.get("iframe_src") or "inconnu")[:50]
                co = " (cross-origin)" if iframe.get("is_cross_origin") else ""
                print(f"  {Colors.CYAN}[PSP]{Colors.RESET} {src}{co}")

        if custom_dropdowns:
            print(f"\n  {Colors.GREEN}Dropdowns custom détectés : {len(custom_dropdowns)}{Colors.RESET}")

        print(f"{Colors.CYAN}{'='*60}{Colors.RESET}\n")

    def _take_screenshot(self, label: str = "auto"):
        """Prend un screenshot si possible et sous la limite (#20)."""
        if self._screenshot_count >= self._max_screenshots:
            return
        if not self._is_page_alive() or not _state.session_folder:
            return
        try:
            self._screenshot_count += 1
            filename = f"screenshot_{self._screenshot_count:02d}_{label}.png"
            path = _state.session_folder / filename
            self.page.screenshot(path=str(path), timeout=5000)
            print(f"  {Colors.CYAN}[📸 {self._screenshot_count}] {filename}{Colors.RESET}")
        except Exception:
            pass  # Non-critique

    def _is_page_alive(self) -> bool:
        """Vérifie si la page Playwright est encore ouverte (thread-safe). (#35)"""
        try:
            page = self.page
            return page is not None and not page.is_closed()
        except (AttributeError, RuntimeError):
            return False

    def _cleanup_browser(self):
        """Ferme proprement le navigateur, y compris kill du process orphelin (#135)."""
        try:
            if self.browser_type in ("chromium", "chromium-fp", "nodriver"):
                if self.context:
                    self.context.close()
                if self.browser:
                    self.browser.close()
                if self._playwright:
                    self._playwright.stop()
            else:
                if hasattr(self, '_camoufox') and self._camoufox:
                    self._camoufox.__exit__(None, None, None)
        except (OSError, RuntimeError):  # Cleanup silencieux - navigateur peut être déjà fermé
            pass
        # Kill process orphelin si PID connu (#135)
        browser_pid = getattr(self, '_browser_pid', None)
        if browser_pid:
            try:
                if sys.platform == "win32":
                    import subprocess
                    subprocess.run(["taskkill", "/F", "/PID", str(browser_pid)],
                                   capture_output=True, timeout=5)
                else:
                    import os as _os, signal
                    _os.kill(browser_pid, signal.SIGTERM)
            except Exception:
                pass  # Deja termine
    
    def _on_page_crash(self):
        """Recovery après crash de page Playwright (JS OOM, etc.) (#33)."""
        print(f"  {Colors.RED}[CRASH] Page crashée ! Tentative de recovery...{Colors.RESET}")
        try:
            # Sauvegarder ce qu'on a
            if _state.session_data.get('events') and _state.session_folder:
                try:
                    emergency_path = _state.session_folder / "session_emergency.json"
                    with open(emergency_path, 'w', encoding='utf-8') as f:
                        json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
                    print(f"  {Colors.YELLOW}[CRASH] Session sauvegardée: {emergency_path}{Colors.RESET}")
                except Exception:
                    pass

            # Tenter de récupérer la dernière URL
            events = _state.session_data.get("events", [])
            last_url = ""
            for evt in reversed(events):
                if evt.get("page_url"):
                    last_url = evt["page_url"]
                    break

            # Réouvrir une page
            if self.context:
                self.page = self.context.new_page()
                self.page.on("console", self.on_console_message)
                self.page.on("framenavigated", self.on_navigation)
                self.page.on("frameattached", self._on_frame_attached)
                self.page.on("response", self._on_network_response)
                self.page.on("crash", self._on_page_crash)

                if last_url:
                    self.page.goto(last_url, wait_until="domcontentloaded", timeout=15000)
                    self.page.evaluate(CLICK_LISTENER_SCRIPT)
                    print(f"  {Colors.GREEN}[CRASH] Page ré-ouverte sur {last_url[:60]}{Colors.RESET}")
                else:
                    print(f"  {Colors.YELLOW}[CRASH] Pas d'URL précédente, page vierge ouverte{Colors.RESET}")
        except Exception as e:
            print(f"  {Colors.RED}[CRASH] Recovery échouée: {e}{Colors.RESET}")

    def _on_new_page(self, new_page):
        """Capture les popups et nouveaux onglets de paiement externe (#45)."""
        try:
            new_url = new_page.url
            print(f"  {Colors.YELLOW}[POPUP] Nouvel onglet détecté: {new_url[:60]}{Colors.RESET}")

            # Attendre le chargement
            try:
                new_page.wait_for_load_state("domcontentloaded", timeout=10000)
            except (PageLoadError, CheckoutTimeoutError):
                pass

            # Injecter le recorder dans le nouvel onglet
            try:
                new_page.evaluate(CLICK_LISTENER_SCRIPT)
            except (InjectionError, NetworkError):
                print(f"  {Colors.YELLOW}[POPUP] Injection échouée sur {new_url[:40]}{Colors.RESET}")
                return

            # Brancher les listeners Python
            new_page.on("console", self.on_console_message)
            new_page.on("response", self._on_network_response)
            new_page.on("frameattached", self._on_frame_attached)

            # Enregistrer l'événement popup
            _payment_keywords = ['mollie', 'stripe', 'paypal', 'klarna', 'adyen',
                                 'checkout', 'payment', '3ds', 'secure', 'worldpay',
                                 'braintree', 'ingenico', 'multisafepay']
            _state.add_event({
                "type": "popup_opened",
                "timestamp": int(time.time() * 1000),
                "url": new_url,
                "is_payment_popup": any(d in new_url.lower() for d in _payment_keywords)
            })
            print(f"  {Colors.GREEN}[POPUP] Recorder injecté dans le nouvel onglet{Colors.RESET}")
        except Exception as e:
            print(f"  {Colors.RED}[POPUP] Erreur capture popup: {e}{Colors.RESET}")

    # Blocklist déléguée à recording_engine.DEFAULT_IFRAME_BLOCKLIST

    def _on_frame_attached(self, frame):
        """Callback pour les nouvelles frames - délègue à FrameInjector."""
        try:
            if self._frame_injector is not None:
                self._frame_injector._inject_frame(frame, CLICK_LISTENER_SCRIPT)
        except Exception as _e:
            print(f"  {Colors.YELLOW}[FRAME] Erreur injection frame: {_e!r}{Colors.RESET}")

    def _on_network_response(self, response):
        """Capture les réponses réseau pertinentes (checkout, paiement, validation AJAX)."""
        try:
            url = response.url
            status = response.status

            # Filtrer : garder uniquement les API checkout/paiement, ignorer assets/analytics
            url_lower = url.lower()
            relevant_keywords = (
                'checkout', 'cart', 'order', 'payment', 'validate', 'address',
                'shipping', 'delivery', 'coupon', 'discount', 'promo',
                'login', 'register', 'account', 'auth', 'token',
                '3ds', 'secure', 'challenge', 'authenticate',
                'billing', 'invoice', 'confirm', 'submit',
            )
            ignore_extensions = (
                '.js', '.css', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.ico',
                '.woff', '.woff2', '.ttf', '.eot', '.map', '.webp',
            )
            # Ignorer les assets statiques
            if any(url_lower.endswith(ext) for ext in ignore_extensions):
                return
            # Ignorer analytics/tracking
            ignore_domains = (
                'google-analytics', 'googletagmanager', 'facebook.com/tr',
                'doubleclick', 'analytics', 'hotjar', 'segment.io',
                'sentry.io', 'newrelic', 'datadome', 'cloudflare',
            )
            if any(d in url_lower for d in ignore_domains):
                return

            # Garder seulement les requêtes pertinentes OU les erreurs
            is_relevant = any(k in url_lower for k in relevant_keywords)
            is_error = status >= 400
            is_redirect = 300 <= status < 400

            if not (is_relevant or is_error or is_redirect):
                return

            # Déduplication réseau : ignorer les requêtes identiques dans les 2 dernières secondes (#36)
            dedup_key = (response.request.method, urlparse(url).path, status)
            now = time.time()
            if dedup_key in self._recent_network and (now - self._recent_network[dedup_key]) < 2.0:
                return
            self._recent_network[dedup_key] = now

            # Nettoyage périodique : supprimer les entrées >30s (#42)
            if len(self._recent_network) > 200:
                expired = [k for k, t in self._recent_network.items() if (now - t) > 30.0]
                for k in expired:
                    del self._recent_network[k]

            event = {
                "type": "network_response",
                "timestamp": int(time.time() * 1000),
                "url": url[:300],
                "status": status,
                "method": response.request.method,
                "is_error": is_error,
                "is_redirect": is_redirect,
                "content_type": response.headers.get("content-type", "")[:80],
            }

            # Détecter les redirections 3DS
            if is_redirect:
                location = response.headers.get("location", "")
                psp_domains = ('stripe', 'adyen', 'paypal', 'mollie', 'checkout.com',
                               'worldpay', 'braintree', '3ds', 'secure')
                if any(d in location.lower() for d in psp_domains):
                    event["is_3ds_redirect"] = True
                    event["redirect_url"] = location[:200]

            # Détecter rate limiting
            if status == 429:
                event["retry_after"] = response.headers.get("retry-after", "")

            event_id = _state.add_event(event)
            if event_id is not None:
                # Affichage condensé
                if is_error:
                    color = Colors.RED
                    label = f"HTTP {status}"
                elif is_redirect:
                    color = Colors.YELLOW
                    label = f"REDIRECT {status}"
                else:
                    color = Colors.CYAN
                    label = f"NET {status}"
                # Extraire le path pour un affichage compact
                try:
                    path = urlparse(url).path[-50:]
                except (ValueError, AttributeError):
                    path = url[-50:]
                print(f"  {color}[{label}]{Colors.RESET} {response.request.method} {path}")

        except (AttributeError, TypeError, OSError):
            pass  # Réponse malformée ou page fermée
    
    def run(self, start_url: str, resume_path: Optional[str] = None, record_phase: Optional[int] = None):
        """Lance l'enregistrement. resume_path: reprend session existante (#49). record_phase: re-enregistre une seule phase (#29)."""
        # Reset thread-safe state for new session
        _state.reset()
        if record_phase is not None:
            _state.phase_marker_count = record_phase - 1  # Commencer le compteur juste avant
            print(f"{Colors.YELLOW}[PHASE] Re-enregistrement de la phase {record_phase} uniquement{Colors.RESET}")
            print(f"{Colors.YELLOW}[PHASE] Naviguez jusqu'à la phase {record_phase}, puis appuyez F1 pour commencer{Colors.RESET}")

        # Reprise de session (#49)
        if resume_path:
            resume_file = Path(resume_path)
            if resume_file.exists():
                try:
                    with open(resume_file, 'r', encoding='utf-8') as f:
                        old_session = json.load(f)
                    # Valider les cles requises (#125)
                    if not isinstance(old_session, dict) or "events" not in old_session:
                        print(f"{Colors.RED}[RESUME] Session invalide: cles 'events' manquante{Colors.RESET}")
                        old_session = {"events": [], "notes": [], "phase_markers": []}
                    if not isinstance(old_session.get("events"), list):
                        print(f"{Colors.RED}[RESUME] Session corrompue: 'events' n'est pas une liste{Colors.RESET}")
                        old_session["events"] = []
                    # Charger les events existants
                    for evt in old_session.get("events", []):
                        _state.session_data["events"].append(evt)
                        _state.event_counter += 1
                    _state.session_data["notes"] = old_session.get("notes", [])
                    _state.session_data["phase_markers"] = old_session.get("phase_markers", [])
                    _state.phase_marker_count = len(_state.session_data["phase_markers"])
                    # Reprendre sur la dernière URL si pas de start_url
                    if not start_url:
                        for evt in reversed(_state.session_data["events"]):
                            if evt.get("page_url"):
                                start_url = evt["page_url"]
                                break
                    print(f"{Colors.GREEN}[RESUME] Session chargée: {len(_state.session_data['events'])} events, {_state.phase_marker_count} phases{Colors.RESET}")
                    print(f"{Colors.CYAN}[RESUME] Reprise sur: {start_url[:60] if start_url else 'URL manquante'}{Colors.RESET}")
                except (json.JSONDecodeError, OSError) as e:
                    print(f"{Colors.RED}[RESUME] Erreur chargement session: {e}{Colors.RESET}")

        # Extraire le nom du site
        site_name = get_site_name(start_url) if start_url else "blank"

        # Créer le dossier de session
        _state.session_folder = create_session_folder(site_name)

        # Ouvrir le fichier de log console (avec atexit cleanup #121)
        try:
            _state.console_log_file = open(_state.session_folder / "console.log", 'w', encoding='utf-8')
            import atexit
            atexit.register(lambda: _state.console_log_file.close() if _state.console_log_file and not _state.console_log_file.closed else None)
        except OSError as e:
            print(f"{Colors.RED}[!] Impossible d'ouvrir le log console: {e}{Colors.RESET}")
            _state.console_log_file = None

        self.start_time = time.time()

        # Configurer le profil (pour Camoufox ou cookies)
        ident, fingerprint = self.setup_profile()
        camoufox_config = self.build_camoufox_config(ident, fingerprint)

        # Déterminer le type de device
        is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 if fingerprint else False
        device_type = "mobile" if is_mobile else "desktop"

        # Extraire les infos viewport réel (géométrie calculée) et user_agent
        geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()
        if is_mobile:
            viewport_w = fingerprint.get("window", {}).get("innerWidth", 400) if fingerprint else 400
            viewport_h = fingerprint.get("window", {}).get("innerHeight", 800) if fingerprint else 800
        else:
            viewport_w = vp_w
            viewport_h = vp_h
        user_agent = fingerprint.get("userAgent", "") if fingerprint else ""

        # Initialiser les données de session avec infos device
        _state.session_data = {
            "site": site_name,
            "start_url": start_url or "about:blank",
            "session_date": datetime.datetime.now().isoformat(),
            "duration_seconds": 0,
            "profile_used": self.profile_name,
            "profile_mode": "existing" if self.profile_name else "guest",
            "browser_type": self.browser_type,
            "device_type": device_type,
            "device_key": self.device_key,
            "viewport": {"width": viewport_w, "height": viewport_h},
            "user_agent": user_agent,
            "is_touch": is_mobile,
            "events": [],
            "notes": [],
            "phase_markers": []
        }

        # Démarrer le listener clavier
        kb_thread = threading.Thread(target=keyboard_listener_thread, daemon=True)
        kb_thread.start()

        # Déterminer le nom du navigateur pour l'affichage
        browser_names = {
            "chromium": "Chromium Standard",
            "chromium-fp": "fingerprint-chromium",
            "camoufox": "Camoufox",
            "nodriver": "Undetected Chromium"
        }
        browser_name = browser_names.get(self.browser_type, self.browser_type)

        print(f"\n{Colors.GREEN}[*] Démarrage de l'enregistrement...{Colors.RESET}")
        print(f"{Colors.CYAN}    Navigateur: {browser_name}{Colors.RESET}")
        print(f"{Colors.CYAN}    Site: {site_name}{Colors.RESET}")
        print(f"{Colors.CYAN}    Profil: {self.profile_name or 'Mode Invité'}{Colors.RESET}")
        print(f"{Colors.CYAN}    Device: {device_type.upper()} ({viewport_w}x{viewport_h}){Colors.RESET}")
        print(f"{Colors.CYAN}    Dossier: {_state.session_folder}{Colors.RESET}")
        print(f"\n{Colors.YELLOW}    Contrôles: F1=Phase, F2=Analyser(IA), F4=Note, ESC=Terminer{Colors.RESET}\n")

        try:
            # Lancer le navigateur selon le type choisi
            if self.browser_type == "chromium":
                # Chromium Standard — capture fiable, optimisé performance
                self._launch_chromium_standard(fingerprint, ident, is_mobile)
            elif self.browser_type == "chromium-fp":
                # fingerprint-chromium — anti-détection Chromium, optimisé
                self._launch_chromium_fingerprint(fingerprint, ident, is_mobile)
            elif self.browser_type == "nodriver":
                # Undetected Chromium — anti-détection avancée Chrome
                self._launch_nodriver(fingerprint, ident, is_mobile)
            else:
                # Camoufox — optimisé : os, webgl, proxy, geoip, Firefox prefs
                self._launch_camoufox(fingerprint, camoufox_config, is_mobile, ident)

            # Tracker le PID du navigateur pour cleanup (#135)
            try:
                if self.browser and hasattr(self.browser, '_impl_obj'):
                    proc = getattr(self.browser._impl_obj, '_process', None)
                    if proc and hasattr(proc, 'pid'):
                        self._browser_pid = proc.pid
            except Exception:
                pass

            # ===== ORDRE CRITIQUE POUR LA CAPTURE D'ÉVÉNEMENTS (MULTI-MÉTHODES) =====
            # IMPORTANT (#138): tous les listeners DOIVENT être attachés AVANT page.goto()

            # 1. D'abord configurer les listeners Python (AVANT tout le reste)
            self.page.on("console", self.on_console_message)
            self.page.on("framenavigated", self.on_navigation)
            self.page.on("frameattached", self._on_frame_attached)
            self.page.on("response", self._on_network_response)
            self.page.on("crash", self._on_page_crash)  # Recovery crash page (#33)

            # Capture popups/nouveaux onglets de paiement (#45)
            self.context.on("page", self._on_new_page)

            print(f"{Colors.CYAN}[*] Listeners Python configurés (console, navigation, iframes, réseau, popups){Colors.RESET}")

            # 2. Pour les navigateurs Chromium: Configurer les méthodes CDP (M1, M2, M5)
            if self.browser_type in ("chromium", "chromium-fp", "nodriver"):
                self._setup_cdp_for_chrome()

            # 3. M7: Exposer la fonction de callback (optionnel, le console.log M6 est principal)
            try:
                self.page.expose_function("_recorderCallback", self.handle_recorder_event)
                print(f"{Colors.GREEN}[M7] Callback expose_function configuré{Colors.RESET}")
            except Exception as e:  # Catch-all: expose_function peut échouer de nombreuses façons (Playwright)
                print(f"{Colors.YELLOW}[M7] expose_function échoué: {e}{Colors.RESET}")

            # 4. Ajouter le script d'injection automatique via Playwright
            self.page.context.add_init_script(CLICK_LISTENER_INIT_SCRIPT)
            print(f"{Colors.CYAN}[*] add_init_script configuré (backup de M1){Colors.RESET}")

            # 4. Charger les cookies si profil existant et Camoufox (pour Chromium c'est fait dans _launch_chromium)
            if self.pm and self.browser_type == "camoufox":
                if self.pm.is_unified and self.pm.device_key:
                    cookies_path = self.pm.path / f"cookies_{self.pm.device_key}.json"
                else:
                    cookies_path = self.pm.path / "cookies.json"

                if cookies_path.exists():
                    try:
                        with open(cookies_path, 'r', encoding='utf-8') as f:
                            storage_state = json.load(f)
                        if storage_state.get("cookies"):
                            self.page.context.add_cookies(storage_state["cookies"])
                            print(f"{Colors.GREEN}[OK] Cookies chargés{Colors.RESET}")
                    except (json.JSONDecodeError, OSError, KeyError):  # Fichier corrompu ou inaccessible
                        pass

            # 5. Petit délai pour les navigateurs Chromium pour s'assurer que tout est prêt
            if self.browser_type in ("chromium", "chromium-fp", "nodriver"):
                time.sleep(0.3)

            # 6. Naviguer vers l'URL de départ
            if start_url:
                self.page.goto(start_url, timeout=60000)
            else:
                self.page.goto("about:blank")

            self.last_url = self.page.url

            # 7. Attendre que la page soit chargée avant d'injecter le recorder (plan §9.1 – Playwright)
            #    Garantit que le DOM est prêt et évite capture sur page vide.
            try:
                self.page.wait_for_load_state("domcontentloaded", timeout=10000)
            except PageLoadError:
                pass
            except CheckoutTimeoutError:  # Timeout chargement page
                pass

            # 8. Injecter manuellement les listeners (double sécurité)
            time.sleep(0.5)  # Petit délai pour le DOM
            try:
                self.page.evaluate(CLICK_LISTENER_SCRIPT)
                print(f"{Colors.GREEN}[OK] Listeners JS injectés manuellement{Colors.RESET}")
            except NetworkError as e:
                print(f"{Colors.YELLOW}[!] Erreur réseau injection: {e}{Colors.RESET}")
            except (CheckoutTimeoutError, RuntimeError) as e:
                print(f"{Colors.YELLOW}[!] Injection manuelle échouée: {e}{Colors.RESET}")

            # #97 — AI status indicator: expose AI availability to overlay
            try:
                ai_available = _try_ai("ai_check_status") is not None
                self.page.evaluate(f"() => {{ window._recorderAIActive = {str(ai_available).lower()}; window._recorderAIHints = {{}}; }}")
                if ai_available:
                    print(f"{Colors.MAGENTA}[AI] Assistant IA actif{Colors.RESET}")
            except Exception:
                pass

            print(f"{Colors.GREEN}[OK] Navigateur prêt. Effectuez vos actions...{Colors.RESET}\n")

            # Variable pour le polling (heartbeat-based health check)
            last_listener_check = time.time()
            last_heartbeat_count = 0

            # Boucle principale
            while not _state.stop_flag:
                # Marqueur de phase (F1) - consume pattern
                phase_set, phase_count = _state.consume_phase_marker()
                if phase_set:
                    phase_event = {
                        "type": "phase_marker",
                        "timestamp": int(time.time() * 1000),
                        "marker_index": phase_count,
                        "page_url": self.page.url
                    }
                    _state.session_data["events"].append(phase_event)
                    _state.session_data.setdefault("phase_markers", []).append(phase_event)
                    url_path = urlparse(self.page.url).path
                    print(f"  {Colors.MAGENTA}[PHASE #{phase_count}] Marqueur enregistré (URL: {url_path}){Colors.RESET}")
                    # Screenshot automatique à chaque phase (#20)
                    self._take_screenshot(f"phase_{phase_count}")

                # Note (F4) - consume pattern
                note_set = _state.consume_note()
                if note_set:
                    _state.session_data["notes"].append({
                        "timestamp": int(time.time() * 1000),
                        "page_url": self.page.url,
                        "text": f"Point important marqué à {datetime.datetime.now().strftime('%H:%M:%S')}"
                    })
                    print(f"  {Colors.YELLOW}[NOTE] Point marqué{Colors.RESET}")

                # AI Analyze (F2) - consume pattern
                if _state.consume_ai_analyze():
                    try:
                        from recorder_ai_assist import RecorderAIAssist
                        _ai_assist = RecorderAIAssist()
                        if _ai_assist.is_available():
                            print(f"  {Colors.CYAN}[AI] Analyse de la page en cours...{Colors.RESET}")
                            suggestions = _ai_assist.analyze_page(self.page)
                            if suggestions:
                                _ai_assist.highlight_suggestions(self.page, suggestions)
                                print(f"  {Colors.GREEN}[AI] {len(suggestions)} suggestions trouvées :{Colors.RESET}")
                                for s in suggestions:
                                    conf_color = Colors.GREEN if s.confidence > 80 else (Colors.YELLOW if s.confidence >= 50 else Colors.RED)
                                    print(f"       {conf_color}{s.field_name}{Colors.RESET}: {s.selector} ({s.confidence}%)")
                            else:
                                print(f"  {Colors.YELLOW}[AI] Aucun champ détecté sur cette page{Colors.RESET}")
                        else:
                            print(f"  {Colors.YELLOW}[AI] Assistant IA non disponible (aucun provider configuré){Colors.RESET}")
                    except Exception as _ai_err:
                        print(f"  {Colors.YELLOW}[AI] Erreur analyse: {_ai_err}{Colors.RESET}")

                # M3: Heartbeat-based polling - vérifie que les listeners sont vivants (toutes les 2s)
                if time.time() - last_listener_check > 2.0:
                    try:
                        if not self._is_page_alive():
                            print(f"\n{Colors.YELLOW}[*] Navigateur fermé, arrêt de l'enregistrement...{Colors.RESET}")
                            break
                        heartbeat = self.page.evaluate("() => window._recorderHeartbeatCount || 0", timeout=3000)
                        is_installed = self.page.evaluate("() => window._recorderInstalled === true", timeout=3000)
                        if not is_installed or (heartbeat <= last_heartbeat_count and last_heartbeat_count > 0):
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                            reason = "flag absent" if not is_installed else "heartbeat stale"
                            print(f"  {Colors.YELLOW}[M3] Listeners réinjectés ({reason}){Colors.RESET}")
                            self._injection_fail_count = 0
                        else:
                            self._injection_fail_count = 0
                        last_heartbeat_count = heartbeat
                    except (NetworkError, RuntimeError, OSError):
                        try:
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        except (InjectionError, NetworkError, RuntimeError, OSError):
                            self._injection_fail_count += 1
                    except (InjectionError, CheckoutError):
                        try:
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        except (InjectionError, NetworkError, RuntimeError, OSError):
                            pass
                    except Exception:
                        # Navigateur fermé (TargetClosedError, etc.)
                        print(f"\n{Colors.YELLOW}[*] Navigateur fermé, arrêt de l'enregistrement...{Colors.RESET}")
                        break
                    last_listener_check = time.time()

                    # Alerte CSP si trop d'échecs d'injection consécutifs (#46)
                    if self._injection_fail_count >= 5 and self._injection_fail_count != -999:
                        print(f"\n  {Colors.RED}{'='*60}")
                        print(f"  [!] ALERTE: Script recorder bloqué (CSP probable)")
                        print(f"      Les événements ne sont PAS capturés.")
                        print(f"  {Colors.YELLOW}  -> Utiliser Camoufox ou --disable-csp")
                        print(f"  {Colors.RED}{'='*60}\n{Colors.RESET}")
                        self._injection_fail_count = -999  # N'afficher qu'une fois

                time.sleep(0.1)  # Sleep plus court pour réactivité

            # Sauvegarder les cookies si profil existant
            self._save_cookies()

            # Calculer la durée
            _state.session_data["duration_seconds"] = int(time.time() - self.start_time)

            # Sauvegarder le JSON (avant fermeture navigateur pour validation live)
            json_path = _state.session_folder / "session.json"
            try:
                with open(json_path, 'w', encoding='utf-8') as f:
                    json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
                _state._session_saved = True  # Flag pour éviter double sauvegarde urgence (#34)
            except (OSError, TypeError, ValueError) as e:
                print(f"{Colors.RED}[!] Erreur sauvegarde session JSON: {e}{Colors.RESET}")
                # Fallback: tenter un chemin temporaire
                try:
                    import tempfile
                    fallback_path = Path(tempfile.gettempdir()) / f"swiftfox_session_{int(time.time())}.json"
                    with open(fallback_path, 'w', encoding='utf-8') as f:
                        json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
                    _state._session_saved = True
                    print(f"{Colors.YELLOW}[!] Session sauvegardée en fallback: {fallback_path}{Colors.RESET}")
                except Exception as e2:
                    print(f"{Colors.RED}[!] Echec sauvegarde fallback: {e2}{Colors.RESET}")

            # Nettoyer le fichier emergency si reprise réussie (#49)
            if resume_path:
                try:
                    Path(resume_path).unlink(missing_ok=True)
                except OSError:
                    pass

            print(f"\n{Colors.GREEN}{'='*60}{Colors.RESET}")
            print(f"{Colors.GREEN}[OK] Enregistrement terminé !{Colors.RESET}")
            print(f"{Colors.CYAN}    Durée: {_state.session_data['duration_seconds']} secondes{Colors.RESET}")
            print(f"{Colors.CYAN}    Événements: {len(_state.session_data['events'])}{Colors.RESET}")
            print(f"{Colors.MAGENTA}    Phases marquées (F1): {len(_state.session_data.get('phase_markers', []))}{Colors.RESET}")
            print(f"{Colors.CYAN}    Notes: {len(_state.session_data['notes'])}{Colors.RESET}")
            print(f"{Colors.CYAN}    Log console: {_state.session_folder / 'console.log'}{Colors.RESET}")
            print(f"{Colors.CYAN}    Dossier: {_state.session_folder}{Colors.RESET}")
            print(f"{Colors.GREEN}{'='*60}{Colors.RESET}")

            # ===== RÉSUMÉ DE COUVERTURE =====
            self._print_coverage_summary(_state.session_data)

            # ===== AI POST-RECORDING (#88 + #95) =====
            ai_analysis = _try_ai("ai_analyze_session", _state.session_data)
            if ai_analysis and not ai_analysis.get("error"):
                _state.session_data["ai_analysis"] = ai_analysis
                # Re-save with AI analysis
                try:
                    with open(json_path, 'w', encoding='utf-8') as f:
                        json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
                except Exception:
                    pass

            ai_summary = _try_ai("ai_summarize_session", _state.session_data)
            if ai_summary and not ai_summary.get("error"):
                _state.session_data["ai_summary"] = ai_summary
                print(f"\n{Colors.CYAN}  {'─'*50}")
                print(f"  🤖 Résumé AI : {ai_summary.get('summary', '')}")
                strengths = ai_summary.get("strengths", [])
                if strengths:
                    for s in strengths[:3]:
                        print(f"  {Colors.GREEN}  ✓ {s}{Colors.RESET}")
                weaknesses = ai_summary.get("weaknesses", [])
                if weaknesses:
                    for w in weaknesses[:3]:
                        print(f"  {Colors.YELLOW}  ⚠ {w}{Colors.RESET}")
                recs = ai_summary.get("recommendations", [])
                if recs:
                    for r in recs[:3]:
                        print(f"  {Colors.MAGENTA}  → {r}{Colors.RESET}")
                print(f"{Colors.CYAN}  {'─'*50}{Colors.RESET}")

            # Proposer de générer directement le site_config.json
            # La page est encore ouverte : on peut valider les sélecteurs live (Sprint 3 Phase 2.6)
            if len(_state.session_data['events']) > 0:
                print(f"{Colors.YELLOW}  Générer le site_config.json maintenant ? [O/n] : {Colors.RESET}", end="")
                try:
                    choice = input().strip().lower()
                    if choice != 'n':
                        # Passer self.page pour la validation live des sélecteurs
                        live_page = None
                        try:
                            if self._is_page_alive():
                                live_page = self.page
                        except Exception:
                            pass
                        generate_site_config_from_session(json_path, _state.session_data, page=live_page)
                except (EOFError, KeyboardInterrupt):
                    pass

        finally:
            # Sauvegarde urgence si session non sauvegardée (#34)
            if not getattr(_state, '_session_saved', False) and _state.session_data.get('events'):
                try:
                    emergency_path = _state.session_folder / "session_emergency.json" if _state.session_folder else None
                    if emergency_path:
                        with open(emergency_path, 'w', encoding='utf-8') as f:
                            json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
                        print(f"  {Colors.YELLOW}[URGENCE] Session sauvegardée: {emergency_path}{Colors.RESET}")
                except Exception:
                    pass

            # Fermer le navigateur proprement
            self._cleanup_browser()

            # Fermer le fichier de log console
            if _state.console_log_file:
                try:
                    _state.console_log_file.close()
                except (OSError, ValueError, AttributeError):
                    pass  # Fichier déjà fermé ou invalide


# ========== CHOIX DU NAVIGATEUR ==========
def select_browser() -> Optional[str]:
    """
    Affiche le menu de choix du navigateur.
    Retourne 'chromium', 'chromium-fp', 'camoufox', 'nodriver' ou None si annulé.

    Types de navigateurs:
    - 'camoufox': Camoufox/Firefox (avec fingerprint profil, optimisé)
    - 'chromium': Chromium Standard (capture fiable, optimisé)
    - 'chromium-fp': fingerprint-chromium (anti-détection Chromium)
    - 'nodriver': Undetected Chromium (anti-détection avancée Chrome)
    """
    print(f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════╗{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}             {Colors.BOLD}{Colors.YELLOW}CHOIX DU NAVIGATEUR{Colors.RESET}                          {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}╠══════════════════════════════════════════════════════════════╣{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.GREEN}[F]{Colors.RESET} Camoufox/Firefox {Colors.GREEN}(RECOMMANDÉ - cohérence checkout){Colors.RESET}   {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.YELLOW}[C]{Colors.RESET} Chromium Standard (capture fiable, optimisé)          {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.MAGENTA}[P]{Colors.RESET} fingerprint-chromium (anti-détection Chromium)        {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.WHITE}[U]{Colors.RESET} Undetected Chromium (anti-détection avancée Chrome)    {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.RED}[Q]{Colors.RESET} Annuler                                              {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}╚══════════════════════════════════════════════════════════════╝{Colors.RESET}")

    # Vérifier la disponibilité des navigateurs
    chromium_ok = CHROMIUM_STANDARD_PATH.exists()
    chromium_fp_ok = CHROMIUM_FINGERPRINT_PATH.exists()

    if not chromium_ok:
        print(f"\n  {Colors.YELLOW}[!] Chromium Standard non trouvé à:{Colors.RESET}")
        print(f"      {CHROMIUM_STANDARD_PATH}")

    if not chromium_fp_ok:
        print(f"\n  {Colors.YELLOW}[!] fingerprint-chromium non trouvé à:{Colors.RESET}")
        print(f"      {CHROMIUM_FINGERPRINT_PATH}")

    # Si aucun Chromium disponible, utiliser Camoufox
    if not chromium_ok and not chromium_fp_ok:
        print(f"\n  {Colors.YELLOW}[*] Aucun Chromium local, [C] et [P] utiliseront Playwright{Colors.RESET}")

    try:
        choice = input(f"\n{Colors.CYAN}  Votre choix (F/C/P/U/Q, Entrée=Camoufox) : {Colors.RESET}").strip().upper()

        if choice == "Q":
            return None
        elif choice == "F":
            print(f"{Colors.GREEN}[OK] Navigateur: Camoufox (optimisé){Colors.RESET}")
            return "camoufox"
        elif choice == "C":
            print(f"{Colors.GREEN}[OK] Navigateur: Chromium Standard (optimisé){Colors.RESET}")
            return "chromium"
        elif choice == "P":
            if chromium_fp_ok:
                print(f"{Colors.GREEN}[OK] Navigateur: fingerprint-chromium (anti-détection){Colors.RESET}")
                return "chromium-fp"
            else:
                print(f"{Colors.YELLOW}[!] fingerprint-chromium non disponible, utilisation de Camoufox{Colors.RESET}")
                return "camoufox"
        elif choice == "U":
            print(f"{Colors.GREEN}[OK] Navigateur: Undetected Chromium (anti-détection avancée){Colors.RESET}")
            return "nodriver"
        else:
            # Par défaut Camoufox (plan §9.1 – cohérence avec le checkout)
            print(f"{Colors.GREEN}[OK] Navigateur: Camoufox (défaut){Colors.RESET}")
            return "camoufox"
    except (KeyboardInterrupt, EOFError):
        return None


# ========== MENU PRINCIPAL ==========
def select_profile_or_guest() -> Optional[tuple]:
    """
    Affiche le menu principal du recorder avec sélection de profil.
    Retourne (profile_name, device_key) ou ("__GUEST__", None) pour mode invité.
    Retourne ("__LAST__", None) pour relancer la dernière session.
    """
    # Import différé pour éviter l'import circulaire
    from checkout_runner import ProfileManager
    
    # Utiliser ProfileManager pour obtenir la liste formatée
    profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
    
    # Charger la dernière session
    last_session = load_last_recorder_session()

    # Chercher sessions interrompues (#49)
    emergency_sessions = find_emergency_sessions()

    # Afficher le titre
    print(f"\n{Colors.BOLD}{Colors.YELLOW}  SITE RECORDER - SELECTION DU PROFIL{Colors.RESET}\n")

    if profiles:
        # Afficher les profils avec le même format que checkout
        display_profiles(profiles)
    else:
        print(f"  {Colors.YELLOW}Aucun profil disponible{Colors.RESET}")

    # Options supplémentaires
    print(f"\n  {Colors.GREEN}[I]{Colors.RESET} Mode Invité (navigateur vierge)")

    # Option [L] si une dernière session existe
    if last_session:
        last_profile = last_session.get("profile_name") or "Mode Invité"
        last_url = last_session.get("url", "")
        last_url_short = last_url[:50] + "..." if len(last_url) > 50 else last_url
        print(f"  {Colors.CYAN}[L]{Colors.RESET} Relancer: {last_profile} + {last_url_short}")

    # Option [R] si sessions interrompues trouvées (#49)
    if emergency_sessions:
        em = emergency_sessions[0]
        url_short = em["url"][:45] + "..." if len(em["url"]) > 45 else em["url"]
        print(f"  {Colors.YELLOW}[R]{Colors.RESET} Reprendre session: {em['site']} ({em['events']} events) - {url_short}")

    print(f"  {Colors.RED}[Q]{Colors.RESET} Quitter")
    print_separator()

    try:
        choice = input(f"\n{Colors.CYAN}  Choix (numéro, I, L, R ou Q) : {Colors.RESET}").strip().upper()
        
        if choice == "Q" or choice == "0":
            return None
        
        if choice == "I":
            print(f"{Colors.GREEN}[OK] Mode Invité sélectionné{Colors.RESET}")
            return ("__GUEST__", None)
        
        if choice == "L" and last_session:
            print(f"{Colors.GREEN}[OK] Relance de la dernière session{Colors.RESET}")
            return ("__LAST__", None)

        if choice == "R" and emergency_sessions:
            # Si plusieurs sessions, laisser choisir
            if len(emergency_sessions) > 1:
                print(f"\n{Colors.YELLOW}  Sessions interrompues disponibles:{Colors.RESET}")
                for i, em in enumerate(emergency_sessions, 1):
                    url_short = em["url"][:40] + "..." if len(em["url"]) > 40 else em["url"]
                    print(f"  {Colors.CYAN}[{i}]{Colors.RESET} {em['site']} ({em['events']} events) - {url_short}")
                r_choice = input(f"\n{Colors.CYAN}  Numéro (Entrée=1) : {Colors.RESET}").strip()
                r_idx = int(r_choice) - 1 if r_choice else 0
                if 0 <= r_idx < len(emergency_sessions):
                    selected_em = emergency_sessions[r_idx]
                else:
                    selected_em = emergency_sessions[0]
            else:
                selected_em = emergency_sessions[0]
            print(f"{Colors.GREEN}[OK] Reprise session: {selected_em['site']} ({selected_em['events']} events){Colors.RESET}")
            return ("__RESUME__", selected_em["path"])

        if not profiles:
            print(f"{Colors.RED}[!] Aucun profil disponible, utilisez [I] pour Mode Invité{Colors.RESET}")
            return None

        # Validation du choix avant conversion (#124)
        if not choice.strip().isdigit():
            print(f"{Colors.RED}[!] Choix invalide: '{choice}'. Entrez un numéro.{Colors.RESET}")
            return None
        idx = int(choice) - 1
        if 0 <= idx < len(profiles):
            selected = profiles[idx]
            profile_name = selected["name"]
            
            # Si c'est un profil unifié avec device_key déjà défini
            if selected.get("is_unified") and selected.get("device_key"):
                print(f"{Colors.GREEN}[OK] Profil sélectionné: {profile_name} ({selected['device_key']}){Colors.RESET}")
                return profile_name, selected["device_key"]
            
            # Vérifier si c'est un profil unifié (a des devices)
            metadata_path = PROFILES_DIR / profile_name / "metadata.json"
            with open(metadata_path, 'r', encoding='utf-8') as f:
                metadata = json.load(f)
            
            # Un profil unifié a "devices" avec desktop/mobile
            if "devices" in metadata and isinstance(metadata["devices"], dict):
                devices = list(metadata["devices"].keys())
                if len(devices) > 1:
                    print(f"\n{Colors.CYAN}╔═══════════════════════════════════════╗{Colors.RESET}")
                    print(f"{Colors.CYAN}║{Colors.RESET}       {Colors.YELLOW}CHOIX DE L'APPAREIL{Colors.RESET}             {Colors.CYAN}║{Colors.RESET}")
                    print(f"{Colors.CYAN}╠═══════════════════════════════════════╣{Colors.RESET}")
                    for i, dev in enumerate(devices, 1):
                        # Afficher des noms plus lisibles
                        display_name = "Bureau (Desktop)" if dev == "desktop" else "Mobile" if dev == "mobile" else dev
                        print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.WHITE}[{i}]{Colors.RESET} {display_name:<30} {Colors.CYAN}║{Colors.RESET}")
                    print(f"{Colors.CYAN}╚═══════════════════════════════════════╝{Colors.RESET}")
                    
                    dev_choice = input(f"\n{Colors.YELLOW}  Numéro de l'appareil : {Colors.RESET}").strip()
                    dev_idx = int(dev_choice) - 1
                    if 0 <= dev_idx < len(devices):
                        print(f"{Colors.GREEN}[OK] Profil sélectionné: {profile_name} ({devices[dev_idx]}){Colors.RESET}")
                        return profile_name, devices[dev_idx]
                    else:
                        print(f"{Colors.RED}[!] Choix invalide{Colors.RESET}")
                        return None
                elif len(devices) == 1:
                    # Un seul appareil, l'utiliser directement
                    print(f"{Colors.GREEN}[OK] Profil sélectionné: {profile_name}{Colors.RESET}")
                    return profile_name, devices[0]
            
            print(f"{Colors.GREEN}[OK] Profil sélectionné: {profile_name}{Colors.RESET}")
            return profile_name, None
    except (ValueError, IndexError):
        pass
    
    print(f"{Colors.RED}[!] Choix invalide{Colors.RESET}")
    return None


def load_urls_from_file() -> List[str]:
    """Charge les URLs depuis urls.txt (ignore les commentaires et lignes vides)."""
    urls = []
    if URLS_FILE.exists():
        try:
            with open(URLS_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#'):
                        # Gérer les URLs multiples séparées par virgule
                        for url in line.split(','):
                            url = url.strip()
                            if url.startswith('http'):
                                urls.append(url)
        except (OSError, ValueError):  # Erreur lecture fichier
            pass
    return urls


def get_start_url() -> str:
    """Obtient l'URL de départ avec menu de sélection."""
    # Charger les URLs depuis urls.txt
    urls = load_urls_from_file()
    
    # Aussi vérifier lien.txt
    lien_url = get_url_from_lien_txt()
    if lien_url and lien_url not in urls:
        urls.insert(0, lien_url)
    
    if urls:
        print(f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════════════════════╗{Colors.RESET}")
        print(f"{Colors.CYAN}║{Colors.RESET}                    {Colors.YELLOW}SELECTION DE L'URL DE DEPART{Colors.RESET}                           {Colors.CYAN}║{Colors.RESET}")
        print(f"{Colors.CYAN}╠══════════════════════════════════════════════════════════════════════════════╣{Colors.RESET}")
        
        for i, url in enumerate(urls, 1):
            # Tronquer l'URL si trop longue
            display_url = url if len(url) <= 70 else url[:67] + "..."
            print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.WHITE}[{i}]{Colors.RESET} {display_url:<72} {Colors.CYAN}║{Colors.RESET}")
        
        print(f"{Colors.CYAN}╠══════════════════════════════════════════════════════════════════════════════╣{Colors.RESET}")
        print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.WHITE}[M]{Colors.RESET} Saisie manuelle                                                        {Colors.CYAN}║{Colors.RESET}")
        print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.WHITE}[0]{Colors.RESET} Page blanche (about:blank)                                             {Colors.CYAN}║{Colors.RESET}")
        print(f"{Colors.CYAN}╚══════════════════════════════════════════════════════════════════════════════╝{Colors.RESET}")
        
        choice = input(f"\n{Colors.YELLOW}  Votre choix : {Colors.RESET}").strip().upper()
        
        if choice == '0' or choice == '':
            return ""
        elif choice == 'M':
            print(f"\n{Colors.YELLOW}Entrez l'URL de départ :{Colors.RESET}")
            return input(f"{Colors.WHITE}URL : {Colors.RESET}").strip()
        else:
            try:
                idx = int(choice) - 1
                if 0 <= idx < len(urls):
                    print(f"{Colors.GREEN}[OK] URL sélectionnée: {urls[idx][:60]}...{Colors.RESET}")
                    return urls[idx]
            except (ValueError, IndexError):
                pass
            print(f"{Colors.RED}[!] Choix invalide, page blanche utilisée{Colors.RESET}")
            return ""
    
    # Aucune URL disponible, demander manuellement
    print(f"\n{Colors.YELLOW}Entrez l'URL de départ (ou vide pour page blanche) :{Colors.RESET}")
    url = input(f"{Colors.WHITE}URL : {Colors.RESET}").strip()
    return url


def main():
    """Point d'entrée principal."""
    import argparse

    parser = argparse.ArgumentParser(description="Site Recorder - Capture d'actions manuelles")
    parser.add_argument("--profile", type=str, default=None, help="Nom du profil à utiliser")
    parser.add_argument("--url", type=str, default=None, help="URL de départ")
    parser.add_argument("--browser", type=str, default=None,
                        choices=["camoufox", "chromium", "chromium-fp", "nodriver"],
                        help="Type de navigateur")
    parser.add_argument("--device-key", type=str, default=None, help="Clé device du profil")
    parser.add_argument("--auto-explore", action="store_true", default=False,
                        help="Utilise Browser Use pour générer un draft de config automatiquement")
    args = parser.parse_args()

    # Auto-explore via Browser Use (optionnel)
    if getattr(args, "auto_explore", False):
        result = _try_browser_use("browser_use_explore_site", args.url or "")
        if result and not result.get("error"):
            print(f"  [Browser Use] Draft généré : {len(result.get('steps', []))} steps")
            print("  [Browser Use] Ouvre le recorder en mode correction...")
        elif result and result.get("error"):
            print(f"  [Browser Use] Non disponible : {result['error']}")
            print("  [Browser Use] Démarrage en mode enregistrement manuel...")

    # Mode non-interactif : arguments CLI fournis (lancé depuis le dashboard)
    if args.url and args.browser:
        resize_console(100, 35)
        # Positionner la console en haut à gauche et calculer l'espace restant
        _console_right_edge = 0
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes
                hwnd = ctypes.windll.kernel32.GetConsoleWindow()
                if hwnd:
                    # Placer la console en haut à gauche
                    ctypes.windll.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0004)
                    # Lire la largeur réelle de la console
                    rect = wintypes.RECT()
                    ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    _console_right_edge = rect.right
            except Exception:
                pass
        # Stocker pour que position_browser sache où placer le navigateur
        _state._console_right_edge = _console_right_edge

        print_header("SITE RECORDER")
        try:
            profile_name = args.profile if args.profile else None
            device_key = args.device_key if args.device_key else None
            browser_type = args.browser
            start_url = args.url

            print(f"{Colors.CYAN}[CLI] Profil: {profile_name or 'Mode Invité'}{Colors.RESET}")
            print(f"{Colors.CYAN}[CLI] Navigateur: {browser_type}{Colors.RESET}")
            print(f"{Colors.CYAN}[CLI] URL: {start_url}{Colors.RESET}\n")

            save_last_recorder_session(profile_name, device_key, start_url, browser_type)
            recorder = SiteRecorder(profile_name, device_key, browser_type)
            recorder.run(start_url)
        except Exception as e:
            print(f"\n{Colors.RED}[ERREUR] {type(e).__name__}: {e}{Colors.RESET}")
            import traceback
            traceback.print_exc()

        input(f"\n{Colors.YELLOW}Appuyez sur Entrée pour fermer...{Colors.RESET}")
        return

    # Mode interactif
    resize_console(100, 35)
    # Positionner la console en haut à gauche et calculer l'espace restant (#63)
    _console_right_edge = 0
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            hwnd = ctypes.windll.kernel32.GetConsoleWindow()
            if hwnd:
                ctypes.windll.user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0004)
                rect = wintypes.RECT()
                ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
                _console_right_edge = rect.right
        except Exception:
            pass
    _state._console_right_edge = _console_right_edge
    print_header("SITE RECORDER")

    while True:
        # Afficher directement le menu de sélection profil/invité
        result = select_profile_or_guest()
        
        if not result:
            print(f"{Colors.CYAN}[*] Au revoir !{Colors.RESET}")
            break
        
        profile_name, device_key = result
        resume_path = None

        # Mode reprise session interrompue (#49)
        if profile_name == "__RESUME__":
            resume_path = device_key  # device_key contient le chemin
            device_key = None
            profile_name = None
            # Choisir le navigateur pour la reprise
            browser_type = select_browser()
            if not browser_type:
                continue
            start_url = ""  # Sera déduit de la session
        # Mode relancer dernière session
        elif profile_name == "__LAST__":
            last_session = load_last_recorder_session()
            if last_session:
                profile_name = last_session.get("profile_name")
                device_key = last_session.get("device_key")
                start_url = last_session.get("url", "")
                browser_type = last_session.get("browser_type", "camoufox")
                print(f"{Colors.GREEN}[OK] Profil: {profile_name or 'Mode Invité'}{Colors.RESET}")
                print(f"{Colors.GREEN}[OK] Navigateur: {browser_type}{Colors.RESET}")
                print(f"{Colors.GREEN}[OK] URL: {start_url[:60]}...{Colors.RESET}")
            else:
                print(f"{Colors.RED}[!] Aucune session précédente trouvée{Colors.RESET}")
                continue
        else:
            # Mode invité = pas de profil
            if profile_name == "__GUEST__":
                profile_name = None
                device_key = None

            # Choisir le navigateur
            browser_type = select_browser()
            if not browser_type:
                continue

            # Obtenir l'URL
            start_url = get_start_url()

        # Sauvegarder cette combinaison pour [L]
        if not resume_path:
            save_last_recorder_session(profile_name, device_key, start_url, browser_type)

        # Lancer le recorder avec le navigateur choisi
        recorder = SiteRecorder(profile_name, device_key, browser_type)
        recorder.run(start_url, resume_path=resume_path)
        
        # Demander si on veut recommencer
        again = input(f"\n{Colors.YELLOW}Nouvelle session ? (o/N) : {Colors.RESET}").strip().lower()
        if again != 'o':
            break
    
    print(f"\n{Colors.CYAN}[*] Fin du recorder.{Colors.RESET}\n")


if __name__ == "__main__":
    main()
