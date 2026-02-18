#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Healing Integration - Orchestrates self-healing config mutations."""

import logging
import threading
from dataclasses import dataclass
from typing import Any, Dict, Optional

from config.failure_analyzer import FailureAnalyzer, FailureType
from config.selector_healer import SelectorHealer, TimeoutAdjuster, PhaseReorderer

_logger = logging.getLogger("config.healing_integration")

MAX_MUTATIONS_PER_SESSION = 3
_session_mutations = 0
_mutations_lock = threading.Lock()


@dataclass
class HealingResult:
    """Result of a healing attempt."""

    success: bool
    action: str  # "heal_selector", "adjust_timeout", "reorder_phases", "no_action"
    old_value: Any = None
    new_value: Any = None
    field_name: str = ""
    message: str = ""


def apply_healing(
    page,
    config: dict,
    failure_context,
    version_manager=None,
) -> HealingResult:
    """
    Orchestrate self-healing after a checkout failure.

    1. Snapshot config before mutation (if version_manager provided)
    2. Classify the failure
    3. Apply appropriate healing strategy
    4. Validate the mutation
    5. Return result
    """
    global _session_mutations

    with _mutations_lock:
        if _session_mutations >= MAX_MUTATIONS_PER_SESSION:
            _logger.warning("Max mutations per session reached (%d)", MAX_MUTATIONS_PER_SESSION)
            return HealingResult(
                success=False,
                action="no_action",
                message=f"Max mutations per session reached ({MAX_MUTATIONS_PER_SESSION})",
            )

    analyzer = FailureAnalyzer()
    failure_type = analyzer.classify(failure_context)
    action = analyzer.suggest_healing_action(failure_type, _context_to_dict(failure_context))

    if action == "no_action":
        _logger.debug("No healing action suggested for %s", failure_type.value)
        return HealingResult(success=False, action="no_action", message="No applicable healing strategy")

    # Snapshot before mutation
    domains = config.get("domains", [])
    site_name = domains[0] if domains else config.get("site_name", config.get("domain", "unknown"))
    if version_manager is not None:
        try:
            version_manager.snapshot(site_name, config)
        except Exception as exc:
            _logger.warning("Snapshot failed before healing: %s", exc)

    if action == "heal_selector":
        return _heal_selector(page, config, failure_context)

    if action == "adjust_timeout":
        return _adjust_timeout(config, failure_context)

    if action == "reorder_phases":
        return _reorder_phases(config, failure_context)

    return HealingResult(success=False, action="no_action", message=f"Unknown action: {action}")


def _heal_selector(page, config: dict, failure_context) -> HealingResult:
    """Attempt to heal a broken selector via SelectorHealer."""
    global _session_mutations

    ctx = _context_to_dict(failure_context)
    broken_selector = ctx.get("selector", "")
    field_name = ctx.get("field_name", "")
    step = ctx.get("step", "")

    if not broken_selector:
        return HealingResult(success=False, action="heal_selector", message="No selector in failure context")

    new_selector = SelectorHealer().heal(page, broken_selector, field_name)
    if not new_selector:
        _logger.info("SelectorHealer could not find a replacement for '%s'", broken_selector)
        return HealingResult(
            success=False,
            action="heal_selector",
            old_value=broken_selector,
            field_name=field_name,
            message="No replacement selector found",
        )

    # Apply mutation
    selectors = config.get("selectors", {})
    if step and step in selectors:
        if isinstance(selectors[step], dict):
            selectors[step]["selector"] = new_selector
        else:
            selectors[step] = {"selector": new_selector, "interaction": "fill"}

    with _mutations_lock:
        _session_mutations += 1
    _logger.info("Healed selector '%s' -> '%s' (field=%s)", broken_selector, new_selector, field_name)

    return HealingResult(
        success=True,
        action="heal_selector",
        old_value=broken_selector,
        new_value=new_selector,
        field_name=field_name,
        message=f"Selector healed for step '{step}'",
    )


def _adjust_timeout(config: dict, failure_context) -> HealingResult:
    """Adjust timeout values via TimeoutAdjuster."""
    global _session_mutations

    ctx = _context_to_dict(failure_context)
    engine_settings = config.get("engine_settings", {})
    old_timeouts = engine_settings.get("timeouts", {})

    site_name = config.get("site_name", config.get("domains", ["unknown"])[0] if config.get("domains") else "unknown")
    phase = ctx.get("phase", "default")
    failure_count = ctx.get("failure_count", 1)
    current_timeout = old_timeouts.get(phase, old_timeouts.get("default", 30000))
    new_timeout_val = TimeoutAdjuster().adjust(site_name, phase, current_timeout, failure_count)
    new_timeouts = dict(old_timeouts)
    new_timeouts[phase] = new_timeout_val
    if new_timeouts == old_timeouts:
        return HealingResult(
            success=False,
            action="adjust_timeout",
            old_value=old_timeouts,
            message="No timeout adjustment needed",
        )

    config.setdefault("engine_settings", {})["timeouts"] = new_timeouts

    with _mutations_lock:
        _session_mutations += 1
    _logger.info("Adjusted timeouts: %s -> %s", old_timeouts, new_timeouts)

    return HealingResult(
        success=True,
        action="adjust_timeout",
        old_value=old_timeouts,
        new_value=new_timeouts,
        message="Timeouts adjusted after timeout failure",
    )


def _reorder_phases(config: dict, failure_context) -> HealingResult:
    """Reorder checkout phases via PhaseReorderer."""
    global _session_mutations

    ctx = _context_to_dict(failure_context)
    old_order = config.get("phases_order", [])

    failure_history = ctx.get("failure_history", [])
    new_order = PhaseReorderer().suggest_reorder(failure_history)
    if new_order == old_order:
        return HealingResult(
            success=False,
            action="reorder_phases",
            old_value=old_order,
            message="No phase reordering suggested",
        )

    config["phases_order"] = new_order

    with _mutations_lock:
        _session_mutations += 1
    _logger.info("Reordered phases: %s -> %s", old_order, new_order)

    return HealingResult(
        success=True,
        action="reorder_phases",
        old_value=old_order,
        new_value=new_order,
        message="Phases reordered after navigation error",
    )


def _context_to_dict(failure_context) -> dict:
    """Normalize failure context to a plain dict."""
    if isinstance(failure_context, dict):
        return failure_context
    return getattr(failure_context, "__dict__", {"error": str(failure_context)})


def reset_session_mutations() -> None:
    """Reset the per-session mutation counter."""
    global _session_mutations
    with _mutations_lock:
        _session_mutations = 0
