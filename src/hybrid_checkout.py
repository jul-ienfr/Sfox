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

# Repertoire des sessions hybrides
HYBRID_SESSIONS_DIR = DATA_DIR / "hybrid_sessions"

# Timeout par defaut pour l'attente d'action utilisateur (secondes)
DEFAULT_HYBRID_TIMEOUT_SEC = 120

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
            custom = settings.get("hybrid_keybindings", {})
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


# ========== CONFIGURATION ==========
def load_urls_from_file() -> List[str]:
    """Charge les URLs depuis data/urls.txt."""
    urls_file = DATA_DIR / "urls.txt"
    if not urls_file.exists():
        return []
    lines = urls_file.read_text(encoding="utf-8").strip().splitlines()
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]


# ========== HYBRID SESSION ==========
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
        }

    def save(self):
        """Sauvegarde incrementale de la session sur disque."""
        HYBRID_SESSIONS_DIR.mkdir(parents=True, exist_ok=True)
        self.last_update = datetime.datetime.now().isoformat()
        path = HYBRID_SESSIONS_DIR / f"{self.session_id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=2, ensure_ascii=False)

    @classmethod
    def load(cls, session_id: str) -> Optional["HybridSession"]:
        """Charge une session depuis le disque."""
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

        # === PHASE 2 : Suggestions intelligentes (#5) ===
        candidates = _suggest_candidates(page, step_name, phase, logger)

        # Charger les raccourcis configurables (#36)
        keybindings = _load_hybrid_keybindings()
        keys_display = (f"{keybindings['retry']}:Reprendre  {keybindings['pass']}:Passer  "
                        f"{keybindings['stop']}:Stop  {keybindings['drop']}:Supprimer  "
                        f"{keybindings['add_mode']}:Ajouter  {keybindings['undo']}:Annuler")

        logger.write("APPRENTISSAGE", "=" * 50, "MAGENTA")
        if step_name.startswith("verification_failed:"):
            elems = step_name.replace("verification_failed:", "").replace(",", ", ")
            logger.write("APPRENTISSAGE", f"VERIFICATION ECHOUEE - Corrigez manuellement : {elems}", "YELLOW")
            logger.write("APPRENTISSAGE", "(cochez les cases, remplissez les champs, etc.)", "YELLOW")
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

        # Heartbeat pour detecter crash navigateur
        health = PageHealthCheck()
        page_dead = threading.Event()

        def _on_page_dead():
            page_dead.set()
            session.user_choice = "stop"

        health.start_heartbeat(page, interval_ms=5000, on_dead_cb=_on_page_dead)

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
                        # Reset timer quand un event est capture
                        with captured_lock:
                            if captured_events:
                                deadline = time.time() + timeout_sec
                        try:
                            page.wait_for_timeout(100)
                        except (RuntimeError, TimeoutError):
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
                # Suggerer un nom via inference
                inferred = _infer_field_type(ev)
                suggestion = inferred or "etape_ajout"
                try:
                    nom = input(f"  Nom de la nouvelle etape [{suggestion}] : ").strip() or suggestion
                except (EOFError, KeyboardInterrupt):
                    nom = suggestion
                item = _build_learned_item(ev, nom, phase)
                if screenshot_path:
                    item["screenshot_path"] = screenshot_path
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


# ========== SESSION GLOBALE ==========
_active_session: Optional[HybridSession] = None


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


def merge_learned_into_config(domain: str, items_to_add: List[Dict]) -> bool:
    """Fusionne les elements acceptes dans site_config.json."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists():
        return False
    try:
        from auto_to_site_config import generate_selector_config, detect_interaction_type
    except ImportError:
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

    config["selectors"] = selectors
    config["injection_phases"] = injection_phases
    config["phases_order"] = phases_order
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    return True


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
  %(prog)s --step-by-step            Pause apres chaque action reussie
  %(prog)s --silent                  Zero interruption, tous echecs auto-skip
  %(prog)s --observe --url https://... Observation pure (recorder sans injection)
  %(prog)s --replay abc123           Rejoue les actions d'une session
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
    parser.add_argument("--profile", type=str, default=None,
                        help="Nom du profil a utiliser (ex: MonProfil)")
    parser.add_argument("--device-key", type=str, default=None,
                        help="Cle device pour les profils unifies (ex: desktop, mobile)")
    parser.add_argument("--session-id", type=str, default=None,
                        help="ID d'une session existante a reprendre")
    args, _ = parser.parse_known_args()

    # Nettoyage des sessions anciennes au demarrage (#37)
    try:
        settings_path = DATA_DIR / "settings.json"
        retention = DEFAULT_SESSION_RETENTION_DAYS
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                _settings = json.load(f)
            retention = _settings.get("hybrid_session_retention_days", retention)
        cleaned = _cleanup_old_sessions(retention_days=retention)
        if cleaned:
            print(f"  {Colors.CYAN}[CLEANUP] {cleaned} session(s) ancienne(s) supprimee(s){Colors.RESET}")
    except Exception:
        pass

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
        from core import Logger
        logger = Logger()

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

    resize_console(30, 90)
    mode_label = ("Step-by-Step" if args.step_by_step
                  else "Silencieux" if args.silent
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

    selected_profiles = []
    urls = []

    if args.url:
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

    if not urls:
        print(f"{Colors.RED}[!] Aucune URL.{Colors.RESET}")
        return 1

    config = cr_load_site_config(urls[0])
    if not config:
        print(f"{Colors.RED}[!] Pas de config pour {urls[0]}{Colors.RESET}")
        return 1

    site_domain = config.get("domains", ["unknown"])[0]
    profile_name = selected_profiles[0]["name"]
    device_key = selected_profiles[0].get("device_key")

    # Chercher une session pendante pour ce domaine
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

    success = execute_profile(profile_name, urls, device_key,
                             on_step_failed_callback=learn_mode_callback, **extra_kwargs)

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
    session = _active_session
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

    # ========== REVUE ==========
    if session.learned_items:
        _print_section(f"REVUE DES ELEMENTS APPRIS ({len(session.learned_items)})", "MAGENTA")
        to_add = []
        for i, item in enumerate(session.learned_items, 1):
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
            if value and not value.startswith("["):
                info_parts.append(f"val={value[:30]}")
            info = " | ".join(info_parts)

            print(f"\n  [{i}/{len(session.learned_items)}] {sc} Etape '{step}' : {sel}")
            print(f"      {Colors.CYAN}{info}{Colors.RESET}")
            rep = input(f"      Ajouter au site_config ? [O/n] : ").strip().lower()
            if rep != "n":
                to_add.append(item)
        if to_add and merge_learned_into_config(site_domain, to_add):
            print(f"\n  {Colors.GREEN}[OK] {len(to_add)} element(s) ajoute(s) au site_config{Colors.RESET}")
            session.status = "merged"
        elif to_add:
            print(f"\n  {Colors.YELLOW}[!] Echec fusion (fichier absent ?){Colors.RESET}")

    if session.steps_to_remove:
        _print_section(f"ETAPES MARQUEES POUR SUPPRESSION ({len(session.steps_to_remove)})", "RED")
        for s in session.steps_to_remove:
            print(f"     - {s}")
        rep = input(f"\n  Supprimer ces etapes du site_config ? [O/n] : ").strip().lower()
        if rep != "n" and remove_steps_from_config(site_domain, session.steps_to_remove):
            print(f"  {Colors.GREEN}[OK] Etapes supprimees - elles ne seront plus tentees{Colors.RESET}")
            session.status = "merged"
        elif rep != "n":
            print(f"  {Colors.YELLOW}[!] Echec suppression{Colors.RESET}")
    elif not session.learned_items:
        print(f"\n  {Colors.CYAN}Aucun element appris cette session.{Colors.RESET}")

    # Marquer la session comme terminee
    if session.status == "in_progress":
        session.status = "merged" if (session.learned_items or session.steps_to_remove) else "abandoned"
    session.save()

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
    sys.exit(main())
