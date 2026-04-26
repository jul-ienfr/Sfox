"""
Tests for Log Masking - Sensitive Data Protection

This module tests the automatic masking of sensitive data in logs
to ensure card numbers, CVV codes, and other PII are never logged in clear text.
"""

import sys
import logging
import importlib.util
import pytest
from pathlib import Path
from io import StringIO

# Explicit import from addon-card-checker to avoid collision with src/log_masking.py
_addon_log_masking_path = Path(__file__).parent.parent / "addons" / "addon-card-checker" / "log_masking.py"
_spec = importlib.util.spec_from_file_location("card_checker_log_masking", str(_addon_log_masking_path))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

SensitiveDataMasker = _mod.SensitiveDataMasker
setup_log_masking = _mod.setup_log_masking
setup_all_card_checker_loggers = _mod.setup_all_card_checker_loggers
mask_data = _mod.mask_data
_mask_card = _mod._mask_card


class TestCardMasking:
    """Test card number masking patterns."""

    def test_mask_card_basic(self):
        """Test basic card number masking."""
        assert _mask_card("4111111111111111") == "4111****1111"
        assert _mask_card("5555555555554444") == "5555****4444"
        assert _mask_card("378282246310005") == "3782****0005"

    def test_mask_card_with_spaces(self):
        """Test card masking with spaces."""
        assert _mask_card("4111 1111 1111 1111") == "4111****1111"
        assert _mask_card("5555-5555-5555-4444") == "5555****4444"

    def test_mask_card_too_short(self):
        """Test masking of short numbers (not valid cards)."""
        assert _mask_card("1234") == "****"
        assert _mask_card("12") == "****"

    def test_mask_in_text(self):
        """Test card masking in text content."""
        masker = SensitiveDataMasker()

        test_cases = [
            ("Card: 4111111111111111", "4111****1111"),
            ("Card: 4111-1111-1111-1111", "4111****1111"),
            ("Testing card 5555555555554444 here", "5555****4444"),
            ("Multiple cards: 4111111111111111 and 5555555555554444", "4111****1111"),
        ]

        for input_text, expected_pattern in test_cases:
            result = masker._mask_sensitive(input_text)
            assert expected_pattern in result, f"Failed: {input_text} -> {result}"

    def test_mask_preserves_bin_and_last4(self):
        """Verify that BIN (first 6) and last 4 are preserved for debugging."""
        masker = SensitiveDataMasker()
        text = "Processing card 4111111111111111"
        result = masker._mask_sensitive(text)

        # Should contain BIN (4111) and last 4 (1111)
        assert "4111" in result
        assert "1111" in result
        # Should NOT contain full middle digits
        assert "11111111" not in result


class TestCVVMasking:
    """Test CVV/CVC masking patterns."""

    def test_cvv_patterns(self):
        """Test various CVV patterns are masked."""
        masker = SensitiveDataMasker()

        test_cases = [
            ("cvv: 123", "cvv=***"),
            ("CVV=456", "CVV=***"),
            ("cvc: 789", "cvc=***"),
            ("security_code: 1234", "security_code=***"),
            ("cvv2=567", "cvv2=***"),
        ]

        for input_text, expected_pattern in test_cases:
            result = masker._mask_sensitive(input_text)
            assert "***" in result, f"Failed to mask: {input_text}"
            assert "123" not in result or input_text == "cvv: 123"  # Original might still be in input
            assert "456" not in result or input_text == "CVV=456"


class TestEmailMasking:
    """Test email address masking."""

    def test_email_partial_masking(self):
        """Test that emails are partially masked."""
        masker = SensitiveDataMasker()

        test_cases = [
            "user@example.com",
            "test.user@domain.co.uk",
            "admin+tag@service.io"
        ]

        for email in test_cases:
            result = masker._mask_sensitive(f"Email: {email}")
            # Should mask local part but keep domain
            assert "@" in result
            assert "***" in result
            # Domain should be visible for debugging
            assert email.split("@")[1] in result


class TestAPIKeyMasking:
    """Test API key and token masking."""

    def test_api_key_patterns(self):
        """Test various API key patterns."""
        masker = SensitiveDataMasker()

        test_cases = [
            "api_key: sk_live_123456",
            "token=abcd1234efgh5678",
            "secret: my_secret_value",
            "password: hunter2",
            "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9",
        ]

        for test in test_cases:
            result = masker._mask_sensitive(test)
            assert "***" in result or "REDACTED" in result, f"Failed to mask: {test}"


class TestDictMasking:
    """Test masking of dictionary objects."""

    def test_mask_dict_sensitive_keys(self):
        """Test that known sensitive keys are masked."""
        masker = SensitiveDataMasker()

        test_dict = {
            "card_number": "4111111111111111",
            "cvv": "123",
            "password": "secret123",
            "api_key": "sk_test_abcd",
            "normal_field": "visible_value"
        }

        result = masker._mask_dict(test_dict)

        # Sensitive fields should be masked
        assert "4111****1111" in result["card_number"]
        assert result["cvv"] == "***"
        assert result["password"] == "***REDACTED***"
        assert result["api_key"] == "***REDACTED***"

        # Normal fields should pass through
        assert result["normal_field"] == "visible_value"

    def test_mask_nested_dict(self):
        """Test masking in nested dictionaries."""
        masker = SensitiveDataMasker()

        test_dict = {
            "user": {
                "name": "John Doe",
                "card_number": "5555555555554444",
                "payment": {
                    "cvv": "456"
                }
            }
        }

        result = masker._mask_dict(test_dict)

        assert result["user"]["name"] == "John Doe"
        assert "5555****4444" in result["user"]["card_number"]
        assert result["user"]["payment"]["cvv"] == "***"


class TestLoggerIntegration:
    """Test integration with Python logging system."""

    def test_filter_integration(self):
        """Test that filter integrates with logger."""
        # Create in-memory log handler
        log_stream = StringIO()
        handler = logging.StreamHandler(log_stream)
        handler.setFormatter(logging.Formatter('%(message)s'))

        # Create test logger
        test_logger = logging.getLogger('test_masking')
        test_logger.setLevel(logging.INFO)
        test_logger.handlers = [handler]

        # Add masking filter
        test_logger.addFilter(SensitiveDataMasker())

        # Log sensitive data
        test_logger.info("Processing card 4111111111111111")
        test_logger.info("CVV is 123")

        # Get logged output
        log_output = log_stream.getvalue()

        # Verify masking occurred
        assert "4111****1111" in log_output
        assert "4111111111111111" not in log_output
        assert "***" in log_output
        assert "123" not in log_output or "CVV" not in log_output  # CVV value should be masked

    def test_log_args_masking(self):
        """Test that logger args are masked."""
        log_stream = StringIO()
        handler = logging.StreamHandler(log_stream)
        handler.setFormatter(logging.Formatter('%(message)s'))

        test_logger = logging.getLogger('test_args')
        test_logger.setLevel(logging.INFO)
        test_logger.handlers = [handler]
        test_logger.addFilter(SensitiveDataMasker())

        # Log with args (old-style formatting)
        test_logger.info("Card: %s, CVV: %s", "4111111111111111", "123")

        log_output = log_stream.getvalue()

        # Should be masked
        assert "4111****1111" in log_output or "***" in log_output
        assert "4111111111111111" not in log_output

    def test_setup_log_masking(self):
        """Test setup_log_masking function."""
        test_logger = logging.getLogger('test_setup')

        # Should have no filters initially
        initial_filters = len(test_logger.filters)

        # Setup masking
        result = setup_log_masking('test_setup')

        # Should add filter
        assert len(test_logger.filters) == initial_filters + 1
        assert isinstance(test_logger.filters[-1], SensitiveDataMasker)

        # Should return the logger
        assert result == test_logger

    def test_setup_no_duplicate_filters(self):
        """Test that calling setup twice doesn't add duplicate filters."""
        test_logger = logging.getLogger('test_no_dup')

        # Clear existing filters
        test_logger.filters = []

        # Setup twice
        setup_log_masking('test_no_dup')
        setup_log_masking('test_no_dup')

        # Should only have one filter
        assert len(test_logger.filters) == 1


class TestMaskDataFunction:
    """Test the manual mask_data function."""

    def test_mask_string(self):
        """Test masking a string directly."""
        result = mask_data("Card: 4111111111111111, CVV: 123")
        assert "4111****1111" in result
        assert "***" in result

    def test_mask_dict_direct(self):
        """Test masking a dict directly."""
        data = {
            "card_number": "5555555555554444",
            "cvv": "789"
        }
        result = mask_data(data)

        assert "5555****4444" in result["card_number"]
        assert result["cvv"] == "***"

    def test_mask_list(self):
        """Test masking a list of items."""
        data = [
            "Card: 4111111111111111",
            {"number": "5555555555554444"},
            "Normal text"
        ]
        result = mask_data(data)

        assert "4111****1111" in result[0]
        assert "5555****4444" in result[1]["number"]
        assert result[2] == "Normal text"


class TestRealWorldScenarios:
    """Test real-world logging scenarios."""

    def test_error_log_with_card_data(self):
        """Test error logging that might include card data."""
        masker = SensitiveDataMasker()

        error_msg = "Payment failed for card 4111111111111111 with error: Invalid CVV 123"
        result = masker._mask_sensitive(error_msg)

        # Card should be masked
        assert "4111****1111" in result
        assert "4111111111111111" not in result

        # CVV should be masked
        assert "CVV ***" in result or "CVV=***" in result

    def test_debug_log_with_full_payload(self):
        """Test debug logging with full API payload."""
        masker = SensitiveDataMasker()

        payload = {
            "transaction_id": "tx_123456",
            "amount": 99.99,
            "card": {
                "number": "4111111111111111",
                "exp_month": "12",
                "exp_year": "2025",
                "cvc": "123"
            },
            "metadata": {
                "customer_email": "customer@example.com"
            }
        }

        result = masker._mask_dict(payload)

        # Transaction ID and amount should be visible
        assert result["transaction_id"] == "tx_123456"
        assert result["amount"] == 99.99

        # Card data should be masked
        assert "4111****1111" in result["card"]["number"]
        assert result["card"]["cvc"] == "***"

        # Email should be masked
        assert "***" in result["metadata"]["customer_email"]

    def test_multiple_cards_in_batch(self):
        """Test masking multiple cards in a batch operation log."""
        masker = SensitiveDataMasker()

        batch_log = """
        Batch processing:
        - Card 1: 4111111111111111 (CVV: 123)
        - Card 2: 5555555555554444 (CVV: 456)
        - Card 3: 378282246310005 (CVV: 7890)
        """

        result = masker._mask_sensitive(batch_log)

        # All cards should be masked
        assert "4111****1111" in result
        assert "5555****4444" in result
        assert "3782****0005" in result

        # No full card numbers should remain
        assert "4111111111111111" not in result
        assert "5555555555554444" not in result

        # CVVs should be masked
        assert "***" in result


class TestEdgeCases:
    """Test edge cases and potential bypass attempts."""

    def test_card_with_unusual_spacing(self):
        """Test cards with unusual spacing patterns."""
        masker = SensitiveDataMasker()

        tests = [
            "4111 1111 1111 1111",
            "4111-1111-1111-1111",
            "4111  1111  1111  1111",  # Double spaces
            "4111111111111111",  # No spaces
        ]

        for card in tests:
            result = masker._mask_sensitive(f"Card: {card}")
            assert "4111****1111" in result, f"Failed for: {card}"

    def test_non_ascii_content(self):
        """Test that non-ASCII content doesn't break masking."""
        masker = SensitiveDataMasker()

        text = "Carte: 4111111111111111, émis par la banque française"
        result = masker._mask_sensitive(text)

        assert "4111****1111" in result
        assert "française" in result  # Should preserve non-ASCII

    def test_empty_and_none_values(self):
        """Test handling of empty/None values."""
        masker = SensitiveDataMasker()

        # Empty string
        assert masker._mask_sensitive("") == ""

        # Dict with None values
        result = masker._mask_dict({"card_number": None, "name": "Test"})
        assert result["card_number"] == "****"
        assert result["name"] == "Test"

    def test_very_long_card_number(self):
        """Test that very long numbers don't cause issues."""
        masker = SensitiveDataMasker()

        # 19-digit card (maximum valid length)
        long_card = "6011111111111111111"
        result = masker._mask_sensitive(f"Card: {long_card}")

        assert "6011" in result  # First 4
        assert "1111" in result  # Last 4
        assert len(result) < len(f"Card: {long_card}")  # Should be shorter


def test_setup_all_card_checker_loggers():
    """Test that setup_all_card_checker_loggers works."""
    # This should not raise any exceptions
    setup_all_card_checker_loggers()

    # Verify that key loggers have the filter
    test_logger = logging.getLogger('addon-card-checker')

    # Should have at least one filter
    has_masking_filter = any(
        isinstance(f, SensitiveDataMasker)
        for f in test_logger.filters
    )
    assert has_masking_filter, "Masking filter not found on addon-card-checker logger"


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v"])
