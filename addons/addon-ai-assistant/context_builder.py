#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Context Builder — Construit des contextes focusés et sécurisés pour les appels LLM.

Fonctionnalités :
- Compression DOM (suppression scripts, styles, hidden, data-*)
- Masquage de valeurs sensibles (emails, cartes, tel)
- Troncature intelligente des sessions
- Injection de feedbacks pertinents
"""

import hashlib
import json
import re
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Sensitive data patterns
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
_CARD_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
_CARD_PARTIAL_RE = re.compile(r"\b\d{13,19}\b")
_PHONE_RE = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)"              # country code: +33
    r"(?:\(?\d{1,4}\)?[-.\s]?)"            # area: 6 or (0)6
    r"(?:\d{2,4}[-.\s]?){2,4}",           # rest: 12 34 56 78
    re.VERBOSE,
)
_CVV_RE = re.compile(r"\b\d{3,4}\b")
_EXPIRY_RE = re.compile(r"\b(?:0[1-9]|1[0-2])\s*[/\-]\s*(?:\d{2}|\d{4})\b")

# Fields that typically contain sensitive values
_SENSITIVE_FIELDS = {
    "card_number", "cc_number", "cardNumber", "card-number",
    "cvv", "cvc", "security_code", "securityCode",
    "expiry", "exp_date", "expiryDate", "expiration",
    "email", "e-mail", "mail",
    "phone", "telephone", "tel", "mobile",
    "password", "passwd", "pwd",
    "address", "street", "adresse", "rue",
    "first_name", "last_name", "firstName", "lastName",
    "name", "nom", "prenom", "prénom",
    "zip", "postal", "code_postal", "zipcode", "postcode",
    "city", "ville",
    "ssn", "social_security",
}

# DOM tags to remove completely
_REMOVE_TAGS_RE = re.compile(
    r"<(script|style|noscript|link\b[^>]*rel=[\"']stylesheet[\"'])[^>]*>.*?</\1>",
    re.DOTALL | re.IGNORECASE,
)
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_DATA_ATTR_RE = re.compile(r'\s+data-[a-z0-9_-]+="[^"]*"', re.IGNORECASE)
_HIDDEN_RE = re.compile(
    r'<[^>]+(?:style="[^"]*display\s*:\s*none[^"]*"|hidden\b|aria-hidden="true")[^>]*>.*?</[^>]+>',
    re.DOTALL | re.IGNORECASE,
)
_WHITESPACE_RE = re.compile(r"\s{2,}")

# Interactive elements to always keep
_INTERACTIVE_TAGS = {"input", "button", "select", "textarea", "a", "form", "label", "option"}


# ---------------------------------------------------------------------------
# DOM compression
# ---------------------------------------------------------------------------

def compress_dom(html: str, max_length: int = 5000) -> str:
    """
    Compress a DOM HTML string for LLM consumption.
    Removes scripts, styles, hidden elements, comments, data-attributes.
    Keeps interactive elements and their parent structure.
    Typical reduction: 80%+.
    """
    if not html:
        return ""

    text = html
    # Remove script/style/noscript blocks
    text = _REMOVE_TAGS_RE.sub("", text)
    # Remove HTML comments
    text = _COMMENT_RE.sub("", text)
    # Remove data-* attributes
    text = _DATA_ATTR_RE.sub("", text)
    # Remove hidden elements
    text = _HIDDEN_RE.sub("", text)
    # Collapse whitespace
    text = _WHITESPACE_RE.sub(" ", text)
    text = text.strip()

    # Truncate if still too large
    if len(text) > max_length:
        text = text[:max_length] + "\n<!-- truncated -->"

    return text


# ---------------------------------------------------------------------------
# Sensitive value masking
# ---------------------------------------------------------------------------

def mask_sensitive_values(text: str) -> str:
    """Mask emails, card numbers, phone numbers, and other PII in text."""
    if not text:
        return ""
    # Emails
    text = _EMAIL_RE.sub("***@***.com", text)
    # Card numbers (16 digit with separators)
    text = _CARD_RE.sub("****-****-****-XXXX", text)
    # Card numbers (contiguous digits 13-19)
    text = _CARD_PARTIAL_RE.sub("***MASKED***", text)
    # Expiry dates
    text = _EXPIRY_RE.sub("**/**", text)
    # Phone numbers
    text = _PHONE_RE.sub("***-***-XXXX", text)
    return text


def _mask_dict_values(data: Any, depth: int = 0) -> Any:
    """Recursively mask sensitive values in a dict/list structure."""
    if depth > 10:
        return "..."
    if isinstance(data, dict):
        result = {}
        for k, v in data.items():
            k_lower = k.lower().replace("-", "_")
            if k_lower in _SENSITIVE_FIELDS or any(sf in k_lower for sf in ("password", "secret", "token", "key")):
                if isinstance(v, str) and v:
                    result[k] = "***"
                else:
                    result[k] = v
            else:
                result[k] = _mask_dict_values(v, depth + 1)
        return result
    elif isinstance(data, list):
        return [_mask_dict_values(item, depth + 1) for item in data[:50]]
    elif isinstance(data, str):
        return mask_sensitive_values(data)
    return data


# ---------------------------------------------------------------------------
# Context builders
# ---------------------------------------------------------------------------

def build_session_context(session_data: Any, max_events: int = 50) -> str:
    """
    Build a focused context from session recording data.
    Filters events, masks sensitive values, truncates if >max_events.
    """
    if not session_data:
        return "Aucune donnée de session fournie."

    if isinstance(session_data, str):
        try:
            session_data = json.loads(session_data)
        except json.JSONDecodeError:
            return session_data[:4000]

    if not isinstance(session_data, dict):
        return str(session_data)[:4000]

    context = {
        "site": session_data.get("site", session_data.get("start_url", "N/A")),
        "start_url": session_data.get("start_url", ""),
        "duration_s": session_data.get("duration", session_data.get("duration_s", "N/A")),
    }

    # Extract events
    events = session_data.get("events", session_data.get("actions", []))
    if not isinstance(events, list):
        events = []

    context["total_events"] = len(events)
    context["truncated"] = len(events) > max_events

    # Process events: keep type, selector, tag — NOT values
    processed = []
    for ev in events[:max_events]:
        if isinstance(ev, dict):
            entry = {
                "type": ev.get("type", ev.get("action", "unknown")),
                "selector": ev.get("selector", ev.get("css_selector", "")),
                "tag": ev.get("tag", ev.get("tagName", "")),
            }
            # Include URL for navigation events
            if entry["type"] in ("navigation", "goto", "navigate"):
                entry["url"] = ev.get("url", ev.get("value", ""))
            processed.append(entry)
        else:
            processed.append(str(ev)[:200])

    context["events"] = processed

    # Phase markers if available
    phases = session_data.get("phases", session_data.get("detected_phases", []))
    if phases:
        context["phases"] = phases

    return json.dumps(_mask_dict_values(context), ensure_ascii=False, indent=1)


def build_step_failure_context(
    step_name: str,
    phase: str,
    diagnostic: Any,
    candidates: Any,
    dom_snippet: str,
    config_excerpt: Any,
    config: Optional[Dict] = None,
) -> str:
    """
    Build context for a step failure diagnosis.
    Includes diagnostic, top 5 candidates, compressed DOM, and config excerpt.
    """
    context_parts = []

    context_parts.append(f"Step échoué: {step_name}")
    context_parts.append(f"Phase: {phase}")

    # Diagnostic
    if diagnostic:
        if isinstance(diagnostic, dict):
            context_parts.append(f"Diagnostic: {json.dumps(diagnostic, ensure_ascii=False, default=str)}")
        else:
            context_parts.append(f"Diagnostic: {str(diagnostic)[:1000]}")

    # Candidates (top 5)
    if candidates:
        if isinstance(candidates, list):
            top5 = candidates[:5]
            context_parts.append(f"Candidats trouvés ({len(candidates)} total, top 5):")
            for i, c in enumerate(top5, 1):
                if isinstance(c, dict):
                    context_parts.append(f"  {i}. selector={c.get('selector', '')} "
                                         f"tag={c.get('tag', '')} text={c.get('text', '')[:60]}")
                else:
                    context_parts.append(f"  {i}. {str(c)[:200]}")
        else:
            context_parts.append(f"Candidats: {str(candidates)[:500]}")

    # Compressed DOM
    if dom_snippet:
        compressed = compress_dom(dom_snippet, max_length=3000)
        if compressed:
            context_parts.append(f"DOM (compressé):\n{compressed}")

    # Config excerpt (only current phase)
    if config_excerpt:
        if isinstance(config_excerpt, dict):
            masked = _mask_dict_values(config_excerpt)
            context_parts.append(f"Config: {json.dumps(masked, ensure_ascii=False, default=str)[:1500]}")
        else:
            context_parts.append(f"Config: {str(config_excerpt)[:1500]}")

    # DOM similarity check
    if dom_snippet and config:
        _check_dom_similarity(dom_snippet, context_parts, config)

    return mask_sensitive_values("\n\n".join(context_parts))


def _check_dom_similarity(dom_snippet: str, context_parts: list, config: Dict):
    """Check DOM index for similar past solutions."""
    try:
        import importlib.util
        from pathlib import Path
        fb_path = Path(__file__).parent / "feedback.py"
        if not fb_path.exists():
            return
        spec = importlib.util.spec_from_file_location("addon_ai_assistant_fb", fb_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data_dir = Path(__file__).resolve().parent.parent.parent / "data"
        match = mod.DOMIndex.find_similar(dom_snippet, data_dir=data_dir)
        if match:
            context_parts.append(
                f"Solution précédente pour un DOM similaire (similarité {match.get('similarity', 0):.0%}):\n"
                f"  Sélecteur: {match.get('solution', {}).get('selector', 'N/A')}"
            )
    except Exception:
        pass


def build_chat_context(
    metrics: Optional[Dict] = None,
    recent_errors: Optional[List] = None,
    sites: Optional[List] = None,
) -> str:
    """
    Build context for the chat assistant.
    Includes metrics, recent errors, and configured sites.
    """
    parts = []

    if metrics:
        parts.append(f"Métriques: {metrics.get('success_count', 0)} succès, "
                      f"{metrics.get('failure_count', 0)} échecs")

    if recent_errors:
        parts.append("5 dernières erreurs:")
        for i, err in enumerate(recent_errors[:5], 1):
            if isinstance(err, dict):
                parts.append(f"  {i}. {err.get('type', 'erreur')}: {err.get('message', '')[:100]}")
            else:
                parts.append(f"  {i}. {str(err)[:100]}")

    if sites:
        site_names = [s.get("name", s) if isinstance(s, dict) else str(s) for s in sites[:10]]
        parts.append(f"Sites configurés: {', '.join(site_names)}")

    return "\n".join(parts)


def inject_feedback_examples(task: str, context: str, config: Dict) -> str:
    """Load relevant feedbacks and append as few-shot examples."""
    try:
        import importlib.util
        from pathlib import Path
        fb_path = Path(__file__).parent / "feedback.py"
        if not fb_path.exists():
            return context
        spec = importlib.util.spec_from_file_location("addon_ai_assistant_fb", fb_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        data_dir = Path(__file__).resolve().parent.parent.parent / "data"
        feedbacks = mod.get_relevant_feedbacks(
            task=task, domain="", step_type="", data_dir=data_dir, limit=3,
        )
        if feedbacks:
            context += "\n\nExemples de solutions acceptées:\n"
            for fb in feedbacks:
                context += f"- Contexte: {fb.get('context', '')[:100]} → Solution: {json.dumps(fb.get('suggestion', {}), ensure_ascii=False)[:150]}\n"
    except Exception:
        pass
    return context
