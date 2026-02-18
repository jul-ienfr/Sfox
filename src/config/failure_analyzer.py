"""Failure analysis and pattern detection for checkout errors."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List

from core.exceptions import (
    CheckoutError,
    CheckoutTimeoutError,
    DropdownError,
    ElementNotVisible,
    IframeNotFoundError,
    SelectorNotFound,
)

_logger = logging.getLogger("config.failure_analyzer")

_DATA_DIR = Path(__file__).resolve().parents[2] / "data"

_MAX_ENTRIES_PER_FILE = 500

_NAVIGATION_KEYWORDS = (
    "navigation",
    "navigate",
    "redirect",
    "url changed",
    "page load",
    "net::err",
)


class FailureType(Enum):
    """Checkout failure classification."""

    selector_not_found = "selector_not_found"
    timeout = "timeout"
    wrong_element = "wrong_element"
    navigation_error = "navigation_error"
    iframe_failure = "iframe_failure"
    dropdown_failure = "dropdown_failure"
    unknown = "unknown"


class FailureAnalyzer:
    """Classifies checkout errors and detects recurring failure patterns."""

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------

    @staticmethod
    def classify(error_context: Any) -> FailureType:
        """Return a FailureType for the given error context."""
        err = getattr(error_context, "error", error_context)

        if isinstance(err, SelectorNotFound):
            return FailureType.selector_not_found
        if isinstance(err, CheckoutTimeoutError):
            return FailureType.timeout
        if isinstance(err, IframeNotFoundError):
            return FailureType.iframe_failure
        if isinstance(err, DropdownError):
            return FailureType.dropdown_failure
        if isinstance(err, ElementNotVisible):
            return FailureType.wrong_element

        # Fallback: string-match on the error message
        msg = str(err).lower()
        if any(kw in msg for kw in _NAVIGATION_KEYWORDS):
            return FailureType.navigation_error

        return FailureType.unknown

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    @staticmethod
    def _history_path(site_name: str) -> Path:
        """Return the JSON history file path for a site."""
        return _DATA_DIR / "failure_history" / f"{site_name}.json"

    @classmethod
    def _read_history(cls, site_name: str) -> List[Dict[str, Any]]:
        """Load existing failure history for a site."""
        path = cls._history_path(site_name)
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except (json.JSONDecodeError, OSError) as exc:
            _logger.warning("Cannot read failure history for %s: %s", site_name, exc)
        return []

    @classmethod
    def _write_history(
        cls, site_name: str, entries: List[Dict[str, Any]]
    ) -> None:
        """Persist failure history, capped at _MAX_ENTRIES_PER_FILE."""
        path = cls._history_path(site_name)
        path.parent.mkdir(parents=True, exist_ok=True)
        capped = entries[-_MAX_ENTRIES_PER_FILE:]
        path.write_text(
            json.dumps(capped, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    @classmethod
    def log_failure(
        cls,
        site_name: str,
        failure_type: FailureType,
        context_data: dict,
    ) -> None:
        """Append a failure entry to the site's history file."""
        entries = cls._read_history(site_name)
        entry: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": failure_type.value,
            "data": context_data,
        }
        entries.append(entry)
        cls._write_history(site_name, entries)
        _logger.debug(
            "Logged %s failure for %s", failure_type.value, site_name
        )

    # ------------------------------------------------------------------
    # Pattern detection
    # ------------------------------------------------------------------

    @classmethod
    def get_patterns(cls, site_name: str) -> Dict[str, Dict[str, Any]]:
        """Return failure patterns grouped by type for a site."""
        entries = cls._read_history(site_name)
        patterns: Dict[str, Dict[str, Any]] = {}

        for entry in entries:
            ftype = entry.get("type", FailureType.unknown.value)
            if ftype not in patterns:
                patterns[ftype] = {
                    "count": 0,
                    "last_seen": None,
                    "selectors": [],
                }
            bucket = patterns[ftype]
            bucket["count"] += 1
            bucket["last_seen"] = entry.get("timestamp", bucket["last_seen"])

            selector = (entry.get("data") or {}).get("selector")
            if selector and selector not in bucket["selectors"]:
                bucket["selectors"].append(selector)

        return patterns

    # ------------------------------------------------------------------
    # Healing suggestions
    # ------------------------------------------------------------------

    @staticmethod
    def suggest_healing_action(
        failure_type: FailureType,
        context: dict,  # noqa: ARG004 – reserved for future heuristics
    ) -> str:
        """Suggest a self-healing action based on the failure type."""
        if failure_type in (
            FailureType.selector_not_found,
            FailureType.wrong_element,
        ):
            return "heal_selector"
        if failure_type is FailureType.timeout:
            return "adjust_timeout"
        if failure_type is FailureType.navigation_error:
            return "reorder_phases"
        return "no_action"
