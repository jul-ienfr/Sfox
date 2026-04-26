"""
HTTP utility functions for the dashboard server.

Extracted from __init__.py (task 4.1) to reduce the monolith size.
Functions use a module-level _state dict for configuration, initialized
via init() after the main module sets up paths and globals.

Usage (from __init__.py):
    from utils.http import (
        init as _init_http_utils,
        send_json_response, read_request_body, serve_static_file,
        check_rate_limit, check_csrf, get_allowed_origin, parse_query_params,
    )
    _init_http_utils(csrf_token=_csrf_token, data_dir=_DATA_DIR, logger=_logger)
"""

import fnmatch
import json
import logging
import mimetypes
import os
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import parse_qs, urlparse

# ---------------------------------------------------------------------------
# Configuration — set by init()
# ---------------------------------------------------------------------------

_state: Dict[str, Any] = {
    "csrf_token": "",
    "data_dir": Path("."),
    "logger": logging.getLogger("dashboard"),
    "cors_origins": None,
    "max_request_body_bytes": 50 * 1024 * 1024,  # 50 MB
}

def init(*, csrf_token: str, data_dir: Path, logger: logging.Logger,
         cors_origins: list = None, max_body_bytes: int = None):
    """Initialize HTTP utilities with configuration from the main module."""
    _state["csrf_token"] = csrf_token
    _state["data_dir"] = data_dir
    _state["logger"] = logger
    if cors_origins is not None:
        _state["cors_origins"] = cors_origins
    if max_body_bytes is not None:
        _state["max_request_body_bytes"] = max_body_bytes


# ---------------------------------------------------------------------------
# Rate Limiting
# ---------------------------------------------------------------------------

_rate_limit_store: Dict[str, list] = {}
_rate_limit_lock = threading.Lock()
_RATE_LIMIT_MAX = 10000   # requests per minute
_RATE_LIMIT_WINDOW = 60  # seconds


def check_rate_limit(client_ip: str) -> bool:
    """Returns True if request is allowed, False if rate-limited."""
    now = time.time()
    with _rate_limit_lock:
        if client_ip not in _rate_limit_store:
            _rate_limit_store[client_ip] = []
        timestamps = _rate_limit_store[client_ip]
        _rate_limit_store[client_ip] = [t for t in timestamps if now - t < _RATE_LIMIT_WINDOW]
        if len(_rate_limit_store[client_ip]) >= _RATE_LIMIT_MAX:
            return False
        _rate_limit_store[client_ip].append(now)
        # Evict stale IPs every 1000 requests to prevent memory leak
        if len(_rate_limit_store) > 1000:
            stale = [ip for ip, ts in _rate_limit_store.items()
                     if not ts or now - ts[-1] > _RATE_LIMIT_WINDOW * 5]
            for ip in stale:
                del _rate_limit_store[ip]
        return True


# ---------------------------------------------------------------------------
# CSRF
# ---------------------------------------------------------------------------

def check_csrf(handler) -> bool:
    """Verify CSRF token for state-changing requests."""
    client_ip = getattr(handler, "client_address", ["127.0.0.1"])[0]
    if client_ip in ("127.0.0.1", "::1", "localhost"):
        return True  # Bypass CSRF in local mode to avoid sync issues

    token = handler.headers.get("X-CSRF-Token", "")
    if token == _state["csrf_token"]:
        return True
    return False


# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------

def get_allowed_origin(request_origin: str = None) -> str:
    """Return the Access-Control-Allow-Origin value."""
    cors = _state.get("cors_origins")
    if cors is None:
        try:
            settings_path = _state["data_dir"] / "settings.json"
            if settings_path.exists():
                with open(settings_path, "r", encoding="utf-8") as f:
                    settings = json.load(f)
                cors = settings.get("dashboard", {}).get("cors_origins", ["http://localhost:*"])
            else:
                cors = ["http://localhost:*"]
        except Exception:
            cors = ["http://localhost:*"]
        _state["cors_origins"] = cors

    if "*" in cors:
        return "*"
    if request_origin:
        for pattern in cors:
            if fnmatch.fnmatch(request_origin, pattern):
                return request_origin
    return cors[0] if cors else "http://localhost:8080"


# ---------------------------------------------------------------------------
# JSON Response
# ---------------------------------------------------------------------------

def send_json_response(handler: BaseHTTPRequestHandler, data: Dict,
                       status: int = 200):
    """Send a JSON response with Content-Length and CORS headers."""
    try:
        body = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(body)))
        origin = None
        if hasattr(handler, "headers") and handler.headers:
            origin = handler.headers.get("Origin")
        handler.send_header("Access-Control-Allow-Origin", get_allowed_origin(origin))
        handler.send_header("Access-Control-Allow-Methods",
                            "GET, POST, PUT, DELETE, OPTIONS")
        handler.send_header("Access-Control-Allow-Headers",
                            "Content-Type, Authorization")
        handler.end_headers()
        handler.wfile.write(body)
    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
        pass


# ---------------------------------------------------------------------------
# Request Body
# ---------------------------------------------------------------------------

def read_request_body(handler: BaseHTTPRequestHandler) -> Optional[Dict]:
    """Read and parse JSON body from a request."""
    try:
        content_length = int(handler.headers.get("Content-Length", 0))
        if content_length > _state["max_request_body_bytes"]:
            return None
        if content_length > 0:
            body = handler.rfile.read(content_length)
            return json.loads(body.decode("utf-8"))
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Static File Serving
# ---------------------------------------------------------------------------

def serve_static_file(handler: BaseHTTPRequestHandler, file_path: Path) -> bool:
    """Serve a static file if it exists. Returns True if file was served."""
    if not file_path.exists() or not file_path.is_file():
        return False

    try:
        data = file_path.read_bytes()
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            mime_type = "application/octet-stream"

        # ETag based on size + mtime
        stat = file_path.stat()
        etag = f'"{stat.st_size}-{int(stat.st_mtime)}"'
        if_none_match = handler.headers.get("If-None-Match", "")
        if if_none_match == etag:
            handler.send_response(304)
            handler.send_header("ETag", etag)
            handler.end_headers()
            return True

        handler.send_response(200)
        handler.send_header("Content-Type", mime_type)
        handler.send_header("Content-Length", str(len(data)))
        handler.send_header("ETag", etag)
        # Cache-Control per MIME type
        if mime_type in ("application/javascript", "text/css"):
            handler.send_header("Cache-Control", "public, max-age=300")
        elif mime_type in ("text/html",):
            handler.send_header("Cache-Control",
                                "no-cache, no-store, must-revalidate")
            handler.send_header("Pragma", "no-cache")
            handler.send_header("Expires", "0")
        elif mime_type in ("image/svg+xml", "image/x-icon",
                           "image/png", "image/jpeg"):
            handler.send_header("Cache-Control", "public, max-age=86400")
        else:
            handler.send_header("Cache-Control", "public, max-age=3600")
        handler.end_headers()
        handler.wfile.write(data)
        return True
    except Exception as e:
        _state["logger"].warning(f"serve_static_file: failed to serve {file_path}: {e}")
        return False


# ---------------------------------------------------------------------------
# Query Params
# ---------------------------------------------------------------------------

def parse_query_params(path: str) -> tuple:
    """Return (path_without_query, params_dict) from a URL path."""
    parsed = urlparse(path)
    path_part = parsed.path or "/"
    params = parse_qs(parsed.query)

    def first(key: str, default: Optional[str] = None) -> Optional[str]:
        if key not in params or not params[key]:
            return default
        val = params[key][0]
        return val.strip() if isinstance(val, str) else str(val).strip()

    # Build result with ALL query parameters (first value each)
    result = {}
    for key in params:
        result[key] = first(key)

    # Legacy computed keys
    period_s = first("period")
    period_days: Optional[int] = None
    if period_s in ("7", "30"):
        period_days = int(period_s)
    result["period_days"] = period_days

    url_filter = first("url")
    if url_filter is not None and url_filter == "":
        result["url"] = "__none__"

    return path_part, result
