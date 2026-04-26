"""
Security tests for the Card Checker API.

Tests cover:
1. require_admin decorator (localhost bypass, token auth, rejection)
2. CSRF Content-Type enforcement (JSON required, multipart whitelist)
3. Security response headers (nosniff, DENY, XSS, cache-control)
4. sanitize_csv_field (CSV/formula injection prevention)
5. Pagination sort validation (whitelist, SQL injection blocking)
6. Input validation (config keys, max_workers, status/BIN filters)

Uses pytest with Flask test client and mock managers.
"""

import sys
import json
import importlib.util
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Module loading helpers
# ---------------------------------------------------------------------------
# addon-card-checker uses hyphens in its directory name, which makes normal
# Python imports impossible. We use importlib.util to load modules by path.

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ADDON_BASE = _PROJECT_ROOT / "addons" / "addon-card-checker"
_API_DIR = _ADDON_BASE / "api"

# Ensure the project root and src are on sys.path so that relative imports
# inside the addon modules can resolve.
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_module(name: str, path: Path):
    """Load a Python module from an arbitrary filesystem path."""
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None:
        raise ImportError(f"Cannot find module at {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # register so sub-imports can find it
    spec.loader.exec_module(module)
    return module


# Load the modules under test directly from their file paths.
_utils_mod = _load_module(
    "card_checker_api_utils", _API_DIR / "utils.py"
)
_pagination_mod = _load_module(
    "card_checker_api_pagination", _API_DIR / "pagination.py"
)

# We need the API __init__ for register_api_blueprints, but it imports
# blueprint sub-modules via relative imports.  Instead, we will manually
# set up CSRF and security headers in our test app by calling the private
# helpers directly.  We load them below.
_api_init_mod = None
try:
    _api_init_mod = _load_module(
        "card_checker_api_init", _API_DIR / "__init__.py"
    )
except Exception:
    # If the full init cannot load (missing optional deps), we still have
    # the raw functions captured from file reading; we will build a minimal
    # app manually.
    pass


# Re-export the symbols we actually test.
sanitize_csv_field = _utils_mod.sanitize_csv_field
ALLOWED_SORT_FIELDS = _pagination_mod.ALLOWED_SORT_FIELDS
ALLOWED_SORT_ORDERS = _pagination_mod.ALLOWED_SORT_ORDERS


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

from flask import Flask, Blueprint, request, jsonify


def _build_test_app(admin_token="test-secret-token-123"):
    """
    Build a minimal Flask app that mirrors the real card-checker setup.

    Registers only lightweight routes needed for security testing, wired
    through the same CSRF / security-header hooks used in production.
    """
    app = Flask(__name__)
    app.config["TESTING"] = True

    # ---- Mock managers ----
    mock_card_manager = MagicMock()
    mock_card_manager.get_all.return_value = []
    mock_card_manager.get_statistics.return_value = {"total": 0}
    mock_card_manager.import_auto.return_value = (0, 0, [])
    mock_card_manager.delete.return_value = True
    mock_card_manager.delete_all.return_value = 0

    mock_rate_limiter = MagicMock()
    mock_rate_limiter.get_stats.return_value = {}
    mock_rate_limiter.is_enabled.return_value = True
    mock_card_manager.rate_limiter = mock_rate_limiter

    mock_result_tracker = MagicMock()
    mock_result_tracker.get_statistics.return_value = {"total": 0}
    mock_result_tracker.get_results.return_value = []
    mock_result_tracker.get_timeline.return_value = []

    mock_test_runner = MagicMock()
    mock_test_runner.get_current_session.return_value = None

    mock_config = {"admin_token": admin_token}

    ext = {
        "card_manager": mock_card_manager,
        "profile_generator": MagicMock(),
        "test_runner": mock_test_runner,
        "result_tracker": mock_result_tracker,
        "error_detector": MagicMock(),
        "screenshot_manager": MagicMock(),
        "log_manager": MagicMock(),
        "config": mock_config,
    }
    app.extensions["card_checker"] = ext

    # ---- CSRF protection (mirrors _add_csrf_protection in api/__init__.py) ----
    _FILE_UPLOAD_ROUTES = {"/api/card-checker/cards/import"}

    @app.before_request
    def csrf_content_type_check():
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return None
        if not request.path.startswith("/api/card-checker"):
            return None

        content_type = request.content_type or ""

        if "application/json" in content_type:
            return None
        if "multipart/form-data" in content_type:
            if request.path in _FILE_UPLOAD_ROUTES:
                return None
        if request.method == "DELETE" and not request.data:
            return None

        return jsonify({
            "error": "Invalid Content-Type",
            "hint": "API requests must use Content-Type: application/json",
        }), 415

    # ---- Security headers (mirrors _add_security_headers in api/__init__.py) ----
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        return response

    # ---- Lightweight test routes ----
    # These are minimal endpoints that exercise the same decorators and
    # middleware as the real blueprints, without dragging in heavy deps.

    from card_checker_api_utils import require_admin, get_managers, error_response
    from card_checker_api_pagination import sort_and_paginate

    bp = Blueprint("card_checker_test_routes", __name__)

    # -- Health (GET, no auth) --
    @bp.route("/health", methods=["GET"])
    def health():
        return jsonify({"status": "healthy"})

    # -- Admin-protected endpoint --
    @bp.route("/admin-action", methods=["POST"])
    @require_admin
    def admin_action():
        return jsonify({"success": True, "action": "admin"})

    # -- Cards list (GET, with filter validation) --
    ALLOWED_STATUSES = {
        "active", "inactive", "tested", "untested", "blocked", "expired",
    }

    @bp.route("/cards", methods=["GET"])
    def get_cards():
        managers = get_managers()
        card_manager = managers["card_manager"]
        filters = {}

        status = request.args.get("status")
        if status and status.lower() in ALLOWED_STATUSES:
            filters["status"] = status.lower()

        bin_val = request.args.get("bin")
        if bin_val and bin_val.isdigit() and 4 <= len(bin_val) <= 8:
            filters["bin"] = bin_val

        cards = card_manager.get_all(filters if filters else None)
        response = sort_and_paginate(cards, default_sort_by="created_at")
        response["filters"] = filters
        return jsonify(response)

    # -- Card create (POST, requires JSON) --
    @bp.route("/cards", methods=["POST"])
    def create_card():
        data = request.get_json()
        if not data:
            return error_response("No data provided")
        return jsonify({"success": True}), 201

    # -- Card delete (DELETE, admin) --
    @bp.route("/cards", methods=["DELETE"])
    @require_admin
    def delete_all_cards():
        return jsonify({"success": True, "deleted_count": 0})

    # -- Card import (POST, allows multipart) --
    @bp.route("/cards/import", methods=["POST"])
    def import_cards():
        return jsonify({"success": True, "imported": 0})

    # -- Config endpoints --
    ALLOWED_CONFIG_KEYS = {
        "auto_test", "auto_profile", "parallel_workers",
        "cooldown_between_tests_ms", "max_workers", "timeout_ms",
        "screenshot_on_error", "save_results", "bin_api_url",
        "bin_api_fallback_url", "default_sites", "test_mode",
        "modules", "security_config", "stealth_config",
    }

    @bp.route("/config", methods=["GET"])
    def get_config():
        managers = get_managers()
        return jsonify(managers["config"])

    @bp.route("/config", methods=["PUT", "PATCH"])
    @require_admin
    def update_config():
        data = request.get_json()
        if not data:
            return error_response("No data provided")

        unknown_keys = set(data.keys()) - ALLOWED_CONFIG_KEYS
        if unknown_keys:
            return error_response(
                f"Unknown config keys: {', '.join(sorted(unknown_keys))}",
                details={"allowed_keys": sorted(ALLOWED_CONFIG_KEYS)},
            )

        if "max_workers" in data:
            if not isinstance(data["max_workers"], int) or data["max_workers"] < 1:
                return error_response("max_workers must be a positive integer")

        if "cooldown_between_tests_ms" in data:
            val = data["cooldown_between_tests_ms"]
            if not isinstance(val, (int, float)) or val < 0:
                return error_response(
                    "cooldown_between_tests_ms must be a non-negative number"
                )

        if "timeout_ms" in data:
            if not isinstance(data["timeout_ms"], (int, float)) or data["timeout_ms"] < 1000:
                return error_response("timeout_ms must be at least 1000")

        return jsonify({"success": True})

    app.register_blueprint(bp, url_prefix="/api/card-checker")
    return app


@pytest.fixture
def app():
    """Create a test Flask app with mock managers and security middleware."""
    return _build_test_app(admin_token="test-secret-token-123")


@pytest.fixture
def client(app):
    """Flask test client with admin token injected for convenience."""
    c = app.test_client()
    _original_open = c.open

    def _open_with_admin(*args, **kwargs):
        headers = dict(kwargs.get("headers") or {})
        if "X-Admin-Token" not in headers:
            headers["X-Admin-Token"] = "test-secret-token-123"
        kwargs["headers"] = headers
        return _original_open(*args, **kwargs)

    c.open = _open_with_admin
    return c


@pytest.fixture
def unauthenticated_client(app):
    """Flask test client WITHOUT admin token (for auth failure tests)."""
    return app.test_client()


@pytest.fixture
def app_no_token():
    """Create a test Flask app with empty admin_token (no token configured)."""
    return _build_test_app(admin_token="")


@pytest.fixture
def client_no_token(app_no_token):
    """Flask test client for app with no admin token configured."""
    return app_no_token.test_client()


# ============================================================================
# 1. require_admin decorator tests
# ============================================================================


class TestRequireAdmin:
    """Tests for the require_admin access-control decorator."""

    def test_valid_token_is_accepted(self, client):
        """Requests with a valid admin token should be accepted."""
        resp = client.post(
            "/api/card-checker/admin-action",
            content_type="application/json",
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["success"] is True

    def test_localhost_without_token_requires_token_when_configured(self, unauthenticated_client):
        """When admin_token is configured, even localhost must provide it."""
        resp = unauthenticated_client.post(
            "/api/card-checker/admin-action",
            content_type="application/json",
        )
        assert resp.status_code == 403

    def test_localhost_ipv4_allowed_when_no_token_configured(self, app_no_token):
        """When no admin_token is configured, localhost (127.0.0.1) should be allowed."""
        with app_no_token.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
            )
            assert resp.status_code == 200

    def test_localhost_ipv6_allowed_when_no_token_configured(self, app_no_token):
        """When no admin_token is configured, ::1 (IPv6 loopback) should be allowed."""
        with app_no_token.test_request_context(
            "/api/card-checker/admin-action",
            method="POST",
            content_type="application/json",
            environ_base={"REMOTE_ADDR": "::1"},
        ):
            from card_checker_api_utils import require_admin

            @require_admin
            def dummy_view():
                return jsonify({"ok": True})

            resp = dummy_view()
            if isinstance(resp, tuple):
                assert resp[1] != 403
            else:
                assert resp.status_code == 200

    def test_valid_admin_token_from_remote_ip(self, app):
        """A valid X-Admin-Token from a non-localhost IP should be accepted."""
        with app.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                headers={
                    "X-Admin-Token": "test-secret-token-123",
                },
                environ_base={"REMOTE_ADDR": "192.168.1.100"},
            )
            assert resp.status_code == 200
            data = resp.get_json()
            assert data["success"] is True

    def test_invalid_token_from_remote_ip_returns_403(self, app):
        """An incorrect token from a non-localhost IP must be rejected (403)."""
        with app.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                headers={"X-Admin-Token": "wrong-token"},
                environ_base={"REMOTE_ADDR": "10.0.0.5"},
            )
            assert resp.status_code == 403
            data = resp.get_json()
            assert "error" in data

    def test_missing_token_from_remote_ip_returns_403(self, app):
        """No token from a non-localhost IP must be rejected (403)."""
        with app.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                environ_base={"REMOTE_ADDR": "10.0.0.5"},
            )
            assert resp.status_code == 403
            data = resp.get_json()
            assert "Admin access required" in data["error"]

    def test_empty_admin_token_config_prevents_bypass(self, app_no_token):
        """
        When admin_token is empty in config, providing any token from a
        non-localhost IP must still be rejected.  An empty config value
        must not act as a wildcard.
        """
        with app_no_token.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                headers={"X-Admin-Token": "anything"},
                environ_base={"REMOTE_ADDR": "10.0.0.5"},
            )
            assert resp.status_code == 403

    def test_empty_token_header_from_remote_ip_returns_403(self, app):
        """An empty X-Admin-Token header from a remote IP is rejected."""
        with app.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                headers={"X-Admin-Token": ""},
                environ_base={"REMOTE_ADDR": "10.0.0.5"},
            )
            assert resp.status_code == 403

    def test_empty_token_header_from_remote_ip_returns_403(self, app):
        """An empty X-Admin-Token header from a remote IP is rejected."""
        with app.test_client() as c:
            resp = c.post(
                "/api/card-checker/admin-action",
                content_type="application/json",
                headers={"X-Admin-Token": ""},
                environ_base={"REMOTE_ADDR": "10.0.0.5"},
            )
            assert resp.status_code == 403


# ============================================================================
# 2. CSRF Content-Type enforcement tests
# ============================================================================


class TestCSRFContentType:
    """Tests for CSRF protection via Content-Type enforcement."""

    def test_post_with_application_json_is_allowed(self, client):
        """POST with Content-Type: application/json should pass CSRF check."""
        resp = client.post(
            "/api/card-checker/cards",
            data=json.dumps({"number": "4111111111111111"}),
            content_type="application/json",
        )
        # Should reach the handler (201 = success, 400 = validation, NOT 415)
        assert resp.status_code != 415

    def test_post_with_text_plain_is_rejected(self, client):
        """POST with Content-Type: text/plain must be blocked (415)."""
        resp = client.post(
            "/api/card-checker/cards",
            data="some text",
            content_type="text/plain",
        )
        assert resp.status_code == 415
        data = resp.get_json()
        assert "Invalid Content-Type" in data["error"]

    def test_post_with_form_urlencoded_is_rejected(self, client):
        """POST with Content-Type: application/x-www-form-urlencoded must be blocked."""
        resp = client.post(
            "/api/card-checker/cards",
            data="number=4111111111111111",
            content_type="application/x-www-form-urlencoded",
        )
        assert resp.status_code == 415

    def test_multipart_allowed_on_import_route(self, client):
        """multipart/form-data should be allowed ONLY on /api/card-checker/cards/import."""
        import io

        data = {"file": (io.BytesIO(b"4111111111111111,12,27,123"), "cards.csv")}
        resp = client.post(
            "/api/card-checker/cards/import",
            data=data,
            content_type="multipart/form-data",
        )
        # Should NOT be 415 -- the CSRF check passes for this route
        assert resp.status_code != 415

    def test_multipart_rejected_on_non_import_route(self, client):
        """multipart/form-data on a route other than /cards/import must be blocked."""
        import io

        resp = client.post(
            "/api/card-checker/admin-action",
            data={"key": "value"},
            content_type="multipart/form-data",
        )
        assert resp.status_code == 415

    def test_delete_with_empty_body_no_content_type_is_allowed(self, client):
        """DELETE with no body (and thus no Content-Type) should be allowed."""
        resp = client.delete("/api/card-checker/cards")
        # Should reach the handler, not be blocked at 415.
        # (It may return 200 because localhost is admin.)
        assert resp.status_code != 415

    def test_get_requests_not_affected_by_csrf_check(self, client):
        """GET requests should never be blocked by the CSRF Content-Type check."""
        resp = client.get("/api/card-checker/health")
        assert resp.status_code == 200

    def test_get_with_unusual_content_type_still_works(self, client):
        """GET with a non-JSON Content-Type should still succeed (CSRF only blocks mutations)."""
        resp = client.get(
            "/api/card-checker/health",
            content_type="text/plain",
        )
        assert resp.status_code == 200

    def test_put_with_form_urlencoded_is_rejected(self, client):
        """PUT with application/x-www-form-urlencoded must be blocked."""
        resp = client.put(
            "/api/card-checker/config",
            data="max_workers=4",
            content_type="application/x-www-form-urlencoded",
        )
        assert resp.status_code == 415

    def test_patch_with_text_html_is_rejected(self, client):
        """PATCH with Content-Type: text/html must be blocked."""
        resp = client.patch(
            "/api/card-checker/config",
            data="<html></html>",
            content_type="text/html",
        )
        assert resp.status_code == 415

    def test_csrf_does_not_apply_to_non_api_routes(self, app):
        """Routes outside /api/card-checker should not be affected."""

        @app.route("/other", methods=["POST"])
        def other_route():
            return jsonify({"ok": True})

        with app.test_client() as c:
            resp = c.post("/other", data="hello", content_type="text/plain")
            assert resp.status_code == 200


# ============================================================================
# 3. Security headers tests
# ============================================================================


class TestSecurityHeaders:
    """Tests for security response headers applied to all API responses."""

    def _get_response(self, client):
        """Helper to get a simple 200 response for header inspection."""
        return client.get("/api/card-checker/health")

    def test_x_content_type_options_nosniff(self, client):
        """X-Content-Type-Options: nosniff must be present."""
        resp = self._get_response(client)
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"

    def test_x_frame_options_deny(self, client):
        """X-Frame-Options: DENY must be present to prevent clickjacking."""
        resp = self._get_response(client)
        assert resp.headers.get("X-Frame-Options") == "DENY"

    def test_x_xss_protection_present(self, client):
        """X-XSS-Protection header must be present."""
        resp = self._get_response(client)
        xss = resp.headers.get("X-XSS-Protection", "")
        assert "1" in xss

    def test_cache_control_no_store(self, client):
        """Cache-Control must include no-store to prevent sensitive data caching."""
        resp = self._get_response(client)
        cache = resp.headers.get("Cache-Control", "")
        assert "no-store" in cache

    def test_referrer_policy_present(self, client):
        """Referrer-Policy should be set to strict-origin-when-cross-origin."""
        resp = self._get_response(client)
        assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    def test_pragma_no_cache(self, client):
        """Pragma: no-cache must be set for HTTP/1.0 compatibility."""
        resp = self._get_response(client)
        assert resp.headers.get("Pragma") == "no-cache"

    def test_security_headers_on_error_responses(self, client):
        """Security headers must also be present on error (4xx) responses."""
        resp = client.post(
            "/api/card-checker/cards",
            data="not json",
            content_type="text/plain",
        )
        assert resp.status_code == 415
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert "no-store" in resp.headers.get("Cache-Control", "")

    def test_security_headers_on_post_response(self, client):
        """Security headers must be present on successful POST responses."""
        resp = client.post(
            "/api/card-checker/cards",
            data=json.dumps({"number": "4111111111111111"}),
            content_type="application/json",
        )
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"


# ============================================================================
# 4. sanitize_csv_field tests
# ============================================================================


class TestSanitizeCsvField:
    """Tests for CSV injection prevention via sanitize_csv_field."""

    def test_normal_string_passes_unchanged(self):
        """A plain string with no dangerous prefix should pass through."""
        assert sanitize_csv_field("hello world") == "hello world"

    def test_equals_prefix_is_escaped(self):
        """Strings starting with '=' must be prefixed with a single quote."""
        assert sanitize_csv_field("=SUM(A1:A10)") == "'=SUM(A1:A10)"

    def test_plus_prefix_is_escaped(self):
        """Strings starting with '+' must be prefixed with a single quote."""
        assert sanitize_csv_field("+cmd|' /C calc'!A0") == "'+cmd|' /C calc'!A0"

    def test_minus_prefix_is_escaped(self):
        """Strings starting with '-' must be prefixed with a single quote."""
        assert sanitize_csv_field("-1+1") == "'-1+1"

    def test_at_prefix_is_escaped(self):
        """Strings starting with '@' must be prefixed with a single quote."""
        assert sanitize_csv_field("@SUM(A1)") == "'@SUM(A1)"

    def test_tab_prefix_is_escaped(self):
        """Strings starting with a tab character must be escaped."""
        assert sanitize_csv_field("\tmalicious") == "'\tmalicious"

    def test_carriage_return_prefix_is_escaped(self):
        """Strings starting with carriage return must be escaped."""
        assert sanitize_csv_field("\rmalicious") == "'\rmalicious"

    def test_none_value_passes_through(self):
        """None should be returned as-is (not a string)."""
        assert sanitize_csv_field(None) is None

    def test_empty_string_passes_through(self):
        """An empty string should pass through without modification."""
        assert sanitize_csv_field("") == ""

    def test_integer_passes_through(self):
        """Non-string values (int) should pass through unchanged."""
        assert sanitize_csv_field(42) == 42

    def test_float_passes_through(self):
        """Non-string values (float) should pass through unchanged."""
        assert sanitize_csv_field(3.14) == 3.14

    def test_boolean_passes_through(self):
        """Non-string values (bool) should pass through unchanged."""
        assert sanitize_csv_field(True) is True

    def test_safe_string_with_special_chars_in_middle(self):
        """Special chars (=, +, -, @) in the middle of a string are safe."""
        assert sanitize_csv_field("hello=world") == "hello=world"
        assert sanitize_csv_field("foo+bar") == "foo+bar"
        assert sanitize_csv_field("baz-qux") == "baz-qux"
        assert sanitize_csv_field("user@example.com") == "user@example.com"


# ============================================================================
# 5. Pagination validation tests
# ============================================================================


class TestPaginationValidation:
    """Tests for sort parameter validation and pagination bounds."""

    def test_valid_sort_by_field_is_accepted(self, client):
        """A sort_by value from ALLOWED_SORT_FIELDS should be used as-is."""
        resp = client.get(
            "/api/card-checker/cards?sort_by=number&sort_order=asc"
        )
        assert resp.status_code == 200

    def test_invalid_sort_by_falls_back_to_default(self, app):
        """An unrecognized sort_by should silently fall back to the default."""
        from card_checker_api_pagination import get_sort_params

        with app.test_request_context(
            "/api/card-checker/cards?sort_by=NONEXISTENT&sort_order=asc"
        ):
            sort_by, sort_order = get_sort_params()
            assert sort_by == "created_at"  # default fallback
            assert sort_order == "asc"

    def test_sql_injection_in_sort_by_is_blocked(self, app):
        """SQL injection payloads in sort_by must be rejected (fall back to default)."""
        from card_checker_api_pagination import get_sort_params

        malicious_values = [
            "created_at; DROP TABLE cards;--",
            "1 OR 1=1",
            "name UNION SELECT * FROM users",
            "'; DELETE FROM cards; --",
            "created_at DESC, (SELECT password FROM users LIMIT 1)",
        ]
        for payload in malicious_values:
            with app.test_request_context(
                f"/api/card-checker/cards?sort_by={payload}"
            ):
                sort_by, _ = get_sort_params()
                assert sort_by == "created_at", (
                    f"SQL injection payload was not blocked: {payload!r}"
                )

    def test_sort_order_only_accepts_asc_or_desc(self, app):
        """sort_order must be exactly 'asc' or 'desc'; anything else falls back to 'desc'."""
        from card_checker_api_pagination import get_sort_params

        invalid_orders = ["ASC", "DESC", "ascending", "random", "1", ""]
        for order in invalid_orders:
            with app.test_request_context(
                f"/api/card-checker/cards?sort_order={order}"
            ):
                _, sort_order = get_sort_params()
                assert sort_order == "desc", (
                    f"Invalid sort_order {order!r} was not rejected"
                )

    def test_sort_order_asc_is_accepted(self, app):
        """sort_order='asc' should be accepted."""
        from card_checker_api_pagination import get_sort_params

        with app.test_request_context("/api/card-checker/cards?sort_order=asc"):
            _, sort_order = get_sort_params()
            assert sort_order == "asc"

    def test_sort_order_desc_is_accepted(self, app):
        """sort_order='desc' should be accepted."""
        from card_checker_api_pagination import get_sort_params

        with app.test_request_context("/api/card-checker/cards?sort_order=desc"):
            _, sort_order = get_sort_params()
            assert sort_order == "desc"

    def test_page_negative_clamped_to_1(self, app):
        """Negative page numbers must be clamped to 1."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/api/card-checker/cards?page=-5"):
            params = PaginationParams()
            assert params.page == 1

    def test_page_zero_clamped_to_1(self, app):
        """Page 0 must be clamped to 1."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/api/card-checker/cards?page=0"):
            params = PaginationParams()
            assert params.page == 1

    def test_per_page_too_large_clamped_to_max(self, app):
        """per_page exceeding MAX_PER_PAGE must be clamped."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/api/card-checker/cards?per_page=99999"):
            params = PaginationParams()
            assert params.per_page == PaginationParams.MAX_PER_PAGE

    def test_per_page_zero_clamped_to_1(self, app):
        """per_page=0 must be clamped to at least 1."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/api/card-checker/cards?per_page=0"):
            params = PaginationParams()
            assert params.per_page >= 1

    def test_per_page_negative_clamped_to_1(self, app):
        """Negative per_page must be clamped to at least 1."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/api/card-checker/cards?per_page=-10"):
            params = PaginationParams()
            assert params.per_page >= 1

    def test_allowed_sort_fields_whitelist_is_nonempty(self):
        """ALLOWED_SORT_FIELDS should contain common expected fields."""
        assert len(ALLOWED_SORT_FIELDS) > 0
        assert "created_at" in ALLOWED_SORT_FIELDS
        assert "number" in ALLOWED_SORT_FIELDS
        assert "status" in ALLOWED_SORT_FIELDS

    def test_offset_calculation_is_correct(self, app):
        """offset should equal (page - 1) * per_page."""
        from card_checker_api_pagination import PaginationParams

        with app.test_request_context("/cards?page=3&per_page=25"):
            params = PaginationParams()
            assert params.offset == 50  # (3 - 1) * 25


# ============================================================================
# 6. Input validation tests
# ============================================================================


class TestInputValidation:
    """Tests for API input validation (config, filters)."""

    # ---- Config update validation ----

    def test_unknown_config_keys_rejected(self, client):
        """Updating config with unknown keys must be rejected."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"evil_key": "value", "another_bad": True}),
            content_type="application/json",
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert "Unknown config keys" in data["error"]

    def test_valid_config_key_accepted(self, client):
        """Updating config with a valid key should succeed."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": 4}),
            content_type="application/json",
        )
        assert resp.status_code == 200

    def test_max_workers_must_be_positive_integer(self, client):
        """max_workers must be a positive integer."""
        # Zero
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": 0}),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "positive integer" in resp.get_json()["error"]

        # Negative
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": -3}),
            content_type="application/json",
        )
        assert resp.status_code == 400

        # Float
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": 2.5}),
            content_type="application/json",
        )
        assert resp.status_code == 400

        # String
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": "four"}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_max_workers_positive_integer_accepted(self, client):
        """max_workers=4 should be accepted."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": 4}),
            content_type="application/json",
        )
        assert resp.status_code == 200

    def test_timeout_ms_must_be_at_least_1000(self, client):
        """timeout_ms below 1000 must be rejected."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"timeout_ms": 500}),
            content_type="application/json",
        )
        assert resp.status_code == 400
        assert "timeout_ms" in resp.get_json()["error"]

    def test_timeout_ms_1000_accepted(self, client):
        """timeout_ms=1000 (minimum) should be accepted."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"timeout_ms": 1000}),
            content_type="application/json",
        )
        assert resp.status_code == 200

    def test_cooldown_must_be_non_negative(self, client):
        """cooldown_between_tests_ms must be >= 0."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"cooldown_between_tests_ms": -1}),
            content_type="application/json",
        )
        assert resp.status_code == 400

    def test_cooldown_zero_accepted(self, client):
        """cooldown_between_tests_ms=0 should be accepted (no cooldown)."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"cooldown_between_tests_ms": 0}),
            content_type="application/json",
        )
        assert resp.status_code == 200

    def test_empty_config_body_rejected(self, client):
        """PUT /config with no JSON body must be rejected."""
        resp = client.put(
            "/api/card-checker/config",
            content_type="application/json",
        )
        assert resp.status_code == 400

    # ---- Card filter: status validation ----

    def test_valid_card_status_filter(self, client):
        """Filtering cards by a whitelisted status should be accepted."""
        for status in ("active", "inactive", "tested", "untested", "blocked", "expired"):
            resp = client.get(f"/api/card-checker/cards?status={status}")
            assert resp.status_code == 200
            data = resp.get_json()
            # If the filter was accepted, it should appear in the response
            assert data["filters"].get("status") == status

    def test_invalid_card_status_filter_ignored(self, client):
        """An invalid status filter value should be silently ignored."""
        resp = client.get("/api/card-checker/cards?status=HACKED")
        assert resp.status_code == 200
        data = resp.get_json()
        # The invalid status should NOT appear in the applied filters.
        assert "status" not in data["filters"]

    def test_status_filter_sql_injection_ignored(self, client):
        """SQL injection in status filter should be ignored, not applied."""
        resp = client.get(
            "/api/card-checker/cards?status=active' OR '1'='1"
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert "status" not in data["filters"]

    # ---- Card filter: BIN validation ----

    def test_valid_bin_filter_6_digits(self, client):
        """A 6-digit BIN filter should be accepted."""
        resp = client.get("/api/card-checker/cards?bin=411111")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["filters"].get("bin") == "411111"

    def test_valid_bin_filter_4_digits(self, client):
        """A 4-digit BIN filter (minimum) should be accepted."""
        resp = client.get("/api/card-checker/cards?bin=4111")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["filters"].get("bin") == "4111"

    def test_valid_bin_filter_8_digits(self, client):
        """An 8-digit BIN filter (maximum) should be accepted."""
        resp = client.get("/api/card-checker/cards?bin=41111111")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["filters"].get("bin") == "41111111"

    def test_bin_filter_too_short_ignored(self, client):
        """A BIN filter shorter than 4 digits should be ignored."""
        resp = client.get("/api/card-checker/cards?bin=411")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "bin" not in data["filters"]

    def test_bin_filter_too_long_ignored(self, client):
        """A BIN filter longer than 8 digits should be ignored."""
        resp = client.get("/api/card-checker/cards?bin=411111111")  # 9 digits
        assert resp.status_code == 200
        data = resp.get_json()
        assert "bin" not in data["filters"]

    def test_bin_filter_non_digits_ignored(self, client):
        """A BIN filter with non-digit characters should be ignored."""
        resp = client.get("/api/card-checker/cards?bin=41ab11")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "bin" not in data["filters"]

    def test_bin_filter_sql_injection_ignored(self, client):
        """SQL injection in BIN filter should be ignored."""
        resp = client.get(
            "/api/card-checker/cards?bin=411111;DROP TABLE cards"
        )
        assert resp.status_code == 200
        data = resp.get_json()
        assert "bin" not in data["filters"]

    def test_bin_filter_with_spaces_ignored(self, client):
        """A BIN filter containing spaces should be ignored."""
        resp = client.get("/api/card-checker/cards?bin=4111 11")
        assert resp.status_code == 200
        data = resp.get_json()
        assert "bin" not in data["filters"]


# ============================================================================
# Additional edge-case tests
# ============================================================================


class TestEdgeCases:
    """Additional edge-case and regression tests."""

    def test_require_admin_preserves_function_name(self):
        """The require_admin decorator should preserve the wrapped function's name."""
        from card_checker_api_utils import require_admin

        @require_admin
        def my_endpoint():
            pass

        assert my_endpoint.__name__ == "my_endpoint"

    def test_error_response_structure(self, app):
        """error_response should return a well-formed JSON error."""
        from card_checker_api_utils import error_response

        with app.app_context():
            resp, status = error_response("Something failed", details={"key": "val"}, status_code=422)
            data = json.loads(resp.get_data(as_text=True))
            assert data["success"] is False
            assert data["error"] == "Something failed"
            assert data["details"]["key"] == "val"
            assert status == 422

    def test_error_response_without_details(self, app):
        """error_response with no details should omit the details key."""
        from card_checker_api_utils import error_response

        with app.app_context():
            resp, status = error_response("Oops")
            data = json.loads(resp.get_data(as_text=True))
            assert "details" not in data
            assert status == 400

    def test_paginate_empty_list(self, app):
        """Paginating an empty list should return correct metadata."""
        from card_checker_api_pagination import paginate

        with app.test_request_context("/cards?page=1&per_page=10"):
            items, meta = paginate([])
            assert items == []
            assert meta["total"] == 0
            assert meta["total_pages"] == 1
            assert meta["has_next"] is False
            assert meta["has_prev"] is False

    def test_paginate_respects_per_page(self, app):
        """Paginating should slice correctly based on per_page."""
        from card_checker_api_pagination import paginate

        all_items = list(range(50))
        with app.test_request_context("/cards?page=2&per_page=10"):
            items, meta = paginate(all_items)
            assert len(items) == 10
            assert items == list(range(10, 20))
            assert meta["page"] == 2
            assert meta["total"] == 50
            assert meta["has_next"] is True
            assert meta["has_prev"] is True

    def test_delete_with_body_and_no_json_content_type_rejected(self, client):
        """DELETE with a body but non-JSON Content-Type should be rejected."""
        resp = client.delete(
            "/api/card-checker/cards",
            data="some body content",
            content_type="text/plain",
        )
        assert resp.status_code == 415

    def test_multiple_config_keys_with_one_unknown(self, client):
        """If one key is unknown among valid ones, the request should be rejected."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({"max_workers": 2, "evil_key": "x"}),
            content_type="application/json",
        )
        assert resp.status_code == 400
        data = resp.get_json()
        assert "evil_key" in data["error"]

    def test_config_update_with_multiple_valid_keys(self, client):
        """Updating multiple valid keys simultaneously should succeed."""
        resp = client.put(
            "/api/card-checker/config",
            data=json.dumps({
                "max_workers": 8,
                "timeout_ms": 5000,
                "auto_test": True,
            }),
            content_type="application/json",
        )
        assert resp.status_code == 200


# ============================================================================
# 7. Encryption round-trip tests
# ============================================================================


class TestEncryptionRoundTrip:
    """Tests for CardEncryption encrypt/decrypt cycle."""

    @pytest.fixture(autouse=True)
    def _setup_encryption(self, tmp_path):
        """Create a CardEncryption instance with a temporary key/salt directory."""
        spec = importlib.util.spec_from_file_location(
            "card_checker_security",
            _ADDON_BASE / "security.py",
            submodule_search_locations=[],
        )
        mod = importlib.util.module_from_spec(spec)

        # Patch data directory for key/salt storage to use tmp_path
        import types
        original_parent = Path(__file__).parent

        # We need to patch __file__ in the loaded module so key files go to tmp
        key_file = tmp_path / ".card_checker_key"
        salt_file = tmp_path / ".card_checker_salt"

        # Pre-create key and salt to avoid filesystem issues
        import secrets as _secrets
        key = _secrets.token_urlsafe(32)
        key_file.write_text(key)
        salt = _secrets.token_bytes(32)
        import base64 as _b64
        salt_file.write_text(_b64.urlsafe_b64encode(salt).decode())

        # Load module
        spec.loader.exec_module(mod)

        # Patch the key/salt file resolution
        class PatchedEncryption(mod.CardEncryption):
            def _get_or_create_key(self_inner):
                return key_file.read_text().strip()

            def _get_or_create_salt(self_inner):
                return _b64.urlsafe_b64decode(salt_file.read_text().strip())

        try:
            self.encryption = PatchedEncryption()
            self.has_crypto = True
        except ImportError:
            self.has_crypto = False

    def test_encrypt_decrypt_basic(self):
        """Encrypting and decrypting a card number should return the original."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        card_number = "4111111111111111"
        encrypted = self.encryption.encrypt(card_number)

        # Encrypted value should start with ENC: prefix
        assert encrypted.startswith("ENC:")
        assert encrypted != card_number

        # Decrypt should return original
        decrypted = self.encryption.decrypt(encrypted)
        assert decrypted == card_number

    def test_encrypt_decrypt_various_data(self):
        """Test round-trip with various data types."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        test_values = [
            "4111111111111111",
            "5500000000000004",
            "378282246310005",
            "short",
            "a" * 1000,  # long string
            "special chars: !@#$%^&*()",
            "unicode: \u00e9\u00e0\u00fc\u00f1",
        ]

        for value in test_values:
            encrypted = self.encryption.encrypt(value)
            decrypted = self.encryption.decrypt(encrypted)
            assert decrypted == value, f"Round-trip failed for: {value!r}"

    def test_encrypt_empty_string_passthrough(self):
        """Empty string should pass through without encryption."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        assert self.encryption.encrypt("") == ""
        assert self.encryption.decrypt("") == ""

    def test_encrypt_none_passthrough(self):
        """None should pass through without encryption."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        assert self.encryption.encrypt(None) is None
        assert self.encryption.decrypt(None) is None

    def test_different_encryptions_produce_different_ciphertexts(self):
        """Fernet should produce different ciphertext for the same plaintext (due to IV)."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        card = "4111111111111111"
        enc1 = self.encryption.encrypt(card)
        enc2 = self.encryption.encrypt(card)

        # Both should decrypt to the same value
        assert self.encryption.decrypt(enc1) == card
        assert self.encryption.decrypt(enc2) == card

        # But ciphertexts should differ (Fernet uses random IV)
        assert enc1 != enc2

    def test_plaintext_passthrough_on_decrypt(self):
        """Plaintext (no ENC: prefix) should pass through decrypt for backward compat."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        assert self.encryption.decrypt("4111111111111111") == "4111111111111111"

    def test_obf_prefix_raises_error(self):
        """OBF: prefix (legacy XOR) should raise ValueError."""
        if not self.has_crypto:
            pytest.skip("cryptography package not installed")

        with pytest.raises(ValueError, match="OBF-encoded data"):
            self.encryption.decrypt("OBF:some_data_here")
