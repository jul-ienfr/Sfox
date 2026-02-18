#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Template Engine - Initialize site configs from platform templates."""

import copy
import json
import logging
from pathlib import Path
from typing import Any, Optional

try:
    from playwright.sync_api import Page
except ImportError:
    Page = Any

_logger = logging.getLogger("config.template_engine")

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
TEMPLATES_FILE = DATA_DIR / "platform_templates.json"


def init_from_template(template_name: str, url: str, domain: str) -> Optional[dict]:
    """Initialize a site config from a named platform template."""
    try:
        with open(TEMPLATES_FILE, "r", encoding="utf-8") as f:
            templates = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        _logger.error("Failed to load templates from %s: %s", TEMPLATES_FILE, exc)
        return None

    template = templates.get(template_name)
    if template is None:
        _logger.warning("Template '%s' not found, falling back to 'generic'", template_name)
        template = templates.get("generic")
    if template is None:
        _logger.error("No template found for '%s' and no generic fallback available", template_name)
        return None

    config = copy.deepcopy(template)
    config["domains"] = [domain]
    config["_source_template"] = template_name
    config["_created_from_url"] = url
    return config


def detect_platform(page: "Page") -> Optional[str]:
    """Detect the e-commerce platform from page content."""
    try:
        result = page.evaluate("""() => {
            if (window.Shopify) return 'shopify';

            if (document.querySelector('#prestashop') ||
                document.querySelector('meta[name*="PrestaShop"]'))
                return 'prestashop';

            if (document.querySelector('body.woocommerce') ||
                document.querySelector('meta[name="generator"][content*="WooCommerce"]'))
                return 'woocommerce';

            if (document.querySelector('body.bigcommerce'))
                return 'bigcommerce';

            if (document.querySelector('body.Magento'))
                return 'magento';

            if (document.querySelector('meta[name="generator"][content*="Wix"]'))
                return 'wix';

            return null;
        }""")
        if result:
            _logger.info("Detected platform: %s", result)
        return result
    except Exception as exc:
        _logger.debug("Platform detection failed: %s", exc)
        return None


def list_templates() -> list:
    """Return available template names from platform_templates.json."""
    try:
        with open(TEMPLATES_FILE, "r", encoding="utf-8") as f:
            templates = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        _logger.error("Failed to load templates from %s: %s", TEMPLATES_FILE, exc)
        return []
    return [k for k in templates.keys() if not k.startswith("_")]
