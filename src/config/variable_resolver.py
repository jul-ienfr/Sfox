#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Variable Resolver - Resolves {{variable}} placeholders in site configs."""

import re
import logging
from typing import Any, Dict

_logger = logging.getLogger("config.variable_resolver")


class VariableResolver:
    """Resolves {{section.field}} placeholders in site configuration values."""

    def __init__(self, strict: bool = False):
        """Initialize resolver; if strict, raise on missing variables."""
        self.strict = strict

    def resolve(self, template_string: str, profile_data: dict) -> str:
        """Replace {{section.field}} patterns with values from profile_data."""

        def replacer(match: re.Match) -> str:
            key = match.group(1)
            section, field = key.split(".")
            value = profile_data.get(section, {}).get(field, None)
            if value is None:
                if self.strict:
                    raise ValueError(
                        f"Missing variable '{key}' in profile data"
                    )
                _logger.warning("Unresolved variable: {{%s}}", key)
                return match.group(0)
            return str(value)

        return re.sub(r"\{\{(\w+\.\w+)\}\}", replacer, template_string)

    def resolve_config(self, config_dict: dict, profile_data: dict) -> dict:
        """Walk a copy of config dict recursively, resolving all string values.

        Returns a new dict — the original config_dict is not modified.
        """
        import copy
        config_dict = copy.deepcopy(config_dict)
        for key, value in config_dict.items():
            if isinstance(value, str):
                config_dict[key] = self.resolve(value, profile_data)
            elif isinstance(value, dict):
                self.resolve_config(value, profile_data)
            elif isinstance(value, list):
                self._resolve_list(value, profile_data)
        return config_dict

    def _resolve_list(self, items: list, profile_data: dict) -> None:
        """Resolve variables inside list elements."""
        for i, item in enumerate(items):
            if isinstance(item, str):
                items[i] = self.resolve(item, profile_data)
            elif isinstance(item, dict):
                self.resolve_config(item, profile_data)
            elif isinstance(item, list):
                self._resolve_list(item, profile_data)
