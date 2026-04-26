#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on API : serveur HTTP minimal (stdlib) pour health check et statut.
- GET /health : santé du service
- GET /status : métriques (runs, success_count, failure_count) depuis addon_monitoring_metrics.json
- Rate limiting : 60 requêtes / minute / client (réponse 429 si dépassement)
- CORS : en-têtes pour appels depuis un navigateur
- run_api_server(host, port) / stop_api_server() pour démarrer et arrêter proprement
"""

import json
import threading
import time
from collections import defaultdict
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_api_config.json"
_server: Optional[HTTPServer] = None
_logger = setup_logger("addon-api")

# Configuration (chargée depuis fichier ou défauts)
_config = {
    "rate_limit_requests": 60,
    "rate_limit_window_seconds": 60.0,
    "port": 5001,
    "host": "127.0.0.1"
}


def _load_config():
    """Charge la configuration depuis le fichier JSON."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception:
            pass


# Charger la config au démarrage
_load_config()

# Rate limiting
_RATE_LIMIT_REQUESTS = _config.get("rate_limit_requests", 60)
_RATE_LIMIT_WINDOW = _config.get("rate_limit_window_seconds", 60.0)
_client_timestamps: dict = defaultdict(list)
_lock = threading.Lock()


def _clean_old_timestamps(client_key: str, now: float) -> None:
    """Conserve uniquement les timestamps dans la fenêtre."""
    lst = _client_timestamps[client_key]
    cutoff = now - _RATE_LIMIT_WINDOW
    while lst and lst[0] < cutoff:
        lst.pop(0)


def _is_rate_limited(client_key: str) -> bool:
    """True si le client a dépassé la limite."""
    with _lock:
        now = time.monotonic()
        _clean_old_timestamps(client_key, now)
        if len(_client_timestamps[client_key]) >= _RATE_LIMIT_REQUESTS:
            return True
        _client_timestamps[client_key].append(now)
        return False


def _json_response(handler: BaseHTTPRequestHandler, data: dict, status: int = 200):
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))


def _send_cors_headers(handler: BaseHTTPRequestHandler):
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _client_key(self) -> str:
        return self.client_address[0] if self.client_address else "unknown"

    def do_OPTIONS(self):
        """Réponse CORS preflight."""
        self.send_response(204)
        _send_cors_headers(self)
        self.end_headers()

    def do_GET(self):
        client_key = self._client_key()
        if _is_rate_limited(client_key):
            self.send_response(429)
            self.send_header("Content-Type", "application/json")
            self.send_header("Retry-After", str(int(_RATE_LIMIT_WINDOW)))
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(
                json.dumps(
                    {"error": "Too Many Requests", "retry_after_seconds": int(_RATE_LIMIT_WINDOW)},
                    ensure_ascii=False,
                ).encode("utf-8")
            )
            return

        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(
                json.dumps({"status": "ok", "service": "addon-api"}, ensure_ascii=False).encode("utf-8")
            )
        elif self.path == "/status":
            metrics_path = _BASE_DIR / "data" / "addon_monitoring_metrics.json"
            data = {"runs": [], "success_count": 0, "failure_count": 0}
            if metrics_path.exists():
                try:
                    with open(metrics_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                except Exception:
                    pass
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            _send_cors_headers(self)
            self.end_headers()
            self.wfile.write(
                json.dumps({"error": "Not Found", "path": self.path}, ensure_ascii=False).encode("utf-8")
            )


def run_api_server(host: str = "127.0.0.1", port: int = 8765):
    """Lance le serveur API en arrière-plan (thread)."""
    global _server
    _server = HTTPServer((host, port), _Handler)
    thread = threading.Thread(target=_server.serve_forever, daemon=True)
    thread.start()
    return _server


def stop_api_server() -> None:
    """Arrête le serveur API proprement (shutdown + server_close)."""
    global _server
    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None


def register(register_hook):
    """
    Enregistrement add-on API.
    
    Le serveur API n'est pas démarré automatiquement pour éviter les conflits de ports.
    Utiliser start_api_server() pour le démarrer, ou via Launcher [14].
    
    Configuration:
    - Port par défaut: 5001
    - Rate limiting: 60 requêtes/minute par IP
    """
    import logging
    logger = logging.getLogger("addon-api")
    
    # Vérifier si Flask est disponible
    try:
        import flask
        from importlib.metadata import version as _pkg_version
        logger.debug(f"Addon-api initialisé (Flask {_pkg_version('flask')})")
    except ImportError:
        logger.warning("Flask non installé - API non disponible")
