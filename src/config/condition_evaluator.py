#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Condition Evaluator - Evaluates 'when' conditions in site configs."""

import logging
from typing import Any, Dict, Optional

try:
    from playwright.sync_api import Page
except ImportError:
    Page = Any

_logger = logging.getLogger("config.condition_evaluator")


class ConditionEvaluator:
    """Evaluates conditional rules from site configuration dicts."""

    def evaluate(self, condition_dict: Optional[Dict[str, Any]], page: Page, profile_data: Dict[str, Any]) -> bool:
        """Evaluate a condition dict; returns True if all conditions pass."""
        if not condition_dict:
            return True

        for key, value in condition_dict.items():
            if key == "url_contains":
                if value not in page.url:
                    return False

            elif key == "element_exists":
                try:
                    exists = page.evaluate("(sel) => !!document.querySelector(sel)", value)
                    if not exists:
                        return False
                except Exception:
                    _logger.debug("element_exists check failed for selector %s", value)
                    return False

            elif key == "country":
                profile_country = profile_data.get("identity", {}).get("country", "").upper()
                if profile_country != value.upper():
                    return False

            elif key == "not":
                if self.evaluate(value, page, profile_data):
                    return False

            else:
                _logger.warning("Unknown condition key: %s", key)
                return False

        return True
