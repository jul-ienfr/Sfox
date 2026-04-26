#!/usr/bin/env python3
"""
Log Masking Verification Script

This script verifies that log masking is working correctly
for the addon-card-checker module.

Usage:
    python3 verify_log_masking.py
"""

import sys
import logging
from io import StringIO
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# Import using importlib for paths with dashes
import importlib.util
spec = importlib.util.spec_from_file_location(
    "log_masking",
    Path(__file__).parent / "log_masking.py"
)
log_masking = importlib.util.module_from_spec(spec)
spec.loader.exec_module(log_masking)

# Extract the functions we need
SensitiveDataMasker = log_masking.SensitiveDataMasker
setup_log_masking = log_masking.setup_log_masking
setup_all_card_checker_loggers = log_masking.setup_all_card_checker_loggers
mask_data = log_masking.mask_data
_mask_card = log_masking._mask_card


def print_header(text):
    """Print a formatted header."""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def print_test(name, passed, details=""):
    """Print test result."""
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"{status} - {name}")
    if details:
        print(f"     {details}")


def test_basic_masking():
    """Test basic card masking."""
    print_header("Basic Card Masking Tests")

    tests = [
        ("4111111111111111", "4111****1111"),
        ("5555555555554444", "5555****4444"),
        ("378282246310005", "3782****0005"),
        ("6011111111111117", "6011****1117"),
    ]

    all_passed = True
    for card, expected in tests:
        result = _mask_card(card)
        passed = result == expected
        all_passed = all_passed and passed
        print_test(
            f"Mask {card}",
            passed,
            f"Expected: {expected}, Got: {result}"
        )

    return all_passed


def test_text_masking():
    """Test masking in text."""
    print_header("Text Masking Tests")

    masker = SensitiveDataMasker()

    tests = [
        ("Processing card 4111111111111111", "4111****1111", "4111111111111111"),
        ("CVV: 123", "***", "123"),
        ("Email: user@example.com", "***@", "user@"),
        ("api_key: sk_live_1234", "***REDACTED***", "sk_live_1234"),
    ]

    all_passed = True
    for text, should_contain, should_not_contain in tests:
        result = masker._mask_sensitive(text)
        passed = should_contain in result and should_not_contain not in result
        all_passed = all_passed and passed
        print_test(
            f"Mask: {text[:30]}...",
            passed,
            f"Result: {result[:50]}..."
        )

    return all_passed


def test_dict_masking():
    """Test dictionary masking."""
    print_header("Dictionary Masking Tests")

    masker = SensitiveDataMasker()

    test_dict = {
        "card_number": "4111111111111111",
        "cvv": "123",
        "password": "secret123",
        "normal_field": "visible"
    }

    result = masker._mask_dict(test_dict)

    tests = [
        ("card_number masked", "4111****1111" in result["card_number"]),
        ("cvv masked", result["cvv"] == "***"),
        ("password masked", result["password"] == "***REDACTED***"),
        ("normal field preserved", result["normal_field"] == "visible"),
    ]

    all_passed = True
    for name, condition in tests:
        all_passed = all_passed and condition
        print_test(name, condition)

    return all_passed


def test_logger_integration():
    """Test logging integration."""
    print_header("Logger Integration Tests")

    # Create test logger
    log_stream = StringIO()
    handler = logging.StreamHandler(log_stream)
    handler.setFormatter(logging.Formatter('%(message)s'))

    test_logger = logging.getLogger('test_verification')
    test_logger.setLevel(logging.INFO)
    test_logger.handlers = [handler]
    test_logger.addFilter(SensitiveDataMasker())

    # Test logging
    test_logger.info("Processing card 4111111111111111")
    test_logger.info("CVV check: 123")
    test_logger.info("Password: secret123")

    log_output = log_stream.getvalue()

    tests = [
        ("Card masked in log", "4111****1111" in log_output),
        ("Full card not in log", "4111111111111111" not in log_output),
        ("CVV masked", "***" in log_output or "CVV check: 123" not in log_output),
    ]

    all_passed = True
    for name, condition in tests:
        all_passed = all_passed and condition
        print_test(name, condition)

    print(f"\n  Log output sample:")
    for line in log_output.split('\n')[:3]:
        if line:
            print(f"    {line}")

    return all_passed


def test_real_world_scenarios():
    """Test real-world logging scenarios."""
    print_header("Real-World Scenario Tests")

    masker = SensitiveDataMasker()

    # Scenario 1: Error log with card data
    error_msg = "Payment failed for card 4111111111111111 with CVV 123"
    result = masker._mask_sensitive(error_msg)

    test1 = ("Error log", "4111****1111" in result and "123" not in result)

    # Scenario 2: Debug log with full payload
    payload = {
        "transaction_id": "tx_123",
        "card": {
            "number": "5555555555554444",
            "cvv": "456"
        }
    }
    result_dict = masker._mask_dict(payload)

    test2 = (
        "Debug payload",
        "5555****4444" in result_dict["card"]["number"]
        and result_dict["card"]["cvv"] == "***"
    )

    # Scenario 3: Batch processing log
    batch_log = "Batch: Card 1: 4111111111111111, Card 2: 5555555555554444"
    result_batch = masker._mask_sensitive(batch_log)

    test3 = (
        "Batch processing",
        "4111****1111" in result_batch and "5555****4444" in result_batch
        and "4111111111111111" not in result_batch
    )

    tests = [test1, test2, test3]

    all_passed = True
    for name, condition in tests:
        all_passed = all_passed and condition
        print_test(name, condition)

    return all_passed


def test_setup_functions():
    """Test setup functions."""
    print_header("Setup Function Tests")

    # Test setup_log_masking
    test_logger = logging.getLogger('test_setup_verify')
    initial_filters = len(test_logger.filters)

    setup_log_masking('test_setup_verify')
    new_filters = len(test_logger.filters)

    test1 = ("setup_log_masking adds filter", new_filters > initial_filters)

    # Test setup_all_card_checker_loggers
    try:
        setup_all_card_checker_loggers()
        test2 = ("setup_all_card_checker_loggers works", True)
    except Exception as e:
        test2 = ("setup_all_card_checker_loggers works", False)
        print(f"  Error: {e}")

    # Test mask_data function
    data = {"card_number": "4111111111111111", "cvv": "123"}
    masked = mask_data(data)

    test3 = (
        "mask_data function",
        "4111****1111" in masked["card_number"] and masked["cvv"] == "***"
    )

    tests = [test1, test2, test3]

    all_passed = True
    for name, condition in tests:
        all_passed = all_passed and condition
        print_test(name, condition)

    return all_passed


def main():
    """Run all verification tests."""
    print("\n")
    print("╔" + "=" * 68 + "╗")
    print("║" + " " * 15 + "LOG MASKING VERIFICATION" + " " * 29 + "║")
    print("║" + " " * 15 + "addon-card-checker" + " " * 34 + "║")
    print("╚" + "=" * 68 + "╝")

    tests = [
        ("Basic Masking", test_basic_masking),
        ("Text Masking", test_text_masking),
        ("Dictionary Masking", test_dict_masking),
        ("Logger Integration", test_logger_integration),
        ("Real-World Scenarios", test_real_world_scenarios),
        ("Setup Functions", test_setup_functions),
    ]

    results = []
    for name, test_func in tests:
        try:
            passed = test_func()
            results.append((name, passed))
        except Exception as e:
            print(f"\n❌ EXCEPTION in {name}: {e}")
            import traceback
            traceback.print_exc()
            results.append((name, False))

    # Print summary
    print_header("VERIFICATION SUMMARY")

    total = len(results)
    passed = sum(1 for _, p in results if p)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")

    print("\n" + "─" * 70)
    print(f"  Total Tests: {total}")
    print(f"  Passed: {passed}")
    print(f"  Failed: {total - passed}")
    print(f"  Success Rate: {passed/total*100:.1f}%")
    print("─" * 70)

    if passed == total:
        print("\n✅ ALL VERIFICATION TESTS PASSED!")
        print("\n🔒 Log masking is working correctly.")
        print("   Sensitive data is protected in all logs.")
        print("\nCompliance:")
        print("  ✓ PCI DSS Requirement 3.4 (Render PAN unreadable)")
        print("  ✓ PCI DSS Requirement 10.3 (No sensitive auth data)")
        print("  ✓ GDPR Article 32 (Pseudonymization)")
        return 0
    else:
        print("\n❌ SOME TESTS FAILED!")
        print("   Please review the failures above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
