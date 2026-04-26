#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Litestar + Granian bridge for the Swiftfox Dashboard.

Wraps the existing BaseHTTPRequestHandler-based handler into a Litestar ASGI app
so it can run behind Granian (Rust ASGI server) with multi-worker support.

This is Phase 1a: compatibility bridge. All 550+ existing endpoints work unchanged.
Phase 1b will gradually convert routes to native Litestar controllers.

Usage:
    granian --interface asgi _dashboard_entry:app \
        --host 127.0.0.1 --port 8766 --workers 4 --runtime-threads 2
"""

import io
import sys
import json
import asyncio
import logging
import importlib.util
from pathlib import Path
from litestar import Litestar, Request, get, route
from litestar.response import Response
from litestar.static_files import StaticFilesConfig
from litestar.config.cors import CORSConfig

logger = logging.getLogger("addon-dashboard-litestar")


# ---------------------------------------------------------------------------
# Import the existing handler and helpers
# ---------------------------------------------------------------------------
_THIS_DIR = Path(__file__).resolve().parent
_ADDONS_DIR = _THIS_DIR.parent
_BASE_DIR = _ADDONS_DIR.parent

# Ensure project root and src/ are in sys.path
for p in [str(_BASE_DIR), str(_BASE_DIR / "src")]:
    if p not in sys.path:
        sys.path.insert(0, p)

# addon-dashboard contains a hyphen → not a valid Python package name.
# Load via importlib from file path and register in sys.modules
# so Litestar's type hint resolution works.
# NOTE: exec_module() is intentionally deferred to startup_handler() so that
# Granian can start and accept connections before the heavy __init__.py loads.
_INIT_PATH = _THIS_DIR / "__init__.py"
_spec = importlib.util.spec_from_file_location("_addon_dashboard", _INIT_PATH)
_mod = importlib.util.module_from_spec(_spec)
sys.modules["_addon_dashboard"] = _mod
# _spec.loader.exec_module(_mod) is called in startup_handler(), not here.

# Globals populated by startup_handler() after Granian is ready.
_Handler = None
_STATIC_DIR: Path | None = None
_TEMPLATES_DIR: Path | None = None
_get_allowed_origin = None
_csrf_token: str | None = None

# Register this module in sys.modules so Litestar can resolve type hints
_THIS_MODULE_NAME = "addon_dashboard_app"
if _THIS_MODULE_NAME not in sys.modules:
    sys.modules[_THIS_MODULE_NAME] = sys.modules[__name__]


# ---------------------------------------------------------------------------
# Fake headers class compatible with http.client.HTTPMessage interface
# ---------------------------------------------------------------------------
class _FakeHeaders:
    """Mimics http.client.HTTPMessage for compatibility with existing handler code."""

    def __init__(self, raw_headers: dict):
        self._h = {}
        for k, v in raw_headers.items():
            self._h[k.lower()] = v

    def get(self, key, default=None):
        return self._h.get(key.lower(), default)

    def __getitem__(self, key):
        return self._h.get(key.lower())

    def __contains__(self, key):
        return key.lower() in self._h

    def items(self):
        return self._h.items()

    def keys(self):
        return self._h.keys()


# ---------------------------------------------------------------------------
# Startup handler: loads the heavy __init__.py after Granian is ready
# ---------------------------------------------------------------------------
async def startup_handler(app: Litestar) -> None:
    global _Handler, _STATIC_DIR, _TEMPLATES_DIR, _get_allowed_origin, _csrf_token, _startup_complete

    logger.info("Dashboard startup: loading addon-dashboard __init__.py ...")
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, _spec.loader.exec_module, _mod)

    _Handler = _mod._Handler
    _STATIC_DIR = _mod._STATIC_DIR
    _TEMPLATES_DIR = _mod._TEMPLATES_DIR
    _get_allowed_origin = _mod._get_allowed_origin
    _csrf_token = _mod._csrf_token
    _startup_complete = True

    logger.info("Dashboard ready (handler=%s, static=%s)", _Handler.__name__, _STATIC_DIR)


# ---------------------------------------------------------------------------
# Bridge handler: dynamically inherits _Handler at instantiation time
# ---------------------------------------------------------------------------
def _make_bridge(method: str, path: str, headers_dict: dict,
                 body: bytes, client_ip: str):
    """
    Factory that creates a bridge handler inheriting the real _Handler class.
    Called only after startup_handler() has populated the global _Handler,
    so the dynamic base class is always valid at call time.
    """
    class _BridgeHandler(_Handler):  # type: ignore[valid-type]
        """
        Inherits all do_GET/do_POST/do_PUT/do_DELETE routing from _Handler,
        but replaces BaseHTTPRequestHandler's socket-based I/O with in-memory
        capture so responses can be forwarded to Litestar.
        """

        def __init__(self):
            # DO NOT call super().__init__() — it expects a socket connection.
            # Instead, set up the attributes that the routing methods need.
            self.command = method
            self.path = path
            self.headers = _FakeHeaders(headers_dict)
            self.client_address = (client_ip, 0)
            self.rfile = io.BytesIO(body)
            self.wfile = io.BytesIO()

            # Response capture
            self._status_code = 200
            self._resp_headers = {}

            # Required by BaseHTTPRequestHandler internals if referenced
            self.request_version = "HTTP/1.1"
            self.requestline = f"{method} {path} HTTP/1.1"
            self.close_connection = True

        # -- Override BaseHTTPRequestHandler methods to capture instead of send --

        def send_response(self, code, message=None):
            self._status_code = code

        def send_response_only(self, code, message=None):
            self._status_code = code

        def send_header(self, keyword, value):
            self._resp_headers[keyword] = str(value)

        def end_headers(self):
            pass

        def log_request(self, code=None, size=None):
            pass

        def log_message(self, format, *args):
            pass

        def log_error(self, format, *args):
            pass

    return _BridgeHandler()


# ---------------------------------------------------------------------------
# Litestar catch-all handler (bridges to legacy routing)
# ---------------------------------------------------------------------------
async def _legacy_bridge(request: Request) -> Response:
    """
    Catch-all handler that bridges Litestar requests to the legacy
    BaseHTTPRequestHandler-based routing.
    Returns 503 if the startup handler has not yet finished loading.
    """
    if _Handler is None:
        return Response(
            content=json.dumps({"error": "Service starting, please retry"}).encode(),
            status_code=503,
            media_type="application/json",
        )

    method = request.method
    path = str(request.url.path)
    if request.url.query:
        path += "?" + str(request.url.query)

    headers = dict(request.headers)
    body = await request.body()
    client_ip = request.client.host if request.client else "127.0.0.1"

    # Create bridge handler and dispatch
    bridge = _make_bridge(method, path, headers, body, client_ip)

    method_func = {
        "GET": bridge.do_GET,
        "POST": bridge.do_POST,
        "PUT": bridge.do_PUT,
        "DELETE": bridge.do_DELETE,
        "OPTIONS": bridge.do_OPTIONS,
    }.get(method)

    if not method_func:
        return Response(
            content=json.dumps({"error": "Method not allowed"}).encode(),
            status_code=405,
            media_type="application/json",
        )

    # Run in thread pool to avoid blocking the async event loop
    # (existing handler code is synchronous)
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, method_func)

    # Build Litestar response from captured data
    resp_body = bridge.wfile.getvalue()
    content_type = bridge._resp_headers.pop("Content-Type", "application/octet-stream")

    return Response(
        content=resp_body,
        status_code=bridge._status_code,
        headers=bridge._resp_headers,
        media_type=content_type,
    )


# ---------------------------------------------------------------------------
# WebSocket bridge (reuse existing websocket_handler)
# ---------------------------------------------------------------------------
async def _ws_bridge(request: Request) -> None:
    """WebSocket bridge placeholder — will integrate existing WS handler."""
    # TODO Phase 1b: integrate websocket_handler.py channels
    pass


# ---------------------------------------------------------------------------
# Dashboard HTML template route (served before static catch-all)
# ---------------------------------------------------------------------------
_DASHBOARD_HTML_CACHE: bytes | None = None


def _serve_dashboard_html() -> Response:
    """Serve the dashboard HTML template (cached in memory)."""
    global _DASHBOARD_HTML_CACHE
    if _TEMPLATES_DIR is None:
        return Response(
            content=json.dumps({"error": "Service starting, please retry"}).encode(),
            status_code=503,
            media_type="application/json",
        )
    if _DASHBOARD_HTML_CACHE is None:
        template_path = _TEMPLATES_DIR / "dashboard.html"
        if template_path.exists():
            _DASHBOARD_HTML_CACHE = template_path.read_bytes()
        else:
            return Response(
                content=b"<h1>Dashboard template not found</h1>",
                status_code=404,
                media_type="text/html",
            )
    return Response(content=_DASHBOARD_HTML_CACHE, media_type="text/html")


@get(["/", "/index.html", "/dashboard"])
async def dashboard_root(request: Request) -> Response:
    return _serve_dashboard_html()


# ---------------------------------------------------------------------------
# CSRF token endpoint (native, fast)
# ---------------------------------------------------------------------------
@get("/api/csrf-token")
async def csrf_token() -> dict:
    return {"token": _csrf_token}


# ---------------------------------------------------------------------------
# Health endpoint (native, fast)
# ---------------------------------------------------------------------------
_startup_complete = False

@get("/api/health")
async def health_check() -> dict:
    started = getattr(_mod, "_SERVER_START_TIME", None)
    return {"status": "ok", "service": "addon-dashboard", "started": started, "mode": "litestar", "ready": _startup_complete}


# ---------------------------------------------------------------------------
# Catch-all API routes — bridge to legacy handler
# ---------------------------------------------------------------------------
@route(
    "/api/{path:path}",
    http_method=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
)
async def api_catch_all(request: Request) -> Response:
    return await _legacy_bridge(request)


# ---------------------------------------------------------------------------
# Build the Litestar app
# ---------------------------------------------------------------------------
app = Litestar(
    route_handlers=[
        dashboard_root,
        csrf_token,
        health_check,
        api_catch_all,
    ],
    static_files_config=[
        StaticFilesConfig(
            path="/static",
            directories=[str(_THIS_DIR / "static")],  # fallback path; _STATIC_DIR set at startup
            html_mode=False,
        ),
    ],
    cors_config=CORSConfig(
        allow_origins=["http://localhost:*", "http://127.0.0.1:*"],
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-CSRF-Token"],
    ),
    on_startup=[startup_handler],
    debug=False,
    openapi_config=None,  # Disable OpenAPI for now (saves startup time)
)
