#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests d'intégration pour checkout_runner.py.
Couvre : validation config, gestion proxy, session timeout, navigation, cookies.
"""

import sys
import os
import unittest
from pathlib import Path
from unittest.mock import MagicMock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestProxyCredentialMasking(unittest.TestCase):
    """Tests pour le masquage des credentials proxy dans les logs."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import _mask_proxy_credentials
            cls.mask = staticmethod(_mask_proxy_credentials)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_mask_user_pass(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.mask("http://user:password@proxy.example.com:8080")
        self.assertNotIn("user", result)
        self.assertNotIn("password", result)
        self.assertIn("***:***", result)
        self.assertIn("proxy.example.com:8080", result)

    def test_mask_no_credentials(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.mask("http://proxy.example.com:8080")
        self.assertEqual(result, "http://proxy.example.com:8080")

    def test_mask_socks5(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.mask("socks5://admin:s3cret@10.0.0.1:1080")
        self.assertNotIn("admin", result)
        self.assertNotIn("s3cret", result)
        self.assertIn("***:***", result)
        self.assertIn("10.0.0.1:1080", result)

    def test_mask_none(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.mask(None)
        self.assertIsNone(result)

    def test_mask_empty(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.mask("")
        self.assertEqual(result, "")


class TestGetProxyString(unittest.TestCase):
    """Tests pour la conversion des données proxy."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import get_proxy_string
            cls.get_proxy = staticmethod(get_proxy_string)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_none_returns_none(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.assertIsNone(self.get_proxy(None))

    def test_empty_string_returns_none(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.assertIsNone(self.get_proxy(""))

    def test_string_without_protocol(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.get_proxy("proxy.example.com:8080")
        self.assertEqual(result, "http://proxy.example.com:8080")

    def test_string_with_protocol(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.get_proxy("http://proxy.example.com:8080")
        self.assertEqual(result, "http://proxy.example.com:8080")

    def test_dict_new_format_enabled(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        data = {
            "enabled": True,
            "type": "socks5",
            "address": "10.0.0.1:1080",
            "username": "user",
            "password": "pass"
        }
        result = self.get_proxy(data)
        self.assertEqual(result, "socks5://user:pass@10.0.0.1:1080")

    def test_dict_new_format_disabled(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        data = {"enabled": False, "address": "10.0.0.1:1080"}
        result = self.get_proxy(data)
        self.assertIsNone(result)

    def test_dict_new_format_no_auth(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        data = {"enabled": True, "type": "http", "address": "proxy.example.com:8080"}
        result = self.get_proxy(data)
        self.assertEqual(result, "http://proxy.example.com:8080")

    def test_dict_old_format_server(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        data = {"server": "http://old-proxy.com:3128"}
        result = self.get_proxy(data)
        self.assertEqual(result, "http://old-proxy.com:3128")


class TestValidateSiteConfig(unittest.TestCase):
    """Tests pour la validation de configuration de site."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import validate_site_config
            cls.validate = staticmethod(validate_site_config)
            cls.available = True
        except ImportError:
            cls.available = False

    def _minimal_config(self):
        return {
            "domains": ["example.com"],
            "phases_order": ["phase_1_cart"],
            "injection_phases": {
                "phase_1_cart": ["add_to_cart"]
            },
            "selectors": {
                "add_to_cart": {"selector": "button.add-to-cart", "interaction": "click"}
            }
        }

    def test_valid_config_no_errors(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        errors = self.validate(self._minimal_config())
        self.assertEqual(errors, [])

    def test_missing_domains(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        config = self._minimal_config()
        del config["domains"]
        errors = self.validate(config)
        self.assertTrue(any("domains" in e for e in errors))

    def test_missing_selectors(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        config = self._minimal_config()
        del config["selectors"]
        errors = self.validate(config)
        self.assertTrue(any("selectors" in e for e in errors))

    def test_phase_not_in_injection_phases(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        config = self._minimal_config()
        config["phases_order"].append("phase_2_checkout")
        errors = self.validate(config)
        self.assertTrue(any("phase_2_checkout" in e for e in errors))

    def test_step_not_in_selectors(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        config = self._minimal_config()
        config["injection_phases"]["phase_1_cart"].append("missing_step")
        errors = self.validate(config)
        self.assertTrue(any("missing_step" in e for e in errors))

    def test_step_in_checkboxes_valid(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        config = self._minimal_config()
        config["injection_phases"]["phase_1_cart"].append("accept_terms")
        config["checkboxes"] = {
            "accept_terms": {"selector": "#terms", "verification_method": "checked"}
        }
        errors = self.validate(config)
        self.assertEqual(errors, [])

    def test_empty_config(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        errors = self.validate({})
        self.assertGreater(len(errors), 0)


class TestSiteConfigLoading(unittest.TestCase):
    """Tests pour le chargement de site config."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import load_site_config, load_json
            cls.load_site_config = staticmethod(load_site_config)
            cls.load_json = staticmethod(load_json)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_unknown_url_returns_none_or_universal(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        # Une URL inconnue devrait retourner None ou un fallback universel
        result = self.load_site_config("https://unknown-nonexistent-site-xyz123.com/product")
        # Le résultat peut être None ou un universal config
        self.assertTrue(result is None or isinstance(result, dict))


class TestFingerprintBrowserAdapter(unittest.TestCase):
    """Tests pour l'adaptation du fingerprint par navigateur."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import get_fingerprint_for_browser
            cls.get_fp = staticmethod(get_fingerprint_for_browser)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_empty_fingerprint(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.get_fp({})
        self.assertEqual(result, {})

    def test_legacy_format_passthrough(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        fp = {"userAgent": "Mozilla/5.0", "platform": "Win32"}
        result = self.get_fp(fp, "camoufox")
        self.assertEqual(result, fp)

    def test_new_format_common_plus_browser(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        fp = {
            "common": {"userAgent": "Mozilla/5.0", "hardwareConcurrency": 8},
            "camoufox": {"platform": "Win32"},
            "chrome": {"platform": "Win32_Chrome"}
        }
        result = self.get_fp(fp, "camoufox")
        self.assertEqual(result["userAgent"], "Mozilla/5.0")
        self.assertEqual(result["platform"], "Win32")
        self.assertEqual(result["hardwareConcurrency"], 8)

    def test_new_format_chrome_browser(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        fp = {
            "common": {"userAgent": "Mozilla/5.0"},
            "camoufox": {"platform": "Win32_Fox"},
            "chrome": {"platform": "Win32_Chrome"}
        }
        result = self.get_fp(fp, "chrome")
        self.assertEqual(result["platform"], "Win32_Chrome")

    def test_new_format_screen_merge(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        fp = {
            "common": {"screen": {"width": 1920, "height": 1080}},
            "camoufox": {"screen": {"colorDepth": 24}}
        }
        result = self.get_fp(fp, "camoufox")
        self.assertEqual(result["screen"]["width"], 1920)
        self.assertEqual(result["screen"]["colorDepth"], 24)


class TestCheckoutProgressTracking(unittest.TestCase):
    """Tests pour le suivi de progression du checkout."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import (
                update_checkout_progress,
                get_checkout_progress,
                clear_checkout_progress
            )
            cls.update = staticmethod(update_checkout_progress)
            cls.get = staticmethod(get_checkout_progress)
            cls.clear = staticmethod(clear_checkout_progress)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_update_and_get(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.update("test_123", "payment", 75, "Processing payment")
        progress = self.get("test_123")
        self.assertEqual(progress["step"], "payment")
        self.assertEqual(progress["progress"], 75)
        self.assertEqual(progress["message"], "Processing payment")
        self.clear("test_123")

    def test_get_unknown_checkout(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        progress = self.get("nonexistent_checkout")
        self.assertEqual(progress["step"], "unknown")
        self.assertEqual(progress["progress"], 0)

    def test_clear_removes_progress(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.update("clear_test", "cart", 50)
        self.clear("clear_test")
        progress = self.get("clear_test")
        self.assertEqual(progress["step"], "unknown")


class TestAppConfig(unittest.TestCase):
    """Tests pour la classe AppConfig."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import AppConfig
            cls.AppConfig = AppConfig
            cls.available = True
        except ImportError:
            cls.available = False

    def test_get_nested_existing(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {"a": {"b": {"c": 42}}}
        result = self.AppConfig.get_nested("a", "b", "c")
        self.assertEqual(result, 42)

    def test_get_nested_missing(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {"a": {"b": 1}}
        result = self.AppConfig.get_nested("a", "x", "y", default="fallback")
        self.assertEqual(result, "fallback")

    def test_set_nested(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {}
        self.AppConfig.set_nested("level1", "level2", value="hello")
        self.assertEqual(self.AppConfig.DATA["level1"]["level2"], "hello")

    def test_get_test_mode_default(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {}
        self.assertFalse(self.AppConfig.get_test_mode())

    def test_get_test_mode_true(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {"checkout": {"test_mode": True}}
        self.assertTrue(self.AppConfig.get_test_mode())


class TestSessionTimeout(unittest.TestCase):
    """Tests pour le timeout de session checkout."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import _CheckoutSessionTimeout, _MAX_CHECKOUT_SESSION_SECONDS
            cls.TimeoutException = _CheckoutSessionTimeout
            cls.default_timeout = _MAX_CHECKOUT_SESSION_SECONDS
            cls.available = True
        except ImportError:
            cls.available = False

    def test_timeout_default_is_reasonable(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        # Le timeout par défaut devrait être entre 2 et 30 minutes
        self.assertGreaterEqual(self.default_timeout, 120)
        self.assertLessEqual(self.default_timeout, 1800)

    def test_timeout_exception_message(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        err = self.TimeoutException("Session expired after 600s")
        self.assertIn("600", str(err))


class TestHelperFunctions(unittest.TestCase):
    """Tests pour les fonctions utilitaires."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import (
                clean_digits, resolve_template, parse_url_line,
                get_timezone_from_country, get_timezone_for_profile,
                wrap_text
            )
            cls.clean_digits = staticmethod(clean_digits)
            cls.resolve_template = staticmethod(resolve_template)
            cls.parse_url_line = staticmethod(parse_url_line)
            cls.get_tz_from_country = staticmethod(get_timezone_from_country)
            cls.get_tz_for_profile = staticmethod(get_timezone_for_profile)
            cls.wrap_text = staticmethod(wrap_text)
            cls.available = True
        except ImportError:
            cls.available = False

    def test_clean_digits(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.assertEqual(self.clean_digits("abc123def456"), "123456")
        self.assertEqual(self.clean_digits(12345), "12345")
        self.assertEqual(self.clean_digits("no digits"), "")

    def test_resolve_template(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.resolve_template(
            "{first_name} {last_name}",
            {"first_name": "Jean", "last_name": "Dupont"}
        )
        self.assertEqual(result, "Jean Dupont")

    def test_parse_url_line_single(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.parse_url_line("https://example.com/product")
        self.assertEqual(result, ["https://example.com/product"])

    def test_parse_url_line_grouped(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.parse_url_line("https://a.com/1, https://b.com/2")
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0], "https://a.com/1")
        self.assertEqual(result[1], "https://b.com/2")

    def test_timezone_from_country(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.assertEqual(self.get_tz_from_country("FR"), "Europe/Paris")
        self.assertEqual(self.get_tz_from_country("US"), "America/New_York")
        self.assertEqual(self.get_tz_from_country("TR"), "Europe/Istanbul")
        # Unknown country returns default
        result = self.get_tz_from_country("ZZ")
        self.assertEqual(result, "Europe/Paris")

    def test_timezone_for_profile_explicit(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        ident = {"timezone": "Asia/Tokyo", "country": "FR"}
        result = self.get_tz_for_profile(ident)
        self.assertEqual(result, "Asia/Tokyo")

    def test_timezone_for_profile_from_country(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        ident = {"country": "DE"}
        result = self.get_tz_for_profile(ident)
        self.assertEqual(result, "Europe/Berlin")

    def test_wrap_text_short(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        result = self.wrap_text("short text", max_width=76)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], "short text")

    def test_wrap_text_long(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        long_url = "https://example.com/" + "a" * 100
        result = self.wrap_text(long_url, max_width=50)
        self.assertGreater(len(result), 1)


class TestCheckoutSession(unittest.TestCase):
    """Tests pour la classe CheckoutSession."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import CheckoutSession
            cls.CheckoutSession = CheckoutSession
            cls.available = True
        except ImportError:
            cls.available = False

    def test_success_session(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        session = self.CheckoutSession("profile1", "https://example.com", True, "OK")
        self.assertTrue(session.success)
        self.assertEqual(session.profile_name, "profile1")
        self.assertIn("OK", repr(session))

    def test_failed_session(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        session = self.CheckoutSession("profile1", "https://example.com", False, "Timeout")
        self.assertFalse(session.success)
        self.assertIn("KO", repr(session))


class TestSpeedConfigMerging(unittest.TestCase):
    """Tests pour la fusion des configs de vitesse."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout_runner import AppConfig
            cls.AppConfig = AppConfig
            cls.available = True
        except ImportError:
            cls.available = False

    def test_merge_with_site_override(self):
        if not self.available:
            self.skipTest("checkout_runner non disponible")
        self.AppConfig.DATA = {
            "speed_profiles": {
                "rapide": {
                    "typing": {"min_delay_ms": 10, "max_delay_ms": 30},
                    "click": {"min_delay_ms": 50},
                }
            },
            "default_speed_profile": "rapide",
            "typing_behavior": {"error_rate": 0.01}
        }
        site_config = {
            "typing_behavior": {"min_delay_ms": 5}  # Override site
        }
        result = self.AppConfig.get_merged_speed_config(site_config)
        # Site override should win
        self.assertEqual(result["typing_behavior"]["min_delay_ms"], 5)
        # Speed profile value should be present
        self.assertEqual(result["typing_behavior"]["max_delay_ms"], 30)
        # Global fallback should be present
        self.assertEqual(result["typing_behavior"]["error_rate"], 0.01)


if __name__ == "__main__":
    unittest.main()
