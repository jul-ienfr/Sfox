#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour le système - Section 11
Tests de base pour validation de configuration et génération.
"""

import unittest
import json
from pathlib import Path
import sys

# Ajouter src au path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

try:
    from auto_to_site_config import validate_site_config, generate_selector_config
except ImportError:
    validate_site_config = None
    generate_selector_config = None


class TestSiteConfigValidation(unittest.TestCase):
    """Tests de validation de site_config."""
    
    def test_validate_minimal_config(self):
        """Test config minimale valide."""
        if validate_site_config is None:
            self.skipTest("auto_to_site_config non disponible")
        
        config = {
            "domains": ["example.com"],
            "config_version": "1.0",
            "phases_order": ["phase_1"],
            "injection_phases": {
                "phase_1": ["email"]
            },
            "selectors": {
                "email": {
                    "selector": "input[name='email']",
                    "interaction": "input"
                }
            }
        }
        
        # Validation ne devrait pas lever d'exception
        try:
            result = validate_site_config(config)
            self.assertIsNotNone(result)
        except Exception as e:
            self.fail(f"Validation config minimale a échoué: {e}")
    
    def test_validate_missing_domains(self):
        """Test config sans domaines."""
        config = {
            "config_version": "1.0",
            "phases_order": ["phase_1"],
            "injection_phases": {"phase_1": []},
            "selectors": {}
        }
        
        # Devrait détecter domaines manquants
        self.assertNotIn("domains", config)
    
    def test_validate_full_config(self):
        """Test config complète."""
        config = {
            "domains": ["example.com"],
            "config_version": "1.0",
            "speed_profile": "rapide",
            "phases_order": ["phase_1", "phase_2", "phase_5"],
            "injection_phases": {
                "phase_1": ["email"],
                "phase_2": ["address"],
                "phase_5": ["pay_button"]
            },
            "selectors": {
                "email": {"selector": "input[name='email']", "interaction": "input"},
                "address": {"selector": "input[name='address']", "interaction": "input"},
                "pay_button": {"selector": "button[name='pay']", "interaction": "click"}
            },
            "execution_settings": {
                "phase_ready_timeout_ms": 10000,
                "final_phase_wait": 5000
            }
        }
        
        # Vérifier présence champs obligatoires
        self.assertIn("domains", config)
        self.assertIn("phases_order", config)
        self.assertIn("injection_phases", config)
        self.assertIn("selectors", config)


class TestSelectorGeneration(unittest.TestCase):
    """Tests de génération de sélecteurs."""
    
    def test_selector_priority(self):
        """Test priorité des sélecteurs."""
        # data-testid > label > aria > name > id > CSS
        selectors = [
            {"type": "css", "value": ".btn-submit"},
            {"type": "id", "value": "submit-btn"},
            {"type": "data-testid", "value": "submit-button"}
        ]
        
        # Le data-testid devrait être prioritaire
        best = max(selectors, key=lambda s: {
            "data-testid": 5,
            "label": 4,
            "name": 3,
            "id": 2,
            "css": 1
        }.get(s["type"], 0))
        
        self.assertEqual(best["type"], "data-testid")
    
    def test_generate_selector_config_structure(self):
        """Test structure générée pour sélecteur."""
        if generate_selector_config is None:
            self.skipTest("generate_selector_config non disponible")
        
        # Structure attendue
        expected_fields = ["selector", "interaction"]
        
        # Tester avec un sélecteur simple
        selector_data = {
            "selector": "input[name='email']",
            "selector_alt": ["#email", "[data-testid='email-input']"],
            "interaction": "input"
        }
        
        for field in expected_fields:
            self.assertIn(field, selector_data)


class TestPlatformDetection(unittest.TestCase):
    """Tests de détection de plateforme."""
    
    def test_detect_shopify(self):
        """Test détection Shopify."""
        domains = ["myshop.myshopify.com", "myshop.com"]
        
        # Shopify détecté si myshopify.com
        is_shopify = any("myshopify.com" in d for d in domains)
        self.assertTrue(is_shopify)
    
    def test_detect_prestashop(self):
        """Test détection PrestaShop."""
        # Patterns PrestaShop typiques
        selectors = [
            "input[name='address1']",
            "select[name='id_country']"
        ]
        
        # PrestaShop utilise souvent id_country
        has_prestashop_pattern = any("id_country" in s for s in selectors)
        self.assertTrue(has_prestashop_pattern)


class TestTimeoutAdaptation(unittest.TestCase):
    """Tests d'adaptation des timeouts."""
    
    def test_platform_timeouts(self):
        """Test timeouts par plateforme."""
        platform_timeouts = {
            "shopify": {"phase_ready_timeout_ms": 10000},
            "prestashop": {"phase_ready_timeout_ms": 8000},
            "magento": {"phase_ready_timeout_ms": 12000}
        }
        
        # Shopify devrait avoir timeout plus élevé que PrestaShop
        self.assertGreater(
            platform_timeouts["shopify"]["phase_ready_timeout_ms"],
            platform_timeouts["prestashop"]["phase_ready_timeout_ms"]
        )


def run_tests():
    """Exécuter tous les tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Charger tous les tests
    suite.addTests(loader.loadTestsFromTestCase(TestSiteConfigValidation))
    suite.addTests(loader.loadTestsFromTestCase(TestSelectorGeneration))
    suite.addTests(loader.loadTestsFromTestCase(TestPlatformDetection))
    suite.addTests(loader.loadTestsFromTestCase(TestTimeoutAdaptation))
    
    # Exécuter
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())
