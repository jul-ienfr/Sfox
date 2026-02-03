#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on API : serveur HTTP minimal (stdlib) pour health check et statut.
Démarrer avec run_api_server(port=8765). Routes : GET /health, GET /status.
"""

import json
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_server: Optional[HTTPServer] = None


def _json_response(handler: BaseHTTPRequestHandler, data: dict, status: int = 200):
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/health":
            _json_response(self, {"status": "ok", "service": "addon-api"})
        elif self.path == "/status":
            metrics_path = _BASE_DIR / "data" / "addon_monitoring_metrics.json"
            data = {"runs": [], "success_count": 0, "failure_count": 0}
            if metrics_path.exists():
                try:
                    with open(metrics_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    pass
            _json_response(self, data)
        else:
            self.send_response(404)
            self.end_headers()


def run_api_server(host: str = "127.0.0.1", port: int = 8765):
    """Lance le serveur API en arrière-plan (thread)."""
    global _server
    _server = HTTPServer((host, port), _Handler)
    thread = threading.Thread(target=_server.serve_forever, daemon=True)
    thread.start()
    return _server


def register(register_hook):
    pass  # Démarrage manuel ou via Launcher : run_api_server()
