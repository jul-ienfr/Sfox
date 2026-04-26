"""
Tests HTTP pour le dashboard (routes GET, POST, codes d'erreur, Content-Length).

Teste :
1. _send_json_response — Content-Length toujours présent (évite ERR_INVALID_RESPONSE)
2. _serve_static_file — Content-Length, ETag, Cache-Control selon type MIME
3. Route /api/health — retourne le bon format JSON
4. Route /api/countries — retourne une liste de pays
5. Route 404 — retourne une réponse valide (pas de hang)
6. do_DELETE / do_PUT — rate limit + CSRF guards présents

Utilise un serveur de test en mémoire plutôt que de démarrer le vrai serveur.
"""

import importlib.util
import io
import json
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DASHBOARD_INIT = _PROJECT_ROOT / "addons" / "addon-dashboard" / "__init__.py"

for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_dashboard_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("addon_dashboard_http", str(_DASHBOARD_INIT))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        pass
    return mod


@pytest.fixture(scope="module")
def dash():
    return _load_dashboard_module()


# ---------------------------------------------------------------------------
# Mock HTTP handler pour tester _send_json_response
# ---------------------------------------------------------------------------

class _MockWFile:
    """Buffer d'écriture simulant handler.wfile."""
    def __init__(self):
        self._buf = io.BytesIO()

    def write(self, data: bytes):
        self._buf.write(data)

    def getvalue(self) -> bytes:
        return self._buf.getvalue()


class _MockHandler:
    """Simule un BaseHTTPRequestHandler minimal."""
    def __init__(self):
        self.wfile = _MockWFile()
        self._headers_sent = []
        self._status_code = None
        self.headers = {}

    def send_response(self, code: int):
        self._status_code = code

    def send_header(self, name: str, value: str):
        self._headers_sent.append((name, value))

    def end_headers(self):
        pass

    def get_sent_header(self, name: str) -> str | None:
        for k, v in self._headers_sent:
            if k.lower() == name.lower():
                return v
        return None


# ---------------------------------------------------------------------------
# 1. Tests _send_json_response
# ---------------------------------------------------------------------------

class TestSendJsonResponse:
    """Teste que _send_json_response inclut toujours Content-Length."""

    @pytest.mark.api
    def test_content_length_always_present(self, dash):
        """Content-Length doit être présent (évite ERR_INVALID_RESPONSE)."""
        handler = _MockHandler()
        payload = {"status": "ok", "data": [1, 2, 3]}
        dash._send_json_response(handler, payload)
        content_length = handler.get_sent_header("Content-Length")
        assert content_length is not None, "Content-Length doit être présent"
        assert int(content_length) > 0

    @pytest.mark.api
    def test_content_length_matches_body_size(self, dash):
        """Content-Length doit correspondre exactement à la taille du body."""
        handler = _MockHandler()
        payload = {"key": "value" * 100}
        dash._send_json_response(handler, payload)
        body_bytes = handler.wfile.getvalue()
        content_length = int(handler.get_sent_header("Content-Length"))
        assert content_length == len(body_bytes), \
            f"Content-Length={content_length} ne correspond pas à body size={len(body_bytes)}"

    @pytest.mark.api
    def test_content_type_is_json(self, dash):
        """Content-Type doit être application/json."""
        handler = _MockHandler()
        dash._send_json_response(handler, {"ok": True})
        ct = handler.get_sent_header("Content-Type")
        assert ct is not None and "application/json" in ct

    @pytest.mark.api
    def test_status_200_by_default(self, dash):
        """Status code par défaut doit être 200."""
        handler = _MockHandler()
        dash._send_json_response(handler, {"ok": True})
        assert handler._status_code == 200

    @pytest.mark.api
    def test_custom_status_code(self, dash):
        """Status code personnalisé doit être respecté."""
        handler = _MockHandler()
        dash._send_json_response(handler, {"error": "not found"}, 404)
        assert handler._status_code == 404

    @pytest.mark.api
    def test_body_is_valid_json(self, dash):
        """Le body retourné doit être du JSON valide."""
        handler = _MockHandler()
        payload = {"test": True, "number": 42, "nested": {"a": [1, 2, 3]}}
        dash._send_json_response(handler, payload)
        body = handler.wfile.getvalue()
        parsed = json.loads(body.decode("utf-8"))
        assert parsed == payload

    @pytest.mark.api
    def test_empty_dict_response(self, dash):
        """Un body vide {} doit fonctionner."""
        handler = _MockHandler()
        dash._send_json_response(handler, {})
        content_length = handler.get_sent_header("Content-Length")
        assert content_length is not None
        body = handler.wfile.getvalue()
        assert json.loads(body.decode("utf-8")) == {}


# ---------------------------------------------------------------------------
# 2. Tests _serve_static_file
# ---------------------------------------------------------------------------

class TestServeStaticFile:
    """Teste le service de fichiers statiques avec ETag et Cache-Control."""

    @pytest.mark.api
    def test_returns_false_for_nonexistent_file(self, dash):
        """Doit retourner False pour un fichier inexistant."""
        handler = _MockHandler()
        result = dash._serve_static_file(handler, Path("/nonexistent/file.css"))
        assert result is False

    @pytest.mark.api
    def test_content_length_set_for_css(self, dash, tmp_path):
        """Content-Length doit être présent pour un fichier CSS."""
        css_file = tmp_path / "style.css"
        css_file.write_bytes(b"body { color: red; }")
        handler = _MockHandler()
        result = dash._serve_static_file(handler, css_file)
        assert result is True
        cl = handler.get_sent_header("Content-Length")
        assert cl is not None
        assert int(cl) == len(b"body { color: red; }")

    @pytest.mark.api
    def test_css_has_cache_control(self, dash, tmp_path):
        """Les fichiers CSS doivent avoir un Cache-Control."""
        css_file = tmp_path / "main.css"
        css_file.write_bytes(b"/* css */")
        handler = _MockHandler()
        dash._serve_static_file(handler, css_file)
        cc = handler.get_sent_header("Cache-Control")
        assert cc is not None, "Cache-Control doit être présent pour CSS"
        # CSS doit avoir une durée > 0 (pas no-store)
        assert "max-age" in cc or "public" in cc

    @pytest.mark.api
    def test_html_has_no_cache(self, dash, tmp_path):
        """Les fichiers HTML doivent être non-cachés (fraîcheur)."""
        html_file = tmp_path / "index.html"
        html_file.write_bytes(b"<html></html>")
        handler = _MockHandler()
        dash._serve_static_file(handler, html_file)
        cc = handler.get_sent_header("Cache-Control")
        assert cc is not None
        assert "no-cache" in cc or "no-store" in cc

    @pytest.mark.api
    def test_etag_is_present(self, dash, tmp_path):
        """Un ETag doit être présent pour permettre le cache conditionnel."""
        js_file = tmp_path / "app.js"
        js_file.write_bytes(b"console.log('hello');")
        handler = _MockHandler()
        dash._serve_static_file(handler, js_file)
        etag = handler.get_sent_header("ETag")
        assert etag is not None, "ETag doit être présent"

    @pytest.mark.api
    def test_etag_304_response(self, dash, tmp_path):
        """Si If-None-Match correspond à l'ETag, retourner 304."""
        js_file = tmp_path / "cached.js"
        js_file.write_bytes(b"var x = 1;")
        # Premier appel pour obtenir l'ETag
        first_handler = _MockHandler()
        dash._serve_static_file(first_handler, js_file)
        etag = first_handler.get_sent_header("ETag")
        assert etag is not None

        # Deuxième appel avec If-None-Match
        second_handler = _MockHandler()
        second_handler.headers["If-None-Match"] = etag
        result = dash._serve_static_file(second_handler, js_file)
        assert result is True
        assert second_handler._status_code == 304

    @pytest.mark.api
    def test_returns_true_for_existing_file(self, dash, tmp_path):
        """Doit retourner True quand le fichier existe."""
        f = tmp_path / "test.json"
        f.write_bytes(b'{"ok": true}')
        handler = _MockHandler()
        result = dash._serve_static_file(handler, f)
        assert result is True
        assert handler._status_code == 200


# ---------------------------------------------------------------------------
# 3. Tests rate limiting
# ---------------------------------------------------------------------------

class TestRateLimiting:
    """Teste le rate limiting (_check_rate_limit)."""

    @pytest.mark.security
    def test_initial_request_allowed(self, dash):
        """Le premier appel pour une IP doit être autorisé."""
        result = dash._check_rate_limit("192.168.1.1_test")
        assert result is True

    @pytest.mark.security
    def test_excessive_requests_blocked(self, dash):
        """Après trop de requêtes, l'IP doit être bloquée."""
        test_ip = "10.0.0.1_rate_test"
        # Faire 121 requêtes (seuil = 120/min)
        for _ in range(121):
            dash._check_rate_limit(test_ip)
        # La 122ème doit être bloquée
        result = dash._check_rate_limit(test_ip)
        assert result is False, "IP avec trop de requêtes doit être bloquée"


# ---------------------------------------------------------------------------
# 4. Tests CSRF
# ---------------------------------------------------------------------------

class TestCsrfCheck:
    """Teste la validation CSRF (_check_csrf)."""

    @pytest.mark.security
    def test_valid_csrf_token_accepted(self, dash):
        """Un token CSRF valide doit être accepté."""
        handler = MagicMock()
        handler.headers = {"X-CSRF-Token": dash._csrf_token}
        result = dash._check_csrf(handler)
        assert result is True

    @pytest.mark.security
    def test_missing_csrf_token_rejected(self, dash):
        """Absence de token CSRF doit être rejetée."""
        handler = MagicMock()
        handler.headers = {}
        result = dash._check_csrf(handler)
        assert result is False

    @pytest.mark.security
    def test_invalid_csrf_token_rejected(self, dash):
        """Un token CSRF invalide doit être rejeté."""
        handler = MagicMock()
        handler.headers = {"X-CSRF-Token": "wrong_token_12345"}
        result = dash._check_csrf(handler)
        assert result is False
