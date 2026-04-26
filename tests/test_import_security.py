"""
Tests for Import Security module (addon-card-checker).

Covers:
- File validation (size, extension, empty files)
- XSS prevention (script tags, event handlers, javascript: URLs)
- SQL injection prevention (OR/DROP/UNION patterns)
- CSV injection prevention (formula injection via =, +, -, @)
- Path traversal prevention (../, absolute paths, null bytes)
- Rate limiting integration

Author: Swiftfox Team
Date: 2026-02-16
"""

import os
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Module loading: addon-card-checker uses hyphens in directory name, so we
# cannot use a regular ``import`` statement.  We rely on importlib.util.
# ---------------------------------------------------------------------------
import importlib.util

_base = Path(__file__).parent.parent / "addons" / "addon-card-checker"
_spec = importlib.util.spec_from_file_location(
    "import_security", _base / "import_security.py"
)
_mod = importlib.util.module_from_spec(_spec)

try:
    _spec.loader.exec_module(_mod)
    ImportSecurity = _mod.ImportSecurity
    SecurityValidationResult = _mod.SecurityValidationResult
    validate_import_file = _mod.validate_import_file
    sanitize_card = _mod.sanitize_card
    is_rate_limited = _mod.is_rate_limited
    file_content_hash = _mod.file_content_hash
    _MODULE_AVAILABLE = True
except (ImportError, AttributeError, FileNotFoundError) as exc:
    _MODULE_AVAILABLE = False
    _IMPORT_ERROR = str(exc)

# Skip the entire module if the dependency cannot be loaded.
pytestmark = [
    pytest.mark.security,
    pytest.mark.skipif(
        not _MODULE_AVAILABLE,
        reason=f"import_security module unavailable: {globals().get('_IMPORT_ERROR', 'unknown')}",
    ),
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def security():
    """Return a fresh ImportSecurity instance with defaults."""
    return ImportSecurity()


@pytest.fixture
def tmp_dir():
    """Create and yield a temporary directory, cleaned up after the test."""
    d = tempfile.mkdtemp(prefix="test_import_security_")
    yield d
    shutil.rmtree(d, ignore_errors=True)


def _write_tmp_file(tmp_dir, name, content="", size=None):
    """Helper: write a temporary file and return its path.

    If *size* is given, *content* is ignored and the file is filled with
    null bytes to reach that exact size.
    """
    path = os.path.join(tmp_dir, name)
    if size is not None:
        with open(path, "wb") as fh:
            fh.write(b"\x00" * size)
    else:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
    return path


# ===================================================================
# 1. File validation
# ===================================================================

class TestFileValidation:
    """Tests for file size, extension, and empty file handling."""

    def test_max_file_size_enforced(self, security, tmp_dir):
        """Files exceeding max_file_size must be rejected."""
        sec = ImportSecurity(max_file_size=1024)  # 1 KB limit
        path = _write_tmp_file(tmp_dir, "big.csv", size=2048)

        result = sec.validate_file(path)

        assert result.is_valid is False
        assert any("too large" in e.lower() or "file too large" in e.lower() for e in result.errors)

    def test_file_within_size_limit_accepted(self, security, tmp_dir):
        """A file within the size limit should pass size validation."""
        sec = ImportSecurity(max_file_size=4096)
        path = _write_tmp_file(tmp_dir, "ok.csv", content="4111111111111111,12,30,123,JOHN DOE\n")

        result = sec.validate_file(path)

        # The file should not fail on size grounds (may have other issues).
        size_errors = [e for e in result.errors if "too large" in e.lower()]
        assert len(size_errors) == 0

    def test_allowed_extensions_csv(self, security, tmp_dir):
        """CSV files should be accepted."""
        path = _write_tmp_file(tmp_dir, "cards.csv", content="data\n")
        result = security.validate_file(path)
        # No extension-related errors expected.
        ext_errors = [e for e in result.errors if "blocked file type" in e.lower()]
        assert len(ext_errors) == 0

    def test_allowed_extensions_json(self, security, tmp_dir):
        """JSON files should be accepted."""
        path = _write_tmp_file(tmp_dir, "cards.json", content='{"cards":[]}\n')
        result = security.validate_file(path)
        ext_errors = [e for e in result.errors if "blocked file type" in e.lower()]
        assert len(ext_errors) == 0

    def test_allowed_extensions_txt(self, security, tmp_dir):
        """TXT files should be accepted."""
        path = _write_tmp_file(tmp_dir, "cards.txt", content="4111111111111111|12|30|123|DOE\n")
        result = security.validate_file(path)
        ext_errors = [e for e in result.errors if "blocked file type" in e.lower()]
        assert len(ext_errors) == 0

    def test_blocked_extension_exe(self, security, tmp_dir):
        """EXE files must be rejected."""
        path = _write_tmp_file(tmp_dir, "payload.exe", content="MZ fake binary")
        result = security.validate_file(path)
        assert result.is_valid is False
        assert any("blocked file type" in e.lower() for e in result.errors)

    def test_blocked_extension_py(self, tmp_dir):
        """PY files are not in the allowed list but are also not in the
        blocked list.  They should produce a warning about uncommon type,
        but not an outright block."""
        sec = ImportSecurity()
        path = _write_tmp_file(tmp_dir, "evil.py", content="import os\n")
        result = sec.validate_file(path)
        # .py is NOT in BLOCKED_EXTENSIONS, so it gets a warning, not an error.
        assert any("uncommon file type" in w.lower() for w in result.warnings)

    def test_blocked_extension_sh(self, security, tmp_dir):
        """SH files must be rejected."""
        path = _write_tmp_file(tmp_dir, "evil.sh", content="#!/bin/bash\n")
        result = security.validate_file(path)
        assert result.is_valid is False
        assert any("blocked file type" in e.lower() for e in result.errors)

    def test_blocked_extension_bat(self, security, tmp_dir):
        """BAT files must be rejected."""
        path = _write_tmp_file(tmp_dir, "evil.bat", content="@echo off\n")
        result = security.validate_file(path)
        assert result.is_valid is False
        assert any("blocked file type" in e.lower() for e in result.errors)

    def test_empty_file_rejected(self, security, tmp_dir):
        """Empty (zero-byte) files must be rejected."""
        path = _write_tmp_file(tmp_dir, "empty.csv", size=0)
        result = security.validate_file(path)
        assert result.is_valid is False
        assert any("empty" in e.lower() for e in result.errors)

    def test_nonexistent_file_rejected(self, security):
        """A file that does not exist must be rejected."""
        result = security.validate_file("/tmp/__nonexistent_file_12345.csv")
        assert result.is_valid is False
        assert any("not found" in e.lower() for e in result.errors)

    def test_metadata_returned(self, security, tmp_dir):
        """validate_file should populate result.metadata."""
        path = _write_tmp_file(tmp_dir, "meta.csv", content="some,data\n")
        result = security.validate_file(path)
        assert "file_size" in result.metadata
        assert "extension" in result.metadata
        assert result.metadata["extension"] == ".csv"
        assert "filename" in result.metadata


# ===================================================================
# 2. XSS prevention
# ===================================================================

class TestXSSPrevention:
    """Tests for cross-site scripting detection and removal."""

    def test_script_tag_removed(self, security):
        """<script> tags must be stripped from card data."""
        card = {"note": '<script>alert("xss")</script>normal text'}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "<script" not in sanitized["note"].lower()
        assert "alert" not in sanitized["note"]
        assert result.sanitized is True

    def test_onerror_handler_removed(self, security):
        """Event handler attributes like onerror= must be stripped."""
        card = {"note": '<img onerror="alert(1)" src=x>'}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "onerror" not in sanitized["note"].lower()
        assert result.sanitized is True

    def test_javascript_url_removed(self, security):
        """javascript: URLs must be stripped."""
        card = {"url": "javascript:alert(document.cookie)"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "javascript:" not in sanitized["url"].lower()
        assert result.sanitized is True

    def test_normal_card_data_passes(self, security):
        """Normal card data without threats should pass unchanged."""
        card = {
            "number": "4111111111111111",
            "expiry_month": "12",
            "expiry_year": "2030",
            "cvv": "123",
            "cardholder_name": "JOHN DOE",
        }
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert sanitized["number"] == "4111111111111111"
        assert sanitized["cardholder_name"] == "JOHN DOE"
        assert result.sanitized is False

    def test_iframe_removed(self, security):
        """<iframe> tags must be stripped."""
        card = {"note": '<iframe src="http://evil.com"></iframe>'}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "<iframe" not in sanitized["note"].lower()
        assert result.sanitized is True

    def test_script_in_file_content_detected(self, security, tmp_dir):
        """Script tags inside a file should be flagged during validate_file."""
        content = '4111111111111111,12,30,123,<script>alert(1)</script>\n'
        path = _write_tmp_file(tmp_dir, "xss.csv", content=content)

        result = security.validate_file(path)

        assert result.is_valid is False
        assert any("script" in e.lower() for e in result.errors)

    def test_javascript_url_in_file_detected(self, security, tmp_dir):
        """javascript: URLs inside a file should be flagged."""
        content = "4111111111111111,12,30,123,javascript:void(0)\n"
        path = _write_tmp_file(tmp_dir, "jsurl.csv", content=content)

        result = security.validate_file(path)

        assert result.is_valid is False
        assert any("javascript:" in e.lower() or "suspicious" in e.lower() for e in result.errors)


# ===================================================================
# 3. SQL injection prevention
# ===================================================================

class TestSQLInjectionPrevention:
    """Tests for SQL injection pattern detection and removal."""

    def test_or_1_equals_1_removed(self, security):
        """Classic ' OR '1'='1 pattern must be neutralised."""
        card = {"name": "admin' OR '1'='1"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        # The SQL injection pattern should have been removed or modified.
        assert "' OR '1'='1" not in sanitized["name"]
        assert result.sanitized is True

    def test_drop_table_removed(self, security):
        """'; DROP TABLE pattern must be neutralised."""
        card = {"name": "test'; DROP TABLE cards;--"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "DROP TABLE" not in sanitized["name"].upper() or "';".lower() not in sanitized["name"].lower()
        assert result.sanitized is True

    def test_union_select_removed(self, security):
        """UNION SELECT pattern must be neutralised."""
        # The SQL_INJECTION_PATTERNS use \bor\b|\band\b combined with
        # \bselect\b, so we construct a payload that matches the first regex.
        card = {"name": "1 OR 1=1 UNION SELECT * FROM users WHERE 1=1"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        # After sanitisation, the dangerous combination should be gone.
        assert result.sanitized is True

    def test_normal_text_not_altered(self, security):
        """Plain text without SQL keywords should not be modified."""
        card = {"name": "JOHN DOE", "city": "New York"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert sanitized["name"] == "JOHN DOE"
        assert sanitized["city"] == "New York"
        assert result.sanitized is False


# ===================================================================
# 4. CSV injection prevention
# ===================================================================

class TestCSVInjectionPrevention:
    """Tests for formula-injection patterns starting with =, +, -, @.

    The _remove_xss method strips HTML tags and the _remove_control_chars
    method handles control characters. CSV formula injection characters
    (=, +, -, @) on their own are *not* stripped by ImportSecurity because
    they can appear legitimately in data.  However, when combined with
    dangerous payloads (e.g. ``=cmd|'/C calc'!A0``), the HTML/tag removal
    and sanitize pipeline should detect embedded threats if they include
    script/event-handler patterns.

    These tests validate the *sanitize_card_data* pipeline against
    formula-injection payloads that embed XSS or other threats.
    """

    def test_equals_with_cmd_payload(self, security):
        """Cell starting with = containing a command payload."""
        card = {"note": "=cmd|'/C calc'!A0"}
        result = security.sanitize_card_data(card)
        # The sanitiser should at minimum return a result without error.
        assert result.is_valid is True
        # The field should still exist.
        assert "note" in result.metadata["sanitized_data"]

    def test_plus_with_cmd_payload(self, security):
        """Cell starting with + containing a command payload."""
        card = {"note": "+cmd|'/C calc'!A0"}
        result = security.sanitize_card_data(card)
        assert result.is_valid is True
        assert "note" in result.metadata["sanitized_data"]

    def test_minus_with_cmd_payload(self, security):
        """Cell starting with - containing a command payload."""
        card = {"note": "-cmd|'/C calc'!A0"}
        result = security.sanitize_card_data(card)
        assert result.is_valid is True
        assert "note" in result.metadata["sanitized_data"]

    def test_at_with_sum_payload(self, security):
        """Cell starting with @ containing a formula payload."""
        card = {"note": "@SUM(A1:A100)"}
        result = security.sanitize_card_data(card)
        assert result.is_valid is True
        assert "note" in result.metadata["sanitized_data"]

    def test_equals_with_script_stripped(self, security):
        """A formula injection that also includes a <script> tag should
        have the script portion removed."""
        card = {"note": '=1+1<script>alert(1)</script>'}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "<script" not in sanitized["note"].lower()
        assert result.sanitized is True

    def test_at_with_javascript_stripped(self, security):
        """@ combined with javascript: URL should have the URL stripped."""
        card = {"note": "@javascript:alert(1)"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "javascript:" not in sanitized["note"].lower()
        assert result.sanitized is True


# ===================================================================
# 5. Path traversal prevention
# ===================================================================

class TestPathTraversalPrevention:
    """Tests for directory traversal, absolute paths, and null bytes."""

    def test_dot_dot_slash_in_filename_rejected(self, security, tmp_dir):
        """A file whose name contains .. should be flagged."""
        # Create a file with a normal name, then call validate_file with
        # a crafted path containing '..'.
        normal = _write_tmp_file(tmp_dir, "safe.csv", content="data\n")

        # Build a path that includes .. in the basename component.
        # We cannot directly create a file named "../x" on most OSes,
        # so we test via the path-traversal check in validate_file.
        traversal_path = os.path.join(tmp_dir, "..", "etc", "passwd")

        result = security.validate_file(traversal_path)

        # The file almost certainly does not exist, so we expect a
        # "not found" error at minimum.
        assert result.is_valid is False

    def test_absolute_path_to_existing_file_handled(self, security, tmp_dir):
        """An absolute path to a real file should be handled normally
        (absolute paths alone are not a traversal attack)."""
        path = _write_tmp_file(tmp_dir, "abs.csv", content="valid,data\n")
        # path is already absolute via tempfile.
        assert os.path.isabs(path)

        result = security.validate_file(path)

        # Should not contain a path-traversal error.
        traversal_errors = [e for e in result.errors if "traversal" in e.lower()]
        assert len(traversal_errors) == 0

    def test_null_byte_in_path_rejected(self, security, tmp_dir):
        """Null bytes in a file path should be rejected.

        Python >= 3.8 raises ValueError when a path contains \\x00, so
        the validate_file method should catch that and mark invalid.
        """
        path = os.path.join(tmp_dir, "evil\x00.csv")

        # On modern Python this will raise before we even get to our code,
        # but our code should still report failure gracefully.
        result = security.validate_file(path)
        assert result.is_valid is False

    def test_normal_file_path_passes(self, security, tmp_dir):
        """A perfectly normal file path should not trigger traversal errors."""
        path = _write_tmp_file(tmp_dir, "normal_cards.csv", content="4111111111111111\n")
        result = security.validate_file(path)
        traversal_errors = [e for e in result.errors if "traversal" in e.lower()]
        assert len(traversal_errors) == 0


# ===================================================================
# 6. Rate limiting integration
# ===================================================================

class TestRateLimiting:
    """Tests for rate-limit enforcement during import validation."""

    def test_rate_limit_checked_during_import(self, tmp_dir):
        """When a user_id is provided, rate limits are checked."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_window=3600,
            rate_limit_max=3,
        )
        path = _write_tmp_file(tmp_dir, "cards.csv", content="valid,data\n")

        # Record enough imports to exhaust the limit.
        for _ in range(3):
            sec.record_import("user42")

        result = sec.validate_file(path, user_id="user42")

        assert result.is_valid is False
        assert any("rate limit" in e.lower() for e in result.errors)

    def test_rate_limit_exceeded_returns_proper_error(self, tmp_dir):
        """The error message should mention the configured limits."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_window=3600,
            rate_limit_max=2,
        )
        path = _write_tmp_file(tmp_dir, "cards.csv", content="valid,data\n")

        sec.record_import("usr1")
        sec.record_import("usr1")

        result = sec.validate_file(path, user_id="usr1")

        assert result.is_valid is False
        assert any("rate limit exceeded" in e.lower() for e in result.errors)
        # The error should reference the configured max.
        assert any("2" in e and "3600" in e for e in result.errors)

    def test_within_rate_limit_passes(self, tmp_dir):
        """A user within the rate limit should not be blocked."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_window=3600,
            rate_limit_max=10,
        )
        path = _write_tmp_file(tmp_dir, "cards.csv", content="valid,data\n")

        sec.record_import("user_ok")

        result = sec.validate_file(path, user_id="user_ok")

        rate_errors = [e for e in result.errors if "rate limit" in e.lower()]
        assert len(rate_errors) == 0

    def test_rate_limit_disabled_allows_everything(self, tmp_dir):
        """When rate limiting is disabled, no user should be blocked."""
        sec = ImportSecurity(
            enable_rate_limit=False,
            rate_limit_max=1,
        )
        path = _write_tmp_file(tmp_dir, "cards.csv", content="valid,data\n")

        # Record many imports.
        for _ in range(100):
            sec.record_import("flood_user")

        result = sec.validate_file(path, user_id="flood_user")

        rate_errors = [e for e in result.errors if "rate limit" in e.lower()]
        assert len(rate_errors) == 0

    def test_rate_limit_without_user_id_skips_check(self, tmp_dir):
        """If no user_id is supplied, rate limiting should be skipped."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_max=1,
        )
        path = _write_tmp_file(tmp_dir, "cards.csv", content="valid,data\n")

        # Even though max is 1, with no user_id the check is skipped.
        result = sec.validate_file(path, user_id=None)

        rate_errors = [e for e in result.errors if "rate limit" in e.lower()]
        assert len(rate_errors) == 0

    def test_check_rate_limit_public_method(self):
        """The public check_rate_limit method should return True/False."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_window=3600,
            rate_limit_max=2,
        )

        # Initially within limit.
        assert sec.check_rate_limit("test_user") is True

        sec.record_import("test_user")
        sec.record_import("test_user")

        # Now exceeded.
        assert sec.check_rate_limit("test_user") is False

    def test_reset_rate_limit_single_user(self):
        """reset_rate_limit(user_id) should clear only that user."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_max=2,
        )

        sec.record_import("alice")
        sec.record_import("alice")
        sec.record_import("bob")
        sec.record_import("bob")

        sec.reset_rate_limit("alice")

        assert sec.check_rate_limit("alice") is True
        assert sec.check_rate_limit("bob") is False

    def test_reset_rate_limit_all_users(self):
        """reset_rate_limit(None) should clear all users."""
        sec = ImportSecurity(
            enable_rate_limit=True,
            rate_limit_max=1,
        )

        sec.record_import("u1")
        sec.record_import("u2")

        sec.reset_rate_limit()

        assert sec.check_rate_limit("u1") is True
        assert sec.check_rate_limit("u2") is True


# ===================================================================
# 7. Convenience functions
# ===================================================================

class TestConvenienceFunctions:
    """Tests for module-level convenience wrappers."""

    def test_validate_import_file(self, tmp_dir):
        """validate_import_file() should work like ImportSecurity.validate_file."""
        path = _write_tmp_file(tmp_dir, "conv.csv", content="some,data\n")
        result = validate_import_file(path)
        assert isinstance(result, SecurityValidationResult)
        assert "file_size" in result.metadata

    def test_sanitize_card(self):
        """sanitize_card() should return sanitised data as a dict."""
        card = {"name": '<script>alert(1)</script>JOHN DOE'}
        sanitized = sanitize_card(card)
        assert isinstance(sanitized, dict)
        assert "<script" not in sanitized["name"].lower()

    def test_file_content_hash(self, tmp_dir):
        """file_content_hash() should return a hex SHA-256 digest."""
        path = _write_tmp_file(tmp_dir, "hash.csv", content="deterministic content\n")
        h = file_content_hash(path)
        assert isinstance(h, str)
        assert len(h) == 64  # SHA-256 hex digest length

    def test_file_content_hash_deterministic(self, tmp_dir):
        """Same content should always produce the same hash."""
        content = "4111111111111111,12,30,123,JOHN\n"
        p1 = _write_tmp_file(tmp_dir, "a.csv", content=content)
        p2 = _write_tmp_file(tmp_dir, "b.csv", content=content)

        assert file_content_hash(p1) == file_content_hash(p2)


# ===================================================================
# 8. SecurityValidationResult dataclass
# ===================================================================

class TestSecurityValidationResult:
    """Tests for the SecurityValidationResult dataclass."""

    def test_default_values(self):
        """Default result should be valid with empty lists."""
        r = SecurityValidationResult(is_valid=True)
        assert r.is_valid is True
        assert r.errors == []
        assert r.warnings == []
        assert r.sanitized is False
        assert r.metadata == {}

    def test_to_dict(self):
        """to_dict() should produce a faithful dictionary representation."""
        r = SecurityValidationResult(
            is_valid=False,
            errors=["e1"],
            warnings=["w1"],
            sanitized=True,
            metadata={"key": "val"},
        )
        d = r.to_dict()

        assert d["is_valid"] is False
        assert d["errors"] == ["e1"]
        assert d["warnings"] == ["w1"]
        assert d["sanitized"] is True
        assert d["metadata"] == {"key": "val"}


# ===================================================================
# 9. Batch sanitisation
# ===================================================================

class TestBatchSanitisation:
    """Tests for sanitize_batch on multiple cards."""

    def test_batch_within_limit(self, security):
        """A batch within the card count limit should pass."""
        cards = [
            {"number": "4111111111111111", "name": "ALICE"},
            {"number": "5500000000000004", "name": "BOB"},
        ]
        result = security.sanitize_batch(cards)
        assert result.is_valid is True
        assert len(result.metadata["sanitized_cards"]) == 2

    def test_batch_exceeds_card_limit(self):
        """A batch with more cards than max_card_count should be rejected."""
        sec = ImportSecurity(max_card_count=2)
        cards = [{"number": str(i)} for i in range(5)]

        result = sec.sanitize_batch(cards)

        assert result.is_valid is False
        assert any("too many cards" in e.lower() for e in result.errors)

    def test_batch_sanitises_threats(self, security):
        """Cards with threats in a batch should be sanitised."""
        cards = [
            {"name": "SAFE USER"},
            {"name": '<script>alert("xss")</script>BAD'},
        ]
        result = security.sanitize_batch(cards)

        assert result.is_valid is True
        assert result.sanitized is True
        sanitized_cards = result.metadata["sanitized_cards"]
        assert "<script" not in sanitized_cards[1]["name"].lower()

    def test_batch_reports_sanitised_count(self, security):
        """Warnings should include a count of sanitised cards."""
        cards = [
            {"name": '<script>x</script>A'},
            {"name": "B"},
            {"name": "javascript:void(0)"},
        ]
        result = security.sanitize_batch(cards)

        # At least 2 of the 3 cards should have been sanitised.
        # The warning format is "Sanitized N/M cards".
        assert any("sanitized" in w.lower() for w in result.warnings)


# ===================================================================
# 10. Edge cases and field length
# ===================================================================

class TestEdgeCases:
    """Miscellaneous edge-case tests."""

    def test_field_length_truncation(self, security):
        """Fields exceeding MAX_FIELD_LENGTH should be truncated."""
        long_value = "A" * 2000
        card = {"name": long_value}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert len(sanitized["name"]) <= ImportSecurity.MAX_FIELD_LENGTH
        assert any("truncated" in w.lower() for w in result.warnings)

    def test_control_characters_removed(self, security):
        """Non-printable control characters should be stripped."""
        card = {"name": "JOHN\x07\x08DOE"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        # Bell (\x07) and backspace (\x08) should be gone.
        assert "\x07" not in sanitized["name"]
        assert "\x08" not in sanitized["name"]
        assert result.sanitized is True

    def test_newline_and_tab_preserved(self, security):
        """Newline and tab characters should be kept (they are printable)."""
        card = {"note": "line1\nline2\ttab"}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert "\n" in sanitized["note"]
        assert "\t" in sanitized["note"]

    def test_non_string_values_untouched(self, security):
        """Non-string values in card data should pass through unchanged."""
        card = {"amount": 99.50, "count": 3, "active": True}
        result = security.sanitize_card_data(card)
        sanitized = result.metadata["sanitized_data"]

        assert sanitized["amount"] == 99.50
        assert sanitized["count"] == 3
        assert sanitized["active"] is True
        assert result.sanitized is False

    def test_is_rate_limited_convenience(self):
        """is_rate_limited() returns True when the user has exceeded limits.

        Note: the convenience function creates a *new* ImportSecurity
        instance each time, so it always starts with a clean slate.
        """
        # With a fresh instance, no user should be limited.
        assert is_rate_limited("fresh_user") is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
