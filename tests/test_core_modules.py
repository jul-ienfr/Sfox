#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour les modules core du projet.
À lancer depuis la racine du projet : python -m unittest discover -s tests -p test_*.py
"""

import json
import sys
import unittest
import tempfile
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestCoreModule(unittest.TestCase):
    """Tests pour core.py."""
    
    @classmethod
    def setUpClass(cls):
        try:
            from core import (
                list_profiles_for_display,
                load_country_codes,
                get_country_map_raw,
                get_timezone_for_profile,
            )
            cls.core_available = True
            cls.list_profiles_for_display = staticmethod(list_profiles_for_display)
            cls.load_country_codes = staticmethod(load_country_codes)
            cls.get_country_map_raw = staticmethod(get_country_map_raw)
            cls.get_timezone_for_profile = staticmethod(get_timezone_for_profile)
        except ImportError:
            cls.core_available = False
    
    def test_list_profiles_for_display_returns_list(self):
        if not self.core_available:
            self.skipTest("core.py non disponible")
        result = self.list_profiles_for_display()
        self.assertIsInstance(result, list)
    
    def test_load_country_codes_returns_dict(self):
        if not self.core_available:
            self.skipTest("core.py non disponible")
        result = self.load_country_codes()
        self.assertIsInstance(result, dict)
        # Vérifier quelques codes pays typiques
        if result:
            self.assertIn("FR", result)
    
    def test_get_country_map_raw_returns_dict(self):
        if not self.core_available:
            self.skipTest("core.py non disponible")
        result = self.get_country_map_raw()
        self.assertIsInstance(result, dict)
    
    def test_get_timezone_for_profile_fr(self):
        if not self.core_available:
            self.skipTest("core.py non disponible")
        ident = {"country": "FR"}
        tz = self.get_timezone_for_profile(ident)
        self.assertIsInstance(tz, str)
        self.assertIn("Europe", tz)


class TestFingerprintModule(unittest.TestCase):
    """Tests pour fingerprint.py."""
    
    @classmethod
    def setUpClass(cls):
        try:
            from fingerprint import (
                generate_random_fingerprint,
                get_webgl_windows,
                get_webgl_macos,
                get_webgl_linux,
                get_webgl_mobile,
                get_fingerprint_for_browser,
            )
            cls.fingerprint_available = True
            cls.generate_random_fingerprint = staticmethod(generate_random_fingerprint)
            cls.get_webgl_windows = staticmethod(get_webgl_windows)
            cls.get_webgl_macos = staticmethod(get_webgl_macos)
            cls.get_webgl_linux = staticmethod(get_webgl_linux)
            cls.get_webgl_mobile = staticmethod(get_webgl_mobile)
            cls.get_fingerprint_for_browser = staticmethod(get_fingerprint_for_browser)
        except ImportError:
            cls.fingerprint_available = False
    
    def test_generate_random_fingerprint_returns_dict(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.generate_random_fingerprint()
        self.assertIsInstance(result, dict)
        # Vérifier les clés essentielles
        self.assertIn("userAgent", result)
        self.assertIn("platform", result)
    
    def test_generate_random_fingerprint_with_mobile(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.generate_random_fingerprint(mobile=True)
        self.assertIsInstance(result, dict)
        # Mobile doit avoir maxTouchPoints > 0
        self.assertGreater(result.get("maxTouchPoints", 0), 0)
    
    def test_get_webgl_windows_returns_list(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.get_webgl_windows()
        self.assertIsInstance(result, list)
    
    def test_get_webgl_macos_returns_list(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.get_webgl_macos()
        self.assertIsInstance(result, list)
    
    def test_get_webgl_linux_returns_list(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.get_webgl_linux()
        self.assertIsInstance(result, list)
    
    def test_get_webgl_mobile_returns_list(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.get_webgl_mobile()
        self.assertIsInstance(result, list)
    
    def test_get_fingerprint_for_browser_camoufox(self):
        if not self.fingerprint_available:
            self.skipTest("fingerprint.py non disponible")
        result = self.get_fingerprint_for_browser("camoufox")
        self.assertIsInstance(result, dict)
        self.assertIn("userAgent", result)


class TestConfigLoaderModule(unittest.TestCase):
    """Tests pour config_loader.py et fonctions liées (AppConfig, load_site_config)."""

    @classmethod
    def setUpClass(cls):
        cls.config_loader_available = False
        cls.checkout_runner_available = False
        try:
            from config_loader import get_settings
            cls.config_loader_available = True
            cls.get_settings = staticmethod(get_settings)
        except ImportError:
            pass
        try:
            from checkout_runner import load_site_config, AppConfig
            cls.checkout_runner_available = True
            cls.load_site_config = staticmethod(load_site_config)
            cls.AppConfig = AppConfig
        except ImportError:
            pass

    def test_get_settings_returns_dict(self):
        if not self.config_loader_available:
            self.skipTest("config_loader.py non disponible")
        result = self.get_settings()
        self.assertIsInstance(result, dict)

    def test_load_site_config_existing(self):
        if not self.checkout_runner_available:
            self.skipTest("checkout_runner.py non disponible")
        # Tester avec une URL connue (kofi.fr si config existe)
        result = self.load_site_config("https://www.kofi.fr/some-product")
        # Peut retourner None si config non trouvée, ou dict si trouvée
        self.assertTrue(result is None or isinstance(result, dict))

    def test_load_site_config_unknown_returns_fallback(self):
        if not self.checkout_runner_available:
            self.skipTest("checkout_runner.py non disponible")
        result = self.load_site_config("https://unknown-site-xyz123.com/product")
        # Retourne None ou un fallback universel auto-généré
        if result is not None:
            self.assertIsInstance(result, dict)
            self.assertTrue(result.get("_auto_generated", False))

    def test_appconfig_get_timeout(self):
        if not self.checkout_runner_available:
            self.skipTest("checkout_runner.py non disponible")
        # AppConfig.get_timeout doit retourner une valeur numérique
        timeout = self.AppConfig.get_timeout("domcontentloaded_timeout_ms", 5000)
        self.assertIsInstance(timeout, (int, float))
        self.assertGreater(timeout, 0)


class TestAddonsLoaderModule(unittest.TestCase):
    """Tests pour addons_loader.py."""
    
    @classmethod
    def setUpClass(cls):
        try:
            from addons_loader import (
                load_addons,
                get_i18n_message,
                emit_hook,
                addons_loader,
                hooks_manager,
            )
            cls.addons_loader_available = True
            cls.load_addons = staticmethod(load_addons)
            cls.get_i18n_message = staticmethod(get_i18n_message)
            cls.emit_hook = staticmethod(emit_hook)
            cls.addons_loader_instance = addons_loader
            cls.hooks_manager = hooks_manager
        except ImportError:
            cls.addons_loader_available = False
    
    def test_load_addons_returns_dict(self):
        if not self.addons_loader_available:
            self.skipTest("addons_loader.py non disponible")
        result = self.load_addons()
        self.assertIsInstance(result, dict)
    
    def test_get_i18n_message_with_default(self):
        if not self.addons_loader_available:
            self.skipTest("addons_loader.py non disponible")
        # Avec une clé inconnue, doit retourner le default
        result = self.get_i18n_message("unknown_key_xyz", "default_value")
        self.assertEqual(result, "default_value")
    
    def test_get_i18n_message_known_key(self):
        if not self.addons_loader_available:
            self.skipTest("addons_loader.py non disponible")
        # Charger les addons d'abord
        self.load_addons()
        result = self.get_i18n_message("menu_title", "fallback")
        self.assertIsInstance(result, str)
    
    def test_emit_hook_returns_list(self):
        if not self.addons_loader_available:
            self.skipTest("addons_loader.py non disponible")
        result = self.emit_hook("unknown_hook")
        self.assertIsInstance(result, list)
    
    def test_hooks_manager_register_and_trigger(self):
        if not self.addons_loader_available:
            self.skipTest("addons_loader.py non disponible")
        
        # Enregistrer un hook de test
        test_results = []
        def test_handler(**kwargs):
            test_results.append(kwargs.get("value", 0))
            return "test_ok"
        
        self.hooks_manager.register("test_hook", test_handler)
        results = self.hooks_manager.trigger("test_hook", value=42)
        
        self.assertIn("test_ok", results)
        self.assertIn(42, test_results)


class TestHelperFunctions(unittest.TestCase):
    """Tests pour les fonctions helpers dans checkout_runner.py."""
    
    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import (
                _build_base_camoufox_config,
                _add_webgl_to_config,
                _build_camoufox_kwargs,
            )
            cls.helpers_available = True
            cls._build_base_camoufox_config = staticmethod(_build_base_camoufox_config)
            cls._add_webgl_to_config = staticmethod(_add_webgl_to_config)
            cls._build_camoufox_kwargs = staticmethod(_build_camoufox_kwargs)
        except ImportError:
            cls.helpers_available = False
    
    def test_build_base_camoufox_config_returns_dict(self):
        if not self.helpers_available:
            self.skipTest("checkout_runner.py helpers non disponibles")
        
        fingerprint = {
            "userAgent": "Mozilla/5.0",
            "platform": "Win32",
            "hardwareConcurrency": 8,
            "maxTouchPoints": 0,
            "devicePixelRatio": 1.0,
            "screen": {"width": 1920, "height": 1080},
            "window": {"outerWidth": 1920, "outerHeight": 1080},
        }
        ident = {"locale": "fr-FR", "country": "FR"}
        
        result = self._build_base_camoufox_config(fingerprint, ident, "FR")
        
        self.assertIsInstance(result, dict)
        self.assertIn("navigator.userAgent", result)
        self.assertIn("navigator.platform", result)
        self.assertIn("screen.width", result)
    
    def test_add_webgl_to_config(self):
        if not self.helpers_available:
            self.skipTest("checkout_runner.py helpers non disponibles")
        
        config = {}
        fingerprint = {
            "webGl:vendor": "Test Vendor",
            "webGl:renderer": "Test Renderer",
        }
        
        self._add_webgl_to_config(config, fingerprint)
        
        self.assertEqual(config.get("webGl:vendor"), "Test Vendor")
        self.assertEqual(config.get("webGl:renderer"), "Test Renderer")
    
    def test_add_webgl_to_config_empty_fingerprint(self):
        if not self.helpers_available:
            self.skipTest("checkout_runner.py helpers non disponibles")
        
        config = {}
        fingerprint = {}
        
        self._add_webgl_to_config(config, fingerprint)
        
        # Ne devrait rien ajouter si pas de webgl dans fingerprint
        self.assertNotIn("webGl:vendor", config)
        self.assertNotIn("webGl:renderer", config)


class TestScriptsCommon(unittest.TestCase):
    """Tests pour scripts/common.py."""
    
    @classmethod
    def setUpClass(cls):
        scripts_path = ROOT / "scripts"
        if str(scripts_path) not in sys.path:
            sys.path.insert(0, str(scripts_path))
        
        try:
            from common import (
                _msg,
                get_i18n_message,
                ensure_src_in_path,
                load_addons_once,
            )
            cls.common_available = True
            cls._msg = staticmethod(_msg)
            cls.get_i18n_message = staticmethod(get_i18n_message)
            cls.ensure_src_in_path = staticmethod(ensure_src_in_path)
            cls.load_addons_once = staticmethod(load_addons_once)
        except ImportError:
            cls.common_available = False
    
    def test_msg_returns_string(self):
        if not self.common_available:
            self.skipTest("scripts/common.py non disponible")
        result = self._msg("unknown_key", "default")
        self.assertIsInstance(result, str)
    
    def test_ensure_src_in_path(self):
        if not self.common_available:
            self.skipTest("scripts/common.py non disponible")
        self.ensure_src_in_path()
        src_path = str(ROOT / "src")
        self.assertIn(src_path, sys.path)
    
    def test_load_addons_once_idempotent(self):
        if not self.common_available:
            self.skipTest("scripts/common.py non disponible")
        # Appeler deux fois ne devrait pas lever d'erreur
        self.load_addons_once()
        self.load_addons_once()


def run_tests():
    """Exécuter tous les tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    suite.addTests(loader.loadTestsFromTestCase(TestCoreModule))
    suite.addTests(loader.loadTestsFromTestCase(TestFingerprintModule))
    suite.addTests(loader.loadTestsFromTestCase(TestConfigLoaderModule))
    suite.addTests(loader.loadTestsFromTestCase(TestAddonsLoaderModule))
    suite.addTests(loader.loadTestsFromTestCase(TestHelperFunctions))
    suite.addTests(loader.loadTestsFromTestCase(TestScriptsCommon))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(run_tests())
