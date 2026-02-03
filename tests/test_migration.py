#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests pour la migration et la validation des site_configs (auto_to_site_config).
À lancer depuis la racine du projet : python -m unittest discover -s tests -p test_*.py
"""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from auto_to_site_config import validate_site_config, migrate_site_config_to_defaults


def _minimal_valid_config():
    """Config minimale valide pour validate_site_config."""
    return {
        "domains": ["example.com"],
        "phases_order": ["phase_1", "phase_2"],
        "injection_phases": {"phase_1": ["step_a"], "phase_2": ["step_b"]},
        "selectors": {"step_a": {"selector": "#a"}, "step_b": {"selector": "#b"}},
        "execution_settings": {},
        "retry": {},
    }


class TestValidateSiteConfig(unittest.TestCase):
    def test_validate_minimal_valid_config(self):
        config = _minimal_valid_config()
        ok, score, messages = validate_site_config(config, strict=False)
        self.assertTrue(ok, messages)
        self.assertGreaterEqual(score, 70)
        self.assertLessEqual(score, 100)

    def test_validate_existing_config(self):
        """Charge une config existante et valide (non strict)."""
        path = ROOT / "site_configs" / "kofi.json"
        if not path.exists():
            self.skipTest("site_configs/kofi.json manquant")
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
        ok, score, messages = validate_site_config(config, strict=False)
        self.assertTrue(ok, messages)
        self.assertGreaterEqual(score, 70)

    def test_validate_missing_required_fails(self):
        config = _minimal_valid_config()
        del config["domains"]
        ok, score, messages = validate_site_config(config, strict=False)
        self.assertFalse(ok)
        self.assertLess(score, 100)
        self.assertTrue(any("domains" in m or "Manquant" in m for m in messages))

    def test_validate_empty_phases_order_reduces_score(self):
        config = _minimal_valid_config()
        config["phases_order"] = []
        ok, score, messages = validate_site_config(config, strict=False)
        self.assertTrue(any("phases_order" in m or "vide" in m for m in messages))
        self.assertLess(score, 100)


class TestMigrateSiteConfig(unittest.TestCase):
    def test_migrate_adds_missing_keys(self):
        config = {"domains": ["x.com"], "injection_phases": {}, "selectors": {}}
        defaults = {"execution_settings": {"pre_purchase_wait": {"enabled": False}}}
        out = migrate_site_config_to_defaults(dict(config), defaults)
        self.assertIn("settings", out)
        self.assertIn("checkout_methods", out)
        self.assertIn("shipping_methods", out)
        self.assertIn("payment_methods", out)
        self.assertIn("field_transforms", out)
        self.assertIn("execution_settings", out)
        self.assertIn("error_handlers", out["execution_settings"])
        self.assertIn("pre_purchase_wait", out["execution_settings"])

    def test_migrate_does_not_overwrite_existing(self):
        config = {
            "domains": ["x.com"],
            "injection_phases": {},
            "selectors": {},
            "settings": {"custom_key": "custom_value"},
        }
        defaults = {"execution_settings": {}}
        out = migrate_site_config_to_defaults(dict(config), defaults)
        self.assertEqual(out["settings"].get("custom_key"), "custom_value")


if __name__ == "__main__":
    unittest.main()
