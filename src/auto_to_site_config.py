#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto to Site Config Converter
Convertit un fichier auto.json (ou session.json) en site_config.json
exécutable par checkout_runner.py.

Fonctionnalités :
- Analyse les 3 configs de référence (norev, kofi, paytr) pour apprendre la structure
- Détecte les phases via marqueurs F1 (prioritaire) ou automatiquement par URL
- Validation interactive des phases
- Mapping intelligent des champs (label/selector -> nom standard)
- Génère un JSON 100% compatible checkout_runner.py

Usage :
  python auto_to_site_config.py
"""

import json
import logging
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse

logger = logging.getLogger("auto_to_site_config")


def _normalize_text(text):
    """Remove accents and normalize text for pattern matching."""
    nfkd = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in nfkd if not unicodedata.combining(c)).lower()


# Import exceptions personnalisées
try:
    from core.exceptions import (
        ConfigurationError, CheckoutError, NetworkError,
        SelectorNotFound, CheckoutTimeoutError
    )
except ImportError:
    # Fallback si le module n'est pas disponible
    class ConfigurationError(Exception):
        pass
    class CheckoutError(Exception):
        pass
    class NetworkError(Exception):
        pass
    class SelectorNotFound(Exception):
        pass
    class CheckoutTimeoutError(Exception):
        pass

# ========== CONFIGURATION ==========
def get_base_dir():
    """Retourne le répertoire racine du projet."""
    return Path(__file__).parent.parent


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except (ImportError, AttributeError, ConfigurationError):
        return default


# ========== AI ASSISTANT (graceful degradation) ==========
def _try_ai(func_name: str, *args, **kwargs):
    """Try AI assistance, return None if unavailable. Never blocks generation."""
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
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


BASE_DIR = get_base_dir()
SITE_CONFIGS_DIR = BASE_DIR / "site_configs"
DATA_DIR = BASE_DIR / "data"
AUTO_DIR = DATA_DIR / "auto"
RECORDINGS_DIR = BASE_DIR / "recordings"

# Configs de référence pour l'apprentissage (structure checkout_methods, payment_methods, shipping_methods)
# norev/kofi/paytr : base ; otto-models : PrestaShop ; ngenius_payments : config minimale
REFERENCE_CONFIGS = ["norev.json", "kofi.json", "paytr.json", "otto-models.json", "ngenius_payments.json"]
PLATFORM_TEMPLATES_PATH = DATA_DIR / "platform_templates.json"
ENGINE_DEFAULTS_PATH = DATA_DIR / "engine_defaults.json"
IDENTITY_DEFAULTS_PATH = DATA_DIR / "identity_defaults.json"
COUNTRIES_PATH = DATA_DIR / "countries.json"
SETTINGS_PATH = DATA_DIR / "settings.json"


def _load_json(path: Path) -> Dict:
    """Charge un JSON ou retourne {} si absent/invalide."""
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def load_platform_templates() -> Dict:
    """Charge data/platform_templates.json pour détection plateforme e-commerce."""
    return _load_json(PLATFORM_TEMPLATES_PATH)


def detect_platform(data: Dict, platform_templates: Dict) -> Optional[str]:
    """Détecte la plateforme e-commerce depuis les événements, URL, et patterns.
    
    Ordre de priorité:
    1. Patterns de sélecteurs (plus spécifiques)
    2. Patterns d'URL
    3. Meta tags / cookies (si disponibles dans data)
    """
    if not platform_templates:
        return None
    
    # Collecter les événements de toutes les sources possibles
    events = data.get("events", data.get("automated_actions", data.get("steps", [])))
    url = (data.get("start_url") or data.get("page_url") or "").lower()
    
    # Collecter tous les sélecteurs et textes
    all_selectors = []
    all_texts = []
    for ev in events:
        sel = ev.get("selector") or ""
        if sel:
            all_selectors.append(sel.lower())
        for alt in ev.get("selector_alternatives") or []:
            if isinstance(alt, str):
                all_selectors.append(alt.lower())
        # Collecter aussi les labels et textes
        text = ev.get("element_text") or ev.get("field_label") or ""
        if text:
            all_texts.append(text.lower())
    
    selectors_text = " ".join(all_selectors)
    full_text = selectors_text + " " + url + " " + " ".join(all_texts)
    
    # Score par plateforme (pour gérer les cas où plusieurs patterns matchent)
    platform_scores = {}
    
    for platform, template in platform_templates.items():
        if platform.startswith("_") or platform == "generic":
            continue
        
        score = 0
        
        # 1. Vérifier les patterns de sélecteurs (poids: 10 par match)
        selector_patterns = template.get("selector_patterns") or []
        for pattern in selector_patterns:
            if pattern and pattern.lower() in full_text:
                score += 10
        
        # 2. Vérifier les patterns d'URL (poids: 5 par match)
        url_patterns = template.get("url_patterns") or []
        for pattern in url_patterns:
            if pattern and pattern.lower() in url:
                score += 5
        
        # 3. Patterns spécifiques PrestaShop (id_pattern)
        if platform == "prestashop" and template.get("id_pattern"):
            pattern = template["id_pattern"].replace("{name}", "").replace("_", "")
            if pattern in selectors_text:
                score += 15  # Très spécifique
        
        if score > 0:
            platform_scores[platform] = score
    
    # Retourner la plateforme avec le score le plus élevé
    if platform_scores:
        best_platform = max(platform_scores.items(), key=lambda x: x[1])
        # Seuil minimal pour éviter faux positifs
        if best_platform[1] >= 5:
            return best_platform[0]

    # #91 — AI PSP detection fallback (iframes, URL patterns inconnus)
    ai_result = _try_ai("ai_detect_psp", {
        "url": url,
        "selectors_sample": all_selectors[:30],
        "texts_sample": all_texts[:20],
    })
    if ai_result and isinstance(ai_result, dict):
        ai_psp = ai_result.get("platform")
        ai_conf = ai_result.get("confidence", 0)
        if ai_psp and ai_conf >= 0.7:
            return ai_psp

    return None


# ========== COULEURS CONSOLE ==========
class Colors:
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


# ========== MAPPING DES CHAMPS ==========
# Patterns pour identifier les champs standard depuis label/selector
FIELD_MAPPING_PATTERNS = {
    "email": [
        r"email", r"e-mail", r"courriel", r"mail"
    ],
    "first_name": [
        r"pr[ée]nom", r"firstname", r"first_name", r"first-name", r"given.?name"
    ],
    "last_name": [
        r"(?<!pr[ée])nom(?!bre)", r"lastname", r"last_name", r"last-name", r"family.?name", r"surname"
    ],
    "address": [
        r"adresse(?!.*mail)", r"address(?!.*email)", r"street", r"rue", r"address1", r"line1"
    ],
    "address_2": [
        r"adresse.*2", r"address.*2", r"address2", r"line2", r"compl[ée]ment"
    ],
    "zip_code": [
        r"code.?postal", r"postcode", r"zip", r"postal", r"cp"
    ],
    "city": [
        r"ville", r"city", r"localit[ée]"
    ],
    "country": [
        r"pays", r"country"
    ],
    "state": [
        r"[ée]tat", r"state", r"province", r"r[ée]gion", r"d[ée]partement"
    ],
    "phone": [
        r"t[ée]l[ée]phone", r"phone", r"mobile", r"gsm", r"portable"
    ],
    "card_number": [
        r"card.?number", r"num[ée]ro.?carte", r"cardnumber", r"cardNumber", r"cc.?number", r"credit.?card"
    ],
    "card_name": [
        r"card.?holder", r"card.?name", r"titulaire", r"nom.?carte", r"cc.?name"
    ],
    "expiry": [
        r"expir", r"date.?exp", r"exp.?date", r"validit[ée]", r"mm.?yy", r"mm.?aa"
    ],
    "cvv": [
        r"cvv", r"cvc", r"csc", r"cvx", r"security.?code", r"crypto"
    ],
    "password": [
        r"mot.?de.?passe", r"password", r"pwd"
    ],
    "gender": [
        r"civilit[ée]", r"gender", r"titre", r"monsieur", r"madame"
    ],
    "company": [
        r"soci[ée]t[ée]", r"company", r"entreprise", r"raison.?sociale", r"company.?name"
    ],
    "birthdate": [
        r"date.?naissance", r"birthdate", r"birth.?date", r"date.?of.?birth", r"dob",
        r"naissance", r"geburtsdatum", r"fecha.?nacimiento"
    ],
    "vat_number": [
        r"tva", r"vat", r"vat.?number", r"num[ée]ro.?tva", r"tax.?id",
        r"siret", r"siren", r"tax.?number", r"steuer"
    ],
    "national_id": [
        r"national.?id", r"id.?number", r"identity.?number", r"dni", r"nif",
        r"num[ée]ro.?identit[ée]", r"carte.?identit[ée]", r"personal.?id"
    ],
    "chronorelais": [
        r"chronorelais", r"chronorelaisSelect", r"point.?relais", r"relais"
    ],
    "apply_promo_code": [
        r"promo", r"coupon", r"code.?promo", r"discount", r"reduction", r"voucher"
    ],
    "donation_message": [
        r"donation", r"message", r"don", r"comment", r"note.?commande"
    ],
    "newsletter": [
        r"newsletter", r"news.?letter", r"inscription.?news"
    ],
    "accept_terms": [
        r"cgv", r"terms", r"conditions", r"accept", r"agree", r"consent"
    ]
}

# Precompile patterns pour éviter recompilation à chaque appel (#152)
_COMPILED_FIELD_PATTERNS: Dict[str, list] = {
    field: [re.compile(p, re.IGNORECASE) for p in patterns]
    for field, patterns in FIELD_MAPPING_PATTERNS.items()
}

# ========== CLASSIFICATION DES BOUTONS (#21) ==========
# Patterns pour classifier automatiquement les clics sur boutons
BUTTON_CLASSIFICATION_PATTERNS = {
    "add_to_cart": [
        r"a[jg]outer.*panier", r"add\s*to\s*cart", r"add\s*to\s*bag",
        r"in\s*den\s*warenkorb", r"a[ñn]adir.*carrito", r"buy\s*now",
        r"acheter", r"commander.*produit",
    ],
    "proceed_to_checkout": [
        r"commander\b", r"passer.*commande", r"checkout\b", r"proceed.*checkout",
        r"go\s*to\s*checkout", r"zur\s*kasse", r"finaliser",
        r"valider.*panier", r"validate.*cart", r"view.*cart.*checkout",
    ],
    "continue_button": [
        r"\bcontinuer?\b", r"\bcontinue\b", r"\bnext\b", r"\bsuivant\b",
        r"\bweiter\b", r"\bproceed\b", r"\bsave\s*(?:and|&)\s*continue\b",
        r"\benregistrer\b",
    ],
    "submit_order": [
        r"\bpayer\b", r"\bpay\b", r"\bplace\s*order\b", r"\bconfirm.*order\b",
        r"\bconfirmer.*commande\b", r"\bsubmit.*order\b", r"\bcomplete.*purchase\b",
        r"\bvalider.*paiement\b", r"\bfinaliser.*commande\b",
        r"\bbezahlen\b", r"\bbestellen\b",
    ],
    "close_modal": [
        r"\bfermer\b", r"\bclose\b", r"\bdismiss\b", r"\bschlie[sß]en\b",
        r"\bnon\s*merci\b", r"\bno\s*thanks\b", r"\bmaybe\s*later\b",
    ],
    "select_shipping": [
        r"\blivraison\b", r"\bshipping\b", r"\bdelivery\b",
        r"\bcolissimo\b", r"\bchronopost\b", r"\bdhl\b", r"\bups\b",
        r"\bversand\b", r"\benvio\b",
    ],
    "login_button": [
        r"\bse\s*connecter\b", r"\blogin\b", r"\bsign\s*in\b",
        r"\banmelden\b", r"\biniciar\s*sesi[oó]n\b",
    ],
    "guest_checkout": [
        r"\binvit[eé]\b", r"\bguest\b", r"\bsans\s*compte\b",
        r"\bwithout\s*account\b", r"\bas\s*guest\b",
    ],
}


def classify_button_click(event: Dict) -> Optional[str]:
    """Classifie un clic bouton en catégorie sémantique (add_to_cart, checkout, pay...).

    Retourne le nom classifié ou None si non reconnu.
    """
    if event.get("type") != "click":
        return None

    element_tag = (event.get("element_tag") or "").upper()
    element_type = (event.get("element_type") or "").lower()

    # Ne classifier que les éléments cliquables (boutons, liens, submit)
    if element_tag not in ("BUTTON", "A", "INPUT", "SPAN", "DIV") and not event.get("element_role"):
        return None
    if element_tag == "INPUT" and element_type not in ("submit", "button", ""):
        return None

    text = _normalize_text(event.get("element_text", "") or "")
    aria = _normalize_text(event.get("element_aria_label", "") or "")
    href = _normalize_text(event.get("element_href", "") or "")
    name = _normalize_text(event.get("element_name", "") or "")
    combined = f"{text} {aria} {href} {name}"

    if not combined.strip():
        return None

    for classification, patterns in BUTTON_CLASSIFICATION_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, combined, re.IGNORECASE):
                return classification

    return None


# Types d'interaction par défaut selon le tag/type
INTERACTION_MAP = {
    "BUTTON": "button",
    "A": "button",
    "INPUT:submit": "button",
    "INPUT:button": "button",
    "INPUT:text": "input",
    "INPUT:email": "input",
    "INPUT:password": "input",
    "INPUT:tel": "input",
    "INPUT:number": "input",
    "INPUT:radio": "input",
    "INPUT:checkbox": "input",
    "SELECT": "dropdown",
    "TEXTAREA": "input"
}


# ========== ANALYSE DES CONFIGS DE RÉFÉRENCE ==========
def load_reference_configs() -> List[Dict[str, Any]]:
    """Charge les configs de référence (norev, kofi, paytr, otto-models, ngenius_payments si présentes)."""
    configs = []
    for filename in REFERENCE_CONFIGS:
        path = SITE_CONFIGS_DIR / filename
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    config["_source_file"] = filename
                    configs.append(config)
                    print(f"  {Colors.GREEN}[OK]{Colors.RESET} {filename} chargé")
            except (ConfigurationError, json.JSONDecodeError, OSError) as e:
                print(f"  {Colors.RED}[!]{Colors.RESET} Erreur chargement {filename}: {e}")
            except (ValueError, KeyError, TypeError) as e:
                print(f"  {Colors.RED}[!]{Colors.RESET} Erreur inattendue chargement {filename}: {e}")
        else:
            print(f"  {Colors.YELLOW}[!]{Colors.RESET} {filename} non trouvé")
    return configs


def analyze_config_structure(configs: List[Dict]) -> Dict[str, Any]:
    """Analyse les configs pour extraire les patterns communs."""
    analysis = {
        "required_sections": set(),
        "optional_sections": set(),
        "interaction_types": set(),
        "selector_keys": set(),
        "checkbox_keys": set(),
        "verify_as_values": set()
    }
    
    all_keys = []
    for config in configs:
        all_keys.append(set(config.keys()))
        
        # Collecter les types d'interaction
        for field_name, field_config in config.get("selectors", {}).items():
            if isinstance(field_config, dict):
                if "interaction" in field_config:
                    analysis["interaction_types"].add(field_config["interaction"])
                if "verify_as" in field_config:
                    analysis["verify_as_values"].add(field_config["verify_as"])
                analysis["selector_keys"].update(field_config.keys())
        
        # Collecter les clés de checkboxes
        for cb_name, cb_config in config.get("checkboxes", {}).items():
            if isinstance(cb_config, dict):
                analysis["checkbox_keys"].update(cb_config.keys())
    
    # Sections présentes dans tous les configs = obligatoires
    if all_keys:
        analysis["required_sections"] = set.intersection(*all_keys)
        analysis["optional_sections"] = set.union(*all_keys) - analysis["required_sections"]
    
    return analysis


def get_default_values(configs: List[Dict]) -> Dict[str, Any]:
    """Extrait les valeurs par défaut depuis les configs de référence et data/ (engine_defaults, identity_defaults, countries, settings)."""
    # Prendre norev.json comme base principale (le plus complet)
    base_config = next((c for c in configs if "norev" in c.get("_source_file", "")), configs[0] if configs else {})
    engine_defaults = _load_json(ENGINE_DEFAULTS_PATH)
    identity_defaults = _load_json(IDENTITY_DEFAULTS_PATH)
    countries_data = _load_json(COUNTRIES_PATH)
    settings_data = _load_json(SETTINGS_PATH)
    
    # speed_profile doit être valide (compatibilité profile_manager / checkout_runner) ; rapide par défaut
    speed_profiles = (settings_data or {}).get("speed_profiles") or {}
    default_speed = "rapide" if "rapide" in speed_profiles else (list(speed_profiles.keys())[:1] or ["rapide"])[0]
    defaults = {
        "speed_profile": default_speed,
        "human_behavior": base_config.get("human_behavior", {
            "mouse_steps": 3,
            "click_duration": 0.1,
            "typing_delay": [28, 85],
            "after_step_delay": [0.2, 0.55],
            "scroll_before_click": True
        }),
        "execution_settings": {
            "max_retries": 3,
            "max_field_retries": 3,
            "wait_between_phases": 1.0,
            "wait_after_verify": 1.0,
            "phase_ready_timeout_ms": 6000,
            "phase_element_wait_ms": 800,
            "phase_5_ready_timeout_ms": 18000,
            "phase_5_iframe_wait_selector": "",
            "phase_5_skip_reload": False,
            "phase_5_initial_wait_sec": 2,
            "detect_phase_dynamically": True,
            "log_mode": "ALL",
            "check_errors_per_field": False,
            "check_errors_after_verify": True,
            "digit_keywords": ["phone", "card", "cvv", "expiry", "zip", "postal"],
            "final_phase_wait": {
                "enabled": True,
                "wait_seconds": 8,
                "network_idle_timeout_ms": 15000,
                "confirmation_timeout_ms": 12000,
                "confirmation_selectors": [
                    "[class*='confirmation']",
                    "[class*='success']",
                    "[class*='thank-you']",
                    "[class*='order-complete']"
                ]
            },
            "error_handlers": [],
            "pre_purchase_wait": {
                "enabled": False,
                "wait_for_selector": "",
                "check_interval_seconds": 2,
                "timeout_seconds": 300
            },
            "cart_verification": base_config.get("execution_settings", {}).get("cart_verification", {
                "_comment": "Si cookies : vérifier panier, ne pas rajouter si déjà présent, adapter aux articles désirés",
                "enabled": True,
                "smart_cart_enabled": True,
                "max_retries": 3,
                "wait_after_goto_seconds": 4,
                "cart_item_container_selector": "form[action*='/cart'] tr, .cart-item, .cart__item, .CartItem, .line-item, tr.cart-line, .product-line",
                "cart_item_link_selector": "a[href*='/products/'], a[href*='/product'], a[href*='/produit'], a.product-name",
                "remove_item_selector": "button[aria-label*='Supprimer'], button[aria-label*='Remove'], a[href*='remove'], .cart-remove, [data-action='remove'], .remove-from-cart",
                "cart_drawer_selector": "#CartDrawer, .drawer.active, .cart-preview, [class*='cart-drawer']",
                "cart_drawer_visible_timeout_ms": 4000,
                "cart_drawer_optional": True,
                "add_to_cart_max_retries": 2
            })
        },
        "engine_settings": base_config.get("engine_settings", {
            "scroll_into_view_timeout_ms": 5000,
            "check_errors_after_verify": True
        }),
        "settings": base_config.get("settings", {}),
        "retry": base_config.get("retry", {
            "navigation_max_attempts": 3,
            "phase_max_attempts": 3,
            "field_max_attempts": 3,
            "delay_between_attempts_sec": 2
        })
    }
    if engine_defaults:
        defaults["_engine_defaults"] = engine_defaults
    if identity_defaults:
        defaults["_identity_defaults"] = identity_defaults
    if countries_data:
        defaults["_countries"] = countries_data
    if settings_data:
        defaults["_settings"] = settings_data
    return defaults


# ========== CHARGEMENT AUTO.JSON / SESSION.JSON ==========
def list_auto_files() -> List[Dict]:
    """Liste tous les fichiers auto.json disponibles."""
    files = []
    
    # Fichiers dans data/auto/
    if AUTO_DIR.exists():
        for f in sorted(AUTO_DIR.glob("*_auto.json"), reverse=True):
            files.append({
                "name": f.name,
                "path": f,
                "type": "auto",
                "mtime": f.stat().st_mtime
            })
    
    # Sessions dans recordings/ (fallback)
    if RECORDINGS_DIR.exists():
        for folder in sorted(RECORDINGS_DIR.iterdir(), reverse=True):
            if folder.is_dir():
                session_file = folder / "session.json"
                if session_file.exists():
                    files.append({
                        "name": f"{folder.name}/session.json",
                        "path": session_file,
                        "type": "session",
                        "mtime": session_file.stat().st_mtime
                    })
    
    return files


def load_auto_file(path: Path) -> Optional[Dict]:
    """Charge un fichier auto.json ou session.json. Retourne None si corrompu (#130)."""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError) as e:
        logger.error("Fichier JSON corrompu %s: %s", path, e)
        return None
    except OSError as e:
        logger.error("Impossible de lire %s: %s", path, e)
        return None


# ========== FUSION DE SESSIONS (Section 50) ==========
def merge_sessions(sessions: List[Dict]) -> Dict:
    """
    Fusionne plusieurs enregistrements (session ou auto) en un seul.
    Les événements sont triés par timestamp et dédupliqués (priorité au dernier en cas de doublon).
    Retourne un dict avec site, start_url (du premier), events (fusionnés).
    """
    if not sessions:
        return {"site": "unknown", "start_url": "", "events": []}
    first = sessions[0]
    site = first.get("site", "unknown")
    start_url = first.get("start_url", "")
    all_events = []
    for i, data in enumerate(sessions):
        events = data.get("events", data.get("automated_actions", []))
        for ev in events:
            ev_copy = dict(ev)
            ev_copy["_session_index"] = i
            all_events.append(ev_copy)
    all_events.sort(key=lambda e: (e.get("timestamp") or 0, e.get("_session_index", 0)))
    seen = set()
    deduped = []
    for ev in all_events:
        ts = ev.get("timestamp")
        typ = ev.get("type", "")
        sel = (ev.get("selector") or "")[:80]
        key = (ts, typ, sel, str(ev.get("value", ""))[:30])
        if key in seen:
            continue
        seen.add(key)
        ev.pop("_session_index", None)
        deduped.append(ev)
    return {
        "site": site,
        "start_url": start_url,
        "events": deduped,
        "_source_file": "+".join(str(d.get("_source_file", f"session_{i}")) for i, d in enumerate(sessions)),
    }


# ========== FUSION DRAFT BROWSER USE (Section 51) ==========
def merge_browser_use_draft(session_data: Dict, bu_draft: Dict) -> Dict:
    """
    Fusionne un draft généré par Browser Use avec une session d'enregistrement.

    Le draft Browser Use fournit des steps avec sélecteurs sémantiques.
    La session manuelle fournit la correction/validation humaine.
    Les steps du draft sont utilisés comme point de départ, les corrections
    manuelles ont priorité.

    Args:
        session_data: Session d'enregistrement manuelle (peut être vide {})
        bu_draft: Draft généré par browser_use_explore_site() —
                  {"steps": [...], "url": str}

    Returns:
        Session fusionnée prête pour generate_site_config()
    """
    if not bu_draft or bu_draft.get("error"):
        return session_data

    bu_steps = bu_draft.get("steps", [])
    if not bu_steps:
        return session_data

    # Convertir les steps Browser Use en events compatibles
    # Les steps sans sélecteur valide sont ignorés (évite des failures silencieux en checkout)
    bu_events = []
    skipped = 0
    for i, step in enumerate(bu_steps):
        selector = step.get("selector", "").strip()
        if not selector:
            skipped += 1
            logger.debug(f"[browser-use-draft] Step {i} ignoré : sélecteur vide")
            continue
        event = {
            "type": step.get("action", "click"),
            "selector": selector,
            "value": step.get("value", ""),
            "timestamp": step.get("timestamp", i * 1000),
            "url": step.get("url", bu_draft.get("url", "")),
            "source": "browser_use_draft",
            "confidence": step.get("confidence", 60),
        }
        bu_events.append(event)
    if skipped:
        logger.info(f"[browser-use-draft] {skipped} step(s) ignorés (sélecteur vide)")
    if not bu_events:
        return session_data

    # Fusionner avec la session existante (les events manuels ont priorité)
    manual_events = session_data.get("events", [])
    if manual_events:
        # La session manuelle prend le dessus sur le draft
        merged = merge_sessions([
            {"events": bu_events, "site": session_data.get("site", ""), "start_url": bu_draft.get("url", "")},
            session_data,
        ])
        merged["_browser_use_draft"] = True
        return merged
    else:
        # Pas de session manuelle : utiliser le draft comme base
        result = dict(session_data)
        result["events"] = bu_events
        result["start_url"] = result.get("start_url") or bu_draft.get("url", "")
        result["_browser_use_draft"] = True
        return result


# ========== DÉTECTION DES PHASES ==========
def detect_phases_from_markers(data: Dict) -> List[Dict]:
    """Détecte les phases depuis les marqueurs F1."""
    events = data.get("events", data.get("automated_actions", []))
    phase_markers = [e for e in events if e.get("type") == "phase_marker"]
    
    if not phase_markers:
        return []
    
    phases = []
    marker_timestamps = [m["timestamp"] for m in phase_markers]
    marker_timestamps.append(float('inf'))  # Fin fictive
    
    for i, marker in enumerate(phase_markers):
        start_ts = marker["timestamp"]
        end_ts = marker_timestamps[i + 1]
        
        # Collecter les événements de cette phase
        phase_events = [
            e for e in events 
            if e.get("timestamp", 0) >= start_ts 
            and e.get("timestamp", 0) < end_ts
            and e.get("type") != "phase_marker"
        ]
        
        phases.append({
            "index": i + 1,
            "name": f"phase_{i + 1}",
            "start_url": marker.get("page_url", ""),
            "events": phase_events,
            "source": "F1_marker"
        })
    
    return phases


def detect_phases_auto(data: Dict) -> List[Dict]:
    """Détecte automatiquement les phases par changements d'URL."""
    events = data.get("events", data.get("automated_actions", []))

    if not events:
        return []

    phases = []
    current_phase_events = []
    current_url = ""
    phase_index = 0
    first_event_ts = None

    # Patterns d'URL qui indiquent un changement de phase
    phase_url_patterns = [
        r"/cart", r"/panier", r"/basket",
        r"/checkout", r"/commande", r"/order",
        r"/payment", r"/paiement", r"/pay",
        r"/shipping", r"/livraison", r"/delivery",
        r"/confirmation", r"/success", r"/thank"
    ]

    for event in events:
        event_url = event.get("page_url", event.get("url", ""))
        event_type = event.get("type", "")
        event_ts = event.get("timestamp", 0) or 0

        # Mémoriser le timestamp du premier événement
        if first_event_ts is None and event_ts:
            first_event_ts = event_ts

        # Navigation = potentiel changement de phase
        if event_type == "navigation":
            # Ignorer la navigation initiale (chargement de page, < 2s après le début)
            if not current_phase_events and not phases:
                ts_delta = abs(event_ts - (first_event_ts or event_ts))
                if ts_delta < 2000:
                    current_url = event_url
                    continue
            # Sauvegarder la phase précédente si elle a des événements
            if current_phase_events:
                phase_index += 1
                phases.append({
                    "index": phase_index,
                    "name": f"phase_{phase_index}",
                    "start_url": current_url,
                    "events": current_phase_events.copy(),
                    "source": "auto_url"
                })
                current_phase_events = []
            current_url = event_url
        else:
            current_phase_events.append(event)
    
    # Dernière phase
    if current_phase_events:
        phase_index += 1
        phases.append({
            "index": phase_index,
            "name": f"phase_{phase_index}",
            "start_url": current_url,
            "events": current_phase_events,
            "source": "auto_url"
        })
    
    return phases


def detect_phases_by_dom_change(data: Dict) -> List[Dict]:
    """Détecte les transitions de phase dans un SPA via analyse DOM/comportementale.

    Utilisé quand l'URL ne change pas (Single Page Application).
    Détection basée sur :
      a) Pauses longues (>3s entre deux événements) = probable changement de vue
      b) Clics sur boutons "Continue/Next/Submit/Suivant/Continuer" (texte ou aria-label)
      c) Changements de structure de formulaire (>50% nouveaux champs après un clic)
      d) Événements dom_mutation (ajouts/suppressions de form/fieldset/section)

    Retourne une liste de phase boundaries :
      [{"start_event_idx": int, "end_event_idx": int, "trigger": str, "phase_name": str}]
    """
    events = data.get("events", data.get("automated_actions", []))

    if not events:
        return []

    # --- Patterns de boutons de transition SPA ---
    _TRANSITION_BUTTON_PATTERNS = [
        r"\bcontinue\b", r"\bcontinuer\b", r"\bnext\b", r"\bsuivant\b",
        r"\bsubmit\b", r"\bsoumettre\b", r"\bvalider\b", r"\bvalidate\b",
        r"\bproceed\b", r"\bconfirm\b", r"\bconfirmer\b", r"\bweiter\b",
        r"\bplace\s*order\b", r"\bpasser\s*commande\b", r"\bcommander\b",
        r"\bgo\s*to\s*payment\b", r"\bpay\b", r"\bpayer\b",
        r"\bsave\s*(?:and|&)\s*continue\b", r"\benregistrer\b",
    ]

    def _is_transition_click(event: Dict) -> bool:
        """Vérifie si un événement click correspond à un bouton de transition."""
        if event.get("type") != "click":
            return False
        # Texte du bouton
        text = _normalize_text(event.get("element_text", "") or "")
        # aria-label
        aria = _normalize_text(event.get("element_aria_label", "") or "")
        # field_label (parfois utilisé)
        label = _normalize_text(event.get("field_label", "") or "")
        combined = f"{text} {aria} {label}"
        for pattern in _TRANSITION_BUTTON_PATTERNS:
            if re.search(pattern, combined):
                return True
        return False

    def _extract_field_names(events_slice: List[Dict]) -> set:
        """Extrait les noms/identifiants de champs depuis une tranche d'événements."""
        fields = set()
        for ev in events_slice:
            if ev.get("type") in ("input", "change", "select", "focus", "paste"):
                # Utiliser plusieurs sources pour identifier un champ
                name = ev.get("element_name") or ""
                eid = ev.get("element_id") or ""
                label = ev.get("field_label") or ""
                placeholder = ev.get("element_placeholder") or ""
                selector = ev.get("selector") or ""
                # Clé composite pour identifier le champ
                field_key = name or eid or label or placeholder or selector
                if field_key:
                    fields.add(field_key.strip().lower())
        return fields

    # --- Identifier les boundaries (points de coupure entre phases) ---
    boundaries = []  # Liste de (event_idx, trigger_description)

    for i in range(len(events)):
        ev = events[i]

        # a) Pauses longues (>3 secondes entre deux événements consécutifs)
        if i > 0:
            ts_current = ev.get("timestamp", 0)
            ts_prev = events[i - 1].get("timestamp", 0)
            if ts_current and ts_prev:
                # Les timestamps peuvent être en ms ou en secondes
                delta = abs(ts_current - ts_prev)
                # Si timestamps en millisecondes (>1e12), convertir le delta en secondes
                if ts_current > 1e12:
                    delta = delta / 1000.0
                if delta > 3.0:
                    boundaries.append((i, f"pause_{delta:.1f}s"))

        # b) Clic sur bouton de transition
        if _is_transition_click(ev):
            # La boundary est APRES le clic (le clic fait partie de la phase précédente)
            if i + 1 < len(events):
                boundaries.append((i + 1, f"transition_click:{(ev.get('element_text') or '')[:30]}"))

        # c) Événement dom_mutation significatif (ajout/suppression de forms)
        if ev.get("type") == "dom_mutation":
            added = ev.get("added_forms", 0) or 0
            removed = ev.get("removed_forms", 0) or 0
            if added > 0 or removed > 0:
                boundaries.append((i, f"dom_mutation:+{added}/-{removed}"))

        # d) Événement wizard_step_change (#19) - signal fort de changement de phase
        if ev.get("type") == "wizard_step_change":
            step_label = (ev.get("step_label") or ev.get("step_index") or "")[:30]
            boundaries.append((i, f"wizard_step:{step_label}"))

    # d) Changements de structure de formulaire : vérifier si les champs avant/après
    #    un boundary sont très différents (>50% nouveaux)
    confirmed_boundaries = []

    for idx, trigger in boundaries:
        # Prendre les champs avant et après la boundary
        before_start = max(0, idx - 15)  # 15 événements avant
        after_end = min(len(events), idx + 15)  # 15 événements après

        fields_before = _extract_field_names(events[before_start:idx])
        fields_after = _extract_field_names(events[idx:after_end])

        # Si on a des champs des deux côtés, vérifier la différence
        if fields_before and fields_after:
            new_fields = fields_after - fields_before
            ratio = len(new_fields) / len(fields_after) if fields_after else 0
            if ratio > 0.5:
                # >50% de nouveaux champs = changement de phase confirmé
                confirmed_boundaries.append((idx, f"{trigger}|fields_changed:{ratio:.0%}"))
            else:
                # Même si les champs n'ont pas changé, un transition_click ou dom_mutation
                # reste un signal fort
                if "transition_click" in trigger or "dom_mutation" in trigger or "wizard_step" in trigger:
                    confirmed_boundaries.append((idx, trigger))
                # Les pauses seules sans changement de champs sont ignorées
        else:
            # Pas assez de champs pour comparer, garder les signaux forts
            if "transition_click" in trigger or "dom_mutation" in trigger or "wizard_step" in trigger:
                confirmed_boundaries.append((idx, trigger))
            elif "pause_" in trigger:
                # Garder les pauses >5s même sans données de champs
                try:
                    pause_val = float(trigger.split("_")[1].rstrip("s"))
                    if pause_val > 5.0:
                        confirmed_boundaries.append((idx, trigger))
                except (ValueError, IndexError):
                    pass

    if not confirmed_boundaries:
        return []

    # Dédupliquer les boundaries proches (garder la première dans un rayon de 3 événements)
    deduped = []
    for idx, trigger in sorted(confirmed_boundaries, key=lambda x: x[0]):
        if not deduped or idx - deduped[-1][0] > 3:
            deduped.append((idx, trigger))

    # --- Construire les phases à partir des boundaries ---
    phases = []
    phase_starts = [0] + [b[0] for b in deduped]
    phase_triggers = ["start"] + [b[1] for b in deduped]

    for p_idx in range(len(phase_starts)):
        start_idx = phase_starts[p_idx]
        end_idx = phase_starts[p_idx + 1] if p_idx + 1 < len(phase_starts) else len(events)

        if start_idx >= end_idx:
            continue

        phase_events = events[start_idx:end_idx]

        phases.append({
            "index": len(phases) + 1,
            "name": f"phase_{len(phases) + 1}",
            "start_event_idx": start_idx,
            "end_event_idx": end_idx - 1,
            "trigger": phase_triggers[p_idx],
            "start_url": phase_events[0].get("page_url", data.get("start_url", "")),
            "events": phase_events,
            "source": "dom_change"
        })

    # Ne retourner que si on a détecté plus d'une phase (sinon pas de split utile)
    if len(phases) <= 1:
        return []

    return phases


def detect_phases(data: Dict) -> Tuple[List[Dict], str]:
    """
    Détecte les phases avec priorité aux marqueurs F1.
    Retourne (phases, méthode_utilisée).

    Priorités :
      1. Marqueurs manuels F1/F2 (si existant)
      2. Changements d'URL (navigation)
      3. Changements DOM / SPA (pauses, boutons de transition, mutations)
    """
    # Tri par timestamp pour synchroniser events multi-source (CDP + console + expose_function) (#38)
    events_key = "events" if "events" in data else "automated_actions"
    events = data.get(events_key, [])
    if events:
        data[events_key] = sorted(events, key=lambda e: e.get("timestamp", 0))

    # Priorité 1: Marqueurs F1
    phases = detect_phases_from_markers(data)
    if phases:
        return phases, "F1_markers"

    # Priorité 2: Détection auto par URL
    phases = detect_phases_auto(data)
    if phases:
        return phases, "auto_url"

    # Priorité 3: Détection par changements DOM / SPA
    phases = detect_phases_by_dom_change(data)
    if phases:
        return phases, "dom_change"

    # #92 — AI phase boundary detection fallback
    events = data.get("events", data.get("automated_actions", []))
    if events and len(events) > 3:
        # Préparer un résumé compact des événements pour l'AI
        events_summary = []
        for i, ev in enumerate(events[:80]):
            events_summary.append({
                "i": i, "type": ev.get("type", ""),
                "url": (ev.get("page_url") or "")[-60:],
                "selector": (ev.get("selector") or "")[:40],
                "label": (ev.get("field_label") or ev.get("element_text") or "")[:30],
            })
        ai_result = _try_ai("ai_detect_phases", {
            "events": events_summary,
            "start_url": data.get("start_url", ""),
        })
        if ai_result and isinstance(ai_result, dict):
            ai_boundaries = ai_result.get("boundaries", [])
            if ai_boundaries and len(ai_boundaries) >= 1:
                ai_phases = []
                starts = [0] + [b.get("event_index", 0) for b in ai_boundaries if isinstance(b, dict)]
                for p_idx in range(len(starts)):
                    s = starts[p_idx]
                    e = starts[p_idx + 1] if p_idx + 1 < len(starts) else len(events)
                    if s >= e:
                        continue
                    phase_name = ai_boundaries[p_idx - 1].get("phase_name", f"phase_{len(ai_phases) + 1}") if p_idx > 0 else "phase_1"
                    ai_phases.append({
                        "index": len(ai_phases) + 1,
                        "name": phase_name,
                        "start_url": events[s].get("page_url", data.get("start_url", "")),
                        "events": events[s:e],
                        "source": "ai_detection"
                    })
                if len(ai_phases) > 1:
                    return ai_phases, "ai_detection"

    # Fallback: une seule phase avec tous les événements
    if events:
        return [{
            "index": 1,
            "name": "phase_1",
            "start_url": data.get("start_url", ""),
            "events": events,
            "source": "fallback"
        }], "fallback"

    return [], "none"


# ========== VALIDATION INTERACTIVE DES PHASES ==========
def display_phase_preview(phase: Dict, max_events: int = 8):
    """Affiche un aperçu d'une phase."""
    events = phase.get("events", [])
    url_path = urlparse(phase.get("start_url", "")).path or "/"
    
    print(f"\n  {Colors.CYAN}Phase #{phase['index']}{Colors.RESET} ({len(events)} actions) - URL: {url_path}")
    print(f"  {'-' * 55}")
    
    for i, event in enumerate(events[:max_events]):
        event_type = event.get("type", "?")
        
        if event_type == "click":
            text = event.get("element_text", "")[:30] or "?"
            selector = event.get("selector", "")[:40]
            print(f"    {i+1}. {Colors.GREEN}[click]{Colors.RESET} \"{text}\" ({selector})")
        
        elif event_type == "input":
            label = event.get("field_label", "")[:25] or "?"
            value = event.get("value", "")[:15] or "?"
            print(f"    {i+1}. {Colors.BLUE}[input]{Colors.RESET} {label} = \"{value}\"")
        
        elif event_type == "navigation":
            nav_url = urlparse(event.get("url", "")).path[:40]
            print(f"    {i+1}. {Colors.YELLOW}[nav]{Colors.RESET} -> {nav_url}")
        
        else:
            print(f"    {i+1}. [{event_type}]")
    
    if len(events) > max_events:
        print(f"    ... et {len(events) - max_events} autres actions")


def interactive_phase_editor(phases: List[Dict]) -> List[Dict]:
    """Permet de valider/modifier les phases de manière interactive."""
    if not phases:
        return phases
    
    print(f"\n{Colors.BOLD}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}   VALIDATION DES PHASES{Colors.RESET}")
    print(f"{'='*60}")
    print(f"  Méthode de détection: {phases[0].get('source', '?')}")
    print(f"  Phases détectées: {len(phases)}")
    
    validated_phases = []
    i = 0
    
    while i < len(phases):
        phase = phases[i]
        display_phase_preview(phase)
        
        # Proposer un nom par défaut
        default_name = phase.get("name", f"phase_{phase['index']}")
        
        print(f"\n  Nom [{default_name}] : ", end="")
        try:
            user_name = input().strip()
            if user_name:
                phase["name"] = user_name
        except (EOFError, KeyboardInterrupt):
            print(f"\n{Colors.RED}Annulé.{Colors.RESET}")
            return phases
        
        print(f"  {Colors.YELLOW}[O]{Colors.RESET}Valider  {Colors.YELLOW}[F]{Colors.RESET}Fusionner avec suivante  {Colors.YELLOW}[S]{Colors.RESET}Séparer  {Colors.YELLOW}[P]{Colors.RESET}asser : ", end="")
        
        try:
            choice = input().strip().upper()
        except (EOFError, KeyboardInterrupt):
            choice = "O"
        
        if choice == "F" and i + 1 < len(phases):
            # Fusionner avec la phase suivante
            next_phase = phases[i + 1]
            phase["events"].extend(next_phase["events"])
            phases.pop(i + 1)
            # Renumeroter
            for j, p in enumerate(phases):
                p["index"] = j + 1
            print(f"  {Colors.GREEN}[OK] Fusionné avec phase suivante{Colors.RESET}")
            # Rester sur cette phase pour la revalider
            continue
        
        elif choice == "S" and len(phase["events"]) > 1:
            # Séparer la phase
            print(f"  Séparer après l'action n° (1-{len(phase['events'])-1}): ", end="")
            try:
                split_at = int(input().strip())
                if 1 <= split_at < len(phase["events"]):
                    new_phase = {
                        "index": phase["index"] + 1,
                        "name": f"phase_{phase['index'] + 1}",
                        "start_url": phase["start_url"],
                        "events": phase["events"][split_at:],
                        "source": "manual_split"
                    }
                    phase["events"] = phase["events"][:split_at]
                    phases.insert(i + 1, new_phase)
                    # Renumeroter
                    for j, p in enumerate(phases):
                        p["index"] = j + 1
                        if "name" not in p or p["name"].startswith("phase_"):
                            p["name"] = f"phase_{j + 1}"
                    print(f"  {Colors.GREEN}[OK] Phase séparée{Colors.RESET}")
            except (ValueError, EOFError, KeyboardInterrupt):
                print(f"  {Colors.YELLOW}[!] Séparation annulée{Colors.RESET}")
            continue
        
        elif choice == "P":
            # Passer (ne pas inclure cette phase)
            print(f"  {Colors.YELLOW}[!] Phase ignorée{Colors.RESET}")
            i += 1
            continue
        
        # Valider (O ou autre)
        validated_phases.append(phase)
        print(f"  {Colors.GREEN}[OK] Phase '{phase['name']}' validée{Colors.RESET}")
        i += 1
    
    # Renumeroter les phases validées
    for j, p in enumerate(validated_phases):
        p["index"] = j + 1
    
    return validated_phases


# ========== MAPPING DES CHAMPS ==========
def map_field_name(label: str, selector: str, element_tag: str = "", element_name: str = "") -> str:
    """
    Mappe un label/selector/element_name vers un nom de champ standard.
    Retourne le nom mappé ou un nom généré depuis le selector.
    """
    # Normaliser pour la recherche (inclure element_name pour confirm-addresses, chronorelaisSelect, etc.)
    search_text = _normalize_text(f"{label} {selector} {element_name}")
    
    # Chercher une correspondance dans les patterns precompiles (#152)
    for field_name, compiled_patterns in _COMPILED_FIELD_PATTERNS.items():
        for pattern in compiled_patterns:
            if pattern.search(search_text):
                return field_name

    # IDs Chrono Relais (#bt868BQ, #bt9350W, etc.)
    if re.match(r"#bt[a-zA-Z0-9]+$", selector or ""):
        return "chronorelais"

    # #90 — AI field type inference fallback
    ai_result = _try_ai("ai_infer_field_type", {
        "label": label, "selector": selector,
        "element_tag": element_tag, "element_name": element_name
    })
    if ai_result and isinstance(ai_result, dict):
        ai_field = ai_result.get("field_name")
        ai_conf = ai_result.get("confidence", 0)
        if ai_field and ai_conf >= 0.8:
            return ai_field

    # Fallback: générer un nom depuis le selector ou label
    if label:
        # Nettoyer le label
        clean_name = re.sub(r'[^a-zA-Z0-9_]', '_', label.lower())
        clean_name = re.sub(r'_+', '_', clean_name).strip('_')
        if clean_name:
            return clean_name[:30]

    if selector:
        # Extraire un nom depuis le selector (id ou classe)
        id_match = re.search(r'#([a-zA-Z0-9_-]+)', selector)
        if id_match:
            return id_match.group(1)[:30]

        class_match = re.search(r'\.([a-zA-Z0-9_-]+)', selector)
        if class_match:
            return class_match.group(1)[:30]

    return "field_unknown"


def detect_interaction_type(event: Dict) -> str:
    """Détecte le type d'interaction pour un événement."""
    event_type = event.get("type", "")
    element_tag = event.get("element_tag", "").upper()
    element_type = event.get("element_type", "").lower() if event.get("element_type") else ""
    
    if event_type == "click":
        key = f"{element_tag}:{element_type}" if element_type else element_tag
        return INTERACTION_MAP.get(key, INTERACTION_MAP.get(element_tag, "button"))
    
    elif event_type == "input":
        if element_tag == "SELECT":
            return "dropdown"
        return "input"
    
    return "none"


def is_checkbox_field(event: Dict) -> bool:
    """Détermine si un événement correspond à une checkbox."""
    element_type = (event.get("element_type") or "").lower()
    label = (event.get("field_label") or "").lower()
    
    if element_type == "checkbox":
        return True
    
    # Patterns typiques de checkboxes
    checkbox_patterns = [
        r"j'accepte", r"i accept", r"i agree",
        r"conditions", r"terms", r"cgu", r"cgv",
        r"confidentialit", r"privacy", r"gdpr", r"rgpd",
        r"newsletter", r"marketing", r"offres"
    ]
    
    for pattern in checkbox_patterns:
        if re.search(pattern, label, re.IGNORECASE):
            return True
    
    return False


# Sélecteurs et textes courants des bannières cookies / consentement GDPR (section 37)
COOKIE_CONSENT_SELECTOR_PATTERNS = [
    "accept-cookies", "accept-cookie", "cookie-consent", "gdpr-accept",
    "data-testid", "cookie", "consent", "aria-label",
    ".cookie", ".gdpr", "#accept", "btn-cookie", "cookie-banner",
    # Solutions tierces courantes (#47)
    "onetrust", "CybotCookiebot", "tarteaucitron", "axeptio", "didomi",
    "cc-dismiss", "cc-allow",
]
COOKIE_CONSENT_TEXT_PATTERNS = [
    r"accepter", r"accept\s*(all)?", r"allow\s*(all)?", r"tout\s*accepter",
    r"ok", r"agree", r"consent", r"allow", r"fermer", r"close",
    r"j'accepte", r"i\s*accept", r"got\s*it", r"understand",
]


def is_cookie_consent_event(event: Dict, selector_patterns: Optional[List[str]] = None, text_patterns: Optional[List[str]] = None) -> bool:
    """
    Détermine si un événement (clic) correspond à une bannière cookies / consentement GDPR.
    Utilisé pour générer un step accept_cookies en phase 1 avec skip_if_not_found.
    """
    if event.get("type") != "click":
        return False
    sel_patterns = selector_patterns or COOKIE_CONSENT_SELECTOR_PATTERNS
    txt_patterns = text_patterns or COOKIE_CONSENT_TEXT_PATTERNS
    selector = (event.get("selector") or "").lower()
    alt_selectors = " ".join(
        s for s in (event.get("selector_alternatives") or []) if isinstance(s, str)
    ).lower()
    text = (event.get("element_text") or event.get("field_label") or "").strip()
    combined_sel = f"{selector} {alt_selectors}"
    for p in sel_patterns:
        if p.lower() in combined_sel:
            # Pour data-testid, exiger aussi "cookie" ou "consent" dans le sélecteur
            if p == "data-testid" and "cookie" not in combined_sel and "consent" not in combined_sel:
                continue
            return True
    for pat in txt_patterns:
        if re.search(pat, text, re.IGNORECASE) and len(text) < 80:
            return True
    return False


# ========== GÉNÉRATION DU SITE CONFIG ==========
def _escape_selector_text(text: str) -> str:
    """Échappe les caractères spéciaux pour sélecteurs CSS/Playwright (#39)."""
    if not text:
        return text
    return text.replace('\\', '\\\\').replace('"', '\\"').replace("'", "\\'").replace('(', '\\(').replace(')', '\\)')


def _is_generic_class_selector(sel: str) -> bool:
    """True si le sélecteur est trop générique (ex: a.btn.btn-primary)."""
    if not sel or sel == "unknown":
        return True
    if sel.startswith("#") and "_" in sel and re.search(r"\d{3,}", sel):
        return False
    generic = {
        "btn", "button", "primary", "secondary", "continue", "submit",
        "form-control", "btn-primary", "btn-secondary", "btn-success",
        "btn-info", "btn-warning", "btn-danger", "btn-lg", "btn-sm"
    }
    parts = re.findall(r"\.([a-zA-Z0-9_-]+)", sel)
    return len(parts) <= 3 and all(p.lower() in generic for p in parts)


def generate_selector_config(event: Dict, field_name: str) -> Dict:
    """
    Génère la configuration d'un sélecteur avec sélecteur principal robuste
    et liste de sélecteurs alternatifs pour fallback.
    Priorité Playwright : data-testid, label/placeholder, aria-label, puis CSS.
    """
    selector = event.get("selector", "")
    selector_alternatives = event.get("selector_alternatives") or []
    if isinstance(selector_alternatives, str):
        selector_alternatives = [selector_alternatives]
    interaction = detect_interaction_type(event)
    element_tag = (event.get("element_tag") or "").lower()
    label = event.get("field_label", "")
    element_name = event.get("element_name", "")
    element_href = event.get("element_href", "")
    element_aria_label = event.get("element_aria_label", "")
    element_text = (event.get("element_text") or "").strip()[:50]
    element_testid = (event.get("element_testid") or event.get("data-testid") or "").strip()
    element_placeholder = (event.get("element_placeholder") or event.get("placeholder") or "").strip()[:80]

    config = {"interaction": interaction}
    alternatives = list(selector_alternatives)
    # Priorité 1 : data-testid en tête des alternatives (Playwright recommande pour la résilience)
    if element_testid:
        testid_sel = f"[data-testid=\"{element_testid.replace(chr(34), '')}\"]"
        if testid_sel not in alternatives:
            alternatives.insert(0, testid_sel)
    else:
        for alt in selector_alternatives:
            if alt and isinstance(alt, str) and "data-testid" in alt:
                if alt not in alternatives:
                    alternatives.insert(0, alt)
                break
    primary_selector = selector

    # --- IDs dynamiques PrestaShop (#f-{name}_{chiffres}) ---
    prestashop_match = re.match(r"#f-([a-zA-Z_]+)_(\d+)(-\d+)?", selector)
    if prestashop_match:
        field_base_name = prestashop_match.group(1)
        suffix = prestashop_match.group(3) or ""
        if element_tag == "input":
            primary_selector = f"input[id^='f-{field_base_name}']"
            if suffix:
                primary_selector = f"input[id^='f-{field_base_name}'][id$='{suffix}']"
            alternatives.extend([f"input[name='{field_base_name}']", f"input[name*='{field_base_name}']"])
        elif element_tag == "select":
            primary_selector = f"select[id^='f-{field_base_name}']"
            alternatives.extend([f"select[name='{field_base_name}']", f"select[name*='{field_base_name}']"])
        elif element_tag == "textarea":
            primary_selector = f"textarea[id^='f-{field_base_name}']"
            alternatives.append(f"textarea[name='{field_base_name}']")

    # --- Chrono Relais (#bt868BQ, #bt9350W, etc.) - utiliser name ---
    elif (field_name == "chronorelais" or re.match(r"#bt[a-zA-Z0-9]+$", selector or "")) and element_tag == "input":
        primary_selector = "input[name='chronorelaisSelect']"
        value = event.get("value", "")
        if value:
            alternatives.append(f"input[name='chronorelaisSelect'][value='{value.replace(chr(39), '')}']")  # #140 escape quotes
        alternatives.append(selector)

    # --- Autres IDs dynamiques (#xxx_12345 ou #xxx-12345) ---
    elif re.search(r"#[\w-]+[-_]\d{3,}", selector):
        match = re.match(r"#([\w-]+)[-_]\d+", selector)
        if match:
            prefix = match.group(1)
            if element_tag:
                primary_selector = f"{element_tag}[id^='{prefix}']"
            else:
                primary_selector = f"[id^='{prefix}']"
            if element_name:
                alternatives.append(f"{element_tag or '*'}[name='{element_name}']")

    # --- Priorité name (formulaires ET boutons : confirm-addresses, confirmDeliveryOption) ---
    elif element_name and element_tag:
        primary_selector = f"{element_tag}[name='{element_name}']"
        alternatives.append(f"{element_tag}[name*='{element_name}']")
        if selector and selector not in alternatives:
            alternatives.append(selector)

    # --- aria-label ---
    elif element_aria_label:
        esc_aria = _escape_selector_text(element_aria_label)
        primary_selector = f"[aria-label='{esc_aria}']"
        if element_tag:
            alternatives.append(f"{element_tag}[aria-label*='{_escape_selector_text(element_aria_label[:30])}']")

    # --- Boutons/liens : préférer :has-text() si class-only trop générique ---
    elif _is_generic_class_selector(selector) and element_text and len(element_text) >= 2:
        esc = _escape_selector_text(element_text[:40])
        primary_selector = f"{element_tag or 'button'}:has-text(\"{esc}\")"
        if element_tag == "a" and element_href:
            try:
                path = urlparse(element_href).path.strip("/").split("/")[-1] or ""
                if path:
                    alternatives.append(f"a[href*='{path}']")
            except (ValueError, AttributeError):
                pass
        alternatives.append(selector)

    # --- Liens avec href (ignorer href="#" qui resout en page courante) ---
    elif element_tag == "a" and element_href:
        raw = (element_href or "").strip()
        if raw and not raw.endswith("#") and not raw.startswith("javascript:"):
            try:
                path = urlparse(element_href).path.strip("/").split("/")[-1] or ""
                if path and len(path) > 4:
                    primary_selector = f"a[href*='{path}']"
            except (ValueError, AttributeError):
                pass
        if element_text:
            esc = _escape_selector_text(element_text[:40])
            alternatives.append(f"a:has-text(\"{esc}\")")
        alternatives.append(selector)

    # --- Conserver selector_alternatives de l'événement ---
    for alt in selector_alternatives:
        if alt and alt not in alternatives and alt != primary_selector:
            alternatives.append(alt)

    # Priorité Playwright : data-testid comme sélecteur principal quand disponible (résilience)
    if element_testid:
        testid_sel = f"[data-testid=\"{element_testid.replace(chr(34), '')}\"]"
        if primary_selector != testid_sel:
            if primary_selector and primary_selector not in alternatives:
                alternatives.insert(0, primary_selector)
            primary_selector = testid_sel

    if label and element_tag:
        clean_label = label.split("\n")[0][:30].strip()
        if clean_label:
            for cand in [f"{element_tag}[aria-label*='{clean_label}']",
                         f"label:has-text('{clean_label}') + {element_tag}",
                         f"{element_tag}[placeholder*='{clean_label}']"]:
                if cand not in alternatives:
                    alternatives.append(cand)
    if element_placeholder and element_tag:
        esc_ph = element_placeholder.replace("\\", "\\\\").replace("'", "\\'")[:50]
        cand = f"{element_tag}[placeholder*='{esc_ph}']"
        if cand not in alternatives:
            alternatives.append(cand)

    config["selector"] = primary_selector
    if alternatives:
        if selector != primary_selector and selector not in alternatives:
            alternatives.append(selector)
        config["selector_alt"] = list(dict.fromkeys(alternatives))[:5]

    if interaction in ("input", "type", "fill"):
        _digits_keywords = ("card", "cvv", "phone", "zip", "telephone", "tel", "postal", "code_postal", "carte")
        config["verify_as"] = "digits_only" if any(k in _normalize_text(field_name) for k in _digits_keywords) else "text"
    if interaction == "button" or field_name == "chronorelais":
        config["execute_in_order"] = True
        config["wait_after"] = 2.0
    if field_name == "chronorelais":
        config["interaction"] = "button"
    # Boutons optionnels (cookies, bannière) : ne pas faire échouer si absents
    opt_keywords = ("cookie", "banner", "accept", "fermer", "close", "consent", "gdpr")
    if interaction == "button" and any(k in field_name.lower() for k in opt_keywords):
        config["skip_if_not_found"] = True
    # Boutons modaux / popup : attendre que le conteneur soit visible avant de cliquer
    modal_keywords = ("modal", "popup", "dialog", "fermer", "close")
    if interaction == "button" and any(k in field_name.lower() for k in modal_keywords):
        if "wait_for_selector_before" not in config:
            config["wait_for_selector_before"] = "div.modal.show, [role='dialog'], .popup, .modal-open"

    return config


def _default_checkout_methods() -> Dict:
    """Bloc checkout_methods minimal (guest par défaut)."""
    return {
        "guest": {
            "description": "Mode invité, remplissage manuel du formulaire",
            "target_phase": "",
            "steps": []
        }
    }


def _default_payment_methods(phases: List[Dict], events: Optional[List[Dict]] = None, all_events: Optional[List[Dict]] = None) -> Dict:
    """Bloc payment_methods ; détecte PSP depuis iframes et méthodes de paiement depuis les events."""
    payment_phase = next((p["name"] for p in phases if "payment" in p["name"].lower() or "phase_5" in p["name"]), None)

    # Scanner tous les events pour détecter les méthodes de paiement utilisées
    scan_events = all_events or events or []
    detected_psp = None
    detected_methods = set()

    _payment_iframe_patterns = {
        "paypal": re.compile(r"paypal\.com", re.IGNORECASE),
        "stripe": re.compile(r"stripe\.com", re.IGNORECASE),
        "adyen": re.compile(r"adyen\.com", re.IGNORECASE),
        "mollie": re.compile(r"mollie\.(com|nl)", re.IGNORECASE),
        "braintree": re.compile(r"braintree", re.IGNORECASE),
        "klarna": re.compile(r"klarna", re.IGNORECASE),
    }

    for ev in scan_events:
        ev_type = ev.get("type", "")
        # Depuis iframe_detected
        if ev_type == "iframe_detected":
            if ev.get("detected_psp"):
                detected_psp = ev["detected_psp"]
            iframe_src = (ev.get("iframe_src") or "").lower()
            for method, pattern in _payment_iframe_patterns.items():
                if pattern.search(iframe_src):
                    detected_methods.add(method)
        # Depuis clics sur boutons de paiement (texte ou class contenant paypal, stripe, etc.)
        if ev_type == "click":
            el_text = (ev.get("element_text") or "").lower()
            el_class = (ev.get("element_classes") or "").lower()
            el_href = (ev.get("element_href") or "").lower()
            combined = el_text + " " + el_class + " " + el_href
            for method in ("paypal", "stripe", "klarna", "apple_pay", "google_pay"):
                if method.replace("_", "") in combined.replace(" ", "").replace("-", ""):
                    detected_methods.add(method)
        # Depuis popup_opened
        if ev_type == "popup_opened":
            popup_url = (ev.get("url") or "").lower()
            for method, pattern in _payment_iframe_patterns.items():
                if pattern.search(popup_url):
                    detected_methods.add(method)

    if not payment_phase and not detected_methods:
        return {}

    result = {}

    # Méthode carte si PSP détecté ou phase paiement présente
    if payment_phase:
        result["card"] = {
            "description": f"Carte bancaire ({detected_psp})" if detected_psp else "Carte bancaire (générique)",
            "target_phase": payment_phase,
            "steps": []
        }
        if detected_psp:
            result["card"]["_detected_psp"] = detected_psp
            result["card"]["_psp_iframe"] = True

    # Ajouter les méthodes détectées depuis iframes/clics
    for method in sorted(detected_methods):
        if method == "paypal" and "paypal" not in result:
            result["paypal"] = {
                "description": "PayPal (détecté automatiquement)",
                "target_phase": payment_phase or "",
                "steps": [],
                "_auto_detected": True
            }
        elif method == "klarna" and "klarna" not in result:
            result["klarna"] = {
                "description": "Klarna (détecté automatiquement)",
                "target_phase": payment_phase or "",
                "steps": [],
                "_auto_detected": True
            }

    return result


def _dedup_click_events(events: List[Dict]) -> List[Dict]:
    """Déduplique les clics consécutifs sur le même sélecteur dans une fenêtre de 200ms.
    Garde l'événement avec le plus d'informations (computed_styles, parent_path)."""
    if not events or len(events) < 2:
        return events
    result = []
    i = 0
    while i < len(events):
        ev = events[i]
        if ev.get("type") == "click" and i + 1 < len(events):
            next_ev = events[i + 1]
            if (next_ev.get("type") == "click"
                    and ev.get("selector") == next_ev.get("selector")
                    and abs((next_ev.get("timestamp", 0) or 0) - (ev.get("timestamp", 0) or 0)) < 200):
                # Garder celui avec le plus d'infos
                ev_score = sum(1 for k in ("computed_styles", "parent_path", "element_classes", "dom_path") if ev.get(k))
                next_score = sum(1 for k in ("computed_styles", "parent_path", "element_classes", "dom_path") if next_ev.get(k))
                result.append(next_ev if next_score > ev_score else ev)
                i += 2
                continue
        result.append(ev)
        i += 1
    return result


def _simplify_checkbox_toggles(events: List[Dict]) -> List[Dict]:
    """Quand un click suivi d'un change dans 500ms visent le même checkbox,
    ne garder que le change (qui porte la value)."""
    if not events or len(events) < 2:
        return events
    result = []
    i = 0
    while i < len(events):
        ev = events[i]
        if (ev.get("type") == "click"
                and i + 1 < len(events)
                and events[i + 1].get("type") == "change"
                and ev.get("selector") == events[i + 1].get("selector")
                and abs((events[i + 1].get("timestamp", 0) or 0) - (ev.get("timestamp", 0) or 0)) < 500
                and (events[i + 1].get("element_type", "") or "").lower() == "checkbox"):
            result.append(events[i + 1])
            i += 2
            continue
        result.append(ev)
        i += 1
    return result


def _build_field_values_lookup(events: List[Dict]) -> Dict[str, Dict]:
    """Construit un lookup selector → {value, field_name} depuis les événements blur/input."""
    lookup = {}
    for ev in events:
        ev_type = ev.get("type", "")
        selector = ev.get("selector", "")
        if not selector:
            continue
        value = ev.get("final_value") or ev.get("value_entered") or ev.get("selected_value") or ""
        if ev_type in ("blur", "input", "change", "select") and value:
            # Identifier le field_name via FIELD_MAPPING_PATTERNS
            label = ev.get("field_label", "") or ""
            element_name = ev.get("element_name", "") or ""
            mapped = map_field_name(label, selector, ev.get("element_tag", ""), element_name)
            lookup[selector] = {"value": value, "field_name": mapped}
    return lookup


def detect_site_type(events: List[Dict], url: str) -> str:
    """Détecte le type de site (donation, ecommerce, subscription, generic)."""
    url_lower = (url or "").lower()
    all_text = url_lower
    for ev in events:
        all_text += " " + (ev.get("field_label", "") or "").lower()
        all_text += " " + (ev.get("element_text", "") or "").lower()
        all_text += " " + (ev.get("page_url", "") or "").lower()

    donation_patterns = (
        "donat", "funding", "fundrais", "crowdfund", "gofundme", "gogetfunding",
        "tipee", "patreon", "ko-fi", "buymeacoffee", "don ", "faire un don",
    )
    ecommerce_patterns = (
        "cart", "panier", "basket", "checkout", "shipping", "livraison",
        "product", "produit", "shop", "boutique", "add to cart",
    )
    subscription_patterns = (
        "subscri", "abonne", "membership", "plan", "pricing", "monthly",
    )

    donation_score = sum(1 for p in donation_patterns if p in all_text)
    ecommerce_score = sum(1 for p in ecommerce_patterns if p in all_text)
    subscription_score = sum(1 for p in subscription_patterns if p in all_text)

    if donation_score >= 2 or (donation_score >= 1 and ecommerce_score == 0):
        return "donation"
    if subscription_score >= 2:
        return "subscription"
    if ecommerce_score >= 2:
        return "ecommerce"
    return "generic"


def generate_site_config(data: Dict, phases: List[Dict], defaults: Dict, site_name: str) -> Dict:
    """Génère le site_config.json complet. Détection plateforme (PrestaShop, WooCommerce, Shopify) pour fallbacks.

    TODO #151: Cette fonction (323 lignes) devrait etre refactoree en sous-fonctions:
    _build_config_skeleton(), _build_phases(), _build_steps(), _apply_platform_templates()
    """

    # Guard: session vide (#131)
    all_raw_events = data.get("events", data.get("automated_actions", []))
    if not all_raw_events:
        logger.warning("Session vide, aucun event capture — config minimaliste generee")
        return {
            "site_name": site_name,
            "start_url": data.get("start_url", ""),
            "selectors": {},
            "injection_phases": {},
            "_metadata": {"warning": "Session vide — aucun evenement capture"}
        }

    # Pré-traitement: dédup clics + simplification checkbox toggles dans chaque phase
    for phase in phases:
        phase_events = phase.get("events", [])
        phase["events"] = _simplify_checkbox_toggles(_dedup_click_events(phase_events))

    # Construire le lookup de valeurs saisies (blur/input → selector → value/field_name)
    _field_values = _build_field_values_lookup(all_raw_events)

    # Détecter le type de site pour adapter les defaults
    site_type = detect_site_type(all_raw_events, data.get("start_url", ""))

    # Extraire le domaine
    start_url = data.get("start_url", "")
    domain = urlparse(start_url).netloc.replace("www.", "") if start_url else site_name
    
    platform_templates = load_platform_templates()
    platform = detect_platform(data, platform_templates)
    
    exec_settings = dict(defaults["execution_settings"])
    if "error_handlers" not in exec_settings:
        exec_settings["error_handlers"] = []
    if "pre_purchase_wait" not in exec_settings:
        exec_settings["pre_purchase_wait"] = {"enabled": False, "wait_for_selector": "", "check_interval_seconds": 2, "timeout_seconds": 300}
    # Blocs optionnels depuis engine_defaults (field_transforms, error_handlers, challenge_detection)
    engine_defaults = defaults.get("_engine_defaults") or {}
    if engine_defaults.get("error_handlers") and not exec_settings.get("error_handlers"):
        exec_settings["error_handlers"] = list(engine_defaults["error_handlers"])
    if engine_defaults.get("challenge_detection") and "challenge_detection" not in exec_settings:
        exec_settings["challenge_detection"] = dict(engine_defaults["challenge_detection"])

    config = {
        "config_version": "1.0",
        "_generated_by": "auto_to_site_config.py",
        "_generated_at": datetime.now().isoformat(),
        "_source_file": data.get("_source_file", ""),
        
        "domains": [domain],
        "speed_profile": defaults["speed_profile"],
        "settings": dict(defaults.get("settings") or {}),
        "human_behavior": defaults["human_behavior"],
        "retry": defaults["retry"],
        "execution_settings": exec_settings,
        "engine_settings": defaults["engine_settings"],
        
        "phases_order": [],
        "injection_phases": {},
        "checkboxes": {},
        "selectors": {},
        "checkout_methods": _default_checkout_methods(),
        "shipping_methods": {},
        "payment_methods": _default_payment_methods(phases, data.get("events"), all_raw_events),
        "field_transforms": {},
    }

    # Adapter les defaults selon le type de site
    if site_type != "ecommerce":
        settings = config["settings"]
        # Retirer les préférences e-commerce inadaptées
        for key in ("shipping_method_preference", "payment_method_preference"):
            settings.pop(key, None)
        if site_type == "donation":
            settings["checkout_method_preference"] = "guest"
        # Désactiver cart_verification pour les sites non e-commerce
        if "cart_verification" in exec_settings:
            exec_settings["cart_verification"]["enabled"] = False
    config["_site_type"] = site_type
    
    # Générer les phases et sélecteurs
    used_field_names = set()
    # Patterns cookies depuis platform_templates (section 37)
    cookie_patterns_sel = None
    cookie_patterns_txt = None
    autocomplete_fields_set = set()
    if platform_templates:
        generic = platform_templates.get("generic", {})
        cookie_list = generic.get("cookie_consent_selectors")
        if cookie_list and isinstance(cookie_list, list):
            cookie_patterns_sel = [s for s in cookie_list if isinstance(s, str) and not s.startswith("_")]
        # Section 38 : champs typiquement autocomplete (attente après fill pour dropdown navigateur)
        for name in generic.get("autocomplete_fields") or []:
            if isinstance(name, str) and not name.startswith("_"):
                autocomplete_fields_set.add(name)
        if platform:
            for name in platform_templates.get(platform, {}).get("autocomplete_fields") or []:
                if isinstance(name, str) and not name.startswith("_"):
                    autocomplete_fields_set.add(name)
    
    # Construire le mapping selector → address_context depuis form_scan (#22)
    _address_context_map = {}  # selector -> 'shipping' | 'billing'
    _address_field_types = {'address', 'address_2', 'first_name', 'last_name', 'city', 'zip_code', 'country', 'state', 'phone'}
    all_events = data.get("events", data.get("automated_actions", []))
    for evt in all_events:
        if evt.get("type") == "form_scan":
            for field in evt.get("fields", []):
                ctx = field.get("address_context", "")
                sel = field.get("selector", "")
                if ctx and sel:
                    _address_context_map[sel] = ctx

    for phase_idx, phase in enumerate(phases):
        phase_name = phase["name"]
        config["phases_order"].append(phase_name)
        config["injection_phases"][phase_name] = []
        events_list = phase.get("events", [])
        
        # Section 37 : détecter le premier clic bannière cookies en phase 1 et le générer comme step accept_cookies (avant add_to_cart)
        cookie_consent_event_index = None
        if phase_idx == 0 and events_list:
            for idx, ev in enumerate(events_list):
                if is_cookie_consent_event(ev, cookie_patterns_sel, cookie_patterns_txt):
                    cookie_consent_event_index = idx
                    break
        if cookie_consent_event_index is not None and "accept_cookies" not in used_field_names:
            cookie_event = events_list[cookie_consent_event_index]
            selector_config = generate_selector_config(cookie_event, "accept_cookies")
            selector_config["skip_if_not_found"] = True
            selector_config["wait_after"] = selector_config.get("wait_after", 1.0)
            config["injection_phases"][phase_name].append("accept_cookies")
            config["selectors"]["accept_cookies"] = selector_config
            used_field_names.add("accept_cookies")
        
        for ev_idx, event in enumerate(events_list):
            # Ignorer l'événement déjà utilisé comme accept_cookies (section 37)
            if phase_idx == 0 and cookie_consent_event_index is not None and ev_idx == cookie_consent_event_index:
                continue
            event_type = event.get("type", "")

            # Ignorer les navigations et autres événements non-actionnables
            if event_type not in ("click", "input"):
                continue

            # Filtrer les clics cookie consent/GDPR parasites dans toutes les phases (#47)
            if event_type == "click" and phase_idx > 0 and is_cookie_consent_event(event, cookie_patterns_sel, cookie_patterns_txt):
                continue
            
            # Déterminer le nom du champ
            label = event.get("field_label", "") or event.get("element_text", "") or ""
            selector = event.get("selector", "")
            element_tag = event.get("element_tag", "")
            element_name = event.get("element_name", "")

            field_name = map_field_name(label, selector, element_tag, element_name)

            # Suffixer shipping/billing si le champ est une adresse avec contexte (#22)
            if field_name in _address_field_types and selector in _address_context_map:
                ctx = _address_context_map[selector]
                field_name = f"{field_name}_{ctx}"

            # Classification smart des boutons (#21) : nommage sémantique des clics
            if event_type == "click":
                btn_class = classify_button_click(event)
                if btn_class and (field_name in ("field_unknown", "button", "a") or field_name.startswith("btn")):
                    field_name = btn_class

            # Fusion Chrono Relais : garder seulement le premier (#bt868BQ, #bt9350W, etc.)
            if field_name == "chronorelais" and "chronorelais" in used_field_names:
                continue
            
            # Éviter les doublons
            original_name = field_name
            counter = 1
            while field_name in used_field_names:
                counter += 1
                candidate = f"{original_name}_{counter}"
                # Avoid collision with standard field names
                if candidate in FIELD_MAPPING_PATTERNS:
                    field_name = f"{original_name}_extra_{counter}"
                else:
                    field_name = candidate
            used_field_names.add(field_name)
            
            # Ajouter à la phase
            config["injection_phases"][phase_name].append(field_name)
            
            # Générer la config du sélecteur
            selector_config = generate_selector_config(event, field_name)
            
            # Enrichir avec _example_value si disponible (valeur saisie pendant l'enregistrement)
            example_value = event.get("value_entered") or event.get("new_value") or event.get("selected_text")
            if example_value and isinstance(example_value, str) and example_value != "***":
                selector_config["_example_value"] = example_value[:100]

            # Enrichir avec field_mapping et value depuis blur/input (amélioration 8)
            if selector in _field_values and selector_config.get("interaction") == "input":
                fv = _field_values[selector]
                mapped_name = fv.get("field_name", "")
                if mapped_name and mapped_name not in ("field_unknown", "donation_message"):
                    selector_config["field_mapping"] = mapped_name
                    selector_config["value"] = "{{" + mapped_name + "}}"
                if not example_value and fv.get("value"):
                    selector_config["_example_value"] = str(fv["value"])[:100]

            # Checkbox ou selector normal ?
            if is_checkbox_field(event):
                config["checkboxes"][field_name] = {
                    "selector": selector_config["selector"],
                    "wait_after": 0.5,
                    "verification_method": "visual"
                }
            else:
                # Section 38 : champs autocomplete (attente plus longue après fill pour suggestions)
                if field_name in autocomplete_fields_set:
                    selector_config["autocomplete_aware"] = True
                # Stocker le timestamp de l'event pour wait_for_selector intelligente (#23)
                event_ts = event.get("timestamp", 0)
                if event_ts:
                    selector_config["_event_timestamp"] = event_ts
                config["selectors"][field_name] = selector_config
    
    # Réordonnancement champs par position DOM (#50)
    # Utiliser form_scan (ordre DOM = haut→bas) pour réordonner les steps d'input
    form_scan_order = {}  # selector -> index dans le DOM
    all_events = data.get("events", data.get("automated_actions", []))
    for evt in all_events:
        if evt.get("type") == "form_scan":
            for idx, field in enumerate(evt.get("fields", [])):
                sel = field.get("selector", "")
                name = field.get("name", "")
                if sel and sel not in form_scan_order:
                    form_scan_order[sel] = idx
                if name and name not in form_scan_order:
                    form_scan_order[name] = idx

    if form_scan_order:
        for phase_name in config["phases_order"]:
            step_names = config["injection_phases"].get(phase_name, [])
            if len(step_names) < 2:
                continue
            # Séparer boutons (garder en fin) et champs (réordonner)
            buttons = []
            fields = []
            for sn in step_names:
                sel_cfg = config["selectors"].get(sn, {})
                if sel_cfg.get("interaction") == "button":
                    buttons.append(sn)
                else:
                    fields.append(sn)
            # Réordonner les fields selon le form_scan (DOM order)
            def dom_sort_key(field_name):
                sel_cfg = config["selectors"].get(field_name, {})
                sel = sel_cfg.get("selector", "")
                if sel in form_scan_order:
                    return form_scan_order[sel]
                if field_name in form_scan_order:
                    return form_scan_order[field_name]
                return 9999  # Pas trouvé → garder en fin
            fields.sort(key=dom_sort_key)
            config["injection_phases"][phase_name] = fields + buttons

    # wait_for_selector intelligente (#23) : analyser les gaps temporels entre steps
    # Si gap >2s entre deux actions, remplacer wait_after fixe par wait_for_selector
    for phase_name in config["phases_order"]:
        step_names = config["injection_phases"].get(phase_name, [])
        if len(step_names) < 2:
            continue
        # Reconstruire les timestamps des events correspondant aux steps
        for i in range(len(step_names) - 1):
            current_name = step_names[i]
            next_name = step_names[i + 1]
            current_sel = config["selectors"].get(current_name, {})
            next_sel = config["selectors"].get(next_name, {})
            ts_current = current_sel.get("_event_timestamp", 0)
            ts_next = next_sel.get("_event_timestamp", 0)
            if ts_current and ts_next:
                delta = abs(ts_next - ts_current)
                if delta > 1e12:
                    delta = delta / 1000.0
                # Gap >2s → wait_for_selector au lieu de wait_after fixe
                if delta > 2.0 and current_sel.get("interaction") == "button":
                    next_selector = next_sel.get("selector", "")
                    if next_selector and "wait_for_selector_after" not in current_sel:
                        current_sel["wait_for_selector_after"] = next_selector
                        # Retirer wait_after fixe si wait_for_selector est plus intelligent
                        if "wait_after" in current_sel and current_sel["wait_after"] <= 2.0:
                            del current_sel["wait_after"]

    if platform:
        config["_platform"] = platform
        template = platform_templates.get(platform, {})
        if not config["phases_order"] and template.get("phases_order_fallback"):
            config["phases_order"] = list(template["phases_order_fallback"])
        # Merger les templates plateforme (cart_verification, confirmation_selectors) comme fallbacks
        if template.get("cart_verification"):
            cv = config["execution_settings"].get("cart_verification") or {}
            if not isinstance(cv, dict):
                cv = {}
            for k, v in template["cart_verification"].items():
                if k.startswith("_"):
                    continue
                if k not in cv or not cv[k]:
                    cv[k] = v
            config["execution_settings"]["cart_verification"] = cv
        if template.get("confirmation_selectors"):
            final_wait = config["execution_settings"].get("final_phase_wait") or {}
            existing = final_wait.get("confirmation_selectors") or []
            if not existing:
                final_wait["confirmation_selectors"] = list(template["confirmation_selectors"])
                config["execution_settings"]["final_phase_wait"] = final_wait
            else:
                # Enrichir avec les sélecteurs du template sans doublons
                extra = [s for s in template["confirmation_selectors"] if s not in existing]
                if extra:
                    final_wait["confirmation_selectors"] = existing + extra
                    config["execution_settings"]["final_phase_wait"] = final_wait

    # Fingerprint DOM : hash de la structure pour détecter les changements de site (#14)
    import hashlib
    dom_elements = []
    for evt in all_events:
        if evt.get("type") == "form_scan":
            for field in evt.get("fields", []):
                dom_elements.append(f"{field.get('element_tag', '')}:{field.get('name', '')}:{field.get('type', '')}")
    if dom_elements:
        dom_fingerprint = hashlib.sha256("|".join(sorted(set(dom_elements))).encode()).hexdigest()[:16]
        config["_dom_fingerprint"] = dom_fingerprint
        config["_dom_field_count"] = len(set(dom_elements))

    return config


def migrate_site_config_to_defaults(config: Dict, defaults: Dict) -> Dict:
    """
    Migration optionnelle : ajoute les clés manquantes depuis les valeurs par défaut
    (settings, checkout_methods, shipping_methods, payment_methods, field_transforms,
    execution_settings.error_handlers, execution_settings.pre_purchase_wait).
    Ne modifie pas les clés déjà présentes.
    """
    if "settings" not in config or config["settings"] is None:
        config["settings"] = {}
    if "checkout_methods" not in config or not config["checkout_methods"]:
        config["checkout_methods"] = _default_checkout_methods()
    if "shipping_methods" not in config or config["shipping_methods"] is None:
        config["shipping_methods"] = {}
    if "payment_methods" not in config or not config["payment_methods"]:
        config["payment_methods"] = _default_payment_methods([])
    if "field_transforms" not in config or config["field_transforms"] is None:
        config["field_transforms"] = {}
    exec_settings = config.get("execution_settings") or {}
    def_exec = defaults.get("execution_settings") or {}
    # Paramètres de phase et de confirmation : inclure systématiquement s'ils manquent
    for key in ("phase_ready_timeout_ms", "phase_element_wait_ms", "phase_5_ready_timeout_ms",
                "phase_5_iframe_wait_selector", "phase_5_skip_reload", "phase_5_initial_wait_sec"):
        if key not in exec_settings and key in def_exec:
            exec_settings[key] = def_exec[key]
    if "final_phase_wait" not in exec_settings:
        exec_settings["final_phase_wait"] = def_exec.get("final_phase_wait", {
            "enabled": True, "wait_seconds": 8, "network_idle_timeout_ms": 15000,
            "confirmation_timeout_ms": 12000,
            "confirmation_selectors": [
                "[class*='confirmation']", "[class*='success']",
                "[class*='thank-you']", "[class*='order-complete']"
            ]
        })
    if "error_handlers" not in exec_settings:
        exec_settings["error_handlers"] = []
    if "pre_purchase_wait" not in exec_settings:
        exec_settings["pre_purchase_wait"] = def_exec.get("pre_purchase_wait", {"enabled": False, "wait_for_selector": "", "check_interval_seconds": 2, "timeout_seconds": 300})
    config["execution_settings"] = exec_settings
    return config


def validate_urls_and_domains(config: Dict, source_url: str) -> List[str]:
    """
    Vérifie la cohérence entre les domaines du config et l'URL source (plan §53).
    Chaque domaine doit être le domaine de l'URL, un sous-domaine ou un domaine parent.
    Retourne une liste de messages d'erreur (vide si OK).
    """
    messages = []
    if not source_url or not source_url.startswith(("http://", "https://")):
        return messages
    try:
        parsed = urlparse(source_url)
        host = (parsed.netloc or "").lower().strip()
        if not host:
            return messages
        host = host.split(":")[0]
        if host.startswith("www."):
            host_no_www = host[4:]
        else:
            host_no_www = host
        domains = config.get("domains") or []
        for d in domains:
            d_clean = (d or "").lower().strip().split(":")[0]
            if not d_clean:
                continue
            if d_clean.startswith("www."):
                d_clean = d_clean[4:]
            if host == d_clean or host_no_www == d_clean:
                continue
            if host.endswith("." + d_clean) or host_no_www.endswith("." + d_clean):
                continue
            if d_clean.endswith("." + host) or d_clean.endswith("." + host_no_www):
                continue
            messages.append(f"Domaine '{d}' incohérent avec l'URL source (host: {host})")
    except (ValueError, AttributeError):
        pass
    return messages


def validate_site_config(config: Dict, strict: bool = False, source_url: Optional[str] = None) -> Tuple[bool, int, List[str]]:
    """
    Valide la structure d'un site_config généré (compatibilité injection_engine / checkout_phases).
    Retourne (ok, score, messages).
    score: 0-100. strict=True => échoue si score < 100.
    Si source_url est fourni, vérifie la cohérence domaines/URL (plan §53).
    """
    required = ["domains", "phases_order", "injection_phases", "selectors", "execution_settings", "retry"]
    optional = ["config_version", "human_behavior", "engine_settings", "checkboxes", "shipping_methods", "checkout_methods", "payment_methods", "settings", "field_transforms", "final_phase_wait"]
    messages = []
    score = 100
    for key in required:
        if key not in config or config[key] is None:
            messages.append(f"Manquant (obligatoire): {key}")
            score -= 15
        elif key == "phases_order" and not config[key]:
            messages.append("phases_order vide")
            score -= 10
        elif key == "selectors" and not config[key]:
            messages.append("selectors vide")
            score -= 10
    # Validation des selectors : chaque entrée doit avoir selector et interaction (exécutable par injection_engine)
    for name, sel in (config.get("selectors") or {}).items():
        if not isinstance(sel, dict):
            messages.append(f"selectors.{name}: doit être un objet")
            score -= 2
            continue
        if not sel.get("selector"):
            messages.append(f"selectors.{name}: manque 'selector'")
            score -= 2
        if not sel.get("interaction"):
            messages.append(f"selectors.{name}: manque 'interaction'")
            score -= 2
    # Cohérence phases_order / injection_phases (compatibilité checkout_phases)
    phases_order = config.get("phases_order") or []
    injection_phases = config.get("injection_phases") or {}
    for p in phases_order:
        if p not in injection_phases:
            messages.append(f"Phase '{p}' dans phases_order absente de injection_phases")
            score -= 3
    for p in injection_phases:
        if p not in phases_order:
            messages.append(f"Phase '{p}' dans injection_phases absente de phases_order")
            score -= 3
    # Blocs recommandés pour un site.json fonctionnel
    for key in ("checkout_methods", "payment_methods", "shipping_methods"):
        if key not in config or config[key] is None:
            score -= 1
    for key in optional:
        if key not in config and key not in ("checkout_methods", "payment_methods", "shipping_methods"):
            score -= 2
    # Cohérence URLs / domaines (plan §53)
    if source_url:
        url_msgs = validate_urls_and_domains(config, source_url)
        for m in url_msgs:
            messages.append(m)
            score -= 2
    score = max(0, min(100, score))
    ok = score == 100 if strict else score >= 70
    return (ok, score, messages)


# ========== VALIDATION LIVE DES SELECTEURS (Sprint 3 Phase 2.6) ==========
def validate_selectors_on_page(page, config: Dict) -> Dict:
    """
    Valide chaque selecteur du config sur une page Playwright vivante.

    Pour chaque selecteur dans config["selectors"], teste sa presence sur la page :
    - count == 0 : "missing"
    - count == 1 : "ok"
    - count > 1  : "ambiguous"

    Pour les selecteurs manquants, tente des alternatives :
    - Si le selecteur contient un #id, essaye [name="id_value"]
    - Si des selector_alt existent, les teste un par un
    - Si le selecteur est un attribut CSS specifique, essaye un selecteur plus generique

    Retourne un dict avec total, found, missing, ambiguous, score, details, alternatives.
    """
    selectors = config.get("selectors", {})
    total = len(selectors)
    found = 0
    missing = 0
    ambiguous = 0
    details = []
    alternatives = []

    if total == 0:
        return {
            "total": 0, "found": 0, "missing": 0, "ambiguous": 0,
            "score": 100.0, "details": [], "alternatives": []
        }

    for field_name, sel_config in selectors.items():
        if not isinstance(sel_config, dict):
            continue

        selector = sel_config.get("selector", "")
        if not selector:
            details.append({"field": field_name, "selector": "", "status": "missing", "count": 0})
            missing += 1
            continue

        # --- Tester le selecteur principal ---
        count = _safe_query_count(page, selector)

        if count == 1:
            found += 1
            details.append({"field": field_name, "selector": selector, "status": "ok", "count": 1})
            continue
        elif count > 1:
            ambiguous += 1
            details.append({"field": field_name, "selector": selector, "status": "ambiguous", "count": count})
            continue

        # count == 0 : selecteur manquant, tenter les alternatives
        alt_found = False

        # 1. Essayer les selector_alt du config
        for alt_sel in sel_config.get("selector_alt", []):
            if not alt_sel or not isinstance(alt_sel, str):
                continue
            alt_count = _safe_query_count(page, alt_sel)
            if alt_count == 1:
                alternatives.append({
                    "field": field_name,
                    "original": selector,
                    "alternative": alt_sel,
                    "source": "selector_alt"
                })
                alt_found = True
                break
            elif alt_count > 1:
                # Ambigue mais existe : on le note quand meme
                alternatives.append({
                    "field": field_name,
                    "original": selector,
                    "alternative": alt_sel,
                    "source": "selector_alt",
                    "note": f"ambiguous ({alt_count} matches)"
                })

        # 2. Si le selecteur contient un #id, essayer [name="id_value"]
        if not alt_found:
            id_match = re.search(r'#([a-zA-Z0-9_-]+)', selector)
            if id_match:
                id_value = id_match.group(1)
                name_sel = f'[name="{id_value}"]'
                alt_count = _safe_query_count(page, name_sel)
                if alt_count >= 1:
                    alternatives.append({
                        "field": field_name,
                        "original": selector,
                        "alternative": name_sel,
                        "source": "id_to_name"
                    })
                    alt_found = True

        # 3. Essayer un selecteur plus generique (tag seul avec attribut partiel)
        if not alt_found:
            # Ex: input[id^='f-email'] -> input[id*='email']
            attr_match = re.match(r"^(\w+)\[(\w+)[~|^$*]?=['\"]([^'\"]+)['\"]\]", selector)
            if attr_match:
                tag = attr_match.group(1)
                attr_name = attr_match.group(2)
                attr_val = attr_match.group(3)
                # Extraire la partie significative (sans prefixe numerique)
                clean_val = re.sub(r'^(f-|field-?|input-?)', '', attr_val)
                if clean_val and len(clean_val) >= 3:
                    generic_sel = f"{tag}[{attr_name}*='{clean_val}']"
                    alt_count = _safe_query_count(page, generic_sel)
                    if alt_count >= 1:
                        alternatives.append({
                            "field": field_name,
                            "original": selector,
                            "alternative": generic_sel,
                            "source": "generic_attr"
                        })
                        alt_found = True

        if alt_found:
            found += 1
            details.append({
                "field": field_name, "selector": selector,
                "status": "missing_but_alt_found", "count": 0
            })
        else:
            missing += 1
            details.append({"field": field_name, "selector": selector, "status": "missing", "count": 0})

    score = (found / total * 100) if total > 0 else 100.0

    return {
        "total": total,
        "found": found,
        "missing": missing,
        "ambiguous": ambiguous,
        "score": round(score, 1),
        "details": details,
        "alternatives": alternatives
    }


def _safe_query_count(page, selector: str) -> int:
    """
    Teste un selecteur sur la page et retourne le nombre de matches.
    Essaye d'abord page.locator().count(), puis fallback sur querySelectorAll via evaluate.
    Retourne 0 en cas d'erreur (page fermee, selecteur invalide, etc.).
    """
    if not selector or not page:
        return 0

    # Selecteurs Playwright-only (pseudo-selecteurs :has-text, :text, etc.)
    # => utiliser locator() uniquement, pas querySelectorAll
    is_playwright_pseudo = bool(re.search(r':has-text\(|:text\(|:has\(|>>|:nth-match\(', selector))

    # 1. Essayer page.locator().count() (supporte les pseudo-selecteurs Playwright)
    try:
        count = page.locator(selector).count()
        return count
    except Exception as e:
        logger.debug("locator().count() failed for '%s': %s", selector[:50], e)

    # 2. Fallback: querySelectorAll (CSS natif uniquement)
    if not is_playwright_pseudo:
        try:
            # Echapper les guillemets simples dans le selecteur pour l'injection JS
            escaped = selector.replace("\\", "\\\\").replace("'", "\\'")
            count = page.evaluate(f"document.querySelectorAll('{escaped}').length")
            if isinstance(count, int):
                return count
        except Exception as e:
            logger.debug("querySelectorAll fallback failed for '%s': %s", selector[:50], e)

    return 0


def print_validation_summary(result: Dict) -> None:
    """Affiche le resume de validation des selecteurs dans la console."""
    total = result.get("total", 0)
    found = result.get("found", 0)
    missing = result.get("missing", 0)
    ambiguous = result.get("ambiguous", 0)
    score = result.get("score", 0.0)

    # Couleur selon le score
    if score >= 90:
        color = Colors.GREEN
    elif score >= 70:
        color = Colors.YELLOW
    else:
        color = Colors.RED

    print(f"\n  {color}[VALIDATION] Score: {score:.0f}% ({found}/{total} selecteurs trouves){Colors.RESET}", end="")

    if missing > 0:
        missing_fields = [
            d["field"] for d in result.get("details", [])
            if d.get("status") == "missing"
        ]
        if missing_fields:
            print(f". Manquants: {', '.join(missing_fields[:10])}", end="")
            if len(missing_fields) > 10:
                print(f" (+{len(missing_fields) - 10} autres)", end="")
    if ambiguous > 0:
        ambiguous_fields = [
            d["field"] for d in result.get("details", [])
            if d.get("status") == "ambiguous"
        ]
        if ambiguous_fields:
            print(f". Ambigus: {', '.join(ambiguous_fields[:5])}", end="")
    print()

    # Alternatives trouvees
    alts = result.get("alternatives", [])
    if alts:
        print(f"  {Colors.CYAN}[VALIDATION] {len(alts)} alternative(s) trouvee(s):{Colors.RESET}")
        for alt in alts[:5]:
            note = f" ({alt['note']})" if alt.get("note") else ""
            print(f"    {alt['field']}: {alt['alternative']}{note}")
        if len(alts) > 5:
            print(f"    ... et {len(alts) - 5} autre(s)")


def auto_fix_selectors(config: Dict, validation_result: Dict, output_path: Optional[Path] = None) -> int:
    """
    Applique les corrections automatiques : remplace le sélecteur principal
    par la première alternative fonctionnelle pour les sélecteurs manquants.

    Retourne le nombre de corrections appliquées.
    """
    alts = validation_result.get("alternatives", [])
    if not alts:
        return 0

    selectors = config.get("selectors", {})
    fix_count = 0

    for alt_info in alts:
        field = alt_info.get("field", "")
        alternative = alt_info.get("alternative", "")
        original = alt_info.get("original", "")

        if not field or not alternative or field not in selectors:
            continue

        # Ignorer les alternatives ambiguës
        if alt_info.get("note") and "ambiguous" in alt_info.get("note", ""):
            continue

        sel_config = selectors[field]
        if not isinstance(sel_config, dict):
            continue

        # Sauvegarder l'ancien sélecteur dans les alternatives
        old_selector = sel_config.get("selector", "")
        existing_alts = sel_config.get("selector_alt", [])

        # Remplacer le primaire par l'alternative qui fonctionne
        sel_config["selector"] = alternative
        sel_config["_auto_fixed_from"] = old_selector

        # Garder l'ancien dans selector_alt s'il n'y est pas
        if old_selector and old_selector not in existing_alts:
            existing_alts.append(old_selector)
            sel_config["selector_alt"] = existing_alts

        fix_count += 1
        print(f"  {Colors.GREEN}[FIX]{Colors.RESET} {field}: {old_selector[:35]} -> {alternative[:35]}")

    # #94 — AI selector healing: pour les sélecteurs toujours manquants, demander à l'AI
    missing_fields = [
        d for d in validation_result.get("details", [])
        if d.get("status") == "missing" and d.get("field") in selectors
    ]
    # Ne tenter l'AI que pour les champs manquants non déjà corrigés
    fixed_fields = {a.get("field") for a in alts}
    ai_candidates = [d for d in missing_fields if d.get("field") not in fixed_fields]
    for detail in ai_candidates[:10]:  # Limiter à 10 appels AI max
        field = detail.get("field", "")
        sel_config = selectors.get(field)
        if not isinstance(sel_config, dict):
            continue
        old_selector = sel_config.get("selector", "")
        ai_result = _try_ai("ai_suggest_selector", {
            "field_name": field,
            "original_selector": old_selector,
            "selector_alternatives": sel_config.get("selector_alt", []),
            "page_url": config.get("start_url", ""),
        })
        if ai_result and isinstance(ai_result, dict):
            new_sel = ai_result.get("selector")
            ai_conf = ai_result.get("confidence", 0)
            if new_sel and ai_conf >= 0.7 and new_sel != old_selector:
                existing_alts = sel_config.get("selector_alt", [])
                sel_config["selector"] = new_sel
                sel_config["_ai_healed_from"] = old_selector
                if old_selector and old_selector not in existing_alts:
                    existing_alts.append(old_selector)
                    sel_config["selector_alt"] = existing_alts
                fix_count += 1
                print(f"  {Colors.MAGENTA}[AI-FIX]{Colors.RESET} {field}: {old_selector[:35]} -> {new_sel[:35]}")

    # Sauvegarder le fichier corrigé
    if fix_count > 0 and output_path and output_path.exists():
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            print(f"  {Colors.GREEN}[OK] {fix_count} correction(s) sauvegardée(s) dans {output_path.name}{Colors.RESET}")
        except (OSError, TypeError) as e:
            print(f"  {Colors.RED}[!] Erreur sauvegarde auto-fix: {e}{Colors.RESET}")

    return fix_count


# ========== SCORE DE CONFIANCE GLOBAL (#26) ==========
def calculate_confidence_score(config: Dict, data: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Calcule un score de confiance 0-100 pour la config générée.

    Pondération :
    - 30% : sélecteurs avec data-testid ou name (vs classes/IDs dynamiques)
    - 20% : % champs avec _example_value
    - 15% : présence selector_alt pour chaque champ
    - 15% : couverture form_scan vs champs dans la config
    - 10% : PSP détecté et section payment_methods remplie
    - 10% : pas de sélecteurs fragiles (IDs dynamiques)

    Retourne {"score": int, "breakdown": dict, "suggestions": list}
    """
    selectors = config.get("selectors") or {}
    total = len(selectors)
    if total == 0:
        return {"score": 0, "breakdown": {}, "suggestions": ["Aucun sélecteur dans la config"]}

    breakdown = {}
    suggestions = []

    # 1. Sélecteurs robustes (data-testid / name) : 30%
    robust_count = 0
    for name, sel in selectors.items():
        if not isinstance(sel, dict):
            continue
        s = sel.get("selector", "")
        if "data-testid" in s or "[name=" in s:
            robust_count += 1
        else:
            # Vérifier les alternatives
            for alt in sel.get("selector_alt", []):
                if isinstance(alt, str) and ("data-testid" in alt or "[name=" in alt):
                    robust_count += 0.5
                    break
    pct_robust = min(robust_count / total, 1.0)
    breakdown["robust_selectors"] = round(pct_robust * 30, 1)
    if pct_robust < 0.5:
        suggestions.append("Beaucoup de sélecteurs fragiles. Privilégier data-testid ou [name=...]")

    # 2. Champs avec _example_value : 20%
    example_count = sum(1 for sel in selectors.values()
                        if isinstance(sel, dict) and sel.get("_example_value"))
    pct_examples = (example_count / total) if total > 0 else 0  # #139
    breakdown["example_values"] = round(pct_examples * 20, 1)
    if pct_examples < 0.3:
        suggestions.append("Peu de valeurs d'exemple. Remplir plus de champs pendant l'enregistrement")

    # 3. Présence selector_alt : 15%
    alt_count = sum(1 for sel in selectors.values()
                    if isinstance(sel, dict) and sel.get("selector_alt"))
    pct_alts = (alt_count / total) if total > 0 else 0  # #139
    breakdown["selector_alternatives"] = round(pct_alts * 15, 1)

    # 4. Couverture form_scan : 15%
    form_scan_fields = set()
    config_fields = set()
    if data:
        events = data.get("events", [])
        for ev in events:
            if ev.get("type") == "form_scan":
                for field in ev.get("fields", []):
                    fname = field.get("name") or field.get("selector", "")
                    if fname:
                        form_scan_fields.add(fname.lower())
        # Noms de champs dans la config
        for name, sel in selectors.items():
            if isinstance(sel, dict):
                s = sel.get("selector", "")
                # Extraire le name= du sélecteur
                name_match = re.search(r'\[name=["\']([^"\']+)["\']', s)
                if name_match:
                    config_fields.add(name_match.group(1).lower())
                config_fields.add(name.lower())

    if form_scan_fields:
        covered = len(form_scan_fields & config_fields)
        pct_coverage = min(covered / len(form_scan_fields), 1.0) if form_scan_fields else 0
        breakdown["form_scan_coverage"] = round(pct_coverage * 15, 1)
        if pct_coverage < 0.5:
            missing = form_scan_fields - config_fields
            suggestions.append(f"Champs form_scan non couverts : {', '.join(list(missing)[:5])}")
    else:
        breakdown["form_scan_coverage"] = 7.5  # Score neutre si pas de form_scan

    # 5. PSP détecté : 10%
    payment_methods = config.get("payment_methods") or {}
    has_psp = False
    for pm in payment_methods.values():
        if isinstance(pm, dict) and pm.get("_detected_psp"):
            has_psp = True
            break
    breakdown["psp_detected"] = 10.0 if has_psp else 0.0
    if not has_psp and not payment_methods:
        suggestions.append("Aucune méthode de paiement détectée")

    # 6. Pas de sélecteurs fragiles : 10%
    fragile_count = 0
    for sel in selectors.values():
        if not isinstance(sel, dict):
            continue
        s = sel.get("selector", "")
        # IDs dynamiques (>=4 chiffres consécutifs)
        if re.search(r'#[\w-]*\d{4,}', s):
            fragile_count += 1
        # Sélecteurs trop profonds
        elif s.count(">") >= 3 or s.count(" ") > 4:
            fragile_count += 1
    pct_solid = 1.0 - (fragile_count / total) if total > 0 else 1.0
    breakdown["no_fragile_selectors"] = round(max(pct_solid, 0) * 10, 1)
    if fragile_count > 0:
        suggestions.append(f"{fragile_count} sélecteur(s) fragile(s) détecté(s)")

    score = int(round(sum(breakdown.values())))
    score = max(0, min(100, score))

    return {"score": score, "breakdown": breakdown, "suggestions": suggestions}


def print_confidence_score(result: Dict) -> None:
    """Affiche le score de confiance dans la console."""
    score = result.get("score", 0)
    if score >= 80:
        color = Colors.GREEN
    elif score >= 60:
        color = Colors.YELLOW
    else:
        color = Colors.RED

    print(f"\n  {color}[CONFIANCE] Score: {score}/100{Colors.RESET}")
    breakdown = result.get("breakdown", {})
    labels = {
        "robust_selectors": "Sélecteurs robustes",
        "example_values": "Valeurs d'exemple",
        "selector_alternatives": "Alternatives",
        "form_scan_coverage": "Couverture form_scan",
        "psp_detected": "PSP détecté",
        "no_fragile_selectors": "Stabilité sélecteurs",
    }
    for key, val in breakdown.items():
        label = labels.get(key, key)
        max_val = {"robust_selectors": 30, "example_values": 20, "selector_alternatives": 15,
                   "form_scan_coverage": 15, "psp_detected": 10, "no_fragile_selectors": 10}.get(key, 10)
        bar_len = int(val / max_val * 10) if max_val > 0 else 0
        bar = "█" * bar_len + "░" * (10 - bar_len)
        print(f"    {label:<24} {bar} {val:.0f}/{max_val}")

    suggestions = result.get("suggestions", [])
    if suggestions:
        print(f"  {Colors.YELLOW}Suggestions :{Colors.RESET}")
        for s in suggestions[:5]:
            print(f"    - {s}")


# ========== RAPPORT DIAGNOSTIC (Section 27) ==========
def generate_diagnostic_report(config: Dict, phases: Optional[List[Dict]] = None, data: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Génère un rapport de diagnostic après génération (phases, sélecteurs, champs mappés, avertissements).
    Retourne un dict pour export JSON ou conversion Markdown.
    """
    selectors = config.get("selectors") or {}
    checkboxes = config.get("checkboxes") or {}
    phases_order = config.get("phases_order") or []
    injection_phases = config.get("injection_phases") or {}
    warnings = []
    # Sélecteurs fragiles (CSS profond, nth-child, long chains)
    for name, sel in selectors.items():
        s = (sel.get("selector") or "")
        if not s:
            continue
        if s.count(">") >= 2 or ":nth-" in s or s.count(" ") > 3:
            warnings.append(f"Sélecteur fragile: {name} ({s[:50]}...)")
        if not sel.get("selector_alt") and s.startswith(".") and not s.startswith("[data-testid"):
            warnings.append(f"Pas d'alternative user-facing: {name}")
    # Champs dans injection_phases sans entrée selectors (sauf checkboxes)
    for phase_name, steps in injection_phases.items():
        for step in steps:
            if step not in selectors and step not in checkboxes:
                warnings.append(f"Step sans sélecteur: {phase_name} / {step}")
    # Résumé étapes
    steps_summary = {"click": 0, "input": 0, "dropdown": 0, "button": 0}
    for sel in selectors.values():
        if isinstance(sel, dict):
            i = (sel.get("interaction") or "").lower()
            if i == "button":
                steps_summary["button"] += 1
            elif i in ("dropdown", "dropdown_paytr"):
                steps_summary["dropdown"] += 1
            elif i in ("input", "type", "fill"):
                steps_summary["input"] += 1
    for _ in checkboxes:
        steps_summary["button"] += 1
    report = {
        "generated_at": datetime.now().isoformat(),
        "site_name": config.get("domains", [""])[0] if config.get("domains") else "",
        "phases_detected": phases_order,
        "phases_count": len(phases_order),
        "selectors_by_phase": {
            p: list(injection_phases.get(p, [])) for p in phases_order
        },
        "selectors_count": len(selectors),
        "checkboxes_count": len(checkboxes),
        "mapped_fields": list(selectors.keys()) + list(checkboxes.keys()),
        "steps_summary": steps_summary,
        "validation_score": None,
        "warnings": warnings,
    }
    ok, score, msgs = validate_site_config(config, strict=False)
    report["validation_score"] = score
    report["validation_messages"] = msgs
    return report


def write_report_files(report: Dict[str, Any], site_name: str) -> Tuple[Path, Path]:
    """Écrit report_<site>.json et report_<site>.md dans site_configs/. Retourne (path_json, path_md)."""
    SITE_CONFIGS_DIR.mkdir(exist_ok=True)
    base = SITE_CONFIGS_DIR / f"report_{site_name}"
    path_json = base.with_suffix(".json")
    path_md = base.with_suffix(".md")
    with open(path_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    lines = [
        f"# Rapport diagnostic – {site_name}",
        f"\nGénéré le {report.get('generated_at', '')}",
        f"\n## Phases ({report.get('phases_count', 0)})",
        "\n" + "\n".join(f"- {p}" for p in report.get("phases_detected", [])),
        f"\n## Sélecteurs par phase",
    ]
    for phase, steps in report.get("selectors_by_phase", {}).items():
        lines.append(f"\n### {phase}\n" + "\n".join(f"- {s}" for s in steps))
    lines.extend([
        f"\n## Résumé\n- Sélecteurs: {report.get('selectors_count', 0)}, Checkboxes: {report.get('checkboxes_count', 0)}",
        f"- Clics/boutons: {report.get('steps_summary', {}).get('button', 0)}, Inputs: {report.get('steps_summary', {}).get('input', 0)}, Dropdowns: {report.get('steps_summary', {}).get('dropdown', 0)}",
        f"- Score validation: {report.get('validation_score', 'N/A')}/100",
    ])
    if report.get("warnings"):
        lines.append("\n## Avertissements\n" + "\n".join(f"- {w}" for w in report["warnings"]))
    if report.get("validation_messages"):
        lines.append("\n## Messages validation\n" + "\n".join(f"- {m}" for m in report["validation_messages"]))
    with open(path_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return (path_json, path_md)


# ========== PRÉSERVATION COMMENTAIRES (Section 52) ==========
def merge_preserve_comments(existing: Dict, new_config: Dict) -> Dict:
    """
    Recopie les blocs _comment du config existant vers le nouveau où le nouveau n'en a pas.
    Permet de ne pas écraser les commentaires personnalisés lors d'une régénération.
    """
    out = dict(new_config)
    if isinstance(existing.get("_comment"), str) and not out.get("_comment"):
        out["_comment"] = existing["_comment"]
    for key in list(out.keys()):
        if key.startswith("_"):
            continue
        if not isinstance(out[key], dict) or not isinstance(existing.get(key), dict):
            continue
        ex_sub = existing[key]
        new_sub = out[key]
        if isinstance(ex_sub.get("_comment"), str) and not new_sub.get("_comment"):
            out[key] = dict(new_sub)
            out[key]["_comment"] = ex_sub["_comment"]
        for k2 in list(out[key].keys()):
            if k2.startswith("_"):
                continue
            if isinstance(out[key][k2], dict) and isinstance(ex_sub.get(k2), dict):
                out[key] = dict(out[key])
                out[key][k2] = merge_preserve_comments(ex_sub.get(k2, {}), out[key][k2])
    return out


# ========== SAUVEGARDE ==========
def save_site_config(config: Dict, site_name: str, overwrite: bool = False, preserve_comments: bool = False) -> Path:
    """Sauvegarde le site_config.json. overwrite=True: écrase sans demander. preserve_comments=True: merge _comment depuis fichier existant (plan §52)."""
    SITE_CONFIGS_DIR.mkdir(exist_ok=True)
    
    filename = f"{site_name}.json"
    output_path = SITE_CONFIGS_DIR / filename
    
    if output_path.exists() and preserve_comments:
        try:
            with open(output_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
            config = merge_preserve_comments(existing, config)
        except (json.JSONDecodeError, OSError, ConfigurationError):
            pass
        except (TypeError, KeyError, ValueError):
            pass
    
    if output_path.exists() and not overwrite:
        print(f"\n  {Colors.YELLOW}[!] {filename} existe déjà.{Colors.RESET}")
        print(f"  Écraser ? [o/N] : ", end="")
        try:
            if input().strip().lower() != 'o':
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{site_name}_{timestamp}.json"
                output_path = SITE_CONFIGS_DIR / filename
        except (EOFError, KeyboardInterrupt):
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{site_name}_{timestamp}.json"
            output_path = SITE_CONFIGS_DIR / filename
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    
    return output_path


# ========== MIGRATION ==========
def run_migration(dry_run: bool = False) -> int:
    """Applique migrate_site_config_to_defaults à tous les JSON de site_configs/. --migrate [--dry-run]"""
    reference_configs = load_reference_configs()
    if not reference_configs:
        print(f"  {Colors.RED}[!] Aucune config de référence pour les défauts.{Colors.RESET}")
        return 1
    defaults = get_default_values(reference_configs)
    count = 0
    for path in sorted(SITE_CONFIGS_DIR.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                config = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"  {Colors.YELLOW}[skip] {path.name}: {e}{Colors.RESET}")
            continue
        except (TypeError, UnicodeDecodeError) as e:
            print(f"  {Colors.YELLOW}[skip] {path.name}: erreur inattendue{Colors.RESET}")
            continue
        migrated = migrate_site_config_to_defaults(dict(config), defaults)
        if dry_run:
            print(f"  [dry-run] {path.name} serait mis à jour")
        else:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(migrated, f, indent=2, ensure_ascii=False)
            print(f"  {Colors.GREEN}[OK]{Colors.RESET} {path.name}")
        count += 1
    print(f"\n  {Colors.GREEN}Migration terminée : {count} fichier(s).{Colors.RESET}")
    return 0


# ========== GÉNÉRATION MINIMALE (Section 54) ==========
TEMPLATE_MINIMAL_PATH = SITE_CONFIGS_DIR / "_template_minimal.json"


def _run_minimal_flow(site_name: str, domain: str, force_overwrite: bool = False) -> int:
    """Génère un site_config minimal à partir du template (plan §54)."""
    if not TEMPLATE_MINIMAL_PATH.exists():
        print(f"  {Colors.RED}[!] Template minimal introuvable: {TEMPLATE_MINIMAL_PATH}{Colors.RESET}", file=sys.stderr)
        return 1
    try:
        with open(TEMPLATE_MINIMAL_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"  {Colors.RED}[!] Erreur lecture template: {e}{Colors.RESET}", file=sys.stderr)
        return 1
    except ConfigurationError as e:
        print(f"  {Colors.RED}[!] Erreur configuration template: {e}{Colors.RESET}", file=sys.stderr)
        return 1
    except (TypeError, UnicodeDecodeError) as e:
        print(f"  {Colors.RED}[!] Erreur inattendue: {e}{Colors.RESET}", file=sys.stderr)
        return 1
    config["domains"] = [domain or site_name or "example.com"]
    config["config_version"] = "1.0"
    config["_generated_by"] = "auto_to_site_config.py (--minimal)"
    config["_generated_at"] = datetime.now().isoformat()
    ok, score, messages = validate_site_config(config, strict=False)
    if messages:
        print(f"  {Colors.YELLOW}[Validation]{Colors.RESET} score={score}/100: {'; '.join(messages)}")
    output_path = save_site_config(config, site_name, overwrite=force_overwrite)
    print(f"\n  {Colors.GREEN}{'='*60}{Colors.RESET}")
    print(f"  {Colors.GREEN}[OK] Config minimale générée !{Colors.RESET}")
    print(f"  {Colors.CYAN}    Site: {site_name}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Domaine: {config['domains']}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Fichier: {output_path}{Colors.RESET}")
    print(f"  {Colors.GREEN}{'='*60}{Colors.RESET}\n")
    return 0


# ========== MAIN ==========
def _merge_base_config(config: Dict, base_path: str) -> Dict:
    """Merge une config existante comme base (#30). Les sélecteurs existants deviennent alternatives."""
    try:
        with open(base_path, 'r', encoding='utf-8') as f:
            base = json.load(f)
        merged = 0
        for name, base_sel in base.get("selectors", {}).items():
            if name in config.get("selectors", {}):
                # Le nouveau sélecteur est primaire, l'ancien devient alternative
                new_sel = config["selectors"][name]
                base_selector = base_sel.get("selector", "") if isinstance(base_sel, dict) else base_sel
                existing_alts = new_sel.get("selector_alt", [])
                if isinstance(existing_alts, str):
                    existing_alts = [existing_alts]
                if base_selector and base_selector not in existing_alts and base_selector != new_sel.get("selector"):
                    existing_alts.append(base_selector)
                    new_sel["selector_alt"] = existing_alts
                    merged += 1
            else:
                # Sélecteur uniquement dans la base → l'ajouter comme hérité
                config.setdefault("selectors", {})[name] = base_sel
                if isinstance(base_sel, dict):
                    base_sel["_inherited_from_base"] = True
                merged += 1
        # Merger les shipping_methods, payment_methods de la base si absents
        for key in ("shipping_methods", "payment_methods", "checkout_methods"):
            if not config.get(key) and base.get(key):
                config[key] = base[key]
        print(f"  {Colors.GREEN}[BASE] {merged} sélecteurs mergés depuis {Path(base_path).name}{Colors.RESET}")
    except (json.JSONDecodeError, OSError) as e:
        print(f"  {Colors.RED}[BASE] Erreur chargement: {e}{Colors.RESET}")
    return config


def _run_generate_flow(data: Dict, defaults: Dict, site_name: str, strict: bool, do_report: bool, force_overwrite: bool = False, preserve_comments: bool = False, base_config_path: str = None) -> int:
    """Génère le site_config à partir de data déjà chargé. force_overwrite pour --auto, preserve_comments pour §52."""
    phases, method = detect_phases(data)
    if not phases:
        print(f"  {Colors.RED}[!] Aucune phase détectée.{Colors.RESET}")
        return 1
    config = generate_site_config(data, phases, defaults, site_name)
    # Merger config base si fournie (#30)
    if base_config_path:
        config = _merge_base_config(config, base_config_path)
    # #93 — AI config draft from URL: enrichir la config avec des suggestions AI
    start_url = data.get("start_url") or ""
    if start_url:
        ai_draft = _try_ai("ai_generate_config_from_url", start_url)
        if ai_draft and isinstance(ai_draft, dict):
            for key in ("shipping_methods", "payment_methods", "checkout_methods"):
                if not config.get(key) and ai_draft.get(key):
                    config[key] = ai_draft[key]
                    print(f"  {Colors.MAGENTA}[AI]{Colors.RESET} {key} enrichi depuis l'analyse URL")
            if not config.get("platform") and ai_draft.get("platform"):
                config["platform"] = ai_draft["platform"]
                print(f"  {Colors.MAGENTA}[AI]{Colors.RESET} Plateforme détectée: {ai_draft['platform']}")

    ok, score, messages = validate_site_config(config, strict=strict, source_url=start_url or data.get("start_url") or "")
    if messages:
        print(f"  {Colors.YELLOW}[Validation]{Colors.RESET} score={score}/100: {'; '.join(messages)}")
    else:
        print(f"  {Colors.GREEN}[Validation]{Colors.RESET} score={score}/100 OK")

    # #89 — AI config quality review
    ai_review = _try_ai("ai_review_config", config)
    if ai_review and isinstance(ai_review, dict):
        ai_warnings = ai_review.get("warnings", [])
        ai_suggestions = ai_review.get("suggestions", [])
        if ai_warnings:
            print(f"  {Colors.MAGENTA}[AI Review]{Colors.RESET} {len(ai_warnings)} avertissement(s):")
            for w in ai_warnings[:5]:
                print(f"    {Colors.YELLOW}!{Colors.RESET} {w}")
        if ai_suggestions:
            print(f"  {Colors.MAGENTA}[AI Review]{Colors.RESET} {len(ai_suggestions)} suggestion(s):")
            for s in ai_suggestions[:5]:
                print(f"    {Colors.CYAN}->{Colors.RESET} {s}")

    if strict and not ok:
        print(f"  {Colors.RED}[--strict] Score insuffisant (100 requis). Fichier non sauvegardé.{Colors.RESET}")
        return 1
    output_path = save_site_config(config, site_name, overwrite=force_overwrite, preserve_comments=preserve_comments)
    if do_report:
        report = generate_diagnostic_report(config, phases=phases, data=data)
        path_json, path_md = write_report_files(report, site_name)
        print(f"  {Colors.CYAN}[Rapport]{Colors.RESET} {path_json.name}, {path_md.name}")
    print(f"\n  {Colors.GREEN}{'='*60}{Colors.RESET}")
    print(f"  {Colors.GREEN}[OK] Configuration générée !{Colors.RESET}")
    print(f"  {Colors.CYAN}    Site: {site_name}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Phases: {len(config['phases_order'])}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Sélecteurs: {len(config['selectors'])}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Fichier: {output_path}{Colors.RESET}")
    print(f"  {Colors.GREEN}{'='*60}{Colors.RESET}\n")
    return 0


def main():
    """Point d'entrée principal. Options : --auto <path>, --merge-sessions f1.json f2.json, --strict, --migrate, --report, --preserve-comments, --base-config <path>."""
    strict = "--strict" in sys.argv
    # Option --base-config <path> (#30)
    base_config_path = None
    for i, a in enumerate(sys.argv):
        if a == "--base-config" and i + 1 < len(sys.argv):
            base_config_path = sys.argv[i + 1]
            break
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons
        load_addons()
    except (ImportError, AttributeError, ConfigurationError):
        pass
    # Mode health-check : valider toutes les configs (#28)
    if "--health-check" in sys.argv:
        configs_dir = get_base_dir() / "site_configs"
        if not configs_dir.exists():
            print(f"  {Colors.RED}[!] Dossier site_configs/ introuvable{Colors.RESET}")
            return 1
        config_files = sorted(configs_dir.glob("*.json"))
        if not config_files:
            print(f"  {Colors.YELLOW}Aucune config trouvée dans site_configs/{Colors.RESET}")
            return 0
        print(f"\n  {Colors.BOLD}HEALTH CHECK - {len(config_files)} configs{Colors.RESET}\n")
        total_score = 0
        issues = 0
        for cf in config_files:
            try:
                with open(cf, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                ok, score, msgs = validate_site_config(cfg, strict=False)
                status = f"{Colors.GREEN}OK{Colors.RESET}" if score >= 80 else f"{Colors.YELLOW}WARN{Colors.RESET}" if score >= 50 else f"{Colors.RED}FAIL{Colors.RESET}"
                total_score += score
                if score < 80:
                    issues += 1
                print(f"  [{status}] {cf.name:<35} score={score}/100", end="")
                if msgs:
                    print(f"  ({msgs[0][:50]})", end="")
                print()
            except (json.JSONDecodeError, OSError) as e:
                print(f"  [{Colors.RED}ERR{Colors.RESET}] {cf.name:<35} {e}")
                issues += 1
        avg = total_score / len(config_files) if config_files else 0
        print(f"\n  Moyenne: {avg:.0f}/100 | Problemes: {issues}/{len(config_files)}\n")
        return 0 if issues == 0 else 1

    if "--migrate" in sys.argv:
        dry_run = "--dry-run" in sys.argv
        title = _msg("atsc_migrate_title", "Migration des site_configs (défauts manquants)")
        print(f"\n  {Colors.CYAN}{title}{' [dry-run]' if dry_run else ''}{Colors.RESET}\n")
        return run_migration(dry_run=dry_run)

    # Mode fusion de sessions (plan §50) : --merge-sessions file1.json file2.json ...
    merge_idx = None
    for i, a in enumerate(sys.argv):
        if a == "--merge-sessions":
            merge_idx = i
            break
    if merge_idx is not None:
        known_flags = {"--strict", "--report", "--preserve-comments"}
        merge_paths = []
        for j in range(merge_idx + 1, len(sys.argv)):
            if sys.argv[j] in known_flags or sys.argv[j].startswith("--"):
                break
            merge_paths.append(Path(sys.argv[j]).resolve())
        if not merge_paths:
            print(f"  {Colors.RED}[!] --merge-sessions nécessite au moins un fichier.{Colors.RESET}", file=sys.stderr)
            return 1
        sessions = []
        for p in merge_paths:
            if not p.exists():
                print(f"  {Colors.RED}[!] Fichier introuvable: {p}{Colors.RESET}", file=sys.stderr)
                return 1
            data = load_auto_file(p)
            data["_source_file"] = p.name
            sessions.append(data)
        data = merge_sessions(sessions)
        site_name = data.get("site", "unknown")
        if not site_name or site_name == "unknown":
            start_url = data.get("start_url", "")
            if start_url:
                domain = urlparse(start_url).netloc.replace("www.", "")
                site_name = domain.split(".", 1)[0] if domain else "unknown"
        if "--minimal" in sys.argv:
            domain = urlparse(data.get("start_url", "")).netloc.replace("www.", "").split(":")[0] if data.get("start_url") else site_name
            print(f"  [--merge-sessions --minimal] {len(merge_paths)} fichier(s) -> site: {site_name}")
            return _run_minimal_flow(site_name, domain or site_name, force_overwrite=True)
        reference_configs = load_reference_configs()
        if not reference_configs:
            print(f"  {Colors.RED}[!] Aucune config de référence trouvée.{Colors.RESET}", file=sys.stderr)
            return 1
        defaults = get_default_values(reference_configs)
        print(f"  [--merge-sessions] {len(merge_paths)} fichier(s) -> {len(data.get('events', []))} événements -> site: {site_name}")
        return _run_generate_flow(data, defaults, site_name, strict, "--report" in sys.argv, force_overwrite=True, preserve_comments="--preserve-comments" in sys.argv, base_config_path=base_config_path)

    # Mode non interactif : --auto <fichier>
    auto_idx = None
    for i, a in enumerate(sys.argv):
        if a == "--auto" and i + 1 < len(sys.argv):
            auto_idx = i + 1
            break
    if auto_idx is not None:
        auto_path = Path(sys.argv[auto_idx]).resolve()
        if not auto_path.exists():
            print(f"  {Colors.RED}[!] Fichier introuvable: {auto_path}{Colors.RESET}", file=sys.stderr)
            return 1
        reference_configs = load_reference_configs()
        if not reference_configs:
            print(f"  {Colors.RED}[!] Aucune config de référence trouvée.{Colors.RESET}", file=sys.stderr)
            return 1
        data = load_auto_file(auto_path)
        data["_source_file"] = str(auto_path.name)
        site_name = data.get("site", "")
        if not site_name:
            start_url = data.get("start_url", "")
            if start_url:
                domain = urlparse(start_url).netloc.replace("www.", "")
                site_name = domain.split('.')[0] if domain else "unknown"
            else:
                site_name = auto_path.stem.replace("_auto", "").replace("_session", "") or "unknown"
        if "--minimal" in sys.argv:
            domain = urlparse(data.get("start_url", "")).netloc.replace("www.", "").split(":")[0] if data.get("start_url") else site_name
            print(f"  [--auto --minimal] {auto_path.name} -> site: {site_name}")
            return _run_minimal_flow(site_name, domain or site_name, force_overwrite=True)
        # Note: reference_configs déjà chargé plus haut, pas besoin de recharger
        defaults = get_default_values(reference_configs)
        print(f"  [--auto] {auto_path.name} -> site: {site_name}")
        return _run_generate_flow(data, defaults, site_name, strict, "--report" in sys.argv, force_overwrite=True, preserve_comments="--preserve-comments" in sys.argv, base_config_path=base_config_path)

    print()
    print(f"  {Colors.BOLD}{'='*60}{Colors.RESET}")
    print(f"  {Colors.BOLD}   {_msg('atsc_title', 'AUTO -> SITE CONFIG CONVERTER')}{Colors.RESET}")
    print(f"  {Colors.BOLD}{'='*60}{Colors.RESET}")
    print(f"  {_msg('atsc_desc_1', 'Convertit un enregistrement en configuration de site')}")
    print(f"  {_msg('atsc_desc_2', 'compatible avec checkout_runner.py')}")
    print(f"  {Colors.BOLD}{'='*60}{Colors.RESET}")
    print()
    
    # 1. Charger les configs de référence
    print(f"  {Colors.CYAN}{_msg('atsc_step1', '[1/5] Chargement des configs de référence...')}{Colors.RESET}")
    reference_configs = load_reference_configs()
    
    if not reference_configs:
        print(f"\n  {Colors.RED}[!] {_msg('atsc_no_ref', 'Aucune config de référence trouvée.')}{Colors.RESET}")
        print(f"      {_msg('atsc_no_ref_hint', 'Vérifiez que norev.json, kofi.json ou paytr.json existent dans site_configs/')}")
        return 1
    
    # Analyser la structure et extraire les valeurs par défaut
    analysis = analyze_config_structure(reference_configs)
    defaults = get_default_values(reference_configs)
    
    print(f"  {Colors.GREEN}[OK]{Colors.RESET} {_msg('atsc_ok_configs', '{count} configs analysées').format(count=len(reference_configs))}")
    print(f"      Types d'interaction: {', '.join(sorted(analysis['interaction_types']))}")
    
    # 2. Lister les fichiers auto.json disponibles
    print(f"\n  {Colors.CYAN}{_msg('atsc_step2', '[2/5] Fichiers disponibles...')}{Colors.RESET}")
    auto_files = list_auto_files()
    
    if not auto_files:
        print(f"\n  {Colors.RED}[!] {_msg('atsc_no_auto', 'Aucun fichier auto.json trouvé.')}{Colors.RESET}")
        print("      " + _msg("atsc_no_auto_hint", "Lancez d'abord session_to_auto.py ou site_recorder.py"))
        return 1
    
    print(f"\n  {_msg('atsc_files_available', 'Fichiers disponibles :')}")
    print(f"  {'-' * 50}")
    for i, f in enumerate(auto_files[:15], 1):
        type_label = f"[{f['type']}]"
        print(f"  [{i:2}] {type_label:10} {f['name']}")
    
    if len(auto_files) > 15:
        print(f"  {_msg('atsc_and_more', '... et {count} autres').format(count=len(auto_files) - 15)}")
    
    print(f"  [0] {_msg('session_cancel', 'Annuler')}")
    print()
    
    # Sélection
    print(f"  {_msg('prompt_choice', 'Votre choix :')} ", end="")
    try:
        choice = input().strip()
        if choice == "0":
            print(f"  {Colors.YELLOW}{_msg('session_cancelled', 'Annulé.')}{Colors.RESET}")
            return 0
        
        idx = int(choice) - 1
        if idx < 0 or idx >= len(auto_files):
            print(f"  {Colors.RED}[!] {_msg('prompt_invalid_choice', 'Choix invalide.')}{Colors.RESET}")
            return 1
        
        selected = auto_files[idx]
    except (ValueError, EOFError, KeyboardInterrupt):
        print(f"\n  {Colors.YELLOW}{_msg('session_cancelled', 'Annulé.')}{Colors.RESET}")
        return 0
    
    # 3. Charger le fichier sélectionné
    print(f"\n  {Colors.CYAN}{_msg('atsc_step3', '[3/5] Chargement de {name}...').format(name=selected['name'])}{Colors.RESET}")
    data = load_auto_file(selected['path'])
    data["_source_file"] = selected['name']
    
    # Extraire le nom du site
    site_name = data.get("site", "")
    if not site_name:
        # Essayer d'extraire depuis l'URL
        start_url = data.get("start_url", "")
        if start_url:
            domain = urlparse(start_url).netloc.replace("www.", "")
            site_name = domain.split('.')[0] if domain else "unknown"
        else:
            site_name = selected['name'].split('_')[0]
    
    events_count = len(data.get("events", data.get("automated_actions", [])))
    print(f"  {Colors.GREEN}[OK]{Colors.RESET} {_msg('atsc_ok_site', 'Site: {site}, {count} événements').format(site=site_name, count=events_count)}")
    
    # 4. Détecter les phases
    print(f"\n  {Colors.CYAN}[4/5] Détection des phases...{Colors.RESET}")
    phases, method = detect_phases(data)
    
    print(f"  {Colors.GREEN}[OK]{Colors.RESET} {len(phases)} phases détectées (méthode: {method})")
    
    # Validation interactive
    phases = interactive_phase_editor(phases)
    
    if not phases:
        print(f"\n  {Colors.RED}[!] Aucune phase validée.{Colors.RESET}")
        return 1
    
    # 5. Générer et sauvegarder
    print(f"\n  {Colors.CYAN}[5/5] Génération du site_config...{Colors.RESET}")
    
    config = generate_site_config(data, phases, defaults, site_name)
    ok, score, messages = validate_site_config(config, strict=strict, source_url=data.get("start_url") or "")
    if messages:
        print(f"  {Colors.YELLOW}[Validation]{Colors.RESET} score={score}/100: {'; '.join(messages)}")
    else:
        print(f"  {Colors.GREEN}[Validation]{Colors.RESET} score={score}/100 OK")
    if strict and not ok:
        print(f"  {Colors.RED}[--strict] Score insuffisant (100 requis). Fichier non sauvegardé.{Colors.RESET}")
        return 1
    output_path = save_site_config(config, site_name, preserve_comments="--preserve-comments" in sys.argv)
    
    # Rapport diagnostic (--report)
    if "--report" in sys.argv:
        report = generate_diagnostic_report(config, phases=phases, data=data)
        path_json, path_md = write_report_files(report, site_name)
        print(f"  {Colors.CYAN}[Rapport]{Colors.RESET} {path_json.name}, {path_md.name}")
    
    # Résumé
    print(f"\n  {Colors.GREEN}{'='*60}{Colors.RESET}")
    print(f"  {Colors.GREEN}[OK] Configuration générée !{Colors.RESET}")
    print(f"  {Colors.CYAN}    Site: {site_name}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Phases: {len(config['phases_order'])}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Sélecteurs: {len(config['selectors'])}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Checkboxes: {len(config['checkboxes'])}{Colors.RESET}")
    print(f"  {Colors.CYAN}    Fichier: {output_path}{Colors.RESET}")
    print(f"  {Colors.GREEN}{'='*60}{Colors.RESET}")
    print()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
