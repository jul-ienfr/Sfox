#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Checkout Hybride - Achat + Apprentissage sur blocage

Execute le checkout normalement. Quand une etape bloque (clic ou remplissage echoue),
passe en mode apprentissage : vous cliquez vous-meme, l'action est capturee.
En fin de session : revue interactive pour accepter/refuser chaque element appris.

Refactoring v2 (Sprint 0) :
- Classe HybridSession (remplace 5 globales)
- Import recording_engine (EventCapture, KeyboardListener)
- Sessions persistantes avec autosave
"""

import json
import re
import sys
import time
import uuid
import datetime
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent.parent))

from core import Colors, display_profiles, print_header, print_separator, resize_console
from core import BASE_DIR, DATA_DIR, SITE_CONFIGS_DIR, PROFILES_DIR
from core.exceptions import (
    ConfigurationError, CheckoutError, NetworkError,
    SelectorNotFound, CheckoutTimeoutError
)

from recording_engine import EventCapture, KeyboardListener, PageHealthCheck, DialogHandler, FrameInjector

# ========== BROWSER USE (graceful degradation) ==========
def _try_browser_use(func_name: str, *args, **kwargs):
    """Try Browser Use, return None if unavailable. Never blocks checkout."""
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

# Repertoire des sessions hybrides
HYBRID_SESSIONS_DIR = DATA_DIR / "hybrid_sessions"

# Timeout par defaut pour l'attente d'action utilisateur (secondes)
DEFAULT_HYBRID_TIMEOUT_SEC = 120

# Repertoires pour snapshots DOM et rapports (#31)
HYBRID_DOM_DIR = DATA_DIR / "hybrid_dom"
HYBRID_REPORTS_DIR = DATA_DIR / "hybrid_reports"

# Champs sensibles : capturer le type mais PAS la valeur
SENSITIVE_FIELD_TYPES = {"card_number", "cvv", "password", "cc-number", "cc-csc"}

# Script supervised_recorder.js (charge une seule fois)
_SUPERVISED_SCRIPT_CACHE: Optional[str] = None

# Default keybindings (#36)
DEFAULT_KEYBINDINGS = {
    "retry": "F2", "pass": "F3", "stop": "F5",
    "drop": "F6", "add_mode": "F8", "undo": "F9",
}

# Session retention defaults (#37)
DEFAULT_SESSION_RETENTION_DAYS = 7
DEFAULT_INPROGRESS_RETENTION_HOURS = 24


# ========== CONSOLE HELPERS (#33) ==========

def _print_section(title: str, color: str = "CYAN", width: int = 60):
    """Affiche un titre de section encadre avec separateurs visuels (#33)."""
    c = getattr(Colors, color.upper(), Colors.CYAN)
    print(f"\n  {c}{'=' * width}{Colors.RESET}")
    print(f"  {c}   {title}{Colors.RESET}")
    print(f"  {c}{'=' * width}{Colors.RESET}")


def _print_phase_summary(phase: str, ok: int, fail: int, learned: int):
    """Resume compact apres chaque phase (#33)."""
    total = ok + fail
    if total == 0:
        return
    parts = []
    if ok:
        parts.append(f"{Colors.GREEN}{ok} OK{Colors.RESET}")
    if fail:
        parts.append(f"{Colors.RED}{fail} echec{Colors.RESET}")
    if learned:
        parts.append(f"{Colors.MAGENTA}{learned} appris{Colors.RESET}")
    summary = " | ".join(parts)
    print(f"  {Colors.CYAN}[{phase}]{Colors.RESET} {summary} ({total} etapes)")


# ========== CONFIGURABLE KEYBINDINGS (#36) ==========

def _load_hybrid_keybindings() -> dict:
    """Charge les raccourcis clavier depuis data/settings.json (#36).

    Retourne un dict {action: key} (ex: {"retry": "F2", ...}).
    """
    bindings = dict(DEFAULT_KEYBINDINGS)
    try:
        settings_path = DATA_DIR / "settings.json"
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                settings = json.load(f)
            hybrid = settings.get("hybrid", {})
            custom = hybrid.get("hybrid_keybindings", {})
            if custom and isinstance(custom, dict):
                for action in DEFAULT_KEYBINDINGS:
                    if action in custom and isinstance(custom[action], str):
                        bindings[action] = custom[action]
    except (json.JSONDecodeError, OSError):
        pass
    return bindings


# ========== SESSION CLEANUP (#37) ==========

def _cleanup_old_sessions(retention_days: int = DEFAULT_SESSION_RETENTION_DAYS,
                           inprogress_hours: int = DEFAULT_INPROGRESS_RETENTION_HOURS):
    """Supprime les sessions anciennes au demarrage (#37).

    - abandoned > retention_days jours : supprimees
    - in_progress > inprogress_hours heures : supprimees (crash probable)
    - merged : conservees (historique)
    """
    if not HYBRID_SESSIONS_DIR.exists():
        return
    now = datetime.datetime.now()
    cleaned = 0
    for p in list(HYBRID_SESSIONS_DIR.glob("*.json")):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
            status = data.get("status", "")
            last_update = data.get("last_update", "")
            if not last_update:
                continue
            updated = datetime.datetime.fromisoformat(last_update)
            age = now - updated

            if status == "abandoned" and age.days >= retention_days:
                p.unlink(missing_ok=True)
                cleaned += 1
            elif status == "in_progress" and age.total_seconds() >= inprogress_hours * 3600:
                p.unlink(missing_ok=True)
                cleaned += 1
        except (json.JSONDecodeError, OSError, ValueError, KeyError):
            continue
    return cleaned


def _load_supervised_script() -> str:
    """Charge supervised_recorder.js depuis le disque (cache en memoire)."""
    global _SUPERVISED_SCRIPT_CACHE
    if _SUPERVISED_SCRIPT_CACHE is None:
        script_path = Path(__file__).parent / "supervised_recorder.js"
        if script_path.exists():
            _SUPERVISED_SCRIPT_CACHE = script_path.read_text(encoding="utf-8")
        else:
            _SUPERVISED_SCRIPT_CACHE = ""
    return _SUPERVISED_SCRIPT_CACHE


def _infer_field_type(event: dict) -> Optional[str]:
    """Infere le type de champ a partir des attributs de l'event.

    Utilise AUTOCOMPLETE_MAP et FIELD_MAPPING_PATTERNS de field_patterns.py.
    Retourne le nom standard (email, first_name, etc.) ou None.
    """
    try:
        from field_patterns import AUTOCOMPLETE_MAP, FIELD_MAPPING_PATTERNS
        import re
    except ImportError:
        return None

    # 1. Autocomplete (priorite haute)
    autocomplete = event.get("autocomplete") or event.get("element_autocomplete") or ""
    if autocomplete and autocomplete in AUTOCOMPLETE_MAP:
        return AUTOCOMPLETE_MAP[autocomplete]

    # 2. Regex sur name, id, placeholder
    search_text = " ".join(filter(None, [
        event.get("element_name") or event.get("name", ""),
        event.get("element_id") or event.get("id", ""),
        event.get("placeholder", ""),
        event.get("element_text", ""),
    ])).lower()

    if not search_text:
        return None

    for field_type, patterns in FIELD_MAPPING_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, search_text, re.IGNORECASE):
                return field_type

    return None


def _score_selector(selector: str, event: dict) -> int:
    """Score de confiance 0-100 pour un selecteur.

    data-testid=100, #id=80, [name]=75, [autocomplete]=70,
    tag.class=50, nth/path=30, unknown=10.
    """
    if not selector or selector == "unknown":
        return 10
    score = 50  # baseline

    if 'data-testid' in selector:
        score = 100
    elif selector.startswith('#'):
        score = 80
    elif '[name=' in selector:
        score = 75
    elif '[autocomplete=' in selector:
        score = 70
    elif ':nth' in selector or ' > ' in selector:
        score = 30

    # Malus pour chiffres dynamiques (ex: #field-12345)
    import re
    if re.search(r'\d{4,}', selector):
        score = max(score - 20, 10)

    # Bonus si des alternatives existent
    alts = event.get("selector_alternatives") or event.get("selector_alt") or []
    if alts:
        score = min(score + 5, 100)

    return score


def _build_learned_item(event: dict, step_name: str, phase: str) -> dict:
    """Construit un item d'apprentissage enrichi (valeur, type, score, interaction)."""
    selector = event.get("selector") or (event.get("selector_alternatives") or [None])[0] or "unknown"
    element_tag = event.get("element_tag", "")
    element_text = (event.get("element_text") or "")[:80]
    event_type = event.get("type", "click")

    # Interaction type
    if event_type in ("input", "change"):
        interaction_type = "input"
        tag_lower = (element_tag or "").lower()
        input_type = (event.get("element_type") or "").lower()
        if tag_lower == "select" or input_type == "select":
            interaction_type = "dropdown"
        elif input_type in ("checkbox", "radio"):
            interaction_type = "checkbox"
    else:
        interaction_type = "click"

    # Valeur capturee
    value_entered = event.get("human_value") or event.get("value") or None
    field_type = _infer_field_type(event)

    # Masquer les valeurs sensibles
    if field_type in SENSITIVE_FIELD_TYPES and value_entered:
        value_entered = f"[{field_type}]"

    # Score de confiance
    confidence = _score_selector(selector, event)

    item = {
        "step_name": step_name,
        "phase": phase,
        "selector": selector,
        "element_tag": element_tag,
        "element_text": element_text,
        "interaction_type": interaction_type,
        "value_entered": value_entered,
        "field_type": field_type,
        "confidence_score": confidence,
        "event": event,
        "timestamp": int(time.time() * 1000),
    }
    # Checkbox: capturer l'etat coche (#18)
    if interaction_type == "checkbox":
        item["checked_state"] = event.get("checked", event.get("element_checked", True))
        item["verification_method"] = "attribute" if event.get("element_type", "").lower() in ("checkbox", "radio") else "visual"
    # Dropdown: capturer texte et index de l'option (#19)
    if interaction_type == "dropdown":
        item["selected_text"] = event.get("selectedText") or event.get("element_text", "")
        item["selected_index"] = event.get("selectedIndex", -1)
    return item


def _pick_best_event(captured_events: list) -> dict:
    """Choisit le meilleur event parmi les captures (prefere click > input > change)."""
    for preferred in ("click", "human_click", "tap", "pointer", "mousedown"):
        for e in captured_events:
            if e.get("type") == preferred:
                return e
    # Si pas de click, prendre un input/change/correction
    for preferred in ("human_correction", "input", "change"):
        for e in captured_events:
            if e.get("type") == preferred:
                return e
    return captured_events[-1]


def _log_learned_item(logger, item: dict):
    """Affiche les details de l'item appris dans la console (#33 coloration enrichie)."""
    selector = item.get("selector", "?")[:60]
    confidence = item.get("confidence_score", 0)
    field_type = item.get("field_type")
    interaction = item.get("interaction_type", "click")
    step = item.get("step_name", "?")

    # Score colore (#33)
    if confidence >= 80:
        score_color = "GREEN"
    elif confidence >= 50:
        score_color = "YELLOW"
    else:
        score_color = "RED"

    parts = [f"[{confidence}%] {step} : {selector}"]
    if field_type:
        parts.append(f"type={field_type}")
    if interaction != "click":
        parts.append(f"inter={interaction}")
    value = item.get("value_entered")
    if value and not value.startswith("["):
        parts.append(f"val={value[:30]}")

    # MAGENTA pour apprentissage (#33)
    logger.write("APPRIS", " | ".join(parts), "MAGENTA")

    if confidence < 50:
        logger.write("WARN", "Selecteur fragile - risque d'echec sur prochain run", "YELLOW")


# ========== WEBSOCKET BROADCAST (#20) ==========

_ws_last_broadcast = 0.0  # Rate limiting : max 5 msg/sec


def _broadcast_hybrid(msg_type: str, data: dict):
    """Emet un evenement WebSocket sur le channel 'hybrid' (#20).

    Import optionnel : si websocket_handler n'est pas disponible, on skip.
    Rate limiting : max 5 messages/seconde.
    """
    global _ws_last_broadcast
    now = time.time()
    if now - _ws_last_broadcast < 0.2:  # 5 msg/sec
        return
    _ws_last_broadcast = now

    try:
        from addons.common import get_addon_paths
        ws_path = Path(get_addon_paths(__file__)["base_dir"]) / "addons" / "addon-dashboard" / "websocket_handler.py"
        # Alternative: import direct si le path est dans sys.path
        import importlib.util
        spec = importlib.util.spec_from_file_location("websocket_handler", str(ws_path))
        if spec and spec.loader:
            ws = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(ws)
            ws.broadcast_to_channel("hybrid", msg_type, data)
            return
    except Exception:
        pass

    # Fallback: essayer l'import direct
    try:
        sys.path.insert(0, str(Path(__file__).parent.parent / "addons" / "addon-dashboard"))
        from websocket_handler import broadcast_to_channel
        broadcast_to_channel("hybrid", msg_type, data)
    except Exception:
        pass


# ========== DIAGNOSTIC + SUGGESTIONS (#5, #7) ==========

def _diagnose_failure(page, step_name: str, s_data: dict, logger) -> dict:
    """Analyse la cause d'un echec avant de passer en mode apprentissage (#7).

    Tente de resoudre automatiquement (overlay, dialog).
    Retourne un dict diagnostic : {cause, detail, auto_resolved}.
    """
    diag = {"cause": "unknown", "detail": "", "auto_resolved": False}
    target_selector = s_data.get("selector") or s_data.get("sel") if s_data else None

    if not target_selector:
        diag["cause"] = "no_selector"
        diag["detail"] = "Pas de selecteur defini pour cette etape"
        logger.write("DIAG", f"[{step_name}] Pas de selecteur", "YELLOW")
        return diag

    # 1. Verifier si l'element existe dans le DOM
    try:
        el = page.query_selector(target_selector)
    except Exception:
        el = None

    if el is None:
        # Element absent - verifier les iframes
        try:
            in_iframe = False
            for frame in page.frames:
                if frame == page.main_frame:
                    continue
                try:
                    if frame.query_selector(target_selector):
                        in_iframe = True
                        diag["cause"] = "in_iframe"
                        diag["detail"] = f"Element trouve dans une iframe ({frame.url[:60]})"
                        logger.write("DIAG", f"[{step_name}] Element dans iframe: {frame.url[:60]}", "CYAN")
                        break
                except Exception:
                    continue
            if not in_iframe:
                diag["cause"] = "absent"
                diag["detail"] = "Element introuvable dans le DOM"
                logger.write("DIAG", f"[{step_name}] Element absent du DOM", "YELLOW")
        except Exception:
            diag["cause"] = "absent"
            diag["detail"] = "Element introuvable"
        return diag

    # 2. Element existe - verifier la visibilite
    try:
        visible = el.is_visible()
    except Exception:
        visible = False

    if not visible:
        diag["cause"] = "invisible"
        diag["detail"] = "Element present mais non visible (display:none, hidden, etc.)"
        logger.write("DIAG", f"[{step_name}] Element present mais invisible", "YELLOW")
        return diag

    # 3. Element visible - verifier si bloque par un overlay
    try:
        from checkout.field_safety import is_element_clickable, try_close_overlay
        clickable, reason = is_element_clickable(page, el)
        if not clickable:
            diag["cause"] = "overlay"
            diag["detail"] = f"Element bloque par overlay ({reason})"
            logger.write("DIAG", f"[{step_name}] Bloque par overlay: {reason}", "YELLOW")

            # Tenter de fermer l'overlay automatiquement
            if try_close_overlay(page, logger):
                diag["auto_resolved"] = True
                diag["detail"] += " → overlay ferme automatiquement"
                logger.write("DIAG", "Overlay ferme automatiquement - retry possible", "GREEN")
            return diag
    except ImportError:
        pass
    except Exception:
        pass

    # 4. Element visible et cliquable - cause inconnue (timing?)
    diag["cause"] = "timing"
    diag["detail"] = "Element visible et cliquable - echec possible dû au timing"
    logger.write("DIAG", f"[{step_name}] Cause probable: timing/race condition", "YELLOW")
    return diag


def _suggest_candidates(page, step_name: str, phase: str, logger) -> List[dict]:
    """Propose des elements candidats quand un step echoue (#5).

    Utilise scan_page_fields() et scan_page_buttons() de universal_field_scanner.
    Retourne les 3 meilleurs candidats tries par pertinence.
    """
    candidates = []
    try:
        from universal_field_scanner import scan_page_fields, scan_page_buttons
    except ImportError:
        logger.write("WARN", "universal_field_scanner non disponible pour suggestions", "YELLOW")
        return []

    step_lower = step_name.lower().replace("_", " ")
    is_verification = step_name.startswith("verification_failed:")

    # 1. Scanner les champs de formulaire
    try:
        fields = scan_page_fields(page)
        for f in fields:
            field_name = f.get("field_name", "")
            selector = f.get("selector", "")
            confidence = f.get("confidence", 0)

            # Calculer la pertinence avec le step echoue
            relevance = confidence
            fn_lower = field_name.lower()

            # Bonus si le nom matche partiellement le step_name
            if fn_lower in step_lower or step_lower in fn_lower:
                relevance += 30
            # Bonus si mots communs
            step_words = set(step_lower.split())
            field_words = set(fn_lower.replace("_", " ").split())
            common = step_words & field_words
            if common:
                relevance += 15 * len(common)

            candidates.append({
                "type": "field",
                "name": field_name,
                "selector": selector,
                "relevance": min(relevance, 100),
                "confidence": confidence,
                "interaction": f.get("interaction", "input"),
            })
    except Exception as e:
        logger.write("WARN", f"Scan champs echoue: {e}", "YELLOW")

    # 2. Scanner les boutons (seulement si ce n'est pas une verification de champs)
    if not is_verification:
        try:
            buttons = scan_page_buttons(page)
            for b in buttons:
                btn_type = b.get("button_type", "")
                selector = b.get("selector", "")
                confidence = b.get("confidence", 0)
                text = b.get("text", "")

                relevance = confidence
                bt_lower = btn_type.lower()
                if bt_lower in step_lower or step_lower in bt_lower:
                    relevance += 30
                step_words = set(step_lower.split())
                btn_words = set(bt_lower.replace("_", " ").split())
                if step_words & btn_words:
                    relevance += 15

                candidates.append({
                    "type": "button",
                    "name": btn_type,
                    "selector": selector,
                    "relevance": min(relevance, 100),
                    "confidence": confidence,
                    "text": text[:50],
                    "interaction": "click",
                })
        except Exception as e:
            logger.write("WARN", f"Scan boutons echoue: {e}", "YELLOW")

    # Trier par pertinence et retourner les 3 meilleurs
    candidates.sort(key=lambda c: -c["relevance"])
    top = candidates[:3]

    if top:
        logger.write("SUGGEST", f"{len(top)} candidat(s) trouves :", "CYAN")
        for i, c in enumerate(top, 1):
            name = c["name"]
            sel = c["selector"][:50]
            rel = c["relevance"]
            ctype = c["type"]
            extra = f' "{c["text"]}"' if c.get("text") else ""
            logger.write("SUGGEST", f"  [{i}] {ctype}:{name} ({rel}%) → {sel}{extra}", "CYAN")
    else:
        logger.write("SUGGEST", "Aucun candidat trouve sur la page", "YELLOW")

    return top


def _show_suggestions_in_overlay(page, candidates: List[dict]):
    """Affiche les suggestions dans l'overlay JS (#5 frontend)."""
    if not candidates:
        return
    try:
        # Construire le HTML des suggestions
        items_js = json.dumps([
            {"name": c["name"], "selector": c["selector"], "type": c["type"],
             "relevance": c["relevance"], "text": c.get("text", "")}
            for c in candidates
        ])
        page.evaluate(f"""() => {{
            if (!window._hybridShowStatus) return;
            const candidates = {items_js};
            // Creer le conteneur de suggestions
            let sugDiv = document.getElementById('_hybrid_suggestions');
            if (!sugDiv) {{
                sugDiv = document.createElement('div');
                sugDiv.id = '_hybrid_suggestions';
                sugDiv.style.cssText = 'position:fixed;top:42px;left:0;right:0;z-index:2147483646;' +
                    'background:rgba(20,20,40,0.94);padding:4px 12px;font:12px monospace;color:#ccc;' +
                    'display:flex;gap:8px;align-items:center;border-bottom:1px solid #444;';
                document.body.appendChild(sugDiv);
            }}
            let html = '<span style="color:#888;margin-right:4px;">Suggestions:</span>';
            candidates.forEach((c, i) => {{
                const color = c.relevance >= 70 ? '#2ecc71' : c.relevance >= 40 ? '#f39c12' : '#e74c3c';
                const label = c.text ? c.name + ' "' + c.text.substring(0, 20) + '"' : c.name;
                html += '<span style="cursor:pointer;padding:2px 8px;border-radius:3px;' +
                    'background:rgba(255,255,255,0.1);color:' + color + ';border:1px solid ' + color + ';" ' +
                    'onclick="(function(){{' +
                    'try{{document.querySelector(\\'' + c.selector.replace(/'/g, "\\\\'") + '\\').scrollIntoView({{block:\\'center\\'}});' +
                    'document.querySelector(\\'' + c.selector.replace(/'/g, "\\\\'") + '\\').click();}}catch(e){{}}' +
                    '}})()" title="' + c.selector.substring(0, 60) + '">[' + (i+1) + '] ' + label + ' (' + c.relevance + '%)</span>';
            }});
            sugDiv.innerHTML = html;
        }}""")
    except Exception:
        pass


def _cleanup_suggestions_overlay(page):
    """Nettoie le conteneur de suggestions de l'overlay."""
    try:
        page.evaluate("() => { const s = document.getElementById('_hybrid_suggestions'); if (s) s.remove(); }")
    except Exception:
        pass


# ========== CROSS-SESSION LEARNING (#11) ==========

LEARNING_DIR = DATA_DIR / "hybrid_learning"


def _load_learning_history(domain: str) -> dict:
    """Charge l'historique d'apprentissage cumule pour un domaine."""
    LEARNING_DIR.mkdir(parents=True, exist_ok=True)
    path = LEARNING_DIR / f"{domain}.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"domain": domain, "selectors": {}, "updated_at": ""}


def _save_learning_history(domain: str, history: dict):
    """Sauvegarde l'historique d'apprentissage cumule pour un domaine."""
    LEARNING_DIR.mkdir(parents=True, exist_ok=True)
    history["updated_at"] = datetime.datetime.now().isoformat()
    path = LEARNING_DIR / f"{domain}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def _update_learning_history(domain: str, session: "HybridSession", step_results: dict = None):
    """Met a jour l'historique cross-session apres un run.

    step_results : dict optionnel {step_name: "ok"|"fail"|"learned"} du run courant.
    """
    history = _load_learning_history(domain)
    selectors = history.setdefault("selectors", {})

    # 1. Integrer les items appris cette session
    for item in session.learned_items:
        step = item.get("step_name", "")
        if not step:
            continue
        entry = selectors.setdefault(step, {
            "success_count": 0, "fail_count": 0, "learned_count": 0,
            "last_selector": "", "last_confidence": 0,
        })
        entry["learned_count"] = entry.get("learned_count", 0) + 1
        entry["last_selector"] = item.get("selector", "")
        entry["last_confidence"] = item.get("confidence_score", 0)
        entry["last_session"] = session.session_id

    # 2. Integrer les resultats par step si fournis
    if step_results:
        for step, result in step_results.items():
            entry = selectors.setdefault(step, {
                "success_count": 0, "fail_count": 0, "learned_count": 0,
                "last_selector": "", "last_confidence": 0,
            })
            if result == "ok":
                entry["success_count"] = entry.get("success_count", 0) + 1
                entry["fail_count"] = 0  # Reset consecutive fails
            elif result == "fail":
                entry["fail_count"] = entry.get("fail_count", 0) + 1

    # 3. Integrer les diagnostics (compteur d'echecs)
    for diag in session.diagnostics:
        step = diag.get("step_name", "")
        if not step:
            continue
        entry = selectors.setdefault(step, {
            "success_count": 0, "fail_count": 0, "learned_count": 0,
            "last_selector": "", "last_confidence": 0,
        })
        if not diag.get("auto_resolved"):
            entry["fail_count"] = entry.get("fail_count", 0) + 1

    _save_learning_history(domain, history)
    return history


def _get_learning_recommendations(domain: str, promote_threshold: int = 5,
                                   remove_threshold: int = 5) -> dict:
    """Analyse l'historique et genere des recommandations.

    Retourne {promote: [(step, selector)], remove: [step], fragile: [step]}.
    """
    history = _load_learning_history(domain)
    selectors = history.get("selectors", {})

    promote = []
    remove = []
    fragile = []

    for step, entry in selectors.items():
        success = entry.get("success_count", 0)
        fail = entry.get("fail_count", 0)
        learned = entry.get("learned_count", 0)
        last_sel = entry.get("last_selector", "")
        confidence = entry.get("last_confidence", 0)

        # Promouvoir apres N succes consecutifs
        if success >= promote_threshold and last_sel:
            promote.append((step, last_sel))

        # Supprimer apres N echecs sans apprentissage
        if fail >= remove_threshold and learned == 0:
            remove.append(step)

        # Fragile : echecs recurrents meme avec apprentissage
        if fail >= 3 and confidence < 50:
            fragile.append(step)

    return {"promote": promote, "remove": remove, "fragile": fragile}


# ========== REPLAY (#10) ==========

def replay_learned_session(page, session: "HybridSession", logger=None) -> List[dict]:
    """Rejoue les actions apprises d'une session pour validation.

    Pour chaque item : trouver l'element, verifier visibilite, simuler l'action.
    Retourne une liste de rapports {step, found, visible, clickable, result, selector}.
    """
    results = []

    for item in session.learned_items:
        step_name = item.get("step_name", "?")
        selector = item.get("selector", "")
        interaction = item.get("interaction_type", "click")
        value = item.get("value_entered")

        report = {
            "step": step_name,
            "selector": selector,
            "found": False,
            "visible": False,
            "clickable": False,
            "result": "fail",
            "error": None,
        }

        if not selector:
            report["error"] = "no_selector"
            results.append(report)
            if logger:
                logger.write("REPLAY", f"[SKIP] {step_name} : pas de selecteur", "YELLOW")
            continue

        # 1. Trouver l'element
        try:
            el = page.query_selector(selector)
        except Exception as e:
            report["error"] = str(e)[:80]
            results.append(report)
            if logger:
                logger.write("REPLAY", f"[FAIL] {step_name} : erreur query_selector", "RED")
            continue

        if el is None:
            # Essayer dans les iframes
            for frame in page.frames:
                if frame == page.main_frame:
                    continue
                try:
                    el = frame.query_selector(selector)
                    if el:
                        break
                except Exception:
                    continue

        report["found"] = el is not None
        if not el:
            report["error"] = "not_found"
            results.append(report)
            if logger:
                logger.write("REPLAY", f"[FAIL] {step_name} : element introuvable ({selector[:40]})", "RED")
            continue

        # 2. Verifier visibilite
        try:
            report["visible"] = el.is_visible()
        except Exception:
            report["visible"] = False

        # 3. Verifier clickabilite
        try:
            from checkout.field_safety import is_element_clickable
            clickable, _ = is_element_clickable(page, el)
            report["clickable"] = clickable
        except (ImportError, Exception):
            report["clickable"] = report["visible"]

        # 4. Simuler l'action
        try:
            if interaction == "click":
                el.click(timeout=3000)
                report["result"] = "ok"
            elif interaction == "input" and value and not value.startswith("["):
                el.fill(value, timeout=3000)
                report["result"] = "ok"
            elif interaction == "dropdown":
                if value and not value.startswith("["):
                    el.select_option(value=value, timeout=3000)
                report["result"] = "ok"
            elif interaction == "checkbox":
                el.click(timeout=3000)
                report["result"] = "ok"
            else:
                # Click par defaut pour les types inconnus ou valeurs masquees
                el.click(timeout=3000)
                report["result"] = "ok"
        except Exception as e:
            report["error"] = str(e)[:80]
            report["result"] = "fail"

        results.append(report)
        status = "OK" if report["result"] == "ok" else "FAIL"
        color = "GREEN" if report["result"] == "ok" else "RED"
        if logger:
            logger.write("REPLAY", f"[{status}] {step_name} : {selector[:40]}", color)

    # Resume
    ok_count = sum(1 for r in results if r["result"] == "ok")
    fail_count = len(results) - ok_count
    if logger:
        logger.write("REPLAY", f"Resume : {ok_count} OK / {fail_count} echec(s) sur {len(results)}", "CYAN")

    return results


# ========== STEP-BY-STEP MODE (#12) ==========

def _step_by_step_pause(page, step_name: str, phase: str, action_result: str,
                          selector: str, logger, session: "HybridSession") -> str:
    """Pause apres chaque action reussie en mode step-by-step.

    Affiche l'action effectuee dans l'overlay et attend la commande.
    Retourne "continue", "skip", "stop", ou "edit".
    """
    # Afficher dans la console
    logger.write("STEP", f"[{phase}] {step_name} → {action_result}", "CYAN")
    logger.write("STEP", f"  Selecteur: {selector[:60]}", "CYAN")
    logger.write("STEP", "  Enter/F2:Continuer  F3:Passer  F5:Stop  E:Editer", "YELLOW")

    # Afficher dans l'overlay
    try:
        msg = f"Step-by-step: {step_name} ({action_result}) — Enter pour continuer"
        page.evaluate(f"() => {{ if (window._hybridShowStatus) window._hybridShowStatus('{msg}', 'info'); }}")
    except Exception:
        pass

    choice = ""

    if sys.platform == "win32":
        # Win32 polling
        try:
            import ctypes
            GetAsyncKeyState = ctypes.windll.user32.GetAsyncKeyState
            VK_RETURN = 0x0D
            VK_E = 0x45
            VK_F2 = 0x71
            VK_F3 = 0x72
            VK_F5 = 0x74

            deadline = time.time() + DEFAULT_HYBRID_TIMEOUT_SEC
            while not choice:
                if time.time() > deadline:
                    choice = "continue"
                    break
                if GetAsyncKeyState(VK_RETURN) & 0x8000 or GetAsyncKeyState(VK_F2) & 0x8000:
                    choice = "continue"
                elif GetAsyncKeyState(VK_F3) & 0x8000:
                    choice = "skip"
                elif GetAsyncKeyState(VK_F5) & 0x8000:
                    choice = "stop"
                elif GetAsyncKeyState(VK_E) & 0x8000:
                    choice = "edit"
                try:
                    page.wait_for_timeout(100)
                except Exception:
                    time.sleep(0.1)
        except (ImportError, OSError):
            # Non-win32 ou erreur ctypes
            try:
                rep = input("  [Enter] Continuer  [S] Skip  [Q] Stop  [E] Editer : ").strip().upper()
            except (EOFError, KeyboardInterrupt):
                rep = ""
            choice = {"S": "skip", "Q": "stop", "E": "edit"}.get(rep, "continue")
    else:
        try:
            rep = input("  [Enter] Continuer  [S] Skip  [Q] Stop  [E] Editer : ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            rep = ""
        choice = {"S": "skip", "Q": "stop", "E": "edit"}.get(rep, "continue")

    return choice


# ========== P2 - INTELLIGENCE ==========

# Mapping CheckoutState → nom de phase config (#23)
_STATE_TO_PHASE = {
    "cart": "phase_1",
    "shipping_info": "phase_2",
    "shipping_method": "phase_3",
    "billing_info": "phase_4",
    "payment": "phase_5",
    "review": "phase_review",
    "confirm": "phase_confirm",
    "success": "phase_success",
}


def _detect_current_phase(page, logger) -> Optional[str]:
    """Detecte la phase courante via CheckoutStateMachine (#23).

    Retourne le nom de phase config (phase_1, phase_2, etc.) ou None.
    """
    try:
        from checkout.advanced import CheckoutStateMachine
    except ImportError:
        return None

    try:
        sm = CheckoutStateMachine()
        state = sm.detect_current_state(page)
        state_name = state.value if state else None
        phase = _STATE_TO_PHASE.get(state_name)

        if phase:
            logger.write("PHASE", f"Phase detectee: {state_name} → {phase}", "CYAN")
        return phase
    except Exception:
        return None


def _ab_test_selectors(page, config: dict, domain: str, logger) -> dict:
    """Teste les selecteurs primaires vs appris (#25).

    Compare les selecteurs du config avec ceux appris en cross-session.
    Retourne {step: "primary"|"learned"|"both_ok"|"both_fail"}.
    """
    history = _load_learning_history(domain)
    selectors_data = history.get("selectors", {})
    results = {}

    config_selectors = config.get("selectors", {})

    for step, entry in selectors_data.items():
        last_sel = entry.get("last_selector", "")
        if not last_sel or step not in config_selectors:
            continue

        primary_sel = config_selectors[step].get("selector", "")
        if not primary_sel or primary_sel == last_sel:
            continue

        # Test primary
        primary_ok = False
        learned_ok = False
        try:
            el = page.query_selector(primary_sel)
            if el and el.is_visible():
                primary_ok = True
        except Exception:
            pass

        try:
            el = page.query_selector(last_sel)
            if el and el.is_visible():
                learned_ok = True
        except Exception:
            pass

        if primary_ok and learned_ok:
            results[step] = "both_ok"
        elif primary_ok:
            results[step] = "primary"
            logger.write("A/B", f"{step}: selecteur original restaure", "GREEN")
        elif learned_ok:
            results[step] = "learned"
            logger.write("A/B", f"{step}: selecteur appris seul fonctionne → promotion", "YELLOW")
        else:
            results[step] = "both_fail"

    # Sauvegarder les resultats dans l'historique
    for step, result in results.items():
        entry = selectors_data.setdefault(step, {
            "success_count": 0, "fail_count": 0, "learned_count": 0,
            "last_selector": "", "last_confidence": 0,
        })
        if result == "primary":
            entry["success_count"] = entry.get("success_count", 0) + 1
        elif result == "learned":
            entry["learned_success"] = entry.get("learned_success", 0) + 1

    if results:
        _save_learning_history(domain, history)

    return results


def _track_timing_recommendations(session: "HybridSession", logger):
    """Analyse les timings de la session et genere des recommandations (#26)."""
    if not session.learned_items:
        return

    timings = []
    for item in session.learned_items:
        reaction_time = item.get("reaction_time_sec")
        if reaction_time is not None:
            timings.append(reaction_time)

    if not timings:
        return

    avg = sum(timings) / len(timings)
    logger.write("TIMING", f"Temps moyen de reaction: {avg:.1f}s ({len(timings)} actions)", "CYAN")

    # Actions lentes : suggerer wait_before
    slow_items = [item for item in session.learned_items
                  if (item.get("reaction_time_sec") or 0) > 3]
    if slow_items:
        logger.write("TIMING", f"{len(slow_items)} action(s) > 3s - suggerer wait_before", "YELLOW")
        for item in slow_items[:5]:
            step = item.get("step_name", "?")
            rt = item.get("reaction_time_sec", 0)
            logger.write("TIMING", f"  → {step}: {rt:.1f}s", "YELLOW")

    # Actions avec delai post-action : suggerer wait_after
    post_delays = [item for item in session.learned_items
                   if (item.get("post_action_delay_sec") or 0) > 2]
    if post_delays:
        logger.write("TIMING", f"{len(post_delays)} action(s) avec delai > 2s - suggerer wait_after", "YELLOW")

    if avg > 30:
        logger.write("TIMING", "Temps moyen > 30s - envisager le mode observation", "YELLOW")
    elif avg < 3 and len(timings) >= 3:
        logger.write("TIMING", "Temps moyen < 3s - la config semble suffisante (hybride peu utile)", "GREEN")


def _detect_patterns(session: "HybridSession", logger) -> list:
    """Detecte les enchainements recurrents dans les actions apprises (#27).

    Groupe les actions consecutives par phase pour identifier des sequences.
    """
    items = session.learned_items
    if len(items) < 2:
        return []

    # Grouper les actions par phase
    selector_chains = []
    current_chain = [items[0].get("selector", "")]
    current_phase = items[0].get("phase", "")

    for item in items[1:]:
        if item.get("phase") == current_phase:
            current_chain.append(item.get("selector", ""))
        else:
            if len(current_chain) >= 2:
                selector_chains.append({
                    "phase": current_phase,
                    "selectors": current_chain,
                    "count": len(current_chain),
                    "steps": [it.get("step_name", "") for it in items
                              if it.get("phase") == current_phase],
                })
            current_chain = [item.get("selector", "")]
            current_phase = item.get("phase", "")

    if len(current_chain) >= 2:
        selector_chains.append({
            "phase": current_phase,
            "selectors": current_chain,
            "count": len(current_chain),
        })

    if selector_chains:
        logger.write("PATTERN", f"{len(selector_chains)} enchainement(s) detecte(s)", "CYAN")
        for chain in selector_chains:
            phase = chain["phase"]
            count = chain["count"]
            logger.write("PATTERN",
                         f"  Phase '{phase}': {count} actions consecutives", "CYAN")

    return selector_chains


def _detect_navigation_after_action(page, pre_url: str, logger) -> dict:
    """Detecte la navigation apres une action utilisateur (#28).

    Surveille page.url pendant 3s apres un clic capture.
    Retourne {navigated, spa, new_url, wait_after_navigation}.
    """
    result = {"navigated": False, "spa": False, "new_url": "",
              "wait_after_navigation": False}

    # Surveiller l'URL pendant 3s
    deadline = time.time() + 3.0
    while time.time() < deadline:
        try:
            current_url = page.url
            if current_url != pre_url:
                result["navigated"] = True
                result["new_url"] = current_url
                result["wait_after_navigation"] = True
                logger.write("NAV", f"Navigation detectee: {current_url[:60]}", "CYAN")
                return result
        except Exception:
            break
        try:
            page.wait_for_timeout(300)
        except Exception:
            time.sleep(0.3)

    # Pas de navigation URL - verifier si SPA (DOM change)
    try:
        dom_changed = page.evaluate("""() => {
            const main = document.querySelector('main, [role="main"], #content, .content, #main');
            if (main && !main.querySelector('form')) return true;
            return false;
        }""")
        if dom_changed:
            result["spa"] = True
            logger.write("NAV", "SPA: changement DOM detecte sans navigation", "CYAN")
    except Exception:
        pass

    return result


def _auto_name_step(event: dict) -> str:
    """Genere automatiquement un nom de step depuis les attributs de l'element (#29).

    Ordre de priorite :
    1. _infer_field_type (autocomplete + regex patterns)
    2. element name/id nettoye
    3. tag + text fallback
    """
    # 1. Inference par field_patterns
    inferred = _infer_field_type(event)
    if inferred:
        return inferred

    # 2. Nom depuis attributs HTML
    name = event.get("element_name") or event.get("name", "")
    el_id = event.get("element_id") or event.get("id", "")
    autocomplete = event.get("autocomplete") or event.get("element_autocomplete", "")

    for attr in [name, el_id, autocomplete]:
        if attr and len(attr) >= 2:
            clean = re.sub(r'[^a-zA-Z0-9_]', '_', attr)
            clean = re.sub(r'_+', '_', clean).strip('_').lower()
            if clean and len(clean) >= 2 and not re.match(r'^\d+$', clean):
                return clean[:40]

    # 3. Fallback: tag + text
    tag = (event.get("element_tag") or "").lower()
    text = (event.get("element_text") or "")[:30].strip()

    if text:
        safe = re.sub(r'[^a-z0-9_]', '_', text.lower())
        safe = re.sub(r'_+', '_', safe).strip('_')[:20]
        if safe:
            prefix = "btn" if tag in ("button", "a", "input") else "field"
            return f"{prefix}_{safe}"

    if tag:
        return f"{tag}_action"

    return "etape_ajout"


def _suggest_missing_phases(session: "HybridSession", config: dict, logger):
    """Analyse les echecs et suggere des phases manquantes (#30).

    - Alerte si >50% des steps d'une phase echouent (phase obsolete)
    - Propose de creer de nouvelles phases pour les steps orphelins
    """
    injection_phases = config.get("injection_phases", {})

    # 1. Compter echecs par phase
    phase_failures = {}
    phase_totals = {}

    for diag in session.diagnostics:
        phase = diag.get("phase", "")
        if not phase:
            continue
        phase_totals[phase] = phase_totals.get(phase, 0) + 1
        if not diag.get("auto_resolved"):
            phase_failures[phase] = phase_failures.get(phase, 0) + 1

    # Alerter si >50% des steps d'une phase echouent
    for phase, failures in phase_failures.items():
        total = phase_totals.get(phase, 1)
        rate = failures / total
        if rate > 0.5 and total >= 2:
            logger.write("PHASE", f"Phase '{phase}': {failures}/{total} echecs "
                         f"({rate:.0%}) - semble obsolete", "YELLOW")

    # 2. Steps appris hors phase existante
    existing_steps = set()
    for phase_steps in injection_phases.values():
        if isinstance(phase_steps, list):
            existing_steps.update(phase_steps)

    orphan_items = [item for item in session.learned_items
                    if item.get("step_name") and item["step_name"] not in existing_steps]

    if orphan_items:
        phase_groups = {}
        for item in orphan_items:
            phase = item.get("phase", "new_phase")
            phase_groups.setdefault(phase, []).append(item["step_name"])

        for phase, steps in phase_groups.items():
            if phase not in injection_phases:
                logger.write("PHASE", f"Nouvelle phase suggeree '{phase}': "
                             f"{', '.join(steps[:5])}", "CYAN")

    # 3. Utiliser detect_phases pour deviner les noms de phase
    try:
        from auto_to_site_config import detect_phases
        # On ne peut appeler detect_phases qu'avec des donnees de session
        # Ici on log juste la suggestion
        if orphan_items:
            logger.write("PHASE", "Utilisez --observe pour construire un site_config "
                         "avec les phases detectees automatiquement", "CYAN")
    except ImportError:
        pass


def _snapshot_dom(page, domain: str, step_name: str, logger) -> Optional[str]:
    """Capture un snapshot DOM partiel pour debug (#31).

    Limite a 500KB, rotation 10 derniers par domaine.
    Retourne le chemin du fichier ou None.
    """
    HYBRID_DOM_DIR.mkdir(parents=True, exist_ok=True)

    try:
        content = page.content()
        if len(content) > 500_000:
            content = content[:500_000] + "\n<!-- TRONQUE A 500KB -->"

        safe_step = re.sub(r'[^a-zA-Z0-9_]', '_', step_name)[:40]
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{domain}_{safe_step}_{ts}.html"
        path = HYBRID_DOM_DIR / filename
        path.write_text(content, encoding="utf-8")

        # Rotation: garder les 10 derniers par domaine
        existing = sorted(HYBRID_DOM_DIR.glob(f"{domain}_*.html"),
                          key=lambda p: p.stat().st_mtime)
        while len(existing) > 10:
            oldest = existing.pop(0)
            try:
                oldest.unlink()
            except OSError:
                pass

        return str(path)
    except Exception as e:
        logger.write("DOM", f"Snapshot DOM echoue: {e}", "YELLOW")
        return None


def _export_session_report(session: "HybridSession", domain: str, config: dict, logger):
    """Exporte un rapport JSON + resume texte de la session (#31).

    Rapport JSON dans data/hybrid_reports/{domain}_{date}.json.
    Resume texte dans la console.
    Accessible depuis le dashboard via /api/recorder/hybrid/reports.
    """
    HYBRID_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    # Stats
    ok_count = sum(1 for d in session.diagnostics if d.get("auto_resolved"))
    fail_count = len(session.diagnostics) - ok_count

    report = {
        "session_id": session.session_id,
        "domain": domain,
        "url": session.start_url,
        "profile": session.profile_name,
        "status": session.status,
        "started_at": session.started_at,
        "ended_at": datetime.datetime.now().isoformat(),
        "stats": {
            "learned_items": len(session.learned_items),
            "steps_removed": len(session.steps_to_remove),
            "diagnostics_total": len(session.diagnostics),
            "auto_resolved": ok_count,
            "failures": fail_count,
            "healing_entries": len(session.healing_log),
        },
        "learned_items": session.learned_items,
        "steps_to_remove": session.steps_to_remove,
        "diagnostics": session.diagnostics,
        "healing_log": session.healing_log,
    }

    # JSON
    json_path = HYBRID_REPORTS_DIR / f"{domain}_{ts}.json"
    try:
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        logger.write("REPORT", f"Rapport sauvegarde: {json_path.name}", "CYAN")
    except OSError as e:
        logger.write("WARN", f"Erreur sauvegarde rapport: {e}", "YELLOW")

    # Resume texte en console
    _print_section("RAPPORT DE SESSION", "CYAN")
    print(f"    Session  : {session.session_id}")
    print(f"    Domaine  : {domain}")
    print(f"    URL      : {session.start_url[:60]}")
    print(f"    Profil   : {session.profile_name}")
    print(f"    Status   : {session.status}")
    print(f"    Appris   : {len(session.learned_items)} element(s)")
    print(f"    Supprimes: {len(session.steps_to_remove)} etape(s)")
    print(f"    Diag     : {len(session.diagnostics)} ({ok_count} auto-resolus)")
    print(f"    Healing  : {len(session.healing_log)} selecteur(s)")
    print(f"    Rapport  : {json_path.name}")


def _pre_scan_selectors(page, config: dict, logger) -> dict:
    """Pre-scan des selecteurs avant execution (#32).

    Scanne TOUS les selecteurs du config et retourne un bilan.
    Retourne {total, found, missing, rate, recommendation}.
    """
    # Appeler la validation existante si disponible
    try:
        from checkout.validation import pre_checkout_validation
        pre_checkout_validation(page, config, logger)
    except ImportError:
        pass

    # Scan detaille de TOUS les selecteurs
    selectors = config.get("selectors", {})
    total = 0
    found = 0
    missing = []

    for field_name, s_data in selectors.items():
        sel = s_data.get("selector", "")
        if not sel:
            continue
        total += 1
        try:
            el = page.query_selector(sel)
            if el:
                found += 1
            else:
                missing.append(field_name)
        except Exception:
            missing.append(field_name)

    rate = found / max(total, 1)

    recommendation = ""
    if rate == 0 and total > 0:
        recommendation = "zero_match"
        logger.write("SCAN", f"0/{total} selecteurs trouves - config probablement obsolete", "RED")
        logger.write("SCAN", "Suggestion: enregistrer depuis zero (site_recorder.py)", "RED")
    elif rate < 0.3:
        recommendation = "step_by_step"
        logger.write("SCAN", f"{found}/{total} selecteurs trouves ({rate:.0%}) - "
                     "mode step-by-step recommande", "YELLOW")
    elif rate < 0.7:
        recommendation = "caution"
        logger.write("SCAN", f"{found}/{total} selecteurs trouves ({rate:.0%})", "YELLOW")
    else:
        logger.write("SCAN", f"{found}/{total} selecteurs trouves ({rate:.0%})", "GREEN")

    if missing and len(missing) <= 10:
        logger.write("SCAN", f"Selecteurs manquants: {', '.join(missing)}", "YELLOW")
    elif missing:
        logger.write("SCAN", f"{len(missing)} selecteurs manquants", "YELLOW")

    return {
        "total": total, "found": found, "missing": missing,
        "rate": rate, "recommendation": recommendation,
    }


# ========== CONFIGURATION ==========
def load_urls_from_file() -> List[str]:
    """Charge les URLs depuis data/urls.txt."""
    urls_file = DATA_DIR / "urls.txt"
    if not urls_file.exists():
        return []
    lines = urls_file.read_text(encoding="utf-8").strip().splitlines()
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]


# ========== HYBRID SESSION ==========
_SESSION_ID_RE = re.compile(r'^[a-f0-9\-]{1,36}$')


class HybridSession:
    """Session d'apprentissage hybride serialisable.

    Remplace les 5 variables globales (_learned_items, _steps_to_remove,
    _user_choice, _add_mode, _undo_requested) par une instance serialisable
    qui supporte l'autosave, la reprise de session, et le multi-URL.
    """

    def __init__(self, domain: str = "", start_url: str = "", profile_name: str = ""):
        self.session_id: str = str(uuid.uuid4())[:8]
        self.domain: str = domain
        self.start_url: str = start_url
        self.profile_name: str = profile_name
        self.status: str = "in_progress"  # in_progress | paused | merged | abandoned
        self.started_at: str = datetime.datetime.now().isoformat()
        self.last_update: str = self.started_at

        # Donnees d'apprentissage (persistees)
        self.learned_items: List[Dict] = []
        self.steps_to_remove: List[str] = []
        self.healing_log: Dict = {}
        self.diagnostics: List[Dict] = []

        # Checkpoint de phase (persisté) — pour resume apres crash
        self.current_phase: str = ""
        self.current_step_index: int = 0
        self.current_url: str = ""
        self.completed_phases: List[str] = []

        # Etat interne (non persiste)
        self.user_choice: str = ""
        self.add_mode: bool = False
        self.undo_requested: bool = False

        # Dedup events via recording_engine
        self._event_capture = EventCapture()

    def to_dict(self) -> Dict[str, Any]:
        """Serialise la session en dictionnaire JSON-compatible."""
        return {
            "session_id": self.session_id,
            "domain": self.domain,
            "start_url": self.start_url,
            "profile_name": self.profile_name,
            "status": self.status,
            "started_at": self.started_at,
            "last_update": self.last_update,
            "learned_items": self.learned_items,
            "steps_to_remove": self.steps_to_remove,
            "healing_log": self.healing_log,
            "diagnostics": self.diagnostics,
            "current_phase": self.current_phase,
            "current_step_index": self.current_step_index,
            "current_url": self.current_url,
            "completed_phases": self.completed_phases,
        }

    def save(self):
        """Sauvegarde incrementale de la session sur disque (atomique)."""
        if not _SESSION_ID_RE.match(self.session_id):
            return
        HYBRID_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        self.last_update = datetime.datetime.now().isoformat()
        path = HYBRID_SESSIONS_DIR / f"{self.session_id}.json"
        tmp = path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)
        tmp.replace(path)

    @classmethod
    def load(cls, session_id: str) -> Optional["HybridSession"]:
        """Charge une session depuis le disque."""
        if not _SESSION_ID_RE.match(session_id):
            return None
        path = HYBRID_SESSIONS_DIR / f"{session_id}.json"
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            session = cls(
                domain=data.get("domain", ""),
                start_url=data.get("start_url", ""),
                profile_name=data.get("profile_name", ""),
            )
            session.session_id = data["session_id"]
            session.status = data.get("status", "in_progress")
            session.started_at = data.get("started_at", "")
            session.last_update = data.get("last_update", "")
            session.learned_items = data.get("learned_items", [])
            session.steps_to_remove = data.get("steps_to_remove", [])
            session.healing_log = data.get("healing_log", {})
            session.diagnostics = data.get("diagnostics", [])
            # Checkpoint de phase (resume apres crash)
            session.current_phase = data.get("current_phase", "")
            session.current_step_index = data.get("current_step_index", 0)
            session.current_url = data.get("current_url", "")
            session.completed_phases = list(dict.fromkeys(data.get("completed_phases", [])))
            return session
        except (json.JSONDecodeError, OSError, KeyError, TypeError):
            return None

    @classmethod
    def find_pending(cls, domain: str) -> Optional["HybridSession"]:
        """Trouve une session in_progress pour un domaine donne."""
        if not HYBRID_SESSIONS_DIR.exists():
            return None
        for p in HYBRID_SESSIONS_DIR.glob("*.json"):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if data.get("domain") == domain and data.get("status") == "in_progress":
                    return cls.load(data["session_id"])
            except (json.JSONDecodeError, OSError, KeyError, TypeError):
                pass
        return None

    def add_learned_item(self, item: Dict):
        """Ajoute un item appris et sauvegarde."""
        self.learned_items.append(item)
        self.save()

    def add_step_to_remove(self, step_name: str):
        """Marque un step pour suppression et sauvegarde."""
        if step_name not in self.steps_to_remove:
            self.steps_to_remove.append(step_name)
            self.save()

    def undo_last_learned(self) -> Optional[Dict]:
        """Annule le dernier apprentissage. Retourne l'item retire ou None."""
        if self.learned_items:
            removed = self.learned_items.pop()
            self.save()
            return removed
        return None

    def reset_choice(self):
        """Reinitialise les flags de choix pour un nouveau callback."""
        self.user_choice = ""
        self.add_mode = False
        self.undo_requested = False

    def checkpoint_phase(self, phase: str, step_index: int = 0, url: str = ""):
        """Sauvegarde le checkpoint de phase courant pour resume apres crash."""
        self.current_phase = phase
        self.current_step_index = step_index
        self.current_url = url
        self.save()

    def complete_phase(self, phase: str):
        """Marque une phase comme terminee et sauvegarde."""
        if phase and phase not in self.completed_phases:
            self.completed_phases.append(phase)
        self.current_phase = ""
        self.current_step_index = 0
        self.save()

    def should_skip_phase(self, phase: str) -> bool:
        """Retourne True si cette phase a deja ete completee (resume mode)."""
        return phase in self.completed_phases


# ========== LEARN MODE CALLBACK ==========
def _make_keyboard_callback(session: HybridSession):
    """Cree le callback pour le KeyboardListener hybride."""
    # Mapping touches Win32 → actions
    VK_R, VK_S, VK_D, VK_A, VK_U, VK_P = 0x52, 0x53, 0x44, 0x41, 0x55, 0x50

    def on_key(action_name: str):
        if action_name == "stop":
            session.user_choice = "stop"
        elif action_name == "drop":
            session.user_choice = "drop"
        elif action_name == "pass":
            session.user_choice = "pass"
        elif action_name == "undo":
            session.undo_requested = True
        elif action_name == "add_mode":
            session.add_mode = True
        elif action_name == "retry":
            session.user_choice = "add" if session.add_mode else "retry"

    return {
        VK_S: "stop",
        VK_D: "drop",
        VK_P: "pass",
        VK_U: "undo",
        VK_A: "add_mode",
        VK_R: "retry",
    }, on_key


# ========== SESSION GLOBALE ==========
_active_session: Optional[HybridSession] = None


def learn_mode_callback(page, step_name: str, phase: str, s_data: dict,
                         config: dict, merged_config: dict, logger,
                         _session: Optional[HybridSession] = None) -> str:
    """
    Callback invoque quand une etape echoue.
    Injecte le recorder, attend le clic utilisateur + touche R/S/D, capture l'evenement.
    [R] Reprendre  |  [S] Arreter  |  [D] Supprimer  |  [A] Ajouter  |  [U] Annuler  |  [P] Passer
    Retourne "skip" pour reprendre, "stop" pour arreter.
    """
    # Utilise la session passee ou la session globale _active_session
    session = _session or _active_session
    if session is None:
        logger.write("ERR", "Pas de session hybride active", "RED")
        return "stop"

    # Mode silencieux (#34) : auto-skip sans interruption
    if getattr(session, "_silent_mode", False):
        logger.write("SILENT", f"Echec auto-skip : {step_name} (phase: {phase})", "YELLOW")
        # Log detaille pour revue posterieure
        diag = {"step_name": step_name, "phase": phase, "cause": "silent_skip",
                "detail": "Auto-skip en mode silencieux", "auto_resolved": False,
                "timestamp": int(time.time() * 1000)}
        session.diagnostics.append(diag)
        session.save()
        return "skip"

    session.reset_choice()
    _callback_start_time = time.time()  # P2 timing (#26)
    _pre_url = None
    try:
        _pre_url = page.url
    except Exception:
        pass

    try:
        from recorder_script import CLICK_LISTENER_INIT_SCRIPT
    except ImportError:
        logger.write("ERR", "Module recorder_script introuvable", "RED")
        return "stop"

    captured_events = []
    captured_lock = threading.Lock()

    def _recorder_cb(json_str):
        """M7 - Callback direct depuis le JS."""
        try:
            ev = json.loads(json_str)
            if ev.get("type") in ("click", "tap", "pointer", "mousedown", "input", "change",
                                   "human_click", "human_correction", "human_paste"):
                if session._event_capture.register(ev):
                    with captured_lock:
                        captured_events.append(ev)
                        # Update overlay count
                        try:
                            page.evaluate(f"() => {{ if (window._hybridUpdateCount) window._hybridUpdateCount({len(captured_events)}); }}")
                        except Exception:
                            pass
        except (json.JSONDecodeError, ValueError):
            pass

    # Mapping commandes JS → actions (#36 configurable keybindings)
    keybindings = _load_hybrid_keybindings()
    _HYBRID_CMD_MAP = {}
    for _action, _key in keybindings.items():
        _HYBRID_CMD_MAP[_key] = _action
    # Lettres originales aussi (compat)
    _HYBRID_CMD_MAP.update({"R": "retry", "S": "stop", "D": "drop",
                            "A": "add_mode", "U": "undo", "P": "pass"})

    def on_console(msg):
        """M6 - Fallback via console + handler [HYBRID_CMD] + [SUPERVISED_EVENT]."""
        text = getattr(msg, "text", str(msg))

        # Handler commandes JS [HYBRID_CMD]:key
        if "[HYBRID_CMD]:" in text:
            try:
                key = text.split("[HYBRID_CMD]:")[1].strip()
                action = _HYBRID_CMD_MAP.get(key)
                if action:
                    if action == "undo":
                        session.undo_requested = True
                    elif action == "add_mode":
                        session.add_mode = True
                    elif action == "retry":
                        session.user_choice = "add" if session.add_mode else "retry"
                    else:
                        session.user_choice = action
            except (IndexError, ValueError):
                pass
            return

        # Capture supervised events (input, click, change with values)
        if "[SUPERVISED_EVENT]" in text:
            try:
                json_start = text.find("{")
                if json_start >= 0:
                    event = json.loads(text[json_start:])
                    if event.get("type") in ("human_click", "human_correction", "human_paste"):
                        if session._event_capture.register(event):
                            with captured_lock:
                                captured_events.append(event)
                                try:
                                    page.evaluate(f"() => {{ if (window._hybridUpdateCount) window._hybridUpdateCount({len(captured_events)}); }}")
                                except Exception:
                                    pass
            except (json.JSONDecodeError, ValueError):
                pass
            return

        if "[RECORDER_EVENT]" in text:
            try:
                json_start = text.find("{")
                if json_start >= 0:
                    event = json.loads(text[json_start:])
                    if event.get("type") in ("click", "tap", "pointer", "mousedown", "input", "change"):
                        if session._event_capture.register(event):
                            with captured_lock:
                                captured_events.append(event)
            except (json.JSONDecodeError, ValueError):
                pass

    # ScreenshotManager pour captures sur echec (#17)
    screenshot_mgr = None
    try:
        from checkout.session_utils import ScreenshotManager
        screenshot_mgr = ScreenshotManager(
            output_dir=str(DATA_DIR / "hybrid_screenshots"),
            site_name=session.domain or "unknown",
            max_screenshots=20,
        )
    except ImportError:
        pass

    try:
        # === PHASE 1 : Diagnostic de l'echec (#7) ===
        diag = _diagnose_failure(page, step_name, s_data or {}, logger)
        session.diagnostics.append({
            "step_name": step_name, "phase": phase,
            "cause": diag["cause"], "detail": diag["detail"],
            "auto_resolved": diag["auto_resolved"],
            "timestamp": int(time.time() * 1000),
        })

        # Broadcast echec vers dashboard (#20)
        _broadcast_hybrid("step_failed", {
            "session_id": session.session_id, "step_name": step_name,
            "phase": phase, "cause": diag["cause"],
            "auto_resolved": diag["auto_resolved"],
            "learned_count": len(session.learned_items),
        })

        # Si auto-resolu (overlay ferme), proposer un retry direct
        if diag["auto_resolved"]:
            logger.write("DIAG", "Obstacle supprime automatiquement - retry recommande", "GREEN")

        # Screenshot automatique sur echec (#17)
        screenshot_path = None
        if screenshot_mgr:
            screenshot_path = screenshot_mgr.on_error(page, phase, step_name, logger)

        # === P2: Detection phase courante (#23) ===
        detected_phase = _detect_current_phase(page, logger)
        if detected_phase and detected_phase != phase:
            logger.write("PHASE", f"Phase courante detectee: {detected_phase} (attendue: {phase})", "CYAN")
            try:
                safe_dp = detected_phase.replace("'", "")
                page.evaluate(f"() => {{ if (window._hybridShowStatus) window._hybridShowStatus('Phase detectee: {safe_dp}', 'info'); }}")
            except Exception:
                pass
        # Stocker la phase detectee dans le diagnostic
        if detected_phase:
            session.diagnostics[-1]["detected_phase"] = detected_phase

        # === P2: Snapshot DOM pour debug (#31) ===
        dom_path = _snapshot_dom(page, session.domain or "unknown", step_name, logger)

        # === P2: Pre-scan + A/B test (premiere invocation seulement, #32 + #25) ===
        if not getattr(session, '_p2_prescan_done', False):
            session._p2_prescan_done = True
            scan_result = _pre_scan_selectors(page, config, logger)
            if scan_result.get("recommendation") == "step_by_step" and not getattr(session, '_step_by_step', False):
                logger.write("SCAN", "Recommandation: activer --step-by-step", "YELLOW")
            elif scan_result.get("recommendation") == "zero_match":
                logger.write("SCAN", "Recommandation: enregistrer depuis zero (--observe)", "RED")
            # A/B test selectors (#25)
            ab_results = _ab_test_selectors(page, config, session.domain or "unknown", logger)
            if ab_results:
                session._ab_results = ab_results

        # === PHASE 2 : Suggestions intelligentes (#5) ===
        candidates = _suggest_candidates(page, step_name, phase, logger)

        # Afficher les raccourcis (#36 — keybindings charges plus haut)
        keys_display = (f"{keybindings['retry']}:Reprendre  {keybindings['pass']}:Passer  "
                        f"{keybindings['stop']}:Stop  {keybindings['drop']}:Supprimer  "
                        f"{keybindings['add_mode']}:Ajouter  {keybindings['undo']}:Annuler")

        logger.write("APPRENTISSAGE", "=" * 50, "MAGENTA")
        if step_name.startswith("verification_failed:"):
            # Verification granulaire (#21) : traiter chaque champ individuellement
            failed_fields = [f.strip() for f in step_name.replace("verification_failed:", "").split(",") if f.strip()]
            logger.write("APPRENTISSAGE", f"VERIFICATION ECHOUEE - {len(failed_fields)} champ(s) : {', '.join(failed_fields)}", "YELLOW")
            logger.write("APPRENTISSAGE", "(cochez les cases, remplissez les champs, etc.)", "YELLOW")
            # Suggestions par champ (#21)
            for field in failed_fields:
                field_candidates = _suggest_candidates(page, field, phase, logger)
                if field_candidates:
                    logger.write("SUGGEST", f"  → {field} : {len(field_candidates)} candidat(s)", "CYAN")
        else:
            logger.write("APPRENTISSAGE", f"ACTION ATTENDUE : {step_name}", "MAGENTA")
            logger.write("APPRENTISSAGE", "Cliquez sur l'element cible (bouton, lien, champ...)", "YELLOW")
        logger.write("APPRENTISSAGE", keys_display, "CYAN")
        logger.write("APPRENTISSAGE", "=" * 50, "MAGENTA")

        # Installer le DialogHandler (#7) pour auto-accept les alert/confirm
        dialog_handler = DialogHandler()
        dialog_handler.auto_accept_all(page)

        page.on("console", on_console)
        try:
            page.expose_function("_recorderCallback", _recorder_cb)
        except (RuntimeError, ValueError):
            pass

        # Injecter le recorder de base (pour [RECORDER_EVENT])
        page.evaluate(CLICK_LISTENER_INIT_SCRIPT)

        # Injecter dans les iframes existantes + auto-inject futures (#9)
        frame_injector = FrameInjector()
        iframe_count = frame_injector.inject_all(page, CLICK_LISTENER_INIT_SCRIPT)
        if iframe_count > 1:  # >1 car inject_all compte la page principale
            logger.write("IFRAME", f"Recorder injecte dans {iframe_count - 1} iframe(s)", "CYAN")
        frame_injector.setup_auto_inject(page, CLICK_LISTENER_INIT_SCRIPT)

        # Injecter supervised_recorder.js (overlay + capture humaine + keydown)
        supervised_js = _load_supervised_script()
        if supervised_js:
            try:
                page.evaluate(supervised_js)
            except Exception:
                pass

        # Injecter les keybindings configurables dans l'overlay JS (#36)
        try:
            kb_json = json.dumps(keybindings)
            page.evaluate(f"() => {{ if (window._hybridSetKeybindings) window._hybridSetKeybindings({kb_json}); }}")
        except Exception:
            pass

        # Afficher le status dans l'overlay (avec info diagnostic)
        try:
            if step_name.startswith("verification_failed:"):
                status_msg = f"Verification echouee - Corrigez : {step_name.replace('verification_failed:', '')}"
            else:
                cause_info = f" [{diag['cause']}]" if diag["cause"] != "unknown" else ""
                status_msg = f"Etape echouee : {step_name} (phase: {phase}){cause_info}"
            page.evaluate(f"() => {{ if (window._hybridShowStatus) window._hybridShowStatus('{status_msg.replace(chr(39), '')}', 'warn'); }}")
        except Exception:
            pass

        # Highlighter le selecteur cible si disponible dans s_data
        target_selector = s_data.get("selector") or s_data.get("sel") if s_data else None
        if target_selector:
            try:
                safe_sel = target_selector.replace("'", "\\'")
                page.evaluate(f"() => {{ if (window._hybridHighlight) window._hybridHighlight('{safe_sel}', '#f39c12', '{step_name.replace(chr(39), '')}'); }}")
            except Exception:
                pass

        # Afficher les suggestions dans l'overlay (#5)
        _show_suggestions_in_overlay(page, candidates)

        # Timeout configurable
        try:
            timeout_sec = int(merged_config.get("execution_settings", {}).get(
                "hybrid_timeout_sec", DEFAULT_HYBRID_TIMEOUT_SEC))
        except (ValueError, TypeError, AttributeError):
            timeout_sec = DEFAULT_HYBRID_TIMEOUT_SEC
        deadline = time.time() + timeout_sec
        last_countdown = -1  # pour afficher le countdown periodiquement

        # Heartbeat + crash event pour detecter crash navigateur
        health = PageHealthCheck()
        page_dead = threading.Event()

        def _on_page_dead():
            page_dead.set()
            session.user_choice = "stop"

        health.start_heartbeat(page, interval_ms=5000, on_dead_cb=_on_page_dead)
        # Crash natif navigateur (Playwright crash event) — réponse immédiate vs heartbeat 5s
        try:
            page.on("crash", _on_page_dead)
        except Exception:
            pass

        def _handle_undo():
            """Traitement commun pour undo (Win32 + non-Win32)."""
            with captured_lock:
                if captured_events:
                    captured_events.pop()
                    logger.write("OK", "Action precedente annulee - cliquez a nouveau", "CYAN")
                else:
                    removed = session.undo_last_learned()
                    if removed:
                        logger.write("OK", f"Apprentissage precedent annule : {removed.get('step_name', '?')}", "CYAN")
                    else:
                        logger.write("WARN", "Rien a annuler", "YELLOW")
            session.undo_requested = False

        try:
            if sys.platform == "win32":
                key_map, on_key = _make_keyboard_callback(session)
                listener = KeyboardListener(key_map=key_map, callback=on_key, debounce_ms=250)
                listener.start()
                try:
                    import injection_engine
                    while not session.user_choice:
                        if getattr(injection_engine, "_stop_flag", False):
                            session.user_choice = "stop"
                            break
                        if page_dead.is_set():
                            logger.write("ERR", "Page fermee/crash - arret", "RED")
                            break
                        if session.undo_requested:
                            _handle_undo()
                        # Timeout countdown
                        remaining = deadline - time.time()
                        if remaining <= 0:
                            logger.write("WARN", "Timeout atteint - action passee automatiquement", "YELLOW")
                            session.user_choice = "pass"
                            break
                        countdown_10 = int(remaining) // 10
                        if countdown_10 != last_countdown and remaining <= 30:
                            logger.write("TIMER", f"{int(remaining)}s restantes", "YELLOW")
                            last_countdown = countdown_10
                            # Beep sonore (#16)
                            try:
                                import winsound
                                winsound.Beep(800, 200)
                            except (ImportError, RuntimeError):
                                pass
                            # Overlay countdown rouge (#16)
                            try:
                                page.evaluate(f"() => {{ if (window._hybridShowStatus) window._hybridShowStatus('{int(remaining)}s restantes...', 'error'); }}")
                            except Exception:
                                pass
                        # Reset timer quand un event est capture
                        with captured_lock:
                            if captured_events:
                                deadline = time.time() + timeout_sec
                        try:
                            page.wait_for_timeout(100)
                        except Exception:
                            time.sleep(0.1)
                finally:
                    listener.stop()
            else:
                while not session.user_choice:
                    remaining = deadline - time.time()
                    if remaining <= 0:
                        logger.write("WARN", "Timeout atteint - action passee automatiquement", "YELLOW")
                        session.user_choice = "pass"
                        break
                    rep = input("  [R] Reprendre  [S] Arreter  [D] Supprimer  [A] Ajouter  [U] Annuler  [P] Passer : ").strip().upper()
                    if rep == "U":
                        _handle_undo()
                        continue
                    session.user_choice = {
                        "R": "retry", "S": "stop", "A": "add", "P": "pass"
                    }.get(rep, "drop")
                    break
        finally:
            health.stop_heartbeat()

        # === P2: Timing + Navigation (#26, #28) ===
        _reaction_time = round(time.time() - _callback_start_time, 1) if _callback_start_time else None
        _nav_result = None
        if captured_events and _pre_url:
            try:
                current_url = page.url
                if current_url != _pre_url:
                    _nav_result = {"navigated": True, "new_url": current_url}
                    logger.write("NAV", f"Navigation detectee apres action: {current_url[:60]}", "CYAN")
                    # Reinjecter le recorder apres navigation (#28)
                    try:
                        page.evaluate(CLICK_LISTENER_INIT_SCRIPT)
                        supervised_js = _load_supervised_script()
                        if supervised_js:
                            page.evaluate(supervised_js)
                    except Exception:
                        pass
            except Exception:
                pass

        def _enrich_item(item):
            """Enrichit un item appris avec les donnees P2 (timing, navigation, DOM)."""
            if _reaction_time is not None:
                item["reaction_time_sec"] = _reaction_time
            if _nav_result:
                item["wait_after_navigation"] = True
            if dom_path:
                item["dom_snapshot_path"] = dom_path
            if detected_phase:
                item["detected_phase"] = detected_phase

        if session.user_choice == "stop":
            return "stop"

        if session.user_choice == "pass":
            logger.write("OK", "Action passee - reprise sans apprentissage", "CYAN")
            return "skip"

        if session.user_choice == "drop":
            if step_name.startswith("verification_failed:"):
                for s in step_name.replace("verification_failed:", "").split(","):
                    s = s.strip()
                    if s:
                        session.add_step_to_remove(s)
            else:
                session.add_step_to_remove(step_name)
            logger.write("OK", f"Etape '{step_name}' marquee pour suppression du config", "GREEN")
            return "skip"

        if session.user_choice == "add":
            if captured_events:
                ev = _pick_best_event(captured_events)
                # Nommage auto via field_patterns (#29)
                suggestion = _auto_name_step(ev)
                try:
                    nom = input(f"  Nom de la nouvelle etape [{suggestion}] : ").strip() or suggestion
                except (EOFError, KeyboardInterrupt):
                    nom = suggestion
                item = _build_learned_item(ev, nom, phase)
                if screenshot_path:
                    item["screenshot_path"] = screenshot_path
                _enrich_item(item)
                session.add_learned_item(item)
                _log_learned_item(logger, item)
                _broadcast_hybrid("action_learned", {
                    "session_id": session.session_id, "step_name": nom,
                    "phase": phase, "selector": item.get("selector", ""),
                    "confidence": item.get("confidence_score", 0),
                    "learned_count": len(session.learned_items),
                })
            else:
                logger.write("WARN", "Aucun clic capture pour l'ajout - cliquez puis F8 puis F2", "YELLOW")
            return "skip"

        # Choix "retry" avec capture
        if captured_events:
            ev = _pick_best_event(captured_events)
            item = _build_learned_item(ev, step_name, phase)
            if screenshot_path:
                item["screenshot_path"] = screenshot_path
            _enrich_item(item)
            session.add_learned_item(item)
            _log_learned_item(logger, item)
            _broadcast_hybrid("action_learned", {
                "session_id": session.session_id, "step_name": step_name,
                "phase": phase, "selector": item.get("selector", ""),
                "confidence": item.get("confidence_score", 0),
                "learned_count": len(session.learned_items),
            })
        else:
            logger.write("WARN", "Aucune action capturee (reprise sans apprentissage)", "YELLOW")

    except ConfigurationError as e:
        logger.write("ERR", f"Erreur configuration apprentissage : {e}", "RED")
    except CheckoutError as e:
        logger.write("ERR", f"Erreur checkout apprentissage : {e}", "RED")
    except (RuntimeError, ValueError, AttributeError) as e:
        logger.write("ERR", f"Erreur mode apprentissage : {e}", "RED")
    finally:
        # Masquer l'overlay, les suggestions, et retirer les listeners
        _cleanup_suggestions_overlay(page)
        try:
            page.evaluate("() => { if (window._hybridHideOverlay) window._hybridHideOverlay(); }")
        except Exception:
            pass
        try:
            page.remove_listener("console", on_console)
        except (RuntimeError, ValueError):
            pass

    return "skip"


def _make_step_success_callback(session: HybridSession):
    """Cree un callback pour le mode step-by-step (#12).

    Ce callback est appele apres chaque action reussie.
    Il pause l'execution et attend la commande utilisateur.
    """
    def _on_step_success(page, step_name: str, phase: str, selector: str,
                          config: dict, merged_config: dict, logger) -> str:
        """Callback step-by-step : pause apres chaque action reussie."""
        if not getattr(session, "_step_by_step", False):
            return "continue"

        result = _step_by_step_pause(page, step_name, phase, "OK", selector, logger, session)

        if result == "stop":
            return "stop"
        elif result == "skip":
            return "skip"
        elif result == "edit":
            # Permettre de modifier le selecteur
            try:
                new_sel = input(f"  Nouveau selecteur (vide=garder) : ").strip()
                if new_sel:
                    logger.write("STEP", f"Selecteur modifie : {new_sel[:60]}", "GREEN")
                    # L'edition sera prise en compte au prochain run via cross-session
            except (EOFError, KeyboardInterrupt):
                pass
            return "continue"
        return "continue"

    return _on_step_success


# ========== REVUE ET MERGE ==========
def find_config_path_for_domain(domain: str) -> Optional[Path]:
    """Trouve le fichier site_config correspondant au domaine."""
    for p in SITE_CONFIGS_DIR.glob("*.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            if domain in c.get("domains", []):
                return p
        except (json.JSONDecodeError, OSError, KeyError, TypeError):
            pass
    return None


def remove_steps_from_config(domain: str, steps: List[str]) -> bool:
    """Supprime les etapes des phases d'injection (elles ne seront plus tentees)."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists() or not steps:
        return False
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        injection_phases = config.get("injection_phases", {})
        changed = False
        for phase_name, phase_steps in list(injection_phases.items()):
            if isinstance(phase_steps, list):
                new_steps = [s for s in phase_steps if s not in steps]
                if len(new_steps) != len(phase_steps):
                    injection_phases[phase_name] = new_steps
                    changed = True
        if changed:
            config["injection_phases"] = injection_phases
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        return changed
    except (json.JSONDecodeError, OSError, KeyError, TypeError):
        return False


def _calculate_merge_diff(domain: str, items_to_add: List[Dict], steps_to_remove: List[str] = None) -> dict:
    """Calcule le diff avant merge (#14).
    
    Retourne {added: [(step, selector)], modified: [(step, old_sel, new_sel)], removed: [step]}.
    """
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists():
        return {"added": [], "modified": [], "removed": []}
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except (json.JSONDecodeError, OSError):
        return {"added": [], "modified": [], "removed": []}
    
    selectors = config.get("selectors", {})
    added = []
    modified = []
    removed = list(steps_to_remove or [])
    
    for item in items_to_add:
        step = item.get("step_name", "")
        sel = item.get("selector", "")
        if step in selectors:
            old_sel = selectors[step].get("selector", "")
            if sel != old_sel:
                modified.append((step, old_sel[:40], sel[:40]))
        else:
            added.append((step, sel[:40]))
    
    return {"added": added, "modified": modified, "removed": removed}


def _backup_config(domain: str) -> Optional[str]:
    """Cree un backup du config avant merge (#14). Retourne le chemin du backup."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists():
        return None
    import shutil
    bak_path = config_path.with_suffix(".bak.json")
    shutil.copy2(str(config_path), str(bak_path))
    return str(bak_path)


def _rollback_config(domain: str) -> bool:
    """Restaure le backup du config (#14)."""
    config_path = find_config_path_for_domain(domain)
    if not config_path:
        return False
    bak_path = config_path.with_suffix(".bak.json")
    if not bak_path.exists():
        return False
    import shutil
    shutil.copy2(str(bak_path), str(config_path))
    return True


def merge_learned_into_config(domain: str, items_to_add: List[Dict]) -> bool:
    """Fusionne les elements acceptes dans site_config.json."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists():
        return False
    try:
        from auto_to_site_config import generate_selector_config, detect_interaction_type
    except ImportError:
        import logging
        logging.getLogger(__name__).error(
            "Impossible d'importer auto_to_site_config — fusion annulee pour %s", domain
        )
        return False

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    selectors = config.get("selectors", {})
    injection_phases = config.get("injection_phases", {})
    phases_order = config.get("phases_order", [])

    for item in items_to_add:
        step_name = item["step_name"]
        phase = item["phase"]
        event = item.get("event", {})
        if not event:
            continue
        sel_config = generate_selector_config(event, step_name)
        if step_name in selectors:
            alt = selectors[step_name].get("selector_alt", [])
            new_sel = sel_config.get("selector", "")
            new_alts = sel_config.get("selector_alt", [])
            if new_sel and new_sel not in alt:
                alt.insert(0, new_sel)
            for a in new_alts:
                if a and a not in alt:
                    alt.append(a)
            selectors[step_name]["selector_alt"] = alt[:12]
        else:
            # Enrichir avec interaction_type et verify_as depuis l'apprentissage
            interaction = item.get("interaction_type")
            if interaction and interaction != "click":
                sel_config["interaction"] = interaction
            field_type = item.get("field_type")
            if field_type:
                sel_config["verify_as"] = field_type
            selectors[step_name] = sel_config
            if phase in injection_phases and step_name not in injection_phases[phase]:
                injection_phases[phase].append(step_name)
            elif phase not in injection_phases:
                injection_phases[phase] = [step_name]
                if phase not in phases_order:
                    phases_order.append(phase)

    # Checkboxes et dropdowns (#18, #19)
    checkboxes = config.get("checkboxes", {})
    for item in items_to_add:
        interaction = item.get("interaction_type")
        step_name = item["step_name"]
        if interaction == "checkbox":
            selector = item.get("selector", "")
            if selector:
                checkboxes[step_name] = {
                    "selector": selector,
                    "checked": item.get("checked_state", True),
                    "verification_method": item.get("verification_method", "attribute"),
                }
        elif interaction == "dropdown":
            # Enrichir le selector config avec les infos dropdown
            if step_name in selectors:
                selectors[step_name]["interaction"] = "dropdown"
                selected_text = item.get("selected_text", "")
                if selected_text:
                    selectors[step_name]["dropdown_value"] = selected_text
    if checkboxes:
        config["checkboxes"] = checkboxes

    config["selectors"] = selectors
    config["injection_phases"] = injection_phases
    config["phases_order"] = phases_order
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    return True


# ========== MODE ASSISTED (#24) ==========

def _make_assisted_callbacks(session: HybridSession, config: dict,
                              existing_success_cb=None):
    """Cree un callback step_success pour le mode assisted (#24).

    En mode assisted, le bot remplit les champs et apres chaque action reussie,
    on verifie si l'utilisateur a corrige quelque chose. Les corrections sont
    automatiquement ajoutees a la session d'apprentissage.
    """
    _supervised = None

    def _on_step_success(page, step_name: str, phase: str, selector: str,
                          cfg: dict, merged_config: dict, logger) -> str:
        nonlocal _supervised

        # Chainer avec le callback existant (step-by-step)
        if existing_success_cb:
            result = existing_success_cb(page, step_name, phase, selector,
                                          cfg, merged_config, logger)
            if result != "continue":
                return result

        # Initialiser le SupervisedSession si pas encore fait
        if _supervised is None:
            try:
                from supervised_mode import SupervisedSession
                profile_data = {}  # Le bot a deja rempli les champs
                _supervised = SupervisedSession(page, cfg, profile_data, logger)
                _supervised.inject_supervised_script()
                logger.write("ASSISTED", "Mode assiste actif : corrections humaines auto-detectees", "CYAN")
            except ImportError:
                logger.write("WARN", "supervised_mode non disponible pour le mode assisted", "YELLOW")
                return "continue"

        # Verifier si l'utilisateur a corrige des champs depuis la derniere action
        try:
            _supervised.ensure_script_injected()
            corrections = _supervised.collect_human_corrections()
            for correction in corrections:
                action = correction.get("action", "")
                if action == "correction":
                    field_name = correction.get("field_name", _auto_name_step(correction))
                    item = _build_learned_item(correction, field_name, phase)
                    item["source"] = "assisted_correction"
                    session.add_learned_item(item)
                    logger.write("ASSISTED", f"Correction detectee: {field_name}", "MAGENTA")
                elif action == "new_field":
                    field_name = _auto_name_step(correction)
                    item = _build_learned_item(correction, field_name, phase)
                    item["source"] = "assisted_new_field"
                    session.add_learned_item(item)
                    logger.write("ASSISTED", f"Nouveau champ detecte: {field_name}", "MAGENTA")
                elif correction.get("type") == "human_click":
                    btn_name = _auto_name_step(correction)
                    item = _build_learned_item(correction, btn_name, phase)
                    item["source"] = "assisted_click"
                    session.add_learned_item(item)
                    logger.write("ASSISTED", f"Clic humain detecte: {btn_name}", "MAGENTA")
        except Exception:
            pass

        return "continue"

    return _on_step_success


# ========== MAIN ==========
def main():
    global _active_session

    import argparse

    from checkout_runner import (
        AppConfig, ProfileManager, load_country_codes,
        execute_profile, load_urls_from_file as cr_load_urls,
        load_last_run, load_site_config as cr_load_site_config,
        parse_url_line, save_last_run
    )

    # Parse CLI args (#10, #12, #34, #42 - documentation enrichie #41)
    parser = argparse.ArgumentParser(
        description="Checkout Hybride - Achat + Apprentissage sur blocage",
        epilog="""
Exemples d'utilisation :
  %(prog)s                           Mode interactif (choix profil + URL)
  %(prog)s --url https://... --profile MonProfil   Lancement direct
  %(prog)s --urls https://a.com https://b.com      Batch multi-URL
  %(prog)s --step-by-step            Pause apres chaque action reussie
  %(prog)s --silent                  Zero interruption, tous echecs auto-skip
  %(prog)s --observe --url https://... Observation pure (recorder sans injection)
  %(prog)s --replay abc123           Rejoue les actions d'une session
  %(prog)s --mode assisted           Bot remplit + corrections humaines detectees
        """,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--replay", type=str, default=None, metavar="SESSION_ID",
                        help="Rejoue les actions apprises d'une session pour valider les selecteurs")
    parser.add_argument("--step-by-step", action="store_true", default=False,
                        help="Mode pas-a-pas : pause apres chaque action reussie pour validation manuelle")
    parser.add_argument("--silent", "--no-interrupt", action="store_true", default=False,
                        help="Mode silencieux : tous les echecs sont auto-skip, rapport detaille en fin de session")
    parser.add_argument("--observe", action="store_true", default=False,
                        help="Mode observation : lance le recorder sans injection automatique, genere un site_config en fin de session")
    parser.add_argument("--url", type=str, default=None,
                        help="URL directe a charger (ex: https://example.com/checkout)")
    parser.add_argument("--urls", type=str, nargs="+", default=None,
                        help="Plusieurs URLs pour batch multi-URL (ex: --urls https://a.com https://b.com)")
    parser.add_argument("--profile", type=str, default=None,
                        help="Nom du profil a utiliser (ex: MonProfil)")
    parser.add_argument("--device-key", type=str, default=None,
                        help="Cle device pour les profils unifies (ex: desktop, mobile)")
    parser.add_argument("--session-id", type=str, default=None,
                        help="ID d'une session existante a reprendre")
    parser.add_argument("--rollback", type=str, default=None, metavar="DOMAIN",
                        help="Restaure le backup .bak.json d'un site_config")
    parser.add_argument("--mode", choices=["hybrid", "assisted"], default="hybrid",
                        help="Mode: hybrid (defaut) ou assisted (bot auto + corrections humaines detectees)")
    parser.add_argument("--new-session-id", type=str, default=None,
                        help="ID de session pre-genere (lance depuis le dashboard)")
    parser.add_argument("--browser-use", action="store_true", default=False,
                        help="Active Browser Use (self-healing LLM) pour cette session")
    args, _ = parser.parse_known_args()

    if args.browser_use:
        _try_browser_use("set_session_enabled", True)

    # Nettoyage des sessions anciennes au demarrage (#37)
    try:
        settings_path = DATA_DIR / "settings.json"
        retention = DEFAULT_SESSION_RETENTION_DAYS
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                _settings = json.load(f)
            _hybrid = _settings.get("hybrid", {})
            retention = _hybrid.get("hybrid_session_retention_days", retention)
        cleaned = _cleanup_old_sessions(retention_days=retention)
        if cleaned:
            print(f"  {Colors.CYAN}[CLEANUP] {cleaned} session(s) ancienne(s) supprimee(s){Colors.RESET}")
    except Exception:
        pass

    # ========== MODE ROLLBACK (#14) ==========
    if args.rollback:
        if _rollback_config(args.rollback):
            print(f"  {Colors.GREEN}[OK] Config restauree depuis backup pour {args.rollback}{Colors.RESET}")
        else:
            print(f"  {Colors.RED}[!] Pas de backup trouve pour {args.rollback}{Colors.RESET}")
        return 0

    # ========== MODE REPLAY (#10) ==========
    if args.replay:
        session = HybridSession.load(args.replay)
        if not session:
            print(f"{Colors.RED}[!] Session '{args.replay}' introuvable.{Colors.RESET}")
            return 1
        if not session.learned_items:
            print(f"{Colors.YELLOW}[!] Aucune action apprise dans cette session.{Colors.RESET}")
            return 0

        print_header("Replay Session Hybride")
        print(f"  Session : {session.session_id}")
        print(f"  Domaine : {session.domain}")
        print(f"  URL     : {session.start_url}")
        print(f"  Actions : {len(session.learned_items)}")
        print_separator()

        # Lancer le navigateur et naviguer vers l'URL
        config = cr_load_site_config(session.start_url)
        if not config:
            print(f"{Colors.RED}[!] Pas de config pour {session.start_url}{Colors.RESET}")
            return 1

        AppConfig.load()
        profile_name = session.profile_name or "default"
        from checkout_runner import Logger
        logger = Logger(profile_name)

        # Execute le profile normalement d'abord, puis replay
        print(f"\n  {Colors.CYAN}Demarrage du replay sur {session.start_url}...{Colors.RESET}")
        print(f"  {Colors.CYAN}Note: le replay necessite un navigateur ouvert sur la page.{Colors.RESET}")

        # Pour le replay, on utilise execute_profile avec un callback special
        # qui rejoue les actions au lieu d'attendre l'utilisateur
        replay_results = []

        def _replay_callback(page, step_name, phase, s_data, cfg, merged, lgr, _session=None):
            """Callback special pour replay : teste les actions apprises."""
            nonlocal replay_results
            # Ne faire le replay qu'a la premiere invocation
            if not replay_results:
                replay_results.extend(replay_learned_session(page, session, lgr))
            return "skip"

        execute_profile(profile_name, [session.start_url],
                       session.profile_name, on_step_failed_callback=_replay_callback)

        # Afficher le resume du replay
        if replay_results:
            ok = sum(1 for r in replay_results if r["result"] == "ok")
            fail = len(replay_results) - ok
            print(f"\n  {Colors.CYAN}{'='*50}{Colors.RESET}")
            print(f"  {Colors.CYAN}   REPLAY : {ok}/{len(replay_results)} actions OK{Colors.RESET}")
            print(f"  {Colors.CYAN}{'='*50}{Colors.RESET}")
            for r in replay_results:
                color = Colors.GREEN if r["result"] == "ok" else Colors.RED
                status = "OK" if r["result"] == "ok" else "FAIL"
                err = f" ({r['error']})" if r.get("error") else ""
                print(f"    {color}[{status}]{Colors.RESET} {r['step']} : {r['selector'][:40]}{err}")
        return 0

    # ========== MODE OBSERVE (#42) ==========
    if args.observe:
        if not args.url:
            print(f"{Colors.RED}[!] --observe necessite --url{Colors.RESET}")
            return 1

        _print_section("Mode Observation", "CYAN")
        print(f"  {Colors.CYAN}URL : {args.url}{Colors.RESET}")
        print(f"  {Colors.CYAN}Le recorder capture vos actions sans injection automatique.{Colors.RESET}")
        print(f"  {Colors.CYAN}En fin d'observation, un site_config sera genere.{Colors.RESET}")

        # Lancer site_recorder en mode observation
        try:
            from site_recorder import main as recorder_main
            # Simuler les arguments CLI du site_recorder
            original_argv = sys.argv
            sys.argv = ["site_recorder.py", "--url", args.url]
            if args.profile:
                sys.argv.extend(["--profile", args.profile])
            if args.device_key:
                sys.argv.extend(["--device-key", args.device_key])
            try:
                result = recorder_main()
            finally:
                sys.argv = original_argv
            return result or 0
        except ImportError:
            print(f"{Colors.RED}[!] Module site_recorder non disponible{Colors.RESET}")
            return 1
        except Exception as e:
            print(f"{Colors.RED}[!] Erreur mode observation : {e}{Colors.RESET}")
            return 1

    AppConfig.load()
    profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
    url_lines = cr_load_urls()

    selected_profiles = []
    urls = []

    # Fast-path non-interactif (lance depuis le dashboard)
    _from_dashboard = bool(args.new_session_id)
    if args.profile and (args.url or args.urls):
        selected_profiles = [{"name": args.profile, "device_key": args.device_key}]
        urls = list(args.urls) if args.urls else [args.url]
        mode_label = ("Step-by-Step" if args.step_by_step
                      else "Silencieux" if args.silent
                      else "Assiste" if args.mode == "assisted"
                      else "Achat + Apprentissage")
        # Positionner la console en haut à gauche (comme site_recorder)
        resize_console(30, 90)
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
        # Indiquer au checkout_runner où positionner le navigateur
        import checkout_runner as _cr
        _cr._CONSOLE_RIGHT_EDGE = _console_right_edge

        print_header(f"Checkout Hybride - {mode_label}")
        print(f"  {Colors.CYAN}Profil : {args.profile}{Colors.RESET}")
        print(f"  {Colors.CYAN}URL    : {urls[0][:70]}{Colors.RESET}")
        print_separator()
    elif _from_dashboard and not args.profile:
        # Lancé depuis le dashboard sans profil : erreur au lieu du mode interactif
        print(f"{Colors.RED}[!] Profil requis pour le Checkout Assisté.{Colors.RESET}")
        print(f"{Colors.RED}    Sélectionnez un profil dans le dashboard avant de lancer.{Colors.RESET}")
        input("  Appuyez sur Entrée pour fermer...")
        return 1
    else:
        # Mode interactif standard
        resize_console(30, 90)
        # Positionner la console en haut à gauche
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
        import checkout_runner as _cr
        _cr._CONSOLE_RIGHT_EDGE = _console_right_edge

        mode_label = ("Step-by-Step" if args.step_by_step
                      else "Silencieux" if args.silent
                      else "Assiste" if args.mode == "assisted"
                      else "Achat + Apprentissage")
        print_header(f"Checkout Hybride - {mode_label}")
        print()
        print(f"  {Colors.CYAN}En cas de blocage : vous cliquez, le script apprend.{Colors.RESET}")
        print(f"  {Colors.CYAN}En fin de session : revue des elements a ajouter au site_config.{Colors.RESET}")
        if args.step_by_step:
            print(f"  {Colors.YELLOW}Mode pas-a-pas : pause apres chaque action.{Colors.RESET}")
        if args.silent:
            print(f"  {Colors.YELLOW}Mode silencieux : echecs auto-skip, rapport en fin de session.{Colors.RESET}")
        print_separator()
        display_profiles(profiles)
        print()
        print(f"  {Colors.GREEN}[A]{Colors.RESET} Tous   {Colors.GREEN}[P]{Colors.RESET} Plusieurs   {Colors.GREEN}[L]{Colors.RESET} Relancer dernier   {Colors.RED}[0]{Colors.RESET} Quitter")
        print_separator()

        choice = input(f"\n{Colors.CYAN}  Choix profil : {Colors.RESET}").strip()
        if choice == "0":
            return 0

        if args.urls:
            urls = list(args.urls)
        elif args.url:
            urls = [args.url]
        if args.profile:
            selected_profiles = [{"name": args.profile, "device_key": args.device_key}]

        if not selected_profiles:
            if choice.upper() == "L":
                last = load_last_run()
                if not last:
                    print(f"{Colors.RED}[!] Aucun dernier lancement.{Colors.RESET}")
                    return 1
                saved_profiles, saved_urls, _ = last
                selected_profiles = saved_profiles if isinstance(saved_profiles[0], dict) else [{"name": p, "device_key": None} for p in saved_profiles]
                urls = saved_urls
            elif choice.upper() == "A":
                selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")} for p in profiles]
            elif "," in choice:
                indices = [int(i.strip()) for i in choice.split(",") if i.strip()]
                selected_profiles = [{"name": profiles[i-1]["name"], "device_key": profiles[i-1].get("device_key")} for i in indices if 1 <= i <= len(profiles)]
            else:
                idx = int(choice)
                p = profiles[idx - 1]
                selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")}]

        if not selected_profiles:
            print(f"{Colors.RED}[!] Choix invalide.{Colors.RESET}")
            return 1

        if not urls:
            if not url_lines:
                print(f"{Colors.RED}[!] urls.txt vide.{Colors.RESET}")
                return 1
            for i, line in enumerate(url_lines, 1):
                disp = line[:70] + "..." if len(line) > 70 else line
                print(f"  [{i}] {disp}")
            idx_str = input(f"{Colors.CYAN}  Numero commande (ex: 1 ou 1,2) : {Colors.RESET}").strip()
            urls = []
            for part in idx_str.replace(",", " ").split():
                idx = int(part)
                if 1 <= idx <= len(url_lines):
                    urls.extend(parse_url_line(url_lines[idx - 1]))

    _from_dashboard = bool(args.new_session_id)

    if not urls:
        print(f"{Colors.RED}[!] Aucune URL.{Colors.RESET}")
        if _from_dashboard:
            input("  Appuyez sur Entree pour fermer...")
        return 1

    config = cr_load_site_config(urls[0])
    if not config:
        print(f"{Colors.RED}[!] Pas de config pour {urls[0]}{Colors.RESET}")
        if _from_dashboard:
            input("  Appuyez sur Entree pour fermer...")
        return 1

    site_domain = config.get("domains", ["unknown"])[0]
    profile_name = selected_profiles[0]["name"]
    device_key = selected_profiles[0].get("device_key")

    # Chercher une session pendante pour ce domaine
    if args.new_session_id:
        # Lance depuis le dashboard : creer directement avec l'ID fourni
        _active_session = HybridSession(domain=site_domain, start_url=urls[0], profile_name=profile_name)
        _active_session.session_id = args.new_session_id
        _active_session.save()
        print(f"  {Colors.GREEN}Session {_active_session.session_id} creee.{Colors.RESET}")
    else:
        pending = None
        if args.session_id:
            pending = HybridSession.load(args.session_id)
        else:
            pending = HybridSession.find_pending(site_domain)

        if pending:
            n_items = len(pending.learned_items)
            n_remove = len(pending.steps_to_remove)
            print(f"\n  {Colors.YELLOW}Session en cours trouvee (id: {pending.session_id}){Colors.RESET}")
            print(f"  {Colors.YELLOW}  {n_items} element(s) appris, {n_remove} step(s) a supprimer{Colors.RESET}")
            rep = input(f"  Reprendre cette session ? [O/n] : ").strip().lower()
            if rep != "n":
                _active_session = pending
                print(f"  {Colors.GREEN}Session {pending.session_id} reprise.{Colors.RESET}")
            else:
                pending.status = "abandoned"
                pending.save()
                _active_session = HybridSession(domain=site_domain, start_url=urls[0], profile_name=profile_name)
                _active_session.save()
        else:
            _active_session = HybridSession(domain=site_domain, start_url=urls[0], profile_name=profile_name)
            _active_session.save()

    # Stocker les modes dans la session pour le callback
    _active_session._step_by_step = args.step_by_step
    _active_session._silent_mode = args.silent

    try:
        save_last_run(selected_profiles, urls)
    except (ConfigurationError, OSError, TypeError, ValueError, KeyError):
        pass

    # Step-by-step : injecter un speed profile lent (#12)
    extra_kwargs = {}
    if args.step_by_step:
        extra_kwargs["on_step_success_callback"] = _make_step_success_callback(_active_session)

    # === P2: Mode Assisted (#24) ===
    if args.mode == "assisted":
        extra_kwargs["on_step_success_callback"] = _make_assisted_callbacks(
            _active_session, config, extra_kwargs.get("on_step_success_callback"))

    success = execute_profile(profile_name, urls, device_key,
                             on_step_failed_callback=learn_mode_callback, **extra_kwargs)

    # ========== MULTI-URL (#15) ==========
    # Proposer de continuer avec d'autres URLs du meme domaine
    if len(urls) > 1:
        remaining_urls = urls[1:]
        should_continue = True
        if not args.silent and not args.urls:
            # En mode interactif (pas --urls), demander confirmation
            print(f"\n  {Colors.CYAN}{'='*60}{Colors.RESET}")
            print(f"  {Colors.CYAN}   {len(remaining_urls)} URL(s) supplementaire(s) du meme domaine{Colors.RESET}")
            print(f"  {Colors.CYAN}{'='*60}{Colors.RESET}")
            for i, u in enumerate(remaining_urls, 1):
                print(f"    [{i}] {u[:60]}")
            try:
                rep = input(f"  Continuer sur ces URLs ? [O/n] : ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                rep = "n"
            should_continue = rep != "n"
        if should_continue:
            for url_idx, extra_url in enumerate(remaining_urls, 2):
                print(f"\n  {Colors.CYAN}URL {url_idx}/{len(urls)} : {extra_url[:60]}{Colors.RESET}")
                _active_session.start_url = extra_url
                _active_session.save()
                # Tester les selectors appris sur URL1 sur cette nouvelle URL (#15)
                n_learned_before = len(_active_session.learned_items)
                extra_success = execute_profile(
                    profile_name, [extra_url], device_key,
                    on_step_failed_callback=learn_mode_callback, **extra_kwargs)
                n_learned_after = len(_active_session.learned_items)
                n_new = n_learned_after - n_learned_before
                print(f"  {Colors.GREEN if extra_success else Colors.RED}"
                      f"  URL {url_idx} : {'OK' if extra_success else 'ECHEC'}"
                      f" (+{n_new} element(s) appris){Colors.RESET}")
                if not extra_success:
                    success = False

    # Alias session pour la suite du main (fix: variable utilisee avant assignation)
    session = _active_session

    # ========== P2 INTELLIGENCE REPORTS (#26, #27, #30) ==========
    from checkout_runner import Logger as _CoreLogger
    _p2_logger = _CoreLogger(profile_name)

    if session.learned_items or session.diagnostics:
        _print_section("ANALYSE INTELLIGENTE (P2)", "CYAN")

        # Timing recommendations (#26)
        _track_timing_recommendations(session, _p2_logger)

        # Pattern detection (#27)
        patterns = _detect_patterns(session, _p2_logger)

        # Missing phases suggestion (#30)
        _suggest_missing_phases(session, config, _p2_logger)

    # ========== RESUME PAR PHASE (#33) ==========
    if session.diagnostics or session.learned_items:
        phase_stats = {}  # {phase: {ok, fail, learned}}
        for diag in session.diagnostics:
            p = diag.get("phase", "unknown")
            entry = phase_stats.setdefault(p, {"ok": 0, "fail": 0, "learned": 0})
            if diag.get("auto_resolved"):
                entry["ok"] += 1
            else:
                entry["fail"] += 1
        for item in session.learned_items:
            p = item.get("phase", "unknown")
            entry = phase_stats.setdefault(p, {"ok": 0, "fail": 0, "learned": 0})
            entry["learned"] += 1
        if phase_stats:
            _print_section("RESUME PAR PHASE", "CYAN")
            for p, stats in phase_stats.items():
                _print_phase_summary(p, stats["ok"], stats["fail"], stats["learned"])

    # ========== HEALING LOG (#17) ==========
    try:
        import injection_engine
        healing_log = getattr(injection_engine, "_selector_healing_log", {})
        if healing_log:
            _active_session.healing_log = dict(healing_log)
            _active_session.save()
            _print_section(f"AUTO-HEALING : {len(healing_log)} selecteur(s) repare(s)", "CYAN")
            promote_candidates = []
            for field_name, info in healing_log.items():
                primary = info.get("primary", "?")[:40]
                used = info.get("used", "?")[:40]
                count = info.get("count", 1)
                print(f"     {Colors.YELLOW}{field_name}{Colors.RESET}: {primary} → {used} (x{count})")
                if count >= 3:
                    promote_candidates.append((field_name, info))
            if promote_candidates:
                print(f"\n  {Colors.GREEN}Candidats pour promotion (healing >= 3x) :{Colors.RESET}")
                for field_name, info in promote_candidates:
                    print(f"     {Colors.GREEN}→ {field_name} : promouvoir '{info.get('used', '?')[:50]}' en selecteur principal ?{Colors.RESET}")
    except (ImportError, AttributeError):
        pass

    # ========== RAPPORT SILENCIEUX (#34) ==========
    if getattr(session, "_silent_mode", False) and session.diagnostics:
        _print_section(f"RAPPORT SILENCIEUX : {len(session.diagnostics)} echec(s)", "YELLOW")
        for i, diag in enumerate(session.diagnostics, 1):
            step = diag.get("step_name", "?")
            phase_d = diag.get("phase", "?")
            cause = diag.get("cause", "?")
            detail = diag.get("detail", "")[:60]
            color = Colors.RED if cause != "silent_skip" else Colors.YELLOW
            print(f"    {color}[{i}] [{phase_d}] {step} : {cause}{Colors.RESET}")
            if detail:
                print(f"        {Colors.CYAN}{detail}{Colors.RESET}")

    # ========== REVUE INTERACTIVE AMELIOREE (#13) ==========
    if session.learned_items:
        _print_section(f"REVUE DES ELEMENTS APPRIS ({len(session.learned_items)})", "MAGENTA")
        
        # Option "Tout accepter" (#13)
        print(f"  {Colors.CYAN}[A] Tout accepter  [I] Item par item  [N] Tout refuser{Colors.RESET}")
        try:
            batch_choice = input(f"  Choix : ").strip().upper()
        except (EOFError, KeyboardInterrupt):
            batch_choice = "I"
        
        to_add = []
        
        if batch_choice == "A":
            to_add = list(session.learned_items)
            print(f"  {Colors.GREEN}Tous les {len(to_add)} element(s) acceptes.{Colors.RESET}")
        elif batch_choice != "N":
            # Grouper par phase (#13)
            phases_items = {}
            for item in session.learned_items:
                p = item.get("phase", "unknown")
                phases_items.setdefault(p, []).append(item)
            
            item_idx = 0
            for phase_name, phase_items in phases_items.items():
                print(f"\n  {Colors.CYAN}--- Phase: {phase_name} ({len(phase_items)} element(s)) ---{Colors.RESET}")
                for item in phase_items:
                    item_idx += 1
                    step = item["step_name"]
                    sel = (item.get("selector") or "?")[:60]
                    confidence = item.get("confidence_score", 0)
                    field_type = item.get("field_type", "")
                    interaction = item.get("interaction_type", "click")
                    value = item.get("value_entered", "")
                    
                    # Score colore
                    if confidence >= 80:
                        sc = f"{Colors.GREEN}[{confidence}%]{Colors.RESET}"
                    elif confidence >= 50:
                        sc = f"{Colors.YELLOW}[{confidence}%]{Colors.RESET}"
                    else:
                        sc = f"{Colors.RED}[{confidence}%]{Colors.RESET}"
                    
                    info_parts = [f"inter={interaction}"]
                    if field_type:
                        info_parts.append(f"type={field_type}")
                    if value and not str(value).startswith("["):
                        info_parts.append(f"val={str(value)[:30]}")
                    info = " | ".join(info_parts)
                    
                    print(f"\n  [{item_idx}/{len(session.learned_items)}] {sc} '{step}' : {sel}")
                    print(f"      {Colors.CYAN}{info}{Colors.RESET}")
                    print(f"      {Colors.YELLOW}[O] Accepter  [N] Refuser  [E] Editer  [T] Tester  [V] Voir DOM{Colors.RESET}")
                    try:
                        rep = input(f"      Choix [O] : ").strip().upper()
                    except (EOFError, KeyboardInterrupt):
                        rep = "O"
                    
                    if rep == "E":
                        # Editer le nom du step ou le selecteur (#13)
                        try:
                            new_name = input(f"      Nom [{step}] : ").strip()
                            if new_name:
                                item["step_name"] = new_name
                            new_sel = input(f"      Selecteur [{sel[:40]}] : ").strip()
                            if new_sel:
                                item["selector"] = new_sel
                                item["event"]["selector"] = new_sel
                        except (EOFError, KeyboardInterrupt):
                            pass
                        to_add.append(item)
                    elif rep == "T":
                        # Tester le selecteur : afficher details + score (#13)
                        try:
                            print(f"      {Colors.CYAN}Selecteur : {item.get('selector', '?')}{Colors.RESET}")
                            alts = item.get("event", {}).get("selector_alternatives", [])
                            if alts:
                                print(f"      {Colors.CYAN}Alternatives : {', '.join(str(a)[:40] for a in alts[:3])}{Colors.RESET}")
                            score = item.get("confidence_score", 0)
                            fragile = "OUI" if score < 50 else "non"
                            print(f"      {Colors.CYAN}Score: {score}% | Fragile: {fragile}{Colors.RESET}")
                        except Exception:
                            pass
                        to_add.append(item)
                    elif rep == "V":
                        # Voir le contexte DOM de l'element (#13)
                        ev = item.get("event", {})
                        print(f"      {Colors.CYAN}--- Contexte DOM ---{Colors.RESET}")
                        print(f"      Tag     : {ev.get('element_tag', '?')}")
                        print(f"      Type    : {ev.get('element_type', '?')}")
                        print(f"      Name    : {ev.get('element_name', '?')}")
                        print(f"      ID      : {ev.get('element_id', '?')}")
                        print(f"      Classes : {ev.get('element_classes', '?')}")
                        print(f"      Text    : {str(ev.get('element_text', '?'))[:60]}")
                        print(f"      Auto    : {ev.get('autocomplete', '?')}")
                        print(f"      URL     : {str(ev.get('page_url', '?'))[:60]}")
                        sel_alts = ev.get("selector_alternatives", [])
                        if sel_alts:
                            print(f"      Alts    : {', '.join(str(a)[:40] for a in sel_alts[:5])}")
                        print(f"      {Colors.CYAN}--------------------{Colors.RESET}")
                        try:
                            rep2 = input(f"      Choix [O] : ").strip().upper()
                        except (EOFError, KeyboardInterrupt):
                            rep2 = "O"
                        if rep2 != "N":
                            to_add.append(item)
                    elif rep == "N":
                        pass  # Refuser
                    else:
                        to_add.append(item)
        
        if to_add:
            # Calculer et afficher le diff (#14)
            diff = _calculate_merge_diff(site_domain, to_add, session.steps_to_remove)
            if diff["added"] or diff["modified"] or diff["removed"]:
                _print_section("DIFF AVANT MERGE", "CYAN")
                for step, sel in diff["added"]:
                    print(f"    {Colors.GREEN}+ {step} : {sel}{Colors.RESET}")
                for step, old_s, new_s in diff["modified"]:
                    print(f"    {Colors.YELLOW}~ {step} : {old_s} → {new_s}{Colors.RESET}")
                for step in diff["removed"]:
                    print(f"    {Colors.RED}- {step}{Colors.RESET}")
            
            # Backup avant merge (#14)
            bak = _backup_config(site_domain)
            if bak:
                print(f"  {Colors.CYAN}Backup cree : {Path(bak).name}{Colors.RESET}")
            
            if merge_learned_into_config(site_domain, to_add):
                print(f"\n  {Colors.GREEN}[OK] {len(to_add)} element(s) fusionne(s) dans site_config{Colors.RESET}")
                session.status = "merged"
            else:
                print(f"\n  {Colors.YELLOW}[!] Echec fusion (fichier absent ?){Colors.RESET}")
    
    if session.steps_to_remove:
        _print_section(f"ETAPES MARQUEES POUR SUPPRESSION ({len(session.steps_to_remove)})", "RED")
        for s in session.steps_to_remove:
            print(f"     - {s}")
        rep_input = input(f"\n  Supprimer ces etapes du site_config ? [O/n] : ").strip().lower()
        if rep_input != "n":
            bak = _backup_config(site_domain)
            if bak:
                print(f"  {Colors.CYAN}Backup cree : {Path(bak).name}{Colors.RESET}")
            if remove_steps_from_config(site_domain, session.steps_to_remove):
                print(f"  {Colors.GREEN}[OK] Etapes supprimees - elles ne seront plus tentees{Colors.RESET}")
                session.status = "merged"
            else:
                print(f"  {Colors.YELLOW}[!] Echec suppression{Colors.RESET}")
    elif not session.learned_items:
        print(f"\n  {Colors.CYAN}Aucun element appris cette session.{Colors.RESET}")

    # Marquer la session comme terminee
    if session.status == "in_progress":
        session.status = "merged" if (session.learned_items or session.steps_to_remove) else "abandoned"
    session.save()

    # ========== P2: Export rapport de session (#31) ==========
    if session.learned_items or session.diagnostics:
        _export_session_report(session, site_domain, config, _p2_logger)

    # ========== CROSS-SESSION LEARNING (#11) ==========
    try:
        history = _update_learning_history(site_domain, session)
        recommendations = _get_learning_recommendations(site_domain)

        if recommendations["promote"]:
            _print_section("RECOMMANDATIONS CROSS-SESSION", "GREEN")
            print(f"  {Colors.GREEN}Selecteurs a promouvoir (>= 5 succes) :{Colors.RESET}")
            for step, sel in recommendations["promote"]:
                print(f"     {Colors.GREEN}→ {step} : '{sel[:50]}'{Colors.RESET}")

        if recommendations["remove"]:
            print(f"  {Colors.YELLOW}Etapes a supprimer (>= 5 echecs sans apprentissage) :{Colors.RESET}")
            for step in recommendations["remove"]:
                print(f"     {Colors.YELLOW}→ {step}{Colors.RESET}")

        if recommendations["fragile"]:
            print(f"  {Colors.RED}Selecteurs fragiles (echecs recurrents, confiance < 50%) :{Colors.RESET}")
            for step in recommendations["fragile"]:
                print(f"     {Colors.RED}→ {step}{Colors.RESET}")
    except Exception:
        pass

    # Broadcast fin de session (#20)
    _broadcast_hybrid("session_complete", {
        "session_id": session.session_id, "domain": session.domain,
        "status": session.status, "learned_count": len(session.learned_items),
        "removed_count": len(session.steps_to_remove),
        "diagnostics_count": len(session.diagnostics),
    })

    return 0 if success else 1


if __name__ == "__main__":
    _from_dash = "--new-session-id" in sys.argv
    try:
        code = main()
    except Exception as e:
        print(f"\n  \033[91m[ERREUR FATALE] {e}\033[0m")
        import traceback
        traceback.print_exc()
        code = 1
    if _from_dash:
        input("\n  Appuyez sur Entree pour fermer...")
    sys.exit(code)
