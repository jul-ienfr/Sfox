"""
Integration tests for addon-card-checker real mode.

Tests the full pipeline: TestRunner, RealTestExecutor, ErrorDetector,
encryption, masking, compliance — without a real browser.
"""

import json
import unittest
import tempfile
import shutil
import time
from pathlib import Path
from datetime import datetime
from unittest.mock import MagicMock, patch
import sys

# Setup paths
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "addons" / "addon-card-checker"))

from card_manager import CardManager, Card
from error_detector import ErrorDetector, ErrorCategory
from real_test_executor import RealTestExecutor, TestExecutionResult
from test_runner import TestRunner
from security import CardEncryption, CardMasking, ComplianceManager


# ==================== Encryption Pipeline ====================

class TestEncryptionPipeline(unittest.TestCase):
    """Test that encryption is wired end-to-end in CardManager."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = CardManager(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_save_encrypts_card_data(self):
        """Cards saved to disk must have encrypted PAN and CVV."""
        card, errors = self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })
        self.assertIsNotNone(card)
        self.assertEqual(len(errors), 0)

        self.manager._save()

        import json
        with open(self.manager.cards_file, 'r') as f:
            raw = json.load(f)

        self.assertEqual(len(raw), 1)
        raw_card = raw[0]
        self.assertTrue(
            raw_card["number"].startswith("ENC:"),
            f"PAN should be encrypted on disk, got: {raw_card['number'][:20]}..."
        )
        self.assertTrue(
            raw_card["cvv"].startswith("ENC:"),
            f"CVV should be encrypted on disk, got: {raw_card['cvv'][:20]}..."
        )

    def test_load_decrypts_card_data(self):
        """Cards loaded from disk must be decrypted in memory."""
        self.manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })
        self.manager._save()

        manager2 = CardManager(self.temp_dir)
        cards = manager2.get_all()
        self.assertEqual(len(cards), 1)

        card = list(manager2._cards.values())[0]
        self.assertEqual(card.number, "4111111111111111")
        self.assertEqual(card.cvv, "123")

    def test_masked_output_hides_pan(self):
        """to_dict_masked() must mask PAN and CVV."""
        card = Card(
            id="test_1",
            number="4111111111111111",
            expiry_month="12",
            expiry_year="2030",
            cvv="123",
            cardholder_name="TEST"
        )
        masked = card.to_dict_masked()

        self.assertNotEqual(masked["number"], "4111111111111111")
        self.assertTrue(masked["number"].startswith("4111"))
        self.assertTrue(masked["number"].endswith("1111"))
        self.assertIn("*", masked["number"])
        self.assertEqual(masked["cvv"], "***")


# ==================== CardEncryption Unit ====================

class TestCardEncryptionModule(unittest.TestCase):
    """Test CardEncryption directly."""

    def setUp(self):
        # CardEncryption takes a string key, not a Path
        self.enc = CardEncryption(key="test-key-for-unit-tests-only")

    def test_encrypt_decrypt_roundtrip(self):
        """Encrypt then decrypt must return original."""
        original = "4111111111111111"
        encrypted = self.enc.encrypt(original)
        self.assertTrue(encrypted.startswith("ENC:"))
        self.assertNotEqual(encrypted, original)

        decrypted = self.enc.decrypt(encrypted)
        self.assertEqual(decrypted, original)

    def test_encrypt_empty_returns_empty(self):
        """Encrypting empty string returns empty string."""
        self.assertEqual(self.enc.encrypt(""), "")

    def test_decrypt_plaintext_returns_as_is(self):
        """Decrypting non-encrypted text returns it as-is."""
        self.assertEqual(self.enc.decrypt("plaintext"), "plaintext")

    def test_is_encrypted_check(self):
        """is_encrypted correctly identifies encrypted values."""
        encrypted = self.enc.encrypt("test")
        self.assertTrue(self.enc.is_encrypted(encrypted))
        self.assertFalse(self.enc.is_encrypted("plaintext"))
        self.assertFalse(self.enc.is_encrypted(""))

    def test_key_files_permissions(self):
        """Key and salt files must be restricted to owner-only access."""
        import os
        import subprocess
        import tempfile

        # Create a temp file and apply _restrict_file_permissions
        from security import _restrict_file_permissions

        temp = Path(tempfile.mktemp(suffix=".key"))
        temp.write_text("test-key-data")
        try:
            result = _restrict_file_permissions(temp)

            if os.name == "nt":
                # Windows: verify via icacls that only one user has access
                proc = subprocess.run(
                    ["icacls", str(temp)],
                    capture_output=True, text=True, timeout=10
                )
                self.assertTrue(result, "Windows ACL restriction should succeed")
                # Should NOT contain "Everyone" or "BUILTIN\\Users" with access
                self.assertNotIn("Everyone", proc.stdout,
                                 f"File should not be accessible by Everyone:\n{proc.stdout}")
            else:
                # Unix: check chmod 600
                is_wsl = "microsoft" in os.uname().release.lower()
                if is_wsl:
                    # WSL2 doesn't enforce Unix perms on Windows filesystem
                    self.skipTest("Unix permissions not enforced on WSL2 filesystem")
                mode = oct(os.stat(temp).st_mode & 0o777)
                self.assertEqual(mode, "0o600", f"Permissions should be 600, got {mode}")
        finally:
            temp.unlink(missing_ok=True)


# ==================== RealTestExecutor ====================

class TestRealTestExecutorUnit(unittest.TestCase):
    """Unit tests for RealTestExecutor without browser."""

    def setUp(self):
        self.config = {
            "execution_mode": "simulation",
            "global_timeout_ms": 10000,
        }
        self.error_detector = ErrorDetector()
        self.screenshot_manager = MagicMock()
        self.executor = RealTestExecutor(
            config=self.config,
            error_detector=self.error_detector,
            screenshot_manager=self.screenshot_manager,
        )

    def test_simulate_returns_result(self):
        """Simulation mode returns a TestExecutionResult with correct metadata."""
        card = {"id": "card_sim", "number": "4111111111111111"}
        test_log = MagicMock()
        start_time = time.time()

        import asyncio
        loop = asyncio.new_event_loop()
        try:
            result = loop.run_until_complete(
                self.executor._simulate_test(card, "test_site.json", test_log, start_time)
            )
        finally:
            loop.close()

        self.assertIsInstance(result, TestExecutionResult)
        valid_statuses = ["success", "declined", "failed", "error", "blocked"]
        self.assertIn(result.status, valid_statuses,
                       f"Status '{result.status}' not in {valid_statuses}")
        self.assertTrue(result.metadata.get("simulated", False))
        self.assertEqual(result.metadata.get("mode"), "simulation")

    def test_execute_test_sync_works(self):
        """execute_test_sync should work without crashing."""
        card = {"id": "card_1", "number": "4111111111111111", "cvv": "123",
                "expiry_month": "12", "expiry_year": "2030"}

        fake_config = json.dumps({"injection_phases": {"phase_2_payment_method": {"steps": []}}})
        mock_open = MagicMock(return_value=MagicMock(
            __enter__=MagicMock(return_value=MagicMock(read=MagicMock(return_value=fake_config))),
            __exit__=MagicMock(return_value=False)
        ))

        mock_result = TestExecutionResult(status="success", duration_ms=100)

        with patch("builtins.open", mock_open), \
             patch.object(self.executor, '_execute_with_injection_engine', return_value=mock_result):
            result = self.executor.execute_test_sync(card, "fake_config.json", MagicMock())

        self.assertEqual(result.status, "success")


# ==================== TestRunner Integration ====================

class TestTestRunnerIntegration(unittest.TestCase):
    """Integration tests for TestRunner pipeline."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.card_manager = CardManager(self.temp_dir)
        self.error_detector = ErrorDetector()
        self.profile_generator = MagicMock()
        self.result_tracker = MagicMock()
        self.result_tracker.add_result = MagicMock(return_value=True)
        self.screenshot_manager = MagicMock()
        self.log_manager = MagicMock()

        self.config = {
            "execution_mode": "simulation",
            "simulation_mode": True,
            "data_dir": str(self.temp_dir),
            "max_parallel": 2,
        }

        self.runner = TestRunner(
            card_manager=self.card_manager,
            profile_generator=self.profile_generator,
            result_tracker=self.result_tracker,
            error_detector=self.error_detector,
            screenshot_manager=self.screenshot_manager,
            log_manager=self.log_manager,
            config=self.config,
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_create_session(self):
        """Creating a session returns a valid session object."""
        card, _ = self.card_manager.create({
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "TEST"
        })

        session = self.runner.create_session(
            card_ids=[card.id],
            site_configs=["test_site.json"],
            mode="sequential"
        )

        self.assertIsNotNone(session)
        self.assertEqual(session.status, "pending")
        self.assertEqual(len(session.card_ids), 1)

    def test_execution_mode_property(self):
        """execution_mode reads from config dynamically."""
        self.assertEqual(self.runner.execution_mode, "simulation")

        self.config["execution_mode"] = "real"
        self.assertEqual(self.runner.execution_mode, "real")

        self.config["execution_mode"] = "preflight"
        self.assertEqual(self.runner.execution_mode, "preflight")

    def test_discover_balance_no_manager_returns_none(self):
        """discover_balance returns None when balance_manager is not set."""
        result = self.runner.discover_balance("card_1", "test_site.json")
        self.assertIsNone(result)


# ==================== ComplianceManager ====================

class TestComplianceManager(unittest.TestCase):
    """Test that consent enforcement works."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp())
        self.compliance = ComplianceManager(self.temp_dir)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_consent_required_before_test(self):
        """check_consent_or_raise must raise PermissionError without consent."""
        with self.assertRaises(PermissionError):
            self.compliance.check_consent_or_raise()

    def test_consent_accepted(self):
        """After recording consent, check should not raise."""
        self.compliance.record_consent("test_user")

        try:
            self.compliance.check_consent_or_raise()
        except PermissionError:
            self.fail("check_consent_or_raise raised PermissionError after consent was recorded")


# ==================== ErrorDetector Integration ====================

class TestErrorDetectorIntegration(unittest.TestCase):
    """Integration tests for error detection accuracy."""

    def setUp(self):
        self.detector = ErrorDetector()

    def test_known_error_codes_count(self):
        """Should have a comprehensive set of error codes."""
        codes = self.detector.list_codes()
        self.assertGreater(len(codes), 20, "Should have 20+ error codes for production")

    def test_category_coverage(self):
        """Every major category should have at least one code."""
        categories_covered = set()
        for code_name, error_code in self.detector.ERROR_CODES.items():
            categories_covered.add(error_code.category)

        expected = {
            ErrorCategory.CARD_DECLINED,
            ErrorCategory.INSUFFICIENT_FUNDS,
            ErrorCategory.CVV_ERROR,
            ErrorCategory.THREE_DS_REQUIRED,
            ErrorCategory.FRAUD_SUSPECTED,
        }
        for cat in expected:
            self.assertIn(cat, categories_covered, f"Category {cat} should have error codes")

    def test_no_false_positive_on_normal_text(self):
        """Normal page text should not trigger error detection."""
        normal_texts = [
            "Welcome to our store. Add items to your cart.",
            "Your order has been placed successfully.",
            "Thank you for your purchase!",
        ]
        for text in normal_texts:
            code, category, confidence = self.detector.detect(text)
            if code != "SUCCESS" and code != "UNKNOWN":
                self.assertLess(
                    confidence, 0.5,
                    f"Normal text should not match with high confidence: '{text}' -> {code} ({confidence})"
                )

    def test_detect_multiple_error_types(self):
        """Various error messages should be correctly categorized."""
        cases = [
            ("Your card has expired", ErrorCategory.CARD_EXPIRED),
            ("Invalid CVV code entered", ErrorCategory.CVV_ERROR),
            ("Suspected fraud - transaction blocked", ErrorCategory.FRAUD_SUSPECTED),
        ]
        for text, expected_category in cases:
            code, category, confidence = self.detector.detect(text)
            self.assertEqual(
                category, expected_category,
                f"'{text}' should be {expected_category}, got {category} (code={code})"
            )


# ==================== CardMasking ====================

class TestCardMaskingUtil(unittest.TestCase):
    """Test CardMasking utility."""

    def test_mask_card_number_default(self):
        """PAN masking should show first 4 and last 4."""
        masked = CardMasking.mask_card_number("4111111111111111")
        self.assertTrue(masked.startswith("4111"))
        self.assertTrue(masked.endswith("1111"))
        self.assertIn("*", masked)
        self.assertNotEqual(masked, "4111111111111111")

    def test_mask_card_number_short(self):
        """Short numbers should be fully masked."""
        masked = CardMasking.mask_card_number("4111")
        self.assertEqual(masked, "****")

    def test_mask_card_number_last4(self):
        """last4 style should only show last 4 digits."""
        masked = CardMasking.mask_card_number("4111111111111111", style="last4")
        self.assertEqual(masked, "****1111")

    def test_mask_cvv(self):
        """CVV should be fully masked."""
        masked = CardMasking.mask_cvv("123")
        self.assertEqual(masked, "***")

    def test_mask_cvv_4digit(self):
        """4-digit CVV (Amex) should also be fully masked."""
        masked = CardMasking.mask_cvv("1234")
        self.assertEqual(masked, "***")  # mask_cvv always returns "***"

    def test_mask_in_text(self):
        """mask_in_text should mask card numbers found in text."""
        text = "Payment with card 4111111111111111 was processed"
        masked = CardMasking.mask_in_text(text)
        self.assertNotIn("4111111111111111", masked)


if __name__ == "__main__":
    unittest.main()
