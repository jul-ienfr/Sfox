#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recorder AI Assist — IA-assisted selector suggestion for the Site Recorder.

Analyses the current page DOM, identifies form fields, and suggests CSS selectors
using the AI Assistant addon's LLM engine. Human validates/rejects each suggestion.
"""

import base64
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_logger = logging.getLogger("recorder-ai-assist")


@dataclass
class SelectorSuggestion:
    """A single AI-suggested selector for a form field."""
    field_name: str
    selector: str
    confidence: int  # 0-100
    field_type: str  # e.g. "email", "first_name", "card_number"
    reasoning: str = ""
    alternatives: List[str] = field(default_factory=list)
    accepted: Optional[bool] = None  # None = pending, True/False = user decision


class RecorderAIAssist:
    """AI-assisted page analysis for the Site Recorder.

    Usage:
        assist = RecorderAIAssist()
        suggestions = assist.analyze_page(page)
        assist.highlight_suggestions(page, suggestions)
        # User reviews...
        assist.apply_suggestion(config, "email", "#checkout-email")
    """

    # Specialized prompts for different field categories
    PROMPT_FORM_FIELDS = (
        "Analyse ce DOM de page web. Identifie tous les champs de formulaire "
        "d'identité : email, prénom, nom, adresse, ville, code postal, pays, téléphone. "
        "Pour chaque champ trouvé, fournis un sélecteur CSS robuste (data-testid > name > id > aria-label). "
        "Réponds en JSON: {fields: [{field_name, selector, confidence (0-100), field_type, reasoning}]}"
    )

    PROMPT_PAYMENT_FIELDS = (
        "Analyse ce DOM de page web. Identifie les champs de paiement : "
        "numéro de carte, date d'expiration, CVV/CVC, nom du titulaire. "
        "Identifie aussi les iframes de PSP (Stripe, Adyen, Braintree, etc.). "
        "Pour chaque champ, fournis un sélecteur CSS robuste. "
        "Réponds en JSON: {fields: [{field_name, selector, confidence (0-100), field_type, reasoning}], "
        "iframe_psp: {detected: bool, psp_name: str, iframe_selector: str}}"
    )

    PROMPT_NAVIGATION = (
        "Analyse ce DOM de page web. Identifie les boutons d'action principaux : "
        "bouton suivant/continuer, bouton valider/commander, bouton payer, "
        "bouton accepter (CGV/cookies). "
        "Pour chaque bouton, fournis un sélecteur CSS robuste. "
        "Réponds en JSON: {buttons: [{name, selector, confidence (0-100), action_type, reasoning}]}"
    )

    PROMPT_PHASE_DETECTION = (
        "Analyse ce DOM et l'URL de la page web. Identifie l'étape actuelle du checkout : "
        "cart, shipping_info, shipping_method, billing, payment, review, confirmation. "
        "Identifie aussi les étapes visibles (tabs, breadcrumb, steps). "
        "Réponds en JSON: {current_phase: str, all_phases: [str], confidence (0-100), indicators: [str]}"
    )

    def __init__(self):
        self._ai_module = None
        self._engine = None

    def _get_ai(self):
        """Lazy-load AI assistant module."""
        if self._ai_module is not None:
            return self._ai_module
        try:
            from addons_loader import addons_loader
            ai = addons_loader.get_addon("ai-assistant")
            if ai and ai.get("module"):
                mod = ai["module"]
                if hasattr(mod, '_is_available') and mod._is_available():
                    self._ai_module = mod
                    return mod
        except Exception:
            pass
        self._ai_module = False  # Mark as unavailable
        return False

    def _get_engine(self):
        """Lazy-load LLM engine."""
        if self._engine is not None:
            return self._engine
        try:
            ai = self._get_ai()
            if ai and hasattr(ai, '_get_engine'):
                self._engine = ai._get_engine()
                return self._engine
        except Exception:
            pass
        self._engine = False
        return False

    def is_available(self) -> bool:
        """Check if AI assistance is available."""
        ai = self._get_ai()
        return bool(ai)

    def analyze_page(self, page, analysis_type: str = "all") -> List[SelectorSuggestion]:
        """Analyze the current page and return selector suggestions.

        Args:
            page: Playwright Page object
            analysis_type: "form", "payment", "navigation", "phase", or "all"

        Returns:
            List of SelectorSuggestion objects
        """
        ai = self._get_ai()
        if not ai:
            _logger.info("[ai-assist] AI not available, skipping analysis")
            return []

        # Capture DOM
        dom_html = self._capture_dom(page)
        if not dom_html:
            return []

        # Capture screenshot for vision-capable providers
        screenshot_b64 = self._capture_screenshot(page)

        # Build prompts based on analysis type
        prompts = []
        if analysis_type in ("form", "all"):
            prompts.append(("form", self.PROMPT_FORM_FIELDS))
        if analysis_type in ("payment", "all"):
            prompts.append(("payment", self.PROMPT_PAYMENT_FIELDS))
        if analysis_type in ("navigation", "all"):
            prompts.append(("navigation", self.PROMPT_NAVIGATION))

        suggestions = []
        for category, prompt in prompts:
            try:
                result = self._call_llm(
                    prompt=prompt,
                    dom_html=dom_html,
                    page_url=page.url,
                    screenshot_b64=screenshot_b64,
                )
                parsed = self._parse_suggestions(result, category)
                suggestions.extend(parsed)
            except Exception as e:
                _logger.debug(f"[ai-assist] Analysis error ({category}): {e}")

        _logger.info(f"[ai-assist] Found {len(suggestions)} suggestions")
        return suggestions

    def detect_phase(self, page) -> Dict[str, Any]:
        """Detect the current checkout phase.

        Returns:
            Dict with current_phase, all_phases, confidence, indicators
        """
        ai = self._get_ai()
        if not ai:
            return {}

        dom_html = self._capture_dom(page)
        if not dom_html:
            return {}

        try:
            result = self._call_llm(
                prompt=self.PROMPT_PHASE_DETECTION,
                dom_html=dom_html,
                page_url=page.url,
            )
            if isinstance(result, dict) and not result.get("parse_error"):
                return result
        except Exception as e:
            _logger.debug(f"[ai-assist] Phase detection error: {e}")

        return {}

    def highlight_suggestions(self, page, suggestions: List[SelectorSuggestion]):
        """Inject JS to highlight suggested elements on the page.

        Colors: green = confidence > 80%, orange = 50-80%, red = < 50%
        """
        if not suggestions:
            return

        highlights = []
        for s in suggestions:
            if s.confidence > 80:
                color = "#2ecc71"  # green
            elif s.confidence >= 50:
                color = "#f39c12"  # orange
            else:
                color = "#e74c3c"  # red
            highlights.append({
                "selector": s.selector,
                "color": color,
                "label": f"{s.field_name} ({s.confidence}%)",
                "field_type": s.field_type,
            })

        try:
            page.evaluate("""(highlights) => {
                // Remove previous AI highlights
                document.querySelectorAll('._sf_ai_highlight').forEach(el => {
                    el.style.outline = el.dataset.origOutline || '';
                    const lbl = el.querySelector('._sf_ai_label');
                    if (lbl) lbl.remove();
                    el.classList.remove('_sf_ai_highlight');
                });

                highlights.forEach(h => {
                    try {
                        const el = document.querySelector(h.selector);
                        if (!el) return;
                        el.dataset.origOutline = el.style.outline;
                        el.style.outline = '3px solid ' + h.color;
                        el.classList.add('_sf_ai_highlight');

                        // Add floating label
                        const lbl = document.createElement('span');
                        lbl.className = '_sf_ai_label';
                        lbl.textContent = h.label;
                        lbl.style.cssText = 'position:absolute;top:-20px;left:0;' +
                            'background:' + h.color + ';color:#fff;font-size:11px;' +
                            'padding:2px 6px;border-radius:3px;font-family:monospace;' +
                            'z-index:2147483646;pointer-events:none;white-space:nowrap;';
                        el.style.position = el.style.position || 'relative';
                        el.appendChild(lbl);
                    } catch(e) {}
                });
            }""", highlights)
        except Exception as e:
            _logger.debug(f"[ai-assist] Highlight injection error: {e}")

    def clear_highlights(self, page):
        """Remove all AI highlights from the page."""
        try:
            page.evaluate("""() => {
                document.querySelectorAll('._sf_ai_highlight').forEach(el => {
                    el.style.outline = el.dataset.origOutline || '';
                    const lbl = el.querySelector('._sf_ai_label');
                    if (lbl) lbl.remove();
                    el.classList.remove('_sf_ai_highlight');
                });
            }""")
        except Exception:
            pass

    def apply_suggestion(self, config: Dict, field_name: str, new_selector: str) -> bool:
        """Apply an accepted suggestion to the site config.

        Takes a snapshot via ConfigVersionManager before modifying.

        Args:
            config: The site_config dict (modified in place)
            field_name: The field to update (e.g. "email")
            new_selector: The new CSS selector

        Returns:
            True if applied successfully
        """
        try:
            # Snapshot before modification
            try:
                from config.version_manager import ConfigVersionManager
                vm = ConfigVersionManager()
                domain = ""
                if config.get("domains"):
                    domain = config["domains"][0]
                vm.snapshot(domain, config)
            except Exception:
                pass  # Version manager optional

            # Update selector in config
            selectors = config.get("selectors", {})
            if field_name in selectors:
                if isinstance(selectors[field_name], dict):
                    selectors[field_name]["selector"] = new_selector
                else:
                    selectors[field_name] = {"selector": new_selector, "interaction": "fill"}
            else:
                selectors[field_name] = {"selector": new_selector, "interaction": "fill"}

            config["selectors"] = selectors
            _logger.info(f"[ai-assist] Applied suggestion: {field_name} -> {new_selector}")
            return True

        except Exception as e:
            _logger.warning(f"[ai-assist] Failed to apply suggestion: {e}")
            return False

    def reject_suggestion(self, suggestion: SelectorSuggestion, reason: str = ""):
        """Record a rejected suggestion for feedback loop."""
        try:
            ai = self._get_ai()
            if ai and hasattr(ai, 'record_feedback'):
                ai.record_feedback(
                    task="suggest_selector",
                    context_hash=f"{suggestion.field_name}:{suggestion.selector}",
                    suggestion={"selector": suggestion.selector, "field_type": suggestion.field_type},
                    accepted=False,
                )
        except Exception:
            pass

    def accept_suggestion(self, suggestion: SelectorSuggestion):
        """Record an accepted suggestion for feedback loop."""
        try:
            ai = self._get_ai()
            if ai and hasattr(ai, 'record_feedback'):
                ai.record_feedback(
                    task="suggest_selector",
                    context_hash=f"{suggestion.field_name}:{suggestion.selector}",
                    suggestion={"selector": suggestion.selector, "field_type": suggestion.field_type},
                    accepted=True,
                )
        except Exception:
            pass

    # ----------------------------------------------------------------
    # Private helpers
    # ----------------------------------------------------------------

    def _capture_dom(self, page) -> str:
        """Capture and compress the page DOM for LLM consumption."""
        try:
            html = page.evaluate("""() => {
                // Get body HTML, removing scripts/styles
                const clone = document.body.cloneNode(true);
                clone.querySelectorAll('script, style, noscript, link[rel="stylesheet"]').forEach(el => el.remove());
                // Remove hidden elements
                clone.querySelectorAll('[style*="display:none"], [style*="display: none"], [hidden]').forEach(el => el.remove());
                return clone.innerHTML;
            }""")

            # Use context_builder if available for compression
            try:
                ai = self._get_ai()
                if ai and hasattr(ai, 'compress_dom'):
                    return ai.compress_dom(html, max_length=6000)
                elif ai:
                    # Try importing context_builder from the addon package
                    import importlib
                    cb = importlib.import_module("addons.addon-ai-assistant.context_builder")
                    if hasattr(cb, 'compress_dom'):
                        return cb.compress_dom(html, max_length=6000)
            except Exception:
                pass

            # Fallback: simple truncation
            if len(html) > 6000:
                html = html[:6000] + "\n<!-- truncated -->"
            return html

        except Exception as e:
            _logger.debug(f"[ai-assist] DOM capture error: {e}")
            return ""

    def _capture_screenshot(self, page) -> Optional[str]:
        """Capture a base64 screenshot if possible."""
        try:
            screenshot_bytes = page.screenshot(type="png")
            return base64.b64encode(screenshot_bytes).decode("ascii")
        except Exception:
            return None

    def _call_llm(self, prompt: str, dom_html: str, page_url: str = "",
                  screenshot_b64: Optional[str] = None) -> Dict:
        """Call the LLM engine with DOM context."""
        ai = self._get_ai()
        if not ai:
            return {}

        engine = self._get_engine()
        if not engine:
            return {}

        # Build user message with DOM context
        user_content = f"URL: {page_url}\n\nDOM:\n{dom_html}"

        system_prompt = (
            "Tu es un expert en sélecteurs CSS/XPath et en automatisation Playwright pour le e-commerce. "
            + prompt +
            "\nNe mets PAS de markdown code blocks autour du JSON."
        )

        try:
            config = ai._config.config if hasattr(ai, '_config') else {}
            result = engine._call(
                provider_name=engine._resolve_provider("suggest_fix", config),
                system=system_prompt,
                messages=[{"role": "user", "content": user_content}],
                config=config,
                max_tokens=2048,
                image_b64=screenshot_b64,
                task="suggest_fix",
            )
            return engine._parse_json_response(result.get("text", ""))
        except Exception as e:
            _logger.debug(f"[ai-assist] LLM call error: {e}")
            return {}

    def _parse_suggestions(self, result: Dict, category: str) -> List[SelectorSuggestion]:
        """Parse LLM response into SelectorSuggestion objects."""
        suggestions = []
        if not result or result.get("parse_error"):
            return suggestions

        # Parse form/payment fields
        fields = result.get("fields", [])
        for f in fields:
            if not isinstance(f, dict):
                continue
            suggestions.append(SelectorSuggestion(
                field_name=f.get("field_name", f.get("name", "unknown")),
                selector=f.get("selector", ""),
                confidence=int(f.get("confidence", 50)),
                field_type=f.get("field_type", f.get("type", category)),
                reasoning=f.get("reasoning", ""),
                alternatives=f.get("alternatives", []),
            ))

        # Parse navigation buttons
        buttons = result.get("buttons", [])
        for b in buttons:
            if not isinstance(b, dict):
                continue
            suggestions.append(SelectorSuggestion(
                field_name=b.get("name", "button"),
                selector=b.get("selector", ""),
                confidence=int(b.get("confidence", 50)),
                field_type=b.get("action_type", "button"),
                reasoning=b.get("reasoning", ""),
            ))

        # Filter out suggestions with empty selectors
        return [s for s in suggestions if s.selector]
