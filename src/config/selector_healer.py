#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Selector Healer - Auto-repair broken selectors, adjust timeouts, reorder phases."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from playwright.sync_api import Page
except ImportError:
    Page = Any

_logger = logging.getLogger("config.selector_healer")

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class SelectorHealer:
    """Attempts to find alternative selectors when one breaks."""

    def __init__(self, max_attempts: int = 3):
        self._attempts = 0
        self.max_attempts = max_attempts

    def heal(self, page: Page, broken_selector: str, field_name: str, context: dict = None) -> Optional[str]:
        """Try to find a working alternative selector. Returns new selector or None."""
        self._attempts = 0
        strategies = [
            ("alt_attributes", lambda: self._try_alt_attributes(page, field_name)),
            ("parent_child", lambda: self._try_parent_child(page, broken_selector)),
            ("text_content", lambda: self._try_text_content(page, field_name)),
        ]

        for name, strategy in strategies:
            if self._attempts >= self.max_attempts:
                _logger.warning("Max heal attempts (%d) reached for '%s'", self.max_attempts, field_name)
                break

            self._attempts += 1
            _logger.info("Heal attempt %d/%d [%s] for field '%s' (broken: %s)",
                         self._attempts, self.max_attempts, name, field_name, broken_selector)

            try:
                result = strategy()
                if result:
                    _logger.info("Healed '%s': %s -> %s", field_name, broken_selector, result)
                    return result
            except Exception as exc:
                _logger.debug("Strategy '%s' failed for '%s': %s", name, field_name, exc)

        _logger.warning("Could not heal selector for field '%s' (%s)", field_name, broken_selector)
        return None

    def _try_alt_attributes(self, page: Page, field_name: str) -> Optional[str]:
        """Search by name, placeholder, aria-label attributes."""
        js_code = """
        (fieldName) => {
            const lower = fieldName.toLowerCase();
            const attrs = ['name', 'placeholder', 'aria-label', 'id', 'autocomplete'];
            for (const attr of attrs) {
                const el = document.querySelector(`[${attr}="${fieldName}"]`);
                if (el) return `[${attr}="${fieldName}"]`;
            }
            for (const attr of attrs) {
                const all = document.querySelectorAll(`[${attr}]`);
                for (const el of all) {
                    const val = el.getAttribute(attr);
                    if (val && val.toLowerCase().includes(lower)) {
                        return `[${attr}="${val}"]`;
                    }
                }
            }
            return null;
        }
        """
        result = page.evaluate(js_code, field_name)
        if result:
            _logger.debug("Alt-attribute match for '%s': %s", field_name, result)
        return result

    def _try_parent_child(self, page: Page, selector: str) -> Optional[str]:
        """Try variations: remove last part, add/remove child selectors."""
        js_code = """
        (selector) => {
            // Try removing the last combinator segment
            const parts = selector.split(/\\s+>\\s+|\\s+/);
            if (parts.length > 1) {
                const parent = parts.slice(0, -1).join(' ');
                const el = document.querySelector(parent);
                if (el) {
                    // Check if the parent has a single interactive child
                    const inputs = el.querySelectorAll('input, select, textarea, button');
                    if (inputs.length === 1) {
                        const child = inputs[0];
                        const tag = child.tagName.toLowerCase();
                        const id = child.id ? `#${child.id}` : '';
                        const name = child.getAttribute('name');
                        if (id) return `${parent} ${tag}${id}`;
                        if (name) return `${parent} ${tag}[name="${name}"]`;
                        return `${parent} ${tag}`;
                    }
                }
            }
            // Try appending common child selectors
            const suffixes = [' input', ' select', ' textarea', ' [contenteditable]'];
            for (const suffix of suffixes) {
                const el = document.querySelector(selector + suffix);
                if (el) return selector + suffix;
            }
            return null;
        }
        """
        result = page.evaluate(js_code, selector)
        if result:
            _logger.debug("Parent-child match for '%s': %s", selector, result)
        return result

    def _try_text_content(self, page: Page, field_name: str) -> Optional[str]:
        """Try text-matching with common label patterns."""
        js_code = """
        (fieldName) => {
            const lower = fieldName.toLowerCase();
            // Find labels containing the field name text
            const labels = document.querySelectorAll('label');
            for (const label of labels) {
                const text = (label.textContent || '').trim().toLowerCase();
                if (text.includes(lower)) {
                    const forId = label.getAttribute('for');
                    if (forId) {
                        const target = document.getElementById(forId);
                        if (target) return `#${forId}`;
                    }
                    // Check for nested input inside the label
                    const nested = label.querySelector('input, select, textarea');
                    if (nested) {
                        const name = nested.getAttribute('name');
                        if (name) return `[name="${name}"]`;
                        const id = nested.id;
                        if (id) return `#${id}`;
                    }
                }
            }
            // Try finding by placeholder text match
            const inputs = document.querySelectorAll('input[placeholder], textarea[placeholder]');
            for (const inp of inputs) {
                const ph = inp.getAttribute('placeholder').toLowerCase();
                if (ph.includes(lower)) {
                    return `[placeholder="${inp.getAttribute('placeholder')}"]`;
                }
            }
            return null;
        }
        """
        result = page.evaluate(js_code, field_name)
        if result:
            _logger.debug("Text-content match for '%s': %s", field_name, result)
        return result


class TimeoutAdjuster:
    """Adjusts timeouts based on failure patterns."""

    TIMEOUT_DIR = DATA_DIR / "timeout_adjustments"
    MAX_TIMEOUT = 60000

    def adjust(self, site_name: str, phase: str, current_timeout: int, failure_count: int) -> int:
        """If 3+ timeouts on same site/phase, increase by 1.5x (max 60000ms)."""
        adjustments = self._load(site_name)

        key = phase
        entry = adjustments.get(key, {"failures": 0, "timeout": current_timeout})
        entry["failures"] = failure_count

        if failure_count >= 3:
            new_timeout = min(int(current_timeout * 1.5), self.MAX_TIMEOUT)
            entry["timeout"] = new_timeout
            _logger.info("Timeout adjusted for %s/%s: %d -> %d ms (%d failures)",
                         site_name, phase, current_timeout, new_timeout, failure_count)
        else:
            new_timeout = current_timeout
            entry["timeout"] = current_timeout

        adjustments[key] = entry
        self._save(site_name, adjustments)
        return new_timeout

    def _load(self, site_name: str) -> dict:
        """Load persisted adjustments for a site."""
        path = self.TIMEOUT_DIR / f"{site_name}.json"
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as exc:
                _logger.warning("Failed to load timeout data for '%s': %s", site_name, exc)
        return {}

    def _save(self, site_name: str, data: dict) -> None:
        """Persist adjustments for a site."""
        self.TIMEOUT_DIR.mkdir(parents=True, exist_ok=True)
        path = self.TIMEOUT_DIR / f"{site_name}.json"
        try:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            _logger.error("Failed to save timeout data for '%s': %s", site_name, exc)


class PhaseReorderer:
    """Detects and handles missing checkout phases."""

    def detect_missing_phase(self, page: Page, config: dict, expected_phases: list) -> list:
        """Return list of phases that should be skipped (no elements visible)."""
        missing = []

        selectors_map = config.get("selectors", {})

        for phase in expected_phases:
            phase_selectors = selectors_map.get(phase, {})
            if not phase_selectors:
                _logger.debug("No selectors defined for phase '%s', marking as missing", phase)
                missing.append(phase)
                continue

            # Collect all selector strings for this phase
            all_selectors = []
            for value in phase_selectors.values():
                if isinstance(value, str):
                    all_selectors.append(value)
                elif isinstance(value, dict) and "selector" in value:
                    all_selectors.append(value["selector"])

            if not all_selectors:
                missing.append(phase)
                continue

            # Check if any selector from this phase exists in the DOM
            js_code = """
            (selectors) => {
                for (const sel of selectors) {
                    try {
                        const el = document.querySelector(sel);
                        if (el) return true;
                    } catch(e) {}
                }
                return false;
            }
            """
            try:
                found = page.evaluate(js_code, all_selectors)
                if not found:
                    _logger.info("Phase '%s' has no visible elements, marking as missing", phase)
                    missing.append(phase)
            except Exception as exc:
                _logger.debug("Error checking phase '%s': %s", phase, exc)
                missing.append(phase)

        return missing

    def suggest_reorder(self, failure_history: list) -> Optional[list]:
        """Suggest new phase order if redirect patterns detected. Returns new phases_order or None."""
        if not failure_history or len(failure_history) < 2:
            return None

        # Analyze failure patterns: look for phases that consistently fail
        # then succeed after a different phase completes
        phase_failures: Dict[str, int] = {}
        phase_after_success: Dict[str, List[str]] = {}

        for entry in failure_history:
            phase = entry.get("phase", "")
            status = entry.get("status", "")
            next_phase = entry.get("next_phase", "")

            if status == "failed" and phase:
                phase_failures[phase] = phase_failures.get(phase, 0) + 1
            elif status == "success" and next_phase:
                phase_after_success.setdefault(phase, []).append(next_phase)

        # Detect redirect pattern: phase A fails, but succeeds if phase B runs first
        reorder_candidates = []
        for phase, count in phase_failures.items():
            if count >= 2:
                # Check if another phase consistently follows success
                for src_phase, targets in phase_after_success.items():
                    if phase in targets and len([t for t in targets if t == phase]) >= 2:
                        reorder_candidates.append((src_phase, phase))

        if not reorder_candidates:
            return None

        # Build suggested order from detected patterns
        all_phases = []
        seen = set()
        for entry in failure_history:
            p = entry.get("phase", "")
            if p and p not in seen:
                all_phases.append(p)
                seen.add(p)

        # Apply reordering: move prerequisite phases before dependent ones
        for prerequisite, dependent in reorder_candidates:
            if prerequisite in all_phases and dependent in all_phases:
                idx_pre = all_phases.index(prerequisite)
                idx_dep = all_phases.index(dependent)
                if idx_pre > idx_dep:
                    all_phases.remove(prerequisite)
                    all_phases.insert(idx_dep, prerequisite)
                    _logger.info("Suggesting reorder: move '%s' before '%s'", prerequisite, dependent)

        _logger.info("Suggested phase order: %s", all_phases)
        return all_phases
