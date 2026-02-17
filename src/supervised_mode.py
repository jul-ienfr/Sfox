#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mode Supervise - Le bot remplit automatiquement, l'utilisateur corrige en temps reel.

Le systeme detecte les corrections humaines (via isTrusted) et les enregistre
pour ameliorer la config du site. Combine le meilleur du mode universel
(detection automatique) et du recorder (apprentissage humain).
"""

import json
import re
import sys
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

sys.path.insert(0, str(Path(__file__).parent))


# ========== FIELD VALUE RESOLUTION ==========
# Importe depuis le module partage (elimine la duplication avec hybrid_checkout)
from checkout.field_utils import resolve_field_value as _resolve_field_value
from checkout.field_utils import FIELD_VALUE_MAP as _FIELD_VALUE_MAP


def _find_advance_button(buttons: List[Dict]) -> Optional[Dict]:
    """Trouve le meilleur bouton pour avancer dans le checkout."""
    if not buttons:
        return None

    priority_order = ["submit_order", "proceed_checkout", "continue", "add_to_cart"]
    by_type = {}
    for btn in buttons:
        btn_type = btn.get("button_type", "")
        if btn_type not in by_type:
            by_type[btn_type] = btn

    for ptype in priority_order:
        if ptype in by_type:
            return by_type[ptype]

    # Fallback: premier bouton avec un score decent
    scored = sorted(buttons, key=lambda b: b.get("confidence", 0), reverse=True)
    return scored[0] if scored else None


# ========== SUPERVISED SESSION ==========

class SupervisedSession:
    """Gere une session de checkout supervisee.

    Le bot remplit les champs automatiquement. L'utilisateur peut :
    - Corriger un champ mal rempli -> le systeme enregistre la correction
    - Remplir un champ que le bot n'a pas detecte -> le systeme l'ajoute
    - Cliquer un bouton que le bot n'a pas trouve -> le systeme l'enregistre
    """

    def __init__(self, page, config: Dict, profile_data: Dict, logger):
        self.page = page
        self.config = config
        self.profile_data = profile_data
        self.logger = logger
        self.corrections: List[Dict] = []
        self.bot_actions: List[Dict] = []
        self._script_injected = False
        self._phase_count = 0

    def inject_supervised_script(self):
        """Injecte supervised_recorder.js dans la page."""
        js_path = Path(__file__).parent / "supervised_recorder.js"
        if not js_path.exists():
            self.logger.write("WARN", "supervised_recorder.js non trouve", "YELLOW")
            return
        try:
            js_code = js_path.read_text(encoding="utf-8")
            self.page.evaluate(js_code)
            self._script_injected = True
        except Exception as e:
            self.logger.write("WARN", f"Erreur injection supervised script: {e}", "YELLOW")

    def ensure_script_injected(self):
        """Re-injecte le script si la page a change (navigation)."""
        try:
            installed = self.page.evaluate("!!window._supervisedRecorderInstalled")
            if not installed:
                self.inject_supervised_script()
        except Exception:
            self.inject_supervised_script()

    def mark_bot_action(self, selector: str, field_name: str, value: str):
        """Previent le JS qu'une action bot va avoir lieu."""
        if not self._script_injected:
            return
        try:
            self.page.evaluate(
                "(args) => window._markBotAction(args[0], args[1], args[2])",
                [selector, field_name, str(value)[:200]]
            )
        except Exception:
            pass
        self.bot_actions.append({
            "selector": selector,
            "field_name": field_name,
            "value": value,
            "timestamp": time.time()
        })

    def mark_bot_action_done(self, selector: str, success: bool):
        """Marque une action bot comme terminee."""
        if not self._script_injected:
            return
        try:
            self.page.evaluate(
                "(args) => window._markBotActionDone(args[0], args[1])",
                [selector, success]
            )
        except Exception:
            pass

    def collect_human_corrections(self) -> List[Dict]:
        """Recupere les nouvelles corrections humaines depuis le JS."""
        if not self._script_injected:
            return []
        try:
            raw = self.page.evaluate("window._getSupervisedEvents()")
            if not raw:
                return []
            all_events = json.loads(raw)
            new_events = all_events[len(self.corrections):]
            self.corrections.extend(new_events)
            return new_events
        except Exception:
            return []

    def wait_for_human_intervention(self, timeout_sec: float = 15) -> List[Dict]:
        """Attend les corrections humaines ou timeout.

        Poll toutes les 0.5s. Si correction detectee, attend 3s de grace.
        """
        start = time.time()
        found: List[Dict] = []
        grace_deadline = None

        while True:
            elapsed = time.time() - start
            if grace_deadline and time.time() > grace_deadline:
                break
            if not grace_deadline and elapsed >= timeout_sec:
                break

            new = self.collect_human_corrections()
            if new:
                found.extend(new)
                grace_deadline = time.time() + 3.0  # 3s de grace apres derniere correction
                for ev in new:
                    action = ev.get("action", "unknown")
                    if action == "correction":
                        self.logger.write(
                            "LEARN",
                            f"Correction: {ev.get('field_name', '?')} -> '{str(ev.get('human_value', ''))[:30]}'",
                            "CYAN"
                        )
                    elif action == "new_field":
                        sel = str(ev.get("selector", "?"))[:50]
                        self.logger.write("LEARN", f"Nouveau champ: {sel}", "CYAN")
                    elif ev.get("type") == "human_click":
                        txt = str(ev.get("element_text", ""))[:40]
                        self.logger.write("LEARN", f"Clic humain: {txt}", "CYAN")

            try:
                self.page.wait_for_timeout(500)
            except Exception:
                time.sleep(0.5)

        return found

    def get_session_summary(self) -> Dict:
        """Resume de la session."""
        field_corrections = sum(1 for c in self.corrections if c.get("action") == "correction")
        new_fields = sum(1 for c in self.corrections if c.get("action") == "new_field")
        human_clicks = sum(1 for c in self.corrections if c.get("type") == "human_click")
        return {
            "total_corrections": len(self.corrections),
            "field_corrections": field_corrections,
            "new_fields": new_fields,
            "human_clicks": human_clicks,
            "bot_actions": len(self.bot_actions),
            "phases": self._phase_count,
        }

    def generate_improved_config(self) -> Dict:
        """Genere une config amelioree en fusionnant bot + corrections humaines."""
        config = json.loads(json.dumps(self.config))  # deep copy
        selectors = config.get("selectors", {})

        for correction in self.corrections:
            action = correction.get("action")

            if action == "correction":
                field_name = correction.get("field_name")
                if field_name and field_name in selectors:
                    new_sel = correction.get("selector", "")
                    if new_sel:
                        old_sel = selectors[field_name].get("selector", "")
                        selectors[field_name]["selector"] = new_sel
                        if old_sel and old_sel != new_sel:
                            alts = selectors[field_name].get("selector_alt", [])
                            if old_sel not in alts:
                                alts.insert(0, old_sel)
                            selectors[field_name]["selector_alt"] = alts[:10]
                        selectors[field_name]["_confidence"] = 100
                        selectors[field_name]["_human_verified"] = True

            elif action == "new_field":
                selector = correction.get("selector", "")
                if not selector:
                    continue
                field_name = self._guess_field_name(correction)
                if field_name and field_name not in selectors:
                    tag = (correction.get("element_tag") or "").upper()
                    interaction = "dropdown" if tag == "SELECT" else "input"
                    selectors[field_name] = {
                        "selector": selector,
                        "interaction": interaction,
                        "_confidence": 100,
                        "_human_verified": True,
                        "_auto_detected": False,
                    }

            elif correction.get("type") == "human_click":
                selector = correction.get("selector", "")
                text = (correction.get("element_text") or "")[:40].strip()
                if selector and text:
                    safe = re.sub(r"[^a-z0-9_]", "_", text.lower())[:20].strip("_")
                    btn_name = f"btn_{safe}" if safe else "btn_human"
                    if btn_name not in selectors:
                        selectors[btn_name] = {
                            "selector": selector,
                            "interaction": "button",
                            "_confidence": 100,
                            "_human_verified": True,
                        }

        config["selectors"] = selectors
        config["_supervised_corrections"] = len(self.corrections)
        return config

    def _guess_field_name(self, correction: Dict) -> Optional[str]:
        """Devine le nom standardise d'un champ depuis ses attributs."""
        try:
            from field_patterns import AUTOCOMPLETE_MAP, FIELD_MAPPING_PATTERNS
        except ImportError:
            return correction.get("element_name")

        autocomplete = (correction.get("autocomplete") or "").strip()
        if autocomplete in AUTOCOMPLETE_MAP:
            return AUTOCOMPLETE_MAP[autocomplete]

        name = (correction.get("element_name") or "").lower()
        el_id = (correction.get("element_id") or "").lower()
        placeholder = (correction.get("placeholder") or "").lower()
        search = f"{name} {el_id} {placeholder}"

        for field_name, patterns in FIELD_MAPPING_PATTERNS.items():
            if isinstance(patterns, list):
                for pattern in patterns:
                    try:
                        if re.search(pattern, search, re.IGNORECASE):
                            return field_name
                    except re.error:
                        continue

        if name:
            return name.replace("-", "_").replace("[", "").replace("]", "")
        return None


# ========== MAIN FUNCTION ==========

def run_supervised_checkout(page, config: Dict, profile_data: Dict, logger) -> bool:
    """Execute un checkout en mode supervise : bot auto + corrections humaines."""
    try:
        from universal_field_scanner import scan_page_fields, scan_page_buttons
        from universal_checkout import detect_confirmation_page, detect_platform_from_page
    except ImportError as e:
        logger.write("ERR", f"Imports manquants pour mode supervise: {e}", "RED")
        return False

    session = SupervisedSession(page, config, profile_data, logger)
    session.inject_supervised_script()

    platform = None
    try:
        platform = detect_platform_from_page(page)
    except Exception:
        pass

    max_iterations = 10
    pause_sec = config.get("execution_settings", {}).get("supervised_pause_sec", 15)

    logger.write("===", "MODE SUPERVISE - Le bot remplit, vous corrigez si besoin", "MAGENTA")
    logger.write("INFO", f"Pause de {pause_sec}s entre chaque phase pour vos corrections", "CYAN")

    for iteration in range(max_iterations):
        session.ensure_script_injected()
        session._phase_count = iteration + 1

        # Verification confirmation
        try:
            if detect_confirmation_page(page, platform):
                logger.write("OK", "Page de confirmation detectee - checkout reussi!", "GREEN")
                _save_if_corrections(session, config, logger)
                return True
        except Exception:
            pass

        # Scan champs visibles
        try:
            fields = scan_page_fields(page)
        except Exception:
            fields = []

        if not fields:
            logger.write("WARN", f"Phase {iteration + 1}: aucun champ detecte", "YELLOW")
            logger.write("INFO", f"Attente intervention humaine ({pause_sec}s)...", "CYAN")
            corrections = session.wait_for_human_intervention(timeout_sec=pause_sec)
            if not corrections:
                break
            continue

        logger.write("===", f"PHASE {iteration + 1} - {len(fields)} champs detectes", "YELLOW")

        # Remplir les champs automatiquement
        filled = 0
        for field in fields:
            field_name = field.get("field_name", "")
            selector = field.get("selector", "")
            interaction = field.get("interaction", "input")

            value = _resolve_field_value(field_name, profile_data)
            if not value:
                continue

            session.mark_bot_action(selector, field_name, value)

            try:
                if interaction == "dropdown":
                    _do_fill_dropdown(page, selector, value)
                else:
                    _do_fill_input(page, selector, value)
                session.mark_bot_action_done(selector, True)
                filled += 1
            except Exception as e:
                session.mark_bot_action_done(selector, False)
                logger.write("WARN", f"Echec remplissage {field_name}: {e}", "YELLOW")

        logger.write("OK", f"{filled}/{len(fields)} champs remplis automatiquement", "GREEN")
        logger.write("INFO", f"Vous avez {pause_sec}s pour corriger...", "CYAN")

        # Attendre les corrections humaines
        corrections = session.wait_for_human_intervention(timeout_sec=pause_sec)
        if corrections:
            logger.write("OK", f"{len(corrections)} intervention(s) humaine(s) enregistree(s)", "GREEN")

        # Trouver et cliquer le bouton d'avancement
        try:
            buttons = scan_page_buttons(page)
        except Exception:
            buttons = []

        advance = _find_advance_button(buttons)
        if advance:
            btn_text = (advance.get("text", "") or advance.get("element_text", ""))[:30]
            logger.write("GO", f"Clic: {btn_text}", "CYAN")
            try:
                page.click(advance["selector"], timeout=5000)
                page.wait_for_timeout(2000)
            except Exception:
                logger.write("WARN", "Clic bouton echoue - attente intervention humaine", "YELLOW")
                session.wait_for_human_intervention(timeout_sec=pause_sec)
        else:
            logger.write("WARN", "Aucun bouton detecte - attente clic humain", "YELLOW")
            session.wait_for_human_intervention(timeout_sec=pause_sec)

    # Resume final
    summary = session.get_session_summary()
    logger.write("===", "RESUME MODE SUPERVISE", "MAGENTA")
    logger.write("INFO",
        f"Phases: {summary['phases']}, "
        f"Corrections: {summary['field_corrections']}, "
        f"Nouveaux champs: {summary['new_fields']}, "
        f"Clics humains: {summary['human_clicks']}",
        "CYAN"
    )

    _save_if_corrections(session, config, logger)

    try:
        return detect_confirmation_page(page, platform)
    except Exception:
        return False


def _save_if_corrections(session: SupervisedSession, config: Dict, logger):
    """Sauvegarde la config amelioree si des corrections existent."""
    if not session.corrections:
        return
    try:
        improved = session.generate_improved_config()
        from universal_checkout import save_runtime_config
        from urllib.parse import urlparse
        domain = urlparse(session.page.url).netloc.replace("www.", "")
        save_runtime_config(improved, domain, quality_score=90)
        logger.write("OK", f"Config amelioree sauvegardee ({len(session.corrections)} corrections)", "GREEN")
    except Exception as e:
        logger.write("WARN", f"Erreur sauvegarde config supervisee: {e}", "YELLOW")


def _do_fill_input(page, selector: str, value: str):
    """Remplit un champ input de maniere humaine."""
    el = page.locator(selector).first
    el.click(timeout=3000)
    page.wait_for_timeout(100)
    el.fill("")
    page.wait_for_timeout(50)
    el.type(str(value), delay=40)


def _do_fill_dropdown(page, selector: str, value: str):
    """Selectionne une option dans un dropdown."""
    el = page.locator(selector).first
    try:
        el.select_option(value=value, timeout=3000)
    except Exception:
        try:
            el.select_option(label=value, timeout=3000)
        except Exception:
            el.click(timeout=3000)
            page.wait_for_timeout(300)
            page.keyboard.type(value)
            page.keyboard.press("Enter")


# ========== MERGE STANDALONE ==========

def merge_supervised_corrections(base_config: Dict, corrections: List[Dict], domain: str) -> Dict:
    """Fusionne des corrections supervisees dans une config (usage standalone)."""
    session = object.__new__(SupervisedSession)
    session.config = base_config
    session.corrections = corrections
    session.bot_actions = []
    return session.generate_improved_config()
