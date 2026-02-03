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
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from urllib.parse import urlparse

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
    except Exception:
        return default


BASE_DIR = get_base_dir()
SITE_CONFIGS_DIR = BASE_DIR / "site_configs"
DATA_DIR = BASE_DIR / "data"
AUTO_DIR = DATA_DIR / "auto"
RECORDINGS_DIR = BASE_DIR / "recordings"

# Configs de référence pour l'apprentissage
REFERENCE_CONFIGS = ["norev.json", "kofi.json", "paytr.json"]
PLATFORM_TEMPLATES_PATH = DATA_DIR / "platform_templates.json"
ENGINE_DEFAULTS_PATH = DATA_DIR / "engine_defaults.json"
IDENTITY_DEFAULTS_PATH = DATA_DIR / "identity_defaults.json"


def _load_json(path: Path) -> Dict:
    """Charge un JSON ou retourne {} si absent/invalide."""
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_platform_templates() -> Dict:
    """Charge data/platform_templates.json pour détection plateforme e-commerce."""
    return _load_json(PLATFORM_TEMPLATES_PATH)


def detect_platform(data: Dict, platform_templates: Dict) -> Optional[str]:
    """Détecte la plateforme (prestashop, woocommerce, shopify) depuis les événements ou l'URL."""
    if not platform_templates:
        return None
    events = data.get("events", data.get("automated_actions", data.get("steps", [])))
    url = (data.get("start_url") or data.get("page_url") or "")
    all_selectors = []
    for ev in events:
        sel = ev.get("selector") or ""
        if sel:
            all_selectors.append(sel)
        for alt in ev.get("selector_alternatives") or []:
            if isinstance(alt, str):
                all_selectors.append(alt)
    text_to_match = " ".join(all_selectors) + " " + url
    for platform, template in platform_templates.items():
        if platform.startswith("_"):
            continue
        patterns = template.get("selector_patterns") or []
        for pat in patterns:
            if pat and pat in text_to_match:
                return platform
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
        r"soci[ée]t[ée]", r"company", r"entreprise", r"raison.?sociale"
    ],
    "chronorelais": [
        r"chronorelais", r"chronorelaisSelect", r"point.?relais", r"relais"
    ]
}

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
    """Charge les 3 configs de référence."""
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
            except Exception as e:
                print(f"  {Colors.RED}[!]{Colors.RESET} Erreur chargement {filename}: {e}")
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
    """Extrait les valeurs par défaut depuis les configs de référence et data/ (engine_defaults, identity_defaults)."""
    # Prendre norev.json comme base principale (le plus complet)
    base_config = next((c for c in configs if "norev" in c.get("_source_file", "")), configs[0] if configs else {})
    engine_defaults = _load_json(ENGINE_DEFAULTS_PATH)
    identity_defaults = _load_json(IDENTITY_DEFAULTS_PATH)
    
    defaults = {
        "speed_profile": "rapide",  # Par défaut demandé par l'utilisateur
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


def load_auto_file(path: Path) -> Dict:
    """Charge un fichier auto.json ou session.json."""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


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
        
        # Navigation = potentiel changement de phase
        if event_type == "navigation":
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


def detect_phases(data: Dict) -> Tuple[List[Dict], str]:
    """
    Détecte les phases avec priorité aux marqueurs F1.
    Retourne (phases, méthode_utilisée).
    """
    # Priorité 1: Marqueurs F1
    phases = detect_phases_from_markers(data)
    if phases:
        return phases, "F1_markers"
    
    # Priorité 2: Détection auto par URL
    phases = detect_phases_auto(data)
    if phases:
        return phases, "auto_url"
    
    # Fallback: une seule phase avec tous les événements
    events = data.get("events", data.get("automated_actions", []))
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
    search_text = f"{label} {selector} {element_name}".lower()
    
    # Chercher une correspondance dans les patterns
    for field_name, patterns in FIELD_MAPPING_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, search_text, re.IGNORECASE):
                return field_name

    # IDs Chrono Relais (#bt868BQ, #bt9350W, etc.)
    if re.match(r"#bt[a-zA-Z0-9]+$", selector or ""):
        return "chronorelais"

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


# ========== GÉNÉRATION DU SITE CONFIG ==========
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
            alternatives.append(f"input[name='chronorelaisSelect'][value='{value}']")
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
        esc_aria = element_aria_label.replace("\\", "\\\\").replace("'", "\\'")
        primary_selector = f"[aria-label='{esc_aria}']"
        if element_tag:
            alternatives.append(f"{element_tag}[aria-label*='{element_aria_label[:30]}']")

    # --- Boutons/liens : préférer :has-text() si class-only trop générique ---
    elif _is_generic_class_selector(selector) and element_text and len(element_text) >= 2:
        esc = element_text.replace("'", "\\'").replace('"', '\\"')[:40]
        primary_selector = f"{element_tag or 'button'}:has-text(\"{esc}\")"
        if element_tag == "a" and element_href:
            try:
                from urllib.parse import urlparse
                path = urlparse(element_href).path.strip("/").split("/")[-1] or ""
                if path:
                    alternatives.append(f"a[href*='{path}']")
            except Exception:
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
            except Exception:
                pass
        if element_text:
            esc = element_text.replace("'", "\\'").replace('"', '\\"')[:40]
            alternatives.append(f"a:has-text(\"{esc}\")")
        alternatives.append(selector)

    # --- Conserver selector_alternatives de l'événement ---
    for alt in selector_alternatives:
        if alt and alt not in alternatives and alt != primary_selector:
            alternatives.append(alt)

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
        config["selector_alt"] = list(dict.fromkeys(alternatives))[:10]

    if interaction in ("input", "type", "fill"):
        config["verify_as"] = "digits_only" if any(k in field_name.lower() for k in ("card", "cvv", "phone", "zip")) else "text"
    if interaction == "button" or field_name == "chronorelais":
        config["execute_in_order"] = True
        config["wait_after"] = 2.0
    if field_name == "chronorelais":
        config["interaction"] = "button"
    # Boutons optionnels (cookies, bannière) : ne pas faire échouer si absents
    opt_keywords = ("cookie", "banner", "accept", "fermer", "close", "consent", "gdpr")
    if interaction == "button" and any(k in field_name.lower() for k in opt_keywords):
        config["skip_if_not_found"] = True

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


def _default_payment_methods(phases: List[Dict]) -> Dict:
    """Bloc payment_methods minimal ; détecte phase paiement pour ajouter une méthode carte générique."""
    payment_phase = next((p["name"] for p in phases if "payment" in p["name"].lower() or "phase_5" in p["name"]), None)
    if not payment_phase:
        return {}
    return {
        "card": {
            "description": "Carte bancaire (générique)",
            "target_phase": payment_phase,
            "steps": []
        }
    }


def generate_site_config(data: Dict, phases: List[Dict], defaults: Dict, site_name: str) -> Dict:
    """Génère le site_config.json complet. Détection plateforme (PrestaShop, WooCommerce, Shopify) pour fallbacks."""
    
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
    
    config = {
        "config_version": "1.0",
        "_generated_by": "auto_to_site_config.py",
        "_generated_at": datetime.now().isoformat(),
        "_source_file": data.get("_source_file", ""),
        
        "domains": [domain],
        "speed_profile": defaults["speed_profile"],
        
        "settings": {},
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
        "payment_methods": _default_payment_methods(phases),
        "field_transforms": {},
    }
    
    # Générer les phases et sélecteurs
    used_field_names = set()
    
    for phase in phases:
        phase_name = phase["name"]
        config["phases_order"].append(phase_name)
        config["injection_phases"][phase_name] = []
        
        for event in phase.get("events", []):
            event_type = event.get("type", "")
            
            # Ignorer les navigations et autres événements non-actionnables
            if event_type not in ("click", "input"):
                continue
            
            # Déterminer le nom du champ
            label = event.get("field_label", "") or event.get("element_text", "") or ""
            selector = event.get("selector", "")
            element_tag = event.get("element_tag", "")
            element_name = event.get("element_name", "")

            field_name = map_field_name(label, selector, element_tag, element_name)

            # Fusion Chrono Relais : garder seulement le premier (#bt868BQ, #bt9350W, etc.)
            if field_name == "chronorelais" and "chronorelais" in used_field_names:
                continue
            
            # Éviter les doublons
            original_name = field_name
            counter = 1
            while field_name in used_field_names:
                counter += 1
                field_name = f"{original_name}_{counter}"
            used_field_names.add(field_name)
            
            # Ajouter à la phase
            config["injection_phases"][phase_name].append(field_name)
            
            # Générer la config du sélecteur
            selector_config = generate_selector_config(event, field_name)
            
            # Checkbox ou selector normal ?
            if is_checkbox_field(event):
                config["checkboxes"][field_name] = {
                    "selector": selector_config["selector"],
                    "wait_after": 0.5,
                    "verification_method": "visual"
                }
            else:
                config["selectors"][field_name] = selector_config
    
    if platform:
        config["_platform"] = platform
        if not config["phases_order"] and platform_templates.get(platform, {}).get("phases_order_fallback"):
            config["phases_order"] = list(platform_templates[platform]["phases_order_fallback"])
    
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
    if "error_handlers" not in exec_settings:
        exec_settings["error_handlers"] = []
    if "pre_purchase_wait" not in exec_settings:
        exec_settings["pre_purchase_wait"] = defaults.get("execution_settings", {}).get("pre_purchase_wait", {"enabled": False, "wait_for_selector": "", "check_interval_seconds": 2, "timeout_seconds": 300})
    config["execution_settings"] = exec_settings
    return config


def validate_site_config(config: Dict, strict: bool = False) -> Tuple[bool, int, List[str]]:
    """
    Valide la structure d'un site_config généré.
    Retourne (ok, score, messages).
    score: 0-100. strict=True => échoue si score < 100.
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
    for key in optional:
        if key not in config:
            score -= 2
    score = max(0, min(100, score))
    ok = score == 100 if strict else score >= 70
    return (ok, score, messages)


# ========== SAUVEGARDE ==========
def save_site_config(config: Dict, site_name: str) -> Path:
    """Sauvegarde le site_config.json."""
    SITE_CONFIGS_DIR.mkdir(exist_ok=True)
    
    filename = f"{site_name}.json"
    output_path = SITE_CONFIGS_DIR / filename
    
    # Éviter d'écraser un fichier existant sans confirmation
    if output_path.exists():
        print(f"\n  {Colors.YELLOW}[!] {filename} existe déjà.{Colors.RESET}")
        print(f"  Écraser ? [o/N] : ", end="")
        try:
            if input().strip().lower() != 'o':
                # Générer un nom alternatif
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
        except Exception as e:
            print(f"  {Colors.YELLOW}[skip] {path.name}: {e}{Colors.RESET}")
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


# ========== MAIN ==========
def main():
    """Point d'entrée principal. Option --strict : validation stricte. Option --migrate : migrer les JSON existants."""
    strict = "--strict" in sys.argv
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    if "--migrate" in sys.argv:
        dry_run = "--dry-run" in sys.argv
        title = _msg("atsc_migrate_title", "Migration des site_configs (défauts manquants)")
        print(f"\n  {Colors.CYAN}{title}{' [dry-run]' if dry_run else ''}{Colors.RESET}\n")
        return run_migration(dry_run=dry_run)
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
        print(f"      {_msg('atsc_no_auto_hint', 'Lancez d\'abord session_to_auto.py ou site_recorder.py')}")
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
    ok, score, messages = validate_site_config(config, strict=strict)
    if messages:
        print(f"  {Colors.YELLOW}[Validation]{Colors.RESET} score={score}/100: {'; '.join(messages)}")
    else:
        print(f"  {Colors.GREEN}[Validation]{Colors.RESET} score={score}/100 OK")
    if strict and not ok:
        print(f"  {Colors.RED}[--strict] Score insuffisant (100 requis). Fichier non sauvegardé.{Colors.RESET}")
        return 1
    output_path = save_site_config(config, site_name)
    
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
