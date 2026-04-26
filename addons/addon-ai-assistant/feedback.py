#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Feedback Loop + DOM Index — Apprentissage à partir des suggestions acceptées.

- ``record_feedback()``: sauvegarde un couple (problème, solution, accepté)
- ``get_relevant_feedbacks()``: récupère les feedbacks similaires pour few-shot
- ``DOMIndex``: index de similarité DOM (Jaccard sur sélecteurs interactifs)
"""

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

_FEEDBACK_FILE = "ai_feedback.json"
_DOM_INDEX_FILE = "ai_dom_index.json"

# Interactive selector extraction
_INTERACTIVE_RE = re.compile(
    r"<(input|button|select|textarea|a|form)\b[^>]*>",
    re.IGNORECASE,
)
_SELECTOR_ATTR_RE = re.compile(
    r'(?:id|name|class|type|role|aria-label|placeholder|data-testid)="([^"]*)"',
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Feedback store
# ---------------------------------------------------------------------------

def _load_feedbacks(data_dir: Path) -> List[Dict]:
    path = data_dir / _FEEDBACK_FILE
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def _save_feedbacks(data_dir: Path, feedbacks: List[Dict]) -> None:
    path = data_dir / _FEEDBACK_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(feedbacks, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def record_feedback(
    task: str,
    problem_context: Any,
    suggestion: Any,
    accepted: bool,
    data_dir: Path,
    domain: str = "",
    step_type: str = "",
    provider: str = "",
) -> None:
    """
    Record user feedback on an AI suggestion.

    Args:
        task: Task type (e.g. "suggest_fix")
        problem_context: Context hash or summary
        suggestion: The suggestion that was evaluated
        accepted: Whether the user accepted it
        data_dir: Path to data directory
        domain: Domain/site name
        step_type: Type of step (e.g. "payment", "address")
        provider: Provider that generated the suggestion
    """
    feedbacks = _load_feedbacks(data_dir)
    entry = {
        "timestamp": time.time(),
        "task": task,
        "context": str(problem_context)[:500] if problem_context else "",
        "suggestion": suggestion if isinstance(suggestion, dict) else str(suggestion)[:500],
        "accepted": accepted,
        "domain": domain,
        "step_type": step_type,
        "provider": provider,
    }
    feedbacks.append(entry)
    # Keep last 200
    if len(feedbacks) > 200:
        feedbacks = feedbacks[-200:]
    _save_feedbacks(data_dir, feedbacks)


def get_relevant_feedbacks(
    task: str,
    domain: str = "",
    step_type: str = "",
    data_dir: Path = None,
    limit: int = 5,
) -> List[Dict]:
    """
    Get relevant feedbacks for few-shot injection.
    Filters by task, domain (partial match), or step_type.
    Returns accepted feedbacks sorted by recency.
    """
    if data_dir is None:
        return []
    feedbacks = _load_feedbacks(data_dir)

    # Filter: accepted only, matching task
    relevant = []
    for fb in feedbacks:
        if not fb.get("accepted", False):
            continue
        if fb.get("task", "") != task:
            continue
        # Score: prefer same domain or step_type
        score = 0
        if domain and domain.lower() in fb.get("domain", "").lower():
            score += 2
        if step_type and step_type.lower() == fb.get("step_type", "").lower():
            score += 1
        fb["_relevance"] = score
        relevant.append(fb)

    # Sort by relevance then recency
    relevant.sort(key=lambda x: (x.get("_relevance", 0), x.get("timestamp", 0)), reverse=True)

    # Clean up internal fields
    result = []
    for fb in relevant[:limit]:
        entry = {k: v for k, v in fb.items() if not k.startswith("_")}
        result.append(entry)
    return result


# ---------------------------------------------------------------------------
# DOM Index — Jaccard similarity on interactive selectors
# ---------------------------------------------------------------------------

class DOMIndex:
    """Index of DOM snapshots for similarity matching."""

    @staticmethod
    def _extract_selectors(html: str) -> Set[str]:
        """Extract a set of selector identifiers from interactive elements."""
        selectors = set()
        for match in _INTERACTIVE_RE.finditer(html):
            tag_html = match.group(0)
            for attr_match in _SELECTOR_ATTR_RE.finditer(tag_html):
                val = attr_match.group(1).strip()
                if val:
                    selectors.add(val.lower())
        return selectors

    @staticmethod
    def _jaccard(set_a: Set[str], set_b: Set[str]) -> float:
        """Jaccard similarity between two sets."""
        if not set_a and not set_b:
            return 0.0
        intersection = len(set_a & set_b)
        union = len(set_a | set_b)
        return intersection / union if union > 0 else 0.0

    @staticmethod
    def _load_index(data_dir: Path) -> List[Dict]:
        path = data_dir / _DOM_INDEX_FILE
        if not path.exists():
            return []
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    @staticmethod
    def _save_index(data_dir: Path, index: List[Dict]) -> None:
        path = data_dir / _DOM_INDEX_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(index, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    @classmethod
    def index_snapshot(
        cls,
        dom_html: str,
        solution: Dict,
        domain: str = "",
        data_dir: Path = None,
    ) -> None:
        """
        Index a DOM snapshot with its solution for future similarity matching.

        Args:
            dom_html: The DOM HTML string
            solution: The accepted solution dict (selector, etc.)
            domain: Domain name
            data_dir: Path to data directory
        """
        if data_dir is None:
            return
        selectors = cls._extract_selectors(dom_html)
        if not selectors:
            return

        dom_hash = hashlib.sha256(dom_html.encode("utf-8", errors="replace")).hexdigest()[:16]
        index = cls._load_index(data_dir)

        # Check if already indexed (by hash)
        for entry in index:
            if entry.get("dom_hash") == dom_hash:
                return

        index.append({
            "dom_hash": dom_hash,
            "selectors": sorted(selectors),
            "solution": solution,
            "domain": domain,
            "timestamp": time.time(),
        })

        # Keep last 100
        if len(index) > 100:
            index = index[-100:]

        cls._save_index(data_dir, index)

    @classmethod
    def find_similar(
        cls,
        dom_html: str,
        threshold: float = 0.7,
        data_dir: Path = None,
    ) -> Optional[Dict]:
        """
        Find a similar DOM in the index.

        Returns the best match with similarity > threshold, or None.
        Result includes: {dom_hash, solution, similarity, domain}
        """
        if data_dir is None:
            return None
        selectors = cls._extract_selectors(dom_html)
        if not selectors:
            return None

        index = cls._load_index(data_dir)
        best_match = None
        best_sim = 0.0

        for entry in index:
            entry_selectors = set(entry.get("selectors", []))
            sim = cls._jaccard(selectors, entry_selectors)
            if sim > best_sim and sim >= threshold:
                best_sim = sim
                best_match = {
                    "dom_hash": entry.get("dom_hash", ""),
                    "solution": entry.get("solution", {}),
                    "similarity": sim,
                    "domain": entry.get("domain", ""),
                }

        return best_match
