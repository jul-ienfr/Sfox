"""
Proxy management routes and data functions.

Extracted from __init__.py (task 4.7) — handles /api/proxy/* endpoints.
"""

import json
import logging
import socket
import time
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any, Dict, List
from urllib.parse import unquote

# ---------------------------------------------------------------------------
# Configuration — set by init()
# ---------------------------------------------------------------------------

_state: Dict[str, Any] = {
    "base_dir": Path("."),
    "logger": logging.getLogger("dashboard"),
    "send_json": None,
    "cache_get": None,
    "cache_invalidate": None,
}


def init(*, base_dir: Path, logger: logging.Logger,
         send_json, cache_get, cache_invalidate):
    """Initialize proxy routes with configuration from the main module."""
    _state["base_dir"] = base_dir
    _state["logger"] = logger
    _state["send_json"] = send_json
    _state["cache_get"] = cache_get
    _state["cache_invalidate"] = cache_invalidate


# ---------------------------------------------------------------------------
# Data Functions
# ---------------------------------------------------------------------------

def _detect_proxy_country(proxy_url: str) -> dict:
    """Detect proxy country from URL patterns."""
    country_patterns = {
        "us": {"code": "US", "name": "United States", "lat": 37.0902, "lng": -95.7129},
        "uk": {"code": "GB", "name": "United Kingdom", "lat": 55.3781, "lng": -3.4360},
        "de": {"code": "DE", "name": "Germany", "lat": 51.1657, "lng": 10.4515},
        "fr": {"code": "FR", "name": "France", "lat": 46.2276, "lng": 2.2137},
        "nl": {"code": "NL", "name": "Netherlands", "lat": 52.1326, "lng": 5.2913},
        "jp": {"code": "JP", "name": "Japan", "lat": 36.2048, "lng": 138.2529},
        "sg": {"code": "SG", "name": "Singapore", "lat": 1.3521, "lng": 103.8198},
        "au": {"code": "AU", "name": "Australia", "lat": -25.2744, "lng": 133.7751},
        "ca": {"code": "CA", "name": "Canada", "lat": 56.1304, "lng": -106.3468},
        "br": {"code": "BR", "name": "Brazil", "lat": -14.2350, "lng": -51.9253},
    }
    proxy_lower = proxy_url.lower()
    for code, info in country_patterns.items():
        if code in proxy_lower or info["code"].lower() in proxy_lower:
            return info
    return {"code": "XX", "name": "Unknown", "lat": 0, "lng": 0}


def get_proxy_list() -> dict:
    """Get proxy list with geo info."""
    base_dir = _state["base_dir"]
    try:
        proxy_config_path = base_dir / "data" / "addon_proxy_config.json"
        proxies = []
        if proxy_config_path.exists():
            with open(proxy_config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                proxies = data.get("proxies", [])

        settings_path = base_dir / "data" / "settings.json"
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                settings = json.load(f)
                if settings.get("proxy"):
                    global_proxy = {
                        "name": "Global Proxy",
                        "url": settings["proxy"],
                        "active": True,
                        "country": _detect_proxy_country(settings["proxy"]),
                        "type": "global",
                    }
                    proxies.insert(0, global_proxy)
        return {"proxies": proxies}
    except Exception as e:
        _state["logger"].warning(f"Erreur chargement proxies: {e}")
        return {"proxies": [], "error": str(e)}


def _load_proxy_config_uncached() -> dict:
    proxy_config_path = _state["base_dir"] / "data" / "addon_proxy_config.json"
    if proxy_config_path.exists():
        try:
            with open(proxy_config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            _state["logger"].warning(f"_load_proxy_config: failed to read: {e}")
    return {"proxies": []}


def load_proxy_config() -> dict:
    """Load proxy config — TTL cache 30s."""
    return _state["cache_get"]("proxy_config", ttl=30.0, loader=_load_proxy_config_uncached)


def save_proxy_config(config: dict) -> bool:
    """Save proxy config and invalidate cache."""
    _state["cache_invalidate"]("proxy_config")
    proxy_config_path = _state["base_dir"] / "data" / "addon_proxy_config.json"
    try:
        with open(proxy_config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _state["logger"].error(f"Erreur sauvegarde proxy config: {e}")
        return False


def add_proxy(proxy_data: dict) -> dict:
    """Add a new proxy."""
    config = load_proxy_config()
    proxies = config.get("proxies", [])

    proxy_id = f"proxy_{int(time.time() * 1000)}_{len(proxies)}"
    new_proxy = {
        "id": proxy_id,
        "host": proxy_data.get("host", ""),
        "port": int(proxy_data.get("port", 8080)),
        "username": proxy_data.get("username", ""),
        "password": proxy_data.get("password", ""),
        "protocol": proxy_data.get("protocol", "http"),
        "country": proxy_data.get("country", "XX"),
        "status": "unknown",
        "latency": 0,
        "uses": 0,
        "last_test": None,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    auth = f"{new_proxy['username']}:{new_proxy['password']}@" if new_proxy.get("username") else ""
    new_proxy["url"] = f"{new_proxy['protocol']}://{auth}{new_proxy['host']}:{new_proxy['port']}"

    proxies.append(new_proxy)
    config["proxies"] = proxies

    if save_proxy_config(config):
        return {"success": True, "proxy": new_proxy}
    return {"success": False, "error": "Failed to save proxy config"}


def delete_proxy(proxy_id: str) -> dict:
    """Delete a proxy by ID."""
    config = load_proxy_config()
    proxies = config.get("proxies", [])
    original_count = len(proxies)
    config["proxies"] = [p for p in proxies if p.get("id") != proxy_id]
    if len(config["proxies"]) == original_count:
        return {"success": False, "error": "Proxy not found"}
    if save_proxy_config(config):
        return {"success": True, "deleted": proxy_id}
    return {"success": False, "error": "Failed to save proxy config"}


def test_proxy_connection(proxy_data: dict) -> dict:
    """Test proxy connectivity and measure latency."""
    host = proxy_data.get("host", "")
    port = int(proxy_data.get("port", 8080))
    protocol = proxy_data.get("protocol", "http")
    username = proxy_data.get("username", "")
    password = proxy_data.get("password", "")

    if not host:
        return {"success": False, "status": "dead", "error": "No host provided", "latency": 0}

    auth = f"{username}:{password}@" if username else ""
    proxy_url = f"{protocol}://{auth}{host}:{port}"

    try:
        start_time = time.time()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        result = sock.connect_ex((host, port))
        sock.close()
        connect_time = (time.time() - start_time) * 1000

        if result != 0:
            return {"success": False, "status": "dead", "error": "Connection refused", "latency": 0}

        try:
            proxy_handler = urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
            opener = urllib.request.build_opener(proxy_handler)
            start_time = time.time()
            response = opener.open("http://httpbin.org/ip", timeout=15)
            http_time = (time.time() - start_time) * 1000
            data = json.loads(response.read().decode("utf-8"))
            external_ip = data.get("origin", "unknown")
            total_latency = int(http_time)
            status = "healthy" if total_latency < 500 else "slow"
            return {
                "success": True,
                "status": status,
                "latency": total_latency,
                "external_ip": external_ip,
                "tested_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
        except urllib.request.URLError as e:
            return {"success": False, "status": "dead", "error": f"Proxy error: {e.reason}", "latency": int(connect_time)}

    except socket.timeout:
        return {"success": False, "status": "dead", "error": "Connection timeout", "latency": 0}
    except Exception as e:
        return {"success": False, "status": "dead", "error": str(e), "latency": 0}


def test_all_proxies() -> dict:
    """Test all proxies in parallel and update statuses."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    config = load_proxy_config()
    proxies = config.get("proxies", [])
    if not proxies:
        return {"success": True, "tested": 0, "results": []}

    results = []

    def test_single(proxy):
        proxy_data = {
            "host": proxy.get("host", ""),
            "port": proxy.get("port", 8080),
            "protocol": proxy.get("protocol", "http"),
            "username": proxy.get("username", ""),
            "password": proxy.get("password", ""),
        }
        result = test_proxy_connection(proxy_data)
        return {"id": proxy.get("id"), "host": proxy.get("host"), "port": proxy.get("port"), **result}

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(test_single, p): p for p in proxies}
        for future in as_completed(futures, timeout=60):
            try:
                result = future.result()
                results.append(result)
                proxy = futures[future]
                proxy["status"] = result.get("status", "unknown")
                proxy["latency"] = result.get("latency", 0)
                proxy["last_test"] = result.get("tested_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
                if result.get("external_ip"):
                    proxy["external_ip"] = result["external_ip"]
            except Exception as e:
                proxy = futures[future]
                results.append({"id": proxy.get("id"), "host": proxy.get("host"), "success": False, "status": "dead", "error": str(e)})
                proxy["status"] = "dead"
                proxy["last_test"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    save_proxy_config(config)
    healthy = sum(1 for r in results if r.get("status") == "healthy")
    slow = sum(1 for r in results if r.get("status") == "slow")
    dead = sum(1 for r in results if r.get("status") == "dead")
    return {"success": True, "tested": len(results), "summary": {"healthy": healthy, "slow": slow, "dead": dead}, "results": results}


def remove_dead_proxies() -> dict:
    """Remove all dead proxies."""
    config = load_proxy_config()
    proxies = config.get("proxies", [])
    original_count = len(proxies)
    config["proxies"] = [p for p in proxies if p.get("status") != "dead"]
    removed_count = original_count - len(config["proxies"])
    if removed_count > 0:
        save_proxy_config(config)
    return {"success": True, "removed": removed_count}


def import_proxies(proxies_text: str, format_type: str = "ip:port") -> dict:
    """Import proxies from text."""
    lines = [l.strip() for l in proxies_text.split("\n") if l.strip()]
    imported = 0
    errors = []
    for line in lines:
        try:
            proxy_data = {}
            if format_type == "ip:port":
                parts = line.split(":")
                proxy_data = {"host": parts[0], "port": parts[1]}
            elif format_type == "ip:port:user:pass":
                parts = line.split(":")
                proxy_data = {"host": parts[0], "port": parts[1], "username": parts[2] if len(parts) > 2 else "", "password": parts[3] if len(parts) > 3 else ""}
            elif format_type == "user:pass@ip:port":
                if "@" in line:
                    auth, host_port = line.rsplit("@", 1)
                    auth_parts = auth.split(":")
                    host_parts = host_port.split(":")
                    proxy_data = {"host": host_parts[0], "port": host_parts[1] if len(host_parts) > 1 else "8080", "username": auth_parts[0], "password": auth_parts[1] if len(auth_parts) > 1 else ""}
                else:
                    parts = line.split(":")
                    proxy_data = {"host": parts[0], "port": parts[1] if len(parts) > 1 else "8080"}
            elif format_type == "protocol://ip:port":
                if "://" in line:
                    protocol, rest = line.split("://", 1)
                    parts = rest.split(":")
                    proxy_data = {"protocol": protocol, "host": parts[0], "port": parts[1] if len(parts) > 1 else "8080"}
                else:
                    parts = line.split(":")
                    proxy_data = {"host": parts[0], "port": parts[1] if len(parts) > 1 else "8080"}

            if proxy_data.get("host"):
                result = add_proxy(proxy_data)
                if result.get("success"):
                    imported += 1
                else:
                    errors.append(f"{line}: {result.get('error', 'Unknown error')}")
        except Exception as e:
            errors.append(f"{line}: {e}")
    return {"success": True, "imported": imported, "errors": errors, "total_lines": len(lines)}


def update_proxy(proxy_id: str, body: dict) -> dict:
    """Update an existing proxy."""
    config = load_proxy_config()
    proxies = config.get("proxies", [])
    for i, proxy in enumerate(proxies):
        if proxy.get("id") == proxy_id:
            proxy.update({
                "host": body.get("host", proxy.get("host")),
                "port": int(body.get("port", proxy.get("port", 8080))),
                "username": body.get("username", proxy.get("username", "")),
                "password": body.get("password", proxy.get("password", "")),
                "protocol": body.get("type", body.get("protocol", proxy.get("protocol", "http"))),
                "country": body.get("country", proxy.get("country", "XX")),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            })
            auth = f"{proxy['username']}:{proxy['password']}@" if proxy.get("username") else ""
            proxy["url"] = f"{proxy['protocol']}://{auth}{proxy['host']}:{proxy['port']}"
            config["proxies"][i] = proxy
            if save_proxy_config(config):
                return {"success": True, "proxy": proxy}
            return {"success": False, "error": "Failed to save"}
    return {"success": False, "error": "Proxy not found"}


# ---------------------------------------------------------------------------
# Route Handlers
# ---------------------------------------------------------------------------

def handle_get_proxy_list(handler: BaseHTTPRequestHandler):
    """GET /api/proxy/list"""
    _state["send_json"](handler, get_proxy_list())


def handle_post_proxy_add(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/proxy/add"""
    send = _state["send_json"]
    proxy_data = body if body else {}
    result = add_proxy(proxy_data)
    send(handler, result, 200 if result.get("success") else 400)


def handle_post_proxy_test(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/proxy/test"""
    proxy_data = body if body else {}
    _state["send_json"](handler, test_proxy_connection(proxy_data))


def handle_post_proxy_test_bulk(handler: BaseHTTPRequestHandler):
    """POST /api/proxy/test-bulk"""
    _state["send_json"](handler, test_all_proxies())


def handle_post_proxy_import(handler: BaseHTTPRequestHandler, body: dict):
    """POST /api/proxy/import"""
    proxies_text = body.get("proxies", "") if body else ""
    format_type = body.get("format", "ip:port") if body else "ip:port"
    _state["send_json"](handler, import_proxies(proxies_text, format_type))


def handle_post_proxy_remove_dead(handler: BaseHTTPRequestHandler):
    """POST /api/proxy/remove-dead"""
    _state["send_json"](handler, remove_dead_proxies())


def handle_delete_proxy(handler: BaseHTTPRequestHandler, proxy_id: str):
    """DELETE /api/proxy/<id>"""
    send = _state["send_json"]
    result = delete_proxy(proxy_id)
    send(handler, result, 200 if result.get("success") else 404)


def handle_put_proxy(handler: BaseHTTPRequestHandler, proxy_id: str, body: dict):
    """PUT /api/proxy/<id>"""
    send = _state["send_json"]
    if not body:
        send(handler, {"error": "No data provided"}, 400)
        return
    result = update_proxy(proxy_id, body)
    if result.get("success"):
        send(handler, result)
    elif result.get("error") == "Proxy not found":
        send(handler, result, 404)
    else:
        send(handler, result, 500)
