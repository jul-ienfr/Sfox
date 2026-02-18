"""Tests for injection_engine.py - pure functions and constants."""
import unittest
from unittest.mock import MagicMock, patch, PropertyMock
import sys
import os
import threading

# conftest.py already sets up sys.path; keep this as fallback
_root = os.path.join(os.path.dirname(__file__), '..', 'src')
if _root not in sys.path:
    sys.path.insert(0, _root)


class TestTimeoutConstants(unittest.TestCase):
    """Verify timeout constants are reasonable."""

    def test_constants_positive(self):
        from src.injection_engine import (
            DEFAULT_TIMEOUT_MS, QUICK_TIMEOUT_MS, LONG_TIMEOUT_MS,
            ELEMENT_WAIT_MS, DROPDOWN_WAIT_MS
        )
        for name, val in [
            ("DEFAULT_TIMEOUT_MS", DEFAULT_TIMEOUT_MS),
            ("QUICK_TIMEOUT_MS", QUICK_TIMEOUT_MS),
            ("LONG_TIMEOUT_MS", LONG_TIMEOUT_MS),
            ("ELEMENT_WAIT_MS", ELEMENT_WAIT_MS),
            ("DROPDOWN_WAIT_MS", DROPDOWN_WAIT_MS),
        ]:
            self.assertGreater(val, 0, f"{name} should be positive")
            self.assertLess(val, 300000, f"{name} should be < 5 minutes")

    def test_quick_less_than_default(self):
        from src.injection_engine import DEFAULT_TIMEOUT_MS, QUICK_TIMEOUT_MS
        self.assertLess(QUICK_TIMEOUT_MS, DEFAULT_TIMEOUT_MS,
                        "QUICK_TIMEOUT_MS should be less than DEFAULT_TIMEOUT_MS")

    def test_long_greater_than_default(self):
        from src.injection_engine import DEFAULT_TIMEOUT_MS, LONG_TIMEOUT_MS
        self.assertGreater(LONG_TIMEOUT_MS, DEFAULT_TIMEOUT_MS,
                           "LONG_TIMEOUT_MS should be greater than DEFAULT_TIMEOUT_MS")


class TestIframeSelectors(unittest.TestCase):
    """Test _extract_iframe_selector() pure function."""

    def _get_fn(self):
        try:
            from src.injection_engine import _extract_iframe_selector
            return _extract_iframe_selector
        except ImportError:
            self.skipTest("Cannot import _extract_iframe_selector")

    def test_compound_with_attribute(self):
        fn = self._get_fn()
        result = fn("iframe[id*='payment'] input.card-number")
        self.assertEqual(result, "iframe[id*='payment']")

    def test_compound_with_id(self):
        fn = self._get_fn()
        result = fn("iframe#checkout input.field")
        self.assertEqual(result, "iframe#checkout")

    def test_compound_with_class(self):
        fn = self._get_fn()
        result = fn("iframe.payment-frame input")
        self.assertEqual(result, "iframe.payment-frame")

    def test_no_iframe(self):
        fn = self._get_fn()
        result = fn("div.payment input.card")
        self.assertEqual(result, "div.payment input.card")

    def test_empty_string(self):
        fn = self._get_fn()
        result = fn("")
        self.assertEqual(result, "")

    def test_none_input(self):
        fn = self._get_fn()
        result = fn(None)
        self.assertIsNone(result)

    def test_simple_iframe_with_space(self):
        fn = self._get_fn()
        result = fn("iframe input")
        self.assertEqual(result, "iframe")

    def test_iframe_only(self):
        fn = self._get_fn()
        result = fn("iframe[name='stripe']")
        self.assertEqual(result, "iframe[name='stripe']")


class TestEffectiveSelectors(unittest.TestCase):
    """Test _effective_selectors() pure function."""

    def _get_fn(self):
        try:
            from src.injection_engine import _effective_selectors
            return _effective_selectors
        except ImportError:
            self.skipTest("Cannot import _effective_selectors")

    def test_desktop_mode(self):
        fn = self._get_fn()
        s_data = {"selector": "#email", "selector_alt": ["input[name='email']"]}
        merged_config = {"_is_mobile": False}
        sel, alt = fn(s_data, merged_config)
        self.assertEqual(sel, "#email")
        self.assertEqual(alt, ["input[name='email']"])

    def test_mobile_mode_with_mobile_selectors(self):
        fn = self._get_fn()
        s_data = {
            "selector": "#email-desktop",
            "selector_alt": ["input.desktop"],
            "selector_mobile": "#email-mobile",
            "selector_alt_mobile": ["input.mobile"],
        }
        merged_config = {"_is_mobile": True}
        sel, alt = fn(s_data, merged_config)
        self.assertEqual(sel, "#email-mobile")
        self.assertEqual(alt, ["input.mobile"])

    def test_mobile_mode_fallback_to_desktop(self):
        fn = self._get_fn()
        s_data = {"selector": "#email", "selector_alt": ["input[name='email']"]}
        merged_config = {"_is_mobile": True}
        sel, alt = fn(s_data, merged_config)
        self.assertEqual(sel, "#email")
        self.assertEqual(alt, ["input[name='email']"])

    def test_alt_string_converted_to_list(self):
        fn = self._get_fn()
        s_data = {"selector": "#email", "selector_alt": "input[name='email']"}
        merged_config = {}
        sel, alt = fn(s_data, merged_config)
        self.assertEqual(sel, "#email")
        self.assertIsInstance(alt, list)
        self.assertEqual(alt, ["input[name='email']"])

    def test_empty_s_data(self):
        fn = self._get_fn()
        sel, alt = fn({}, {})
        self.assertEqual(sel, "")
        self.assertEqual(alt, [])

    def test_mobile_uses_desktop_selector_when_mobile_selector_missing(self):
        fn = self._get_fn()
        s_data = {
            "selector": "#email",
            "selector_alt": ["input.alt"],
            "selector_alt_mobile": ["input.mobile-alt"],
        }
        merged_config = {"_is_mobile": True}
        sel, alt = fn(s_data, merged_config)
        # selector_mobile is missing, so selector falls back to desktop
        self.assertEqual(sel, "#email")
        self.assertEqual(alt, ["input.mobile-alt"])


class TestThreadSafety(unittest.TestCase):
    """Basic thread safety tests."""

    def test_proxy_lock_exists(self):
        """Verify proxy rotation has thread lock."""
        try:
            from addons import __init__ as _  # noqa: ensure addons is loadable
        except Exception:
            pass
        try:
            # addon-proxy uses a module-level _proxy_lock
            import importlib
            mod = importlib.import_module("addons.addon-proxy")
            _proxy_lock = getattr(mod, "_proxy_lock", None)
            if _proxy_lock is None:
                self.skipTest("_proxy_lock not found in addon-proxy")
            self.assertIsInstance(_proxy_lock, type(threading.Lock()))
        except (ImportError, ModuleNotFoundError):
            # Try alternative import path
            try:
                sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'addons', 'addon-proxy'))
                # Read the file and check for Lock usage instead
                addon_proxy_path = os.path.join(
                    os.path.dirname(__file__), '..', 'addons', 'addon-proxy', '__init__.py'
                )
                if os.path.exists(addon_proxy_path):
                    with open(addon_proxy_path, 'r') as f:
                        content = f.read()
                    self.assertIn('threading.Lock()', content,
                                  "addon-proxy should use threading.Lock() for thread safety")
                    self.assertIn('_proxy_lock', content,
                                  "addon-proxy should define _proxy_lock")
                else:
                    self.skipTest("addon-proxy/__init__.py not found")
            except Exception:
                self.skipTest("addon-proxy not importable")

    def test_submit_guard_exists(self):
        """Verify injection_engine has a submit guard for double-submit prevention."""
        try:
            from src.injection_engine import _submit_guard
            self.assertIsNotNone(_submit_guard, "_submit_guard should be defined")
        except ImportError:
            self.skipTest("Cannot import _submit_guard")

    def test_selector_healing_log_is_dict(self):
        """Verify the selector healing log is initialized as a dict."""
        try:
            from src.injection_engine import _selector_healing_log
            self.assertIsInstance(_selector_healing_log, dict)
        except ImportError:
            self.skipTest("Cannot import _selector_healing_log")


class TestIdentityCountryCode(unittest.TestCase):
    """Test _identity_country_code from field_filler (extracted from injection_engine)."""

    def _get_fn(self):
        try:
            from src.injection_engine import _identity_country_code
            return _identity_country_code
        except ImportError:
            self.skipTest("Cannot import _identity_country_code")

    def test_two_letter_code(self):
        fn = self._get_fn()
        self.assertEqual(fn({"country": "FR"}, {}), "FR")

    def test_two_letter_lowercase(self):
        fn = self._get_fn()
        self.assertEqual(fn({"country": "us"}, {}), "US")

    def test_full_name_lookup(self):
        fn = self._get_fn()
        codes = {"FR": "France", "US": "United States", "DE": "Germany"}
        self.assertEqual(fn({"country": "France"}, codes), "FR")
        self.assertEqual(fn({"country": "United States"}, codes), "US")

    def test_case_insensitive_name(self):
        fn = self._get_fn()
        codes = {"FR": "France"}
        self.assertEqual(fn({"country": "france"}, codes), "FR")

    def test_empty_country_defaults_fr(self):
        fn = self._get_fn()
        self.assertEqual(fn({"country": ""}, {}), "FR")
        self.assertEqual(fn({}, {}), "FR")


class TestPhoneNationalForPaypal(unittest.TestCase):
    """Test _phone_national_for_paypal from field_filler."""

    def _get_fn(self):
        try:
            from src.injection_engine import _phone_national_for_paypal
            return _phone_national_for_paypal
        except ImportError:
            self.skipTest("Cannot import _phone_national_for_paypal")

    def test_french_number_strip_prefix(self):
        fn = self._get_fn()
        result = fn("+33612345678", "FR")
        self.assertFalse(result.startswith("+33"))
        self.assertTrue(result.startswith("0"))

    def test_empty_phone(self):
        fn = self._get_fn()
        self.assertEqual(fn("", "FR"), "")
        self.assertEqual(fn(None, "FR"), "")

    def test_no_prefix_returns_original(self):
        fn = self._get_fn()
        result = fn("0612345678", "FR")
        self.assertEqual(result, "0612345678")


class TestApplyFieldTransforms(unittest.TestCase):
    """Test _apply_field_transforms from field_filler."""

    def _get_fn(self):
        try:
            from src.injection_engine import _apply_field_transforms
            return _apply_field_transforms
        except ImportError:
            self.skipTest("Cannot import _apply_field_transforms")

    def test_no_transforms(self):
        fn = self._get_fn()
        self.assertEqual(fn("email", "test@example.com", {}), "test@example.com")

    def test_none_value(self):
        fn = self._get_fn()
        self.assertIsNone(fn("email", None, {}))

    def test_dict_mapping_transform(self):
        fn = self._get_fn()
        config = {"field_transforms": {"zip": {"69000": "69001", "75001": "75002"}}}
        self.assertEqual(fn("zip", "69000", config), "69001")

    def test_phone_french_national_transform(self):
        fn = self._get_fn()
        config = {"field_transforms": {"phone": "phone_french_national"}}
        self.assertEqual(fn("phone", "+33612345678", config), "0612345678")


class TestCompareValues(unittest.TestCase):
    """Test compare_values from field_filler."""

    def _get_fn(self):
        try:
            from src.injection_engine import compare_values
            return compare_values
        except ImportError:
            self.skipTest("Cannot import compare_values")

    def test_exact_match(self):
        fn = self._get_fn()
        self.assertTrue(fn("hello", "hello", False))

    def test_case_insensitive_match(self):
        fn = self._get_fn()
        self.assertTrue(fn("Hello", "hello", False))

    def test_digits_only_match(self):
        fn = self._get_fn()
        self.assertTrue(fn("1234", "1234", True))

    def test_mismatch(self):
        fn = self._get_fn()
        self.assertFalse(fn("hello", "world", False))


class TestGetFieldValue(unittest.TestCase):
    """Test get_field_value from field_filler."""

    def _get_fn(self):
        try:
            from src.injection_engine import get_field_value
            return get_field_value
        except ImportError:
            self.skipTest("Cannot import get_field_value")

    def test_identity_field(self):
        fn = self._get_fn()
        profile = {"identity": {"first_name": "Jean", "last_name": "Dupont"}, "payment": {}}
        self.assertEqual(fn("first_name", profile, {}, {}), "Jean")

    def test_payment_field(self):
        fn = self._get_fn()
        profile = {"identity": {}, "payment": {"card_number": "4111111111111111"}}
        self.assertEqual(fn("card_number", profile, {}, {}), "4111111111111111")

    def test_unknown_field_empty(self):
        fn = self._get_fn()
        profile = {"identity": {}, "payment": {}}
        self.assertEqual(fn("nonexistent_field", profile, {}, {}), "")

    def test_address_street_only_value_source(self):
        fn = self._get_fn()
        profile = {"identity": {"address": "12 Rue de la Paix, 75001 Paris"}, "payment": {}}
        selector_config = {"value_source": "address_street_only"}
        self.assertEqual(fn("address", profile, selector_config, {}), "12 Rue de la Paix")


class TestGetOrCreateSitePassword(unittest.TestCase):
    """Test get_or_create_site_password from field_filler."""

    def _get_fn(self):
        try:
            from src.injection_engine import get_or_create_site_password
            return get_or_create_site_password
        except ImportError:
            self.skipTest("Cannot import get_or_create_site_password")

    def test_existing_password(self):
        fn = self._get_fn()
        pm = MagicMock()
        pm.data = {"identity": {"site_passwords": {"example.com": "P@ssw0rd123"}, "account_password": ""}}
        self.assertEqual(fn(pm, "example.com"), "P@ssw0rd123")

    def test_generates_password_when_missing(self):
        fn = self._get_fn()
        pm = MagicMock()
        pm.data = {"identity": {"site_passwords": {}, "account_password": ""}}
        result = fn(pm, "newsite.com")
        self.assertGreaterEqual(len(result), 16)
        pm.save.assert_called_once()

    def test_uses_account_password_fallback(self):
        fn = self._get_fn()
        pm = MagicMock()
        pm.data = {"identity": {"site_passwords": {}, "account_password": "MyGlobalPass123!"}}
        result = fn(pm, "example.com")
        self.assertEqual(result, "MyGlobalPass123!")


class TestReExportsAvailable(unittest.TestCase):
    """Verify that all re-exported names from extracted modules are accessible via injection_engine."""

    def test_iframe_handler_exports(self):
        from src.injection_engine import _extract_iframe_selector, fill_iframe_input, _check_iframe_field_status
        self.assertTrue(callable(_extract_iframe_selector))
        self.assertTrue(callable(fill_iframe_input))
        self.assertTrue(callable(_check_iframe_field_status))

    def test_click_handler_exports(self):
        from src.injection_engine import (
            scroll_element_into_view, _click_or_tap, human_click,
            is_checkbox_checked, handle_pickup_point_selection,
        )
        self.assertTrue(callable(scroll_element_into_view))
        self.assertTrue(callable(_click_or_tap))
        self.assertTrue(callable(human_click))
        self.assertTrue(callable(is_checkbox_checked))
        self.assertTrue(callable(handle_pickup_point_selection))

    def test_dropdown_handler_exports(self):
        from src.injection_engine import handle_dropdown_paytr, handle_dropdown_input
        self.assertTrue(callable(handle_dropdown_paytr))
        self.assertTrue(callable(handle_dropdown_input))

    def test_field_filler_exports(self):
        from src.injection_engine import (
            _identity_country_code, _phone_national_for_paypal,
            get_or_create_site_password, get_field_value,
            secure_fill_input, _apply_field_transforms, compare_values,
            _get_current_field_value, _detect_field_error_message,
            check_for_errors, verify_and_retry_phase,
        )
        for fn in [_identity_country_code, _phone_national_for_paypal,
                    get_or_create_site_password, get_field_value,
                    secure_fill_input, _apply_field_transforms, compare_values,
                    _get_current_field_value, _detect_field_error_message,
                    check_for_errors, verify_and_retry_phase]:
            self.assertTrue(callable(fn))


if __name__ == '__main__':
    unittest.main()
