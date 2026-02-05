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
- F4 : Marquer un point important (ajoute une note)
- ESC ou Ctrl+Q : Terminer et sauvegarder
"""

import sys
import os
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

from core import Colors, PROFILES_DIR, BASE_DIR, DATA_DIR, print_header, print_separator, resize_console, display_profiles

# ========== CONFIGURATION ==========
RECORDINGS_DIR = BASE_DIR / "recordings"
LIEN_FILE = BASE_DIR / "lien.txt"
URLS_FILE = DATA_DIR / "urls.txt"

# Chemins vers les navigateurs Chromium
CHROMIUM_STANDARD_PATH = BASE_DIR / "Navigateur" / "Chromium" / "chrome.exe"  # Chromium standard (capture fiable)
CHROMIUM_FINGERPRINT_PATH = BASE_DIR / "Navigateur" / "fingerprint-chromium_142.0.7444.175-1.1_windows_x64" / "chrome.exe"  # fingerprint-chromium (anti-détection)

# Alias pour compatibilité (utilisé par l'ancien code)
CHROMIUM_PATH = CHROMIUM_FINGERPRINT_PATH

# ========== I18N ==========
def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:
        return default


# ========== VARIABLES GLOBALES ==========
_stop_flag = False
_note_flag = False
_phase_marker_flag = False  # F1 = Marquer une nouvelle phase
_phase_marker_count = 0     # Compteur de phases marquées
_session_data = {
    "site": "",
    "start_url": "",
    "session_date": "",
    "duration_seconds": 0,
    "profile_used": None,
    "profile_mode": "guest",
    "events": [],
    "notes": [],
    "phase_markers": []     # Marqueurs de phase (F1)
}
_event_counter = 0
_session_folder = None
_console_log_file = None  # Fichier de log pour la console


# ========== GÉNÉRATION DIRECTE SITE CONFIG ==========
def generate_site_config_from_session(session_path: Path, session_data: dict):
    """
    Génère directement le site_config.json depuis la session enregistrée.
    Combine session_to_auto + auto_to_site_config en une seule étape.
    """
    try:
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    try:
        # Import des modules nécessaires
        from auto_to_site_config import (
            load_reference_configs,
            get_default_values,
            detect_phases,
            interactive_phase_editor,
            generate_site_config,
            save_site_config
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
        
    except ImportError as e:
        print(f"  {Colors.RED}[!] {_msg('rec_module_not_found', 'Module auto_to_site_config non trouvé: {err}').format(err=e)}{Colors.RESET}")
        print("  " + Colors.YELLOW + "    " + _msg("rec_use_option_9", "Utilisez l'option 9 du menu pour générer manuellement.") + Colors.RESET)
    except Exception as e:
        print(f"  {Colors.RED}[!] {_msg('rec_error', 'Erreur lors de la génération: {err}').format(err=e)}{Colors.RESET}")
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
        except Exception:
            pass
    return None


def get_site_name(url: str) -> str:
    """Extrait le nom du site depuis l'URL."""
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.replace("www.", "")
        return domain.split('.')[0] if domain else "unknown"
    except Exception:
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
    except Exception:
        pass


def load_last_recorder_session() -> Optional[dict]:
    """Charge la dernière combinaison profil + URL utilisée."""
    try:
        if LAST_RECORDER_FILE.exists():
            with open(LAST_RECORDER_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
    except Exception:
        pass
    return None


# ========== JAVASCRIPT LISTENERS ==========
# Import depuis module partagé (utilisé par hybrid_checkout.py également)
from recorder_script import CLICK_LISTENER_SCRIPT, CLICK_LISTENER_INIT_SCRIPT



# ========== KEYBOARD LISTENER ==========
def keyboard_listener_thread():
    """Thread pour écouter les touches F1, F4, ESC."""
    global _stop_flag, _note_flag, _phase_marker_flag, _phase_marker_count
    
    if sys.platform != "win32":
        return
    
    import ctypes
    user32 = ctypes.windll.user32
    
    VK_F1 = 0x70      # F1 = Marqueur de phase
    VK_F4 = 0x73      # F4 = Note
    VK_ESCAPE = 0x1B
    VK_Q = 0x51
    VK_CONTROL = 0x11
    
    last_f1 = False
    last_f4 = False
    last_esc = False
    
    while not _stop_flag:
        try:
            f1_down = (user32.GetAsyncKeyState(VK_F1) & 0x8000) != 0
            f4_down = (user32.GetAsyncKeyState(VK_F4) & 0x8000) != 0
            esc_down = (user32.GetAsyncKeyState(VK_ESCAPE) & 0x8000) != 0
            ctrl_down = (user32.GetAsyncKeyState(VK_CONTROL) & 0x8000) != 0
            q_down = (user32.GetAsyncKeyState(VK_Q) & 0x8000) != 0
            
            # F1 = Marqueur de PHASE
            if f1_down and not last_f1:
                _phase_marker_flag = True
                _phase_marker_count += 1
                print(f"\n  {Colors.MAGENTA}[F1] ═══ MARQUEUR PHASE #{_phase_marker_count} ═══{Colors.RESET}")
            
            # F4 = Ajouter une note
            if f4_down and not last_f4:
                _note_flag = True
                print(f"\n  {Colors.YELLOW}[F4] Note marquée{Colors.RESET}")
            
            # ESC ou Ctrl+Q = Arrêter
            if (esc_down and not last_esc) or (ctrl_down and q_down):
                _stop_flag = True
                print(f"\n  {Colors.RED}[STOP] Arrêt demandé{Colors.RESET}")
            
            last_f1 = f1_down
            last_f4 = f4_down
            last_esc = esc_down
            
        except Exception:
            pass
        
        time.sleep(0.1)


# ========== POSITIONNEMENT FENETRE ==========
def position_browser_window_top_right(width: int = 800, height: int = 900):
    """Positionne la fenêtre du navigateur Firefox/Camoufox en haut à droite de l'écran."""
    if sys.platform != "win32":
        return
    
    import ctypes
    from ctypes import wintypes
    
    user32 = ctypes.windll.user32
    
    # Obtenir la taille de l'écran
    screen_width = user32.GetSystemMetrics(0)  # SM_CXSCREEN
    screen_height = user32.GetSystemMetrics(1)  # SM_CYSCREEN
    
    # Position en haut à droite
    x = screen_width - width - 10  # 10px de marge
    y = 10  # 10px du haut
    
    # Fonctions Windows
    EnumWindows = user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    GetClassName = user32.GetClassNameW
    GetWindowText = user32.GetWindowTextW
    GetWindowTextLength = user32.GetWindowTextLengthW
    SetWindowPos = user32.SetWindowPos
    IsWindowVisible = user32.IsWindowVisible
    
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    
    found_hwnd = [None]
    
    def enum_callback(hwnd, lparam):
        # Vérifier si la fenêtre est visible
        if not IsWindowVisible(hwnd):
            return True
        
        # Obtenir la classe de la fenêtre
        class_name = ctypes.create_unicode_buffer(256)
        GetClassName(hwnd, class_name, 256)
        class_str = class_name.value
        
        # Firefox/Camoufox utilise la classe "MozillaWindowClass"
        if class_str == "MozillaWindowClass":
            found_hwnd[0] = hwnd
            return False  # Arrêter l'énumération
        
        return True
    
    EnumWindows(EnumWindowsProc(enum_callback), 0)
    
    if found_hwnd[0]:
        SetWindowPos(found_hwnd[0], None, x, y, width, height, SWP_NOZORDER | SWP_NOACTIVATE)


def position_browser_window_chromium(width: int = 800, height: int = 900):
    """Positionne la fenêtre du navigateur Chromium en haut à droite de l'écran."""
    if sys.platform != "win32":
        return
    
    import ctypes
    from ctypes import wintypes
    
    user32 = ctypes.windll.user32
    
    # Obtenir la taille de l'écran
    screen_width = user32.GetSystemMetrics(0)
    screen_height = user32.GetSystemMetrics(1)
    
    # Position en haut à droite
    x = screen_width - width - 10
    y = 10
    
    EnumWindows = user32.EnumWindows
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    GetClassName = user32.GetClassNameW
    SetWindowPos = user32.SetWindowPos
    IsWindowVisible = user32.IsWindowVisible
    
    SWP_NOZORDER = 0x0004
    SWP_NOACTIVATE = 0x0010
    
    found_hwnd = [None]
    
    def enum_callback(hwnd, lparam):
        if not IsWindowVisible(hwnd):
            return True
        
        class_name = ctypes.create_unicode_buffer(256)
        GetClassName(hwnd, class_name, 256)
        class_str = class_name.value
        
        # Chromium utilise la classe "Chrome_WidgetWin_1"
        if class_str == "Chrome_WidgetWin_1":
            found_hwnd[0] = hwnd
            return False
        
        return True
    
    EnumWindows(EnumWindowsProc(enum_callback), 0)
    
    if found_hwnd[0]:
        SetWindowPos(found_hwnd[0], None, x, y, width, height, SWP_NOZORDER | SWP_NOACTIVATE)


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
        except Exception as e:
            print(f"{Colors.RED}[!] Erreur chargement profil: {e}{Colors.RESET}")
            return None, {}
    
    def build_camoufox_config(self, ident: Dict, fingerprint: Dict) -> Dict:
        """Construit la configuration Camoufox."""
        if not fingerprint:
            return {}
        
        screen_config = fingerprint.get("screen", {})
        window_config = fingerprint.get("window", {})
        country = ident.get("country", "FR") if ident else "FR"
        
        config = {
            "navigator.userAgent": fingerprint.get("userAgent"),
            "navigator.platform": fingerprint.get("platform"),
            "navigator.hardwareConcurrency": fingerprint.get("hardwareConcurrency"),
            "navigator.maxTouchPoints": fingerprint.get("maxTouchPoints", 0),
            "screen.width": screen_config.get("width", 1920),
            "screen.height": screen_config.get("height", 1080),
            "window.outerWidth": window_config.get("outerWidth", 1920),
            "window.outerHeight": window_config.get("outerHeight", 1080),
            "window.innerWidth": window_config.get("innerWidth", 1900),
            "window.innerHeight": window_config.get("innerHeight", 980),
            "locale:language": ident.get("locale", "fr-FR").split('-')[0] if ident else "fr",
            "locale:region": country,
        }
        return {k: v for k, v in config.items() if v is not None}
    
    def handle_recorder_event(self, event_json: str):
        """Callback appelé directement par JavaScript via expose_function (M7)."""
        global _event_counter, _session_data
        
        try:
            event_data = json.loads(event_json)
            event_data['_capture_method'] = 'M7-expose_function'
            self._process_event(event_data)
        except Exception as e:
            print(f"{Colors.RED}[!] Erreur traitement événement: {e}{Colors.RESET}")
    
    # ========== MÉTHODES CDP POUR CHROME (M1, M2, M5) ==========
    
    def _setup_cdp_for_chrome(self):
        """Configure toutes les méthodes CDP pour Chrome."""
        if self.browser_type != "chromium" or not self.page:
            return
        
        try:
            # Créer la session CDP
            self._cdp_session = self.page.context.new_cdp_session(self.page)
            print(f"{Colors.GREEN}[M1] Session CDP créée{Colors.RESET}")
            
            # M1: Page.addScriptToEvaluateOnNewDocument - injection bas niveau
            try:
                self._cdp_session.send("Page.enable")
                self._cdp_session.send("Page.addScriptToEvaluateOnNewDocument", {
                    "source": CLICK_LISTENER_INIT_SCRIPT
                })
                print(f"{Colors.GREEN}[M1] CDP Page.addScriptToEvaluateOnNewDocument configuré{Colors.RESET}")
            except Exception as e:
                print(f"{Colors.YELLOW}[M1] Erreur CDP addScript: {e}{Colors.RESET}")
            
            # M2: Runtime.addBinding - binding persistant
            try:
                self._cdp_session.send("Runtime.enable")
                self._cdp_session.send("Runtime.addBinding", {"name": "_recorderBindingCDP"})
                self._cdp_session.on("Runtime.bindingCalled", self._on_cdp_binding_called)
                print(f"{Colors.GREEN}[M2] CDP Runtime.addBinding configuré{Colors.RESET}")
            except Exception as e:
                print(f"{Colors.YELLOW}[M2] Erreur CDP addBinding: {e}{Colors.RESET}")
            
            # M5: Écouter les appels console via CDP
            try:
                self._cdp_session.on("Runtime.consoleAPICalled", self._on_cdp_console)
                print(f"{Colors.GREEN}[M5] CDP Runtime.consoleAPICalled configuré{Colors.RESET}")
            except Exception as e:
                print(f"{Colors.YELLOW}[M5] Erreur CDP consoleAPI: {e}{Colors.RESET}")
            
        except Exception as e:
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
        except Exception as e:
            print(f"{Colors.YELLOW}[M2] Erreur binding CDP: {e}{Colors.RESET}")
    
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
                            
                            # Vérifier doublon (même timestamp + type)
                            for existing in _session_data.get('events', []):
                                if (existing.get('timestamp') == event_data.get('timestamp') and 
                                    existing.get('type') == event_data.get('type')):
                                    return  # Déjà traité
                            
                            self._process_event(event_data)
                        except json.JSONDecodeError:
                            pass
        except Exception as e:
            pass  # Silencieux pour ne pas spammer
    
    def _process_event(self, event_data: dict):
        """Traite un événement capturé."""
        global _event_counter, _session_data
        
        event_type = event_data.get('type', '')
        
        # Événement spécial: confirmation d'installation (pas de sauvegarde)
        if event_type == 'recorder_installed':
            self._display_event(event_data)
            return
        
        _event_counter += 1
        event_data["id"] = _event_counter
        
        _session_data["events"].append(event_data)
        
        # Affichage en temps réel
        self._display_event(event_data)
    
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
    
    def on_console_message(self, msg):
        """Gère les messages console du navigateur - M6 méthode PRINCIPALE pour Chrome."""
        global _console_log_file
        try:
            text = msg.text
            
            # Écrire tous les messages console dans le fichier log
            if _console_log_file and text:
                try:
                    timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3]
                    log_type = msg.type if hasattr(msg, 'type') else 'log'
                    _console_log_file.write(f"[{timestamp}] [{log_type.upper()}] {text}\n")
                    _console_log_file.flush()
                except:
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
                
                # Pour les événements normaux (pas recorder_installed), vérifier les doublons
                event_type = event_data.get('type', '')
                if event_type != 'recorder_installed':
                    # Vérifier si déjà traité (même timestamp ET même type)
                    for existing in _session_data.get('events', []):
                        if (existing.get('timestamp') == event_data.get('timestamp') and 
                            existing.get('type') == event_type):
                            return  # Déjà traité
                
                # Traiter l'événement
                self._process_event(event_data)
                
            elif text.startswith('[RECORDER]'):
                # Messages de debug du recorder
                print(f"  {Colors.CYAN}[JS]{Colors.RESET} {text}")
                
        except Exception as e:
            # Log l'erreur pour debug
            pass
    
    def on_navigation(self, frame):
        """Gère les changements de page."""
        global _event_counter, _session_data
        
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
            _event_counter += 1
            
            # Attendre que la page charge - plus long pour checkout
            try:
                if self.page and not self.page.is_closed():
                    self.page.wait_for_load_state("domcontentloaded", timeout=5000)
                    # Attendre un peu plus pour les SPA (Shopify checkout charge du JS)
                    if is_checkout:
                        time.sleep(2.0)  # Les checkouts Shopify ont besoin de plus de temps
                    else:
                        time.sleep(0.5)
            except:
                time.sleep(1.0)
            
            event_data = {
                "id": _event_counter,
                "type": "navigation",
                "timestamp": int(time.time() * 1000),
                "url": new_url,
                "is_external_payment": is_external,
                "is_checkout": is_checkout
            }
            _session_data["events"].append(event_data)
            
            # ===== AFFICHAGE EN TEMPS RÉEL =====
            timestamp = datetime.datetime.now().strftime('%H:%M:%S')
            print(f"\n  {Colors.CYAN}{'─'*70}{Colors.RESET}")
            nav_type = f"{Colors.RED}NAVIGATION EXTERNE{Colors.RESET}" if is_external else f"{Colors.BLUE}NAVIGATION{Colors.RESET}"
            if is_checkout:
                nav_type += f" {Colors.YELLOW}(CHECKOUT){Colors.RESET}"
            print(f"  {Colors.WHITE}[{_event_counter:03d}]{Colors.RESET} {Colors.YELLOW}{timestamp}{Colors.RESET} │ {nav_type}")
            print(f"       {Colors.WHITE}URL:{Colors.RESET} {new_url[:65]}")
            if len(new_url) > 65:
                print(f"            {new_url[65:130]}")
            
            # M4: TRIPLE INJECTION après navigation (avec délais différents)
            # Ceci maximise les chances que les listeners soient installés
            if not is_external:
                try:
                    if self.page and not self.page.is_closed():
                        # M4-1: Injection immédiate
                        self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        print(f"       {Colors.CYAN}[M4-1] Injection immédiate{Colors.RESET}")
                        
                        # M4-2: Injection après 500ms (pour le DOM initial)
                        time.sleep(0.5)
                        self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        print(f"       {Colors.CYAN}[M4-2] Injection +500ms{Colors.RESET}")
                        
                        # M4-3: Injection après 1.5s supplémentaire (pour SPA/checkout)
                        if is_checkout:
                            time.sleep(1.0)
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                            print(f"       {Colors.CYAN}[M4-3] Injection +1.5s (checkout SPA){Colors.RESET}")
                except Exception as e:
                    print(f"       {Colors.YELLOW}[M4] Erreur injection: {e}{Colors.RESET}")
        except:
            # Erreur dans le callback - on ignore pour ne pas bloquer
            pass
    
    def _launch_chromium_standard(self, fingerprint: dict, ident: dict, is_mobile: bool):
        """Lance Chromium standard avec Playwright - capture fiable des événements."""
        from playwright.sync_api import sync_playwright
        
        self._playwright = sync_playwright().start()
        
        # Lancer le navigateur Chromium
        # Si CHROMIUM_STANDARD_PATH existe, l'utiliser, sinon utiliser le Chromium de Playwright
        launch_args = {
            "headless": False,
            "args": ["--start-maximized"]
        }
        
        if CHROMIUM_STANDARD_PATH.exists():
            launch_args["executable_path"] = str(CHROMIUM_STANDARD_PATH)
            print(f"{Colors.CYAN}[*] Utilisation du Chromium custom: {CHROMIUM_STANDARD_PATH}{Colors.RESET}")
        else:
            print(f"{Colors.CYAN}[*] Utilisation du Chromium intégré de Playwright{Colors.RESET}")
        
        self.browser = self._playwright.chromium.launch(**launch_args)
        
        # ===== CRÉER LE CONTEXTE =====
        context_options = {}
        
        # Viewport - utiliser les dimensions mobile/desktop selon le profil
        if fingerprint:
            window = fingerprint.get("window", {})
            viewport_w = window.get("innerWidth", 1900 if not is_mobile else 412)
            viewport_h = window.get("innerHeight", 980 if not is_mobile else 867)
            context_options["viewport"] = {"width": viewport_w, "height": viewport_h}
        else:
            if is_mobile:
                context_options["viewport"] = {"width": 412, "height": 867}
            else:
                context_options["viewport"] = {"width": 1900, "height": 980}
        
        # NOTE: Pour le Site Recorder, on NE MET PAS is_mobile=True ni has_touch=True
        # car cela empêche la capture des clics souris physiques.
        # Le viewport mobile suffit pour simuler l'affichage mobile.
        # Les options is_mobile/has_touch sont pour la REPLAY, pas l'enregistrement.
        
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
                except Exception as e:
                    print(f"{Colors.YELLOW}[!] Impossible de charger les cookies: {e}{Colors.RESET}")
        
        # Positionner la fenêtre
        time.sleep(0.5)
        vp = context_options.get("viewport", {"width": 1200, "height": 900})
        position_browser_window_chromium(width=vp["width"] + 50, height=min(vp["height"] + 100, 1000))
        
        # Afficher les infos
        print(f"{Colors.GREEN}[OK] Chromium Standard lancé{Colors.RESET}")
        if fingerprint:
            print(f"     Touch: {'Oui' if context_options.get('has_touch') else 'Non'}")
            print(f"     Viewport: {vp['width']}x{vp['height']}")
        
        return True
    
    def _launch_chromium_fingerprint(self, fingerprint: dict, ident: dict, is_mobile: bool):
        """Lance fingerprint-chromium avec Playwright en utilisant les infos du profil."""
        from playwright.sync_api import sync_playwright
        
        self._playwright = sync_playwright().start()
        
        # Générer un seed aléatoire pour le fingerprint de base
        fingerprint_seed = random.randint(1000, 999999)
        
        # ===== CONSTRUIRE LES ARGUMENTS DE FINGERPRINT-CHROMIUM =====
        chrome_args = [
            f"--fingerprint={fingerprint_seed}",
            "--start-maximized",
        ]
        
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
            
            # Timezone
            timezone = ident.get("timezone", "Europe/Paris")
            chrome_args.append(f"--timezone={timezone}")
        else:
            chrome_args.extend([
                "--lang=fr-FR",
                "--accept-lang=fr-FR,fr",
                "--timezone=Europe/Paris",
            ])
        
        # Lancer le navigateur fingerprint-chromium
        self.browser = self._playwright.chromium.launch(
            headless=False,
            executable_path=str(CHROMIUM_FINGERPRINT_PATH),
            args=chrome_args
        )
        
        # ===== CRÉER LE CONTEXTE AVEC LES BONNES OPTIONS =====
        context_options = {}
        
        # Viewport depuis le fingerprint
        if fingerprint:
            window = fingerprint.get("window", {})
            viewport_w = window.get("innerWidth", 1900 if not is_mobile else 412)
            viewport_h = window.get("innerHeight", 980 if not is_mobile else 867)
            context_options["viewport"] = {"width": viewport_w, "height": viewport_h}
            
            # Touch support
            max_touch = fingerprint.get("maxTouchPoints", 0)
            if max_touch > 0 or is_mobile:
                context_options["has_touch"] = True
                context_options["is_mobile"] = True
            
            # User-Agent personnalisé
            user_agent = fingerprint.get("userAgent")
            if user_agent:
                context_options["user_agent"] = user_agent
        else:
            context_options["viewport"] = {"width": 1900, "height": 980}
        
        # Locale
        if ident:
            context_options["locale"] = ident.get("locale", "fr-FR")
            context_options["timezone_id"] = ident.get("timezone", "Europe/Paris")
        
        self.context = self.browser.new_context(**context_options)
        
        # ===== INJECTER LE SCRIPT D'ÉCOUTE AVANT LA CRÉATION DE LA PAGE =====
        # Note: fingerprint-chromium peut bloquer cette injection
        try:
            self.context.add_init_script(CLICK_LISTENER_INIT_SCRIPT)
            print(f"{Colors.CYAN}[*] Script d'écoute injecté dans le contexte (avant page){Colors.RESET}")
        except Exception as e:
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
                except Exception as e:
                    print(f"{Colors.YELLOW}[!] Impossible de charger les cookies: {e}{Colors.RESET}")
        
        # Positionner la fenêtre
        time.sleep(0.5)
        vp = context_options.get("viewport", {"width": 1200, "height": 900})
        position_browser_window_chromium(width=vp["width"] + 50, height=min(vp["height"] + 100, 1000))
        
        # Afficher les infos
        print(f"{Colors.GREEN}[OK] fingerprint-chromium lancé{Colors.RESET}")
        print(f"     Seed: {fingerprint_seed}")
        if fingerprint:
            print(f"     Platform: {fingerprint.get('platform', 'N/A')}")
            print(f"     Touch: {'Oui' if context_options.get('has_touch') else 'Non'}")
            print(f"     Viewport: {vp['width']}x{vp['height']}")
        
        return True
    
    def _launch_camoufox(self, fingerprint: dict, camoufox_config: dict, is_mobile: bool):
        """Lance Camoufox (plan §9.1 : humanize=True pour enregistrement réaliste)."""
        from camoufox.sync_api import Camoufox
        
        camoufox_kw = {
            "headless": False,
            "humanize": True,  # plan §9.1 – mouvement souris similaire au checkout réel
            "config": camoufox_config if camoufox_config else None,
            "i_know_what_im_doing": True,
        }
        
        if is_mobile:
            camoufox_kw["os"] = "linux"
        
        self._camoufox = Camoufox(**{k: v for k, v in camoufox_kw.items() if v is not None})
        self.browser = self._camoufox.__enter__()
        
        if is_mobile:
            inner_w = fingerprint.get("window", {}).get("innerWidth", 400)
            inner_h = fingerprint.get("window", {}).get("innerHeight", 800)
            self.context = self.browser.new_context(viewport={"width": inner_w, "height": inner_h}, has_touch=True)
            self.page = self.context.new_page()
            time.sleep(0.5)
            position_browser_window_top_right(width=inner_w + 50, height=inner_h + 100)
        else:
            self.page = self.browser.new_page()
            if fingerprint:
                inner_w = fingerprint.get("window", {}).get("innerWidth", 1900)
                inner_h = fingerprint.get("window", {}).get("innerHeight", 980)
                self.page.set_viewport_size({"width": inner_w, "height": inner_h})
            else:
                inner_w = 1200
                inner_h = 900
            time.sleep(0.5)
            position_browser_window_top_right(width=inner_w + 50, height=min(inner_h + 100, 1000))
        
        print(f"{Colors.GREEN}[OK] Camoufox lancé{Colors.RESET}")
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
                except:
                    pass
            
            # Merger les cookies (nouveaux remplacent les anciens pour le même domaine/nom)
            cookies_dict = {}
            for c in existing_cookies:
                key = f"{c.get('domain', '')}|{c.get('name', '')}"
                cookies_dict[key] = c
            
            for c in cookies:
                key = f"{c.get('domain', '')}|{c.get('name', '')}"
                cookies_dict[key] = c
            
            merged_cookies = list(cookies_dict.values())
            
            # Sauvegarder
            storage_state = {"cookies": merged_cookies}
            with open(cookies_path, 'w', encoding='utf-8') as f:
                json.dump(storage_state, f, indent=2, ensure_ascii=False)
            
            print(f"{Colors.GREEN}[OK] Cookies sauvegardés ({len(merged_cookies)} cookies){Colors.RESET}")
            print(f"     Fichier: {cookies_path.name}")
            
        except Exception as e:
            print(f"{Colors.RED}[!] Erreur sauvegarde cookies: {e}{Colors.RESET}")
    
    def _cleanup_browser(self):
        """Ferme proprement le navigateur."""
        try:
            if self.browser_type in ("chromium", "chromium-fp"):
                if self.context:
                    self.context.close()
                if self.browser:
                    self.browser.close()
                if self._playwright:
                    self._playwright.stop()
            else:
                if hasattr(self, '_camoufox') and self._camoufox:
                    self._camoufox.__exit__(None, None, None)
        except Exception:
            pass
    
    def _on_frame_attached(self, frame):
        """Callback pour les nouvelles frames - injecte les listeners."""
        try:
            frame.evaluate(CLICK_LISTENER_SCRIPT)
        except Exception:
            pass
    
    def run(self, start_url: str):
        """Lance l'enregistrement."""
        global _stop_flag, _note_flag, _phase_marker_flag, _phase_marker_count
        global _session_data, _event_counter, _session_folder, _console_log_file
        
        _stop_flag = False
        _phase_marker_flag = False
        _phase_marker_count = 0
        _event_counter = 0
        
        # Extraire le nom du site
        site_name = get_site_name(start_url) if start_url else "blank"
        
        # Créer le dossier de session
        _session_folder = create_session_folder(site_name)
        
        # Ouvrir le fichier de log console
        _console_log_file = open(_session_folder / "console.log", 'w', encoding='utf-8')
        
        self.start_time = time.time()
        
        # Configurer le profil (pour Camoufox ou cookies)
        ident, fingerprint = self.setup_profile()
        camoufox_config = self.build_camoufox_config(ident, fingerprint)
        
        # Déterminer le type de device
        is_mobile = fingerprint.get("maxTouchPoints", 0) > 0 if fingerprint else False
        device_type = "mobile" if is_mobile else "desktop"
        
        # Extraire les infos viewport et user_agent
        if fingerprint:
            viewport_w = fingerprint.get("window", {}).get("innerWidth", 1900 if not is_mobile else 400)
            viewport_h = fingerprint.get("window", {}).get("innerHeight", 980 if not is_mobile else 800)
            user_agent = fingerprint.get("userAgent", "")
        else:
            viewport_w = 1900
            viewport_h = 980
            user_agent = ""
        
        # Initialiser les données de session avec infos device
        _session_data = {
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
            "notes": []
        }
        
        # Démarrer le listener clavier
        kb_thread = threading.Thread(target=keyboard_listener_thread, daemon=True)
        kb_thread.start()
        
        # Déterminer le nom du navigateur pour l'affichage
        browser_names = {
            "chromium": "Chromium Standard",
            "chromium-fp": "fingerprint-chromium",
            "camoufox": "Camoufox"
        }
        browser_name = browser_names.get(self.browser_type, self.browser_type)
        
        print(f"\n{Colors.GREEN}[*] Démarrage de l'enregistrement...{Colors.RESET}")
        print(f"{Colors.CYAN}    Navigateur: {browser_name}{Colors.RESET}")
        print(f"{Colors.CYAN}    Site: {site_name}{Colors.RESET}")
        print(f"{Colors.CYAN}    Profil: {self.profile_name or 'Mode Invité'}{Colors.RESET}")
        print(f"{Colors.CYAN}    Device: {device_type.upper()} ({viewport_w}x{viewport_h}){Colors.RESET}")
        print(f"{Colors.CYAN}    Dossier: {_session_folder}{Colors.RESET}")
        print(f"\n{Colors.YELLOW}    Contrôles: F1=Phase, F4=Note, ESC=Terminer{Colors.RESET}\n")
        
        try:
            # Lancer le navigateur selon le type choisi
            if self.browser_type == "chromium":
                # Chromium Standard - capture fiable des événements
                self._launch_chromium_standard(fingerprint, ident, is_mobile)
            elif self.browser_type == "chromium-fp":
                # fingerprint-chromium - anti-détection (capture limitée)
                self._launch_chromium_fingerprint(fingerprint, ident, is_mobile)
            else:
                # Camoufox
                self._launch_camoufox(fingerprint, camoufox_config, is_mobile)
            
            # ===== ORDRE CRITIQUE POUR LA CAPTURE D'ÉVÉNEMENTS (MULTI-MÉTHODES) =====
            
            # 1. D'abord configurer les listeners Python (AVANT tout le reste)
            self.page.on("console", self.on_console_message)
            self.page.on("framenavigated", self.on_navigation)
            self.page.on("frameattached", self._on_frame_attached)
            print(f"{Colors.CYAN}[*] Listeners Python configurés (console, navigation, iframes){Colors.RESET}")
            
            # 2. Pour les navigateurs Chromium: Configurer les méthodes CDP (M1, M2, M5)
            if self.browser_type in ("chromium", "chromium-fp"):
                self._setup_cdp_for_chrome()
            
            # 3. M7: Exposer la fonction de callback (optionnel, le console.log M6 est principal)
            try:
                self.page.expose_function("_recorderCallback", self.handle_recorder_event)
                print(f"{Colors.GREEN}[M7] Callback expose_function configuré{Colors.RESET}")
            except Exception as e:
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
                    except Exception:
                        pass
            
            # 5. Petit délai pour les navigateurs Chromium pour s'assurer que tout est prêt
            if self.browser_type in ("chromium", "chromium-fp"):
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
            except Exception:
                pass

            # 8. Injecter manuellement les listeners (double sécurité)
            time.sleep(0.5)  # Petit délai pour le DOM
            try:
                self.page.evaluate(CLICK_LISTENER_SCRIPT)
                print(f"{Colors.GREEN}[OK] Listeners JS injectés manuellement{Colors.RESET}")
            except Exception as e:
                print(f"{Colors.YELLOW}[!] Injection manuelle échouée: {e}{Colors.RESET}")
            
            print(f"{Colors.GREEN}[OK] Navigateur prêt. Effectuez vos actions...{Colors.RESET}\n")
            
            # Variable pour le polling
            last_listener_check = time.time()
            
            # Boucle principale
            while not _stop_flag:
                # Marqueur de phase (F1)
                if _phase_marker_flag:
                    _phase_marker_flag = False
                    phase_event = {
                        "type": "phase_marker",
                        "timestamp": int(time.time() * 1000),
                        "marker_index": _phase_marker_count,
                        "page_url": self.page.url
                    }
                    _session_data["events"].append(phase_event)
                    _session_data["phase_markers"].append(phase_event)
                    url_path = urlparse(self.page.url).path
                    print(f"  {Colors.MAGENTA}[PHASE #{_phase_marker_count}] Marqueur enregistré (URL: {url_path}){Colors.RESET}")
                
                # Note (F4)
                if _note_flag:
                    _note_flag = False
                    _session_data["notes"].append({
                        "timestamp": int(time.time() * 1000),
                        "page_url": self.page.url,
                        "text": f"Point important marqué à {datetime.datetime.now().strftime('%H:%M:%S')}"
                    })
                    print(f"  {Colors.YELLOW}[NOTE] Point marqué{Colors.RESET}")
                
                # M3: POLLING AGRESSIF - Vérifier et réinjecter toutes les 500ms
                if time.time() - last_listener_check > 0.5:
                    try:
                        is_installed = self.page.evaluate("() => window._recorderInstalled === true")
                        if not is_installed:
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                            print(f"  {Colors.YELLOW}[M3] Listeners réinjectés (polling 500ms){Colors.RESET}")
                    except:
                        # Tenter quand même l'injection en cas d'erreur
                        try:
                            self.page.evaluate(CLICK_LISTENER_SCRIPT)
                        except:
                            pass
                    last_listener_check = time.time()
                
                time.sleep(0.1)  # Sleep plus court pour réactivité
            
            # Sauvegarder les cookies si profil existant
            self._save_cookies()
        
        finally:
            # Fermer le navigateur proprement
            self._cleanup_browser()
            
            # Fermer le fichier de log console
            if _console_log_file:
                try:
                    _console_log_file.close()
                except:
                    pass
        
        # Calculer la durée
        _session_data["duration_seconds"] = int(time.time() - self.start_time)
        
        # Sauvegarder le JSON
        json_path = _session_folder / "session.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(_session_data, f, indent=2, ensure_ascii=False)
        
        print(f"\n{Colors.GREEN}{'='*60}{Colors.RESET}")
        print(f"{Colors.GREEN}[OK] Enregistrement terminé !{Colors.RESET}")
        print(f"{Colors.CYAN}    Durée: {_session_data['duration_seconds']} secondes{Colors.RESET}")
        print(f"{Colors.CYAN}    Événements: {len(_session_data['events'])}{Colors.RESET}")
        print(f"{Colors.MAGENTA}    Phases marquées (F1): {len(_session_data['phase_markers'])}{Colors.RESET}")
        print(f"{Colors.CYAN}    Notes: {len(_session_data['notes'])}{Colors.RESET}")
        print(f"{Colors.CYAN}    Log console: {_session_folder / 'console.log'}{Colors.RESET}")
        print(f"{Colors.CYAN}    Dossier: {_session_folder}{Colors.RESET}")
        print(f"{Colors.GREEN}{'='*60}{Colors.RESET}\n")
        
        # Proposer de générer directement le site_config.json
        if len(_session_data['events']) > 0:
            print(f"{Colors.YELLOW}  Générer le site_config.json maintenant ? [O/n] : {Colors.RESET}", end="")
            try:
                choice = input().strip().lower()
                if choice != 'n':
                    generate_site_config_from_session(json_path, _session_data)
            except (EOFError, KeyboardInterrupt):
                pass


# ========== CHOIX DU NAVIGATEUR ==========
def select_browser() -> Optional[str]:
    """
    Affiche le menu de choix du navigateur.
    Retourne 'chromium', 'chromium-fp', 'camoufox' ou None si annulé.
    
    Types de navigateurs:
    - 'chromium': Chromium standard (capture fiable des événements)
    - 'chromium-fp': fingerprint-chromium (anti-détection, capture limitée)
    - 'camoufox': Camoufox/Firefox (avec fingerprint profil)
    """
    print(f"\n{Colors.CYAN}╔══════════════════════════════════════════════════════════════╗{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}             {Colors.BOLD}{Colors.YELLOW}CHOIX DU NAVIGATEUR{Colors.RESET}                          {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}╠══════════════════════════════════════════════════════════════╣{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.GREEN}[F]{Colors.RESET} Camoufox/Firefox {Colors.GREEN}(RECOMMANDÉ - cohérence checkout){Colors.RESET}   {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.YELLOW}[C]{Colors.RESET} Chromium Standard (capture fiable)                    {Colors.CYAN}║{Colors.RESET}")
    print(f"{Colors.CYAN}║{Colors.RESET}  {Colors.MAGENTA}[P]{Colors.RESET} fingerprint-chromium (anti-détection, capture limitée){Colors.CYAN}║{Colors.RESET}")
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
        print(f"\n  {Colors.YELLOW}[*] Aucun Chromium disponible, utilisation de Camoufox{Colors.RESET}")
        return "camoufox"
    
    try:
        choice = input(f"\n{Colors.CYAN}  Votre choix (F/C/P/Q, Entrée=Camoufox) : {Colors.RESET}").strip().upper()
        
        if choice == "Q":
            return None
        elif choice == "F":
            print(f"{Colors.GREEN}[OK] Navigateur: Camoufox{Colors.RESET}")
            return "camoufox"
        elif choice == "C":
            if chromium_ok:
                print(f"{Colors.GREEN}[OK] Navigateur: Chromium Standard (capture fiable){Colors.RESET}")
                return "chromium"
            else:
                print(f"{Colors.YELLOW}[!] Chromium Standard non disponible, utilisation de Camoufox{Colors.RESET}")
                return "camoufox"
        elif choice == "P":
            if chromium_fp_ok:
                print(f"{Colors.GREEN}[OK] Navigateur: fingerprint-chromium (anti-détection){Colors.RESET}")
                print(f"{Colors.YELLOW}     Note: La capture d'événements peut être limitée{Colors.RESET}")
                return "chromium-fp"
            else:
                print(f"{Colors.YELLOW}[!] fingerprint-chromium non disponible, utilisation de Camoufox{Colors.RESET}")
                return "camoufox"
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
    
    print(f"  {Colors.RED}[Q]{Colors.RESET} Quitter")
    print_separator()
    
    try:
        choice = input(f"\n{Colors.CYAN}  Choix (numéro, I, L ou Q) : {Colors.RESET}").strip().upper()
        
        if choice == "Q" or choice == "0":
            return None
        
        if choice == "I":
            print(f"{Colors.GREEN}[OK] Mode Invité sélectionné{Colors.RESET}")
            return ("__GUEST__", None)
        
        if choice == "L" and last_session:
            print(f"{Colors.GREEN}[OK] Relance de la dernière session{Colors.RESET}")
            return ("__LAST__", None)
        
        if not profiles:
            print(f"{Colors.RED}[!] Aucun profil disponible, utilisez [I] pour Mode Invité{Colors.RESET}")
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
        except Exception:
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
            except ValueError:
                pass
            print(f"{Colors.RED}[!] Choix invalide, page blanche utilisée{Colors.RESET}")
            return ""
    
    # Aucune URL disponible, demander manuellement
    print(f"\n{Colors.YELLOW}Entrez l'URL de départ (ou vide pour page blanche) :{Colors.RESET}")
    url = input(f"{Colors.WHITE}URL : {Colors.RESET}").strip()
    return url


def main():
    """Point d'entrée principal."""
    resize_console(100, 35)
    print_header("SITE RECORDER")
    
    while True:
        # Afficher directement le menu de sélection profil/invité
        result = select_profile_or_guest()
        
        if not result:
            print(f"{Colors.CYAN}[*] Au revoir !{Colors.RESET}")
            break
        
        profile_name, device_key = result
        
        # Mode relancer dernière session
        if profile_name == "__LAST__":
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
        save_last_recorder_session(profile_name, device_key, start_url, browser_type)
        
        # Lancer le recorder avec le navigateur choisi
        recorder = SiteRecorder(profile_name, device_key, browser_type)
        recorder.run(start_url)
        
        # Demander si on veut recommencer
        again = input(f"\n{Colors.YELLOW}Nouvelle session ? (o/N) : {Colors.RESET}").strip().lower()
        if again != 'o':
            break
    
    print(f"\n{Colors.CYAN}[*] Fin du recorder.{Colors.RESET}\n")


if __name__ == "__main__":
    main()
