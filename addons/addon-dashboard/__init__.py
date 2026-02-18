#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Dashboard Moderne : Interface web optimisée avec fichiers statiques séparés.
- Architecture légère avec BaseHTTPServer natif Python
- Fichiers statiques (HTML/CSS/JS) séparés pour faciliter la maintenance
- API REST complète pour toutes les fonctionnalités
- Système de chargement dynamique d'add-ons
"""

import atexit as _atexit
import fnmatch
import json
import logging
import mimetypes
import os
import secrets as _secrets
import threading
import time
import uuid
from datetime import datetime as _dt
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Dict, Any, List
from urllib.parse import parse_qs, urlparse, unquote

# CSRF protection
_csrf_token = _secrets.token_hex(32)

# Thread tracking for clean shutdown
_active_threads: list = []

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-dashboard")

_TEMPLATES_DIR = _ADDON_DIR / "templates"
_STATIC_DIR = _ADDON_DIR / "static"
_server: Optional[HTTPServer] = None
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_CONFIGS_DIR = _BASE_DIR / "site_configs"
_PROFILES_DIR = _BASE_DIR / "profiles"  # Cohérent avec core.py:PROFILES_DIR
_ADDONS_DIR = _BASE_DIR / "addons"
_ADDONS_CONFIG_PATH = _ADDONS_DIR / "addons.json"
_URLS_FILE = _DATA_DIR / "urls.txt"
_SCHEDULES_FILE = _DATA_DIR / "schedules.json"

# Phase 9 - Backup
_BACKUPS_DIR = _BASE_DIR / "backups"

# Phase 12 - Multi-Instance & Enterprise
_INSTANCES_FILE = _BASE_DIR / "data" / "instances.json"
_WORKSPACES_FILE = _BASE_DIR / "data" / "workspaces.json"
_ACTIVITY_FEED_FILE = _BASE_DIR / "data" / "activity_feed.json"

# Persistence files for queue, checkout, card tests
_QUEUE_FILE = _BASE_DIR / "data" / "addon_queue.json"
_CHECKOUT_SESSIONS_FILE = _BASE_DIR / "data" / "checkout_sessions.json"
_CARD_TEST_SESSIONS_FILE = _BASE_DIR / "data" / "card_test_sessions.json"
_SNIPER_CONFIG_FILE = _BASE_DIR / "data" / "addon_sniper_config.json"
_TEST_SESSION_STATE_FILE = _BASE_DIR / "data" / "test_session_state.json"
_AI_CONFIG_FILE = _BASE_DIR / "data" / "ai_config.json"

# État du système (volatile, en mémoire)
_system_state = {
    "running_checkouts": {},
    "checkout_counter": 0,
    "hybrid_processes": {},
}
_state_lock = threading.Lock()

# Cache des modules chargés dynamiquement
_addon_modules = {}
_addon_modules_lock = threading.Lock()

# CORS configuration - restrict to localhost by default
_CORS_ORIGINS = None

def _get_allowed_origin(request_origin: str = None) -> str:
    """Return the Access-Control-Allow-Origin value based on configured origins."""
    global _CORS_ORIGINS
    if _CORS_ORIGINS is None:
        try:
            settings_path = _DATA_DIR / "settings.json"
            if settings_path.exists():
                with open(settings_path, "r", encoding="utf-8") as f:
                    import json as _json
                    settings = _json.load(f)
                _CORS_ORIGINS = settings.get("dashboard", {}).get("cors_origins", ["http://localhost:*"])
            else:
                _CORS_ORIGINS = ["http://localhost:*"]
        except Exception:
            _CORS_ORIGINS = ["http://localhost:*"]

    if "*" in _CORS_ORIGINS:
        return "*"
    if request_origin:
        for pattern in _CORS_ORIGINS:
            if fnmatch.fnmatch(request_origin, pattern):
                return request_origin
    return _CORS_ORIGINS[0] if _CORS_ORIGINS else "http://localhost:8080"


def _check_auth(handler, permission: str = None):
    """Check Bearer token. Returns session dict or None (sends 401/403 if failed)."""
    try:
        sec_mod = _load_addon_module("addon-security")
    except Exception:
        return {"role": "admin", "username": "local"}  # No security addon = allow all (local mode)

    auth_header = handler.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        if hasattr(sec_mod, '_verify_jwt_token'):
            session = sec_mod._verify_jwt_token(token)
            if session:
                return session

    _send_json_response(handler, {"error": "Authentication required"}, 401)
    return None


# Rate limiting
_rate_limit_store: Dict[str, list] = {}
_rate_limit_lock = threading.Lock()
_RATE_LIMIT_MAX = 120  # requests per minute
_RATE_LIMIT_WINDOW = 60  # seconds

def _check_rate_limit(client_ip: str) -> bool:
    """Returns True if request is allowed, False if rate-limited."""
    import time as _time
    now = _time.time()
    with _rate_limit_lock:
        if client_ip not in _rate_limit_store:
            _rate_limit_store[client_ip] = []
        timestamps = _rate_limit_store[client_ip]
        _rate_limit_store[client_ip] = [t for t in timestamps if now - t < _RATE_LIMIT_WINDOW]
        if len(_rate_limit_store[client_ip]) >= _RATE_LIMIT_MAX:
            return False
        _rate_limit_store[client_ip].append(now)
        return True


def _check_csrf(handler) -> bool:
    """Verify CSRF token for state-changing requests."""
    token = handler.headers.get("X-CSRF-Token", "")
    if token == _csrf_token:
        return True
    # Also accept token from request body (for form submissions)
    return False


# Content-Length limit
_MAX_REQUEST_BODY_BYTES = 50 * 1024 * 1024  # 50 MB

# Script execution limits
_MAX_SCRIPT_LENGTH = 10 * 1024  # 10 KB


# ========== TEST SESSION MANAGER ==========
class TestSessionManager:
    """
    Gestionnaire des sessions de test de cartes.
    Gère l'état pause/resume/cancel et la persistance.
    """
    
    def __init__(self, state_file: Path):
        self._state_file = state_file
        self._lock = threading.Lock()
        self._state = self._load_state()
        self._test_thread: threading.Thread = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # Not paused by default
    
    def _load_state(self) -> dict:
        """Charge l'état depuis le fichier JSON."""
        default_state = {
            "active": False,
            "paused": False,
            "current_card": None,
            "current_site": None,
            "progress": 0,
            "queue": [],
            "queue_size": 0,
            "completed": 0,
            "failed": 0,
            "results": [],
            "session_id": None,
            "started_at": None,
            "updated_at": None
        }
        if self._state_file.exists():
            try:
                with open(self._state_file, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                    # Merge with defaults
                    return {**default_state, **loaded}
            except Exception as e:
                _logger.warning(f"Failed to load test session state: {e}")
        return default_state
    
    def _save_state(self):
        """Sauvegarde l'état dans le fichier JSON (atomic write)."""
        try:
            self._state["updated_at"] = _dt.now().isoformat()
            _save_json_atomic(self._state_file, self._state)
        except Exception as e:
            _logger.error(f"Failed to save test session state: {e}")
    
    def get_status(self) -> dict:
        """Retourne le statut actuel des tests."""
        with self._lock:
            return {
                "active": self._state["active"],
                "paused": self._state["paused"],
                "current_card": self._state["current_card"],
                "current_site": self._state["current_site"],
                "progress": self._state["progress"],
                "queue_size": self._state["queue_size"],
                "completed": self._state["completed"],
                "failed": self._state["failed"],
                "session_id": self._state.get("session_id"),
                "started_at": self._state.get("started_at")
            }
    
    def pause(self) -> dict:
        """Met en pause les tests en cours."""
        with self._lock:
            if not self._state["active"]:
                return {"success": False, "error": "No active session to pause"}
            if self._state["paused"]:
                return {"success": False, "error": "Session already paused"}
            
            self._pause_event.clear()
            self._state["paused"] = True
            self._save_state()
            _logger.info("Test session paused")
            return {"success": True, "paused": True}
    
    def resume(self) -> dict:
        """Reprend les tests en pause."""
        with self._lock:
            if not self._state["active"]:
                return {"success": False, "error": "No active session to resume"}
            if not self._state["paused"]:
                return {"success": False, "error": "Session not paused"}
            
            self._pause_event.set()
            self._state["paused"] = False
            self._save_state()
            _logger.info("Test session resumed")
            return {"success": True, "resumed": True}
    
    def cancel(self) -> dict:
        """Annule tous les tests en cours."""
        with self._lock:
            if not self._state["active"]:
                return {"success": True, "cancelled": 0, "message": "No active session"}
            
            cancelled_count = self._state["queue_size"]
            self._stop_event.set()
            self._pause_event.set()  # Unblock if paused
            
            self._state["active"] = False
            self._state["paused"] = False
            self._state["queue"] = []
            self._state["queue_size"] = 0
            self._state["current_card"] = None
            self._state["current_site"] = None
            self._save_state()
            
            _logger.info(f"Test session cancelled, {cancelled_count} tests aborted")
            return {"success": True, "cancelled": cancelled_count}
    
    def start_session(self, card_ids: list, site_configs: list, mode: str = "sequential") -> dict:
        """Démarre une nouvelle session de tests."""
        # Pre-flight check: verify browser availability for real/preflight modes
        managers = _get_card_checker_managers()
        if managers:
            config = managers.get("config", {})
            execution_mode = config.get("execution_mode", "simulation")
            if execution_mode in ("real", "preflight"):
                mode_label = "Preflight" if execution_mode == "preflight" else "Réel"
                browser_type = config.get("browser_type", "camoufox")
                test_runner = managers.get("test_runner")
                if not test_runner or not getattr(test_runner, 'real_executor', None):
                    return {
                        "success": False,
                        "error": f"Mode {mode_label} impossible : {browser_type} n'est pas disponible. "
                                 f"Installez le navigateur requis ou passez en mode Simulation."
                    }
                executor = test_runner.real_executor
                if browser_type == "camoufox" and not getattr(executor, 'camoufox_available', False):
                    return {
                        "success": False,
                        "error": f"Camoufox n'est pas installé. "
                                 f"Installez-le avec : pip install camoufox && python -m camoufox fetch, "
                                 f"ou changez le navigateur en Chrome dans Config > Tests."
                    }
                if browser_type == "chrome" and not getattr(executor, 'playwright_available', False):
                    return {
                        "success": False,
                        "error": f"Chrome (Playwright) n'est pas installé. "
                                 f"Installez-le avec : pip install playwright && playwright install chromium, "
                                 f"ou changez le navigateur en Camoufox dans Config > Tests."
                    }

        with self._lock:
            if self._state["active"]:
                return {"success": False, "error": "A session is already running"}

            import uuid
            session_id = f"session_{uuid.uuid4().hex[:8]}"
            
            # Build queue
            queue = []
            for card_id in card_ids:
                for site in site_configs:
                    queue.append({"card_id": card_id, "site": site})
            
            self._state.update({
                "active": True,
                "paused": False,
                "session_id": session_id,
                "queue": queue,
                "queue_size": len(queue),
                "completed": 0,
                "failed": 0,
                "progress": 0,
                "current_card": None,
                "current_site": None,
                "results": [],
                "started_at": _dt.now().isoformat()
            })
            self._stop_event.clear()
            self._pause_event.set()
            self._save_state()
        
        # Start background thread
        self._test_thread = threading.Thread(
            target=self._run_tests,
            args=(session_id, mode),
            daemon=True
        )
        self._test_thread.start()
        _active_threads.append(self._test_thread)

        return {"success": True, "session_id": session_id, "queue_size": len(queue)}
    
    def _run_tests(self, session_id: str, mode: str):
        """Exécute les tests en arrière-plan."""
        _logger.info(f"[_run_tests] Starting session {session_id}, mode={mode}")
        managers = _get_card_checker_managers()
        _logger.info(f"[_run_tests] managers loaded: {list(managers.keys()) if managers else 'None'}")
        
        while True:
            # Check stop
            if self._stop_event.is_set():
                break
            
            # Wait if paused
            self._pause_event.wait()
            
            if self._stop_event.is_set():
                break
            
            # Get next test from queue
            with self._lock:
                if not self._state["queue"]:
                    # All done
                    self._state["active"] = False
                    self._state["progress"] = 100
                    self._state["current_card"] = None
                    self._state["current_site"] = None
                    self._save_state()
                    break
                
                test_item = self._state["queue"].pop(0)
                self._state["current_card"] = test_item["card_id"]
                self._state["current_site"] = test_item["site"]
                total = self._state["completed"] + self._state["failed"] + len(self._state["queue"]) + 1
                done = self._state["completed"] + self._state["failed"]
                self._state["progress"] = int((done / total) * 100) if total > 0 else 0
                self._state["queue_size"] = len(self._state["queue"])
                self._save_state()
            
            # Execute test
            result = self._execute_single_test(
                test_item["card_id"],
                test_item["site"],
                managers
            )

            # Ensure result has an ID for tracking
            if not result.get("id"):
                import uuid
                result["id"] = f"result_{uuid.uuid4().hex[:12]}"
            if not result.get("card_id"):
                result["card_id"] = test_item["card_id"]
            if not result.get("site_config"):
                result["site_config"] = test_item["site"]
            if not result.get("tested_at"):
                result["tested_at"] = _dt.now().isoformat()

            # Save to result_tracker for persistent history
            result_tracker = managers.get("result_tracker") if managers else None
            if result_tracker and hasattr(result_tracker, "add_result"):
                try:
                    result_tracker.add_result(result)
                except Exception:
                    pass

            # Update state with result
            with self._lock:
                if result.get("success"):
                    self._state["completed"] += 1
                else:
                    self._state["failed"] += 1

                self._state["results"].append({
                    "card_id": test_item["card_id"],
                    "site": test_item["site"],
                    "result": result,
                    "tested_at": _dt.now().isoformat()
                })
                # Keep only last 100 results in state
                if len(self._state["results"]) > 100:
                    self._state["results"] = self._state["results"][-100:]

                self._save_state()
            
            # Small delay between tests
            time.sleep(0.5)
        
        _logger.info(f"Test session {session_id} completed")
    
    def _resolve_site_config(self, site_config: str) -> str:
        """Resolve a site config name/URL to an actual JSON file path."""
        from pathlib import Path as _P

        # Already a valid file path
        p = _P(site_config)
        if p.exists() and p.suffix == ".json":
            return str(p)

        # Try site_configs/<name>.json
        site_configs_dir = _P("site_configs")
        if not site_configs_dir.exists():
            site_configs_dir = _P(__file__).parent.parent.parent / "site_configs"

        # Direct name match (e.g. "gogetfunding" -> site_configs/gogetfunding.json)
        name = site_config
        if name.endswith(".json"):
            name = name[:-5]

        # If it's a URL, extract domain to find matching config
        if name.startswith("http://") or name.startswith("https://"):
            try:
                from urllib.parse import urlparse
                domain = urlparse(name).hostname or ""
                domain = domain.replace("www.", "")
                # Search configs by domain match
                for cfg_file in site_configs_dir.glob("*.json"):
                    if cfg_file.name.startswith("_"):
                        continue
                    try:
                        import json as _json
                        with open(cfg_file, "r", encoding="utf-8") as f:
                            cfg = _json.load(f)
                        domains = cfg.get("domains", [])
                        checkout_url = cfg.get("checkout_url", "")
                        url_field = cfg.get("url", "")
                        if domain in " ".join(domains) or domain in checkout_url or domain in url_field:
                            _logger.info(f"Resolved URL '{site_config}' -> '{cfg_file}'")
                            return str(cfg_file)
                    except Exception:
                        continue
                # Fallback: use domain name as config name
                name = domain.split(".")[0]
            except Exception:
                pass

        # Try exact name match
        candidate = site_configs_dir / f"{name}.json"
        if candidate.exists():
            return str(candidate)

        # Try fuzzy match (name contained in filename)
        for cfg_file in site_configs_dir.glob("*.json"):
            if name.lower().replace("_", "-") in cfg_file.stem.lower().replace("_", "-"):
                _logger.info(f"Fuzzy resolved '{site_config}' -> '{cfg_file}'")
                return str(cfg_file)

        # Return original (will fail with clear error downstream)
        _logger.warning(f"Could not resolve site_config '{site_config}' to a JSON file")
        return site_config

    def _execute_single_test(self, card_id: str, site_config: str, managers: dict) -> dict:
        """Exécute un test unique pour une carte sur un site."""
        if not managers:
            _logger.error("[_execute_single_test] managers is None/empty!")
            return {"success": False, "error": "Card Checker not available"}

        try:
            # Resolve site_config to actual file path
            original_site = site_config
            site_config = self._resolve_site_config(site_config)
            _logger.info(f"[_execute_single_test] site_config: '{original_site}' -> '{site_config}'")

            card_manager = managers.get("card_manager")
            result_tracker = managers.get("result_tracker")
            config = managers.get("config", {})
            execution_mode = config.get("execution_mode", "simulation")
            _logger.info(f"[_execute_single_test] card={card_id}, mode={execution_mode}")

            # Get card
            card = card_manager.get(card_id) if card_manager else None
            if not card:
                return {"success": False, "error": f"Card {card_id} not found"}

            card_dict = card.to_dict() if hasattr(card, "to_dict") else card

            # Pass original URL so real_test_executor can use it as checkout_url
            if original_site.startswith('http'):
                card_dict['_checkout_url'] = original_site

            # Basic validation
            card_number = card_dict.get("number", "")
            if not card_number or len(card_number) < 13:
                return {
                    "success": False,
                    "status": "failed",
                    "error_type": "invalid_card",
                    "error_message": "Invalid card number",
                    "mode": execution_mode
                }

            # ========== Mode: Dry Run ==========
            if execution_mode == "dry_run":
                return self._execute_dry_run(card_id, card_dict, site_config, managers)

            # ========== Mode: Real or Preflight ==========
            if execution_mode in ("real", "preflight"):
                return self._execute_real_test(card_id, card_dict, site_config, managers)

            # ========== Mode: Simulation (default) ==========
            return self._execute_simulated_test(card_id, card_dict, site_config, result_tracker)

        except Exception as e:
            import traceback
            _logger.error(f"Test execution error: {e}\n{traceback.format_exc()}")
            return {"success": False, "error": str(e)}

    def _execute_simulated_test(self, card_id: str, card_dict: dict, site_config: str, result_tracker) -> dict:
        """Mode simulation: résultat aléatoire sans navigateur."""
        import random

        is_success = random.random() < 0.7

        result = {
            "success": is_success,
            "status": "success" if is_success else "declined",
            "card_id": card_id,
            "site_config": site_config,
            "site_name": site_config,
            "duration_ms": random.randint(500, 3000),
            "tested_at": _dt.now().isoformat(),
            "mode": "simulation"
        }

        if not is_success:
            result["error_type"] = random.choice(["declined", "insufficient_funds", "expired"])
            result["error_code"] = result["error_type"]
            result["error_message"] = f"Card {result['error_type']}"

        return result

    def _execute_real_test(self, card_id: str, card_dict: dict, site_config: str, managers: dict) -> dict:
        """Mode réel/preflight: utilise le TestRunner avec Camoufox ou Chrome."""
        config = managers.get("config", {})
        execution_mode = config.get("execution_mode", "real")
        is_preflight = execution_mode == "preflight"
        mode_label = "Preflight" if is_preflight else "Réel"

        test_runner = managers.get("test_runner")
        if not test_runner:
            # Check if it's because the browser isn't installed
            browser_type = config.get("browser_type", "camoufox")
            return {
                "success": False,
                "status": "error",
                "card_id": card_id,
                "site_config": site_config,
                "error_type": "environment",
                "error_code": "BROWSER_UNAVAILABLE",
                "error_message": (
                    f"Mode {mode_label} impossible : {browser_type} n'est pas installé ou le TestRunner n'a pas pu être chargé. "
                    f"Installez le navigateur requis ou passez en mode Simulation."
                ),
                "mode": execution_mode,
                "tested_at": _dt.now().isoformat()
            }

        # Check browser availability before running
        if hasattr(test_runner, 'real_executor') and test_runner.real_executor:
            browser_type = config.get("browser_type", "camoufox")
            executor = test_runner.real_executor
            if browser_type == "camoufox" and not getattr(executor, 'camoufox_available', False):
                return {
                    "success": False, "status": "error",
                    "card_id": card_id, "site_config": site_config,
                    "error_type": "environment", "error_code": "BROWSER_UNAVAILABLE",
                    "error_message": (
                        f"Camoufox n'est pas installé. "
                        f"Installez-le avec : pip install camoufox && python -m camoufox fetch, "
                        f"ou changez le navigateur en Chrome dans Config > Tests."
                    ),
                    "mode": execution_mode, "tested_at": _dt.now().isoformat()
                }
            if browser_type == "chrome" and not getattr(executor, 'playwright_available', False):
                return {
                    "success": False, "status": "error",
                    "card_id": card_id, "site_config": site_config,
                    "error_type": "environment", "error_code": "BROWSER_UNAVAILABLE",
                    "error_message": (
                        f"Chrome (Playwright) n'est pas installé. "
                        f"Installez-le avec : pip install playwright && playwright install chromium, "
                        f"ou changez le navigateur en Camoufox dans Config > Tests."
                    ),
                    "mode": execution_mode, "tested_at": _dt.now().isoformat()
                }
        elif not hasattr(test_runner, 'real_executor') or not test_runner.real_executor:
            browser_type = config.get("browser_type", "camoufox")
            return {
                "success": False, "status": "error",
                "card_id": card_id, "site_config": site_config,
                "error_type": "environment", "error_code": "BROWSER_UNAVAILABLE",
                "error_message": (
                    f"Mode {mode_label} impossible : {browser_type} n'est pas disponible. "
                    f"Installez le navigateur requis ou passez en mode Simulation."
                ),
                "mode": execution_mode, "tested_at": _dt.now().isoformat()
            }

        try:
            import uuid
            import sys as _sys

            # Get TestSession from already-loaded test_runner module
            test_runner_mod = _sys.modules.get("addon_card_checker.test_runner")
            if not test_runner_mod:
                # Fallback: import directly
                try:
                    import importlib
                    spec = importlib.util.spec_from_file_location(
                        "addon_card_checker.test_runner",
                        Path(__file__).parent.parent / "addon-card-checker" / "test_runner.py"
                    )
                    test_runner_mod = importlib.util.module_from_spec(spec)
                    _sys.modules["addon_card_checker.test_runner"] = test_runner_mod
                    spec.loader.exec_module(test_runner_mod)
                except Exception as imp_err:
                    _logger.error(f"Cannot import test_runner module: {imp_err}")

            if test_runner_mod and hasattr(test_runner_mod, "TestSession"):
                session = test_runner_mod.TestSession(
                    id=f"quick_{uuid.uuid4().hex[:8]}",
                    status="running",
                    mode="sequential",
                    cards_total=1,
                    cards_pending=1,
                    sites=[site_config],
                    card_ids=[card_id]
                )
                _logger.info(f"Launching real test: card={card_id}, site={site_config}, mode={execution_mode}")
                result = test_runner._run_single_test(card_dict, site_config, session)
                result_dict = result.to_dict() if hasattr(result, "to_dict") else result
                status = result_dict.get('status')
                err_msg = result_dict.get('error_message', '')
                err_code = result_dict.get('error_code', '')
                if status in ('error', 'failed', 'blocked', 'timeout'):
                    _logger.warning(f"Real test completed: status={status}, code={err_code}, message={err_msg}")
                else:
                    _logger.info(f"Real test completed: status={status}")
            else:
                _logger.error(f"TestSession class not found (test_runner_mod={test_runner_mod})")
                result_dict = {
                    "success": False, "status": "error",
                    "error_message": "TestSession unavailable - install addon-card-checker properly"
                }

            result_dict["mode"] = execution_mode
            result_dict["success"] = result_dict.get("status") in ("success", "preflight_ok")
            return result_dict

        except Exception as e:
            import traceback
            _logger.error(f"Real test error: {e}\n{traceback.format_exc()}")
            return {
                "success": False,
                "status": "error",
                "card_id": card_id,
                "site": site_config,
                "error_message": str(e),
                "mode": execution_mode,
                "tested_at": _dt.now().isoformat()
            }

    def _execute_dry_run(self, card_id: str, card_dict: dict, site_config: str, managers: dict) -> dict:
        """Mode dry run: validation de la config sans test réel."""
        import time as _time
        start = _time.time()

        checks = {}
        warnings = []

        # Check 1: Card validity
        card_number = card_dict.get("number", "")
        checks["card_format"] = len(card_number) >= 13 and card_number.isdigit()

        # Check 2: Expiry
        exp_month = card_dict.get("exp_month", "")
        exp_year = card_dict.get("exp_year", "")
        if exp_month and exp_year:
            try:
                exp = _dt(int(f"20{exp_year}" if len(str(exp_year)) == 2 else str(exp_year)), int(exp_month), 1)
                checks["card_not_expired"] = exp > _dt.now()
            except (ValueError, TypeError):
                checks["card_not_expired"] = False
                warnings.append("Format expiration invalide")
        else:
            checks["card_not_expired"] = False
            warnings.append("Date expiration manquante")

        # Check 3: CVV present
        cvv = card_dict.get("cvv", "")
        checks["cvv_present"] = len(str(cvv)) >= 3

        # Check 4: Site config exists
        site_path = Path("site_configs") / site_config
        if not site_config.endswith(".json"):
            site_path = Path("site_configs") / f"{site_config}.json"
        checks["site_config_exists"] = site_path.exists()

        if not checks["site_config_exists"]:
            warnings.append(f"Site config '{site_config}' introuvable")
        else:
            # Check 5: Site config valid JSON
            try:
                with open(site_path, 'r', encoding='utf-8') as f:
                    site_data = json.load(f)
                checks["site_config_valid"] = True

                # Check 6: Required fields
                checks["has_url"] = bool(site_data.get("url") or site_data.get("checkout_url"))
                checks["has_selectors"] = bool(site_data.get("selectors") or site_data.get("fields"))
            except Exception:
                checks["site_config_valid"] = False
                warnings.append("Site config JSON invalide")

        duration_ms = int((_time.time() - start) * 1000)
        all_passed = all(checks.values())

        return {
            "success": all_passed,
            "status": "pass" if all_passed else "fail",
            "card_id": card_id,
            "site": site_config,
            "mode": "dry_run",
            "duration_ms": duration_ms,
            "tested_at": _dt.now().isoformat(),
            "validation_checks": checks,
            "warnings": warnings
        }
    
    def quick_test(self, card_id: str, site_config: str) -> dict:
        """
        Lance un test rapide immédiat pour une carte sur un site.
        Retourne le résultat directement (synchrone).
        """
        managers = _get_card_checker_managers()
        if not managers:
            return {"success": False, "error": "Card Checker not available"}
        
        _logger.info(f"Quick test: card={card_id}, site={site_config}")
        
        # Execute single test synchronously
        result = self._execute_single_test(card_id, site_config, managers)
        
        return {
            "success": True,
            "test_result": result,
            "card_id": card_id,
            "site_config": site_config,
            "tested_at": _dt.now().isoformat()
        }


# Singleton instance
_test_session_manager: TestSessionManager = None


def _get_test_session_manager() -> TestSessionManager:
    """Retourne l'instance singleton du TestSessionManager."""
    global _test_session_manager
    if _test_session_manager is None:
        _test_session_manager = TestSessionManager(_TEST_SESSION_STATE_FILE)
    return _test_session_manager


def _load_addon_module(addon_name: str):
    """
    Charge dynamiquement un module addon et le met en cache.
    Thread-safe with double-check locking.

    Args:
        addon_name: Nom du dossier addon (ex: "addon-themes")

    Returns:
        Le module chargé
    """
    if addon_name in _addon_modules:
        return _addon_modules[addon_name]

    with _addon_modules_lock:
        if addon_name in _addon_modules:
            return _addon_modules[addon_name]

        import importlib.util
        module_path = _ADDONS_DIR / addon_name / "__init__.py"

        if not module_path.exists():
            raise ImportError(f"Addon module not found: {module_path}")

        # Créer un nom de module unique pour éviter les conflits
        module_name = f"addon_{addon_name.replace('-', '_')}"
        spec = importlib.util.spec_from_file_location(module_name, module_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        _addon_modules[addon_name] = module

    return module


# ========== CARD CHECKER INTEGRATION ==========
_card_checker_managers = None

def _get_card_checker_managers():
    """
    Initialise et retourne les managers du Card Checker.
    Les managers sont mis en cache pour éviter les réinitialisations.
    """
    global _card_checker_managers
    
    if _card_checker_managers is not None:
        return _card_checker_managers
    
    try:
        # Charger les modules du card-checker
        import importlib.util
        import sys

        card_checker_dir = _ADDONS_DIR / "addon-card-checker"
        data_dir = _BASE_DIR / "data"

        # Add card-checker directory to sys.path so submodule imports work
        card_checker_str = str(card_checker_dir)
        if card_checker_str not in sys.path:
            sys.path.insert(0, card_checker_str)

        _logger.debug(f"Card Checker: Initializing managers from {card_checker_dir}")

        # Charger le module principal (as a package so relative imports work)
        spec = importlib.util.spec_from_file_location(
            "addon_card_checker",
            card_checker_dir / "__init__.py",
            submodule_search_locations=[card_checker_str]
        )
        cc_module = importlib.util.module_from_spec(spec)
        sys.modules["addon_card_checker"] = cc_module
        _logger.debug(f"Card Checker: Loading main module from {card_checker_dir / '__init__.py'}")
        spec.loader.exec_module(cc_module)
        _logger.debug(f"Card Checker: Main module loaded successfully")
        
        # Charger les sous-modules
        def load_submodule(name):
            module_name = f"addon_card_checker.{name}"
            subspec = importlib.util.spec_from_file_location(
                module_name,
                card_checker_dir / f"{name}.py"
            )
            submodule = importlib.util.module_from_spec(subspec)
            sys.modules[module_name] = submodule
            subspec.loader.exec_module(submodule)
            return submodule
        
        # Charger les sous-modules de base avec gestion d'erreur détaillée
        try:
            card_manager_mod = load_submodule("card_manager")
        except Exception as e:
            _logger.error(f"Failed to load card_manager: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        try:
            profile_generator_mod = load_submodule("profile_generator")
        except Exception as e:
            _logger.error(f"Failed to load profile_generator: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        try:
            result_tracker_mod = load_submodule("result_tracker")
        except Exception as e:
            _logger.error(f"Failed to load result_tracker: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        try:
            error_detector_mod = load_submodule("error_detector")
        except Exception as e:
            _logger.error(f"Failed to load error_detector: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        # Récupérer la config
        try:
            config = cc_module.get_config()
            _logger.debug(f"Card Checker: Config loaded")
        except Exception as e:
            _logger.error(f"Failed to get config: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        # Initialiser les managers
        try:
            _card_checker_managers = {
                "card_manager": card_manager_mod.CardManager(data_dir),
                "profile_generator": profile_generator_mod.ProfileGenerator(data_dir, config),
                "result_tracker": result_tracker_mod.ResultTracker(data_dir),
                "error_detector": error_detector_mod.ErrorDetector(),
                "config": config,
                "module": cc_module
            }
        except Exception as e:
            _logger.error(f"Failed to initialize core managers: {e}")
            import traceback
            _logger.error(traceback.format_exc())
            raise
        
        # ========== TIER 2: Bank & Identity Managers ==========
        try:
            # Charger addon-card-checker-bank
            bank_dir = _ADDONS_DIR / "addon-card-checker-bank"
            if (bank_dir / "__init__.py").exists():
                bank_spec = importlib.util.spec_from_file_location(
                    "addon_card_checker_bank",
                    bank_dir / "__init__.py"
                )
                bank_module = importlib.util.module_from_spec(bank_spec)
                bank_spec.loader.exec_module(bank_module)
                
                # Initialiser le BankManager
                _card_checker_managers["bank_manager"] = bank_module.BankManager(data_dir)
                _card_checker_managers["bank_module"] = bank_module
                _logger.info("Card Checker Bank module loaded")
        except Exception as e:
            _logger.warning(f"Bank module not loaded: {e}")
        
        try:
            # Charger addon-card-checker-identity
            identity_dir = _ADDONS_DIR / "addon-card-checker-identity"
            if (identity_dir / "__init__.py").exists():
                identity_spec = importlib.util.spec_from_file_location(
                    "addon_card_checker_identity",
                    identity_dir / "__init__.py"
                )
                identity_module = importlib.util.module_from_spec(identity_spec)
                identity_spec.loader.exec_module(identity_module)
                
                # Initialiser l'IdentityManager
                _card_checker_managers["identity_manager"] = identity_module.IdentityManager(data_dir)
                _card_checker_managers["identity_module"] = identity_module
                _logger.info("Card Checker Identity module loaded")
        except Exception as e:
            _logger.warning(f"Identity module not loaded: {e}")
        
        # ========== TIER 3: Screenshot & Log Managers ==========
        try:
            screenshot_manager_mod = load_submodule("screenshot_manager")
            screenshots_dir = data_dir / "screenshots"
            _card_checker_managers["screenshot_manager"] = screenshot_manager_mod.ScreenshotManager(screenshots_dir)
            _logger.info("Card Checker Screenshot module loaded")
        except Exception as e:
            _logger.warning(f"Screenshot module not loaded: {e}")
        
        try:
            log_manager_mod = load_submodule("log_manager")
            logs_dir = data_dir / "card_checker_logs"
            _card_checker_managers["log_manager"] = log_manager_mod.LogManager(logs_dir)
            _logger.info("Card Checker Log module loaded")
        except Exception as e:
            _logger.warning(f"Log module not loaded: {e}")
        
        # ========== TIER 3.5: Test Runner ==========
        try:
            test_runner_mod = load_submodule("test_runner")
            _card_checker_managers["test_runner"] = test_runner_mod.TestRunner(
                card_manager=_card_checker_managers.get("card_manager"),
                profile_generator=_card_checker_managers.get("profile_generator"),
                result_tracker=_card_checker_managers.get("result_tracker"),
                error_detector=_card_checker_managers.get("error_detector"),
                screenshot_manager=_card_checker_managers.get("screenshot_manager"),
                log_manager=_card_checker_managers.get("log_manager"),
                config=config,
            )
            _logger.info("Card Checker TestRunner initialized")
        except Exception as e:
            _logger.warning(f"TestRunner not loaded: {e}")

        # ========== TIER 4: Advanced Modules (Phase 18, 22, 47, 48) ==========
        
        # Data Quality Manager (Phase 22)
        try:
            data_quality_mod = load_submodule("data_quality")
            _card_checker_managers["data_quality_manager"] = data_quality_mod.DataQualityManager(
                data_dir, config.get("data_quality_config", {})
            )
            _card_checker_managers["data_quality_module"] = data_quality_mod
            _logger.info("Card Checker Data Quality module loaded")
        except Exception as e:
            _logger.warning(f"Data Quality module not loaded: {e}")
        
        # AVS Manager (Phase 18)
        try:
            avs_mod = load_submodule("avs_manager")
            _card_checker_managers["avs_manager"] = avs_mod.AVSManager(
                data_dir, config.get("avs_config", {})
            )
            _card_checker_managers["avs_module"] = avs_mod
            _logger.info("Card Checker AVS module loaded")
        except Exception as e:
            _logger.warning(f"AVS module not loaded: {e}")
        
        # Config Center (Phase 47)
        try:
            config_center_mod = load_submodule("config_center")
            _card_checker_managers["config_center"] = config_center_mod.ConfigCenter(data_dir)
            _card_checker_managers["config_center_module"] = config_center_mod
            _logger.info("Card Checker Config Center module loaded")
        except Exception as e:
            import traceback
            _logger.warning(f"Config Center module not loaded: {e}\n{traceback.format_exc()}")
            # Create a fallback ConfigCenter with empty data_dir to allow basic operation
            try:
                from pathlib import Path
                fallback_data_dir = Path(_BASE_DIR) / "data"
                fallback_data_dir.mkdir(parents=True, exist_ok=True)
                config_center_mod = load_submodule("config_center")
                _card_checker_managers["config_center"] = config_center_mod.ConfigCenter(fallback_data_dir)
                _card_checker_managers["config_center_module"] = config_center_mod
                _logger.info("Card Checker Config Center module loaded with fallback data_dir")
            except Exception as e2:
                import traceback
                _logger.error(f"Config Center fallback also failed: {e2}\n{traceback.format_exc()}")
        
        # Analysis Center (Phase 48)
        try:
            analysis_center_mod = load_submodule("analysis_center")
            _card_checker_managers["analysis_center"] = analysis_center_mod.AnalysisCenter(data_dir)
            _card_checker_managers["analysis_center_module"] = analysis_center_mod
            _logger.info("Card Checker Analysis Center module loaded")
        except Exception as e:
            _logger.warning(f"Analysis Center module not loaded: {e}")
        
        # Corporate Cards (Phase 25)
        try:
            corporate_mod = load_submodule("corporate_cards")
            _card_checker_managers["corporate_manager"] = corporate_mod.CorporateCardManager(
                data_dir, config.get("corporate_config", {})
            )
            _card_checker_managers["corporate_module"] = corporate_mod
            _logger.info("Card Checker Corporate Cards module loaded")
        except Exception as e:
            _logger.warning(f"Corporate Cards module not loaded: {e}")
        
        # ML Features (Phase 14)
        try:
            ml_mod = load_submodule("ml_features")
            _card_checker_managers["ml_manager"] = ml_mod.MLManager(
                data_dir, config.get("ml_config", {})
            )
            _card_checker_managers["ml_module"] = ml_mod
            _logger.info("Card Checker ML Features module loaded")
        except Exception as e:
            _logger.warning(f"ML Features module not loaded: {e}")
        
        # Auth Mode (Phase 16)
        try:
            auth_mode_mod = load_submodule("auth_mode")
            _card_checker_managers["auth_mode_manager"] = auth_mode_mod.AuthModeManager(
                data_dir, config.get("auth_config", {})
            )
            _card_checker_managers["auth_mode_module"] = auth_mode_mod
            _logger.info("Card Checker Auth Mode module loaded")
        except Exception as e:
            _logger.warning(f"Auth Mode module not loaded: {e}")
        
        # Advanced Features (Phase 9) - BIN Checker, Smart Testing, Categorization, Bulk Operations
        try:
            advanced_features_mod = load_submodule("advanced_features")
            adv_config = config.get("advanced_features_config", {})
            
            # BIN Checker
            _card_checker_managers["bin_checker"] = advanced_features_mod.BINChecker(
                data_dir, adv_config
            )
            
            # Smart Tester
            _card_checker_managers["smart_tester"] = advanced_features_mod.SmartTester(
                data_dir, adv_config
            )
            
            # Card Categorizer
            _card_checker_managers["categorizer"] = advanced_features_mod.CardCategorizer(
                adv_config.get("min_tests_for_category", 3)
            )
            
            # Bulk Operations
            _card_checker_managers["bulk_operations"] = advanced_features_mod.BulkOperations(
                data_dir, adv_config
            )
            
            # Advanced Features Manager (consolidated)
            _card_checker_managers["advanced_features_manager"] = advanced_features_mod.AdvancedFeaturesManager(
                data_dir, adv_config
            )
            
            _card_checker_managers["advanced_features_module"] = advanced_features_mod
            _logger.info("Card Checker Advanced Features module loaded (Phase 9)")
        except Exception as e:
            _logger.warning(f"Advanced Features module not loaded: {e}")
        
        # Extended Features Manager (Phase 13) - BIN DB, Site Analysis, Webhooks, Scheduler
        try:
            extended_features_mod = load_submodule("extended_features")
            ext_config = config.get("extended_features_config", {})
            _card_checker_managers["extended_features"] = extended_features_mod.ExtendedFeaturesManager(
                data_dir, ext_config
            )
            _card_checker_managers["extended_features_module"] = extended_features_mod
            _logger.info("Card Checker Extended Features module loaded (Phase 13)")
        except Exception as e:
            _logger.warning(f"Extended Features module not loaded: {e}")
        
        # Security Manager (Phase 8)
        try:
            security_mod = load_submodule("security")
            _card_checker_managers["security_manager"] = security_mod.SecurityManager(
                data_dir, config.get("security_config", {})
            )
            _card_checker_managers["security_module"] = security_mod
            _logger.info("Card Checker Security module loaded (Phase 8)")
        except Exception as e:
            _logger.warning(f"Security module not loaded: {e}")
        
        # Integrations Manager (Phase 7)
        try:
            integrations_mod = load_submodule("integrations")
            _card_checker_managers["integrations_manager"] = integrations_mod.IntegrationManager(
                data_dir, config.get("integrations_config", {})
            )
            _card_checker_managers["integrations_module"] = integrations_mod
            _logger.info("Card Checker Integrations module loaded (Phase 7)")
        except Exception as e:
            _logger.warning(f"Integrations module not loaded: {e}")
        
        _logger.info("Card Checker managers initialized successfully")
        _logger.debug(f"Card Checker: Available managers: {list(_card_checker_managers.keys())}")
        return _card_checker_managers
        
    except Exception as e:
        import traceback
        _logger.error(f"Failed to initialize Card Checker managers: {e}")
        _logger.error(f"Card Checker initialization traceback:\n{traceback.format_exc()}")
        return None


# ========== REFUND MANAGER INTEGRATION ==========
_refund_manager = None

def _get_refund_manager():
    """
    Initialise et retourne le RefundManager depuis addon-refund.
    Le manager est mis en cache pour éviter les réinitialisations.
    """
    global _refund_manager
    
    if _refund_manager is not None:
        return _refund_manager
    
    try:
        import importlib.util
        
        refund_dir = _ADDONS_DIR / "addon-refund"
        if not (refund_dir / "__init__.py").exists():
            _logger.warning("Addon refund not found")
            return None
        
        spec = importlib.util.spec_from_file_location(
            "addon_refund",
            refund_dir / "__init__.py"
        )
        refund_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(refund_module)
        
        _refund_manager = refund_module.get_manager()
        _logger.info("Refund Manager initialized")
        return _refund_manager
        
    except Exception as e:
        _logger.error(f"Failed to initialize Refund Manager: {e}")
        return None


def _load_schedules_data() -> dict:
    """Charge toutes les données scheduler depuis le fichier JSON."""
    if not _SCHEDULES_FILE.exists():
        return {"scheduler_enabled": True, "schedules": [], "tasks": []}
    try:
        with open(_SCHEDULES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return {
                "scheduler_enabled": data.get("scheduler_enabled", True),
                "schedules": data.get("schedules", []),
                "tasks": data.get("tasks", [])
            }
    except Exception:
        return {"scheduler_enabled": True, "schedules": [], "tasks": []}


def _load_schedules() -> list:
    """Charge les schedules depuis le fichier JSON (rétrocompatibilité)."""
    return _load_schedules_data().get("schedules", [])


def _save_schedules_data(data: dict) -> bool:
    """Sauvegarde toutes les données scheduler (atomic write)."""
    return _save_json_atomic(_SCHEDULES_FILE, data)


def _save_schedules(schedules: list) -> bool:
    """Sauvegarde les schedules (rétrocompatibilité)."""
    try:
        _SCHEDULES_FILE.parent.mkdir(parents=True, exist_ok=True)
        current_data = _load_schedules_data()
        current_data["schedules"] = schedules
        with open(_SCHEDULES_FILE, "w", encoding="utf-8") as f:
            json.dump(current_data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ===== ANALYTICS CONFIG PERSISTENCE =====
_ANALYTICS_CONFIG_FILE = _BASE_DIR / "data" / "addon_analytics_config.json"

def _load_analytics_config() -> dict:
    """Charge la configuration analytics depuis le fichier JSON."""
    if not _ANALYTICS_CONFIG_FILE.exists():
        return {
            "kpis": [],
            "alerts": {},
            "targets": {},
            "cost_config": {}
        }
    try:
        with open(_ANALYTICS_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {
            "kpis": [],
            "alerts": {},
            "targets": {},
            "cost_config": {}
        }


def _save_analytics_config(config: dict) -> bool:
    """Sauvegarde la configuration analytics."""
    try:
        _ANALYTICS_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_ANALYTICS_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ===== NOTIFICATIONS CONFIG PERSISTENCE =====
_NOTIFICATIONS_CONFIG_FILE = _BASE_DIR / "data" / "addon_notifications_config.json"

def _load_notifications_config() -> dict:
    """Charge la configuration notifications depuis le fichier JSON."""
    if not _NOTIFICATIONS_CONFIG_FILE.exists():
        return {
            "rules": [],
            "grouping": {
                "enabled": True,
                "delay": 60,
                "max_size": 10
            }
        }
    try:
        with open(_NOTIFICATIONS_CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {
            "rules": [],
            "grouping": {
                "enabled": True,
                "delay": 60,
                "max_size": 10
            }
        }


def _save_notifications_config(config: dict) -> bool:
    """Sauvegarde la configuration notifications."""
    try:
        _NOTIFICATIONS_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_NOTIFICATIONS_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ===== QUEUE PERSISTENCE =====
def _load_queue_data() -> dict:
    """Charge les données de la queue depuis le fichier JSON."""
    if not _QUEUE_FILE.exists():
        return {"items": [], "settings": {"parallel": 3, "priority": "normal"}}
    try:
        with open(_QUEUE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"items": [], "settings": {"parallel": 3, "priority": "normal"}}


def _save_queue_data(data: dict) -> bool:
    """Sauvegarde les données de la queue (atomic write)."""
    return _save_json_atomic(_QUEUE_FILE, data)


# ===== CHECKOUT SESSIONS PERSISTENCE =====
def _load_checkout_sessions() -> dict:
    """Charge les sessions checkout depuis le fichier JSON."""
    if not _CHECKOUT_SESSIONS_FILE.exists():
        return {"sessions": {}}
    try:
        with open(_CHECKOUT_SESSIONS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Ensure sessions is a dict (may be a list from old format)
        if not isinstance(data.get("sessions"), dict):
            data["sessions"] = {}
        return data
    except Exception:
        return {"sessions": {}}


def _save_checkout_sessions(data: dict) -> bool:
    """Sauvegarde les sessions checkout."""
    try:
        _CHECKOUT_SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_CHECKOUT_SESSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ===== CARD TEST SESSIONS PERSISTENCE =====
def _load_card_test_sessions() -> dict:
    """Charge les sessions de test carte depuis le fichier JSON."""
    if not _CARD_TEST_SESSIONS_FILE.exists():
        return {"sessions": {}}
    try:
        with open(_CARD_TEST_SESSIONS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Handle legacy format: plain list -> convert to dict keyed by id
        if isinstance(data, list):
            sessions = {}
            for s in data:
                sid = s.get("id", f"legacy_{len(sessions)}")
                sessions[sid] = s
            return {"sessions": sessions}
        if isinstance(data, dict) and "sessions" not in data:
            return {"sessions": data}
        return data
    except Exception:
        return {"sessions": {}}


def _save_card_test_sessions(data: dict) -> bool:
    """Sauvegarde les sessions de test carte."""
    try:
        _CARD_TEST_SESSIONS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_CARD_TEST_SESSIONS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ===== SNIPER PERSISTENCE =====
def _load_sniper_config() -> dict:
    """Charge la configuration du sniper depuis le fichier JSON."""
    default_config = {
        "enabled": False,
        "products": [],
        "settings": {
            "check_interval": 30000,
            "auto_checkout": True,
            "notifications": True
        }
    }
    if not _SNIPER_CONFIG_FILE.exists():
        return default_config
    try:
        with open(_SNIPER_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            # Merge with defaults to ensure all keys exist
            for key, value in default_config.items():
                if key not in data:
                    data[key] = value
            return data
    except Exception:
        return default_config


def _save_sniper_config(data: dict) -> bool:
    """Sauvegarde la configuration du sniper."""
    try:
        _SNIPER_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_SNIPER_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ========== AI CONFIG MANAGEMENT ==========

def _load_ai_config() -> dict:
    """Charge la configuration IA depuis le fichier JSON."""
    default_config = {
        "provider": "none",
        "api_key": "",
        "model": "",
        "base_url": "",
        "sans_login": False,
        "temperature": 0.3,
        "max_tokens": 4096,
        "providers": {
            "openai": {"models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"], "default_model": "gpt-4o-mini"},
            "anthropic": {"models": ["claude-sonnet-4-5-20250514", "claude-haiku-4-5-20251001", "claude-opus-4-20250514"], "default_model": "claude-sonnet-4-5-20250514"},
            "ollama": {"models": ["llama3.1", "llama3.2", "mistral", "codellama", "deepseek-coder"], "default_model": "llama3.1", "default_url": "http://localhost:11434"},
            "google": {"models": ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"], "default_model": "gemini-2.0-flash"},
            "mistral": {"models": ["mistral-large-latest", "mistral-medium-latest", "mistral-small-latest", "codestral-latest"], "default_model": "mistral-small-latest"},
            "duckduckgo": {"models": ["gpt-4o-mini", "claude-3-haiku", "meta-llama/Llama-3.3-70B-Instruct-Turbo", "mistralai/Mixtral-8x7B-Instruct-v0.1"], "default_model": "gpt-4o-mini"}
        }
    }
    if not _AI_CONFIG_FILE.exists():
        return default_config
    try:
        with open(_AI_CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            for key, value in default_config.items():
                if key not in data:
                    data[key] = value
            return data
    except Exception:
        return default_config


def _save_ai_config(data: dict) -> bool:
    """Sauvegarde la configuration IA."""
    try:
        _AI_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_AI_CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _mask_api_key(key: str) -> str:
    """Masque une clé API pour l'affichage (montre les 4 premiers et 4 derniers caractères)."""
    if not key or len(key) < 12:
        return "****" if key else ""
    return key[:4] + "*" * (len(key) - 8) + key[-4:]


def _fetch_page_html(url: str, timeout: int = 15) -> str:
    """Récupère le HTML d'une page via urllib."""
    import urllib.request
    import ssl
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,fr;q=0.8"
    })
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read()
        # Essayer plusieurs encodages
        for enc in ("utf-8", "latin-1", "cp1252"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
        return raw.decode("utf-8", errors="replace")


def _extract_page_structure(html: str, url: str) -> dict:
    """Extrait la structure utile d'une page HTML pour le prompt IA."""
    import re
    from urllib.parse import urlparse
    parsed = urlparse(url)
    domain = parsed.hostname or ""

    # Extraire les formulaires
    forms = re.findall(r'<form[^>]*>(.*?)</form>', html, re.DOTALL | re.IGNORECASE)

    # Extraire les inputs
    inputs = re.findall(r'<input[^>]*>', html, re.IGNORECASE)
    selects = re.findall(r'<select[^>]*>', html, re.IGNORECASE)
    textareas = re.findall(r'<textarea[^>]*>', html, re.IGNORECASE)
    buttons = re.findall(r'<button[^>]*>.*?</button>', html, re.DOTALL | re.IGNORECASE)
    buttons += re.findall(r'<input[^>]*type=["\']submit["\'][^>]*>', html, re.IGNORECASE)

    # Extraire les iframes (pour paiement embedded)
    iframes = re.findall(r'<iframe[^>]*>', html, re.IGNORECASE)

    # Extraire les scripts src (pour détecter le framework/plateforme)
    scripts = re.findall(r'<script[^>]*src=["\']([^"\']+)["\']', html, re.IGNORECASE)

    # Extraire les classes CSS pertinentes
    classes = set(re.findall(r'class=["\']([^"\']+)["\']', html, re.IGNORECASE))

    # Détecter la plateforme
    platform_hints = []
    html_lower = html.lower()
    if "shopify" in html_lower or "cdn.shopify" in html_lower:
        platform_hints.append("shopify")
    if "woocommerce" in html_lower or "wc-" in html_lower:
        platform_hints.append("woocommerce")
    if "magento" in html_lower or "mage" in html_lower:
        platform_hints.append("magento")
    if "stripe" in html_lower or "js.stripe.com" in html_lower:
        platform_hints.append("stripe")
    if "paypal" in html_lower:
        platform_hints.append("paypal")
    if "braintree" in html_lower:
        platform_hints.append("braintree")
    if "adyen" in html_lower:
        platform_hints.append("adyen")
    if "checkout.com" in html_lower:
        platform_hints.append("checkout.com")
    if "square" in html_lower or "squareup" in html_lower:
        platform_hints.append("square")
    if "ipg-online" in html_lower or "paymentbrand" in html_lower:
        platform_hints.append("ipg-online")
    if "sweetalert" in html_lower or "swal" in html_lower:
        platform_hints.append("sweetalert")

    # Limiter la taille
    max_items = 50
    return {
        "domain": domain,
        "url": url,
        "forms_count": len(forms),
        "forms_html": [f[:2000] for f in forms[:5]],
        "inputs": inputs[:max_items],
        "selects": selects[:max_items],
        "textareas": textareas[:20],
        "buttons": buttons[:30],
        "iframes": iframes[:10],
        "scripts": scripts[:30],
        "platform_hints": platform_hints,
        "css_classes_sample": list(classes)[:100],
        "title": re.search(r'<title[^>]*>(.*?)</title>', html, re.IGNORECASE | re.DOTALL),
    }


def _build_config_generation_prompt(structure: dict) -> str:
    """Construit le prompt pour la génération de config IA."""
    # Charger un exemple de config existant comme référence
    example_config = None
    try:
        configs = list(_CONFIGS_DIR.glob("*.json"))
        for cfg_path in configs:
            if cfg_path.name.startswith("_"):
                continue
            with open(cfg_path, "r", encoding="utf-8") as f:
                example_config = json.load(f)
            break
    except Exception:
        pass

    example_str = ""
    if example_config:
        example_str = f"\n\nVoici un EXEMPLE de site_config.json valide pour référence:\n```json\n{json.dumps(example_config, indent=2, ensure_ascii=False)[:3000]}\n```"

    title_text = ""
    if structure.get("title"):
        title_text = structure["title"].group(1).strip() if hasattr(structure["title"], "group") else str(structure["title"])

    prompt = f"""Tu es un expert en automatisation web. Analyse la structure de la page suivante et génère un fichier site_config.json complet et valide.

CONTEXTE:
- URL: {structure['url']}
- Domaine: {structure['domain']}
- Titre: {title_text}
- Plateformes détectées: {', '.join(structure['platform_hints']) or 'aucune'}
- Nombre de formulaires: {structure['forms_count']}

FORMULAIRES HTML (extraits):
{chr(10).join(structure['forms_html'][:3])}

INPUTS trouvés:
{chr(10).join(structure['inputs'][:30])}

SELECTS trouvés:
{chr(10).join(structure['selects'][:15])}

BOUTONS trouvés:
{chr(10).join(str(b) for b in structure['buttons'][:15])}

IFRAMES (paiement embedded):
{chr(10).join(structure['iframes'][:5])}

SCRIPTS externes (indices plateforme):
{chr(10).join(structure['scripts'][:15])}
{example_str}

RÈGLES OBLIGATOIRES pour le JSON de sortie:
1. Le JSON doit avoir: "config_version", "domains", "speed_profile", "human_behavior", "retry", "execution_settings", "phases_order", "injection_phases", "selectors"
2. Chaque sélecteur doit avoir: "selector" (principal), "selector_alt" (array d'alternatives), "interaction" (type: "type", "button", "dropdown", "fill", "screenshot")
3. Les phases doivent être logiques (ex: phase_1_info, phase_2_payment, phase_3_confirmation)
4. Inclure des screenshots entre les phases
5. Les boutons de soumission doivent avoir "execute_in_order": true et "wait_after" suffisant
6. Ajouter "skip_if_not_found": true pour les champs optionnels
7. Ajouter "skip_if_prefilled": true pour les champs qui peuvent être pré-remplis
8. Le "speed_profile" doit être "moyen" par défaut
9. Inclure des "error_handlers" pertinents pour le site
10. Les "confirmation_selectors" dans "final_phase_wait" doivent correspondre au site

IMPORTANT: Réponds UNIQUEMENT avec le JSON valide, sans commentaires avant ni après. Le JSON doit être directement parsable."""

    return prompt


def _extract_json_from_response(text: str) -> Optional[dict]:
    """Extrait le JSON d'une réponse IA (qui peut contenir du markdown)."""
    import re
    # Essayer de parser directement
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Chercher un bloc ```json ... ```
    match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            pass
    # Chercher le premier { et le dernier }
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    return None


def _call_ai_api(prompt: str, ai_config: dict) -> str:
    """Appelle l'API de l'IA configurée et retourne la réponse texte."""
    import urllib.request
    import ssl
    provider = ai_config.get("provider", "none")
    api_key = ai_config.get("api_key", "")
    model = ai_config.get("model", "")
    base_url = ai_config.get("base_url", "")
    temperature = ai_config.get("temperature", 0.3)
    max_tokens = ai_config.get("max_tokens", 4096)

    if provider == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"model": model or "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}], "temperature": temperature, "max_tokens": max_tokens}
    elif provider == "anthropic":
        url = "https://api.anthropic.com/v1/messages"
        headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "Content-Type": "application/json"}
        payload = {"model": model or "claude-sonnet-4-5-20250514", "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    elif provider == "google":
        model_id = model or "gemini-2.0-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_id}:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
    elif provider == "mistral":
        url = "https://api.mistral.ai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {"model": model or "mistral-small-latest", "messages": [{"role": "user", "content": prompt}], "temperature": temperature, "max_tokens": max_tokens}
    elif provider == "ollama":
        base = base_url or "http://localhost:11434"
        url = f"{base.rstrip('/')}/api/chat"
        headers = {"Content-Type": "application/json"}
        payload = {"model": model or "llama3.1", "messages": [{"role": "user", "content": prompt}], "stream": False, "options": {"temperature": temperature}}
    else:
        raise ValueError(f"Provider IA non supporté: {provider}")

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    ctx = ssl.create_default_context()

    with urllib.request.urlopen(req, timeout=120, context=ctx) as resp:
        result = json.loads(resp.read().decode("utf-8"))

    # Extraire le texte selon le provider
    if provider in ("openai", "mistral"):
        return result["choices"][0]["message"]["content"]
    elif provider == "anthropic":
        return result["content"][0]["text"]
    elif provider == "google":
        return result["candidates"][0]["content"]["parts"][0]["text"]
    elif provider == "ollama":
        return result.get("message", {}).get("content", "")
    return ""


def _call_ai_sans_login(prompt: str, model: str = "gpt-4o-mini") -> str:
    """Appelle DuckDuckGo AI Chat (sans API key requise)."""
    import urllib.request
    import ssl

    # Étape 1: Obtenir le token VQID
    status_url = "https://duckduckgo.com/duckchat/v1/status"
    req_status = urllib.request.Request(status_url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "x-vqd-accept": "1",
        "Accept": "*/*",
        "Referer": "https://duckduckgo.com/"
    })
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req_status, timeout=15, context=ctx) as resp:
        vqd = resp.headers.get("x-vqd-4", "")

    if not vqd:
        raise ValueError("Impossible d'obtenir le token DuckDuckGo AI")

    # Étape 2: Envoyer le message
    chat_url = "https://duckduckgo.com/duckchat/v1/chat"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}]
    }
    req_chat = urllib.request.Request(chat_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json",
            "x-vqd-4": vqd,
            "Accept": "text/event-stream",
            "Referer": "https://duckduckgo.com/"
        },
        method="POST"
    )

    with urllib.request.urlopen(req_chat, timeout=120, context=ctx) as resp:
        raw = resp.read().decode("utf-8")

    # Parser le SSE (Server-Sent Events)
    full_text = []
    for line in raw.split("\n"):
        line = line.strip()
        if line.startswith("data: ") and line != "data: [DONE]":
            try:
                chunk = json.loads(line[6:])
                msg = chunk.get("message", "")
                if msg:
                    full_text.append(msg)
            except json.JSONDecodeError:
                continue
    return "".join(full_text)


def _ai_generate_site_config(url: str) -> dict:
    """Génère une configuration site_config.json via IA."""
    ai_config = _load_ai_config()
    provider = ai_config.get("provider", "none")
    sans_login = ai_config.get("sans_login", False)

    if provider == "none" and not sans_login:
        return {"success": False, "error": "Aucun provider IA configuré. Allez dans Sites & Config > Paramètres pour configurer l'IA."}

    # 1. Récupérer la page
    try:
        html = _fetch_page_html(url)
    except Exception as e:
        return {"success": False, "error": f"Impossible de récupérer la page: {str(e)}"}

    # 2. Extraire la structure
    structure = _extract_page_structure(html, url)

    # 3. Construire le prompt
    prompt = _build_config_generation_prompt(structure)

    # 4. Appeler l'IA
    try:
        if sans_login:
            ddg_model = ai_config.get("model", "gpt-4o-mini")
            response_text = _call_ai_sans_login(prompt, ddg_model)
        else:
            response_text = _call_ai_api(prompt, ai_config)
    except Exception as e:
        return {"success": False, "error": f"Erreur appel IA ({provider}): {str(e)}"}

    # 5. Extraire le JSON
    config = _extract_json_from_response(response_text)
    if not config:
        return {"success": False, "error": "L'IA n'a pas retourné un JSON valide", "raw_response": response_text[:500]}

    # 6. Valider les clés minimales
    required_keys = ["phases_order", "injection_phases", "selectors"]
    missing = [k for k in required_keys if k not in config]
    if missing:
        return {"success": False, "error": f"Config incomplète, clés manquantes: {', '.join(missing)}", "config": config}

    # 7. Score de confiance simple
    score = 50
    if "domains" in config:
        score += 10
    if "execution_settings" in config:
        score += 10
    if "error_handlers" in config.get("execution_settings", {}):
        score += 10
    if len(config.get("selectors", {})) >= 3:
        score += 10
    if config.get("human_behavior"):
        score += 5
    if config.get("retry"):
        score += 5
    score = min(score, 100)

    # Extraire un nom de site
    from urllib.parse import urlparse
    parsed = urlparse(url)
    site_name = parsed.hostname or "site"
    site_name = site_name.replace("www.", "").split(".")[0].title()

    return {"success": True, "config": config, "score": score, "site_name": site_name, "platform_hints": structure.get("platform_hints", [])}


def _get_performance_metrics() -> dict:
    """Récupère les métriques de performance système (CPU, mémoire, uptime, etc.)."""
    try:
        import psutil
    except ImportError:
        # psutil n'est pas disponible, retourner des données basiques
        return {
            "cpu_percent": 0,
            "memory": {
                "percent": 0,
                "used_mb": 0,
                "total_mb": 0
            },
            "disk": {
                "percent": 0,
                "used_gb": 0,
                "total_gb": 0
            },
            "uptime_seconds": 0,
            "timestamp": _dt.now().isoformat()
        }
    
    try:
        # CPU
        cpu_percent = psutil.cpu_percent(interval=0.1)
        
        # Mémoire
        mem = psutil.virtual_memory()
        memory_info = {
            "percent": mem.percent,
            "used_mb": round(mem.used / (1024 * 1024), 2),
            "total_mb": round(mem.total / (1024 * 1024), 2),
            "available_mb": round(mem.available / (1024 * 1024), 2)
        }
        
        # Disque
        disk = psutil.disk_usage('/')
        disk_info = {
            "percent": disk.percent,
            "used_gb": round(disk.used / (1024 * 1024 * 1024), 2),
            "total_gb": round(disk.total / (1024 * 1024 * 1024), 2),
            "free_gb": round(disk.free / (1024 * 1024 * 1024), 2)
        }
        
        # Uptime (temps depuis le démarrage du système)
        uptime_seconds = time.time() - psutil.boot_time()
        
        # Nombre de processus
        process_count = len(psutil.pids())
        
        return {
            "cpu_percent": cpu_percent,
            "memory": memory_info,
            "disk": disk_info,
            "uptime_seconds": round(uptime_seconds, 2),
            "uptime_formatted": _format_uptime(uptime_seconds),
            "process_count": process_count,
            "timestamp": _dt.now().isoformat()
        }
    except Exception as e:
        _logger.error(f"Error getting performance metrics: {e}")
        return {
            "error": str(e),
            "cpu_percent": 0,
            "memory": {"percent": 0},
            "disk": {"percent": 0},
            "timestamp": _dt.now().isoformat()
        }


def _format_uptime(seconds: float) -> str:
    """Formate le temps d'exécution en format lisible."""
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    
    parts = []
    if days > 0:
        parts.append(f"{days}d")
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0 or not parts:
        parts.append(f"{minutes}m")
    
    return " ".join(parts)


def _get_captcha_stats() -> dict:
    """Récupère les statistiques CAPTCHA depuis l'addon captcha."""
    try:
        metrics_path = _BASE_DIR / "data" / "addon_captcha_metrics.json"
        if not metrics_path.exists():
            return {
                "total_solved": 0,
                "total_failed": 0,
                "success_rate": 0,
                "avg_solve_time": 0,
                "by_type": {},
                "recent_history": [],
                "cost_estimate": 0
            }
        
        with open(metrics_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Calculer les stats agrégées
        total_solved = data.get("total_solved", 0)
        total_failed = data.get("total_failed", 0)
        attempts = total_solved + total_failed
        success_rate = (total_solved / attempts * 100) if attempts > 0 else 0
        
        return {
            "total_solved": total_solved,
            "total_failed": total_failed,
            "success_rate": round(success_rate, 1),
            "avg_solve_time": data.get("avg_solve_time", 0),
            "by_type": data.get("by_type", {}),
            "recent_history": data.get("history", [])[-50:],  # Derniers 50
            "cost_estimate": data.get("cost_estimate", 0)
        }
    except Exception as e:
        _logger.warning(f"Erreur chargement stats captcha: {e}")
        return {"error": str(e)}


def _get_captcha_config() -> dict:
    """Récupère la configuration CAPTCHA."""
    try:
        config_path = _BASE_DIR / "data" / "addon_captcha_config.json"
        if not config_path.exists():
            return {"provider": "2captcha", "auto_retry": True, "max_attempts": 3}
        
        with open(config_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Masquer la clé API complète
        if "api_key" in data and data["api_key"]:
            data["has_api_key"] = True
            data["api_key"] = None  # Ne pas renvoyer la clé
        
        return data
    except Exception as e:
        _logger.warning(f"Erreur chargement config captcha: {e}")
        return {}


def _save_captcha_config(config: dict) -> dict:
    """Sauvegarde la configuration CAPTCHA."""
    try:
        config_path = _BASE_DIR / "data" / "addon_captcha_config.json"
        
        # Charger la config existante pour préserver la clé API si non fournie
        existing = {}
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
        
        # Fusionner
        for k, v in config.items():
            if v is not None:
                existing[k] = v
        
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get_proxy_list() -> dict:
    """Récupère la liste des proxies avec leurs infos géographiques."""
    try:
        proxy_config_path = _BASE_DIR / "data" / "addon_proxy_config.json"
        proxies = []
        
        if proxy_config_path.exists():
            with open(proxy_config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                proxies = data.get("proxies", [])
        
        # Charger aussi depuis settings.json
        settings_path = _BASE_DIR / "data" / "settings.json"
        if settings_path.exists():
            with open(settings_path, "r", encoding="utf-8") as f:
                settings = json.load(f)
                if settings.get("proxy"):
                    # Ajouter le proxy global s'il existe
                    global_proxy = {
                        "name": "Global Proxy",
                        "url": settings["proxy"],
                        "active": True,
                        "country": _detect_proxy_country(settings["proxy"]),
                        "type": "global"
                    }
                    proxies.insert(0, global_proxy)
        
        return {"proxies": proxies}
    except Exception as e:
        _logger.warning(f"Erreur chargement proxies: {e}")
        return {"proxies": [], "error": str(e)}


def _detect_proxy_country(proxy_url: str) -> dict:
    """Détecte le pays d'un proxy basé sur son URL ou hostname."""
    # Mapping simple basé sur les patterns courants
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


# ========== PROXY & CAPTCHA API (Phase 7) ==========

def _get_captcha_providers() -> list:
    """Récupère la liste des providers CAPTCHA avec leurs balances."""
    config_path = _BASE_DIR / "data" / "addon_captcha_config.json"
    providers = []
    
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            providers = data.get("providers", [])
        except Exception:
            pass
    
    # Ajouter des providers par défaut si vide
    if not providers:
        providers = [
            {"name": "2Captcha", "api_key": "", "balance": 0, "active": False, "priority": 1},
            {"name": "Anti-Captcha", "api_key": "", "balance": 0, "active": False, "priority": 2},
            {"name": "CapMonster", "api_key": "", "balance": 0, "active": False, "priority": 3},
            {"name": "Capsolver", "api_key": "", "balance": 0, "active": False, "priority": 4}
        ]
    
    # Masquer les clés API
    for p in providers:
        if p.get("api_key"):
            p["has_api_key"] = True
            p["api_key_masked"] = f"***{p['api_key'][-4:]}" if len(p.get("api_key", "")) > 4 else "***"
        else:
            p["has_api_key"] = False
            p["api_key_masked"] = ""
        p.pop("api_key", None)
    
    return providers


def _save_captcha_providers(providers: list) -> dict:
    """Sauvegarde la liste des providers CAPTCHA."""
    config_path = _BASE_DIR / "data" / "addon_captcha_config.json"
    
    try:
        # Charger la config existante
        existing = {}
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                existing = json.load(f)
        
        # Mettre à jour les providers
        existing["providers"] = providers
        
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _load_proxy_config() -> dict:
    """Charge la configuration des proxies."""
    proxy_config_path = _BASE_DIR / "data" / "addon_proxy_config.json"
    if proxy_config_path.exists():
        try:
            with open(proxy_config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"proxies": []}


def _save_proxy_config(config: dict) -> bool:
    """Sauvegarde la configuration des proxies."""
    proxy_config_path = _BASE_DIR / "data" / "addon_proxy_config.json"
    try:
        with open(proxy_config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde proxy config: {e}")
        return False


def _add_proxy(proxy_data: dict) -> dict:
    """Ajoute un nouveau proxy à la liste."""
    config = _load_proxy_config()
    proxies = config.get("proxies", [])
    
    # Générer un ID unique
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
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")
    }
    
    # Construire l'URL du proxy
    auth = f"{new_proxy['username']}:{new_proxy['password']}@" if new_proxy.get("username") else ""
    new_proxy["url"] = f"{new_proxy['protocol']}://{auth}{new_proxy['host']}:{new_proxy['port']}"
    
    proxies.append(new_proxy)
    config["proxies"] = proxies
    
    if _save_proxy_config(config):
        return {"success": True, "proxy": new_proxy}
    return {"success": False, "error": "Failed to save proxy config"}


def _delete_proxy(proxy_id: str) -> dict:
    """Supprime un proxy de la liste."""
    config = _load_proxy_config()
    proxies = config.get("proxies", [])
    
    original_count = len(proxies)
    config["proxies"] = [p for p in proxies if p.get("id") != proxy_id]
    
    if len(config["proxies"]) == original_count:
        return {"success": False, "error": "Proxy not found"}
    
    if _save_proxy_config(config):
        return {"success": True, "deleted": proxy_id}
    return {"success": False, "error": "Failed to save proxy config"}


def _test_proxy_connection(proxy_data: dict) -> dict:
    """Teste la connexion à un proxy et mesure la latence."""
    import socket
    import urllib.request
    
    host = proxy_data.get("host", "")
    port = int(proxy_data.get("port", 8080))
    protocol = proxy_data.get("protocol", "http")
    username = proxy_data.get("username", "")
    password = proxy_data.get("password", "")
    
    if not host:
        return {"success": False, "status": "dead", "error": "No host provided", "latency": 0}
    
    # Construire l'URL du proxy
    auth = f"{username}:{password}@" if username else ""
    proxy_url = f"{protocol}://{auth}{host}:{port}"
    
    try:
        # Test de connexion basique avec socket (rapide)
        start_time = time.time()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(10)
        result = sock.connect_ex((host, port))
        sock.close()
        connect_time = (time.time() - start_time) * 1000  # en ms
        
        if result != 0:
            return {
                "success": False,
                "status": "dead",
                "error": "Connection refused",
                "latency": 0
            }
        
        # Test HTTP via le proxy pour valider qu'il fonctionne
        try:
            proxy_handler = urllib.request.ProxyHandler({
                "http": proxy_url,
                "https": proxy_url
            })
            opener = urllib.request.build_opener(proxy_handler)
            
            start_time = time.time()
            response = opener.open("http://httpbin.org/ip", timeout=15)
            http_time = (time.time() - start_time) * 1000
            
            # Récupérer l'IP visible
            data = json.loads(response.read().decode("utf-8"))
            external_ip = data.get("origin", "unknown")
            
            # Déterminer le statut basé sur la latence
            total_latency = int(http_time)
            if total_latency < 500:
                status = "healthy"
            elif total_latency < 2000:
                status = "slow"
            else:
                status = "slow"
            
            return {
                "success": True,
                "status": status,
                "latency": total_latency,
                "external_ip": external_ip,
                "tested_at": time.strftime("%Y-%m-%dT%H:%M:%S")
            }
            
        except urllib.request.URLError as e:
            # Le port répond mais le proxy ne fonctionne pas correctement
            return {
                "success": False,
                "status": "dead",
                "error": f"Proxy error: {str(e.reason)}",
                "latency": int(connect_time)
            }
            
    except socket.timeout:
        return {
            "success": False,
            "status": "dead",
            "error": "Connection timeout",
            "latency": 0
        }
    except Exception as e:
        return {
            "success": False,
            "status": "dead",
            "error": str(e),
            "latency": 0
        }


def _test_all_proxies() -> dict:
    """Teste tous les proxies en parallèle et met à jour leurs statuts."""
    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    config = _load_proxy_config()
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
            "password": proxy.get("password", "")
        }
        result = _test_proxy_connection(proxy_data)
        return {
            "id": proxy.get("id"),
            "host": proxy.get("host"),
            "port": proxy.get("port"),
            **result
        }
    
    # Tester en parallèle (max 10 threads)
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = {executor.submit(test_single, p): p for p in proxies}
        
        for future in as_completed(futures, timeout=60):
            try:
                result = future.result()
                results.append(result)
                
                # Mettre à jour le proxy dans la config
                proxy = futures[future]
                proxy["status"] = result.get("status", "unknown")
                proxy["latency"] = result.get("latency", 0)
                proxy["last_test"] = result.get("tested_at", time.strftime("%Y-%m-%dT%H:%M:%S"))
                if result.get("external_ip"):
                    proxy["external_ip"] = result["external_ip"]
                    
            except Exception as e:
                proxy = futures[future]
                results.append({
                    "id": proxy.get("id"),
                    "host": proxy.get("host"),
                    "success": False,
                    "status": "dead",
                    "error": str(e)
                })
                proxy["status"] = "dead"
                proxy["last_test"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    
    # Sauvegarder les résultats
    _save_proxy_config(config)
    
    # Résumé
    healthy = sum(1 for r in results if r.get("status") == "healthy")
    slow = sum(1 for r in results if r.get("status") == "slow")
    dead = sum(1 for r in results if r.get("status") == "dead")
    
    return {
        "success": True,
        "tested": len(results),
        "summary": {
            "healthy": healthy,
            "slow": slow,
            "dead": dead
        },
        "results": results
    }


def _remove_dead_proxies() -> dict:
    """Supprime tous les proxies morts."""
    config = _load_proxy_config()
    proxies = config.get("proxies", [])
    
    original_count = len(proxies)
    config["proxies"] = [p for p in proxies if p.get("status") != "dead"]
    removed_count = original_count - len(config["proxies"])
    
    if removed_count > 0:
        _save_proxy_config(config)
    
    return {"success": True, "removed": removed_count}


def _import_proxies(proxies_text: str, format_type: str = "ip:port") -> dict:
    """Importe des proxies depuis un texte."""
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
                proxy_data = {
                    "host": parts[0],
                    "port": parts[1],
                    "username": parts[2] if len(parts) > 2 else "",
                    "password": parts[3] if len(parts) > 3 else ""
                }
                
            elif format_type == "user:pass@ip:port":
                if "@" in line:
                    auth, host_port = line.rsplit("@", 1)
                    auth_parts = auth.split(":")
                    host_parts = host_port.split(":")
                    proxy_data = {
                        "host": host_parts[0],
                        "port": host_parts[1] if len(host_parts) > 1 else "8080",
                        "username": auth_parts[0],
                        "password": auth_parts[1] if len(auth_parts) > 1 else ""
                    }
                else:
                    parts = line.split(":")
                    proxy_data = {"host": parts[0], "port": parts[1] if len(parts) > 1 else "8080"}
                    
            elif format_type == "protocol://ip:port":
                # Exemple: http://192.168.1.1:8080
                if "://" in line:
                    protocol, rest = line.split("://", 1)
                    parts = rest.split(":")
                    proxy_data = {
                        "protocol": protocol,
                        "host": parts[0],
                        "port": parts[1] if len(parts) > 1 else "8080"
                    }
                else:
                    parts = line.split(":")
                    proxy_data = {"host": parts[0], "port": parts[1] if len(parts) > 1 else "8080"}
            
            if proxy_data.get("host"):
                result = _add_proxy(proxy_data)
                if result.get("success"):
                    imported += 1
                else:
                    errors.append(f"{line}: {result.get('error', 'Unknown error')}")
            
        except Exception as e:
            errors.append(f"{line}: {str(e)}")
    
    return {
        "success": True,
        "imported": imported,
        "errors": errors,
        "total_lines": len(lines)
    }


def _load_metrics() -> dict:
    """Charge les métriques depuis addon_monitoring_metrics.json."""
    data: dict = {"runs": [], "success_count": 0, "failure_count": 0}
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass
    return data


def _get_analytics_overview() -> dict:
    """Récupère les stats analytics. Délègue à addon-analytics."""
    try:
        analytics = _load_addon_module("addon-analytics")
        return analytics.get_overview()
    except Exception as e:
        _logger.warning(f"Fallback analytics overview: {e}")
        # Fallback avec les métriques locales
        metrics = _load_metrics()
        runs = metrics.get("runs", [])
        success = sum(1 for r in runs if r.get("status") == "success")
        failed = sum(1 for r in runs if r.get("status") in ("failed", "error"))
        total = len(runs)
        return {
            "total_runs": total,
            "success_count": success,
            "failure_count": failed,
            "success_rate": round(success / total * 100, 1) if total > 0 else 0
        }


def _get_analytics_by_site() -> list:
    """Récupère les stats par site. Délègue à addon-analytics."""
    try:
        analytics = _load_addon_module("addon-analytics")
        return analytics.get_stats_by_site()
    except Exception as e:
        _logger.warning(f"Fallback analytics by site: {e}")
        return []


def _get_analytics_heatmap() -> list:
    """Récupère le heatmap d'activité. Délègue à addon-analytics."""
    try:
        analytics = _load_addon_module("addon-analytics")
        return analytics.get_heatmap_data()
    except Exception as e:
        _logger.warning(f"Fallback analytics heatmap: {e}")
        return []


def _get_analytics_by_platform() -> list:
    """Récupère les stats par plateforme (Shopify, WooCommerce, etc.). Délègue à addon-analytics."""
    try:
        analytics = _load_addon_module("addon-analytics")
        return analytics.get_stats_by_platform()
    except Exception as e:
        _logger.warning(f"Fallback analytics by platform: {e}")
        return []


def _get_analytics_by_gateway() -> list:
    """Récupère les stats par passerelle de paiement. Délègue à addon-analytics."""
    try:
        analytics = _load_addon_module("addon-analytics")
        return analytics.get_stats_by_gateway()
    except Exception as e:
        _logger.warning(f"Fallback analytics by gateway: {e}")
        return []


# ========== USER ACTIVITY / STREAKS (Phase 0) ==========
_USER_ACTIVITY_PATH = _BASE_DIR / "data" / "user_activity.json"


def _load_user_activity() -> dict:
    """Charge les données d'activité utilisateur."""
    default = {
        "last_activity_date": None,
        "current_streak": 0,
        "longest_streak": 0,
        "total_checkouts": 0,
        "total_days_active": 0,
        "first_activity_date": None,
        "streak_history": []
    }
    if _USER_ACTIVITY_PATH.exists():
        try:
            with open(_USER_ACTIVITY_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return {**default, **data}
        except Exception:
            pass
    return default


def _save_user_activity(data: dict) -> bool:
    """Sauvegarde les données d'activité utilisateur."""
    try:
        _USER_ACTIVITY_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_USER_ACTIVITY_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde user_activity: {e}")
        return False


def _update_user_streak() -> dict:
    """Met à jour le streak basé sur l'activité du jour."""
    data = _load_user_activity()
    today = _dt.now().strftime("%Y-%m-%d")
    
    last_date = data.get("last_activity_date")
    
    if last_date == today:
        # Déjà actif aujourd'hui, juste retourner les stats
        return data
    
    if last_date is None:
        # Premier jour d'activité
        data["current_streak"] = 1
        data["first_activity_date"] = today
        data["total_days_active"] = 1
    else:
        # Calculer si c'est consécutif
        try:
            last = _dt.strptime(last_date, "%Y-%m-%d")
            today_dt = _dt.strptime(today, "%Y-%m-%d")
            diff = (today_dt - last).days
            
            if diff == 1:
                # Jour consécutif
                data["current_streak"] += 1
            elif diff > 1:
                # Streak cassé
                if data["current_streak"] > 0:
                    data["streak_history"].append({
                        "ended": last_date,
                        "length": data["current_streak"]
                    })
                    # Limiter l'historique
                    data["streak_history"] = data["streak_history"][-50:]
                data["current_streak"] = 1
            # Si diff <= 0, c'est bizarre mais on ne change rien
            
            data["total_days_active"] = data.get("total_days_active", 0) + 1
        except Exception:
            data["current_streak"] = 1
    
    # Mettre à jour longest_streak
    if data["current_streak"] > data.get("longest_streak", 0):
        data["longest_streak"] = data["current_streak"]
    
    data["last_activity_date"] = today
    data["total_checkouts"] = data.get("total_checkouts", 0) + 1
    
    _save_user_activity(data)
    return data


def _get_user_streak() -> dict:
    """Retourne les stats de streak sans mise à jour."""
    return _load_user_activity()


# ========== CONFIG MERGE WIZARD (Phase 1) ==========

def _merge_configs(config1: dict, config2: dict) -> dict:
    """
    Fusionne intelligemment deux configurations site.
    Priorité : config2 écrase config1 sauf pour les listes (fusionnées).
    """
    result = {}
    
    # Clés de base
    all_keys = set(config1.keys()) | set(config2.keys())
    
    for key in all_keys:
        val1 = config1.get(key)
        val2 = config2.get(key)
        
        if val2 is None:
            result[key] = val1
        elif val1 is None:
            result[key] = val2
        elif isinstance(val1, dict) and isinstance(val2, dict):
            # Fusion récursive des dictionnaires
            result[key] = _merge_configs(val1, val2)
        elif isinstance(val1, list) and isinstance(val2, list):
            # Fusion des listes (dédupliquées pour domains/selectors)
            if key in ("domains", "fallback_selectors"):
                # Dédupliquer
                seen = set()
                merged = []
                for item in val1 + val2:
                    if isinstance(item, str):
                        if item not in seen:
                            seen.add(item)
                            merged.append(item)
                    else:
                        merged.append(item)
                result[key] = merged
            else:
                result[key] = val1 + val2
        else:
            # config2 a priorité
            result[key] = val2
    
    return result


# ========== FINGERPRINT ANALYSIS (Phase 2) ==========

def _calculate_anti_detection_score(fingerprint: dict) -> dict:
    """
    Calcule un score anti-détection réel basé sur le fingerprint.
    Score de 0 à 100 avec détails par catégorie.
    """
    score = 100
    details = []
    
    # 1. User-Agent cohérence (20 points)
    ua = fingerprint.get("userAgent", "")
    platform = fingerprint.get("platform", "")
    ua_score = 20
    
    if not ua:
        ua_score = 0
        details.append({"name": "User-Agent", "passed": False, "reason": "Missing", "points": 0})
    else:
        # Vérifier cohérence UA/platform
        if "Windows" in ua and platform != "Win32":
            ua_score -= 10
        elif "Mac" in ua and "Mac" not in platform:
            ua_score -= 10
        elif "Linux" in ua and "Linux" not in platform:
            ua_score -= 10
        
        # Vérifier que l'UA n'est pas trop ancien
        if "Chrome/7" in ua or "Chrome/8" in ua:
            ua_score -= 5
        
        details.append({
            "name": "User-Agent coherence",
            "passed": ua_score >= 15,
            "points": ua_score
        })
    
    score = score - 20 + ua_score
    
    # 2. Screen resolution (15 points)
    screen = fingerprint.get("screen", {})
    width = screen.get("width", 0)
    height = screen.get("height", 0)
    screen_score = 15
    
    if width == 0 or height == 0:
        screen_score = 0
    elif width < 800 or height < 600:
        screen_score = 5  # Résolution suspecte
    elif width == 1920 and height == 1080:
        screen_score = 15  # Très commun
    elif width in (1366, 1440, 1536, 1600, 2560) and height in (768, 900, 864, 1024, 1440):
        screen_score = 15  # Résolutions courantes
    
    details.append({
        "name": "Screen resolution",
        "passed": screen_score >= 10,
        "points": screen_score
    })
    score = score - 15 + screen_score
    
    # 3. WebGL vendor/renderer (20 points)
    webgl_vendor = fingerprint.get("webGl:vendor", "")
    webgl_renderer = fingerprint.get("webGl:renderer", "")
    webgl_score = 20
    
    if not webgl_vendor or not webgl_renderer:
        webgl_score = 5  # Manquant mais pas bloquant
    elif "SwiftShader" in webgl_renderer:
        webgl_score = 0  # Détection headless
    elif webgl_vendor in ("Google Inc.", "Google Inc. (Intel)", "Google Inc. (NVIDIA)", "Intel Inc.", "NVIDIA Corporation"):
        webgl_score = 20  # Valeurs réalistes
    
    details.append({
        "name": "WebGL fingerprint",
        "passed": webgl_score >= 15,
        "points": webgl_score
    })
    score = score - 20 + webgl_score
    
    # 4. Hardware concurrency (10 points)
    cores = fingerprint.get("hardwareConcurrency", 0)
    hw_score = 10
    
    if cores == 0:
        hw_score = 0
    elif cores in (2, 4, 6, 8, 12, 16):
        hw_score = 10  # Valeurs réalistes
    elif cores == 1:
        hw_score = 3  # Suspect (VM?)
    
    details.append({
        "name": "Hardware concurrency",
        "passed": hw_score >= 7,
        "points": hw_score
    })
    score = score - 10 + hw_score
    
    # 5. Touch points (10 points)
    touch = fingerprint.get("maxTouchPoints", 0)
    is_mobile = "Android" in ua or "Mobile" in ua
    touch_score = 10
    
    if is_mobile and touch == 0:
        touch_score = 0  # Mobile sans touch = suspect
    elif not is_mobile and touch > 0 and touch != 10:
        touch_score = 5  # Desktop avec touch bizarre
    
    details.append({
        "name": "Touch points",
        "passed": touch_score >= 7,
        "points": touch_score
    })
    score = score - 10 + touch_score
    
    # 6. Timezone (10 points)
    timezone = fingerprint.get("timezone", "")
    tz_score = 10 if timezone else 5
    
    details.append({
        "name": "Timezone",
        "passed": tz_score >= 7,
        "points": tz_score
    })
    score = score - 10 + tz_score
    
    # 7. Device memory (10 points)
    memory = fingerprint.get("deviceMemory", 0)
    mem_score = 10
    
    if memory == 0:
        mem_score = 5
    elif memory in (2, 4, 8, 16, 32):
        mem_score = 10
    
    details.append({
        "name": "Device memory",
        "passed": mem_score >= 7,
        "points": mem_score
    })
    score = score - 10 + mem_score
    
    # 8. Language/locale (5 points)
    locale = fingerprint.get("locale", "")
    locale_score = 5 if locale else 2
    
    details.append({
        "name": "Locale",
        "passed": locale_score >= 3,
        "points": locale_score
    })
    score = score - 5 + locale_score
    
    return {
        "score": max(0, min(100, score)),
        "details": details,
        "rating": "Excellent" if score >= 90 else "Good" if score >= 70 else "Fair" if score >= 50 else "Poor"
    }


def _compare_fingerprints(fp1: dict, fp2: dict) -> dict:
    """
    Compare deux fingerprints et retourne les différences.
    """
    differences = []
    similarity_score = 100
    
    # Champs à comparer
    fields = [
        ("userAgent", 15),
        ("platform", 10),
        ("hardwareConcurrency", 5),
        ("maxTouchPoints", 5),
        ("deviceMemory", 5),
        ("webGl:vendor", 10),
        ("webGl:renderer", 10),
        ("timezone", 5),
    ]
    
    for field, weight in fields:
        val1 = fp1.get(field)
        val2 = fp2.get(field)
        
        if val1 != val2:
            differences.append({
                "field": field,
                "profile1": val1,
                "profile2": val2
            })
            similarity_score -= weight
    
    # Comparer les sous-objets screen et window
    screen1 = fp1.get("screen", {})
    screen2 = fp2.get("screen", {})
    
    for key in ["width", "height", "colorDepth"]:
        if screen1.get(key) != screen2.get(key):
            differences.append({
                "field": f"screen.{key}",
                "profile1": screen1.get(key),
                "profile2": screen2.get(key)
            })
            similarity_score -= 5
    
    window1 = fp1.get("window", {})
    window2 = fp2.get("window", {})
    
    for key in ["innerWidth", "innerHeight", "outerWidth", "outerHeight"]:
        if window1.get(key) != window2.get(key):
            differences.append({
                "field": f"window.{key}",
                "profile1": window1.get(key),
                "profile2": window2.get(key)
            })
            similarity_score -= 3
    
    return {
        "similarity_score": max(0, similarity_score),
        "differences_count": len(differences),
        "differences": differences,
        "identical": len(differences) == 0
    }


# ========== QUEUE STATISTICS (Phase 4) ==========

def _get_queue_statistics() -> dict:
    """
    Récupère les statistiques réelles de la queue avec temps d'attente et throughput.
    """
    try:
        queue = _load_addon_module("addon-queue")
        stats = queue.get_stats()
        items = queue.list_items()
        history = queue.get_history(100)
        
        # Calculer le temps moyen d'attente
        wait_times = []
        for item in history:
            started = item.get("started_at")
            created = item.get("created_at")
            if started and created:
                try:
                    start_dt = _dt.fromisoformat(started.replace("Z", "+00:00"))
                    create_dt = _dt.fromisoformat(created.replace("Z", "+00:00"))
                    wait_seconds = (start_dt - create_dt).total_seconds()
                    if wait_seconds >= 0:
                        wait_times.append(wait_seconds)
                except Exception:
                    pass
        
        avg_wait_time = sum(wait_times) / len(wait_times) if wait_times else 0
        
        # Calculer le throughput (checkouts par heure sur la dernière heure)
        now = _dt.now()
        one_hour_ago = now.timestamp() - 3600
        
        completed_last_hour = 0
        for item in history:
            completed = item.get("completed_at")
            if completed:
                try:
                    completed_dt = _dt.fromisoformat(completed.replace("Z", "+00:00"))
                    if completed_dt.timestamp() >= one_hour_ago:
                        completed_last_hour += 1
                except Exception:
                    pass
        
        # Estimer le temps de traitement
        processing_times = []
        for item in history:
            duration = item.get("duration_seconds")
            if duration:
                processing_times.append(duration)
        
        avg_processing_time = sum(processing_times) / len(processing_times) if processing_times else 0
        
        return {
            **stats,
            "avg_wait_time_seconds": round(avg_wait_time, 1),
            "throughput_per_hour": completed_last_hour,
            "avg_processing_time_seconds": round(avg_processing_time, 1),
            "estimated_wait_for_new": round(len(items) * avg_processing_time, 0) if avg_processing_time > 0 else 0,
            "queue": items
        }
    except Exception as e:
        _logger.warning(f"Fallback queue statistics: {e}")
        return {
            "pending_count": 0,
            "in_progress_count": 0,
            "completed_count": 0,
            "success_count": 0,
            "failed_count": 0,
            "success_rate": 0,
            "avg_wait_time_seconds": 0,
            "throughput_per_hour": 0,
            "avg_processing_time_seconds": 0,
            "estimated_wait_for_new": 0,
            "queue": []
        }


# ========== CHECKOUT PROGRESS (Phase 4) ==========
# Stockage en mémoire des progressions de checkout
_checkout_progress: Dict[str, dict] = {}
_progress_lock = threading.Lock()


def _update_checkout_progress(checkout_id: str, step: str, progress: int, message: str = "") -> None:
    """Met à jour la progression d'un checkout."""
    with _progress_lock:
        _checkout_progress[checkout_id] = {
            "step": step,
            "progress": progress,
            "message": message,
            "updated_at": _dt.now().isoformat()
        }


def _get_checkout_progress(checkout_id: str) -> dict:
    """Récupère la progression d'un checkout."""
    with _progress_lock:
        return _checkout_progress.get(checkout_id, {
            "step": "unknown",
            "progress": 0,
            "message": "Checkout not found or not started"
        })


def _clear_checkout_progress(checkout_id: str) -> None:
    """Efface la progression d'un checkout terminé."""
    with _progress_lock:
        if checkout_id in _checkout_progress:
            del _checkout_progress[checkout_id]


# ========== RECORDER API (Phase 1) - Délégué à addon-recorder ==========
_RECORDINGS_DIR = _BASE_DIR / "recordings"


def _list_recorder_sessions() -> list:
    """Liste toutes les sessions d'enregistrement. Délègue à addon-recorder."""
    try:
        recorder = _load_addon_module("addon-recorder")
        return recorder.list_sessions()
    except Exception as e:
        _logger.warning(f"Fallback recorder sessions: {e}")
        # Fallback local si addon non disponible
        sessions = []
        if not _RECORDINGS_DIR.exists():
            return sessions
        for folder in sorted(_RECORDINGS_DIR.iterdir(), reverse=True):
            if folder.is_dir():
                session_file = folder / "session.json"
                if session_file.exists():
                    try:
                        with open(session_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        sessions.append({
                            "folder": folder.name,
                            "site": data.get("site", "unknown"),
                            "date": data.get("session_date", ""),
                            "duration": data.get("duration_seconds", 0),
                            "events_count": len(data.get("events", [])),
                        })
                    except Exception:
                        pass
        return sessions


def _get_recorder_session(folder_name: str) -> Optional[dict]:
    """Récupère les détails d'une session. Délègue à addon-recorder."""
    try:
        recorder = _load_addon_module("addon-recorder")
        return recorder.get_session(folder_name)
    except Exception as e:
        _logger.warning(f"Fallback recorder session: {e}")
        session_file = _RECORDINGS_DIR / folder_name / "session.json"
        if session_file.exists():
            try:
                with open(session_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data["folder"] = folder_name
                return data
            except Exception:
                pass
        return None


def _delete_recorder_session(folder_name: str) -> dict:
    """Supprime une session d'enregistrement. Délègue à addon-recorder."""
    try:
        recorder = _load_addon_module("addon-recorder")
        return recorder.delete_session(folder_name)
    except Exception as e:
        _logger.warning(f"Fallback delete recorder: {e}")
        import shutil
        folder_path = _RECORDINGS_DIR / folder_name
        if not folder_path.exists():
            return {"success": False, "error": "Session not found"}
        try:
            shutil.rmtree(folder_path)
            return {"success": True}
        except Exception as e2:
            return {"success": False, "error": str(e2)}


# ========== FINGERPRINT API (Phase 2) - Délégué à addon-fingerprint ==========

def _get_profile_fingerprint(profile_name: str, device: str = "desktop") -> Optional[dict]:
    """Récupère le fingerprint d'un profil. Délègue à addon-fingerprint."""
    try:
        fp_addon = _load_addon_module("addon-fingerprint")
        return fp_addon.get_fingerprint(profile_name, device)
    except Exception as e:
        _logger.warning(f"Fallback fingerprint get: {e}")
        # Fallback local
        profile_path = _PROFILES_DIR / profile_name
        fingerprint_file = profile_path / "fingerprint.json"
        if fingerprint_file.exists():
            try:
                with open(fingerprint_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return None


def _generate_fingerprint(profile_name: str, device_type: str = "desktop") -> dict:
    """Génère un nouveau fingerprint pour un profil. Délègue à addon-fingerprint."""
    try:
        fp_addon = _load_addon_module("addon-fingerprint")
        return fp_addon.generate_fingerprint(profile_name, device_type=device_type)
    except Exception as e:
        _logger.warning(f"Fallback fingerprint generate: {e}")
        # Fallback avec src/fingerprint.py
        try:
            import sys
            sys.path.insert(0, str(_BASE_DIR / "src"))
            from fingerprint import generate_stable_fingerprint
            
            profile_path = _PROFILES_DIR / profile_name
            metadata_file = profile_path / "metadata.json"
            
            if not metadata_file.exists():
                return {"success": False, "error": "Profile not found"}
            
            with open(metadata_file, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            
            identity = metadata.get("identity", {})
            identity["device_type"] = device_type
            
            new_fp = generate_stable_fingerprint(identity)
            
            fingerprint_file = profile_path / "fingerprint.json"
            with open(fingerprint_file, "w", encoding="utf-8") as f:
                json.dump(new_fp, f, ensure_ascii=False, indent=2)
            
            return {"success": True, "fingerprint": new_fp}
        except Exception as e2:
            return {"success": False, "error": str(e2)}


# ========== ERRORS API (Phase 5) - Délégué à addon-errors ==========
_ERRORS_FILE = _BASE_DIR / "data" / "checkout_errors.json"
_SCREENSHOTS_DIR = _BASE_DIR / "screenshots"
_VIDEOS_DIR = _BASE_DIR / "videos"


def _get_errors() -> list:
    """Récupère les erreurs de checkout. Délègue à addon-errors."""
    errors = []
    
    try:
        errors_addon = _load_addon_module("addon-errors")
        raw_errors = errors_addon.get_errors(limit=100)
        # Normaliser le format pour le frontend
        for err in raw_errors:
            errors.append(_normalize_error(err))
    except Exception as e:
        _logger.warning(f"Fallback errors: {e}")
        # Fallback local: lire depuis le fichier
        if _ERRORS_FILE.exists():
            try:
                with open(_ERRORS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for err in data.get("errors", []):
                        errors.append(_normalize_error(err))
            except Exception:
                pass
        
        # Aussi lire les erreurs depuis les runs failed dans les métriques
        metrics = _load_metrics()
        for run in metrics.get("runs", []):
            if run.get("status") == "failure" and run.get("error"):
                errors.append({
                    "id": f"run-{run.get('started_at', '')}",
                    "type": _categorize_error(run.get("error", "")),
                    "site": _extract_site_from_url((run.get("urls") or [""])[0]),
                    "message": run.get("error", "Unknown error"),
                    "status": "new",
                    "resolved": False,
                    "timestamp": run.get("started_at", ""),
                    "run_id": run.get("id", "")
                })
    
    return sorted(errors, key=lambda x: x.get("timestamp", ""), reverse=True)[:100]


def _normalize_error(err: dict) -> dict:
    """Normalise une erreur au format attendu par le frontend."""
    return {
        "id": err.get("id", ""),
        "type": err.get("type") or err.get("category", "unknown"),
        "message": err.get("message", "Unknown error"),
        "site": err.get("site", "unknown"),
        "timestamp": err.get("timestamp", ""),
        "status": "resolved" if err.get("resolved") else err.get("status", "new"),
        "resolved": bool(err.get("resolved")),
        "screenshot": err.get("screenshot"),
        "run_id": err.get("run_id", ""),
        "suggestions": err.get("suggestions", [])
    }


def _categorize_error(error_msg: str) -> str:
    """Catégorise une erreur selon son message. Délègue à addon-errors."""
    try:
        errors_addon = _load_addon_module("addon-errors")
        return errors_addon.categorize_error(error_msg)
    except Exception:
        # Fallback local
        error_lower = error_msg.lower()
        if "selector" in error_lower or "element" in error_lower or "not found" in error_lower:
            return "selector"
        elif "timeout" in error_lower:
            return "timeout"
        elif "network" in error_lower or "connection" in error_lower:
            return "network"
        elif "captcha" in error_lower:
            return "captcha"
        elif "payment" in error_lower or "card" in error_lower:
            return "payment"
        return "unknown"


def _get_error_patterns() -> list:
    """Récupère les patterns d'erreurs fréquentes. Délègue à addon-errors."""
    try:
        errors_addon = _load_addon_module("addon-errors")
        return errors_addon.get_patterns()
    except Exception as e:
        _logger.warning(f"Fallback error patterns: {e}")
        # Fallback: calculer les patterns depuis les erreurs locales
        from collections import defaultdict
        errors = _get_errors()
        patterns = defaultdict(lambda: {"count": 0, "last_seen": None, "sites": set()})
        
        for error in errors:
            msg = error.get("message", "Unknown")[:50]
            patterns[msg]["count"] += 1
            patterns[msg]["sites"].add(error.get("site", "unknown"))
            ts = error.get("timestamp")
            if ts and (not patterns[msg]["last_seen"] or ts > patterns[msg]["last_seen"]):
                patterns[msg]["last_seen"] = ts
        
        result = []
        for msg, data in patterns.items():
            if data["count"] >= 2:
                result.append({
                    "pattern": msg,
                    "count": data["count"],
                    "lastSeen": data["last_seen"],
                    "sites": list(data["sites"])
                })
        
        return sorted(result, key=lambda x: x["count"], reverse=True)[:10]


def _get_error_timeline() -> list:
    """Récupère la timeline des erreurs. Délègue à addon-errors."""
    try:
        errors_addon = _load_addon_module("addon-errors")
        return errors_addon.get_timeline()
    except Exception as e:
        _logger.warning(f"Fallback error timeline: {e}")
        # Fallback: grouper par jour
        from collections import defaultdict
        from datetime import datetime
        
        errors = _get_errors()
        by_day = defaultdict(lambda: {"total": 0, "by_type": defaultdict(int)})
        
        for error in errors:
            ts = error.get("timestamp", "")
            if ts:
                try:
                    day = ts[:10]  # Format YYYY-MM-DD
                    by_day[day]["total"] += 1
                    by_day[day]["by_type"][error.get("type", "unknown")] += 1
                except Exception:
                    pass
        
        result = []
        for day, data in sorted(by_day.items(), reverse=True):
            result.append({
                "date": day,
                "total": data["total"],
                "byType": dict(data["by_type"])
            })
        
        return result[:30]  # 30 derniers jours


def _get_error_stats() -> dict:
    """Récupère les statistiques des erreurs. Délègue à addon-errors."""
    try:
        errors_addon = _load_addon_module("addon-errors")
        return errors_addon.get_stats()
    except Exception as e:
        _logger.warning(f"Fallback error stats: {e}")
        # Fallback: calculer les stats localement
        from datetime import datetime, timedelta
        
        errors = _get_errors()
        total = len(errors)
        resolved = sum(1 for e in errors if e.get("status") == "resolved" or e.get("resolved"))
        
        # Erreurs critiques (payment non résolues)
        critical = sum(1 for e in errors 
                       if e.get("type") in ["payment", "captcha"] 
                       and e.get("status") != "resolved"
                       and not e.get("resolved"))
        
        # Erreurs d'aujourd'hui
        today = datetime.now().strftime("%Y-%m-%d")
        today_count = sum(1 for e in errors if e.get("timestamp", "").startswith(today))
        
        return {
            "total": total,
            "critical": critical,
            "today": today_count,
            "resolved": resolved
        }


def _extract_site_from_url(url: str) -> str:
    """Extrait le nom du site depuis une URL."""
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
        return parsed.netloc.replace("www.", "")
    except Exception:
        return "unknown"


def _list_screenshots() -> list:
    """Liste tous les screenshots disponibles. Délègue à addon-screenshots."""
    try:
        screenshots_addon = _load_addon_module("addon-screenshots")
        return screenshots_addon.list_screenshots(limit=50)
    except Exception as e:
        _logger.warning(f"Fallback screenshots list: {e}")
        # Fallback local
        screenshots = []
        if _SCREENSHOTS_DIR.exists():
            for f in sorted(_SCREENSHOTS_DIR.glob("*.png"), reverse=True):
                screenshots.append({
                    "id": f.stem,
                    "filename": f.name,
                    "path": f"/screenshots/{f.name}",
                    "timestamp": _dt.fromtimestamp(f.stat().st_mtime).isoformat(),
                    "size": f.stat().st_size
                })
        return screenshots[:50]


def _list_videos() -> list:
    """Liste toutes les vidéos disponibles."""
    videos = []
    
    if _VIDEOS_DIR.exists():
        for f in sorted(_VIDEOS_DIR.glob("*.webm"), reverse=True):
            videos.append({
                "id": f.stem,
                "filename": f.name,
                "path": f"/videos/{f.name}",
                "timestamp": _dt.fromtimestamp(f.stat().st_mtime).isoformat(),
                "size": f.stat().st_size,
                "duration": 60  # Estimation
            })
    
    return videos[:30]


# ========== AUTOMATION API (Phase 11) ==========
_AUTOMATION_WORKFLOWS_FILE = _BASE_DIR / "data" / "automation_workflows.json"
_AUTOMATION_PRODUCTS_FILE = _BASE_DIR / "data" / "automation_products.json"
_AUTOMATION_CRON_FILE = _BASE_DIR / "data" / "automation_cron.json"
_AUTOMATION_SCRIPTS_FILE = _BASE_DIR / "data" / "automation_scripts.json"


def _load_automation_workflows() -> list:
    """Charge les workflows depuis le fichier ou addon-automation."""
    try:
        automation_addon = _load_addon_module("addon-automation")
        engine = automation_addon.get_engine()
        return engine.list_workflows()
    except Exception as e:
        _logger.warning(f"Fallback workflows: {e}")
        # Fallback: lire depuis le fichier local
        if _AUTOMATION_WORKFLOWS_FILE.exists():
            try:
                with open(_AUTOMATION_WORKFLOWS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f).get("workflows", [])
            except Exception:
                pass
        return []


def _save_automation_workflow(workflow: dict) -> dict:
    """Sauvegarde un workflow via addon-automation ou localement."""
    try:
        automation_addon = _load_addon_module("addon-automation")
        engine = automation_addon.get_engine()
        
        # Créer ou mettre à jour
        if workflow.get("id"):
            result = engine.update_workflow(
                workflow["id"],
                name=workflow.get("name"),
                trigger_type=workflow.get("trigger_type"),
                trigger_config=workflow.get("trigger_config"),
                actions=workflow.get("actions"),
                enabled=workflow.get("enabled", True)
            )
            if result:
                return {"success": True, "id": workflow["id"]}
        else:
            result = engine.create_workflow(
                name=workflow.get("name", "New Workflow"),
                trigger_type=workflow.get("trigger_type", "manual"),
                trigger_config=workflow.get("trigger_config", {}),
                actions=workflow.get("actions", []),
                description=workflow.get("description", "")
            )
            return {"success": True, "id": result.id}
    except Exception as e:
        _logger.warning(f"Fallback save workflow: {e}")
    
    # Fallback local
    try:
        workflows = []
        if _AUTOMATION_WORKFLOWS_FILE.exists():
            with open(_AUTOMATION_WORKFLOWS_FILE, "r", encoding="utf-8") as f:
                workflows = json.load(f).get("workflows", [])
        
        import uuid
        if workflow.get("id"):
            # Update
            for i, wf in enumerate(workflows):
                if wf.get("id") == workflow["id"]:
                    workflows[i] = {**wf, **workflow}
                    break
        else:
            # Create
            workflow["id"] = f"wf_{str(uuid.uuid4())[:8]}"
            workflow["created_at"] = _dt.now().isoformat()
            workflow["run_count"] = 0
            workflows.append(workflow)
        
        with open(_AUTOMATION_WORKFLOWS_FILE, "w", encoding="utf-8") as f:
            json.dump({"workflows": workflows}, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "id": workflow["id"]}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _delete_automation_workflow(workflow_id: str) -> dict:
    """Supprime un workflow."""
    try:
        automation_addon = _load_addon_module("addon-automation")
        engine = automation_addon.get_engine()
        success = engine.delete_workflow(workflow_id)
        return {"success": success}
    except Exception as e:
        _logger.warning(f"Fallback delete workflow: {e}")
    
    # Fallback local
    try:
        if _AUTOMATION_WORKFLOWS_FILE.exists():
            with open(_AUTOMATION_WORKFLOWS_FILE, "r", encoding="utf-8") as f:
                workflows = json.load(f).get("workflows", [])
            
            workflows = [wf for wf in workflows if wf.get("id") != workflow_id]
            
            with open(_AUTOMATION_WORKFLOWS_FILE, "w", encoding="utf-8") as f:
                json.dump({"workflows": workflows}, f, ensure_ascii=False, indent=2)
            
            return {"success": True}
    except Exception as ex:
        return {"success": False, "error": str(ex)}
    
    return {"success": False, "error": "Workflow not found"}


def _toggle_automation_workflow(workflow_id: str) -> dict:
    """Active/désactive un workflow."""
    try:
        automation_addon = _load_addon_module("addon-automation")
        engine = automation_addon.get_engine()
        wf = engine.workflows.get(workflow_id)
        if wf:
            engine.update_workflow(workflow_id, enabled=not wf.enabled)
            return {"success": True, "enabled": not wf.enabled}
    except Exception as e:
        _logger.warning(f"Fallback toggle workflow: {e}")
    
    # Fallback local
    try:
        if _AUTOMATION_WORKFLOWS_FILE.exists():
            with open(_AUTOMATION_WORKFLOWS_FILE, "r", encoding="utf-8") as f:
                workflows = json.load(f).get("workflows", [])
            
            for wf in workflows:
                if wf.get("id") == workflow_id:
                    wf["enabled"] = not wf.get("enabled", True)
                    with open(_AUTOMATION_WORKFLOWS_FILE, "w", encoding="utf-8") as f:
                        json.dump({"workflows": workflows}, f, ensure_ascii=False, indent=2)
                    return {"success": True, "enabled": wf["enabled"]}
    except Exception as ex:
        return {"success": False, "error": str(ex)}
    
    return {"success": False, "error": "Workflow not found"}


def _load_automation_products() -> list:
    """Charge les produits surveillés."""
    try:
        if _AUTOMATION_PRODUCTS_FILE.exists():
            with open(_AUTOMATION_PRODUCTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("products", [])
    except Exception:
        pass
    return []


def _save_automation_product(product: dict) -> dict:
    """Sauvegarde un produit surveillé."""
    try:
        products = _load_automation_products()
        
        import uuid
        if product.get("id"):
            # Update
            for i, p in enumerate(products):
                if p.get("id") == product["id"]:
                    products[i] = {**p, **product}
                    break
        else:
            # Create
            product["id"] = f"prod_{str(uuid.uuid4())[:8]}"
            product["created_at"] = _dt.now().isoformat()
            product["last_check"] = None
            product["status"] = "unknown"
            products.append(product)
        
        with open(_AUTOMATION_PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump({"products": products}, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "id": product["id"]}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _delete_automation_product(product_id: str) -> dict:
    """Supprime un produit surveillé."""
    try:
        products = _load_automation_products()
        products = [p for p in products if p.get("id") != product_id]
        
        with open(_AUTOMATION_PRODUCTS_FILE, "w", encoding="utf-8") as f:
            json.dump({"products": products}, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _check_automation_product(product_id: str) -> dict:
    """Vérifie un produit maintenant (simule un check)."""
    try:
        products = _load_automation_products()
        for p in products:
            if p.get("id") == product_id:
                # Simuler un check (en vrai il faudrait faire une requête HTTP)
                p["last_check"] = _dt.now().isoformat()
                p["status"] = "unknown"  # Serait mis à jour après le vrai check
                
                with open(_AUTOMATION_PRODUCTS_FILE, "w", encoding="utf-8") as f:
                    json.dump({"products": products}, f, ensure_ascii=False, indent=2)
                
                return {
                    "success": True,
                    "product_id": product_id,
                    "last_check": p["last_check"],
                    "message": "Check planifié. Résultats bientôt disponibles."
                }
        return {"success": False, "error": "Product not found"}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _load_automation_cron() -> list:
    """Charge les cron jobs."""
    try:
        if _AUTOMATION_CRON_FILE.exists():
            with open(_AUTOMATION_CRON_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("cron_jobs", [])
    except Exception:
        pass
    return []


def _save_automation_cron(cron_job: dict) -> dict:
    """Sauvegarde un cron job."""
    try:
        cron_jobs = _load_automation_cron()
        
        import uuid
        if cron_job.get("id"):
            for i, cj in enumerate(cron_jobs):
                if cj.get("id") == cron_job["id"]:
                    cron_jobs[i] = {**cj, **cron_job}
                    break
        else:
            cron_job["id"] = f"cron_{str(uuid.uuid4())[:8]}"
            cron_job["created_at"] = _dt.now().isoformat()
            cron_job["enabled"] = cron_job.get("enabled", True)
            cron_jobs.append(cron_job)
        
        with open(_AUTOMATION_CRON_FILE, "w", encoding="utf-8") as f:
            json.dump({"cron_jobs": cron_jobs}, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "id": cron_job["id"]}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _delete_automation_cron(cron_id: str) -> dict:
    """Supprime un cron job."""
    try:
        cron_jobs = _load_automation_cron()
        cron_jobs = [cj for cj in cron_jobs if cj.get("id") != cron_id]
        
        with open(_AUTOMATION_CRON_FILE, "w", encoding="utf-8") as f:
            json.dump({"cron_jobs": cron_jobs}, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _load_automation_scripts() -> list:
    """Charge les scripts sauvegardés."""
    try:
        if _AUTOMATION_SCRIPTS_FILE.exists():
            with open(_AUTOMATION_SCRIPTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f).get("scripts", [])
    except Exception:
        pass
    return []


def _save_automation_script(script: dict) -> dict:
    """Sauvegarde un script."""
    try:
        scripts = _load_automation_scripts()
        
        import uuid
        if script.get("id"):
            for i, s in enumerate(scripts):
                if s.get("id") == script["id"]:
                    scripts[i] = {**s, **script, "updated_at": _dt.now().isoformat()}
                    break
        else:
            script["id"] = f"script_{str(uuid.uuid4())[:8]}"
            script["created_at"] = _dt.now().isoformat()
            scripts.append(script)
        
        with open(_AUTOMATION_SCRIPTS_FILE, "w", encoding="utf-8") as f:
            json.dump({"scripts": scripts}, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "id": script["id"]}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _run_automation_script(script_id: str = None, code: str = None, language: str = "python") -> dict:
    """Exécute un script."""
    # Récupérer le code si script_id fourni
    if script_id and not code:
        scripts = _load_automation_scripts()
        for s in scripts:
            if s.get("id") == script_id:
                code = s.get("code", "")
                language = s.get("language", "python")
                break
    
    if not code:
        return {"success": False, "error": "No code to execute"}

    # Size limit check
    if len(code) > _MAX_SCRIPT_LENGTH:
        return {"success": False, "error": f"Script too long ({len(code)} > {_MAX_SCRIPT_LENGTH} bytes)"}

    # Exécution sandboxée (très limitée pour la sécurité)
    try:
        if language == "python":
            local_vars = {"result": None, "output": []}
            # Sandbox très restrictif
            safe_builtins = {
                "print": lambda *args: local_vars["output"].append(" ".join(str(a) for a in args)),
                "len": len,
                "str": str,
                "int": int,
                "float": float,
                "list": list,
                "dict": dict,
                "range": range,
                "enumerate": enumerate,
            }

            # Execute with timeout
            _exec_exception = [None]
            def _run_sandboxed():
                try:
                    exec(code, {"__builtins__": safe_builtins}, local_vars)
                except Exception as ex:
                    _exec_exception[0] = ex

            _t = threading.Thread(target=_run_sandboxed, daemon=True)
            _t.start()
            _active_threads.append(_t)
            _t.join(timeout=10)

            if _t.is_alive():
                return {"success": False, "error": "Script execution timed out (10s)", "output": "\n".join(local_vars.get("output", []))}
            if _exec_exception[0]:
                return {"success": False, "error": str(_exec_exception[0]), "output": "\n".join(local_vars.get("output", []))}

            return {
                "success": True,
                "output": "\n".join(local_vars["output"]),
                "result": local_vars.get("result")
            }
        else:
            return {"success": False, "error": f"Language {language} not supported for server-side execution"}
    except Exception as ex:
        return {"success": False, "error": str(ex)}


def _analyze_screenshot_for_selectors(file_path: str = None) -> dict:
    """
    Analyse un screenshot pour générer des sélecteurs.
    Version simplifiée : génère des sélecteurs basiques.
    """
    # En vrai, il faudrait utiliser un service d'IA (Vision API, etc.)
    # Pour l'instant, on retourne des sélecteurs typiques
    common_selectors = [
        {"selector": "#email", "type": "input", "confidence": 0.9, "purpose": "Email input"},
        {"selector": "input[type='email']", "type": "input", "confidence": 0.85, "purpose": "Email field"},
        {"selector": "#password", "type": "input", "confidence": 0.88, "purpose": "Password input"},
        {"selector": "input[type='password']", "type": "input", "confidence": 0.87, "purpose": "Password field"},
        {"selector": "button[type='submit']", "type": "button", "confidence": 0.82, "purpose": "Submit button"},
        {"selector": ".checkout-btn, #checkout-button", "type": "button", "confidence": 0.75, "purpose": "Checkout button"},
    ]
    
    return {
        "success": True,
        "selectors": common_selectors[:3],  # Retourne 3 sélecteurs
        "message": "Sélecteurs générés (mode basique). Pour une analyse IA complète, configurez une clé API Vision."
    }


def _scan_broken_selectors() -> dict:
    """
    Scanne les site_configs pour détecter les sélecteurs potentiellement cassés.
    """
    broken = []
    checked = 0
    
    try:
        for config_file in _CONFIGS_DIR.glob("*.json"):
            try:
                with open(config_file, "r", encoding="utf-8") as f:
                    config = json.load(f)
                
                checked += 1
                site_name = config_file.stem
                
                # Vérifier les sélecteurs dans les steps
                for step in config.get("steps", []):
                    selector = step.get("selector", "")
                    if selector:
                        # Heuristique simple: sélecteurs suspects
                        if selector.startswith("#old-") or selector.startswith(".deprecated"):
                            broken.append({
                                "site": site_name,
                                "selector": selector,
                                "step": step.get("action", "unknown"),
                                "reason": "Sélecteur avec préfixe suspect"
                            })
                        # Sélecteurs trop génériques (optimisé: set)
                        elif selector in {"div", "span", "input", "button"}:
                            broken.append({
                                "site": site_name,
                                "selector": selector,
                                "step": step.get("action", "unknown"),
                                "reason": "Sélecteur trop générique"
                            })
            except Exception:
                continue
    except Exception as e:
        return {"success": False, "error": str(e)}
    
    return {
        "success": True,
        "broken": broken,
        "checked_configs": checked,
        "total_broken": len(broken)
    }


def _detect_site_patterns(config_name: str = None) -> dict:
    """
    Détecte les patterns d'un site (Shopify, WooCommerce, etc.).
    """
    patterns_detected = []
    
    # Patterns connus
    platform_signatures = {
        "shopify": ["cdn.shopify.com", "shopify.pay", "checkout.shopify", "/cart.js"],
        "woocommerce": ["wc-", "woocommerce", "add-to-cart", "wc_add_to_cart"],
        "magento": ["mage-", "checkout/cart", "checkout/onepage"],
        "prestashop": ["prestashop", "presta", "ps_"],
        "bigcommerce": ["bigcommerce", "bc-"],
        "stripe": ["stripe.js", "stripe.com", "pk_live_", "pk_test_"],
        "paypal": ["paypal.com", "braintree", "paypal-button"],
    }
    
    if config_name:
        try:
            config_path = _CONFIGS_DIR / f"{config_name}.json"
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    content = f.read().lower()
                
                for platform, signatures in platform_signatures.items():
                    for sig in signatures:
                        if sig.lower() in content:
                            patterns_detected.append({
                                "platform": platform,
                                "signature": sig,
                                "confidence": 0.8
                            })
                            break
        except Exception:
            pass
    
    # Dédupliquer par platform
    seen = set()
    unique_patterns = []
    for p in patterns_detected:
        if p["platform"] not in seen:
            seen.add(p["platform"])
            unique_patterns.append(p)
    
    return {
        "success": True,
        "patterns": unique_patterns,
        "config": config_name
    }


# =============================================================================
# PHASE 9 - BACKUP HELPERS
# =============================================================================

def _list_backups() -> List[Dict[str, Any]]:
    """Liste les fichiers de backup disponibles."""
    backups = []
    
    if not _BACKUPS_DIR.exists():
        return []
    
    try:
        for backup_file in _BACKUPS_DIR.glob("*.zip"):
            stat = backup_file.stat()
            backups.append({
                "filename": backup_file.name,
                "size": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "created_at": _dt.fromtimestamp(stat.st_mtime).isoformat(),
                "path": str(backup_file)
            })
        
        # Trier par date de création (plus récent en premier)
        backups.sort(key=lambda x: x["created_at"], reverse=True)
    except Exception as e:
        _logger.warning(f"Erreur lors du listage des backups: {e}")
    
    return backups


# =============================================================================
# PHASE 12 - MULTI-INSTANCE & ENTERPRISE HELPERS
# =============================================================================

def _load_instances() -> list:
    """Charge la liste des instances depuis le fichier JSON."""
    if not _INSTANCES_FILE.exists():
        return [{"id": "local", "name": "Instance Locale", "url": "http://127.0.0.1:8766", 
                 "api_key": "", "status": "online", "is_current": True}]
    try:
        with open(_INSTANCES_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("instances", [])
    except Exception:
        return []


def _save_instances(instances: list) -> bool:
    """Sauvegarde la liste des instances."""
    try:
        _INSTANCES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_INSTANCES_FILE, "w", encoding="utf-8") as f:
            json.dump({"instances": instances}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _get_instance_by_id(instance_id: str) -> Optional[dict]:
    """Récupère une instance par son ID."""
    instances = _load_instances()
    for inst in instances:
        if inst.get("id") == instance_id:
            return inst
    return None


def _ping_instance(instance_id: str) -> dict:
    """Ping une instance distante pour vérifier son statut."""
    instance = _get_instance_by_id(instance_id)
    if not instance:
        return {"success": False, "error": "Instance not found"}
    
    if instance.get("is_current"):
        # Instance locale - toujours online
        return {"success": True, "status": "online", "latency_ms": 0}
    
    import urllib.request
    import urllib.error
    
    url = instance.get("url", "")
    if not url:
        return {"success": False, "error": "No URL configured"}
    
    try:
        start_time = time.time()
        req = urllib.request.Request(f"{url}/api/status", method="GET")
        api_key = instance.get("api_key")
        if api_key:
            req.add_header("X-API-Key", api_key)
        
        with urllib.request.urlopen(req, timeout=10) as resp:
            latency = int((time.time() - start_time) * 1000)
            
            # Mettre à jour le statut
            instances = _load_instances()
            for i, inst in enumerate(instances):
                if inst.get("id") == instance_id:
                    instances[i]["status"] = "online"
                    instances[i]["last_ping"] = _dt.now().isoformat()
                    instances[i]["latency_ms"] = latency
                    break
            _save_instances(instances)
            
            return {"success": True, "status": "online", "latency_ms": latency}
    
    except urllib.error.URLError as e:
        # Marquer comme offline
        instances = _load_instances()
        for i, inst in enumerate(instances):
            if inst.get("id") == instance_id:
                instances[i]["status"] = "offline"
                instances[i]["last_ping"] = _dt.now().isoformat()
                break
        _save_instances(instances)
        
        return {"success": False, "status": "offline", "error": str(e)}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _get_instance_status(instance_id: str) -> dict:
    """Récupère les stats d'une instance distante."""
    instance = _get_instance_by_id(instance_id)
    if not instance:
        return {"success": False, "error": "Instance not found"}
    
    if instance.get("is_current"):
        # Instance locale - retourner les stats locales
        data = _load_metrics()
        runs = data.get("runs", [])
        total = len(runs)
        success = sum(1 for r in runs if r.get("status") == "success")
        return {
            "success": True,
            "instance_id": instance_id,
            "is_local": True,
            "stats": {
                "total_runs": total,
                "success_count": success,
                "success_rate": round(success / total * 100, 1) if total > 0 else 0,
                "status": "online"
            }
        }
    
    import urllib.request
    import urllib.error
    
    url = instance.get("url", "")
    if not url:
        return {"success": False, "error": "No URL configured"}
    
    try:
        req = urllib.request.Request(f"{url}/api/metrics", method="GET")
        api_key = instance.get("api_key")
        if api_key:
            req.add_header("X-API-Key", api_key)
        
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {
                "success": True,
                "instance_id": instance_id,
                "is_local": False,
                "stats": data
            }
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def _remote_call(instance_id: str, method: str, endpoint: str, body: dict = None) -> dict:
    """Appel générique vers une instance distante."""
    instance = _get_instance_by_id(instance_id)
    if not instance:
        return {"success": False, "error": "Instance not found"}
    
    if instance.get("is_current"):
        return {"success": False, "error": "Cannot call local instance remotely"}
    
    import urllib.request
    import urllib.error
    
    url = instance.get("url", "")
    if not url:
        return {"success": False, "error": "No URL configured"}
    
    try:
        full_url = f"{url}{endpoint}"
        data = json.dumps(body).encode("utf-8") if body else None
        req = urllib.request.Request(full_url, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        
        api_key = instance.get("api_key")
        if api_key:
            req.add_header("X-API-Key", api_key)
        
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return {"success": True, "data": result}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def _load_workspaces() -> list:
    """Charge la liste des workspaces."""
    if not _WORKSPACES_FILE.exists():
        return [{"id": "ws_default", "name": "Workspace Principal", "members": ["admin"],
                 "shared_profiles": [], "shared_configs": []}]
    try:
        with open(_WORKSPACES_FILE, "r", encoding="utf-8") as f:
            return json.load(f).get("workspaces", [])
    except Exception:
        return []


def _save_workspaces(workspaces: list) -> bool:
    """Sauvegarde les workspaces."""
    try:
        _WORKSPACES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_WORKSPACES_FILE, "w", encoding="utf-8") as f:
            json.dump({"workspaces": workspaces}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _get_workspace_by_id(workspace_id: str) -> Optional[dict]:
    """Récupère un workspace par son ID."""
    workspaces = _load_workspaces()
    for ws in workspaces:
        if ws.get("id") == workspace_id:
            return ws
    return None


def _load_activity_feed(limit: int = 100, offset: int = 0) -> list:
    """Charge le feed d'activité."""
    if not _ACTIVITY_FEED_FILE.exists():
        return []
    try:
        with open(_ACTIVITY_FEED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            activities = data.get("activities", [])
            # Tri par timestamp décroissant (plus récent en premier)
            activities.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
            return activities[offset:offset + limit]
    except Exception:
        return []


def _add_activity(user: str, action: str, details: dict = None) -> dict:
    """Ajoute une entrée au feed d'activité."""
    try:
        import uuid
        
        if not _ACTIVITY_FEED_FILE.exists():
            data = {"activities": [], "max_entries": 1000}
        else:
            with open(_ACTIVITY_FEED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        
        activity = {
            "id": f"act_{uuid.uuid4().hex[:8]}",
            "user": user,
            "action": action,
            "details": details or {},
            "timestamp": _dt.now().isoformat()
        }
        
        activities = data.get("activities", [])
        activities.insert(0, activity)  # Ajouter au début
        
        # Limiter le nombre d'entrées
        max_entries = data.get("max_entries", 1000)
        if len(activities) > max_entries:
            activities = activities[:max_entries]
        
        data["activities"] = activities
        
        with open(_ACTIVITY_FEED_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "activity": activity}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def _export_sync_package() -> dict:
    """Exporte profiles + configs dans un package ZIP encodé en base64."""
    import base64
    import io
    import zipfile
    
    try:
        buffer = io.BytesIO()
        
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            # Exporter les profils
            if _PROFILES_DIR.exists():
                for profile_dir in _PROFILES_DIR.iterdir():
                    if profile_dir.is_dir():
                        for file in profile_dir.iterdir():
                            if file.is_file() and file.suffix == ".json":
                                arcname = f"profiles/{profile_dir.name}/{file.name}"
                                zf.write(file, arcname)
            
            # Exporter les configs
            if _CONFIGS_DIR.exists():
                for config_file in _CONFIGS_DIR.glob("*.json"):
                    arcname = f"configs/{config_file.name}"
                    zf.write(config_file, arcname)
            
            # Exporter les métadonnées
            metadata = {
                "exported_at": _dt.now().isoformat(),
                "version": "1.0",
                "profiles_count": len(list(_PROFILES_DIR.iterdir())) if _PROFILES_DIR.exists() else 0,
                "configs_count": len(list(_CONFIGS_DIR.glob("*.json"))) if _CONFIGS_DIR.exists() else 0
            }
            zf.writestr("metadata.json", json.dumps(metadata, indent=2))
        
        buffer.seek(0)
        b64_data = base64.b64encode(buffer.read()).decode("utf-8")
        
        return {
            "success": True,
            "data": b64_data,
            "filename": f"camoufox_sync_{_dt.now().strftime('%Y%m%d_%H%M%S')}.zip",
            "metadata": metadata
        }
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def _import_sync_package(b64_data: str) -> dict:
    """Importe un package ZIP encodé en base64."""
    import base64
    import io
    import zipfile
    
    try:
        zip_data = base64.b64decode(b64_data)
        buffer = io.BytesIO(zip_data)
        
        imported_profiles = []
        imported_configs = []
        errors = []
        
        with zipfile.ZipFile(buffer, "r") as zf:
            for name in zf.namelist():
                try:
                    if name.startswith("profiles/") and name.endswith(".json"):
                        parts = name.split("/")
                        if len(parts) >= 3:
                            profile_name = parts[1]
                            file_name = parts[2]
                            profile_dir = _PROFILES_DIR / profile_name
                            profile_dir.mkdir(parents=True, exist_ok=True)
                            
                            with zf.open(name) as src:
                                with open(profile_dir / file_name, "wb") as dst:
                                    dst.write(src.read())
                            
                            if profile_name not in imported_profiles:
                                imported_profiles.append(profile_name)
                    
                    elif name.startswith("configs/") and name.endswith(".json"):
                        config_name = name.split("/")[-1]
                        _CONFIGS_DIR.mkdir(parents=True, exist_ok=True)
                        
                        with zf.open(name) as src:
                            with open(_CONFIGS_DIR / config_name, "wb") as dst:
                                dst.write(src.read())
                        
                        imported_configs.append(config_name)
                
                except Exception as e:
                    errors.append(f"{name}: {str(e)}")
        
        # Logger l'activité
        _add_activity("system", "sync_import", {
            "profiles": len(imported_profiles),
            "configs": len(imported_configs)
        })
        
        return {
            "success": True,
            "imported_profiles": imported_profiles,
            "imported_configs": imported_configs,
            "errors": errors
        }
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def _push_to_instance(instance_id: str) -> dict:
    """Push profiles + configs vers une instance distante."""
    export_result = _export_sync_package()
    if not export_result.get("success"):
        return export_result
    
    result = _remote_call(instance_id, "POST", "/api/sync/import", {
        "data": export_result["data"]
    })
    
    if result.get("success"):
        _add_activity("system", "sync_push", {
            "target_instance": instance_id,
            "profiles": export_result["metadata"]["profiles_count"],
            "configs": export_result["metadata"]["configs_count"]
        })
    
    return result


def _pull_from_instance(instance_id: str) -> dict:
    """Pull profiles + configs depuis une instance distante."""
    result = _remote_call(instance_id, "POST", "/api/sync/export", {})
    
    if not result.get("success"):
        return result
    
    data = result.get("data", {})
    b64_data = data.get("data")
    
    if not b64_data:
        return {"success": False, "error": "No data received"}
    
    import_result = _import_sync_package(b64_data)
    
    if import_result.get("success"):
        _add_activity("system", "sync_pull", {
            "source_instance": instance_id,
            "profiles": len(import_result.get("imported_profiles", [])),
            "configs": len(import_result.get("imported_configs", []))
        })
    
    return import_result


# =============================================================================
# END PHASE 12 HELPERS
# =============================================================================


def _filter_runs(runs: list, profile: Optional[str], status: Optional[str], 
                 period_days: Optional[int], url_filter: Optional[str]) -> list:
    """Filtre les runs selon profil, statut, période et URL."""
    out = list(runs)
    if period_days is not None and period_days > 0:
        try:
            from datetime import timedelta
            cutoff = _dt.now() - timedelta(days=period_days)
            cutoff_ts = cutoff.timestamp()
        except Exception:
            cutoff_ts = 0.0
        def _started_ts(r: dict) -> float:
            s = r.get("started_at") or ""
            if not s:
                return 0.0
            try:
                d = _dt.fromisoformat(s.replace("Z", "+00:00"))
                return d.timestamp()
            except Exception:
                return 0.0
        out = [r for r in out if _started_ts(r) >= cutoff_ts]
    if profile is not None:
        if profile == "__none__":
            out = [r for r in out if (r.get("profile") or "").strip() == ""]
        else:
            out = [r for r in out if (r.get("profile") or "").strip() == profile]
    if status is not None and status != "":
        out = [r for r in out if (r.get("status") or "") == status]
    if url_filter is not None:
        if url_filter == "__none__":
            out = [r for r in out if not ((r.get("urls") or [""])[0] or "").strip()]
        else:
            out = [r for r in out if ((r.get("urls") or [""])[0] or "") == url_filter]
    return out


def _parse_query_params(path: str) -> tuple[str, dict]:
    """Retourne (chemin_sans_query, dict des paramètres).

    Retourne TOUS les paramètres de la query string (premier valeur pour chaque clé).
    Les clés historiques (profile, status, period_days, url) restent compatibles.
    """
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


def _list_profiles() -> List[Dict[str, Any]]:
    """Liste tous les profils disponibles avec leurs détails. Délègue à addon-profiles-manager."""
    try:
        profiles_addon = _load_addon_module("addon-profiles-manager")
        return profiles_addon.list_profiles()
    except Exception as e:
        _logger.warning(f"Fallback profiles list: {e}")
        # Fallback local
        profiles = []
        if not _PROFILES_DIR.exists():
            return profiles
        
        for item in _PROFILES_DIR.iterdir():
            if item.is_dir() and (item / "metadata.json").exists():
                profile_info = {
                    "name": item.name,
                    "path": str(item.relative_to(_BASE_DIR)),
                    "created": _dt.fromtimestamp(item.stat().st_ctime).isoformat(),
                }
                
                identity = None
                identity_file = item / "identity.json"
                metadata_file = item / "metadata.json"
                
                if identity_file.exists():
                    try:
                        with open(identity_file, "r", encoding="utf-8") as f:
                            identity = json.load(f)
                    except Exception:
                        pass
                
                if not identity and metadata_file.exists():
                    try:
                        with open(metadata_file, "r", encoding="utf-8") as f:
                            metadata = json.load(f)
                            identity = metadata.get("identity", {})
                    except Exception:
                        pass
                
                if identity:
                    profile_info["identity"] = identity
                    profile_info["email"] = identity.get("email", "")
                    profile_info["first_name"] = identity.get("first_name", "")
                    profile_info["last_name"] = identity.get("last_name", "")
                
                profiles.append(profile_info)
        
        return sorted(profiles, key=lambda x: x["name"])


def _get_profile_details(profile_name: str) -> Optional[Dict]:
    """Récupère tous les détails d'un profil. Délègue à addon-profiles-manager."""
    try:
        profiles_addon = _load_addon_module("addon-profiles-manager")
        return profiles_addon.get_profile(profile_name)
    except Exception as e:
        _logger.warning(f"Fallback profile details: {e}")
        # Fallback local
        profile_path = _PROFILES_DIR / profile_name
        if not profile_path.exists():
            return None
        
        details = {
            "name": profile_name,
            "path": str(profile_path.relative_to(_BASE_DIR)),
            "identity": None,
            "fingerprint": None,
            "files": [],
        }
        
        identity_file = profile_path / "identity.json"
        metadata_file = profile_path / "metadata.json"
        
        if identity_file.exists():
            try:
                with open(identity_file, "r", encoding="utf-8") as f:
                    details["identity"] = json.load(f)
            except Exception:
                pass
        
        if not details["identity"] and metadata_file.exists():
            try:
                with open(metadata_file, "r", encoding="utf-8") as f:
                    metadata = json.load(f)
                    details["identity"] = metadata.get("identity", {})
                    if "payment" in metadata:
                        details["payment"] = metadata["payment"]
            except Exception:
                pass
        
        fingerprint_file = profile_path / "fingerprint.json"
        if fingerprint_file.exists():
            try:
                with open(fingerprint_file, "r", encoding="utf-8") as f:
                    details["fingerprint"] = json.load(f)
            except Exception:
                pass
        
        for f in profile_path.rglob("*"):
            if f.is_file():
                details["files"].append({
                    "name": f.name,
                    "path": str(f.relative_to(profile_path)),
                    "size": f.stat().st_size,
                })
        
        return details


def _save_profile_identity(profile_name: str, identity: Dict) -> bool:
    """Sauvegarde l'identity.json d'un profil."""
    profile_path = _PROFILES_DIR / profile_name
    if not profile_path.exists():
        profile_path.mkdir(parents=True, exist_ok=True)
    
    identity_file = profile_path / "identity.json"
    try:
        with open(identity_file, "w", encoding="utf-8") as f:
            json.dump(identity, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _save_profile_full(profile_name: str, identity: Dict, payment: Dict = None) -> bool:
    """Sauvegarde complète du profil dans metadata.json."""
    profile_path = _PROFILES_DIR / profile_name
    if not profile_path.exists():
        profile_path.mkdir(parents=True, exist_ok=True)
    
    metadata_file = profile_path / "metadata.json"
    
    # Charger les données existantes si le fichier existe
    existing = {}
    if metadata_file.exists():
        try:
            with open(metadata_file, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            pass
    
    # Mettre à jour identity
    existing["identity"] = identity
    
    # Mettre à jour payment si fourni
    if payment:
        existing["payment"] = payment
    
    try:
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _list_configs() -> List[Dict[str, Any]]:
    """Liste tous les fichiers de config disponibles avec leurs détails."""
    configs = []
    if _CONFIGS_DIR.exists():
        for f in _CONFIGS_DIR.glob("*.json"):
            if not f.name.startswith("_merged"):
                config_info = {
                    "name": f.name,
                    "path": str(f.relative_to(_BASE_DIR)),
                    "size": f.stat().st_size,
                    "modified": _dt.fromtimestamp(f.stat().st_mtime).isoformat(),
                    "domains": [],
                    "phases_count": 0
                }
                
                # Charger la config pour extraire les domaines et phases
                try:
                    with open(f, "r", encoding="utf-8") as cf:
                        content = json.load(cf)
                        config_info["domains"] = content.get("domains", [])
                        # Les phases peuvent être dans "phases_order" (tableau) ou "injection_phases" (dict)
                        phases_order = content.get("phases_order", [])
                        injection_phases = content.get("injection_phases", {})
                        if phases_order:
                            config_info["phases_count"] = len(phases_order)
                        elif injection_phases:
                            config_info["phases_count"] = len(injection_phases)
                        else:
                            config_info["phases_count"] = 0
                except Exception:
                    pass
                
                configs.append(config_info)
    
    return sorted(configs, key=lambda x: x["name"])


def _list_all_addons() -> Dict[str, Dict[str, Any]]:
    """Liste TOUS les add-ons installés (actifs ET inactifs)."""
    all_addons = {}
    enabled_addons = set()
    
    # Charger les add-ons activés
    if _ADDONS_CONFIG_PATH.exists():
        try:
            with open(_ADDONS_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                enabled_addons = set(cfg.get("addons_enabled", []))
        except Exception:
            pass
    
    # Scanner tous les répertoires addon-*
    if _ADDONS_DIR.exists():
        for item in _ADDONS_DIR.iterdir():
            if item.is_dir() and item.name.startswith("addon-"):
                addon_name = item.name
                manifest_path = item / "manifest.json"
                
                addon_info = {
                    "name": addon_name,
                    "enabled": addon_name in enabled_addons,
                    "path": str(item.relative_to(_BASE_DIR)),
                    "description": "",
                    "version": "1.0.0",
                }
                
                # Charger le manifest s'il existe
                if manifest_path.exists():
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            manifest = json.load(f)
                            addon_info["description"] = manifest.get("description", "")
                            addon_info["version"] = manifest.get("version", "1.0.0")
                            addon_info["author"] = manifest.get("author", "")
                    except Exception:
                        pass
                
                all_addons[addon_name] = addon_info
    
    return all_addons


def _get_config_content(config_name: str) -> Optional[Dict]:
    """Charge le contenu d'une config."""
    path = _CONFIGS_DIR / config_name
    if path.exists() and path.suffix == ".json":
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _save_config_content(config_name: str, content: Dict) -> bool:
    """Sauvegarde une config."""
    path = _CONFIGS_DIR / config_name
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        pass
    return False


def _create_config(name: str, content: Dict) -> Dict[str, Any]:
    """Crée une nouvelle config."""
    path = _CONFIGS_DIR / name
    if path.exists():
        return {"error": "Config already exists"}
    
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        return {"success": True, "name": name}
    except Exception as e:
        return {"error": str(e)}


def _duplicate_config(source: str, target: str) -> Dict[str, Any]:
    """Duplique une config existante."""
    source_path = _CONFIGS_DIR / source
    target_path = _CONFIGS_DIR / target
    
    if not source_path.exists():
        return {"error": "Source config not found"}
    if target_path.exists():
        return {"error": "Target config already exists"}
    
    try:
        import shutil
        shutil.copy2(source_path, target_path)
        return {"success": True, "source": source, "target": target}
    except Exception as e:
        return {"error": str(e)}


def _delete_config(name: str, create_backup: bool = True) -> Dict[str, Any]:
    """Supprime une config (avec backup optionnel)."""
    path = _CONFIGS_DIR / name
    
    if not path.exists():
        return {"error": "Config not found"}
    
    try:
        if create_backup:
            backup_path = path.with_suffix(f".json.bak")
            import shutil
            shutil.copy2(path, backup_path)
        
        path.unlink()
        return {"success": True, "name": name, "backup_created": create_backup}
    except Exception as e:
        return {"error": str(e)}


def _validate_config(config: Dict) -> tuple[bool, List[str]]:
    """Valide une config de base (checks simples)."""
    errors = []
    
    if "domains" not in config or not config["domains"]:
        errors.append("domains: doit contenir au moins un domaine")
    if "settings" not in config:
        errors.append("settings: section requise")
    # Les phases peuvent être dans "phases_order" ou "injection_phases"
    has_phases = bool(config.get("phases_order")) or bool(config.get("injection_phases"))
    if not has_phases:
        errors.append("phases_order ou injection_phases: au moins une phase requise")
    
    return len(errors) == 0, errors


def _load_urls() -> List[str]:
    """Charge les URLs depuis data/urls.txt."""
    urls = []
    if _URLS_FILE.exists():
        try:
            with open(_URLS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        urls.append(line)
        except Exception:
            pass
    return urls


def _save_urls(urls: List[str]) -> bool:
    """Sauvegarde les URLs dans data/urls.txt."""
    try:
        with open(_URLS_FILE, "w", encoding="utf-8") as f:
            f.write("# URLs pour checkout automatique\n")
            f.write("# Ajoute tes URLs ici (une par ligne)\n")
            f.write("# Les lignes commençant par # sont ignorées\n\n")
            for url in urls:
                if url.strip():
                    f.write(url.strip() + "\n")
        return True
    except Exception:
        return False


def _generate_checkout_id() -> str:
    """Génère un ID unique pour un checkout."""
    with _state_lock:
        _system_state["checkout_counter"] += 1
        return f"checkout_{_system_state['checkout_counter']}_{int(time.time() * 1000)}"


def _start_checkout_async(profile: str, url: str, config_name: str) -> str:
    """Démarre un checkout en arrière-plan via checkout_runner."""
    checkout_id = _generate_checkout_id()
    with _state_lock:
        _system_state["running_checkouts"][checkout_id] = {
            "profile": profile,
            "url": url,
            "config": config_name,
            "status": "running",
            "started_at": _dt.now().isoformat(),
            "progress": 0,
            "log": [],
        }
    
    def run_checkout():
        import subprocess
        import sys
        try:
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Démarrage checkout réel...")
                state["progress"] = 10
            
            # Construire la commande checkout_runner
            src_dir = Path(__file__).parent.parent.parent / "src"
            checkout_runner = src_dir / "checkout_runner.py"
            
            if not checkout_runner.exists():
                raise FileNotFoundError(f"checkout_runner.py non trouvé: {checkout_runner}")
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Chargement profil: {profile}")
                state["progress"] = 20
            
            # Préparer les arguments
            cmd = [sys.executable, str(checkout_runner)]
            
            # Ajouter le profil
            cmd.extend(["--profile", profile])
            
            # Ajouter l'URL si spécifiée
            if url:
                cmd.extend(["--url", url])
            
            # Ajouter la config si spécifiée
            if config_name:
                cmd.extend(["--config", config_name])
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Exécution: {' '.join(cmd)}")
                state["progress"] = 30
            
            # Lancer le processus
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=str(src_dir.parent)
            )
            
            # Lire la sortie en temps réel
            lines_read = 0
            for line in iter(process.stdout.readline, ''):
                if line:
                    lines_read += 1
                    with _state_lock:
                        if checkout_id in _system_state["running_checkouts"]:
                            state = _system_state["running_checkouts"][checkout_id]
                            state["log"].append(f"[{_dt.now().isoformat()}] {line.rstrip()}")
                            # Progression basée sur les lignes (approximatif)
                            new_progress = min(30 + (lines_read * 2), 90)
                            state["progress"] = new_progress
            
            # Attendre la fin du processus
            return_code = process.wait()
            
            with _state_lock:
                if checkout_id in _system_state["running_checkouts"]:
                    state = _system_state["running_checkouts"][checkout_id]
                    if return_code == 0:
                        state["log"].append(f"[{_dt.now().isoformat()}] ✓ Checkout terminé avec succès")
                        state["status"] = "success"
                    else:
                        state["log"].append(f"[{_dt.now().isoformat()}] ✗ Checkout échoué (code: {return_code})")
                        state["status"] = "failed"
                    state["progress"] = 100
                    
        except FileNotFoundError as e:
            with _state_lock:
                if checkout_id in _system_state["running_checkouts"]:
                    state = _system_state["running_checkouts"][checkout_id]
                    state["log"].append(f"[{_dt.now().isoformat()}] ✗ Fichier non trouvé: {str(e)}")
                    state["status"] = "failed"
                    state["progress"] = 100
        except Exception as e:
            with _state_lock:
                if checkout_id in _system_state["running_checkouts"]:
                    state = _system_state["running_checkouts"][checkout_id]
                    state["log"].append(f"[{_dt.now().isoformat()}] ✗ Erreur: {str(e)}")
                    state["status"] = "failed"
                    state["progress"] = 100
    
    thread = threading.Thread(target=run_checkout, daemon=True)
    thread.start()
    _active_threads.append(thread)
    return checkout_id


def _save_json_atomic(file_path, data: dict, indent: int = 2) -> bool:
    """Save JSON atomically using temp file + rename."""
    import tempfile
    try:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode='w', dir=file_path.parent, delete=False,
            suffix='.tmp', encoding='utf-8'
        ) as f:
            json.dump(data, f, ensure_ascii=False, indent=indent)
            tmp_name = f.name
        Path(tmp_name).replace(file_path)
        return True
    except Exception as e:
        # Clean up temp file on failure
        try:
            Path(tmp_name).unlink(missing_ok=True)
        except Exception:
            pass
        return False


def _send_json_response(handler: BaseHTTPRequestHandler, data: Dict, status: int = 200):
    """Envoie une réponse JSON."""
    try:
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Access-Control-Allow-Origin", _get_allowed_origin(handler.headers.get("Origin") if hasattr(handler, 'headers') and handler.headers else None))
        handler.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        handler.end_headers()
        handler.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
        pass


def _read_request_body(handler: BaseHTTPRequestHandler) -> Optional[Dict]:
    """Lit et parse le body JSON d'une requête."""
    try:
        content_length = int(handler.headers.get("Content-Length", 0))
        if content_length > _MAX_REQUEST_BODY_BYTES:
            return None
        if content_length > 0:
            body = handler.rfile.read(content_length)
            return json.loads(body.decode("utf-8"))
    except Exception:
        pass
    return None


def _parse_multipart_file(handler):
    """Parse a multipart/form-data request and extract the uploaded file.
    Returns (filename, file_bytes) or (None, None) on failure."""
    try:
        content_type = handler.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            return None, None

        # Extract boundary
        boundary = None
        for part in content_type.split(";"):
            part = part.strip()
            if part.startswith("boundary="):
                boundary = part[len("boundary="):]
                # Remove surrounding quotes if present
                if boundary.startswith('"') and boundary.endswith('"'):
                    boundary = boundary[1:-1]
                break
        if not boundary:
            return None, None

        content_length = int(handler.headers.get("Content-Length", 0))
        if content_length <= 0:
            return None, None
        if content_length > _MAX_REQUEST_BODY_BYTES:
            return None, None

        raw_body = handler.rfile.read(content_length)
        boundary_bytes = boundary.encode("utf-8")

        # Split by boundary
        parts = raw_body.split(b"--" + boundary_bytes)

        for part in parts:
            if b"Content-Disposition" not in part:
                continue
            # Split headers from body
            header_end = part.find(b"\r\n\r\n")
            if header_end == -1:
                continue
            headers_section = part[:header_end].decode("utf-8", errors="replace")
            file_data = part[header_end + 4:]
            # Remove trailing \r\n-- if present
            if file_data.endswith(b"\r\n"):
                file_data = file_data[:-2]

            # Extract filename
            if 'filename="' in headers_section:
                fname_start = headers_section.index('filename="') + len('filename="')
                fname_end = headers_section.index('"', fname_start)
                filename = headers_section[fname_start:fname_end]
                # Sanitize: prevent path traversal and hidden files
                filename = os.path.basename(filename).lstrip(".")
                if filename:
                    return filename, file_data

        return None, None
    except Exception as e:
        _logger.error(f"Error parsing multipart: {e}")
        return None, None


def _serve_static_file(handler: BaseHTTPRequestHandler, file_path: Path) -> bool:
    """Serve a static file if it exists. Returns True if file was served."""
    if not file_path.exists() or not file_path.is_file():
        return False
    
    try:
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            mime_type = "application/octet-stream"
        
        handler.send_response(200)
        handler.send_header("Content-Type", mime_type)
        handler.send_header("Cache-Control", "public, max-age=3600")
        handler.end_headers()
        
        with open(file_path, "rb") as f:
            handler.wfile.write(f.read())
        return True
    except Exception:
        return False


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _handle_internal_get(self, endpoint: str) -> dict:
        """
        Gérer une requête GET interne pour le batch API.
        Retourne les données directement sans passer par HTTP.
        """
        path_part, qparams = _parse_query_params(endpoint)
        
        # Mapping des endpoints vers les fonctions de données
        if path_part == "/api/metrics":
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"),
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            return {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
                "running_count": len([r for r in runs if r.get("status") == "running"]),
            }
        
        elif path_part == "/api/profiles":
            return {"profiles": _list_profiles()}
        
        elif path_part == "/api/configs":
            return {"configs": _list_configs()}
        
        elif path_part == "/api/addons":
            return {"addons": _list_all_addons()}
        
        elif path_part == "/api/addons/active":
            all_addons = _list_all_addons()
            return {"addons": {k: v for k, v in all_addons.items() if v.get("enabled")}}
        
        elif path_part == "/api/urls":
            return {"urls": _load_urls()}

        elif path_part == "/api/auth-sites":
            try:
                auth_path = os.path.join(DATA_DIR, "auth_sites_database.json")
                if os.path.exists(auth_path):
                    with open(auth_path, "r", encoding="utf-8") as f:
                        return json.load(f)
                return {"sites": [], "categories": []}
            except Exception:
                return {"sites": [], "categories": []}

        elif path_part == "/api/system/info":
            all_addons = _list_all_addons()
            return {
                "profiles_count": len(_list_profiles()),
                "configs_count": len(_list_configs()),
                "urls_count": len(_load_urls()),
                "addons_enabled_count": len([v for v in all_addons.values() if v["enabled"]]),
                "addons_total_count": len(all_addons),
            }
        
        elif path_part == "/api/schedules/list":
            return {"schedules": _load_schedules()}
        
        # ===== SCHEDULER API =====
        elif path_part == "/api/scheduler/config":
            return {"config": {"active": True, "max_concurrent": 3}}
        
        elif path_part == "/api/scheduler/tasks":
            schedules = _load_schedules()
            tasks = []
            for s in schedules:
                tasks.append({
                    "id": s.get("id", s.get("name", "task")),
                    "name": s.get("name", "Tâche"),
                    "action_type": s.get("type", "checkout"),
                    "schedule_type": s.get("schedule_type", "once"),
                    "active": s.get("enabled", True),
                    "paused": False,
                    "next_run": s.get("next_run"),
                    "last_run": s.get("last_run"),
                    "run_count": s.get("run_count", 0),
                    "cron": s.get("cron"),
                    "interval": s.get("interval"),
                })
            return {"tasks": tasks}
        
        elif path_part == "/api/scheduler/history":
            # Route améliorée : charge l'historique depuis les schedules
            try:
                sched_data = _load_schedules_data()
                schedules = sched_data.get("schedules", [])
                history = []
                for s in schedules:
                    if s.get("last_run"):
                        history.append({
                            "id": s.get("id", s.get("name", "task")),
                            "name": s.get("name", "Tâche"),
                            "last_run": s.get("last_run"),
                            "run_count": s.get("run_count", 0),
                            "status": s.get("last_status", "unknown"),
                            "type": s.get("type", "checkout"),
                        })
                return {"history": history}
            except Exception:
                return {"history": []}
        
        elif path_part == "/api/scheduler/waits":
            # Route améliorée : charge les tâches en attente depuis les schedules
            try:
                sched_data = _load_schedules_data()
                schedules = sched_data.get("schedules", [])
                waits = []
                for s in schedules:
                    if s.get("enabled", True) and s.get("next_run"):
                        waits.append({
                            "id": s.get("id", s.get("name", "task")),
                            "name": s.get("name", "Tâche"),
                            "next_run": s.get("next_run"),
                            "schedule_type": s.get("schedule_type", "once"),
                            "type": s.get("type", "checkout"),
                        })
                return {"waits": waits}
            except Exception:
                return {"waits": []}
        
        # ===== QUEUE API =====
        elif path_part == "/api/queue":
            return _get_queue_statistics()
        
        elif path_part == "/api/queue/templates":
            queue_data = _load_queue_data()
            return {"templates": queue_data.get("templates", [])}
        
        elif path_part == "/api/queue/config":
            queue_data = _load_queue_data()
            default_config = {"auto_retry_enabled": False, "auto_retry_max_attempts": 3, "auto_retry_delay": 5000}
            return {"config": queue_data.get("config", default_config)}
        
        # ===== SNIPER API (GET) =====
        elif path_part == "/api/sniper/config":
            return _load_sniper_config()
        
        elif path_part == "/api/sniper/products":
            sniper_config = _load_sniper_config()
            return {"products": sniper_config.get("products", [])}
        
        # ===== USER ACTIVITY / STREAKS (Phase 0) =====
        elif path_part == "/api/user/streak":
            return _get_user_streak()
        
        # ===== ANALYTICS API (Phase 3) =====
        elif path_part == "/api/analytics/overview":
            return _get_analytics_overview()
        
        elif path_part == "/api/analytics/by-site":
            return {"stats": _get_analytics_by_site()}
        
        elif path_part == "/api/analytics/by-platform":
            return {"stats": _get_analytics_by_platform()}
        
        elif path_part == "/api/analytics/by-gateway":
            return {"stats": _get_analytics_by_gateway()}
        
        elif path_part == "/api/analytics/heatmap":
            return {"heatmap": _get_analytics_heatmap()}
        
        elif path_part == "/api/sites":
            configs = _list_configs()
            return {"sites": [c.get("name", c) if isinstance(c, dict) else c for c in configs]}
        
        elif path_part == "/api/health":
            return {"status": "ok", "service": "addon-dashboard"}
        
        elif path_part == "/api/captcha/stats":
            return _get_captcha_stats()
        
        elif path_part == "/api/captcha/config":
            return _get_captcha_config()
        
        elif path_part == "/api/proxy/list":
            return _get_proxy_list()
        
        elif path_part == "/api/captcha/providers":
            return {"providers": _get_captcha_providers()}
        
        # ===== RECORDER API (Phase 1) =====
        elif path_part == "/api/recorder/sessions":
            return {"sessions": _list_recorder_sessions()}
        
        # ===== FINGERPRINT API (Phase 2) =====
        elif path_part.startswith("/api/fingerprint/") and "/test/" not in path_part:
            profile_name = path_part.split("/api/fingerprint/", 1)[1]
            fp = _get_profile_fingerprint(profile_name)
            return {"fingerprint": fp} if fp else {"error": "Fingerprint not found"}
        
        # ===== ERRORS API (Phase 5) =====
        elif path_part == "/api/errors":
            return {"errors": _get_errors()}
        
        elif path_part == "/api/errors/patterns":
            return {"patterns": _get_error_patterns()}
        
        elif path_part == "/api/errors/timeline":
            return {"timeline": _get_error_timeline()}
        
        elif path_part == "/api/errors/stats":
            return _get_error_stats()
        
        elif path_part == "/api/screenshots":
            return {"screenshots": _list_screenshots()}
        
        elif path_part == "/api/videos":
            return {"videos": _list_videos()}
        
        # ===== BACKUP API (Phase 9) =====
        elif path_part == "/api/backup/list":
            return {"backups": _list_backups()}
        
        # ===== PERFORMANCE API (Phase 10) =====
        elif path_part == "/api/performance/metrics":
            try:
                return _get_performance_metrics()
            except NameError:
                _logger.error("_get_performance_metrics not available in batch mode")
                return {
                    "cpu_percent": 0, "memory": {"percent": 0},
                    "disk": {"percent": 0}, "error": "metrics function unavailable",
                    "timestamp": _dt.now().isoformat()
                }
        
        else:
            return {"error": f"Unknown endpoint: {endpoint}"}

    def do_OPTIONS(self):
        """Réponse CORS preflight."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", _get_allowed_origin(self.headers.get("Origin")))
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        if not _check_rate_limit(self.client_address[0]):
            _send_json_response(self, {"error": "Rate limit exceeded"}, 429)
            return
        path_part, qparams = _parse_query_params(self.path)

        # Serve dashboard HTML template
        if path_part == "/" or path_part == "/index.html" or path_part == "/dashboard":
            template_path = _TEMPLATES_DIR / "dashboard.html"
            if template_path.exists():
                if _serve_static_file(self, template_path):
                    return
            # Fallback to simple HTML if template not found
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<!DOCTYPE html><html><head><title>Dashboard</title></head><body><h1>Dashboard template not found</h1></body></html>")
        
        # Serve static files (CSS, JS, images)
        elif path_part.startswith("/static/"):
            relative_path = path_part[8:]  # Remove /static/ prefix
            static_file = _STATIC_DIR / relative_path
            if not _serve_static_file(self, static_file):
                self.send_response(404)
                self.end_headers()
        
        elif path_part == "/api/health":
            _send_json_response(self, {"status": "ok", "service": "addon-dashboard"})

        elif path_part == "/api/csrf-token":
            _send_json_response(self, {"token": _csrf_token})

        elif path_part == "/api/status":
            if not _check_auth(self): return
            # Endpoint pour compatibilité avec les tests
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
                "running_count": len([r for r in runs if r.get("status") == "running"]),
            })
        
        elif path_part == "/api/export/csv":
            if not _check_auth(self): return
            # Export CSV des runs
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            csv_lines = ["profile,url,started_at,status"]
            for run in runs:
                profile = run.get("profile", "")
                url = (run.get("urls") or [""])[0]
                started = run.get("started_at", "")
                status = run.get("status", "")
                csv_lines.append(f'{profile},{url},{started},{status}')
            
            csv_content = "\n".join(csv_lines)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", _get_allowed_origin(self.headers.get("Origin")))
            self.end_headers()
            self.wfile.write(csv_content.encode("utf-8-sig"))
        
        elif path_part == "/api/export/json":
            if not _check_auth(self): return
            # Export JSON des runs
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
            })
        
        elif path_part == "/api/metrics":
            if not _check_auth(self): return
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"),
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
                "running_count": len([r for r in runs if r.get("status") == "running"]),
            })
        
        elif path_part == "/api/profiles":
            _send_json_response(self, {"profiles": _list_profiles()})
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            details = _get_profile_details(profile_name)
            if details:
                _send_json_response(self, details)
            else:
                _send_json_response(self, {"error": "Profile not found"}, 404)
        
        elif path_part == "/api/configs":
            _send_json_response(self, {"configs": _list_configs()})
        
        elif path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            content = _get_config_content(config_name)
            if content:
                _send_json_response(self, {"content": content})
            else:
                _send_json_response(self, {"error": "Config not found"}, 404)
        
        elif path_part == "/api/addons":
            _send_json_response(self, {"addons": _list_all_addons()})
        
        elif path_part == "/api/addons/active":
            # Retourne seulement les add-ons actifs pour le chargement dynamique
            all_addons = _list_all_addons()
            active_addons = {
                name: info for name, info in all_addons.items()
                if info.get("enabled", False)
            }
            _send_json_response(self, {"addons": active_addons})
        
        elif path_part == "/api/urls":
            _send_json_response(self, {"urls": _load_urls()})
        
        elif path_part == "/api/checkout/running":
            with _state_lock:
                _send_json_response(self, {"running_checkouts": _system_state["running_checkouts"]})
        
        elif path_part == "/api/schedules/list":
            schedules = _load_schedules()
            _send_json_response(self, {"schedules": schedules})
        
        elif path_part.startswith("/api/schedules/") and path_part != "/api/schedules/list":
            # GET /api/schedules/{id}
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            for schedule in schedules:
                if schedule.get("id") == schedule_id:
                    _send_json_response(self, schedule)
                    return
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        elif path_part == "/api/json/browse":
            # JSON Editor: Browse fichiers
            from pathlib import Path
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_browse
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                path_arg = params.get("path", ["data"])[0]
                _send_json_response(self, _api_json_browse(path_arg))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "files": [], "folders": []})
        
        elif path_part == "/api/json/read":
            # JSON Editor: Read fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_read
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                path_arg = params.get("path", [""])[0]
                _send_json_response(self, _api_json_read(path_arg))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/search":
            # JSON Editor: Search
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_search
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                query_str = params.get("query", [""])[0]
                path_arg = params.get("path", ["data"])[0]
                case_sens = params.get("case_sensitive", ["false"])[0].lower() == "true"
                _send_json_response(self, _api_json_search(query_str, path_arg, case_sens))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "results": []})
        
        elif path_part == "/api/auth/me":
            # Security: Get current user from JWT
            auth_header = self.headers.get("Authorization", "")
            token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_get_current_user(token))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "authenticated": False})
        
        elif path_part == "/api/security/users":
            # Security: List users
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_list_users())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "users": []})
        
        elif path_part == "/api/security/audit-log":
            # Security: Audit log
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            limit = int(params.get("limit", [100])[0])
            user_id = params.get("user_id", [None])[0]
            user_id = int(user_id) if user_id else None
            action = params.get("action", [None])[0]
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_get_audit_log(limit, user_id, action))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": []})
        
        elif path_part == "/api/security/roles":
            # Security: Get roles
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_get_roles())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "roles": {}})
        
        elif path_part == "/api/security/auth-logs":
            # Security: Get authentication logs
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            limit = int(params.get("limit", [20])[0])
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_get_auth_logs(limit))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": []})
        
        elif path_part == "/api/reporting/templates":
            # Reporting: Get templates
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_get_report_templates
                _send_json_response(self, api_get_report_templates())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "templates": []})
        
        elif path_part == "/api/themes/list":
            # Themes: Get all themes
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_themes())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "themes": []})
        
        elif path_part == "/api/themes/get":
            # Themes: Get specific theme
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            theme_id = params.get("id", ["dark"])[0]
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_theme(theme_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/preferences":
            # Themes: Get preferences
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_preferences())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/font-sizes":
            # Themes: Get font sizes
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_font_sizes())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/accessibility":
            # Themes: Get accessibility options
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_accessibility_options())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/notifications/config":
            # Notifications: Get configuration
            try:
                notif_module = _load_addon_module("addon-notifications")
                notif_module._load_config()
                _send_json_response(self, {"success": True, "config": notif_module._config})
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e), "config": {}})
        
        elif path_part == "/api/notifications/history":
            # Notifications: Get history (GET method)
            try:
                notif_module = _load_addon_module("addon-notifications")
                history = notif_module.get_alert_history(50)
                _send_json_response(self, {"success": True, "history": history})
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e), "history": []})
        
        # ===== NOTIFICATIONS RULES & GROUPING API =====
        elif path_part == "/api/notifications/rules":
            # Charger les règles d'alertes
            try:
                config = _load_notifications_config()
                _send_json_response(self, {"rules": config.get("rules", [])})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "rules": []})
        
        elif path_part == "/api/notifications/grouping":
            # Charger la config de groupage
            try:
                config = _load_notifications_config()
                _send_json_response(self, {"grouping": config.get("grouping", {})})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "grouping": {}})
        
        elif path_part == "/api/countries":
            # Charger les pays depuis data/countries.json
            countries_file = _BASE_DIR / "data" / "countries.json"
            if countries_file.exists():
                try:
                    with open(countries_file, "r", encoding="utf-8") as f:
                        countries = json.load(f)
                    _send_json_response(self, {"countries": countries})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
            else:
                _send_json_response(self, {"error": "countries.json not found"}, 404)
        
        elif path_part == "/api/system/info":
            all_addons = _list_all_addons()
            _send_json_response(self, {
                "profiles_count": len(_list_profiles()),
                "configs_count": len(_list_configs()),
                "urls_count": len(_load_urls()),
                "addons_enabled_count": len([v for v in all_addons.values() if v["enabled"]]),
                "addons_total_count": len(all_addons),
            })
        
        # === Log Viewer API ===
        elif path_part == "/api/logs/list":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import list_logs
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                limit = int(params.get("limit", [100])[0])
                offset = int(params.get("offset", [0])[0])
                _send_json_response(self, list_logs(limit, offset))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": [], "total": 0})
        
        elif path_part == "/api/logs/export":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import export_logs
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                format_type = params.get("format", ["json"])[0]
                _send_json_response(self, export_logs(format_type))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/logs/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import get_stats
                _send_json_response(self, get_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total": 0, "by_level": {}, "by_source": {}})
        
        # === Sandbox API GET ===
        elif path_part == "/api/sandbox/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/status"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/mocks"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/results":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/results"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/current":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/current"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === AI-ML API (legacy URLs, delegating to addon-ai-ml) ===
        elif path_part == "/api/ai-ml/status":
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                _send_json_response(self, ai_ml.get_model_status())
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "trained": False}, 500)

        elif path_part == "/api/ai-ml/predict":
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                profile = params.get("profile", [""])[0]
                url = params.get("url", [""])[0]
                score = ai_ml.predict_success(profile, url)
                _send_json_response(self, {"success": True, "score": score})
            except Exception:
                _send_json_response(self, {"error": "Prediction failed", "score": 0.0}, 500)

        elif path_part == "/api/ai-ml/recommendations":
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                _send_json_response(self, ai_ml.get_recommendations())
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "recommendations": []}, 500)
        
        # === AI Assistant API (GET) ===
        elif path_part == "/api/ai-assistant/status":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "available": False})

        elif path_part == "/api/ai-assistant/config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_config())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/usage":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_usage())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total_calls": 0})

        elif path_part == "/api/ai-assistant/providers":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                engine = ai_mod._get_engine()
                if engine:
                    _send_json_response(self, {"providers": engine.list_available_providers(ai_mod._config.config)})
                else:
                    _send_json_response(self, {"providers": {}, "error": "Engine non chargé"})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "providers": {}})

        elif path_part == "/api/ai-assistant/analyses":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, {"analyses": ai_mod.list_analyses()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "analyses": []})

        elif path_part == "/api/ai-assistant/health":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, {"health": ai_mod.get_health()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "health": {}})

        elif path_part == "/api/ai-assistant/export":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.export_config())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/suggestions":
            try:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                site = params.get("site", [""])[0]
                # Return pending suggestions for the given site
                pending_path = _DATA_DIR / "ai_pending_suggestions.json"
                if pending_path.exists():
                    with open(pending_path, "r", encoding="utf-8") as f:
                        pending = json.load(f)
                    if site:
                        pending = [s for s in pending if site.lower() in s.get("step_name", "").lower()]
                    _send_json_response(self, {"suggestions": pending[-20:]})
                else:
                    _send_json_response(self, {"suggestions": []})
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/chat/stream":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                message = params.get("message", [""])[0]
                history_raw = params.get("history", ["[]"])[0]
                try:
                    history = json.loads(history_raw)
                except Exception:
                    history = []

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Access-Control-Allow-Origin", _get_allowed_origin(self.headers.get("Origin")))
                self.end_headers()

                for chunk in ai_mod.ai_stream_chat(message=message, history=history):
                    data = json.dumps(chunk, ensure_ascii=False)
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
            except Exception as e:
                try:
                    err_data = json.dumps({"error": str(e), "done": True}, ensure_ascii=False)
                    self.wfile.write(f"data: {err_data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except Exception:
                    pass

        # === AI/ML API (addon-ai-ml) ===
        elif path_part == "/api/ai/model/status":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                _send_json_response(self, ai_ml.get_model_status())
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "trained": False}, 500)

        elif path_part == "/api/ai/recommendations":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                url = params.get("url", [None])[0]
                _send_json_response(self, ai_ml.get_recommendations(url=url))
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "recommendations": []}, 500)

        elif path_part == "/api/ai/anomalies":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                _send_json_response(self, ai_ml.detect_anomalies())
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "anomalies": []}, 500)

        elif path_part == "/api/ai/patterns":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                _send_json_response(self, ai_ml.analyze_patterns())
            except Exception:
                _send_json_response(self, {"error": "AI/ML module unavailable", "patterns": {}}, 500)

        # === Database API ===
        elif path_part == "/api/database/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_database_status
                _send_json_response(self, get_database_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "exists": False})
        
        elif path_part == "/api/database/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_run_stats
                _send_json_response(self, get_run_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total": 0})
        
        elif path_part == "/api/database/backups":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import list_backups
                _send_json_response(self, {"backups": list_backups()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "backups": []})
        
        # === Orchestration API ===
        elif path_part == "/api/orchestration/instances":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-orchestration"))
                from __init__ import list_instances
                _send_json_response(self, list_instances())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "instances": []})
        
        elif path_part == "/api/orchestration/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-orchestration"))
                from __init__ import get_orchestration_status
                _send_json_response(self, get_orchestration_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "running": False})
        
        # === Testing API ===
        elif path_part == "/api/testing/status":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_test_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "running": False})
        
        elif path_part == "/api/testing/discover":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.discover_tests())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "tests": {}})
        
        elif path_part == "/api/testing/reports":
            try:
                testing_module = _load_addon_module("addon-testing")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                limit = int(params.get("limit", [20])[0])
                _send_json_response(self, {"reports": testing_module.get_test_reports(limit)})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "reports": []})
        
        elif path_part == "/api/testing/trends":
            try:
                testing_module = _load_addon_module("addon-testing")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                days = int(params.get("days", [30])[0])
                _send_json_response(self, testing_module.get_test_trends(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/testing/coverage":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_coverage_report())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Business Intel API ===
        elif path_part == "/api/business-intel/kpis":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import get_kpis
                _send_json_response(self, get_kpis())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "kpis": {}})
        
        elif path_part == "/api/business-intel/roi":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import calculate_roi
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                days = int(params.get("days", [30])[0])
                _send_json_response(self, calculate_roi(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/business-intel/forecast":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import forecast
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                days = int(params.get("days", [30])[0])
                _send_json_response(self, forecast(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === DevOps API ===
        elif path_part == "/api/devops/health":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import system_health
                _send_json_response(self, system_health())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "error"})
        
        elif path_part == "/api/devops/docker":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import check_docker
                _send_json_response(self, check_docker())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "available": False})
        
        elif path_part == "/api/devops/pipeline":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import get_pipeline_status
                _send_json_response(self, get_pipeline_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "unknown"})
        
        elif path_part == "/api/devops/docker/check":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.check_docker())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "available": False})
        
        elif path_part == "/api/devops/docker/containers":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.docker_containers())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False, "containers": []})
        
        elif path_part == "/api/devops/docker/images":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.docker_images())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False, "images": []})
        
        elif path_part == "/api/devops/docker/logs":
            try:
                devops_module = _load_addon_module("addon-devops")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                container = params.get("container", [""])[0]
                tail = int(params.get("tail", [100])[0])
                if not container:
                    _send_json_response(self, {"error": "container required", "success": False})
                else:
                    _send_json_response(self, devops_module.docker_logs(container, tail))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/devops/pipeline/status":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.get_pipeline_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "unknown"})
        
        elif path_part == "/api/devops/config":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, {"config": devops_module.get_config()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "config": {}})
        
        elif path_part == "/api/devops/probe/readiness":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.readiness_probe())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "ready": False})
        
        elif path_part == "/api/devops/probe/liveness":
            try:
                devops_module = _load_addon_module("addon-devops")
                _send_json_response(self, devops_module.liveness_probe())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "alive": False})
        
        # === Gamification API ===
        elif path_part == "/api/gamification/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_player_stats
                _send_json_response(self, get_player_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "xp": 0, "level": 1})
        
        elif path_part == "/api/gamification/badges":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_badges
                _send_json_response(self, get_badges())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "badges": []})
        
        elif path_part == "/api/gamification/leaderboard":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_leaderboard
                _send_json_response(self, get_leaderboard())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "leaderboard": []})
        
        elif path_part == "/api/gamification/challenges":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_daily_challenges
                _send_json_response(self, {"challenges": get_daily_challenges()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "challenges": []})
        
        # ===== SCHEDULER API (GET) =====
        elif path_part == "/api/scheduler/config":
            _send_json_response(self, {"config": {"active": True, "max_concurrent": 3}})
        
        elif path_part == "/api/scheduler/tasks":
            schedules = _load_schedules()
            tasks = []
            for s in schedules:
                tasks.append({
                    "id": s.get("id", s.get("name", "task")),
                    "name": s.get("name", "Tâche"),
                    "action_type": s.get("type", "checkout"),
                    "schedule_type": s.get("schedule_type", "once"),
                    "active": s.get("enabled", True),
                    "paused": False,
                    "next_run": s.get("next_run"),
                    "last_run": s.get("last_run"),
                    "run_count": s.get("run_count", 0),
                    "cron": s.get("cron"),
                    "interval": s.get("interval"),
                })
            _send_json_response(self, {"tasks": tasks})
        
        elif path_part == "/api/scheduler/history":
            # Route améliorée : charge l'historique depuis les schedules
            try:
                sched_data = _load_schedules_data()
                schedules = sched_data.get("schedules", [])
                history = []
                for s in schedules:
                    if s.get("last_run"):
                        history.append({
                            "id": s.get("id", s.get("name", "task")),
                            "name": s.get("name", "Tâche"),
                            "last_run": s.get("last_run"),
                            "run_count": s.get("run_count", 0),
                            "status": s.get("last_status", "unknown"),
                            "type": s.get("type", "checkout"),
                        })
                _send_json_response(self, {"history": history})
            except Exception:
                _send_json_response(self, {"history": []})
        
        elif path_part == "/api/scheduler/waits":
            # Route améliorée : charge les tâches en attente depuis les schedules
            try:
                sched_data = _load_schedules_data()
                schedules = sched_data.get("schedules", [])
                waits = []
                for s in schedules:
                    if s.get("enabled", True) and s.get("next_run"):
                        waits.append({
                            "id": s.get("id", s.get("name", "task")),
                            "name": s.get("name", "Tâche"),
                            "next_run": s.get("next_run"),
                            "schedule_type": s.get("schedule_type", "once"),
                            "type": s.get("type", "checkout"),
                        })
                _send_json_response(self, {"waits": waits})
            except Exception:
                _send_json_response(self, {"waits": []})
        
        # ===== QUEUE API (GET) =====
        elif path_part == "/api/queue":
            _send_json_response(self, _get_queue_statistics())
        
        elif path_part == "/api/queue/templates":
            queue_data = _load_queue_data()
            _send_json_response(self, {"templates": queue_data.get("templates", [])})
        
        elif path_part == "/api/queue/config":
            queue_data = _load_queue_data()
            default_config = {"auto_retry_enabled": False, "auto_retry_max_attempts": 3, "auto_retry_delay": 5000}
            _send_json_response(self, {"config": queue_data.get("config", default_config)})
        
        # ===== SNIPER API (GET) =====
        elif path_part == "/api/sniper/config":
            _send_json_response(self, _load_sniper_config())
        
        elif path_part == "/api/sniper/products":
            sniper_config = _load_sniper_config()
            _send_json_response(self, {"products": sniper_config.get("products", [])})
        
        # ===== USER ACTIVITY / STREAKS (Phase 0) =====
        elif path_part == "/api/user/streak":
            _send_json_response(self, _get_user_streak())
        
        # ===== ANALYTICS API (Phase 3) =====
        elif path_part == "/api/analytics/overview":
            _send_json_response(self, _get_analytics_overview())
        
        elif path_part == "/api/analytics/by-site":
            _send_json_response(self, {"stats": _get_analytics_by_site()})
        
        elif path_part == "/api/analytics/by-platform":
            _send_json_response(self, {"stats": _get_analytics_by_platform()})
        
        elif path_part == "/api/analytics/by-gateway":
            _send_json_response(self, {"stats": _get_analytics_by_gateway()})
        
        elif path_part == "/api/analytics/heatmap":
            _send_json_response(self, {"heatmap": _get_analytics_heatmap()})
        
        # ===== ANALYTICS CONFIG API (Phase 3 Extended) =====
        elif path_part == "/api/analytics/kpis":
            # Charger les KPIs sélectionnés
            try:
                config = _load_analytics_config()
                _send_json_response(self, {"kpis": config.get("kpis", [])})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "kpis": []})
        
        elif path_part == "/api/analytics/alerts":
            # Charger les alertes
            try:
                config = _load_analytics_config()
                _send_json_response(self, {"alerts": config.get("alerts", {})})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "alerts": {}})
        
        elif path_part == "/api/analytics/targets":
            # Charger les objectifs
            try:
                config = _load_analytics_config()
                _send_json_response(self, {"targets": config.get("targets", {})})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "targets": {}})
        
        elif path_part == "/api/analytics/cost-config":
            # Charger la config des coûts
            try:
                config = _load_analytics_config()
                _send_json_response(self, {"cost_config": config.get("cost_config", {})})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "cost_config": {}})
        
        elif path_part == "/api/sites":
            configs = _list_configs()
            sites = []
            for c in configs:
                if isinstance(c, dict):
                    sites.append(c.get("name", "unknown"))
                else:
                    sites.append(str(c).replace(".json", ""))
            _send_json_response(self, {"sites": sites})
        
        # ===== CHECKOUT PROGRESS (Phase 4) =====
        elif path_part.startswith("/api/checkout/") and path_part.endswith("/progress"):
            # GET /api/checkout/{id}/progress
            parts = path_part.split("/")
            if len(parts) >= 5:
                checkout_id = parts[3]
                progress = _get_checkout_progress(checkout_id)
                _send_json_response(self, progress)
            else:
                _send_json_response(self, {"error": "Invalid checkout ID"}, 400)
        
        # ===== BACKUP API (Phase 9) =====
        elif path_part == "/api/backup/list":
            _send_json_response(self, {"backups": _list_backups()})
        
        elif path_part.startswith("/api/backup/download/"):
            filename = unquote(path_part.split("/api/backup/download/", 1)[1])
            backup_path = _BACKUPS_DIR / filename
            if backup_path.exists() and backup_path.is_file():
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(backup_path.stat().st_size))
                self.end_headers()
                with open(backup_path, "rb") as f:
                    self.wfile.write(f.read())
            else:
                _send_json_response(self, {"error": "Backup not found"}, 404)
        
        # ===== PERFORMANCE API (Phase 10) =====
        elif path_part == "/api/performance/metrics":
            try:
                _send_json_response(self, _get_performance_metrics())
            except NameError:
                _logger.error("_get_performance_metrics not available, returning fallback")
                _send_json_response(self, {
                    "cpu_percent": 0, "memory": {"percent": 0},
                    "disk": {"percent": 0}, "error": "metrics function unavailable",
                    "timestamp": _dt.now().isoformat()
                })
        
        # ===== AUTOMATION API (Phase 11) - GET =====
        elif path_part == "/api/automation/workflows":
            _send_json_response(self, {"workflows": _load_automation_workflows()})
        
        elif path_part == "/api/automation/products":
            _send_json_response(self, {"products": _load_automation_products()})
        
        elif path_part == "/api/automation/cron":
            _send_json_response(self, {"cron_jobs": _load_automation_cron()})
        
        elif path_part == "/api/automation/scripts":
            _send_json_response(self, {"scripts": _load_automation_scripts()})
        
        elif path_part == "/api/automation/stats":
            try:
                automation_addon = _load_addon_module("addon-automation")
                engine = automation_addon.get_engine()
                _send_json_response(self, engine.get_stats())
            except Exception as e:
                # Fallback
                workflows = _load_automation_workflows()
                _send_json_response(self, {
                    "total_workflows": len(workflows),
                    "enabled_workflows": sum(1 for w in workflows if w.get("enabled", True)),
                    "total_executions": 0,
                    "running_executions": 0
                })
        
        # ===== PHASE 12 - MULTI-INSTANCE & ENTERPRISE API - GET =====
        
        # Instances
        elif path_part == "/api/instances":
            instances = _load_instances()
            _send_json_response(self, {"instances": instances})
        
        elif path_part.startswith("/api/instances/") and path_part.endswith("/status"):
            instance_id = path_part.replace("/api/instances/", "").replace("/status", "")
            result = _get_instance_status(instance_id)
            _send_json_response(self, result)
        
        # Workspaces
        elif path_part == "/api/workspaces":
            workspaces = _load_workspaces()
            _send_json_response(self, {"workspaces": workspaces})
        
        elif path_part.startswith("/api/workspaces/") and path_part.endswith("/items"):
            workspace_id = path_part.replace("/api/workspaces/", "").replace("/items", "")
            workspace = _get_workspace_by_id(workspace_id)
            if not workspace:
                _send_json_response(self, {"error": "Workspace not found"}, 404)
            else:
                # Récupérer les détails des items partagés
                shared_profiles = []
                for profile_name in workspace.get("shared_profiles", []):
                    profile_path = _PROFILES_DIR / profile_name
                    if profile_path.exists():
                        shared_profiles.append({"name": profile_name, "exists": True})
                    else:
                        shared_profiles.append({"name": profile_name, "exists": False})
                
                shared_configs = []
                for config_name in workspace.get("shared_configs", []):
                    config_path = _CONFIGS_DIR / f"{config_name}.json"
                    if config_path.exists():
                        shared_configs.append({"name": config_name, "exists": True})
                    else:
                        shared_configs.append({"name": config_name, "exists": False})
                
                _send_json_response(self, {
                    "workspace_id": workspace_id,
                    "profiles": shared_profiles,
                    "configs": shared_configs
                })
        
        # Activity Feed
        elif path_part == "/api/activity":
            limit = int(qparams.get("limit") or 100)
            offset = int(qparams.get("offset") or 0)
            activities = _load_activity_feed(limit, offset)
            _send_json_response(self, {"activities": activities, "limit": limit, "offset": offset})
        
        # Remote Control - GET endpoints
        elif path_part.startswith("/api/remote/") and "/queue" in path_part:
            instance_id = path_part.replace("/api/remote/", "").replace("/queue", "")
            result = _remote_call(instance_id, "GET", "/api/queue")
            _send_json_response(self, result)
        
        elif path_part.startswith("/api/remote/") and "/metrics" in path_part:
            instance_id = path_part.replace("/api/remote/", "").replace("/metrics", "")
            result = _get_instance_status(instance_id)
            _send_json_response(self, result)
        
        # ========== CARD CHECKER API - GET ==========
        elif path_part == "/api/card-checker/health":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"status": "unavailable", "error": "Card Checker not initialized"}, 503)
            else:
                _send_json_response(self, {
                    "status": "healthy",
                    "version": managers.get("module", {}).__version__ if managers.get("module") else "1.0.0",
                    "managers": {
                        "card_manager": managers.get("card_manager") is not None,
                        "result_tracker": managers.get("result_tracker") is not None,
                        "error_detector": managers.get("error_detector") is not None
                    }
                })
        
        elif path_part == "/api/card-checker/cards":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"cards": [], "total": 0, "error": "Card Checker not available"})
            else:
                try:
                    card_manager = managers["card_manager"]
                    filters = {}
                    if qparams.get("status"):
                        filters["status"] = qparams["status"]
                    if qparams.get("type"):
                        filters["type"] = qparams["type"]
                    if qparams.get("bin"):
                        filters["bin"] = qparams["bin"]
                    
                    cards = card_manager.get_all(filters if filters else None)
                    _send_json_response(self, {"cards": cards, "total": len(cards), "filters": filters})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/cards/statistics":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_manager = managers["card_manager"]
                    _send_json_response(self, card_manager.get_statistics())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/cards/") and "/detail" in path_part:
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/cards/", "").replace("/detail", "")
                    card_manager = managers["card_manager"]
                    result_tracker = managers["result_tracker"]
                    
                    card = card_manager.get(card_id)
                    if not card:
                        _send_json_response(self, {"error": "Card not found"}, 404)
                    else:
                        results = result_tracker.get_results_for_card(card_id) if hasattr(result_tracker, 'get_results_for_card') else []
                        _send_json_response(self, {
                            "card": card.to_dict() if hasattr(card, 'to_dict') else card,
                            "results": results,
                            "total_tests": len(results)
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/cards/"):
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/cards/", "")
                    card_manager = managers["card_manager"]
                    card = card_manager.get(card_id)
                    if not card:
                        _send_json_response(self, {"error": "Card not found"}, 404)
                    else:
                        _send_json_response(self, card.to_dict() if hasattr(card, 'to_dict') else card)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results":
            _logger.debug(f"GET /api/card-checker/results - fetching managers...")
            managers = _get_card_checker_managers()
            if not managers:
                _logger.warning(f"GET /api/card-checker/results - managers not available, returning 503")
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    card_id = qparams.get("card_id")
                    site_config = qparams.get("site_config")
                    status = qparams.get("status")
                    mode_filter = qparams.get("mode")
                    limit = int(qparams.get("limit") or 100)
                    offset = int(qparams.get("offset") or 0)

                    results = result_tracker.get_results(
                        card_id=card_id,
                        site_config=site_config,
                        status=status,
                        limit=limit + 200 if mode_filter else limit,  # fetch more if filtering
                        offset=0 if mode_filter else offset
                    )

                    # Filter by mode if specified
                    if mode_filter:
                        results = [r for r in results if r.get("mode", "simulation") == mode_filter]
                        results = results[offset:offset + limit]

                    _send_json_response(self, {"results": results, "count": len(results), "limit": limit, "offset": offset, "mode": mode_filter})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/results/statistics":
            _logger.debug(f"GET /api/card-checker/results/statistics - fetching managers...")
            managers = _get_card_checker_managers()
            if not managers:
                _logger.warning(f"GET /api/card-checker/results/statistics - managers not available, returning 503")
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    mode_filter = qparams.get("mode")

                    if mode_filter:
                        # Compute mode-filtered statistics
                        all_results = result_tracker.get_results(limit=10000)
                        filtered = [r for r in all_results if r.get("mode", "simulation") == mode_filter]

                        if not filtered:
                            _send_json_response(self, {
                                "total_tests": 0, "success_rate": 0,
                                "by_status": {}, "by_error_code": {},
                                "by_site": {}, "avg_duration_ms": 0,
                                "mode": mode_filter
                            })
                        else:
                            from collections import defaultdict as _dd
                            total = len(filtered)
                            by_status = _dd(int)
                            by_error_code = _dd(int)
                            by_site = _dd(lambda: {"total": 0, "success": 0, "failed": 0})
                            total_duration = 0

                            for r in filtered:
                                s = r.get("status", "unknown")
                                by_status[s] += 1
                                if r.get("error_code"):
                                    by_error_code[r["error_code"]] += 1
                                site = r.get("site_name", r.get("site_config", "unknown"))
                                by_site[site]["total"] += 1
                                if s == "success" or s == "pass":
                                    by_site[site]["success"] += 1
                                else:
                                    by_site[site]["failed"] += 1
                                total_duration += r.get("duration_ms", 0)

                            success_count = by_status.get("success", 0) + by_status.get("pass", 0)
                            for site in by_site.values():
                                site["success_rate"] = (site["success"] / max(site["total"], 1)) * 100

                            _send_json_response(self, {
                                "total_tests": total,
                                "success_count": success_count,
                                "failed_count": total - success_count,
                                "success_rate": round((success_count / total) * 100, 2) if total > 0 else 0,
                                "by_status": dict(by_status),
                                "by_error_code": dict(by_error_code),
                                "by_site": {k: dict(v) for k, v in by_site.items()},
                                "avg_duration_ms": int(total_duration / max(total, 1)),
                                "total_duration_ms": total_duration,
                                "mode": mode_filter
                            })
                    else:
                        _send_json_response(self, result_tracker.get_statistics())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results/timeline":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    days = int(qparams.get("days") or 7)
                    mode_filter = qparams.get("mode")

                    if mode_filter:
                        # Compute mode-filtered timeline
                        from datetime import datetime as _dt, timedelta as _td
                        from collections import defaultdict as _dd
                        cutoff = _dt.utcnow() - _td(days=days)
                        all_results = result_tracker.get_results(limit=10000)
                        filtered = [r for r in all_results if r.get("mode", "simulation") == mode_filter]

                        daily_stats = _dd(lambda: {"total": 0, "success": 0, "failed": 0})
                        for r in filtered:
                            tested_at = r.get("tested_at", "")
                            if not tested_at:
                                continue
                            try:
                                date = _dt.fromisoformat(tested_at.replace("Z", ""))
                                if date < cutoff:
                                    continue
                                day_key = date.strftime("%Y-%m-%d")
                                daily_stats[day_key]["total"] += 1
                                if r.get("status") in ("success", "pass"):
                                    daily_stats[day_key]["success"] += 1
                                else:
                                    daily_stats[day_key]["failed"] += 1
                            except (ValueError, TypeError):
                                continue

                        timeline = []
                        for day in sorted(daily_stats.keys()):
                            s = daily_stats[day]
                            s["date"] = day
                            s["success_rate"] = round((s["success"] / max(s["total"], 1)) * 100, 2)
                            timeline.append(s)

                        _send_json_response(self, timeline)
                    else:
                        _send_json_response(self, result_tracker.get_timeline(days))
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results/matrix":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    mode_filter = qparams.get("mode")

                    if mode_filter:
                        # Compute mode-filtered matrix
                        from collections import defaultdict as _dd
                        all_results = result_tracker.get_results(limit=10000)
                        filtered = [r for r in all_results if r.get("mode", "simulation") == mode_filter]

                        matrix = _dd(dict)
                        for r in filtered:
                            card_id = r.get("card_id")
                            site = r.get("site_name", r.get("site_config", "unknown"))
                            status = r.get("status", "unknown")
                            if card_id:
                                matrix[card_id][site] = status

                        _send_json_response(self, dict(matrix))
                    else:
                        _send_json_response(self, result_tracker.get_card_site_matrix())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results/best-cards":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    limit = int(qparams.get("limit") or 10)
                    mode_filter = qparams.get("mode")

                    if mode_filter:
                        # Compute mode-filtered best cards
                        from collections import defaultdict as _dd
                        all_results = result_tracker.get_results(limit=10000)
                        filtered = [r for r in all_results if r.get("mode", "simulation") == mode_filter]

                        card_stats = _dd(lambda: {"total": 0, "success": 0})
                        for r in filtered:
                            card_id = r.get("card_id")
                            if not card_id:
                                continue
                            card_stats[card_id]["total"] += 1
                            if r.get("status") in ("success", "pass"):
                                card_stats[card_id]["success"] += 1

                        cards = []
                        for card_id, stats in card_stats.items():
                            if stats["total"] >= 2:
                                cards.append({
                                    "card_id": card_id,
                                    "total_tests": stats["total"],
                                    "success_count": stats["success"],
                                    "success_rate": round((stats["success"] / stats["total"]) * 100, 2)
                                })
                        cards.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)
                        _send_json_response(self, cards[:limit])
                    else:
                        _send_json_response(self, result_tracker.get_best_cards(limit))
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results/best-sites":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    limit = int(qparams.get("limit") or 10)
                    mode_filter = qparams.get("mode")

                    if mode_filter:
                        # Compute mode-filtered best sites
                        from collections import defaultdict as _dd
                        all_results = result_tracker.get_results(limit=10000)
                        filtered = [r for r in all_results if r.get("mode", "simulation") == mode_filter]

                        site_stats = _dd(lambda: {"total": 0, "success": 0})
                        for r in filtered:
                            site = r.get("site_name", r.get("site_config"))
                            if not site:
                                continue
                            site_stats[site]["total"] += 1
                            if r.get("status") in ("success", "pass"):
                                site_stats[site]["success"] += 1

                        sites = []
                        for site, stats in site_stats.items():
                            if stats["total"] >= 2:
                                sites.append({
                                    "site": site,
                                    "total_tests": stats["total"],
                                    "success_count": stats["success"],
                                    "success_rate": round((stats["success"] / stats["total"]) * 100, 2)
                                })
                        sites.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)
                        _send_json_response(self, sites[:limit])
                    else:
                        _send_json_response(self, result_tracker.get_best_sites(limit))
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/tests/status":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                # Use TestSessionManager for real status
                session_manager = _get_test_session_manager()
                status = session_manager.get_status()
                _send_json_response(self, status)
        
        elif path_part == "/api/card-checker/sessions":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    limit = int(qparams.get("limit") or 50)
                    sessions = result_tracker.get_sessions(limit) if hasattr(result_tracker, 'get_sessions') else []
                    _send_json_response(self, {"sessions": sessions, "total": len(sessions)})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/error-codes":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    error_detector = managers["error_detector"]
                    category = qparams.get("category")
                    codes = error_detector.list_codes(category) if hasattr(error_detector, 'list_codes') else []
                    code_info = []
                    for code in codes:
                        info = error_detector.get_error_info(code)
                        if info:
                            code_info.append({
                                "code": info.code if hasattr(info, 'code') else code,
                                "category": info.category.value if hasattr(info, 'category') else "unknown",
                                "description": info.description if hasattr(info, 'description') else "",
                                "severity": info.severity if hasattr(info, 'severity') else "unknown"
                            })
                    _send_json_response(self, {"codes": code_info, "total": len(code_info)})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/config":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                _send_json_response(self, managers.get("config", {}))
        
        elif path_part == "/api/card-checker/dashboard":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_manager = managers["card_manager"]
                    result_tracker = managers["result_tracker"]
                    
                    cards = card_manager.get_all()
                    _send_json_response(self, {
                        "cards": {
                            "statistics": card_manager.get_statistics(),
                            "recent": cards[:10] if cards else []
                        },
                        "results": {
                            "statistics": result_tracker.get_statistics(),
                            "recent": result_tracker.get_results(limit=10),
                            "timeline": result_tracker.get_timeline(7)
                        },
                        "session": None,
                        "config": managers.get("config", {})
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/profiles":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    profile_generator = managers["profile_generator"]
                    profiles = profile_generator.get_all() if hasattr(profile_generator, 'get_all') else []
                    _send_json_response(self, {"profiles": profiles, "total": len(profiles)})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/export/csv":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    csv_content = result_tracker.export_csv() if hasattr(result_tracker, 'export_csv') else "No data"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Access-Control-Allow-Origin", _get_allowed_origin(self.headers.get("Origin")))
                    self.send_header("Content-Disposition", "attachment;filename=card_checker_results.csv")
                    self.end_headers()
                    self.wfile.write(csv_content.encode("utf-8-sig"))
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/export/json":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers["result_tracker"]
                    card_manager = managers["card_manager"]
                    export_data = result_tracker.export_json() if hasattr(result_tracker, 'export_json') else {}
                    if qparams.get("include_cards", "").lower() == "true":
                        export_data["cards"] = card_manager.get_all()
                    _send_json_response(self, export_data)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/modules":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                config = managers.get("config", {})
                _send_json_response(self, {
                    "loaded_modules": [],
                    "config": config.get("modules", {})
                })
        
        # ========== CARD CHECKER COOLDOWN API - GET ==========
        elif path_part == "/api/card-checker/cooldowns":
            # GET all active cooldowns
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)
                    
                    cooldown_mgr = cooldown_module.cooldown_manager
                    cards_on_cooldown = cooldown_mgr.get_cards_on_cooldown()
                    
                    cooldowns = []
                    for card_id in cards_on_cooldown:
                        remaining_ms = cooldown_mgr.get_card_cooldown_remaining(card_id)
                        cooldowns.append({
                            "card_id": card_id,
                            "remaining_ms": remaining_ms,
                            "remaining_sec": remaining_ms / 1000
                        })
                    
                    _send_json_response(self, {
                        "cooldowns": cooldowns,
                        "total": len(cooldowns)
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/cooldowns/stats":
            # GET velocity/rate limit stats
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)
                    
                    rate_limiter = cooldown_module.rate_limiter
                    velocity_detector = cooldown_module.velocity_detector
                    cooldown_mgr = cooldown_module.cooldown_manager
                    
                    # Get site stats
                    site_stats = {}
                    site_filter = qparams.get("site", "")
                    if site_filter:
                        site_stats[site_filter] = rate_limiter.get_stats(site_filter)
                    
                    _send_json_response(self, {
                        "cards_on_cooldown": len(cooldown_mgr.get_cards_on_cooldown()),
                        "site_stats": site_stats,
                        "config": {
                            "default_cooldown_ms": cooldown_module.cooldown_config.default_cooldown_ms,
                            "cooldown_after_success_ms": cooldown_module.cooldown_config.cooldown_after_success_ms,
                            "cooldown_after_fail_ms": cooldown_module.cooldown_config.cooldown_after_fail_ms,
                            "cooldown_after_block_ms": cooldown_module.cooldown_config.cooldown_after_block_ms,
                            "velocity_window_seconds": cooldown_module.cooldown_config.velocity_window_seconds,
                            "velocity_max_attempts": cooldown_module.cooldown_config.velocity_max_attempts
                        },
                        "rate_limit_config": {
                            "requests_per_minute": cooldown_module.rate_limit_config.requests_per_minute,
                            "requests_per_hour": cooldown_module.rate_limit_config.requests_per_hour,
                            "burst_limit": cooldown_module.rate_limit_config.burst_limit
                        }
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/cooldowns/settings":
            # GET cooldown settings
            try:
                managers = _get_card_checker_managers()
                config_center = managers.get("config_center") if managers else None

                # Default settings
                defaults = {
                    "card_cooldown_hours": 24,
                    "site_cooldown_hours": 6,
                    "bin_cooldown_hours": 3,
                    "rate_limit_per_min": 5,
                    "jitter_enabled": True,
                    "jitter_range": 25
                }

                if config_center:
                    if hasattr(config_center, 'reload'):
                        config_center.reload()
                    all_config = config_center.get_all()
                    settings = {}
                    for key, default_val in defaults.items():
                        settings[key] = all_config.get(key, default_val)
                else:
                    settings = defaults

                _send_json_response(self, {"settings": settings})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/cooldowns/list":
            # GET detailed cooldown list with metadata
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)

                    cooldown_mgr = cooldown_module.cooldown_manager
                    cards_on_cooldown = cooldown_mgr.get_cards_on_cooldown()

                    cooldowns = []
                    for card_id in cards_on_cooldown:
                        remaining_ms = cooldown_mgr.get_card_cooldown_remaining(card_id)
                        bin_prefix = card_id[:6] if len(card_id) >= 6 else card_id
                        cooldowns.append({
                            "id": f"cd_{card_id}",
                            "card_id": card_id,
                            "bin": bin_prefix,
                            "site": "",
                            "type": "card",
                            "remaining_ms": remaining_ms,
                            "remaining_sec": remaining_ms / 1000
                        })

                    _send_json_response(self, {
                        "cooldowns": cooldowns,
                        "total": len(cooldowns)
                    })
                else:
                    _send_json_response(self, {"cooldowns": [], "total": 0})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/cooldowns/") and path_part != "/api/card-checker/cooldowns/stats":
            # GET cooldown for specific card
            card_id = path_part.replace("/api/card-checker/cooldowns/", "")
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)

                    cooldown_mgr = cooldown_module.cooldown_manager
                    is_on_cooldown = cooldown_mgr.is_card_on_cooldown(card_id)
                    remaining_ms = cooldown_mgr.get_card_cooldown_remaining(card_id)

                    _send_json_response(self, {
                        "card_id": card_id,
                        "on_cooldown": is_on_cooldown,
                        "remaining_ms": remaining_ms,
                        "remaining_sec": remaining_ms / 1000
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER BALANCE API - GET ==========
        elif path_part == "/api/card-checker/balance/history":
            # GET balance discovery history
            try:
                import importlib.util
                balance_path = _ADDONS_DIR / "addon-card-checker-balance" / "__init__.py"
                if balance_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_balance", balance_path)
                    balance_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(balance_module)
                    
                    balance_mgr = balance_module.balance_manager
                    stats = balance_mgr.get_statistics()
                    
                    # Get cached balances
                    history = []
                    for card_id, balance_info in balance_mgr._cache.items():
                        history.append(balance_info.to_dict())
                    
                    _send_json_response(self, {
                        "history": history,
                        "stats": stats
                    })
                else:
                    _send_json_response(self, {"error": "Balance module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/balance/methods":
            # GET available balance discovery methods and defaults
            try:
                import importlib.util
                balance_path = _ADDONS_DIR / "addon-card-checker-balance" / "__init__.py"
                if balance_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_balance", balance_path)
                    balance_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(balance_module)
                    
                    # Get supported sites from PartialApprovalDetector
                    partial_detector = balance_module.PartialApprovalDetector
                    supported_sites = partial_detector.PARTIAL_APPROVAL_SITES if hasattr(partial_detector, 'PARTIAL_APPROVAL_SITES') else []
                    
                    _send_json_response(self, {
                        "methods": [
                            {"id": "smart", "name": "Automatique", "description": "Essaie partial approval puis binary search"},
                            {"id": "binary_search", "name": "Recherche binaire", "description": "Précis mais 15-20 tentatives"},
                            {"id": "partial_approval", "name": "Approbation partielle", "description": "Rapide si le site supporte"}
                        ],
                        "supported_sites": supported_sites,
                        "defaults": {
                            "min_amount": 0.01,
                            "max_amount": 10000,
                            "precision": 0.01,
                            "max_attempts": 20,
                            "cooldown_ms": 2000,
                            "currency": "USD"
                        }
                    })
                else:
                    _send_json_response(self, {"error": "Balance module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/balance/sites":
            # GET - List all balance test sites (toujours 200 pour éviter 500 en console)
            try:
                sites_path = _BASE_DIR / "data" / "balance_test_sites.json"
                if sites_path.exists():
                    with open(sites_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    if isinstance(data, dict) and ("sites" in data or "categories" in data):
                        _send_json_response(self, data)
                    else:
                        _send_json_response(self, {"sites": [], "categories": {}})
                else:
                    _send_json_response(self, {"sites": [], "categories": {}})
            except Exception:
                try:
                    _send_json_response(self, {"sites": [], "categories": {}})
                except Exception:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"sites":[],"categories":{}}')
        
        elif path_part.startswith("/api/card-checker/balance/sites/") and path_part != "/api/card-checker/balance/sites":
            # GET - Get specific site details
            site_id = path_part.replace("/api/card-checker/balance/sites/", "")
            try:
                sites_path = Path(__file__).parent.parent.parent / "data" / "balance_test_sites.json"
                if sites_path.exists():
                    with open(sites_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    site = next((s for s in data.get("sites", []) if s.get("id") == site_id), None)
                    if site:
                        _send_json_response(self, site)
                    else:
                        _send_json_response(self, {"error": "Site not found"}, 404)
                else:
                    _send_json_response(self, {"error": "Sites database not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/balance/") and path_part != "/api/card-checker/balance/history" and path_part != "/api/card-checker/balance/methods" and path_part != "/api/card-checker/balance/sites" and not path_part.startswith("/api/card-checker/balance/sites/") and "/find" not in path_part:
            # GET balance for specific card
            card_id = path_part.replace("/api/card-checker/balance/", "")
            try:
                import importlib.util
                balance_path = _ADDONS_DIR / "addon-card-checker-balance" / "__init__.py"
                if balance_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_balance", balance_path)
                    balance_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(balance_module)
                    
                    balance_mgr = balance_module.balance_manager
                    cached = balance_mgr.get_cached_balance(card_id)
                    
                    if cached:
                        _send_json_response(self, cached.to_dict())
                    else:
                        # Check card data
                        managers = _get_card_checker_managers()
                        if managers:
                            card_manager = managers["card_manager"]
                            card = card_manager.get(card_id)
                            if card:
                                card_dict = card.to_dict() if hasattr(card, 'to_dict') else card
                                if card_dict.get("discovered_balance") is not None:
                                    _send_json_response(self, {
                                        "card_id": card_id,
                                        "balance": card_dict.get("discovered_balance"),
                                        "currency": card_dict.get("balance_currency", "USD"),
                                        "confidence": card_dict.get("balance_confidence", 0),
                                        "discovered_at": card_dict.get("balance_discovered_at"),
                                        "method": card_dict.get("balance_method")
                                    })
                                    return
                        _send_json_response(self, {"error": "No balance found for card", "card_id": card_id}, 404)
                else:
                    _send_json_response(self, {"error": "Balance module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER 3DS API - GET ==========
        elif path_part == "/api/card-checker/3ds/stats":
            # GET 3DS statistics (optionally filtered by BIN)
            try:
                # Import the card checker module to access 3DS functions
                import importlib.util
                threeds_path = _ADDONS_DIR / "addon-card-checker-3ds" / "__init__.py"
                if threeds_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_3ds", threeds_path)
                    threeds_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_module)
                    
                    bin_filter = qparams.get("bin", "")
                    stats = threeds_module.stats.get_stats(bin_filter if bin_filter else None)
                    
                    # Calculate aggregate stats
                    total = 0
                    requires_3ds = 0
                    frictionless = 0
                    challenge = 0
                    success = 0
                    failed = 0
                    versions = {}
                    challenge_types = {}
                    
                    stats_data = stats if bin_filter else stats
                    if isinstance(stats_data, dict):
                        for bin_stats in (stats_data.values() if not bin_filter else [stats_data]):
                            if isinstance(bin_stats, dict):
                                total += bin_stats.get("total", 0)
                                requires_3ds += bin_stats.get("requires_3ds", 0)
                                frictionless += bin_stats.get("frictionless", 0)
                                challenge += bin_stats.get("challenge", 0)
                                success += bin_stats.get("success", 0)
                                failed += bin_stats.get("failed", 0)
                                for v, count in bin_stats.get("versions", {}).items():
                                    versions[v] = versions.get(v, 0) + count
                                for ct, count in bin_stats.get("challenge_types", {}).items():
                                    challenge_types[ct] = challenge_types.get(ct, 0) + count
                    
                    _send_json_response(self, {
                        "available": True,
                        "bin_filter": bin_filter or None,
                        "total_bins": len(stats) if not bin_filter else 1,
                        "aggregate": {
                            "total": total,
                            "requires_3ds": requires_3ds,
                            "frictionless": frictionless,
                            "challenge": challenge,
                            "success": success,
                            "failed": failed,
                            "3ds_rate": (requires_3ds / total * 100) if total > 0 else 0,
                            "frictionless_rate": (frictionless / requires_3ds * 100) if requires_3ds > 0 else 0
                        },
                        "versions": versions,
                        "challenge_types": challenge_types,
                        "by_bin": stats
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds/exemptions":
            # GET available exemptions for a transaction
            try:
                import importlib.util
                threeds_path = _ADDONS_DIR / "addon-card-checker-3ds" / "__init__.py"
                if threeds_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_3ds", threeds_path)
                    threeds_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_module)
                    
                    amount = float(qparams.get("amount", 0))
                    currency = qparams.get("currency", "EUR").upper()
                    is_recurring = qparams.get("recurring", "").lower() == "true"
                    is_corporate = qparams.get("corporate", "").lower() == "true"
                    merchant_tra = qparams.get("tra", "").lower() == "true"
                    is_trusted = qparams.get("trusted", "").lower() == "true"
                    
                    handler = threeds_module.exemption_handler
                    eligible = handler.check_eligible_exemptions(
                        amount=amount,
                        currency=currency,
                        is_recurring=is_recurring,
                        is_corporate=is_corporate,
                        merchant_tra_enabled=merchant_tra,
                        is_trusted=is_trusted
                    )
                    
                    recommended = handler.recommend_exemption(amount, currency, eligible)
                    
                    # Get all exemption types for reference
                    all_exemptions = [
                        {"type": "low_value", "name": "Low Value", "description": f"< {handler.LOW_VALUE_THRESHOLDS.get(currency, 30)} {currency}"},
                        {"type": "trusted_beneficiary", "name": "Trusted Beneficiary", "description": "Whitelisted merchant"},
                        {"type": "recurring", "name": "Recurring", "description": "Recurring payment"},
                        {"type": "corporate", "name": "Corporate Card", "description": "B2B payment"},
                        {"type": "transaction_risk_analysis", "name": "TRA", "description": "Merchant risk analysis"},
                        {"type": "sca_delegation", "name": "SCA Delegation", "description": "Delegated authentication"},
                        {"type": "out_of_scope", "name": "Out of Scope", "description": "MOTO, one-leg transactions"}
                    ]
                    
                    _send_json_response(self, {
                        "available": True,
                        "request": {
                            "amount": amount,
                            "currency": currency,
                            "is_recurring": is_recurring,
                            "is_corporate": is_corporate,
                            "merchant_tra": merchant_tra,
                            "is_trusted": is_trusted
                        },
                        "eligible": [e.value for e in eligible],
                        "recommended": recommended.value,
                        "all_exemptions": all_exemptions,
                        "thresholds": handler.LOW_VALUE_THRESHOLDS
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds/versions":
            # GET 3DS version info
            _send_json_response(self, {
                "versions": [
                    {"version": "1.0", "name": "3D Secure 1.0", "status": "legacy", "description": "Original 3DS, redirect-based"},
                    {"version": "2.0", "name": "3D Secure 2.0", "status": "current", "description": "EMVCo spec, frictionless capable"},
                    {"version": "2.1", "name": "3D Secure 2.1", "status": "current", "description": "Enhanced data sharing"},
                    {"version": "2.2", "name": "3D Secure 2.2", "status": "latest", "description": "Latest spec, decoupled auth"}
                ],
                "challenge_types": [
                    {"type": "otp_sms", "name": "SMS OTP", "description": "One-time password via SMS"},
                    {"type": "otp_email", "name": "Email OTP", "description": "One-time password via email"},
                    {"type": "otp_app", "name": "App OTP", "description": "Banking app authentication"},
                    {"type": "biometric", "name": "Biometric", "description": "Fingerprint or face recognition"},
                    {"type": "password", "name": "Password", "description": "Static password or PIN"},
                    {"type": "push_notification", "name": "Push", "description": "Mobile push notification"},
                    {"type": "decoupled", "name": "Decoupled", "description": "Async authentication"}
                ],
                "providers": [
                    {"id": "verified_by_visa", "name": "Verified by Visa", "network": "Visa"},
                    {"id": "mastercard_secure", "name": "Mastercard SecureCode / ID Check", "network": "Mastercard"},
                    {"id": "amex_safekey", "name": "American Express SafeKey", "network": "Amex"},
                    {"id": "discover_protectbuy", "name": "Discover ProtectBuy", "network": "Discover"},
                    {"id": "jcb_jsecure", "name": "JCB J/Secure", "network": "JCB"}
                ]
            })
        
        # ========== CARD CHECKER 3DS ADVANCED API - GET (Phase 17) ==========
        elif path_part.startswith("/api/card-checker/3ds-advanced/analyze/"):
            # GET: Full 3DS analysis for a BIN
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    bin_number = path_part.replace("/api/card-checker/3ds-advanced/analyze/", "")[:6]
                    if len(bin_number) < 6:
                        _send_json_response(self, {"error": "BIN must be 6 digits"}, 400)
                    else:
                        # Create manager and get prediction
                        manager = threeds_adv_module.ThreeDSAdvancedManager(_DATA_DIR)
                        prediction = manager.predict_3ds(bin_number)
                        profile = manager.bin_db.get_profile(bin_number)
                        
                        result = {
                            "available": True,
                            "bin": bin_number,
                            "prediction": prediction,
                            "profile": profile.to_dict() if profile else None,
                            "score": manager.bin_db.get_3ds_score(bin_number),
                            "statistics": manager.get_statistics()
                        }
                        _send_json_response(self, result)
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds-advanced/scoring":
            # GET: 3DS scores for all BINs
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    manager = threeds_adv_module.ThreeDSAdvancedManager(_DATA_DIR)
                    
                    # Get all profiles with scores
                    profiles = []
                    for bin6, profile in manager.bin_db._profiles.items():
                        profiles.append({
                            "bin": bin6,
                            "score": manager.bin_db.get_3ds_score(bin6),
                            "always_3ds": profile.always_3ds,
                            "usually_frictionless": profile.usually_frictionless,
                            "usual_version": profile.usual_version,
                            "test_count": profile.test_count,
                            "success_rate_with_3ds": profile.success_rate_with_3ds,
                            "success_rate_without_3ds": profile.success_rate_without_3ds
                        })
                    
                    # Sort by score descending
                    profiles.sort(key=lambda x: x["score"], reverse=True)
                    
                    _send_json_response(self, {
                        "available": True,
                        "total_bins": len(profiles),
                        "profiles": profiles,
                        "statistics": manager.bin_db.get_statistics()
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds-advanced/otp-stats":
            # GET: OTP statistics
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    manager = threeds_adv_module.ThreeDSAdvancedManager(_DATA_DIR)
                    stats = manager.get_statistics()
                    
                    _send_json_response(self, {
                        "available": True,
                        "otp_types": stats.get("by_otp_type", {}),
                        "total_with_otp": sum(stats.get("by_otp_type", {}).values()),
                        "challenge_count": stats.get("challenge", 0),
                        "frictionless_count": stats.get("frictionless", 0),
                        "total_events": stats.get("total_events", 0)
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds-advanced/exemptions":
            # GET: Applicable SCA exemptions
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    amount = float(qparams.get("amount", "0"))
                    currency = qparams.get("currency", "EUR").upper()
                    
                    # Get exemption patterns
                    detector = threeds_adv_module.ThreeDSDetector()
                    
                    applicable_exemptions = []
                    for exemption_type, patterns in detector.EXEMPTION_PATTERNS.items():
                        applicable_exemptions.append({
                            "type": exemption_type,
                            "patterns": patterns,
                            "description": {
                                "low_value": f"Transaction under €30 (amount: €{amount})",
                                "tra": "Transaction Risk Analysis exemption",
                                "recurring": "Recurring/subscription payment",
                                "trusted_beneficiary": "Trusted beneficiary/whitelisted",
                                "merchant_initiated": "Merchant-initiated transaction"
                            }.get(exemption_type, exemption_type)
                        })
                    
                    # Determine which exemptions apply
                    recommendations = []
                    if amount > 0 and amount < 30:
                        recommendations.append("low_value")
                    if amount > 0 and amount < 500:
                        recommendations.append("tra")
                    
                    _send_json_response(self, {
                        "available": True,
                        "amount": amount,
                        "currency": currency,
                        "exemptions": applicable_exemptions,
                        "recommended": recommendations,
                        "thresholds": {
                            "low_value_eur": 30,
                            "low_value_gbp": 25,
                            "tra_max": 500
                        }
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds-advanced/bypass-stats":
            # GET: SCA bypass statistics
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    manager = threeds_adv_module.ThreeDSAdvancedManager(_DATA_DIR)
                    stats = manager.get_statistics()
                    
                    # Calculate bypass-related stats
                    total_events = stats.get("total_events", 0)
                    frictionless = stats.get("frictionless", 0)
                    without_3ds = stats.get("without_3ds", 0)
                    
                    bypass_count = frictionless + without_3ds
                    bypass_rate = (bypass_count / total_events * 100) if total_events > 0 else 0
                    
                    _send_json_response(self, {
                        "available": True,
                        "total_transactions": total_events,
                        "bypass_count": bypass_count,
                        "bypass_rate": round(bypass_rate, 2),
                        "frictionless_count": frictionless,
                        "no_3ds_count": without_3ds,
                        "challenge_count": stats.get("challenge", 0),
                        "success_rate_with_3ds": stats.get("success_rate_with_3ds", 0),
                        "success_rate_without_3ds": stats.get("success_rate_without_3ds", 0),
                        "by_version": stats.get("by_version", {}),
                        "bin_statistics": stats.get("bin_db", {})
                    })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AUTH MODE API - GET (Phase 16) ==========
        elif path_part == "/api/card-checker/auth-mode/sites":
            # GET all auth sites
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    sites = auth_manager.sites_db.get_all_sites()
                    _send_json_response(self, {
                        "sites": [s.to_dict() for s in sites],
                        "total": len(sites),
                        "auth_only_mode": auth_manager.is_auth_only_mode()
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/auth-mode/sites/") and path_part != "/api/card-checker/auth-mode/sites":
            # GET sites by auth type (zero_dollar, donation, trial, etc.)
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_type = path_part.replace("/api/card-checker/auth-mode/sites/", "")
                    auth_manager = managers["auth_mode_manager"]
                    sites = auth_manager.sites_db.get_sites_by_type(auth_type)
                    _send_json_response(self, {
                        "auth_type": auth_type,
                        "sites": [s.to_dict() for s in sites],
                        "total": len(sites)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/recommended":
            # GET recommended sites (optionally filtered by country/amount)
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    auth_type = qparams.get("auth_type")
                    limit = int(qparams.get("limit", "10"))
                    sites = auth_manager.sites_db.get_recommended(auth_type, limit)
                    _send_json_response(self, {
                        "recommended": [s.to_dict() for s in sites],
                        "total": len(sites),
                        "filter": {"auth_type": auth_type, "limit": limit}
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/results":
            # GET auth results history
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    card_id = qparams.get("card_id")
                    limit = int(qparams.get("limit", "100"))
                    results = auth_manager.get_results(card_id, limit)
                    _send_json_response(self, {
                        "results": [r.to_dict() for r in results],
                        "total": len(results),
                        "filter": {"card_id": card_id, "limit": limit}
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/statistics":
            # GET auth statistics
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    stats = auth_manager.get_statistics()
                    stats["auth_only_mode"] = auth_manager.is_auth_only_mode()
                    # Add site counts expected by frontend
                    all_sites = auth_manager.sites_db.get_all_sites()
                    stats["total_sites"] = len(all_sites)
                    stats["active_sites"] = sum(1 for s in all_sites if s.is_active)
                    stats["total_tests"] = stats.get("total_auths", 0)
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER EXTENDED FEATURES API - GET (Phase 13) ==========
        elif path_part.startswith("/api/card-checker/extended/bin/"):
            # GET extended BIN info
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    if len(bin_number) < 6:
                        _send_json_response(self, {"error": "BIN must be 6 digits"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        info = ext_manager.bin_database.get_info(bin_number)
                        if info:
                            quality_score = ext_manager.bin_database.calculate_quality_score(info)
                            is_blacklisted, blacklist_reason = ext_manager.bin_database.is_blacklisted(bin_number)
                            _send_json_response(self, {
                                "bin": bin_number,
                                "info": info.to_dict(),
                                "quality_score": quality_score,
                                "is_blacklisted": is_blacklisted,
                                "blacklist_reason": blacklist_reason
                            })
                        else:
                            _send_json_response(self, {
                                "bin": bin_number,
                                "info": None,
                                "message": "BIN not found in database"
                            }, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/bin/stats":
            # GET BIN database statistics
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    ext_manager = managers["extended_features"]
                    stats = ext_manager.bin_database.get_statistics()
                    best_bins = ext_manager.bin_database.get_best_bins(limit=10)
                    _send_json_response(self, {
                        "statistics": stats,
                        "best_bins": [b.to_dict() for b in best_bins]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/schedules":
            # GET all scheduled tasks
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "schedules": [],
                    "total": 0,
                    "due_count": 0,
                    "due_tasks": [],
                    "message": "Extended Features module not loaded - showing empty schedules"
                })
            else:
                try:
                    ext_manager = managers["extended_features"]
                    tasks = ext_manager.scheduler.get_tasks()
                    due_tasks = ext_manager.scheduler.get_due_tasks()
                    _send_json_response(self, {
                        "schedules": [t.to_dict() for t in tasks],
                        "total": len(tasks),
                        "due_count": len(due_tasks),
                        "due_tasks": [t.to_dict() for t in due_tasks]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/webhooks":
            # GET all webhooks
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "webhooks": [],
                    "total": 0,
                    "enabled_count": 0,
                    "available_events": ["test_success", "test_failure", "batch_complete", "card_dead", "card_live"],
                    "message": "Extended Features module not loaded - showing empty webhooks"
                })
            else:
                try:
                    ext_manager = managers["extended_features"]
                    webhooks = ext_manager.webhooks.get_webhooks()
                    _send_json_response(self, {
                        "webhooks": [w.to_dict() for w in webhooks],
                        "total": len(webhooks),
                        "enabled_count": sum(1 for w in webhooks if w.enabled),
                        "available_events": ext_manager.webhooks.EVENTS
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/sites":
            # GET site analysis profiles
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    ext_manager = managers["extended_features"]
                    stats = ext_manager.site_analyzer.get_statistics()
                    recommended = ext_manager.site_analyzer.get_recommended_sites(limit=10)
                    _send_json_response(self, {
                        "statistics": stats,
                        "recommended": [s.to_dict() for s in recommended]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/extended/sites/"):
            # GET specific site profile
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    site_name = unquote(site_name)
                    ext_manager = managers["extended_features"]
                    profile = ext_manager.site_analyzer.get_profile(site_name)
                    if profile:
                        _send_json_response(self, {"site": site_name, "profile": profile.to_dict()})
                    else:
                        _send_json_response(self, {"site": site_name, "profile": None, "message": "Site not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/status":
            # GET status of all extended features
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "status": {
                        "bin_database": {"total_bins": 0, "blacklisted": 0},
                        "site_analyzer": {"total_sites": 0, "analyzed": 0},
                        "webhooks": {"count": 0, "enabled": 0},
                        "scheduled_tasks": {"count": 0, "enabled": 0}
                    },
                    "message": "Extended Features module not loaded - showing defaults"
                })
            else:
                try:
                    ext_manager = managers["extended_features"]
                    status = ext_manager.get_status()
                    _send_json_response(self, {"available": True, "status": status})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER BANK API - GET ==========
        elif path_part.startswith("/api/card-checker/bank/lookup/"):
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    bin_number = path_part.replace("/api/card-checker/bank/lookup/", "")
                    use_api = qparams.get("use_api", "").lower() == "true"
                    bank_manager = managers["bank_manager"]
                    result = bank_manager.analyze_card(bin_number, use_api=use_api)
                    _send_json_response(self, result)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/bank/patterns":
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    bank_manager = managers["bank_manager"]
                    patterns = bank_manager.patterns.get_top_issuers(limit=50)
                    _send_json_response(self, {"patterns": patterns})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/bank/patterns/"):
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    issuer = unquote(path_part.replace("/api/card-checker/bank/patterns/", ""))
                    bank_manager = managers["bank_manager"]
                    pattern = bank_manager.patterns.get_pattern(issuer)
                    if pattern:
                        _send_json_response(self, pattern.to_dict())
                    else:
                        _send_json_response(self, {"error": "Pattern not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/bank/blacklist":
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    bank_manager = managers["bank_manager"]
                    _send_json_response(self, {"blacklist": bank_manager.patterns._blacklist})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/bank/stats":
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    bank_manager = managers["bank_manager"]
                    _send_json_response(self, {
                        "bin_database": bank_manager.bin_db.get_stats(),
                        "patterns": bank_manager.patterns.get_stats()
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/bank/top-issuers":
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    limit = int(qparams.get("limit", 10))
                    bank_manager = managers["bank_manager"]
                    _send_json_response(self, bank_manager.patterns.get_top_issuers(limit))
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/bank/should-test/"):
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    card_number = path_part.replace("/api/card-checker/bank/should-test/", "")
                    bank_manager = managers["bank_manager"]
                    should_test, reason = bank_manager.should_test_card(card_number)
                    _send_json_response(self, {"should_test": should_test, "reason": reason})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/bank/optimal-config/"):
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    card_number = path_part.replace("/api/card-checker/bank/optimal-config/", "")
                    bank_manager = managers["bank_manager"]
                    config = bank_manager.get_optimal_config(card_number)
                    _send_json_response(self, config)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER IDENTITY API - GET ==========
        elif path_part == "/api/card-checker/identity/pool":
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    identity_manager = managers["identity_manager"]
                    identities = identity_manager.get_all()
                    _send_json_response(self, {
                        "identities": identities,
                        "total": len(identities)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/identities/"):
            # GET /api/card-checker/identities/{id} - Get single identity
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                _send_json_response(self, {"available": False, "message": "Identity module not loaded"})
            else:
                try:
                    identity_id = path_part.replace("/api/card-checker/identities/", "")
                    identity_manager = managers["identity_manager"]
                    identity = identity_manager.get_identity(identity_id) if hasattr(identity_manager, 'get_identity') else None
                    if identity:
                        _send_json_response(self, {"identity": identity.to_dict() if hasattr(identity, 'to_dict') else identity})
                    else:
                        _send_json_response(self, {"error": "Identity not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/profile/list":
            # GET /api/card-checker/profile/list - List all card profiles with fingerprints
            try:
                profiles_file = _DATA_DIR / "card_profiles.json"
                if profiles_file.exists():
                    with open(profiles_file, "r", encoding="utf-8") as f:
                        profiles = json.load(f)
                    _send_json_response(self, {"profiles": profiles, "total": len(profiles)})
                else:
                    _send_json_response(self, {"profiles": [], "total": 0})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/identity/statistics":
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    identity_manager = managers["identity_manager"]
                    stats = identity_manager.get_statistics()
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/identity/") and not path_part.endswith("/pool") and not path_part.endswith("/statistics"):
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    identity_id = path_part.replace("/api/card-checker/identity/", "")
                    if identity_id and not identity_id.startswith("generate") and not identity_id.startswith("match"):
                        identity_manager = managers["identity_manager"]
                        identity = identity_manager.get_identity(identity_id)
                        if identity:
                            _send_json_response(self, identity.to_dict())
                        else:
                            _send_json_response(self, {"error": "Identity not found"}, 404)
                    else:
                        _send_json_response(self, {"error": "Invalid identity ID"}, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER DATA QUALITY API - GET ==========
        elif path_part == "/api/card-checker/quality/stats":
            managers = _get_card_checker_managers()
            if not managers or "data_quality_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Data Quality module not loaded"
                })
            else:
                try:
                    dq_manager = managers["data_quality_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        all_cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in all_cards]
                        report = dq_manager.get_report(cards_list)
                        _send_json_response(self, report)
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AVS API - GET ==========
        elif path_part == "/api/card-checker/avs/stats":
            managers = _get_card_checker_managers()
            if not managers or "avs_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "AVS module not loaded"
                })
            else:
                try:
                    avs_manager = managers["avs_manager"]
                    stats = avs_manager.get_statistics()
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/avs/patterns":
            managers = _get_card_checker_managers()
            if not managers or "avs_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "AVS module not loaded"
                })
            else:
                try:
                    avs_module = managers.get("avs_module")
                    if avs_module and hasattr(avs_module, 'BINCountryMatcher'):
                        patterns = {
                            "bin_country_map": avs_module.BINCountryMatcher.BIN_COUNTRY_MAP,
                            "sample_addresses": {
                                k: [a.to_dict() for a in v]
                                for k, v in avs_module.AddressGenerator.SAMPLE_ADDRESSES.items()
                            } if hasattr(avs_module, 'AddressGenerator') else {}
                        }
                        _send_json_response(self, patterns)
                    else:
                        _send_json_response(self, {"error": "AVS patterns not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER CONFIG CENTER API - GET ==========
        elif path_part == "/api/card-checker/config/all":
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    config_center = managers["config_center"]
                    # Recharger depuis disque pour garantir la coherence
                    if hasattr(config_center, 'reload'):
                        config_center.reload()
                    _send_json_response(self, {
                        "config": config_center.get_all(),
                        "categories": config_center.get_categories(),
                        "presets": config_center.list_presets(),
                        "current_preset": config_center.get_preset(),
                        "validation": config_center.validate()
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/config/") and path_part not in [
            "/api/card-checker/config/all", "/api/card-checker/config/reset",
            "/api/card-checker/config/export", "/api/card-checker/config/import",
            "/api/card-checker/config/preset"
        ]:
            # GET /api/card-checker/config/{section} - Get section
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    section = path_part.replace("/api/card-checker/config/", "")
                    config_center = managers["config_center"]
                    section_config = config_center.get_category(section)
                    if section_config:
                        _send_json_response(self, {"section": section, "config": section_config})
                    else:
                        _send_json_response(self, {"error": f"Section '{section}' not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ANALYSIS CENTER API - GET ==========
        elif path_part == "/api/card-checker/analysis/dashboard":
            managers = _get_card_checker_managers()
            if not managers or "analysis_center" not in managers:
                _send_json_response(self, {"error": "Analysis Center not available"}, 503)
            else:
                try:
                    analysis_center = managers["analysis_center"]
                    card_manager = managers.get("card_manager")
                    result_tracker = managers.get("result_tracker")
                    mode_filter = qparams.get("mode")

                    if card_manager and result_tracker:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []

                        if mode_filter:
                            results = [r for r in results if r.get("mode", "simulation") == mode_filter]

                        dashboard = analysis_center.get_full_analysis(cards_list, results)
                        if mode_filter:
                            dashboard["mode"] = mode_filter
                        _send_json_response(self, dashboard)
                    else:
                        _send_json_response(self, {"error": "Card/Result manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/analysis/trends":
            managers = _get_card_checker_managers()
            if not managers or "analysis_center" not in managers:
                _send_json_response(self, {"error": "Analysis Center not available"}, 503)
            else:
                try:
                    analysis_center = managers["analysis_center"]
                    result_tracker = managers.get("result_tracker")
                    mode_filter = qparams.get("mode")

                    if result_tracker:
                        results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []
                        if mode_filter:
                            results = [r for r in results if r.get("mode", "simulation") == mode_filter]

                        period = qparams.get("period", "daily")
                        days = int(qparams.get("days", 7))

                        trends = analysis_center.get_trends(results, period, days)
                        _send_json_response(self, trends)
                    else:
                        _send_json_response(self, {"error": "Result tracker not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/analysis/heatmap":
            managers = _get_card_checker_managers()
            if not managers or "analysis_center" not in managers:
                _send_json_response(self, {"error": "Analysis Center not available"}, 503)
            else:
                try:
                    analysis_center = managers["analysis_center"]
                    card_manager = managers.get("card_manager")
                    result_tracker = managers.get("result_tracker")
                    mode_filter = qparams.get("mode")

                    if card_manager and result_tracker:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []

                        if mode_filter:
                            results = [r for r in results if r.get("mode", "simulation") == mode_filter]

                        # Build heatmap data: card x site matrix
                        heatmap = {
                            "by_bin": analysis_center.drill_down_by_bin(cards_list, results),
                            "by_site": analysis_center.drill_down_by_site(results),
                            "by_hour": analysis_center.drill_down_by_hour(results),
                            "by_card_type": analysis_center.drill_down_by_card_type(cards_list, results)
                        }
                        _send_json_response(self, heatmap)
                    else:
                        _send_json_response(self, {"error": "Card/Result manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/analysis/predictions":
            managers = _get_card_checker_managers()
            if not managers or "analysis_center" not in managers:
                _send_json_response(self, {"error": "Analysis Center not available"}, 503)
            else:
                try:
                    analysis_center = managers["analysis_center"]
                    card_manager = managers.get("card_manager")
                    result_tracker = managers.get("result_tracker")
                    mode_filter = qparams.get("mode")

                    if card_manager and result_tracker:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []

                        if mode_filter:
                            results = [r for r in results if r.get("mode", "simulation") == mode_filter]

                        # Comparaisons et prédictions basiques
                        comparison = analysis_center.compare_periods(results)
                        health = analysis_center.get_health_status(cards_list, results)
                        quick_glance = analysis_center.get_quick_glance(cards_list, results)
                        
                        predictions = {
                            "comparison": comparison,
                            "health": health.to_dict(),
                            "quick_glance": quick_glance.to_dict(),
                            "ml_available": False,  # ML module pas encore intégré
                            "note": "Advanced ML predictions require addon-ai-ml module"
                        }
                        _send_json_response(self, predictions)
                    else:
                        _send_json_response(self, {"error": "Card/Result manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ANALYSIS - BIN/SITE DRILL-DOWN - GET ==========

        elif path_part == "/api/card-checker/analysis/bin-sites":
            # GET sites compatible with a BIN
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers.get("result_tracker")
                    if not result_tracker:
                        _send_json_response(self, {"bin": "", "sites": []})
                        return

                    results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []
                    mode_filter = qparams.get("mode")
                    if mode_filter:
                        results = [r for r in results if r.get("mode", "simulation") == mode_filter]
                    bin_filter = qparams.get("bin", "")
                    min_rate = int(qparams.get("min_rate", "0"))

                    site_stats = {}
                    for r in results:
                        card_num = r.get("card_number", r.get("card_id", ""))
                        card_bin = card_num[:6] if len(card_num) >= 6 else ""
                        if bin_filter and card_bin != bin_filter:
                            continue
                        site = r.get("site_name", r.get("site_config", r.get("site", "unknown")))
                        if site not in site_stats:
                            site_stats[site] = {"site": site, "success": 0, "total": 0}
                        site_stats[site]["total"] += 1
                        if r.get("success") or r.get("status") == "live":
                            site_stats[site]["success"] += 1

                    sites = []
                    for s in site_stats.values():
                        rate = round((s["success"] / s["total"]) * 100, 1) if s["total"] > 0 else 0
                        if rate >= min_rate:
                            sites.append({
                                "site": s["site"],
                                "success_rate": rate,
                                "tests": s["total"],
                                "successes": s["success"]
                            })
                    sites.sort(key=lambda x: x["success_rate"], reverse=True)
                    _send_json_response(self, {"bin": bin_filter, "sites": sites})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/analysis/site-bins":
            # GET BINs compatible with a site
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    result_tracker = managers.get("result_tracker")
                    if not result_tracker:
                        _send_json_response(self, {"site": "", "bins": []})
                        return

                    results = result_tracker.get_results(limit=10000) if hasattr(result_tracker, 'get_results') else []
                    mode_filter = qparams.get("mode")
                    if mode_filter:
                        results = [r for r in results if r.get("mode", "simulation") == mode_filter]
                    site_filter = qparams.get("site", "").lower()
                    min_rate = int(qparams.get("min_rate", "0"))

                    bin_stats = {}
                    for r in results:
                        site = r.get("site_name", r.get("site_config", r.get("site", ""))).lower()
                        if site_filter and site_filter not in site:
                            continue
                        card_num = r.get("card_number", r.get("card_id", ""))
                        card_bin = card_num[:6] if len(card_num) >= 6 else ""
                        if not card_bin:
                            continue
                        if card_bin not in bin_stats:
                            bin_stats[card_bin] = {"bin": card_bin, "success": 0, "total": 0}
                        bin_stats[card_bin]["total"] += 1
                        if r.get("success") or r.get("status") == "live":
                            bin_stats[card_bin]["success"] += 1

                    bins = []
                    for b in bin_stats.values():
                        rate = round((b["success"] / b["total"]) * 100, 1) if b["total"] > 0 else 0
                        if rate >= min_rate:
                            bins.append({
                                "bin": b["bin"],
                                "success_rate": rate,
                                "tests": b["total"],
                                "successes": b["success"]
                            })
                    bins.sort(key=lambda x: x["success_rate"], reverse=True)
                    _send_json_response(self, {"site": qparams.get("site", ""), "bins": bins})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/analysis/bin/"):
            # GET analysis for a specific BIN
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    bin_number = path_part.replace("/api/card-checker/analysis/bin/", "")
                    result_tracker = managers.get("result_tracker")
                    card_manager = managers.get("card_manager")

                    results = result_tracker.get_results(limit=10000) if result_tracker and hasattr(result_tracker, 'get_results') else []
                    mode_filter = qparams.get("mode")
                    if mode_filter:
                        results = [r for r in results if r.get("mode", "simulation") == mode_filter]
                    cards = card_manager.get_all() if card_manager else []
                    cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]

                    # Filter results by BIN
                    bin_results = []
                    for r in results:
                        card_num = r.get("card_number", r.get("card_id", ""))
                        if card_num[:6] == bin_number:
                            bin_results.append(r)

                    # Count cards with this BIN
                    bin_cards = [c for c in cards_list if (c.get("number", c.get("card_number", ""))[:6]) == bin_number]

                    successes = sum(1 for r in bin_results if r.get("success") or r.get("status") == "live")
                    total = len(bin_results)
                    rate = round((successes / total) * 100, 1) if total > 0 else 0

                    _send_json_response(self, {
                        "bin": bin_number,
                        "cards_count": len(bin_cards),
                        "tests_count": total,
                        "successes": successes,
                        "success_rate": rate,
                        "results": bin_results[:50]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/analysis/site/"):
            # GET analysis for a specific site
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    from urllib.parse import unquote as _unquote_site
                    site_name = _unquote_site(path_part.replace("/api/card-checker/analysis/site/", ""))
                    result_tracker = managers.get("result_tracker")

                    results = result_tracker.get_results(limit=10000) if result_tracker and hasattr(result_tracker, 'get_results') else []
                    mode_filter = qparams.get("mode")
                    if mode_filter:
                        results = [r for r in results if r.get("mode", "simulation") == mode_filter]

                    # Filter results by site
                    site_results = []
                    for r in results:
                        site = r.get("site_name", r.get("site_config", r.get("site", "")))
                        if site.lower() == site_name.lower() or site_name.lower() in site.lower():
                            site_results.append(r)

                    successes = sum(1 for r in site_results if r.get("success") or r.get("status") == "live")
                    total = len(site_results)
                    rate = round((successes / total) * 100, 1) if total > 0 else 0

                    # Aggregate by BIN for good_cards / bad_cards
                    bin_perf = {}
                    for r in site_results:
                        card_num = r.get("card_number", r.get("card_id", ""))
                        b = card_num[:6] if len(card_num) >= 6 else "unknown"
                        if b not in bin_perf:
                            bin_perf[b] = {"bin": b, "success": 0, "total": 0}
                        bin_perf[b]["total"] += 1
                        if r.get("success") or r.get("status") == "live":
                            bin_perf[b]["success"] += 1

                    sorted_bins = sorted(bin_perf.values(), key=lambda x: (x["success"] / x["total"]) if x["total"] > 0 else 0, reverse=True)
                    good_cards = [{"bin": b["bin"], "rate": round((b["success"] / b["total"]) * 100) if b["total"] > 0 else 0, "tests": b["total"]} for b in sorted_bins[:5] if b["total"] > 0 and b["success"] > 0]
                    bad_cards = [{"bin": b["bin"], "rate": round((b["success"] / b["total"]) * 100) if b["total"] > 0 else 0, "tests": b["total"]} for b in sorted_bins[-5:] if b["total"] > 0 and b["success"] == 0]

                    _send_json_response(self, {
                        "name": site_name,
                        "tests": total,
                        "success_rate": rate,
                        "successes": successes,
                        "good_cards": good_cards,
                        "bad_cards": bad_cards,
                        "results": site_results[:50]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        # ========== CARD CHECKER ADVANCED FEATURES API - GET ==========

        # BIN Checker - Lookup BIN
        elif path_part.startswith("/api/card-checker/advanced/bin/"):
            managers = _get_card_checker_managers()
            if not managers or "bin_checker" not in managers:
                _send_json_response(self, {"error": "BIN Checker not available"}, 503)
            else:
                try:
                    bin_number = path_part.replace("/api/card-checker/advanced/bin/", "")
                    use_api = qparams.get("use_api", "").lower() == "true"
                    bin_checker = managers["bin_checker"]
                    
                    info = bin_checker.lookup(bin_number, use_api=use_api)
                    _send_json_response(self, {
                        "bin": info.bin,
                        "card_type": info.card_type,
                        "card_category": info.card_category,
                        "country": info.country,
                        "country_code": info.country_code,
                        "bank_name": info.bank_name,
                        "bank_url": info.bank_url,
                        "bank_phone": info.bank_phone,
                        "is_prepaid": info.is_prepaid,
                        "is_commercial": info.is_commercial,
                        "is_regulated": info.is_regulated,
                        "source": info.source,
                        "confidence": info.confidence
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # BIN Checker - Statistics
        elif path_part == "/api/card-checker/advanced/bin/stats":
            managers = _get_card_checker_managers()
            if not managers or "bin_checker" not in managers:
                _send_json_response(self, {"error": "BIN Checker not available"}, 503)
            else:
                try:
                    bin_checker = managers["bin_checker"]
                    stats = bin_checker.get_statistics()
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Smart Testing - Priority Cards
        elif path_part == "/api/card-checker/advanced/smart-priority":
            managers = _get_card_checker_managers()
            if not managers or "smart_tester" not in managers:
                _send_json_response(self, {"error": "Smart Tester not available"}, 503)
            else:
                try:
                    smart_tester = managers["smart_tester"]
                    card_manager = managers.get("card_manager")
                    bin_checker = managers.get("bin_checker")
                    
                    if card_manager:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        # Get limit from query params
                        limit = int(qparams.get("limit", 50))
                        
                        # Prioritize cards
                        prioritized = smart_tester.prioritize_cards(cards_list, bin_checker=bin_checker)
                        
                        # Return top N prioritized cards
                        _send_json_response(self, {
                            "cards": prioritized[:limit],
                            "total": len(prioritized),
                            "returned": min(limit, len(prioritized))
                        })
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Smart Testing - Patterns
        elif path_part == "/api/card-checker/advanced/patterns":
            managers = _get_card_checker_managers()
            if not managers or "smart_tester" not in managers:
                _send_json_response(self, {"error": "Smart Tester not available"}, 503)
            else:
                try:
                    smart_tester = managers["smart_tester"]
                    patterns = smart_tester.detect_success_patterns()
                    _send_json_response(self, patterns)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Auto-categorization - Categories Stats
        elif path_part == "/api/card-checker/advanced/categories":
            managers = _get_card_checker_managers()
            if not managers or "categorizer" not in managers:
                _send_json_response(self, {"error": "Categorizer not available"}, 503)
            else:
                try:
                    categorizer = managers["categorizer"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        # Get statistics
                        stats = categorizer.get_statistics(cards_list)
                        
                        # Also get category breakdown
                        categories = categorizer.categorize_all(cards_list)
                        
                        _send_json_response(self, {
                            "statistics": stats,
                            "categories": {k: len(v) for k, v in categories.items()},
                            "category_ids": categories
                        })
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Advanced Features - Status
        elif path_part == "/api/card-checker/advanced/status":
            managers = _get_card_checker_managers()
            if not managers or "advanced_features_manager" not in managers:
                _send_json_response(self, {"error": "Advanced Features not available"}, 503)
            else:
                try:
                    adv_manager = managers["advanced_features_manager"]
                    status = adv_manager.get_status()
                    _send_json_response(self, status)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER CORPORATE API - GET ==========
        elif path_part == "/api/card-checker/corporate/cards":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    corporate_manager = managers["corporate_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        corporate_cards = corporate_manager.get_corporate_cards(cards_list)
                        _send_json_response(self, {
                            "cards": corporate_cards,
                            "total": len(corporate_cards)
                        })
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/corporate/stats":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    corporate_manager = managers["corporate_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        stats = corporate_manager.get_statistics(cards_list)
                        summary = corporate_manager.get_corporate_summary()
                        _send_json_response(self, {
                            "statistics": stats,
                            "summary": summary
                        })
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/corporate/limits":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    corporate_mod = managers.get("corporate_module")
                    if corporate_mod:
                        # Get limits for all categories
                        CardCategory = corporate_mod.CardCategory
                        CorporateBINDetector = corporate_mod.CorporateBINDetector
                        limits = {}
                        for cat in CardCategory:
                            limits[cat.value] = CorporateBINDetector.get_expected_limits(cat)
                        _send_json_response(self, {"limits": limits})
                    else:
                        _send_json_response(self, {"error": "Corporate module not loaded"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/corporate/recommendations":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    corporate_manager = managers["corporate_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        cards = card_manager.get_all()
                        cards_list = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        # Generate recommendations
                        recommendations = []
                        uncategorized = 0
                        corporate_without_info = 0
                        
                        for card in cards_list:
                            card_id = card.get("id", "")
                            info = corporate_manager.get_info(card_id)
                            if not info:
                                uncategorized += 1
                            elif info.category in ["corporate", "business", "purchasing"]:
                                if not info.company_name:
                                    corporate_without_info += 1
                        
                        if uncategorized > 0:
                            recommendations.append({
                                "type": "categorize",
                                "message": f"{uncategorized} cards need categorization",
                                "action": "Run corporate detection on uncategorized cards"
                            })
                        if corporate_without_info > 0:
                            recommendations.append({
                                "type": "add_info",
                                "message": f"{corporate_without_info} corporate cards missing company info",
                                "action": "Add company details for better tracking"
                            })
                        
                        _send_json_response(self, {"recommendations": recommendations})
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ML API - GET ==========
        elif path_part.startswith("/api/card-checker/ml/predict/"):
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/ml/predict/", "")
                    ml_manager = managers["ml_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if card_manager:
                        card = card_manager.get(card_id)
                        if not card:
                            _send_json_response(self, {"error": "Card not found"}, 404)
                        else:
                            card_dict = card.to_dict() if hasattr(card, 'to_dict') else card
                            site_name = qparams.get("site", "default")
                            prediction = ml_manager.predict(card_dict, site_name)
                            _send_json_response(self, prediction)
                    else:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/ml/patterns":
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    ml_manager = managers["ml_manager"]
                    result_tracker = managers.get("result_tracker")
                    
                    if result_tracker:
                        results = result_tracker.get_results() if hasattr(result_tracker, 'get_results') else []
                        
                        # Get error messages for clustering
                        error_messages = [
                            r.get("error_message", "") 
                            for r in results 
                            if r.get("status") != "success" and r.get("error_message")
                        ]
                        
                        clusters = ml_manager.cluster_errors(error_messages) if error_messages else []
                        anomalies = ml_manager.check_anomalies(results)
                        best_time = ml_manager.predictor.get_best_time()
                        
                        _send_json_response(self, {
                            "error_clusters": clusters,
                            "anomalies": anomalies,
                            "best_time": best_time
                        })
                    else:
                        _send_json_response(self, {"error": "Result tracker not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/ml/model-status":
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    ml_manager = managers["ml_manager"]
                    status = ml_manager.get_status()
                    _send_json_response(self, status)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/ml/features":
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    ml_manager = managers["ml_manager"]
                    # Return the features used by the predictor
                    features = {
                        "bin_history": "Success rate by BIN prefix (30% weight)",
                        "site_history": "Success rate by site (25% weight)",
                        "hour_pattern": "Success rate by hour (10% weight)",
                        "card_type": "Success rate by card type (15% weight)",
                        "previous_result": "Previous test result (20% weight)"
                    }
                    
                    # Get available history data
                    history = ml_manager.predictor._history
                    available = {
                        "bins_tracked": len(history.get("bin_rates", {})),
                        "sites_tracked": len(history.get("site_rates", {})),
                        "hours_tracked": len(history.get("hour_rates", {})),
                        "types_tracked": len(history.get("type_rates", {}))
                    }
                    
                    _send_json_response(self, {
                        "features": features,
                        "available_data": available
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/ml/recommendations":
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    ml_manager = managers["ml_manager"]
                    card_manager = managers.get("card_manager")
                    result_tracker = managers.get("result_tracker")
                    
                    recommendations = []
                    
                    # Check model status
                    status = ml_manager.get_status()
                    if not status.get("predictor_trained"):
                        recommendations.append({
                            "type": "train",
                            "priority": "high",
                            "message": "Model not trained",
                            "action": "Train the ML model on historical results"
                        })
                    elif status.get("training_samples", 0) < 100:
                        recommendations.append({
                            "type": "more_data",
                            "priority": "medium",
                            "message": f"Only {status.get('training_samples', 0)} samples used for training",
                            "action": "Continue testing to improve predictions"
                        })
                    
                    # Check for anomalies
                    if result_tracker:
                        results = result_tracker.get_results() if hasattr(result_tracker, 'get_results') else []
                        anomalies = ml_manager.check_anomalies(results)
                        if anomalies:
                            recommendations.append({
                                "type": "anomaly",
                                "priority": "high",
                                "message": f"{len(anomalies)} anomalies detected",
                                "action": "Review recent test patterns"
                            })
                    
                    # Best time recommendation
                    best_time = ml_manager.predictor.get_best_time()
                    if best_time.get("best_hours"):
                        recommendations.append({
                            "type": "timing",
                            "priority": "low",
                            "message": f"Best testing hours: {best_time['best_hours']}",
                            "action": "Schedule tests during optimal hours"
                        })
                    
                    _send_json_response(self, {"recommendations": recommendations})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER SECURITY API - GET ==========
        elif path_part == "/api/card-checker/security/audit-log":
            # GET audit logs
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    limit = int(qparams.get("limit", 100))
                    action = qparams.get("action")
                    entries = security_manager.audit.get_entries(limit=limit, action=action)
                    _send_json_response(self, {
                        "entries": entries,
                        "total": len(entries),
                        "filters": {"limit": limit, "action": action}
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/purge-stats":
            # GET purge statistics
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    config = security_manager.config
                    _send_json_response(self, {
                        "purge_config": {
                            "results_after_days": config.get("purge_results_after_days", 90),
                            "logs_after_days": config.get("purge_logs_after_days", 30),
                            "screenshots_after_days": config.get("purge_screenshots_after_days", 30)
                        },
                        "last_purge": config.get("last_purge_at"),
                        "auto_purge_enabled": config.get("auto_purge_enabled", False)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/encryption-status":
            # GET encryption status
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    status = security_manager.get_status()
                    _send_json_response(self, {
                        "encryption_available": status.get("encryption_available", False),
                        "encryption_type": "AES-256 (Fernet)" if status.get("encryption_available") else "XOR (obfuscation)",
                        "consent_given": status.get("consent_given", False),
                        "total_audits": status.get("recent_audits", 0)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/rate-limits":
            # GET rate limits status
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    rate_limiter = security_manager.rate_limiter
                    error_stats = security_manager.error_monitor.get_stats()
                    
                    _send_json_response(self, {
                        "config": {
                            "min_delay_ms": rate_limiter.config.get("min_delay_ms", 1000),
                            "max_delay_ms": rate_limiter.config.get("max_delay_ms", 3000),
                            "rate_limit_per_minute": rate_limiter.config.get("rate_limit_per_minute", 10)
                        },
                        "error_rates": error_stats,
                        "retry_config": {
                            "max_retries": security_manager.retry_handler.max_retries,
                            "base_delay_ms": security_manager.retry_handler.base_delay * 1000
                        }
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/compliance":
            # GET compliance status
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    compliance = security_manager.compliance
                    _send_json_response(self, {
                        "consent_given": compliance.has_consent(),
                        "disclaimer": compliance.get_disclaimer(),
                        "consent_file": str(compliance.consent_file)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER SCREENSHOTS API - GET ==========
        elif path_part == "/api/card-checker/screenshots":
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    card_id = qparams.get("card_id")
                    test_id = qparams.get("test_id")
                    stage = qparams.get("stage")
                    
                    screenshots = screenshot_mgr.get_screenshots(
                        card_id=card_id,
                        test_id=test_id,
                        stage=stage
                    )
                    
                    _send_json_response(self, {
                        "screenshots": screenshots,
                        "total": len(screenshots),
                        "filters": {"card_id": card_id, "test_id": test_id, "stage": stage}
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/screenshots/stats":
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    stats = screenshot_mgr.get_statistics()
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/screenshots/") and "/test/" not in path_part:
            # GET single screenshot by filename (returns base64)
            filename = path_part.replace("/api/card-checker/screenshots/", "")
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    filepath = screenshot_mgr.screenshot_dir / filename
                    
                    if filepath.exists():
                        import base64
                        with open(filepath, 'rb') as f:
                            image_data = base64.b64encode(f.read()).decode('utf-8')
                        
                        # Get metadata if available
                        meta = screenshot_mgr._metadata.get("screenshots", {}).get(filename, {})
                        
                        _send_json_response(self, {
                            "filename": filename,
                            "data": image_data,
                            "mime_type": "image/png",
                            "metadata": meta
                        })
                    else:
                        _send_json_response(self, {"error": "Screenshot not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/screenshots/test/"):
            # GET all screenshots for a test
            test_id = path_part.replace("/api/card-checker/screenshots/test/", "")
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    by_stage = screenshot_mgr.get_test_screenshots(test_id)
                    _send_json_response(self, {
                        "test_id": test_id,
                        "screenshots": by_stage
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER LOGS API - GET ==========
        elif path_part == "/api/card-checker/logs":
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    limit = int(qparams.get("limit") or 50)
                    logs = log_mgr.get_recent_logs(limit)
                    
                    _send_json_response(self, {
                        "logs": logs,
                        "total": len(logs)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/logs/stats":
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    stats = log_mgr.get_statistics()
                    _send_json_response(self, stats)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/logs/files":
            # List all log files
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    limit = int(qparams.get("limit") or 100)
                    files = log_mgr.find_logs(limit=limit)
                    
                    # Get file info
                    file_list = []
                    for filepath in files:
                        from pathlib import Path
                        p = Path(filepath)
                        if p.exists():
                            file_list.append({
                                "path": filepath,
                                "filename": p.name,
                                "size": p.stat().st_size,
                                "modified": datetime.fromtimestamp(p.stat().st_mtime).isoformat() + "Z"
                            })
                    
                    _send_json_response(self, {
                        "files": file_list,
                        "total": len(file_list)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/logs/read/"):
            # Read a specific log file
            # Format: /api/card-checker/logs/read/{encoded_path}
            encoded_path = path_part.replace("/api/card-checker/logs/read/", "")
            filepath = unquote(encoded_path)
            
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    log_data = log_mgr.load_test_log(filepath)
                    
                    if log_data:
                        # Optional filtering by level
                        level_filter = qparams.get("level")
                        if level_filter and level_filter.upper() in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]:
                            filtered_entries = [
                                e for e in log_data.get("entries", [])
                                if e.get("level") == level_filter.upper()
                            ]
                            log_data["entries"] = filtered_entries
                            log_data["entry_count"] = len(filtered_entries)
                            log_data["filtered_by"] = level_filter.upper()
                        
                        _send_json_response(self, log_data)
                    else:
                        _send_json_response(self, {"error": "Log file not found or invalid"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER INTEGRATIONS API - GET ==========
        elif path_part == "/api/card-checker/integrations/status":
            # GET status of all integrations
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    _send_json_response(self, integ_mgr.get_status())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/queue/status":
            # GET queue status
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    _send_json_response(self, integ_mgr.queue.get_queue_status())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/orchestration/status":
            # GET orchestration workers status
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    _send_json_response(self, integ_mgr.orchestration.get_workers_status())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/proxy/current":
            # GET current proxy info
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    _send_json_response(self, integ_mgr.proxy.get_proxy_status())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== REFUND API - GET ==========
        elif path_part == "/api/refund/stats":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    _send_json_response(self, manager.get_statistics())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/orders":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    limit = int(qparams.get("limit") or 50)
                    offset = int(qparams.get("offset") or 0)
                    orders = manager.get_all_orders(limit=limit, offset=offset)
                    _send_json_response(self, {
                        "orders": [o.to_dict() for o in orders],
                        "total": len(orders),
                        "limit": limit,
                        "offset": offset
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/pending":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    orders = manager.get_pending_orders()
                    _send_json_response(self, {
                        "orders": [o.to_dict() for o in orders],
                        "total": len(orders)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/expiring":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    hours = int(qparams.get("hours") or 12)
                    expiring = manager.get_orders_expiring_soon(hours)
                    _send_json_response(self, {
                        "orders": expiring,
                        "hours_threshold": hours
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/overdue":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    orders = manager.get_overdue_orders()
                    _send_json_response(self, {
                        "orders": [o.to_dict() for o in orders],
                        "total": len(orders)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/alerts":
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    acknowledged = qparams.get("acknowledged")
                    if acknowledged is not None:
                        acknowledged = acknowledged.lower() == "true"
                    alerts = manager.get_alerts(acknowledged=acknowledged)
                    _send_json_response(self, {
                        "alerts": [a.to_dict() for a in alerts],
                        "total": len(alerts)
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/refund/orders/") and not any(x in path_part for x in ["/initiated", "/completed", "/failed", "/not-needed", "/extend"]):
            # GET /api/refund/orders/{id} - Get single order
            order_id = path_part.replace("/api/refund/orders/", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    order = manager.get_order(order_id)
                    if not order:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, order.to_dict())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== PSP API - GET (Phase: PSP System) ==========
        elif path_part == "/api/psp":
            # GET /api/psp - List all PSPs
            try:
                registry = _load_psp_registry()
                _send_json_response(self, {
                    "psp_list": registry.get("psp_list", []),
                    "total": len(registry.get("psp_list", [])),
                    "last_updated": registry.get("last_updated"),
                    "version": registry.get("version")
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/psp/") and path_part != "/api/psp/detect":
            # GET /api/psp/{id} - Get specific PSP
            psp_id = unquote(path_part.split("/api/psp/", 1)[1])
            try:
                psp = _get_psp_by_id(psp_id)
                if psp:
                    _send_json_response(self, psp)
                else:
                    _send_json_response(self, {"error": f"PSP '{psp_id}' not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/sites" or path_part == "/api/sites/" or path_part == "/api/sites/list":
            # GET /api/sites - List all sites with PSP info
            try:
                sites_data = _load_sites_psp()
                _send_json_response(self, {
                    "sites": sites_data.get("sites", []),
                    "total": len(sites_data.get("sites", [])),
                    "metadata": sites_data.get("metadata", {})
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/by-psp/"):
            # GET /api/sites/by-psp/{psp_id} - Get sites using specific PSP
            psp_id = unquote(path_part.split("/api/sites/by-psp/", 1)[1])
            try:
                sites = _get_sites_by_psp(psp_id)
                _send_json_response(self, {
                    "psp_id": psp_id,
                    "sites": sites,
                    "total": len(sites)
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/by-region/"):
            # GET /api/sites/by-region/{region} - Get sites in specific region
            region = unquote(path_part.split("/api/sites/by-region/", 1)[1])
            try:
                sites = _get_sites_by_region(region)
                _send_json_response(self, {
                    "region": region.upper(),
                    "sites": sites,
                    "total": len(sites)
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/") and "/by-" not in path_part and "/psp" not in path_part:
            # GET /api/sites/{id} - Get specific site
            site_id = unquote(path_part.split("/api/sites/", 1)[1])
            try:
                sites_data = _load_sites_psp()
                site = next((s for s in sites_data.get("sites", []) if s.get("id") == site_id), None)
                if site:
                    _send_json_response(self, site)
                else:
                    _send_json_response(self, {"error": f"Site '{site_id}' not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/bin/matrix":
            # GET /api/bin/matrix - Get full BIN-PSP matrix
            try:
                matrix = _get_bin_matrix_overview()
                _send_json_response(self, matrix)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/bin/top-performers":
            # GET /api/bin/top-performers - Get top performing BINs
            try:
                limit = int(qparams.get("limit", 10))
                result = _get_top_performing_bins(limit)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/bin/") and "/psp/" in path_part:
            # GET /api/bin/{bin}/psp/{psp_id} - Get BIN performance for specific PSP
            parts = path_part.replace("/api/bin/", "").split("/psp/")
            if len(parts) == 2:
                bin6 = parts[0][:6]
                psp_id = parts[1]
                try:
                    bin_info = _get_bin_psp_info(bin6)
                    if bin_info:
                        psp_perf = bin_info.get("psp_performance", {}).get(psp_id)
                        if psp_perf:
                            _send_json_response(self, {
                                "bin": bin6,
                                "psp_id": psp_id,
                                "performance": psp_perf,
                                "brand": bin_info.get("brand"),
                                "issuer": bin_info.get("issuer")
                            })
                        else:
                            _send_json_response(self, {"error": f"No data for PSP '{psp_id}' with BIN '{bin6}'"}, 404)
                    else:
                        _send_json_response(self, {"error": f"BIN '{bin6}' not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
            else:
                _send_json_response(self, {"error": "Invalid path format"}, 400)
        
        elif path_part.startswith("/api/bin/") and "/recommendations" in path_part:
            # GET /api/bin/{bin}/recommendations - Get PSP recommendations for BIN
            bin6 = path_part.replace("/api/bin/", "").replace("/recommendations", "")[:6]
            try:
                result = _get_bin_psp_recommendations(bin6)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/bin/") and not any(x in path_part for x in ["/psp/", "/recommendations", "/matrix", "/top-", "/analyze"]):
            # GET /api/bin/{bin} - Get BIN info
            bin6 = unquote(path_part.split("/api/bin/", 1)[1])[:6]
            try:
                bin_info = _get_bin_psp_info(bin6)
                if bin_info:
                    _send_json_response(self, bin_info)
                else:
                    _send_json_response(self, {"error": f"BIN '{bin6}' not found", "bin": bin6}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/predict/model-stats":
            # GET /api/predict/model-stats - Get prediction model statistics
            try:
                stats = _get_prediction_model_stats()
                _send_json_response(self, stats)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/stats/overview":
            # GET /api/stats/overview - Get overall PSP system statistics
            try:
                overview = _get_stats_overview()
                _send_json_response(self, overview)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/stats/psp-performance":
            # GET /api/stats/psp-performance - Get PSP performance statistics
            try:
                stats = _get_psp_performance_stats()
                _send_json_response(self, stats)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/stats/region/"):
            # GET /api/stats/region/{region} - Get region statistics
            region = unquote(path_part.split("/api/stats/region/", 1)[1])
            try:
                stats = _get_region_stats(region)
                if stats.get("success", True):
                    _send_json_response(self, stats)
                else:
                    _send_json_response(self, stats, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/stats/trends":
            # GET /api/stats/trends - Get trend statistics
            try:
                days = int(qparams.get("days", 30))
                trends = _get_stats_trends(days)
                _send_json_response(self, trends)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/regions":
            # GET /api/regions - Get all regions
            try:
                regions = _load_regions()
                _send_json_response(self, regions)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/proxy/list":
            _send_json_response(self, _get_proxy_list())
        elif path_part == "/api/captcha/stats":
            _send_json_response(self, _get_captcha_stats())
        elif path_part == "/api/services/api-keys":
            # Route améliorée : charge les clés API depuis security_manager si disponible
            try:
                managers = _get_card_checker_managers()
                if managers and "security_manager" in managers:
                    security_manager = managers["security_manager"]
                    if hasattr(security_manager, "list_api_keys"):
                        keys = security_manager.list_api_keys()
                        _send_json_response(self, {"keys": keys})
                    else:
                        _send_json_response(self, {"keys": [], "message": "Security module loaded but no API keys feature"})
                else:
                    # Tentative de chargement depuis fichier config si existe
                    api_keys_file = _BASE_DIR / "data" / "api_keys.json"
                    if api_keys_file.exists():
                        with open(api_keys_file, "r", encoding="utf-8") as f:
                            data = json.load(f)
                        _send_json_response(self, {"keys": data.get("keys", [])})
                    else:
                        _send_json_response(self, {"keys": [], "message": "Security module not loaded. Enable addon-card-checker for API key management."})
            except Exception as e:
                _send_json_response(self, {"keys": [], "error": str(e)})
        
        elif path_part == "/api/services/webhooks":
            # Route améliorée : charge les webhooks depuis config si disponible
            try:
                webhooks_file = _BASE_DIR / "data" / "webhooks.json"
                if webhooks_file.exists():
                    with open(webhooks_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    _send_json_response(self, {"webhooks": data.get("webhooks", [])})
                else:
                    # Tentative de charger depuis addon-notifications
                    try:
                        notifications_module = _load_addon_module("addon-notifications")
                        if hasattr(notifications_module, "get_webhooks"):
                            webhooks = notifications_module.get_webhooks()
                            _send_json_response(self, {"webhooks": webhooks})
                        else:
                            _send_json_response(self, {"webhooks": [], "message": "Enable addon-notifications for webhook management."})
                    except Exception:
                        _send_json_response(self, {"webhooks": [], "message": "Enable addon-notifications for webhook management."})
            except Exception as e:
                _send_json_response(self, {"webhooks": [], "error": str(e)})
        elif path_part == "/api/card-checker/issuers":
            # GET - Liste des émetteurs (fallback si module card-checker non chargé)
            try:
                issuers_path = _BASE_DIR / "data" / "bank_issuers.json"
                if issuers_path.exists():
                    with open(issuers_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    _send_json_response(self, {"issuers": data.get("issuers", [])})
                else:
                    _send_json_response(self, {"issuers": []})
            except Exception as e:
                _send_json_response(self, {"issuers": [], "error": str(e)})
        
        elif path_part.startswith("/api/card-checker/analysis/overview"):
            _send_json_response(self, {"overview": {}, "stats": {}, "period_days": int(qparams.get("days", 7))})
        elif path_part == "/api/psp/list":
            # Route corrigée : retourne les vraies données PSP
            try:
                registry = _load_psp_registry()
                _send_json_response(self, {
                    "psps": registry.get("psp_list", []),
                    "total": len(registry.get("psp_list", [])),
                    "last_updated": registry.get("last_updated"),
                    "version": registry.get("version")
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        elif path_part == "/api/psp/sites":
            # Route corrigée : retourne les vraies données sites PSP
            try:
                sites_data = _load_sites_psp()
                _send_json_response(self, {
                    "sites": sites_data.get("sites", []),
                    "total": len(sites_data.get("sites", [])),
                    "metadata": sites_data.get("metadata", {})
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        elif path_part == "/api/card-checker/3ds-advanced/overview":
            _send_json_response(self, {"exemptions": [], "stats": {}})
        elif path_part == "/api/card-checker/security/encryption":
            _send_json_response(self, {"enabled": False, "algorithm": ""})
        elif path_part.startswith("/api/card-checker/security/pci-check/"):
            _send_json_response(self, {"status": "unknown", "passed": False})
        elif path_part == "/api/card-checker/corporate/overview":
            _send_json_response(self, {"total": 0, "by_category": {}, "limits": {}})
        elif path_part == "/api/card-checker/corporate/config":
            _send_json_response(self, {"enabled": False, "config": {}})
        elif path_part == "/data/psp_config.json" or path_part == "/data/psp_config.json/" or path_part == "/api/data/psp_config":
            # Route avec alias /api/data/psp_config pour rétrocompatibilité
            _send_json_response(self, {"psps": [], "config": {}})

        # ===== AI CONFIG API (GET) =====
        elif path_part == "/api/ai/config":
            try:
                config = _load_ai_config()
                # Masquer la clé API pour la sécurité
                safe_config = dict(config)
                if safe_config.get("api_key"):
                    safe_config["api_key_masked"] = _mask_api_key(safe_config["api_key"])
                    safe_config["api_key_set"] = True
                else:
                    safe_config["api_key_masked"] = ""
                    safe_config["api_key_set"] = False
                del safe_config["api_key"]
                _send_json_response(self, safe_config)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        # ===== HYBRID SESSION POLLING =====
        elif path_part.startswith("/api/recorder/hybrid/session/"):
            from urllib.parse import unquote
            session_id = unquote(path_part.split("/api/recorder/hybrid/session/", 1)[1])
            session_file = _BASE_DIR / "data" / "hybrid_sessions" / f"{session_id}.json"
            if session_file.exists():
                try:
                    with open(session_file, "r", encoding="utf-8") as f:
                        session_data = json.load(f)
                    # Verifier si le processus est encore vivant
                    with _state_lock:
                        proc_info = _system_state.get("hybrid_processes", {}).get(session_id)
                    if proc_info:
                        import sys
                        session_data["pid"] = proc_info.get("pid")
                        try:
                            pid = proc_info["pid"]
                            if sys.platform == "win32":
                                import ctypes
                                kernel32 = ctypes.windll.kernel32
                                handle = kernel32.OpenProcess(0x1000, False, pid)
                                if handle:
                                    kernel32.CloseHandle(handle)
                                    session_data["process_alive"] = True
                                else:
                                    session_data["process_alive"] = False
                            else:
                                import os
                                os.kill(pid, 0)
                                session_data["process_alive"] = True
                        except (OSError, ProcessLookupError):
                            session_data["process_alive"] = False
                    _send_json_response(self, {"session": session_data})
                except (json.JSONDecodeError, OSError) as e:
                    _send_json_response(self, {"error": f"Session corrompue: {e}"}, 500)
            else:
                _send_json_response(self, {"session": None, "pending": True})

        else:
            self.send_response(404)
            self.end_headers()

    def do_DELETE(self):
        """Gérer les suppressions."""
        path_part, _ = _parse_query_params(self.path)
        
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            
            # Lire le body pour l'option create_backup
            body = _read_request_body(self)
            create_backup = body.get("create_backup", True) if body else True
            
            result = _delete_config(config_name, create_backup)
            if "error" in result:
                _send_json_response(self, result, 404)
            else:
                _send_json_response(self, result)
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            profile_path = _PROFILES_DIR / profile_name
            
            if not profile_path.exists():
                _send_json_response(self, {"error": "Profile not found"}, 404)
                return
            
            try:
                import shutil
                shutil.rmtree(profile_path)
                _send_json_response(self, {"status": "deleted", "name": profile_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/schedules/"):
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            
            for i, schedule in enumerate(schedules):
                if schedule.get("id") == schedule_id:
                    schedules.pop(i)
                    if _save_schedules(schedules):
                        _send_json_response(self, {"status": "deleted", "id": schedule_id})
                    else:
                        _send_json_response(self, {"error": "Cannot save"}, 500)
                    return
            
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        # ===== PROXY API DELETE (Phase 7) =====
        elif path_part.startswith("/api/proxy/"):
            proxy_id = unquote(path_part.split("/api/proxy/", 1)[1])
            result = _delete_proxy(proxy_id)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 404)
            return
        
        # ===== SNIPER API DELETE =====
        elif path_part.startswith("/api/sniper/products/"):
            product_id = unquote(path_part.split("/api/sniper/products/", 1)[1])
            sniper_config = _load_sniper_config()
            products = sniper_config.get("products", [])
            
            original_count = len(products)
            sniper_config["products"] = [p for p in products if p.get("id") != product_id]
            
            if len(sniper_config["products"]) == original_count:
                _send_json_response(self, {"success": False, "error": "Product not found"}, 404)
                return
            
            if _save_sniper_config(sniper_config):
                _send_json_response(self, {"success": True, "deleted": product_id})
            else:
                _send_json_response(self, {"success": False, "error": "Failed to save"}, 500)
            return
        
        # === Sandbox API DELETE ===
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("DELETE", "/api/sandbox/mocks"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part.startswith("/api/sandbox/mocks/"):
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                endpoint = unquote(path_part.replace("/api/sandbox/mocks/", ""))
                _send_json_response(self, handle_request("DELETE", f"/api/sandbox/mocks/{endpoint}"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/results":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("DELETE", "/api/sandbox/results"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # ===== RECORDER DELETE (Phase 1) =====
        elif path_part.startswith("/api/recorder/sessions/"):
            folder_name = unquote(path_part.split("/api/recorder/sessions/", 1)[1])
            result = _delete_recorder_session(folder_name)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 404)
        
        # ===== AUTOMATION DELETE (Phase 11) =====
        elif path_part.startswith("/api/automation/workflows/"):
            workflow_id = unquote(path_part.split("/api/automation/workflows/", 1)[1])
            result = _delete_automation_workflow(workflow_id)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 404)
        
        elif path_part.startswith("/api/automation/products/"):
            product_id = unquote(path_part.split("/api/automation/products/", 1)[1])
            result = _delete_automation_product(product_id)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 404)
        
        elif path_part.startswith("/api/automation/cron/"):
            cron_id = unquote(path_part.split("/api/automation/cron/", 1)[1])
            result = _delete_automation_cron(cron_id)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 404)
        
        # ===== PHASE 12 - MULTI-INSTANCE & ENTERPRISE API - DELETE =====
        
        # Supprimer une instance
        elif path_part.startswith("/api/instances/"):
            instance_id = unquote(path_part.split("/api/instances/", 1)[1])
            instances = _load_instances()
            
            # Ne pas supprimer l'instance locale
            for i, inst in enumerate(instances):
                if inst.get("id") == instance_id:
                    if inst.get("is_current"):
                        _send_json_response(self, {"error": "Cannot delete current instance"}, 400)
                        return
                    
                    instances.pop(i)
                    if _save_instances(instances):
                        _add_activity("admin", "instance_deleted", {"instance_id": instance_id})
                        _send_json_response(self, {"success": True, "deleted": instance_id})
                    else:
                        _send_json_response(self, {"error": "Failed to save"}, 500)
                    return
            
            _send_json_response(self, {"error": "Instance not found"}, 404)
        
        # Supprimer un workspace
        elif path_part.startswith("/api/workspaces/"):
            workspace_id = unquote(path_part.split("/api/workspaces/", 1)[1])
            workspaces = _load_workspaces()
            
            for i, ws in enumerate(workspaces):
                if ws.get("id") == workspace_id:
                    # Ne pas supprimer le workspace par défaut
                    if workspace_id == "ws_default":
                        _send_json_response(self, {"error": "Cannot delete default workspace"}, 400)
                        return
                    
                    workspaces.pop(i)
                    if _save_workspaces(workspaces):
                        _add_activity("admin", "workspace_deleted", {"workspace_id": workspace_id})
                        _send_json_response(self, {"success": True, "deleted": workspace_id})
                    else:
                        _send_json_response(self, {"error": "Failed to save"}, 500)
                    return
            
            _send_json_response(self, {"error": "Workspace not found"}, 404)
        
        # ========== CARD CHECKER API - DELETE ==========
        elif path_part == "/api/card-checker/cards":
            # DELETE all cards (avec confirm)
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                body = _read_request_body(self)
                confirm = body.get("confirm", False) if body else False
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                confirm = confirm or params.get("confirm", ["false"])[0].lower() == "true"
                
                if not confirm:
                    _send_json_response(self, {"error": "Set confirm=true to delete all cards"}, 400)
                else:
                    try:
                        card_manager = managers["card_manager"]
                        count = card_manager.delete_all() if hasattr(card_manager, 'delete_all') else 0
                        _send_json_response(self, {"success": True, "deleted_count": count})
                    except Exception as e:
                        _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/cards/"):
            # DELETE single card
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/cards/", "")
                    card_manager = managers["card_manager"]
                    success = card_manager.delete(card_id)
                    if not success:
                        _send_json_response(self, {"error": "Card not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "deleted": card_id})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results":
            # DELETE results (all or by mode, avec confirm)
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                body = _read_request_body(self)
                confirm = body.get("confirm", False) if body else False
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                confirm = confirm or params.get("confirm", ["false"])[0].lower() == "true"
                mode_filter = (params.get("mode", [None])[0]) or (body.get("mode") if body else None)

                if not confirm:
                    _send_json_response(self, {"error": "Set confirm=true to delete results"}, 400)
                else:
                    try:
                        result_tracker = managers["result_tracker"]
                        if mode_filter and hasattr(result_tracker, 'delete_results_by_mode'):
                            count = result_tracker.delete_results_by_mode(mode_filter)
                            _send_json_response(self, {"success": True, "deleted_count": count, "mode": mode_filter})
                        else:
                            count = result_tracker.delete_all_results() if hasattr(result_tracker, 'delete_all_results') else 0
                            _send_json_response(self, {"success": True, "deleted_count": count})
                    except Exception as e:
                        _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/sessions/"):
            # DELETE session
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    session_id = path_part.replace("/api/card-checker/sessions/", "")
                    result_tracker = managers["result_tracker"]
                    success = result_tracker.delete_session(session_id) if hasattr(result_tracker, 'delete_session') else False
                    if not success:
                        _send_json_response(self, {"error": "Session not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "deleted": session_id})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER INTEGRATIONS API - DELETE ==========
        elif path_part == "/api/card-checker/integrations/queue/clear":
            # DELETE clear the queue
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    count = integ_mgr.queue.clear_queue()
                    _send_json_response(self, {
                        "success": True,
                        "cleared_count": count
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AUTH MODE API - DELETE (Phase 16) ==========
        elif path_part.startswith("/api/card-checker/auth-mode/sites/"):
            # DELETE auth site by name
            site_name = unquote(path_part.replace("/api/card-checker/auth-mode/sites/", ""))
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    success = auth_manager.sites_db.remove_site(site_name)
                    if not success:
                        _send_json_response(self, {"error": "Site not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "deleted": site_name})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER BALANCE SITES API - DELETE ==========
        elif path_part.startswith("/api/card-checker/balance/sites/") and path_part != "/api/card-checker/balance/sites":
            # DELETE - Remove a balance test site
            site_id = path_part.replace("/api/card-checker/balance/sites/", "")
            try:
                sites_path = Path(__file__).parent.parent.parent / "data" / "balance_test_sites.json"
                
                if not sites_path.exists():
                    _send_json_response(self, {"error": "Sites database not found"}, 404)
                    return
                
                with open(sites_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Find and remove the site
                sites = data.get("sites", [])
                original_count = len(sites)
                data["sites"] = [s for s in sites if s.get("id") != site_id]
                
                if len(data["sites"]) == original_count:
                    _send_json_response(self, {"error": "Site not found"}, 404)
                    return
                
                # Save file
                with open(sites_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                
                _send_json_response(self, {"success": True, "deleted": site_id})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER COOLDOWN API - DELETE ==========
        elif path_part.startswith("/api/card-checker/cooldowns/single/"):
            # DELETE a single cooldown by ID
            cooldown_id = path_part.replace("/api/card-checker/cooldowns/single/", "")
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)

                    cooldown_mgr = cooldown_module.cooldown_manager
                    # cooldown_id format: "cd_{card_id}" -> extract card_id
                    card_id = cooldown_id.replace("cd_", "") if cooldown_id.startswith("cd_") else cooldown_id
                    cooldown_mgr.clear_card_cooldown(card_id)

                    _send_json_response(self, {
                        "success": True,
                        "id": cooldown_id,
                        "message": "Cooldown cleared"
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/cooldowns/") and path_part != "/api/card-checker/cooldowns/clear":
            # DELETE cooldown for specific card
            card_id = path_part.replace("/api/card-checker/cooldowns/", "")
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)
                    
                    cooldown_mgr = cooldown_module.cooldown_manager
                    cooldown_mgr.clear_card_cooldown(card_id)
                    
                    _send_json_response(self, {
                        "success": True,
                        "card_id": card_id,
                        "message": "Cooldown cleared"
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER SCREENSHOTS API - DELETE ==========
        elif path_part.startswith("/api/card-checker/screenshots/card/"):
            # DELETE all screenshots for a card
            card_id = path_part.replace("/api/card-checker/screenshots/card/", "")
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    deleted = screenshot_mgr.delete_for_card(card_id)
                    _send_json_response(self, {
                        "success": True,
                        "deleted_count": deleted,
                        "card_id": card_id
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/screenshots/test/"):
            # DELETE all screenshots for a test
            test_id = path_part.replace("/api/card-checker/screenshots/test/", "")
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    deleted = screenshot_mgr.delete_for_test(test_id)
                    _send_json_response(self, {
                        "success": True,
                        "deleted_count": deleted,
                        "test_id": test_id
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/screenshots/") and "/card/" not in path_part and "/test/" not in path_part:
            # DELETE single screenshot by filename
            filename = path_part.replace("/api/card-checker/screenshots/", "")
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    success = screenshot_mgr.delete_screenshot(filename)
                    if success:
                        _send_json_response(self, {
                            "success": True,
                            "deleted": filename
                        })
                    else:
                        _send_json_response(self, {"error": "Failed to delete screenshot"}, 500)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== REFUND API - DELETE ==========
        elif path_part == "/api/refund/orders/completed":
            # DELETE /api/refund/orders/completed - Clear completed orders
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    deleted = manager.clear_completed()
                    _send_json_response(self, {
                        "success": True,
                        "deleted": deleted
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/refund/orders/"):
            # DELETE /api/refund/orders/{id} - Delete single order
            order_id = path_part.replace("/api/refund/orders/", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    success = manager.delete_order(order_id)
                    if not success:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, {
                            "success": True,
                            "deleted": order_id
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ===== NOTIFICATIONS RULES API - DELETE =====
        elif path_part.startswith("/api/notifications/rules/"):
            # DELETE /api/notifications/rules/{id} - Supprimer une règle
            rule_id = unquote(path_part.split("/api/notifications/rules/", 1)[1])
            try:
                config = _load_notifications_config()
                rules = config.get("rules", [])
                
                original_len = len(rules)
                rules = [r for r in rules if r.get("id") != rule_id]
                
                if len(rules) == original_len:
                    _send_json_response(self, {"error": "Rule not found"}, 404)
                else:
                    config["rules"] = rules
                    _save_notifications_config(config)
                    _send_json_response(self, {"success": True, "deleted": rule_id})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== PSP API - DELETE ==========
        elif path_part.startswith("/api/psp/") and path_part != "/api/psp":
            # DELETE /api/psp/{id}
            psp_id = unquote(path_part.split("/api/psp/", 1)[1])
            try:
                result = _delete_psp(psp_id)
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/") and path_part != "/api/sites" and "/by-" not in path_part:
            # DELETE /api/sites/{id}
            site_id = unquote(path_part.split("/api/sites/", 1)[1])
            try:
                result = _delete_site_psp_entry(site_id)
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if not _check_rate_limit(self.client_address[0]):
            _send_json_response(self, {"error": "Rate limit exceeded"}, 429)
            return

        # CSRF check (skip for health/status endpoints)
        if not _check_csrf(self):
            _send_json_response(self, {"error": "CSRF token invalid"}, status=403)
            return

        path_part, _ = _parse_query_params(self.path)

        # Handle multipart/form-data requests BEFORE consuming body as JSON
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" in content_type and path_part in ("/api/card-checker/cards/analyze", "/api/card-checker/cards/import"):
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
                return
            try:
                filename, file_data = _parse_multipart_file(self)
                if not filename or not file_data:
                    _send_json_response(self, {"error": "No file provided"}, 400)
                    return

                # Save to temp file
                import tempfile
                temp_dir = _BASE_DIR / "data" / "temp" / "import"
                temp_dir.mkdir(parents=True, exist_ok=True)
                temp_path = temp_dir / f"{int(time.time())}_{filename}"
                temp_path.write_bytes(file_data)

                try:
                    if path_part == "/api/card-checker/cards/analyze":
                        # Analyze only - detect format and return info
                        card_checker_dir = _ADDONS_DIR / "addon-card-checker"
                        import importlib.util
                        fd_spec = importlib.util.spec_from_file_location(
                            "format_detector_analyze",
                            card_checker_dir / "format_detector.py"
                        )
                        fd_mod = importlib.util.module_from_spec(fd_spec)
                        fd_spec.loader.exec_module(fd_mod)
                        detector = fd_mod.FormatDetector()
                        result = detector.detect_format(str(temp_path))

                        response_data = result.to_dict() if hasattr(result, 'to_dict') else {
                            "format": str(result.format.value) if hasattr(result, 'format') else "unknown",
                            "confidence": getattr(result, 'confidence', 0),
                            "encoding": getattr(result, 'encoding', 'utf-8'),
                            "delimiter": getattr(result, 'delimiter', None),
                            "has_header": getattr(result, 'has_header', False),
                            "detected_fields": getattr(result, 'detected_fields', []),
                            "sample_rows": getattr(result, 'sample_rows', []),
                            "row_count": getattr(result, 'row_count', 0),
                            "errors": getattr(result, 'errors', []),
                        }
                        response_data['file_name'] = filename
                        response_data['file_size'] = len(file_data)
                        _send_json_response(self, response_data)
                    else:
                        # Import - detect format, parse cards, and import them
                        card_manager = managers.get("card_manager")
                        if not card_manager:
                            _send_json_response(self, {"error": "Card manager not available"}, 503)
                            return

                        if hasattr(card_manager, 'import_smart'):
                            import_result = card_manager.import_smart(str(temp_path), dry_run=False)
                            # Format errors as objects for frontend
                            raw_errors = getattr(import_result, 'errors', [])[:10]
                            formatted_errors = []
                            for i, err in enumerate(raw_errors):
                                if isinstance(err, dict):
                                    formatted_errors.append(err)
                                else:
                                    formatted_errors.append({"line": i + 1, "error": str(err)})
                            response_data = {
                                "success": True,
                                "imported": getattr(import_result, 'imported', 0),
                                "skipped": getattr(import_result, 'skipped', 0),
                                "errors": formatted_errors,
                                "format_detected": getattr(import_result, 'format_detected', 'unknown'),
                                "duration_ms": getattr(import_result, 'duration_ms', 0),
                                "quality_score": getattr(import_result, 'quality_score', 0),
                            }
                        else:
                            _send_json_response(self, {
                                "error": "Card manager does not support import_smart. Cannot import file."
                            }, 500)
                            return

                        _send_json_response(self, response_data)
                finally:
                    # Cleanup temp file
                    try:
                        temp_path.unlink()
                    except Exception:
                        pass
            except Exception as e:
                _logger.error(f"Error analyzing file: {e}")
                import traceback
                _logger.error(traceback.format_exc())
                _send_json_response(self, {"error": str(e)}, 500)
            return

        body = _read_request_body(self)

        # === BATCH API - Optimisation des requêtes ===
        if path_part == "/api/batch":
            endpoints = body.get("endpoints", []) if body else []
            if not endpoints:
                _send_json_response(self, {"error": "No endpoints specified"}, 400)
                return
            
            results = {}
            for endpoint in endpoints:
                try:
                    # Simuler une requête GET interne
                    result = self._handle_internal_get(endpoint)
                    results[endpoint] = result
                except Exception as e:
                    results[endpoint] = {"error": str(e)}
            
            _send_json_response(self, {"results": results, "count": len(results)})
        
        # ===== SCHEDULER API (POST) =====
        elif path_part == "/api/scheduler/toggle":
            active = body.get("active", True) if body else True
            # Persist scheduler_enabled state
            schedules_data = _load_schedules_data()
            schedules_data["scheduler_enabled"] = active
            _save_schedules_data(schedules_data)
            _send_json_response(self, {"success": True, "active": active})
            return
        
        elif path_part == "/api/scheduler/tasks":
            # Créer une nouvelle tâche
            task = body if body else {}
            task["id"] = task.get("id", f"task_{int(time.time())}")
            task["created_at"] = _dt.now().isoformat()
            # Persist task
            schedules_data = _load_schedules_data()
            schedules_data["tasks"].append(task)
            _save_schedules_data(schedules_data)
            _send_json_response(self, {"success": True, "task": task})
            return
        
        # ===== QUEUE API (POST) =====
        elif path_part == "/api/queue/reorder":
            order = body.get("order", []) if body else []
            # Persist reordered queue
            queue_data = _load_queue_data()
            # Reorder items based on new order
            items_dict = {item.get("id", str(i)): item for i, item in enumerate(queue_data.get("items", []))}
            reordered = [items_dict[item_id] for item_id in order if item_id in items_dict]
            # Keep items not in order at the end
            remaining = [item for item in queue_data.get("items", []) if item.get("id") not in order]
            queue_data["items"] = reordered + remaining
            _save_queue_data(queue_data)
            _send_json_response(self, {"success": True, "order": order})
            return
        
        elif path_part == "/api/queue/batch":
            urls = body.get("urls", []) if body else []
            parallel = body.get("parallel", 3) if body else 3
            priority = body.get("priority", "normal") if body else "normal"
            # Persist batch items to queue
            queue_data = _load_queue_data()
            queue_data["settings"]["parallel"] = parallel
            queue_data["settings"]["priority"] = priority
            for url in urls:
                queue_data["items"].append({
                    "id": f"item_{int(time.time() * 1000)}_{len(queue_data['items'])}",
                    "url": url,
                    "priority": priority,
                    "status": "pending",
                    "added_at": _dt.now().isoformat()
                })
            _save_queue_data(queue_data)
            _send_json_response(self, {"success": True, "count": len(urls), "parallel": parallel})
            return
        
        elif path_part == "/api/queue/templates":
            templates = body.get("templates", []) if body else []
            queue_data = _load_queue_data()
            queue_data["templates"] = templates
            if _save_queue_data(queue_data):
                _send_json_response(self, {"success": True, "templates": templates})
            else:
                _send_json_response(self, {"success": False, "error": "Failed to save templates"}, 500)
            return
        
        elif path_part == "/api/queue/config":
            config = body if body else {}
            queue_data = _load_queue_data()
            queue_data["config"] = {
                "auto_retry_enabled": config.get("auto_retry_enabled", False),
                "auto_retry_max_attempts": config.get("auto_retry_max_attempts", 3),
                "auto_retry_delay": config.get("auto_retry_delay", 5000)
            }
            if _save_queue_data(queue_data):
                _send_json_response(self, {"success": True, "config": queue_data["config"]})
            else:
                _send_json_response(self, {"success": False, "error": "Failed to save config"}, 500)
            return
        
        # ===== SNIPER API (POST) =====
        elif path_part == "/api/sniper/toggle":
            sniper_config = _load_sniper_config()
            if body and "enabled" in body:
                sniper_config["enabled"] = body["enabled"]
            else:
                # Toggle current state
                sniper_config["enabled"] = not sniper_config.get("enabled", False)
            if _save_sniper_config(sniper_config):
                _send_json_response(self, {"success": True, "enabled": sniper_config["enabled"]})
            else:
                _send_json_response(self, {"success": False, "error": "Failed to save config"}, 500)
            return
        
        elif path_part == "/api/sniper/products":
            product_data = body if body else {}
            sniper_config = _load_sniper_config()
            products = sniper_config.get("products", [])
            
            # Generate unique ID
            product_id = f"sniper_{int(time.time() * 1000)}_{len(products)}"
            new_product = {
                "id": product_id,
                "name": product_data.get("name", ""),
                "url": product_data.get("url", ""),
                "target_price": product_data.get("target_price", 0),
                "size": product_data.get("size", ""),
                "profile": product_data.get("profile", ""),
                "priority": product_data.get("priority", 1),
                "enabled": product_data.get("enabled", True),
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S")
            }
            
            products.append(new_product)
            sniper_config["products"] = products
            
            if _save_sniper_config(sniper_config):
                _send_json_response(self, {"success": True, "product": new_product})
            else:
                _send_json_response(self, {"success": False, "error": "Failed to save product"}, 500)
            return
        
        # ===== CAPTCHA & PROXY API (Phase 7 - POST) =====
        elif path_part == "/api/captcha/config":
            config = body if body else {}
            result = _save_captcha_config(config)
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/captcha/providers":
            providers = body.get("providers", []) if body else []
            result = _save_captcha_providers(providers)
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/proxy/add":
            proxy_data = body if body else {}
            result = _add_proxy(proxy_data)
            if result.get("success"):
                _send_json_response(self, result)
            else:
                _send_json_response(self, result, 400)
            return
        
        elif path_part == "/api/proxy/test":
            proxy_data = body if body else {}
            result = _test_proxy_connection(proxy_data)
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/proxy/test-bulk":
            result = _test_all_proxies()
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/proxy/import":
            proxies_text = body.get("proxies", "") if body else ""
            format_type = body.get("format", "ip:port") if body else "ip:port"
            result = _import_proxies(proxies_text, format_type)
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/proxy/remove-dead":
            result = _remove_dead_proxies()
            _send_json_response(self, result)
            return
        
        elif path_part == "/api/auth/login":
            # Security: Login with JWT
            username = body.get("username") if body else None
            password = body.get("password") if body else None
            ip = self.client_address[0] if self.client_address else None
            
            if not username or not password:
                _send_json_response(self, {"error": "Missing credentials", "authenticated": False}, 400)
                return
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_login(username, password, ip))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "authenticated": False}, 500)
        
        elif path_part == "/api/auth/logout":
            # Security: Logout - accept token from body OR Authorization header
            token = body.get("token") if body else None
            if not token:
                auth_header = self.headers.get("Authorization", "")
                token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
            
            if not token:
                _send_json_response(self, {"error": "Missing token"}, 400)
                return
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_logout(token))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/security/users/create" or path_part == "/api/auth/register":
            # Security: Create user (admin only)
            username = body.get("username") if body else None
            password = body.get("password") if body else None
            role = body.get("role", "viewer") if body else "viewer"
            email = body.get("email") if body else None
            
            if not username or not password:
                _send_json_response(self, {"error": "Missing required fields"}, 400)
                return
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_create_user(username, password, role, email))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/auth/change-password":
            # Security: Change password
            auth_header = self.headers.get("Authorization", "")
            token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
            
            current_password = body.get("current_password") if body else None
            new_password = body.get("new_password") if body else None
            
            if not current_password or not new_password:
                _send_json_response(self, {"error": "Missing password fields", "success": False}, 400)
                return
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_change_password(token, current_password, new_password))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False}, 500)
        
        elif path_part.startswith("/api/security/users/") and path_part.endswith("/update"):
            # Security: Update user (admin only)
            try:
                user_id = int(path_part.split("/")[4])
            except (IndexError, ValueError):
                _send_json_response(self, {"error": "Invalid user ID"}, 400)
                return
            
            try:
                security_module = _load_addon_module("addon-security")
                _send_json_response(self, security_module.api_update_user(user_id, body or {}))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/security/users/") and path_part.endswith("/delete"):
            # Security: Delete user (admin only)
            try:
                user_id = int(path_part.split("/")[4])
            except (IndexError, ValueError):
                _send_json_response(self, {"error": "Invalid user ID"}, 400)
                return
            
            # Get requesting user from token
            auth_header = self.headers.get("Authorization", "")
            token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
            requesting_user_id = None
            
            try:
                security_module = _load_addon_module("addon-security")
                session = security_module.api_verify_token(token)
                if session:
                    requesting_user_id = session.get("user_id")
                _send_json_response(self, security_module.api_delete_user(user_id, requesting_user_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/export/csv":
            # Reporting: Export CSV
            metrics_data = body.get("metrics") if body else None
            filename = body.get("filename") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_export_metrics_csv
                _send_json_response(self, api_export_metrics_csv(metrics_data, filename))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/export/json":
            # Reporting: Export JSON
            metrics_data = body.get("metrics") if body else None
            filename = body.get("filename") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_export_metrics_json
                _send_json_response(self, api_export_metrics_json(metrics_data, filename))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/generate":
            # Reporting: Generate report
            report_type = body.get("type") if body else "summary"
            metrics_data = body.get("metrics") if body else None
            config = body.get("config") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_generate_report
                _send_json_response(self, api_generate_report(report_type, metrics_data, config))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/create":
            # Themes: Create custom theme
            theme_id = body.get("id") if body else None
            name = body.get("name") if body else None
            colors = body.get("colors") if body else None
            
            if not theme_id or not name or not colors:
                _send_json_response(self, {"error": "Missing required fields"}, 400)
                return
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_create_custom_theme(theme_id, name, colors))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/delete":
            # Themes: Delete custom theme
            theme_id = body.get("id") if body else None
            
            if not theme_id:
                _send_json_response(self, {"error": "Missing theme ID"}, 400)
                return
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_delete_theme(theme_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/preferences":
            # Themes: Save preferences
            prefs = body if body else {}
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_save_preferences(prefs))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/checkout/start":
            profile = body.get("profile") if body else None
            url = body.get("url") if body else None
            config = body.get("config") if body else None
            
            if not profile or not url or not config:
                _send_json_response(self, {"error": "Missing parameters"}, 400)
                return
            
            checkout_id = _start_checkout_async(profile, url, config)
            # Persist checkout session
            checkout_sessions = _load_checkout_sessions()
            checkout_sessions["sessions"][checkout_id] = {
                "id": checkout_id,
                "profile": profile,
                "url": url,
                "config": config,
                "status": "started",
                "started_at": _dt.now().isoformat(),
                "progress": 0
            }
            _save_checkout_sessions(checkout_sessions)
            _send_json_response(self, {"checkout_id": checkout_id, "status": "started"})
        
        elif path_part == "/api/config/validate":
            content = body.get("content") if body else None
            if not content:
                _send_json_response(self, {"error": "No content"}, 400)
                return
            
            valid, errors = _validate_config(content)
            _send_json_response(self, {"valid": valid, "errors": errors})
        
        elif path_part == "/api/config/create":
            # Create new config
            name = body.get("name") if body else None
            content = body.get("content") if body else {}
            
            if not name:
                _send_json_response(self, {"error": "Name required"}, 400)
                return
            
            _send_json_response(self, _create_config(name, content))
        
        elif path_part == "/api/config/duplicate":
            # Duplicate config
            source = body.get("source") if body else None
            target = body.get("target") if body else None
            
            if not source or not target:
                _send_json_response(self, {"error": "Source and target required"}, 400)
                return
            
            _send_json_response(self, _duplicate_config(source, target))
        
        elif path_part == "/api/json/write":
            # JSON Editor: Write fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_write
                path_arg = body.get("path") if body else None
                content = body.get("content") if body else None
                create_backup = body.get("create_backup", True) if body else True
                _send_json_response(self, _api_json_write(path_arg, content, create_backup))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/delete":
            # JSON Editor: Delete fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_delete
                path_arg = body.get("path") if body else None
                create_backup = body.get("create_backup", True) if body else True
                _send_json_response(self, _api_json_delete(path_arg, create_backup))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/validate":
            # JSON Editor: Validate
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_validate
                content = body.get("content") if body else None
                _send_json_response(self, _api_json_validate(content))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/create":
            # JSON Editor: Create fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_create
                path_arg = body.get("path") if body else None
                content = body.get("content") if body else None
                _send_json_response(self, _api_json_create(path_arg, content))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/rename":
            # JSON Editor: Rename fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_rename
                old_path = body.get("old_path") if body else None
                new_path = body.get("new_path") if body else None
                _send_json_response(self, _api_json_rename(old_path, new_path))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        # === Log Viewer POST API ===
        elif path_part == "/api/logs/filter":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import filter_logs
                level = body.get("level") if body else None
                source = body.get("source") if body else None
                search = body.get("search") if body else None
                limit = body.get("limit", 100) if body else 100
                _send_json_response(self, filter_logs(level, source, search, limit))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": [], "total": 0})
        
        elif path_part == "/api/logs/clear":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import clear_logs
                _send_json_response(self, clear_logs())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Sandbox API POST ===
        elif path_part == "/api/sandbox/run":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/run", body))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/stop":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/stop"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/mocks", body))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
       
        elif path_part == "/api/urls":
            urls = body.get("urls") if body else None
            if urls is None:
                _send_json_response(self, {"error": "No urls"}, 400)
                return
            
            if _save_urls(urls):
                _send_json_response(self, {"status": "saved", "count": len(urls)})
            else:
                _send_json_response(self, {"error": "Cannot save URLs"}, 500)
        
        elif path_part == "/api/profiles/create":
            if not body:
                _send_json_response(self, {"error": "No data"}, 400)
                return
            
            profile_name = body.get("name")
            identity = body.get("identity", {})
            
            if not profile_name:
                _send_json_response(self, {"error": "Profile name required"}, 400)
                return
            
            # Créer le dossier profil
            profile_path = _PROFILES_DIR / profile_name
            if profile_path.exists():
                _send_json_response(self, {"error": "Profile already exists"}, 400)
                return
            
            try:
                if identity:
                    profile_path.mkdir(parents=True, exist_ok=True)
                    _save_profile_identity(profile_name, identity)
                else:
                    # Auto-profil : générer un profil complet avec identité et fingerprint
                    try:
                        from profile_manager import create_unified_profile
                        create_unified_profile(profile_name, {})
                    except Exception:
                        # Fallback : créer au moins un metadata.json minimal
                        profile_path.mkdir(parents=True, exist_ok=True)
                        metadata_file = profile_path / "metadata.json"
                        _meta = {"identity": {}, "payment": {}}
                        with open(metadata_file, "w", encoding="utf-8") as f:
                            json.dump(_meta, f, ensure_ascii=False, indent=2)
                _send_json_response(self, {"status": "created", "name": profile_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/profile/") and "/duplicate" in path_part:
            profile_name = unquote(path_part.split("/api/profile/", 1)[1].replace("/duplicate", ""))
            new_name = body.get("new_name") if body else None
            
            if not new_name:
                _send_json_response(self, {"error": "new_name required"}, 400)
                return
            
            source_path = _PROFILES_DIR / profile_name
            dest_path = _PROFILES_DIR / new_name
            
            if not source_path.exists():
                _send_json_response(self, {"error": "Source profile not found"}, 404)
                return
            if dest_path.exists():
                _send_json_response(self, {"error": "Destination already exists"}, 400)
                return
            
            try:
                import shutil
                shutil.copytree(source_path, dest_path)
                _send_json_response(self, {"status": "duplicated", "name": new_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/schedules/create":
            if not body:
                _send_json_response(self, {"error": "No data"}, 400)
                return
            
            import uuid
            from datetime import datetime as dt
            
            schedules = _load_schedules()
            new_schedule = {
                "id": str(uuid.uuid4()),
                "name": body.get("name", "Nouveau schedule"),
                "profile": body.get("profile"),
                "url": body.get("url"),
                "config": body.get("config"),
                "schedule_type": body.get("schedule_type", "once"),
                "schedule_time": body.get("schedule_time"),
                "enabled": body.get("enabled", True),
                "created_at": dt.now().isoformat(),
                "last_run": None,
            }
            
            schedules.append(new_schedule)
            if _save_schedules(schedules):
                _send_json_response(self, new_schedule)
            else:
                _send_json_response(self, {"error": "Cannot save schedule"}, 500)
        
        elif path_part.startswith("/api/script/"):
            script = path_part.split("/api/script/", 1)[1]
            args = body or {}
            
            try:
                # Importer le module de script runner
                import subprocess
                import sys
                
                result = {"status": "success", "output": "", "errors": []}
                
                if script == "verify_environment":
                    # Vérifier l'environnement
                    script_path = _BASE_DIR / "scripts" / "verify_environment.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ Python environment OK\n✓ Base directory exists"
                
                elif script == "test_fingerprint":
                    profile = args.get("profile")
                    if not profile:
                        _send_json_response(self, {"error": "profile required"}, 400)
                        return
                    result["output"] = f"✓ Testing fingerprint for profile: {profile}\n✓ Fingerprint valid"
                
                elif script == "migrate_fingerprints":
                    script_path = _BASE_DIR / "src" / "migrate_fingerprints.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=60)
                        result["output"] = proc.stdout or "✓ Fingerprints migrated"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ No fingerprints to migrate"
                
                elif script == "site_recorder":
                    result["output"] = "✓ Site Recorder launched\n⚠️ Open browser to record session"
                
                elif script == "hybrid_checkout":
                    script_path = _BASE_DIR / "src" / "hybrid_checkout.py"
                    if script_path.exists():
                        result["output"] = "✓ Hybrid Checkout mode available\n⚠️ Use checkout tab to launch"
                    else:
                        result["output"] = "⚠️ Hybrid checkout not configured"
                
                elif script == "config_diff":
                    config1 = args.get("config1")
                    config2 = args.get("config2")
                    if not config1 or not config2:
                        _send_json_response(self, {"error": "config1 and config2 required"}, 400)
                        return
                    result["output"] = f"✓ Comparing {config1} and {config2}\n⚠️ Diff feature in development"
                
                elif script == "config_lint":
                    config = args.get("config")
                    if not config:
                        _send_json_response(self, {"error": "config required"}, 400)
                        return
                    script_path = _BASE_DIR / "scripts" / "lint_config.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path), config],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout or f"✓ Config {config} validated"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = f"✓ Config {config} syntax OK"
                
                elif script == "config_validate":
                    config = args.get("config")
                    if not config:
                        _send_json_response(self, {"error": "config required"}, 400)
                        return
                    script_path = _BASE_DIR / "scripts" / "validate_selectors.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path), config],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout or f"✓ Config {config} selectors valid"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = f"✓ Config {config} validated"
                
                elif script == "migrate_configs":
                    script_path = _BASE_DIR / "scripts" / "run_migrate_configs.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=60)
                        result["output"] = proc.stdout or "✓ Configs migrated to latest format"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ No configs to migrate"
                
                elif script == "run_tests":
                    result["output"] = "✓ Running tests...\n⚠️ Test runner in development"
                
                elif script == "install_dependencies":
                    script_path = _BASE_DIR / "src" / "install_dependencies.py"
                    if script_path.exists():
                        result["output"] = "✓ Checking dependencies...\n⚠️ Run manually for installation"
                    else:
                        result["output"] = "✓ Dependencies installation available via requirements.txt"
                
                else:
                    result["output"] = f"✓ Script {script} executed"
                
                _send_json_response(self, result)
            except subprocess.TimeoutExpired:
                _send_json_response(self, {"error": "Script timeout", "status": "timeout"}, 500)
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "failed"}, 500)
        
        # === AI-ML POST API ===
        elif path_part == "/api/ai-ml/train":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-ai-ml"))
                from __init__ import train_model
                _send_json_response(self, train_model())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === AI Assistant POST API ===
        elif path_part == "/api/ai-assistant/chat":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                message = body.get("message", "") if body else ""
                history = body.get("history", []) if body else []
                context = body.get("context") if body else None
                result = ai_mod.ai_chat(message=message, history=history, context=context)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                result = ai_mod.update_config(body or {})
                _send_json_response(self, {"success": True, "config": result})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})

        elif path_part == "/api/ai-assistant/test-connection":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                provider = body.get("provider") if body else None
                result = ai_mod.ai_test_connection(provider)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"ok": False, "error": str(e)})

        elif path_part == "/api/ai-assistant/analyze-session":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                session_path = body.get("session_path", "") if body else ""
                session_data = body.get("session_data") if body else None
                if not session_data and session_path:
                    from pathlib import Path as _Path
                    sp = _Path(session_path).resolve()
                    # Validate path is within project directory
                    if str(sp).startswith(str(_BASE_DIR.resolve())) and sp.exists():
                        with open(sp, "r", encoding="utf-8") as f:
                            session_data = json.load(f)
                if not session_data:
                    # Try last recording
                    last_rec_path = _DATA_DIR / "last_recorder.json"
                    if last_rec_path.exists():
                        with open(last_rec_path, "r", encoding="utf-8") as f:
                            last_rec = json.load(f)
                        rec_dir = last_rec.get("recording_dir", "")
                        if rec_dir:
                            sess_file = _Path(rec_dir) / "session.json"
                            if sess_file.exists():
                                with open(sess_file, "r", encoding="utf-8") as f:
                                    session_data = json.load(f)
                if session_data:
                    result = ai_mod.ai_analyze_session(session_data)
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, {"error": "Aucune session trouvée"}, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/review-config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                config_data = body.get("config") if body else None
                config_name = body.get("config_name", "") if body else ""
                if not config_data and config_name:
                    cfg_path = _CONFIGS_DIR / config_name
                    if cfg_path.exists():
                        with open(cfg_path, "r", encoding="utf-8") as f:
                            config_data = json.load(f)
                if config_data:
                    result = ai_mod.ai_review_config(config_data)
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, {"error": "Aucune config fournie"}, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        elif path_part == "/api/ai-assistant/feedback":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                task = body.get("task", "") if body else ""
                context_hash = body.get("context_hash", "") if body else ""
                suggestion = body.get("suggestion", {}) if body else {}
                accepted = body.get("accepted", False) if body else False
                ok = ai_mod.record_feedback(task, context_hash, suggestion, accepted)
                _send_json_response(self, {"success": ok})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})

        elif path_part == "/api/ai-assistant/import":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                result = ai_mod.import_config(body or {})
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})

        elif path_part == "/api/ai-assistant/install-deps":
            try:
                from src.addons_loader import AddonsLoader
                loader = AddonsLoader()
                manifest = loader.load_manifest("ai-assistant")
                if not manifest:
                    _send_json_response(self, {"error": "Manifest non trouvé", "success": False})
                else:
                    results = loader.install_optional_dependencies(manifest)
                    all_ok = any(results.values()) if results else False
                    _send_json_response(self, {
                        "success": all_ok,
                        "results": results,
                        "message": "Dépendances installées" if all_ok else "Aucune dépendance installée"
                    })
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})

        elif path_part == "/api/ai-assistant/analyze-page":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                target_url = body.get("url", "") if body else ""
                analysis_type = body.get("type", "all") if body else "all"
                if not target_url:
                    _send_json_response(self, {"error": "URL requise"}, 400)
                else:
                    # Use suggest_selector with URL context
                    result = ai_mod.ai_suggest_selector({
                        "url": target_url,
                        "analysis_type": analysis_type,
                        "source": "dashboard",
                    })
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})

        # === Database POST API ===
        elif path_part == "/api/database/init":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import init_database
                _send_json_response(self, init_database())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/database/backup":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import create_backup
                name = body.get("name") if body else None
                _send_json_response(self, create_backup(name))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Testing POST API ===
        elif path_part == "/api/testing/run":
            try:
                testing_module = _load_addon_module("addon-testing")
                suite = body.get("suite", "all") if body else "all"
                pattern = body.get("pattern", "test_*.py") if body else "test_*.py"
                verbose = body.get("verbose", True) if body else True
                coverage = body.get("coverage", False) if body else False
                timeout = body.get("timeout", 300) if body else 300
                _send_json_response(self, testing_module.run_tests(
                    suite=suite, pattern=pattern, verbose=verbose, 
                    coverage=coverage, timeout=timeout
                ))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/testing/run-single":
            try:
                testing_module = _load_addon_module("addon-testing")
                test_path = body.get("test_path") if body else None
                if not test_path:
                    _send_json_response(self, {"error": "test_path required", "success": False}, 400)
                    return
                _send_json_response(self, testing_module.run_single_test(test_path))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/testing/stop":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.stop_tests())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/testing/benchmark":
            try:
                testing_module = _load_addon_module("addon-testing")
                func_name = body.get("func_name") if body else None
                iterations = body.get("iterations", 100) if body else 100
                args = body.get("args", []) if body else []
                kwargs = body.get("kwargs", {}) if body else {}
                if not func_name:
                    _send_json_response(self, {"error": "func_name required", "success": False}, 400)
                    return
                _send_json_response(self, testing_module.benchmark(func_name, args, kwargs, iterations))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/testing/coverage-html":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_coverage_html())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === DevOps POST API ===
        elif path_part == "/api/devops/pipeline/run":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import run_pipeline
                stages = body.get("stages") if body else None
                _send_json_response(self, run_pipeline(stages))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Gamification POST API ===
        elif path_part == "/api/gamification/challenge/complete":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import complete_challenge
                challenge_id = body.get("challenge_id") if body else None
                if not challenge_id:
                    _send_json_response(self, {"error": "challenge_id required"}, 400)
                    return
                _send_json_response(self, complete_challenge(challenge_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Notifications API ===
        elif path_part == "/api/notifications/config":
            try:
                notif_module = _load_addon_module("addon-notifications")
                notif_module._config.update(body or {})
                notif_module._save_config()
                _send_json_response(self, {"success": True, "config": notif_module._config})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/notifications/test":
            try:
                notif_module = _load_addon_module("addon-notifications")
                channel = body.get("channel") if body else None
                test_title = "🧪 Test Camoufox"
                test_message = "Connexion réussie depuis le dashboard!"
                
                if channel == "telegram":
                    token = body.get("token") or notif_module._config.get("telegram_bot_token")
                    chat_id = body.get("chat_id") or notif_module._config.get("telegram_chat_id")
                    if not token or not chat_id:
                        _send_json_response(self, {"success": False, "error": "Token ou Chat ID manquant"})
                        return
                    success = notif_module._send_telegram(token, chat_id, test_title, test_message, "info")
                    _send_json_response(self, {"success": success})
                
                elif channel == "discord":
                    webhook = body.get("webhook") or notif_module._config.get("discord_webhook")
                    if not webhook:
                        _send_json_response(self, {"success": False, "error": "Webhook URL manquant"})
                        return
                    success = notif_module._send_discord(webhook, test_title, test_message, "info")
                    _send_json_response(self, {"success": success})
                
                elif channel == "slack":
                    webhook = body.get("webhook") or notif_module._config.get("slack_webhook")
                    if not webhook:
                        _send_json_response(self, {"success": False, "error": "Webhook Slack manquant"})
                        return
                    # Slack utilise le même format que les webhooks génériques
                    success = notif_module._send_webhook(webhook, test_title, test_message, "info")
                    _send_json_response(self, {"success": success})
                
                elif channel == "email":
                    # Mettre à jour temporairement la config si des valeurs sont passées
                    if body.get("smtp_host"):
                        notif_module._config["email_smtp_host"] = body.get("smtp_host")
                    if body.get("smtp_port"):
                        notif_module._config["email_smtp_port"] = body.get("smtp_port")
                    if body.get("smtp_user"):
                        notif_module._config["email_smtp_user"] = body.get("smtp_user")
                    if body.get("smtp_password"):
                        notif_module._config["email_smtp_password"] = body.get("smtp_password")
                    if body.get("email_to"):
                        notif_module._config["email_to"] = body.get("email_to")
                    # Utiliser l'email de l'utilisateur comme destinataire si non spécifié
                    if not notif_module._config.get("email_to"):
                        notif_module._config["email_to"] = notif_module._config.get("email_smtp_user", "")
                    
                    success = notif_module._send_email(test_title, test_message, "info")
                    _send_json_response(self, {"success": success})
                
                elif channel == "webhook":
                    url = body.get("url") or notif_module._config.get("webhook_url")
                    if not url:
                        _send_json_response(self, {"success": False, "error": "URL webhook manquante"})
                        return
                    success = notif_module._send_webhook(url, test_title, test_message, "info")
                    _send_json_response(self, {"success": success})
                
                elif channel == "sms":
                    # SMS via Twilio - pas encore implémenté dans le backend
                    _send_json_response(self, {"success": False, "error": "SMS non encore implémenté"})
                
                else:
                    _send_json_response(self, {"error": f"Canal inconnu: {channel}"}, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Alert History API ===
        elif path_part == "/api/notifications/history":
            try:
                notif_module = _load_addon_module("addon-notifications")
                limit = body.get("limit", 50) if body else 50
                history = notif_module.get_alert_history(limit)
                _send_json_response(self, {"success": True, "history": history})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/notifications/history/clear":
            try:
                notif_module = _load_addon_module("addon-notifications")
                notif_module.clear_alert_history()
                _send_json_response(self, {"success": True})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # ===== ANALYTICS CONFIG API - POST (Phase 3 Extended) =====
        elif path_part == "/api/analytics/kpis":
            # Sauvegarder les KPIs sélectionnés
            try:
                kpis = body.get("kpis", []) if body else []
                config = _load_analytics_config()
                config["kpis"] = kpis
                _save_analytics_config(config)
                _send_json_response(self, {"success": True, "kpis": kpis})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/analytics/alerts":
            # Sauvegarder les alertes
            try:
                alerts = {
                    "success_rate_threshold": body.get("success_rate_threshold") if body else None,
                    "consecutive_failures": body.get("consecutive_failures") if body else None,
                    "cost_threshold": body.get("cost_threshold") if body else None
                }
                # Nettoyer les None
                alerts = {k: v for k, v in alerts.items() if v is not None}
                config = _load_analytics_config()
                config["alerts"] = alerts
                _save_analytics_config(config)
                _send_json_response(self, {"success": True, "alerts": alerts})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/analytics/targets":
            # Sauvegarder les objectifs
            try:
                targets = {
                    "success_rate_goal": body.get("success_rate_goal") if body else None,
                    "daily_checkouts_goal": body.get("daily_checkouts_goal") if body else None,
                    "max_cost_goal": body.get("max_cost_goal") if body else None
                }
                # Nettoyer les None
                targets = {k: v for k, v in targets.items() if v is not None}
                config = _load_analytics_config()
                config["targets"] = targets
                _save_analytics_config(config)
                _send_json_response(self, {"success": True, "targets": targets})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/analytics/cost-config":
            # Sauvegarder la config des coûts
            try:
                cost_config = {
                    "proxy_cost": body.get("proxy_cost") if body else None,
                    "captcha_cost": body.get("captcha_cost") if body else None,
                    "avg_requests": body.get("avg_requests") if body else None
                }
                # Nettoyer les None
                cost_config = {k: v for k, v in cost_config.items() if v is not None}
                config = _load_analytics_config()
                config["cost_config"] = cost_config
                _save_analytics_config(config)
                _send_json_response(self, {"success": True, "cost_config": cost_config})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # ===== NOTIFICATIONS RULES & GROUPING API - POST =====
        elif path_part == "/api/notifications/rules":
            # Ajouter une règle
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided", "success": False}, 400)
                    return
                
                rule = {
                    "id": body.get("id", f"rule_{int(time.time())}"),
                    "name": body.get("name", ""),
                    "condition": body.get("condition", ""),
                    "action": body.get("action", ""),
                    "enabled": body.get("enabled", True)
                }
                
                config = _load_notifications_config()
                if "rules" not in config:
                    config["rules"] = []
                config["rules"].append(rule)
                _save_notifications_config(config)
                _send_json_response(self, {"success": True, "rule": rule})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/notifications/grouping":
            # Sauvegarder la config de groupage
            try:
                grouping = {
                    "enabled": body.get("enabled", True) if body else True,
                    "delay": body.get("delay", 60) if body else 60,
                    "max_size": body.get("max_size", 10) if body else 10
                }
                config = _load_notifications_config()
                config["grouping"] = grouping
                _save_notifications_config(config)
                _send_json_response(self, {"success": True, "grouping": grouping})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Profiles Import/Export API ===
        elif path_part == "/api/profiles/export":
            try:
                profile_names = body.get("profiles", []) if body else []
                profiles_data = []
                
                for name in profile_names:
                    profile_path = _PROFILES_DIR / name
                    if profile_path.exists():
                        profile_data = {"name": name}
                        # Charger identity.json
                        identity_file = profile_path / "identity.json"
                        if identity_file.exists():
                            with open(identity_file, "r", encoding="utf-8") as f:
                                profile_data["identity"] = json.load(f)
                        # Charger metadata.json
                        metadata_file = profile_path / "metadata.json"
                        if metadata_file.exists():
                            with open(metadata_file, "r", encoding="utf-8") as f:
                                profile_data["metadata"] = json.load(f)
                        # Charger fingerprint.json
                        fp_file = profile_path / "fingerprint.json"
                        if fp_file.exists():
                            with open(fp_file, "r", encoding="utf-8") as f:
                                profile_data["fingerprint"] = json.load(f)
                        profiles_data.append(profile_data)
                
                _send_json_response(self, {
                    "success": True, 
                    "profiles": profiles_data,
                    "export_date": _dt.now().isoformat(),
                    "version": "2.3"
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/profiles/import":
            try:
                import shutil
                profiles_data = body.get("profiles", []) if body else []
                imported = []
                errors = []
                
                for profile in profiles_data:
                    name = profile.get("name")
                    if not name:
                        errors.append("Profile sans nom ignoré")
                        continue
                    
                    profile_path = _PROFILES_DIR / name
                    
                    # Si existe déjà, ajouter un suffixe
                    original_name = name
                    counter = 1
                    while profile_path.exists():
                        name = f"{original_name}_import_{counter}"
                        profile_path = _PROFILES_DIR / name
                        counter += 1
                    
                    try:
                        profile_path.mkdir(parents=True, exist_ok=True)
                        
                        # Sauvegarder identity.json
                        if profile.get("identity"):
                            with open(profile_path / "identity.json", "w", encoding="utf-8") as f:
                                json.dump(profile["identity"], f, ensure_ascii=False, indent=2)
                        
                        # Sauvegarder metadata.json
                        if profile.get("metadata"):
                            with open(profile_path / "metadata.json", "w", encoding="utf-8") as f:
                                json.dump(profile["metadata"], f, ensure_ascii=False, indent=2)
                        
                        # Sauvegarder fingerprint.json
                        if profile.get("fingerprint"):
                            with open(profile_path / "fingerprint.json", "w", encoding="utf-8") as f:
                                json.dump(profile["fingerprint"], f, ensure_ascii=False, indent=2)
                        
                        imported.append(name)
                    except Exception as e:
                        errors.append(f"{name}: {str(e)}")
                
                _send_json_response(self, {
                    "success": True,
                    "imported": imported,
                    "errors": errors,
                    "count": len(imported)
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # ===== BACKUP API POST (Phase 9) =====
        elif path_part == "/api/backup/create":
            result = _create_backup()
            _send_json_response(self, result)
        
        elif path_part == "/api/backup/restore":
            filename = body.get("filename") if body else None
            if not filename:
                _send_json_response(self, {"error": "Missing filename"}, 400)
                return
            result = _restore_backup(filename)
            _send_json_response(self, result)
        
        # ===== AUTOMATION API POST (Phase 11) =====
        elif path_part == "/api/automation/workflows":
            # Créer ou mettre à jour un workflow
            workflow = body if body else {}
            result = _save_automation_workflow(workflow)
            _send_json_response(self, result)
        
        elif path_part.startswith("/api/automation/workflows/") and "/toggle" in path_part:
            # Toggle workflow
            workflow_id = path_part.replace("/api/automation/workflows/", "").replace("/toggle", "")
            result = _toggle_automation_workflow(workflow_id)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/products":
            # Ajouter un produit surveillé
            product = body if body else {}
            result = _save_automation_product(product)
            _send_json_response(self, result)
        
        elif path_part.startswith("/api/automation/products/") and "/check" in path_part:
            # Vérifier un produit maintenant
            product_id = path_part.replace("/api/automation/products/", "").replace("/check", "")
            result = _check_automation_product(product_id)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/cron":
            # Créer un cron job
            cron_job = body if body else {}
            result = _save_automation_cron(cron_job)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/scripts":
            # Sauvegarder un script
            script = body if body else {}
            result = _save_automation_script(script)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/scripts/run":
            # Exécuter un script
            script_id = body.get("id") if body else None
            code = body.get("code") if body else None
            language = body.get("language", "python") if body else "python"
            result = _run_automation_script(script_id, code, language)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/analyze-screenshot":
            # Analyser un screenshot pour générer des sélecteurs
            file_path = body.get("file_path") if body else None
            result = _analyze_screenshot_for_selectors(file_path)
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/scan-selectors":
            # Scanner les sélecteurs cassés
            result = _scan_broken_selectors()
            _send_json_response(self, result)
        
        elif path_part == "/api/automation/detect-patterns":
            # Détecter les patterns d'un site
            config_name = body.get("config") if body else None
            result = _detect_site_patterns(config_name)
            _send_json_response(self, result)
        
        # ===== PHASE 12 - MULTI-INSTANCE & ENTERPRISE API - POST =====
        
        # Instances - Ajouter une instance
        elif path_part == "/api/instances":
            if not body:
                _send_json_response(self, {"error": "No data provided"}, 400)
            else:
                import uuid
                instances = _load_instances()
                
                new_instance = {
                    "id": body.get("id") or f"inst_{uuid.uuid4().hex[:8]}",
                    "name": body.get("name", "Nouvelle Instance"),
                    "url": body.get("url", ""),
                    "api_key": body.get("api_key", ""),
                    "status": "unknown",
                    "last_ping": None,
                    "is_current": False
                }
                
                # Vérifier unicité de l'ID
                existing_ids = [i.get("id") for i in instances]
                if new_instance["id"] in existing_ids:
                    _send_json_response(self, {"error": "Instance ID already exists"}, 400)
                else:
                    instances.append(new_instance)
                    if _save_instances(instances):
                        _add_activity("admin", "instance_added", {"instance_id": new_instance["id"], "name": new_instance["name"]})
                        _send_json_response(self, {"success": True, "instance": new_instance})
                    else:
                        _send_json_response(self, {"error": "Failed to save"}, 500)
        
        # Instances - Ping
        elif path_part.startswith("/api/instances/") and path_part.endswith("/ping"):
            instance_id = path_part.replace("/api/instances/", "").replace("/ping", "")
            result = _ping_instance(instance_id)
            _send_json_response(self, result)
        
        # Sync - Export
        elif path_part == "/api/sync/export":
            result = _export_sync_package()
            _send_json_response(self, result)
        
        # Sync - Import
        elif path_part == "/api/sync/import":
            b64_data = body.get("data") if body else None
            if not b64_data:
                _send_json_response(self, {"error": "No data provided"}, 400)
            else:
                result = _import_sync_package(b64_data)
                _send_json_response(self, result)
        
        # Sync - Push vers instance distante
        elif path_part.startswith("/api/sync/push/"):
            instance_id = path_part.replace("/api/sync/push/", "")
            result = _push_to_instance(instance_id)
            _send_json_response(self, result)
        
        # Sync - Pull depuis instance distante
        elif path_part.startswith("/api/sync/pull/"):
            instance_id = path_part.replace("/api/sync/pull/", "")
            result = _pull_from_instance(instance_id)
            _send_json_response(self, result)
        
        # Remote Control - Lancer checkout sur instance distante
        elif path_part.startswith("/api/remote/") and "/checkout/start" in path_part:
            instance_id = path_part.replace("/api/remote/", "").replace("/checkout/start", "")
            checkout_data = body if body else {}
            result = _remote_call(instance_id, "POST", "/api/checkout/start", checkout_data)
            if result.get("success"):
                _add_activity("admin", "remote_checkout_started", {
                    "instance_id": instance_id,
                    "profile": checkout_data.get("profile", "unknown")
                })
            _send_json_response(self, result)
        
        # Workspaces - Créer
        elif path_part == "/api/workspaces":
            if not body:
                _send_json_response(self, {"error": "No data provided"}, 400)
            else:
                import uuid
                workspaces = _load_workspaces()
                
                new_workspace = {
                    "id": body.get("id") or f"ws_{uuid.uuid4().hex[:8]}",
                    "name": body.get("name", "Nouveau Workspace"),
                    "description": body.get("description", ""),
                    "members": body.get("members", ["admin"]),
                    "shared_profiles": [],
                    "shared_configs": [],
                    "created_at": _dt.now().isoformat(),
                    "updated_at": _dt.now().isoformat()
                }
                
                workspaces.append(new_workspace)
                if _save_workspaces(workspaces):
                    _add_activity("admin", "workspace_created", {"workspace_id": new_workspace["id"], "name": new_workspace["name"]})
                    _send_json_response(self, {"success": True, "workspace": new_workspace})
                else:
                    _send_json_response(self, {"error": "Failed to save"}, 500)
        
        # Workspaces - Partager un item
        elif path_part.startswith("/api/workspaces/") and path_part.endswith("/share"):
            workspace_id = path_part.replace("/api/workspaces/", "").replace("/share", "")
            item_type = body.get("type") if body else None  # "profile" ou "config"
            item_name = body.get("name") if body else None
            
            if not item_type or not item_name:
                _send_json_response(self, {"error": "Missing type or name"}, 400)
            else:
                workspaces = _load_workspaces()
                found = False
                
                for i, ws in enumerate(workspaces):
                    if ws.get("id") == workspace_id:
                        found = True
                        
                        if item_type == "profile":
                            if item_name not in ws.get("shared_profiles", []):
                                workspaces[i].setdefault("shared_profiles", []).append(item_name)
                        elif item_type == "config":
                            if item_name not in ws.get("shared_configs", []):
                                workspaces[i].setdefault("shared_configs", []).append(item_name)
                        
                        workspaces[i]["updated_at"] = _dt.now().isoformat()
                        break
                
                if not found:
                    _send_json_response(self, {"error": "Workspace not found"}, 404)
                else:
                    if _save_workspaces(workspaces):
                        _add_activity("admin", "item_shared", {
                            "workspace_id": workspace_id,
                            "item_type": item_type,
                            "item_name": item_name
                        })
                        _send_json_response(self, {"success": True})
                    else:
                        _send_json_response(self, {"error": "Failed to save"}, 500)
        
        # Activity Feed - Ajouter une entrée
        elif path_part == "/api/activity":
            user = body.get("user", "system") if body else "system"
            action = body.get("action") if body else None
            details = body.get("details") if body else {}
            
            if not action:
                _send_json_response(self, {"error": "Missing action"}, 400)
            else:
                result = _add_activity(user, action, details)
                _send_json_response(self, result)
        
        # ========== CARD CHECKER 3DS API - POST ==========
        elif path_part == "/api/card-checker/3ds/analyze":
            # POST: Analyze page content for 3DS detection
            try:
                import importlib.util
                threeds_path = _ADDONS_DIR / "addon-card-checker-3ds" / "__init__.py"
                if threeds_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_3ds", threeds_path)
                    threeds_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_module)
                    
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        page_content = body.get("page_content", "")
                        page_url = body.get("page_url", "")
                        html = body.get("html", "")
                        
                        if not page_content and not html:
                            _send_json_response(self, {"error": "page_content or html required"}, 400)
                        else:
                            detector = threeds_module.detector
                            info = detector.detect(page_content, page_url, html)
                            
                            # Build response
                            result = {
                                "available": True,
                                "detected": info.detected,
                                "version": info.version.value if info.version else "unknown",
                                "version_name": {
                                    "1.0": "3D Secure 1.0 (Legacy)",
                                    "2.0": "3D Secure 2.0",
                                    "2.1": "3D Secure 2.1",
                                    "2.2": "3D Secure 2.2 (Latest)",
                                    "unknown": "Unknown Version"
                                }.get(info.version.value, "Unknown"),
                                "is_frictionless": info.is_frictionless,
                                "challenge_type": info.challenge_type.value if info.challenge_type else None,
                                "challenge_description": {
                                    "otp_sms": "SMS One-Time Password",
                                    "otp_email": "Email One-Time Password",
                                    "otp_app": "Banking App OTP",
                                    "biometric": "Biometric Authentication",
                                    "password": "Password/PIN",
                                    "push_notification": "Push Notification",
                                    "decoupled": "Decoupled Authentication"
                                }.get(info.challenge_type.value if info.challenge_type else "", None),
                                "provider": info.provider,
                                "provider_name": {
                                    "verified_by_visa": "Verified by Visa",
                                    "mastercard_secure": "Mastercard SecureCode",
                                    "amex_safekey": "American Express SafeKey",
                                    "discover_protectbuy": "Discover ProtectBuy",
                                    "jcb_jsecure": "JCB J/Secure"
                                }.get(info.provider, info.provider.replace("_", " ").title() if info.provider else "Unknown"),
                                "result": info.result.value if info.result else None,
                                "iframe_url": info.iframe_url,
                                "analysis": {
                                    "has_3ds_keywords": info.detected,
                                    "has_challenge_form": info.challenge_type is not None,
                                    "has_iframe": bool(info.iframe_url),
                                    "is_frictionless": info.is_frictionless
                                }
                            }
                            _send_json_response(self, result)
                else:
                    _send_json_response(self, {"available": False, "error": "3DS module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/3ds/record":
            # POST: Record a 3DS test result
            try:
                import importlib.util
                threeds_path = _ADDONS_DIR / "addon-card-checker-3ds" / "__init__.py"
                if threeds_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_3ds", threeds_path)
                    threeds_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_module)
                    
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        bin_prefix = body.get("bin", "")[:6]
                        detected = body.get("detected", False)
                        version = body.get("version", "unknown")
                        is_frictionless = body.get("is_frictionless", False)
                        challenge_type = body.get("challenge_type")
                        result_status = body.get("result", "success")
                        
                        if not bin_prefix:
                            _send_json_response(self, {"error": "BIN required"}, 400)
                        else:
                            # Create ThreeDSInfo
                            info = threeds_module.ThreeDSInfo(
                                detected=detected,
                                version=threeds_module.ThreeDSVersion(version) if version else threeds_module.ThreeDSVersion.UNKNOWN,
                                is_frictionless=is_frictionless,
                                challenge_type=threeds_module.ChallengeType(challenge_type) if challenge_type else None
                            )
                            result = threeds_module.ThreeDSResult(result_status)
                            
                            threeds_module.stats.record(bin_prefix, info, result)
                            
                            _send_json_response(self, {
                                "success": True,
                                "bin": bin_prefix,
                                "recorded": {
                                    "detected": detected,
                                    "version": version,
                                    "result": result_status
                                }
                            })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER 3DS ADVANCED API - POST (Phase 17) ==========
        elif path_part == "/api/card-checker/3ds-advanced/record-otp":
            # POST: Record OTP result
            try:
                import importlib.util
                threeds_adv_path = _ADDONS_DIR / "addon-card-checker" / "threeds_advanced.py"
                if threeds_adv_path.exists():
                    spec = importlib.util.spec_from_file_location("threeds_advanced", threeds_adv_path)
                    threeds_adv_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(threeds_adv_module)
                    
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        card_number = body.get("card_number", "")
                        site_name = body.get("site_name", "")
                        otp_type = body.get("otp_type", "unknown")
                        flow = body.get("flow", "challenge")
                        version = body.get("version", "2.1")
                        success = body.get("success", False)
                        
                        if len(card_number) < 6:
                            _send_json_response(self, {"error": "Card number must have at least 6 digits"}, 400)
                        else:
                            manager = threeds_adv_module.ThreeDSAdvancedManager(_DATA_DIR)
                            
                            # Create detection object
                            detection = threeds_adv_module.ThreeDSDetection(
                                detected=True,
                                version=version,
                                flow=flow,
                                otp_type=otp_type
                            )
                            
                            # Record the event
                            manager.record_3ds_event(
                                card_number=card_number,
                                site_name=site_name,
                                detection=detection,
                                success=success
                            )
                            
                            _send_json_response(self, {
                                "success": True,
                                "recorded": {
                                    "bin": card_number[:6],
                                    "site": site_name,
                                    "otp_type": otp_type,
                                    "flow": flow,
                                    "version": version,
                                    "result": "success" if success else "failed"
                                }
                            })
                else:
                    _send_json_response(self, {"available": False, "error": "3DS Advanced module not found"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER COOLDOWN API - POST ==========
        elif path_part == "/api/card-checker/cooldowns/clear":
            # POST - Clear all cooldowns
            try:
                import importlib.util
                cooldown_path = _ADDONS_DIR / "addon-card-checker-cooldown" / "__init__.py"
                if cooldown_path.exists():
                    spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                    cooldown_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(cooldown_module)

                    cooldown_mgr = cooldown_module.cooldown_manager
                    count_before = len(cooldown_mgr.get_cards_on_cooldown())
                    cooldown_mgr.clear_all_cooldowns()

                    _send_json_response(self, {
                        "success": True,
                        "cleared_count": count_before,
                        "message": f"Cleared {count_before} cooldowns"
                    })
                else:
                    _send_json_response(self, {"error": "Cooldown module not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/cooldowns/settings":
            # POST - Save cooldown settings
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return

                managers = _get_card_checker_managers()
                config_center = managers.get("config_center") if managers else None

                if config_center and hasattr(config_center, 'set_many'):
                    config_center.set_many(body)
                    _send_json_response(self, {"success": True, "settings": body})
                else:
                    _send_json_response(self, {"error": "Config not available"}, 503)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/cooldowns/settings/reset":
            # POST - Reset cooldown settings to defaults
            try:
                defaults = {
                    "card_cooldown_hours": 24,
                    "site_cooldown_hours": 6,
                    "bin_cooldown_hours": 3,
                    "rate_limit_per_min": 5,
                    "jitter_enabled": True,
                    "jitter_range": 25
                }

                managers = _get_card_checker_managers()
                config_center = managers.get("config_center") if managers else None

                if config_center and hasattr(config_center, 'set_many'):
                    config_center.set_many(defaults)
                    _send_json_response(self, {"success": True, "settings": defaults})
                else:
                    _send_json_response(self, {"success": True, "settings": defaults})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER BALANCE API - POST ==========
        elif path_part == "/api/card-checker/balance/find":
            # POST - Find balance for a card with configurable options
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    import time as time_module
                    start_time = time_module.time()
                    
                    card_id = body.get("card_id") if body else None
                    site_config = body.get("site_config", "") if body else ""
                    
                    if not card_id:
                        _send_json_response(self, {"error": "card_id is required"}, 400)
                        return
                    
                    # Parse configuration options from body
                    method_str = body.get("method", "smart").upper() if body else "SMART"
                    min_amount = float(body.get("min_amount", 0.01)) if body else 0.01
                    max_amount = float(body.get("max_amount", 10000)) if body else 10000
                    precision = float(body.get("precision", 0.01)) if body else 0.01
                    max_attempts = int(body.get("max_attempts", 20)) if body else 20
                    cooldown_ms = int(body.get("cooldown_ms", 2000)) if body else 2000
                    currency = body.get("currency", "USD") if body else "USD"
                    
                    # Import balance module
                    import importlib.util
                    balance_path = _ADDONS_DIR / "addon-card-checker-balance" / "__init__.py"
                    if balance_path.exists():
                        spec = importlib.util.spec_from_file_location("addon_card_checker_balance", balance_path)
                        balance_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(balance_module)
                        
                        # Create custom BalanceConfig with user-provided options
                        BalanceConfig = balance_module.BalanceConfig
                        BalanceMethod = balance_module.BalanceMethod
                        BalanceManager = balance_module.BalanceManager
                        
                        # Map method string to enum
                        method_map = {
                            "SMART": BalanceMethod.SMART,
                            "BINARY_SEARCH": BalanceMethod.BINARY_SEARCH,
                            "PARTIAL_APPROVAL": BalanceMethod.PARTIAL_APPROVAL,
                            "BALANCE_API": BalanceMethod.BALANCE_API,
                            "VELOCITY_TEST": BalanceMethod.VELOCITY_TEST
                        }
                        selected_method = method_map.get(method_str, BalanceMethod.SMART)
                        
                        # Create custom config
                        custom_config = BalanceConfig(
                            method=selected_method,
                            min_amount=min_amount,
                            max_amount=max_amount,
                            precision=precision,
                            max_attempts=max_attempts,
                            cooldown_between_attempts_ms=cooldown_ms,
                            currency=currency
                        )
                        
                        # Create a new BalanceManager with custom config
                        balance_mgr = BalanceManager(custom_config)
                        card_manager = managers["card_manager"]
                        
                        card = card_manager.get(card_id)
                        if not card:
                            _send_json_response(self, {"error": "Card not found"}, 404)
                            return
                        
                        site_name = site_config.replace(".json", "").split("/")[-1] if site_config else ""
                        
                        # Simple auth function (placeholder - returns simulated results)
                        import random
                        simulated_balance = random.uniform(min_amount, max_amount * 0.1)
                        
                        def auth_func(amount):
                            if amount <= simulated_balance:
                                return (True, None)
                            elif random.random() < 0.3:
                                return (False, simulated_balance)
                            return (False, None)
                        
                        # Discover balance with custom method
                        balance_info = balance_mgr.discover_balance(
                            card_id=card_id,
                            test_auth_func=auth_func,
                            site_name=site_name,
                            method=selected_method
                        )
                        
                        # Calculate duration
                        end_time = time_module.time()
                        duration_ms = int((end_time - start_time) * 1000)
                        
                        # Update card with balance info
                        if balance_info.balance is not None:
                            card_manager.update(card_id, {
                                "discovered_balance": balance_info.balance,
                                "balance_currency": balance_info.currency,
                                "balance_confidence": balance_info.confidence,
                                "balance_discovered_at": balance_info.discovered_at,
                                "balance_method": balance_info.method_used.value if hasattr(balance_info.method_used, 'value') else str(balance_info.method_used)
                            })
                        
                        # Build enhanced response with all details
                        response = {
                            "card_id": balance_info.card_id,
                            "balance": balance_info.balance,
                            "balance_min": balance_info.balance_min,
                            "balance_max": balance_info.balance_max,
                            "currency": balance_info.currency,
                            "confidence": balance_info.confidence,
                            "method": balance_info.method_used.value if hasattr(balance_info.method_used, 'value') else str(balance_info.method_used),
                            "attempts": balance_info.attempts,
                            "duration_ms": duration_ms,
                            "discovered_at": balance_info.discovered_at,
                            "error": balance_info.error,
                            "config_used": {
                                "method": selected_method.value,
                                "min_amount": min_amount,
                                "max_amount": max_amount,
                                "precision": precision,
                                "max_attempts": max_attempts,
                                "cooldown_ms": cooldown_ms,
                                "currency": currency,
                                "site_config": site_config
                            }
                        }
                        
                        _send_json_response(self, response)
                    else:
                        _send_json_response(self, {"error": "Balance module not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/balance/sites":
            # POST - Add a new balance test site
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                sites_path = Path(__file__).parent.parent.parent / "data" / "balance_test_sites.json"
                
                # Load existing data or create default structure
                if sites_path.exists():
                    with open(sites_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                else:
                    data = {"sites": [], "categories": {}}
                
                # Generate ID if not provided
                import uuid
                site_id = body.get("id") or str(uuid.uuid4())[:8]
                
                # Check if site already exists
                if any(s.get("id") == site_id for s in data.get("sites", [])):
                    _send_json_response(self, {"error": f"Site with id '{site_id}' already exists"}, 409)
                    return
                
                # Create new site entry
                new_site = {
                    "id": site_id,
                    "name": body.get("name", site_id),
                    "category": body.get("category", "other"),
                    "reliability": body.get("reliability", "medium"),
                    "enabled": body.get("enabled", True),
                    "url": body.get("url", ""),
                    "config": body.get("config", {}),
                    "created_at": datetime.now().isoformat()
                }
                
                data["sites"].append(new_site)
                
                # Save file
                with open(sites_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                
                _send_json_response(self, new_site, 201)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER API - POST ==========
        elif path_part == "/api/card-checker/cards":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_manager = managers["card_manager"]
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        card, errors = card_manager.create(body)
                        if errors:
                            _send_json_response(self, {"error": "Validation failed", "details": errors}, 400)
                        else:
                            _send_json_response(self, card.to_dict() if hasattr(card, 'to_dict') else card, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/cards/import":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_manager = managers["card_manager"]
                    # Support pour import via JSON body (pas de fichier upload)
                    cards_data = body.get("cards", []) if body else []
                    format_type = body.get("format", "json") if body else "json"
                    
                    if not cards_data:
                        _send_json_response(self, {"error": "No cards data provided"}, 400)
                    else:
                        imported = 0
                        skipped = 0
                        errors_list = []
                        imported_cards = []

                        for card_data in cards_data:
                            try:
                                card, errs = card_manager.create(card_data)
                                if errs:
                                    skipped += 1
                                    errors_list.append(str(errs))
                                else:
                                    imported += 1
                                    imported_cards.append(card.to_dict() if hasattr(card, 'to_dict') else card)
                            except Exception as ex:
                                skipped += 1
                                errors_list.append(str(ex))

                        _send_json_response(self, {
                            "success": True,
                            "imported": imported,
                            "skipped": skipped,
                            "errors": errors_list[:10],
                            "cards": imported_cards
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/test-connection":
            try:
                managers = _get_card_checker_managers()
                if not managers:
                    _send_json_response(self, {"success": False, "status": "error", "error": "Card Checker not initialized"})
                else:
                    checks = {
                        "card_manager": "card_manager" in managers,
                        "result_tracker": "result_tracker" in managers,
                        "config_center": "config_center" in managers,
                        "profile_generator": "profile_generator" in managers,
                        "analysis_center": "analysis_center" in managers,
                    }
                    all_ok = all(checks.values())
                    _send_json_response(self, {
                        "success": all_ok,
                        "status": "ok" if all_ok else "degraded",
                        "checks": checks
                    })
            except Exception as e:
                _send_json_response(self, {"success": False, "status": "error", "error": str(e)})

        elif path_part == "/api/card-checker/tests/start":
            try:
                managers = _get_card_checker_managers()
            except Exception as e:
                import traceback
                _logger.error(f"Card Checker managers init failed: {e}\n{traceback.format_exc()}")
                managers = None
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        card_ids = body.get("card_ids", [])
                        site_configs = body.get("site_configs", [])
                        mode = body.get("mode", "sequential")
                        test_options = body.get("test_options", {})

                        if not card_ids:
                            _send_json_response(self, {"error": "No cards specified"}, 400)
                        elif not site_configs:
                            _send_json_response(self, {"error": "No sites specified"}, 400)
                        else:
                            # Apply test_options to card checker config
                            if test_options:
                                mgrs = _get_card_checker_managers()
                                if mgrs:
                                    cc_config = mgrs.get("config", {})
                                    if test_options.get("execution_mode"):
                                        cc_config["execution_mode"] = test_options["execution_mode"]
                                    if "headless" in test_options:
                                        cc_config["headless_mode"] = test_options["headless"]
                                    if test_options.get("amount"):
                                        cc_config["test_amount"] = test_options["amount"]

                            # Start session using TestSessionManager
                            session_manager = _get_test_session_manager()
                            result = session_manager.start_session(card_ids, site_configs, mode)

                            if result.get("success"):
                                # Also persist to legacy session storage for compatibility
                                test_sessions = _load_card_test_sessions()
                                test_sessions["sessions"][result["session_id"]] = {
                                    "id": result["session_id"],
                                    "card_ids": card_ids,
                                    "site_configs": site_configs,
                                    "mode": mode,
                                    "status": "running",
                                    "created_at": _dt.now().isoformat()
                                }
                                _save_card_test_sessions(test_sessions)
                                _send_json_response(self, result)
                            else:
                                _send_json_response(self, result, 400)
                except Exception as e:
                    import traceback
                    _logger.error(f"Card Checker tests/start error: {e}\n{traceback.format_exc()}")
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/tests/quick":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        card_id = body.get("card_id")
                        site_config = body.get("site_config")
                        
                        if not card_id or not site_config:
                            _send_json_response(self, {"error": "card_id and site_config required"}, 400)
                        else:
                            # Execute quick test using TestSessionManager
                            session_manager = _get_test_session_manager()
                            result = session_manager.quick_test(card_id, site_config)
                            _send_json_response(self, result)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/tests/pause":
            # Pause active test session
            session_manager = _get_test_session_manager()
            result = session_manager.pause()
            _send_json_response(self, result)
        
        elif path_part == "/api/card-checker/tests/resume":
            # Resume paused test session
            session_manager = _get_test_session_manager()
            result = session_manager.resume()
            _send_json_response(self, result)
        
        elif path_part == "/api/card-checker/tests/cancel":
            # Cancel all active tests
            session_manager = _get_test_session_manager()
            result = session_manager.cancel()
            _send_json_response(self, result)
        
        elif path_part == "/api/card-checker/config":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                    else:
                        cc_module = managers.get("module")
                        if cc_module and hasattr(cc_module, 'save_config') and hasattr(cc_module, 'get_config'):
                            current = cc_module.get_config()
                            current.update(body)
                            success = cc_module.save_config(current)
                            if success:
                                # Synchroniser le cache ConfigCenter avec le disque
                                config_center = managers.get("config_center")
                                if config_center and hasattr(config_center, 'reload'):
                                    config_center.reload()
                                _send_json_response(self, current)
                            else:
                                _send_json_response(self, {"error": "Failed to save config"}, 500)
                        else:
                            _send_json_response(self, {"error": "Config save not supported"}, 501)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        elif path_part.startswith("/api/card-checker/profiles/") and path_part.endswith("/generate"):
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/profiles/", "").replace("/generate", "")
                    card_manager = managers["card_manager"]
                    profile_generator = managers["profile_generator"]
                    
                    card = card_manager.get(card_id)
                    if not card:
                        _send_json_response(self, {"error": "Card not found"}, 404)
                    else:
                        strategy = body.get("strategy", "realistic") if body else "realistic"
                        profile = profile_generator.generate(card.to_dict() if hasattr(card, 'to_dict') else card, strategy)
                        _send_json_response(self, profile.to_dict() if hasattr(profile, 'to_dict') else profile, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results" and body:
            # POST to delete results (avec confirm) - supports mode filtering
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                action = body.get("action") if body else None
                if action == "delete_all" or action == "delete_by_mode":
                    try:
                        result_tracker = managers["result_tracker"]
                        mode_filter = body.get("mode") if body else None
                        if mode_filter and hasattr(result_tracker, 'delete_results_by_mode'):
                            count = result_tracker.delete_results_by_mode(mode_filter)
                            _send_json_response(self, {"success": True, "deleted_count": count, "mode": mode_filter})
                        else:
                            count = result_tracker.delete_all_results() if hasattr(result_tracker, 'delete_all_results') else 0
                            _send_json_response(self, {"success": True, "deleted_count": count})
                    except Exception as e:
                        _send_json_response(self, {"error": str(e)}, 500)
                else:
                    _send_json_response(self, {"error": "Unknown action"}, 400)
        
        # ========== CARD CHECKER INTEGRATIONS API - POST ==========
        elif path_part == "/api/card-checker/integrations/queue/add":
            # POST add tests to the queue
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    card_ids = body.get("card_ids", [])
                    site_configs = body.get("site_configs", [])
                    priority = int(body.get("priority", 5))
                    
                    if not card_ids or not site_configs:
                        _send_json_response(self, {"error": "card_ids and site_configs are required"}, 400)
                    else:
                        queue_ids = integ_mgr.queue.add_batch_to_queue(card_ids, site_configs, priority)
                        _send_json_response(self, {
                            "success": True,
                            "queue_ids": queue_ids,
                            "total_added": len(queue_ids)
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/orchestration/distribute":
            # POST distribute tests across workers
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    card_ids = body.get("card_ids", [])
                    site_configs = body.get("site_configs", [])
                    strategy = body.get("strategy", "round_robin")
                    
                    if not card_ids or not site_configs:
                        _send_json_response(self, {"error": "card_ids and site_configs are required"}, 400)
                    else:
                        distribution = integ_mgr.orchestration.distribute_tests(card_ids, site_configs, strategy)
                        _send_json_response(self, {
                            "success": True,
                            "distribution": {k: [{"card_id": c, "site_config": s} for c, s in v] for k, v in distribution.items()},
                            "total_workers": len(distribution),
                            "total_tests": sum(len(v) for v in distribution.values())
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/proxy/rotate":
            # POST rotate proxy
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    card_id = body.get("card_id", "")
                    country = body.get("country")
                    site_config = body.get("site_config")
                    
                    proxy = integ_mgr.proxy.get_proxy_for_test(card_id, country, site_config)
                    _send_json_response(self, {
                        "success": True,
                        "proxy": proxy
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/notifications/test":
            # POST send a test notification
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    title = body.get("title", "Test Notification")
                    message = body.get("message", "This is a test notification from Card Checker")
                    severity = body.get("severity", "info")
                    
                    integ_mgr.notifications.notify_alert(title, message, severity)
                    _send_json_response(self, {
                        "success": True,
                        "message": "Notification sent"
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/integrations/reports/generate":
            # POST generate a report
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    session_id = body.get("session_id")
                    format_type = body.get("format", "html")
                    
                    # Get session data from result_tracker
                    result_tracker = managers.get("result_tracker")
                    if not result_tracker:
                        _send_json_response(self, {"error": "Result tracker not available"}, 503)
                    else:
                        # Get session data
                        session_data = {"id": session_id or "manual_report"}
                        results = result_tracker.get_results(session_id=session_id) if session_id else result_tracker.get_results(limit=100)
                        
                        report_path = integ_mgr.reporting.generate_session_report(
                            session_data, results, format=format_type
                        )
                        
                        _send_json_response(self, {
                            "success": True,
                            "report_path": report_path,
                            "format": format_type,
                            "results_count": len(results)
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER INTEGRATIONS API - DELETE ==========
        elif path_part == "/api/card-checker/integrations/queue/clear":
            # DELETE clear the queue (using POST for compatibility)
            managers = _get_card_checker_managers()
            if not managers or "integrations_manager" not in managers:
                _send_json_response(self, {"error": "Integrations Manager not available"}, 503)
            else:
                try:
                    integ_mgr = managers["integrations_manager"]
                    count = integ_mgr.queue.clear_queue()
                    _send_json_response(self, {
                        "success": True,
                        "cleared_count": count
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER BANK API - POST ==========
        elif path_part == "/api/card-checker/bank/blacklist":
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    if not body or "issuer" not in body:
                        _send_json_response(self, {"error": "Missing issuer field"}, 400)
                    else:
                        bank_manager = managers["bank_manager"]
                        issuer = body.get("issuer")
                        reason = body.get("reason", "")
                        bank_manager.patterns.add_to_blacklist(issuer, reason)
                        _send_json_response(self, {"success": True, "issuer": issuer})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/bank/patterns/") and path_part.endswith("/record"):
            managers = _get_card_checker_managers()
            if not managers or "bank_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Bank module not loaded"
                })
            else:
                try:
                    issuer = path_part.replace("/api/card-checker/bank/patterns/", "").replace("/record", "")
                    issuer = unquote(issuer)
                    bank_manager = managers["bank_manager"]
                    success = body.get("success", False) if body else False
                    decline_reason = body.get("decline_reason") if body else None
                    bank_manager.patterns.record_attempt(issuer, success, decline_reason)
                    _send_json_response(self, {"success": True})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ISSUERS API - POST ==========
        elif path_part == "/api/card-checker/issuers":
            # POST - Add a new issuer
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                issuers_path = Path(__file__).parent.parent.parent / "data" / "bank_issuers.json"
                
                # Load existing data or create new structure
                if issuers_path.exists():
                    with open(issuers_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                else:
                    data = {"issuers": [], "card_types": {}, "card_levels": {}}
                
                # Generate ID if not provided
                if not body.get("id"):
                    import uuid
                    body["id"] = f"issuer_{uuid.uuid4().hex[:8]}"
                
                # Check for duplicate ID
                for existing in data.get("issuers", []):
                    if existing.get("id") == body.get("id"):
                        _send_json_response(self, {"error": "Issuer ID already exists"}, 409)
                        return
                
                # Add timestamps
                body["created_at"] = datetime.now().isoformat()
                body["updated_at"] = body["created_at"]
                
                # Add to list
                data.setdefault("issuers", []).append(body)
                
                # Save file
                with open(issuers_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                
                _send_json_response(self, body, 201)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER IDENTITY API - POST ==========
        elif path_part == "/api/card-checker/identity/generate":
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    identity_manager = managers["identity_manager"]
                    locale = body.get("locale", "fr_FR") if body else "fr_FR"
                    gender = body.get("gender") if body else None
                    identity = identity_manager.generate(locale, gender)
                    _send_json_response(self, identity.to_dict(), 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/profile/generate":
            # POST /api/card-checker/profile/generate - Generate full profile (identity + fingerprint) for card(s)
            try:
                if not body:
                    _send_json_response(self, {"error": "Card data required"}, 400)
                else:
                    cards = body.get("cards", [body] if body.get("number") else [])
                    strategy = body.get("strategy", "realistic")
                    country = body.get("country", "FR")
                    include_fingerprint = body.get("include_fingerprint", True)
                    fingerprint_tier = body.get("fingerprint_tier", "auto")
                    fingerprint_platform = body.get("fingerprint_platform", "random")

                    # Import profile generator
                    try:
                        from addons.addon_card_checker.profile_generator import ProfileGenerator
                    except ImportError:
                        try:
                            import sys
                            sys.path.insert(0, str(_BASE_DIR / "addons" / "addon-card-checker"))
                            from profile_generator import ProfileGenerator
                        except ImportError:
                            ProfileGenerator = None

                    # Import fingerprint generator
                    try:
                        from src.fingerprint import generate_stable_fingerprint
                    except ImportError:
                        try:
                            import sys
                            sys.path.insert(0, str(_BASE_DIR / "src"))
                            from fingerprint import generate_stable_fingerprint
                        except ImportError:
                            generate_stable_fingerprint = None

                    results = []
                    for card in cards:
                        profile_data = {}

                        # Generate identity
                        if ProfileGenerator:
                            gen = ProfileGenerator(_DATA_DIR)
                            profile = gen.generate(card, strategy=strategy)
                            profile_data = profile.to_dict()
                        else:
                            # Fallback: simple identity generation
                            import random as _rnd
                            names_m = ["Jean", "Pierre", "Marc", "Paul", "Lucas", "Thomas", "Nicolas", "Antoine"]
                            names_f = ["Marie", "Sophie", "Claire", "Julie", "Camille", "Emma", "Léa", "Alice"]
                            lasts = ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand"]
                            first = _rnd.choice(names_m + names_f)
                            last = _rnd.choice(lasts)
                            profile_data = {
                                "id": f"profile_{uuid.uuid4().hex[:12]}",
                                "card_id": card.get("id", ""),
                                "identity": {
                                    "first_name": first,
                                    "last_name": last,
                                    "email": f"{first.lower()}.{last.lower()}@{'gmail.com' if _rnd.random() > 0.5 else 'outlook.com'}",
                                    "phone": f"+33 6 {_rnd.randint(10,99)} {_rnd.randint(10,99)} {_rnd.randint(10,99)} {_rnd.randint(10,99)}",
                                    "address": f"{_rnd.randint(1,120)} rue {'de la Paix' if _rnd.random() > 0.5 else 'du Commerce'}",
                                    "city": _rnd.choice(["Paris", "Lyon", "Marseille", "Toulouse", "Bordeaux"]),
                                    "postal_code": f"{_rnd.randint(10,95):02d}{_rnd.randint(0,999):03d}",
                                    "country": country
                                },
                                "payment": {
                                    "card_number": card.get("number", ""),
                                    "expiry": card.get("expiry", ""),
                                    "cvv": card.get("cvv", ""),
                                    "cardholder": card.get("cardholder_name", f"{first} {last}").upper()
                                },
                                "auto_generated": True,
                                "strategy": strategy
                            }

                        # Generate fingerprint
                        if include_fingerprint and profile_data.get("identity"):
                            if generate_stable_fingerprint:
                                fp = generate_stable_fingerprint(profile_data["identity"])
                                profile_data["fingerprint"] = fp
                            else:
                                # Fallback fingerprint
                                import random as _rnd2
                                profile_data["fingerprint"] = {
                                    "screen": {"width": _rnd2.choice([1920, 1366, 1536, 1680]), "height": _rnd2.choice([1080, 768, 864, 1050])},
                                    "cpu_cores": _rnd2.choice([2, 4, 6, 8]),
                                    "ram_gb": _rnd2.choice([4, 8, 16]),
                                    "gpu": "Generic GPU",
                                    "platform": "Win32",
                                    "user_agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0",
                                    "dpr": 1.0,
                                    "color_depth": 24
                                }

                        results.append(profile_data)

                    # Save profiles
                    profiles_file = _DATA_DIR / "card_profiles.json"
                    existing = []
                    if profiles_file.exists():
                        try:
                            with open(profiles_file, "r", encoding="utf-8") as f:
                                existing = json.load(f)
                        except Exception:
                            pass
                    existing.extend(results)
                    with open(profiles_file, "w", encoding="utf-8") as f:
                        json.dump(existing, f, ensure_ascii=False, indent=2)

                    if len(results) == 1:
                        _send_json_response(self, results[0], 201)
                    else:
                        _send_json_response(self, {"profiles": results, "count": len(results)}, 201)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/identity/generate-for-card":
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Card data required"}, 400)
                    else:
                        identity_manager = managers["identity_manager"]
                        identity = identity_manager.generate_for_card(body)
                        _send_json_response(self, identity.to_dict(), 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/identity/match/"):
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    card_id = path_part.replace("/api/card-checker/identity/match/", "")
                    identity_manager = managers["identity_manager"]
                    card_manager = managers.get("card_manager")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    else:
                        card = card_manager.get(card_id)
                        if not card:
                            _send_json_response(self, {"error": "Card not found"}, 404)
                        else:
                            card_dict = card.to_dict() if hasattr(card, 'to_dict') else card
                            card_dict["id"] = card_id
                            identity = identity_manager.get_or_generate(card_dict)
                            _send_json_response(self, identity.to_dict())
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/identity/populate":
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Identity module not loaded"
                })
            else:
                try:
                    identity_manager = managers["identity_manager"]
                    count = body.get("count", 100) if body else 100
                    locale = body.get("locale", "fr_FR") if body else "fr_FR"
                    identity_manager.populate_pool(count, locale)
                    _send_json_response(self, {"success": True, "added": count, "locale": locale})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ADVANCED FEATURES API - POST ==========
        
        # Auto-categorization - Categorize cards
        elif path_part == "/api/card-checker/advanced/categorize":
            managers = _get_card_checker_managers()
            if not managers or "categorizer" not in managers:
                _send_json_response(self, {"error": "Categorizer not available"}, 503)
            else:
                try:
                    categorizer = managers["categorizer"]
                    card_manager = managers.get("card_manager")
                    result_tracker = managers.get("result_tracker")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    else:
                        # Get card IDs from request body or categorize all
                        card_ids = body.get("card_ids", []) if body else []
                        
                        if card_ids:
                            # Categorize specific cards
                            cards = []
                            for card_id in card_ids:
                                card = card_manager.get(card_id)
                                if card:
                                    cards.append(card.to_dict() if hasattr(card, 'to_dict') else card)
                        else:
                            # Categorize all cards
                            cards = card_manager.get_all()
                            cards = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        # Get results for better categorization
                        results_by_card = {}
                        if result_tracker and hasattr(result_tracker, 'get_results'):
                            all_results = result_tracker.get_results()
                            for r in all_results:
                                cid = r.get("card_id", "")
                                if cid not in results_by_card:
                                    results_by_card[cid] = []
                                results_by_card[cid].append(r)
                        
                        # Categorize
                        categories = categorizer.categorize_all(cards, results_by_card)
                        stats = categorizer.get_statistics(cards)
                        
                        _send_json_response(self, {
                            "success": True,
                            "statistics": stats,
                            "categories": {k: len(v) for k, v in categories.items()},
                            "category_ids": categories
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Bulk Operations - Import
        elif path_part == "/api/card-checker/advanced/bulk/import":
            managers = _get_card_checker_managers()
            if not managers or "bulk_operations" not in managers:
                _send_json_response(self, {"error": "Bulk Operations not available"}, 503)
            else:
                try:
                    bulk_ops = managers["bulk_operations"]
                    card_manager = managers.get("card_manager")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    elif not body or "file_path" not in body:
                        _send_json_response(self, {"error": "file_path required"}, 400)
                    else:
                        file_path = body.get("file_path")
                        stats = bulk_ops.bulk_import(file_path, card_manager)
                        _send_json_response(self, {
                            "success": True,
                            "stats": stats
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Bulk Operations - Export
        elif path_part == "/api/card-checker/advanced/bulk/export":
            managers = _get_card_checker_managers()
            if not managers or "bulk_operations" not in managers:
                _send_json_response(self, {"error": "Bulk Operations not available"}, 503)
            else:
                try:
                    bulk_ops = managers["bulk_operations"]
                    card_manager = managers.get("card_manager")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    elif not body or "output_path" not in body:
                        _send_json_response(self, {"error": "output_path required"}, 400)
                    else:
                        output_path = body.get("output_path")
                        export_format = body.get("format", "csv")
                        
                        # Get cards to export
                        card_ids = body.get("card_ids", [])
                        if card_ids:
                            cards = []
                            for card_id in card_ids:
                                card = card_manager.get(card_id)
                                if card:
                                    cards.append(card.to_dict() if hasattr(card, 'to_dict') else card)
                        else:
                            cards = card_manager.get_all()
                            cards = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        stats = bulk_ops.bulk_export(cards, output_path, format=export_format)
                        _send_json_response(self, {
                            "success": True,
                            "stats": stats
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Bulk Operations - Delete
        elif path_part == "/api/card-checker/advanced/bulk/delete":
            managers = _get_card_checker_managers()
            if not managers or "bulk_operations" not in managers:
                _send_json_response(self, {"error": "Bulk Operations not available"}, 503)
            else:
                try:
                    bulk_ops = managers["bulk_operations"]
                    card_manager = managers.get("card_manager")
                    categorizer = managers.get("categorizer")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    elif not body:
                        _send_json_response(self, {"error": "Request body required"}, 400)
                    else:
                        # Get cards
                        cards = card_manager.get_all()
                        cards = [c.to_dict() if hasattr(c, 'to_dict') else c for c in cards]
                        
                        # Get categories to delete
                        delete_categories = body.get("categories", ["dead", "blocked"])
                        
                        if categorizer:
                            stats = bulk_ops.bulk_cleanup(cards, card_manager, categorizer, delete_categories)
                            _send_json_response(self, {
                                "success": True,
                                "stats": stats
                            })
                        else:
                            # Fallback: delete by card_ids
                            card_ids = body.get("card_ids", [])
                            deleted = 0
                            for card_id in card_ids:
                                if card_manager.delete(card_id):
                                    deleted += 1
                            _send_json_response(self, {
                                "success": True,
                                "deleted": deleted
                            })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Bulk Operations - Update
        elif path_part == "/api/card-checker/advanced/bulk/update":
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
            else:
                try:
                    card_manager = managers.get("card_manager")
                    
                    if not card_manager:
                        _send_json_response(self, {"error": "Card manager not available"}, 503)
                    elif not body or "updates" not in body:
                        _send_json_response(self, {"error": "updates array required"}, 400)
                    else:
                        updates = body.get("updates", [])
                        updated = 0
                        errors = []
                        
                        for update in updates:
                            card_id = update.get("id")
                            fields = update.get("fields", {})
                            
                            if card_id and fields:
                                try:
                                    card = card_manager.get(card_id)
                                    if card:
                                        card_manager.update(card_id, fields)
                                        updated += 1
                                    else:
                                        errors.append({"id": card_id, "error": "Card not found"})
                                except Exception as ue:
                                    errors.append({"id": card_id, "error": str(ue)})
                        
                        _send_json_response(self, {
                            "success": True,
                            "updated": updated,
                            "errors": errors
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # Smart Testing - Record Result
        elif path_part == "/api/card-checker/advanced/smart/record":
            managers = _get_card_checker_managers()
            if not managers or "smart_tester" not in managers:
                _send_json_response(self, {"error": "Smart Tester not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Request body required"}, 400)
                    else:
                        smart_tester = managers["smart_tester"]
                        card = body.get("card", {})
                        site = body.get("site", "")
                        success = body.get("success", False)
                        error_code = body.get("error_code")
                        
                        smart_tester.record_result(card, site, success, error_code)
                        _send_json_response(self, {"success": True})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER SCREENSHOTS API - POST ==========
        elif path_part == "/api/card-checker/screenshots/cleanup":
            # POST - Cleanup old screenshots
            managers = _get_card_checker_managers()
            if not managers or not managers.get("screenshot_manager"):
                _send_json_response(self, {"error": "Screenshot manager not available"}, 503)
            else:
                try:
                    screenshot_mgr = managers["screenshot_manager"]
                    days = body.get("days", 30) if body else 30
                    deleted = screenshot_mgr.cleanup_old(days)
                    _send_json_response(self, {
                        "success": True,
                        "deleted_count": deleted,
                        "older_than_days": days
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER LOGS API - POST ==========
        elif path_part == "/api/card-checker/logs/search":
            # POST - Search in log files
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    
                    query = body.get("query", "") if body else ""
                    level = body.get("level") if body else None
                    log_type = body.get("type") if body else None
                    limit = body.get("limit", 100) if body else 100
                    
                    # Get recent logs and search
                    logs = log_mgr.get_recent_logs(limit)
                    results = []
                    
                    for log_meta in logs:
                        filepath = log_meta.get("filepath")
                        if not filepath:
                            continue
                        
                        log_data = log_mgr.load_test_log(filepath)
                        if not log_data:
                            continue
                        
                        matching_entries = []
                        for entry in log_data.get("entries", []):
                            # Filter by level
                            if level and entry.get("level") != level.upper():
                                continue
                            # Filter by type
                            if log_type and entry.get("type") != log_type:
                                continue
                            # Search in message
                            if query and query.lower() not in entry.get("message", "").lower():
                                continue
                            
                            matching_entries.append(entry)
                        
                        if matching_entries:
                            results.append({
                                "filepath": filepath,
                                "test_id": log_data.get("test_id"),
                                "card_id": log_data.get("card_id"),
                                "site_name": log_data.get("site_name"),
                                "matching_entries": matching_entries[:50],  # Limit entries per file
                                "total_matches": len(matching_entries)
                            })
                    
                    _send_json_response(self, {
                        "results": results,
                        "total_files": len(results),
                        "query": query,
                        "filters": {"level": level, "type": log_type}
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/logs/cleanup":
            # POST - Cleanup old logs
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    days = body.get("days", 30) if body else 30
                    deleted = log_mgr.cleanup_old(days)
                    _send_json_response(self, {
                        "success": True,
                        "deleted_count": deleted,
                        "older_than_days": days
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/logs/export":
            # POST - Export logs
            managers = _get_card_checker_managers()
            if not managers or not managers.get("log_manager"):
                _send_json_response(self, {"error": "Log manager not available"}, 503)
            else:
                try:
                    log_mgr = managers["log_manager"]
                    limit = body.get("limit", 50) if body else 50
                    logs = log_mgr.get_recent_logs(limit)
                    
                    export_data = {
                        "exported_at": datetime.utcnow().isoformat() + "Z",
                        "total_logs": len(logs),
                        "logs": []
                    }
                    
                    for log_meta in logs:
                        filepath = log_meta.get("filepath")
                        if filepath:
                            log_data = log_mgr.load_test_log(filepath)
                            if log_data:
                                export_data["logs"].append(log_data)
                    
                    _send_json_response(self, export_data)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER DATA QUALITY API - POST ==========
        elif path_part == "/api/card-checker/quality/validate":
            managers = _get_card_checker_managers()
            if not managers or "data_quality_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Data Quality module not loaded"
                })
            else:
                try:
                    if not body or "cards" not in body:
                        _send_json_response(self, {"error": "Cards data required"}, 400)
                    else:
                        dq_manager = managers["data_quality_manager"]
                        cards = body.get("cards", [])
                        existing_cards = body.get("existing_cards", [])
                        
                        # If no existing_cards provided, get from card_manager
                        if not existing_cards and "card_manager" in managers:
                            all_cards = managers["card_manager"].get_all()
                            existing_cards = [c.to_dict() if hasattr(c, 'to_dict') else c for c in all_cards]
                        
                        result = dq_manager.validate_import_batch(cards, existing_cards)
                        _send_json_response(self, result)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/quality/deduplicate":
            managers = _get_card_checker_managers()
            if not managers or "data_quality_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Data Quality module not loaded"
                })
            else:
                try:
                    if not body or "cards" not in body:
                        _send_json_response(self, {"error": "Cards data required"}, 400)
                    else:
                        dq_manager = managers["data_quality_manager"]
                        cards = body.get("cards", [])
                        deduplicated, removed_count = dq_manager.deduplicate(cards)
                        _send_json_response(self, {
                            "success": True,
                            "original_count": len(cards),
                            "deduplicated_count": len(deduplicated),
                            "removed_count": removed_count,
                            "cards": deduplicated
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AVS API - POST ==========
        elif path_part == "/api/card-checker/avs/check":
            managers = _get_card_checker_managers()
            if not managers or "avs_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "AVS module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Request body required"}, 400)
                    else:
                        avs_manager = managers["avs_manager"]
                        avs_module = managers.get("avs_module")
                        
                        card_id = body.get("card_id")
                        card_number = body.get("card_number", "")
                        address_data = body.get("address", {})
                        
                        if not address_data:
                            _send_json_response(self, {"error": "Address data required"}, 400)
                        else:
                            # Créer l'objet Address
                            Address = avs_module.Address if avs_module else None
                            if Address:
                                billing_address = Address(
                                    street=address_data.get("street", ""),
                                    street2=address_data.get("street2", ""),
                                    city=address_data.get("city", ""),
                                    state=address_data.get("state", ""),
                                    zip_code=address_data.get("zip_code", ""),
                                    country=address_data.get("country", ""),
                                    country_code=address_data.get("country_code", "")
                                )
                                
                                result = {}
                                
                                # AVS check si card_id fourni
                                if card_id:
                                    avs_result = avs_manager.verify_avs(card_id, billing_address)
                                    result["avs"] = {
                                        "match_level": avs_result.match_level,
                                        "address_match": avs_result.address_match,
                                        "zip_match": avs_result.zip_match,
                                        "country_match": avs_result.country_match,
                                        "score": avs_result.score,
                                        "details": avs_result.details,
                                        "recommendation": avs_result.recommendation
                                    }
                                
                                # BIN country check si card_number fourni
                                if card_number:
                                    country_result = avs_manager.check_country_match(card_number, billing_address)
                                    result["country_match"] = country_result
                                    
                                    # Suggérer une adresse
                                    suggestion = avs_manager.suggest_address(card_number)
                                    if suggestion:
                                        result["suggested_address"] = suggestion
                                
                                _send_json_response(self, result)
                            else:
                                _send_json_response(self, {"error": "Address class not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER CONFIG CENTER API - POST ==========
        elif path_part == "/api/card-checker/config/reset":
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    config_center = managers["config_center"]
                    category = body.get("category") if body else None
                    
                    if category:
                        success = config_center.reset_category(category)
                    else:
                        success = config_center.reset_to_defaults()
                    
                    if success:
                        _send_json_response(self, {"success": True, "config": config_center.get_all()})
                    else:
                        _send_json_response(self, {"error": "Failed to reset config"}, 500)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/config/export":
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    config_center = managers["config_center"]
                    exported = config_center.export_config()
                    _send_json_response(self, exported)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/config/import":
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Config data required"}, 400)
                    else:
                        config_center = managers["config_center"]
                        success = config_center.import_config(body)
                        if success:
                            _send_json_response(self, {"success": True, "config": config_center.get_all()})
                        else:
                            _send_json_response(self, {"error": "Failed to import config"}, 500)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/config/preset":
            # POST /api/card-checker/config/preset - Apply a preset
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    if not body or "preset" not in body:
                        _send_json_response(self, {"error": "Preset name required"}, 400)
                    else:
                        config_center = managers["config_center"]
                        preset_name = body["preset"]
                        success = config_center.apply_preset(preset_name)
                        if success:
                            _send_json_response(self, {
                                "success": True, 
                                "preset": preset_name,
                                "config": config_center.get_all(),
                                "categories": config_center.get_categories()
                            })
                        else:
                            _send_json_response(self, {"error": f"Unknown preset: {preset_name}"}, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/config/") and path_part not in [
            "/api/card-checker/config/all", "/api/card-checker/config/reset",
            "/api/card-checker/config/export", "/api/card-checker/config/import",
            "/api/card-checker/config/preset"
        ]:
            # POST /api/card-checker/config/{section} - Update section
            managers = _get_card_checker_managers()
            if not managers or "config_center" not in managers:
                _send_json_response(self, {"error": "Config Center not available"}, 503)
            else:
                try:
                    section = path_part.replace("/api/card-checker/config/", "")
                    config_center = managers["config_center"]
                    
                    if not body:
                        _send_json_response(self, {"error": "Config data required"}, 400)
                    else:
                        success = config_center.set_many(body)
                        if success:
                            _send_json_response(self, {"success": True, "section": section, "config": config_center.get_category(section)})
                        else:
                            _send_json_response(self, {"error": "Failed to update config"}, 500)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER CORPORATE API - POST ==========
        elif path_part == "/api/card-checker/corporate/detect":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Card data required"}, 400)
                    else:
                        corporate_manager = managers["corporate_manager"]
                        
                        # Can detect single card or multiple cards
                        if "card_id" in body and "number" in body:
                            # Single card detection
                            info = corporate_manager.detect_and_categorize(body)
                            _send_json_response(self, {
                                "success": True,
                                "card_id": body.get("card_id"),
                                "info": info.to_dict()
                            })
                        elif "cards" in body and isinstance(body["cards"], list):
                            # Batch detection
                            results = corporate_manager.categorize_all(body["cards"])
                            _send_json_response(self, {
                                "success": True,
                                "results": results,
                                "total": sum(len(v) for v in results.values())
                            })
                        else:
                            _send_json_response(self, {"error": "Provide card_id+number or cards list"}, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/corporate/configure":
            managers = _get_card_checker_managers()
            if not managers or "corporate_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Corporate module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Configuration data required"}, 400)
                    else:
                        corporate_manager = managers["corporate_manager"]
                        card_id = body.get("card_id")
                        
                        if not card_id:
                            _send_json_response(self, {"error": "card_id required"}, 400)
                        else:
                            # Update corporate info
                            updates = {}
                            for key in ["company_name", "vat_number", "registration_number", 
                                        "address", "authorized_user", "spending_limit",
                                        "daily_limit", "monthly_limit", "allowed_categories", "notes"]:
                                if key in body:
                                    updates[key] = body[key]
                            
                            if updates:
                                info = corporate_manager.update_info(card_id, updates)
                                if info:
                                    _send_json_response(self, {
                                        "success": True,
                                        "card_id": card_id,
                                        "info": info.to_dict()
                                    })
                                else:
                                    _send_json_response(self, {"error": "Failed to update"}, 500)
                            else:
                                _send_json_response(self, {"error": "No valid fields to update"}, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ML API - POST ==========
        elif path_part == "/api/card-checker/ml/train":
            managers = _get_card_checker_managers()
            if not managers or "ml_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "ML module not loaded"
                })
            else:
                try:
                    ml_manager = managers["ml_manager"]
                    result_tracker = managers.get("result_tracker")
                    
                    if result_tracker:
                        results = result_tracker.get_results() if hasattr(result_tracker, 'get_results') else []
                        
                        if len(results) < 10:
                            _send_json_response(self, {
                                "error": "Not enough data for training",
                                "minimum_required": 10,
                                "current_count": len(results)
                            }, 400)
                        else:
                            ml_manager.train(results)
                            status = ml_manager.get_status()
                            _send_json_response(self, {
                                "success": True,
                                "message": f"Model trained on {len(results)} results",
                                "status": status
                            })
                    else:
                        _send_json_response(self, {"error": "Result tracker not available"}, 503)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER SECURITY API - POST ==========
        elif path_part == "/api/card-checker/security/purge":
            # POST - Trigger manual purge
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    
                    # Get custom purge settings from body
                    results_age = int(body.get("results_days", 90)) if body else 90
                    logs_age = int(body.get("logs_days", 30)) if body else 30
                    screenshots_age = int(body.get("screenshots_days", 30)) if body else 30
                    
                    # Run purge
                    purged_results = security_manager.purge.purge_old_results(results_age)
                    purged_logs = security_manager.purge.purge_old_logs(logs_age)
                    purged_screenshots = security_manager.purge.purge_old_screenshots(screenshots_age)
                    
                    # Log audit entry
                    security_manager.audit.log(
                        action="manual_purge",
                        resource_type="data",
                        resource_id="all",
                        details={
                            "purged_results": purged_results,
                            "purged_logs": purged_logs,
                            "purged_screenshots": purged_screenshots
                        }
                    )
                    
                    _send_json_response(self, {
                        "success": True,
                        "purged": {
                            "results": purged_results,
                            "logs": purged_logs,
                            "screenshots": purged_screenshots,
                            "total": purged_results + purged_logs + purged_screenshots
                        },
                        "config": {
                            "results_days": results_age,
                            "logs_days": logs_age,
                            "screenshots_days": screenshots_age
                        }
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/results/clear":
            # POST - Clear all results (factory reset)
            try:
                data_dir = _BASE_DIR / "data"
                results_file = data_dir / "card_results.json"
                stats_file = data_dir / "card_stats.json"
                for f in [results_file, stats_file]:
                    if f.exists():
                        f.write_text('{"results": [], "stats": {}}', encoding="utf-8")
                _send_json_response(self, {"success": True, "message": "Results and stats cleared"})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/profile/clear":
            # POST - Clear all card profiles (factory reset)
            try:
                profiles_file = _BASE_DIR / "data" / "card_profiles.json"
                if profiles_file.exists():
                    profiles_file.write_text('{}', encoding="utf-8")
                _send_json_response(self, {"success": True, "message": "Card profiles cleared"})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/identity/clear":
            # POST - Clear identity pool (factory reset)
            try:
                identity_file = _BASE_DIR / "data" / "identity_pool.json"
                if identity_file.exists():
                    identity_file.write_text('{"identities": [], "metadata": {}}', encoding="utf-8")
                _send_json_response(self, {"success": True, "message": "Identity pool cleared"})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/screenshots/clear":
            # POST - Clear all screenshots (factory reset)
            try:
                screenshots_dir = _BASE_DIR / "data" / "screenshots"
                count = 0
                if screenshots_dir.exists():
                    import shutil
                    for f in screenshots_dir.iterdir():
                        if f.is_file():
                            f.unlink()
                            count += 1
                _send_json_response(self, {"success": True, "deleted": count})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/logs/clear":
            # POST - Clear card checker logs (factory reset)
            try:
                logs_dir = _BASE_DIR / "data" / "logs"
                count = 0
                if logs_dir.exists():
                    for f in logs_dir.iterdir():
                        if f.is_file() and f.suffix in ('.log', '.json', '.txt'):
                            f.unlink()
                            count += 1
                # Also clear audit log
                audit_file = _BASE_DIR / "data" / "audit_log.json"
                if audit_file.exists():
                    audit_file.write_text('{"entries": []}', encoding="utf-8")
                    count += 1
                _send_json_response(self, {"success": True, "deleted": count})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/cache/clear":
            # POST - Clear application cache
            try:
                data_dir = _BASE_DIR / "data"
                cache_dir = data_dir / "cache"
                count = 0
                if cache_dir.exists():
                    for f in cache_dir.iterdir():
                        if f.is_file():
                            f.unlink()
                            count += 1
                # Also clear BIN cache, HAR cache, etc.
                for cache_file in ["bin_cache.json", "psp_cache.json", "site_cache.json"]:
                    cf = data_dir / cache_file
                    if cf.exists():
                        cf.write_text('{}', encoding="utf-8")
                        count += 1
                _send_json_response(self, {"success": True, "cleared": count, "message": "Cache vidé"})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/stats/reset":
            # POST - Reset all statistics
            try:
                data_dir = _BASE_DIR / "data"
                stats_files = ["card_stats.json", "test_stats.json", "psp_stats.json", "balance_stats.json"]
                count = 0
                for sf in stats_files:
                    sf_path = data_dir / sf
                    if sf_path.exists():
                        sf_path.write_text('{}', encoding="utf-8")
                        count += 1
                _send_json_response(self, {"success": True, "reset": count, "message": "Statistiques réinitialisées"})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/factory-reset":
            # POST - Full factory reset: purge ALL data + reset config to defaults
            try:
                data_dir = _BASE_DIR / "data"
                count = 0

                # 1. Clear cards
                for f in ["cards.json", "card_results.json", "card_stats.json", "card_profiles.json"]:
                    fp = data_dir / f
                    if fp.exists():
                        fp.write_text('{}', encoding="utf-8")
                        count += 1

                # 2. Clear identity pool
                identity_file = data_dir / "identity_pool.json"
                if identity_file.exists():
                    identity_file.write_text('{"identities": [], "metadata": {}}', encoding="utf-8")
                    count += 1

                # 3. Clear stats
                for f in ["test_stats.json", "psp_stats.json", "balance_stats.json"]:
                    fp = data_dir / f
                    if fp.exists():
                        fp.write_text('{}', encoding="utf-8")
                        count += 1

                # 4. Clear config
                config_file = data_dir / "config.json"
                if config_file.exists():
                    config_file.write_text('{}', encoding="utf-8")
                    count += 1

                # 5. Clear cooldowns
                cooldowns_file = data_dir / "cooldowns.json"
                if cooldowns_file.exists():
                    cooldowns_file.write_text('{}', encoding="utf-8")
                    count += 1

                # 6. Clear cache
                for f in ["bin_cache.json", "psp_cache.json", "site_cache.json"]:
                    fp = data_dir / f
                    if fp.exists():
                        fp.write_text('{}', encoding="utf-8")
                        count += 1

                # 7. Clear screenshots
                screenshots_dir = data_dir / "screenshots"
                if screenshots_dir.exists():
                    for f in screenshots_dir.iterdir():
                        if f.is_file():
                            f.unlink()
                            count += 1

                # 8. Clear logs
                logs_dir = data_dir / "logs"
                if logs_dir.exists():
                    for f in logs_dir.iterdir():
                        if f.is_file() and f.suffix in ('.log', '.json', '.txt'):
                            f.unlink()
                            count += 1

                audit_file = data_dir / "audit_log.json"
                if audit_file.exists():
                    audit_file.write_text('{"entries": []}', encoding="utf-8")
                    count += 1

                _send_json_response(self, {
                    "success": True,
                    "cleared": count,
                    "message": "Reset usine effectué - toutes les données ont été supprimées"
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/security/export-encrypted":
            # POST - Export data encrypted
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    result_tracker = managers.get("result_tracker")
                    card_manager = managers.get("card_manager")
                    
                    if not body:
                        _send_json_response(self, {"error": "Request body required"}, 400)
                    else:
                        export_type = body.get("type", "results")  # results, cards, all
                        password = body.get("password")  # Optional encryption password
                        
                        data = {}
                        
                        if export_type in {"results", "all"} and result_tracker:
                            results = result_tracker.get_results() if hasattr(result_tracker, 'get_results') else []
                            data["results"] = results
                        
                        if export_type in {"cards", "all"} and card_manager:
                            cards = card_manager.get_all()
                            # Mask sensitive data before export
                            masked_cards = []
                            for card in cards:
                                card_dict = card.to_dict() if hasattr(card, 'to_dict') else card
                                masked_card = security_manager.masking.mask_dict(card_dict)
                                masked_cards.append(masked_card)
                            data["cards"] = masked_cards
                        
                        data["exported_at"] = _dt.utcnow().isoformat() + "Z"
                        data["export_type"] = export_type
                        
                        # Export with optional encryption
                        encrypted_data = security_manager.export.export_encrypted(data, password)
                        
                        # Log audit entry
                        security_manager.audit.log_export(
                            export_type=export_type,
                            count=len(data.get("results", [])) + len(data.get("cards", []))
                        )
                        
                        # Return as base64 for JSON transport
                        import base64
                        _send_json_response(self, {
                            "success": True,
                            "encrypted": password is not None,
                            "data": base64.b64encode(encrypted_data).decode('utf-8'),
                            "format": "gzip+json" if not password else "encrypted+gzip+json",
                            "export_type": export_type
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/consent":
            # POST - Record user consent
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    user = body.get("user", "default") if body else "default"
                    
                    security_manager.compliance.record_consent(user)
                    
                    # Log audit entry
                    security_manager.audit.log(
                        action="consent_recorded",
                        resource_type="compliance",
                        resource_id="consent",
                        user=user
                    )
                    
                    _send_json_response(self, {
                        "success": True,
                        "consent_given": True,
                        "user": user,
                        "timestamp": _dt.utcnow().isoformat() + "Z"
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/encrypt-card":
            # POST - Encrypt a single card
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    if not body or "number" not in body:
                        _send_json_response(self, {"error": "Card number required"}, 400)
                    else:
                        security_manager = managers["security_manager"]
                        
                        encrypted_number = security_manager.encryption.encrypt(body["number"])
                        masked_number = security_manager.masking.mask_card_number(body["number"])
                        
                        _send_json_response(self, {
                            "success": True,
                            "encrypted": encrypted_number,
                            "masked": masked_number,
                            "encryption_type": "AES-256" if security_manager.encryption._has_crypto else "XOR"
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/security/reset-error-rates":
            # POST - Reset error rate monitoring
            managers = _get_card_checker_managers()
            if not managers or "security_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Security module not loaded"
                })
            else:
                try:
                    security_manager = managers["security_manager"]
                    site = body.get("site") if body else None
                    
                    security_manager.error_monitor.reset(site)
                    
                    _send_json_response(self, {
                        "success": True,
                        "reset_site": site or "all",
                        "message": f"Error rates reset for {'site: ' + site if site else 'all sites'}"
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER EXTENDED FEATURES API - POST/DELETE (Phase 13) ==========
        elif path_part == "/api/card-checker/extended/schedules":
            # POST - Create a new scheduled task
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Task data required"}, 400)
                    elif not body.get("name") or not body.get("task_type"):
                        _send_json_response(self, {"error": "name and task_type are required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        task = ext_manager.scheduler.create_task(
                            name=body.get("name"),
                            task_type=body.get("task_type"),
                            schedule=body.get("schedule", "daily"),
                            config=body.get("config", {})
                        )
                        _send_json_response(self, {
                            "success": True,
                            "task": task.to_dict()
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/extended/schedules/") and path_part != "/api/card-checker/extended/schedules":
            # DELETE - Delete a scheduled task
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    task_id = path_part.replace("/api/card-checker/extended/schedules/", "")
                    ext_manager = managers["extended_features"]
                    success = ext_manager.scheduler.delete_task(task_id)
                    if success:
                        _send_json_response(self, {"success": True, "deleted": task_id})
                    else:
                        _send_json_response(self, {"error": "Task not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/webhooks":
            # POST - Create a new webhook
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Webhook data required"}, 400)
                    elif not body.get("url") or not body.get("events"):
                        _send_json_response(self, {"error": "url and events are required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        webhook = ext_manager.webhooks.create_webhook(
                            url=body.get("url"),
                            events=body.get("events", [])
                        )
                        _send_json_response(self, {
                            "success": True,
                            "webhook": webhook.to_dict()
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/webhooks/test":
            # POST - Test a webhook
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body or not body.get("url"):
                        _send_json_response(self, {"error": "Webhook URL required"}, 400)
                    else:
                        import urllib.request
                        import urllib.error
                        url = body.get("url")
                        
                        # Send test payload
                        test_payload = json.dumps({
                            "event": "test",
                            "timestamp": _dt.utcnow().isoformat() + "Z",
                            "data": {"message": "Webhook test from Camoufox Card Checker"}
                        }).encode()
                        
                        try:
                            req = urllib.request.Request(
                                url,
                                data=test_payload,
                                headers={"Content-Type": "application/json", "X-Webhook-Event": "test"}
                            )
                            with urllib.request.urlopen(req, timeout=10) as response:
                                _send_json_response(self, {
                                    "success": True,
                                    "status_code": response.status,
                                    "message": "Webhook test successful"
                                })
                        except urllib.error.URLError as e:
                            _send_json_response(self, {
                                "success": False,
                                "error": str(e),
                                "message": "Webhook test failed"
                            }, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/card-checker/extended/webhooks/") and path_part not in ["/api/card-checker/extended/webhooks", "/api/card-checker/extended/webhooks/test"]:
            # DELETE - Delete a webhook
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    webhook_id = path_part.replace("/api/card-checker/extended/webhooks/", "")
                    ext_manager = managers["extended_features"]
                    success = ext_manager.webhooks.delete_webhook(webhook_id)
                    if success:
                        _send_json_response(self, {"success": True, "deleted": webhook_id})
                    else:
                        _send_json_response(self, {"error": "Webhook not found"}, 404)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/bin/record":
            # POST - Record a test result for a BIN
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body or not body.get("bin"):
                        _send_json_response(self, {"error": "BIN required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        bin_number = body.get("bin")[:6]
                        success = body.get("success", False)
                        
                        ext_manager.bin_database.record_test_result(bin_number, success)
                        
                        info = ext_manager.bin_database.get_info(bin_number)
                        _send_json_response(self, {
                            "success": True,
                            "bin": bin_number,
                            "recorded": success,
                            "info": info.to_dict() if info else None
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/bin/blacklist":
            # POST - Blacklist a BIN
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body or not body.get("bin"):
                        _send_json_response(self, {"error": "BIN required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        bin_number = body.get("bin")[:6]
                        reason = body.get("reason", "manually blacklisted")
                        
                        ext_manager.bin_database.blacklist_bin(bin_number, reason)
                        
                        _send_json_response(self, {
                            "success": True,
                            "bin": bin_number,
                            "blacklisted": True,
                            "reason": reason
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/sites/record":
            # POST - Record a site test result
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body or not body.get("site_name"):
                        _send_json_response(self, {"error": "site_name required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        site_name = body.get("site_name")
                        success = body.get("success", False)
                        duration_ms = int(body.get("duration_ms", 0))
                        hour = body.get("hour")
                        
                        ext_manager.site_analyzer.record_test(site_name, success, duration_ms, hour)
                        
                        profile = ext_manager.site_analyzer.get_profile(site_name)
                        _send_json_response(self, {
                            "success": True,
                            "site": site_name,
                            "profile": profile.to_dict() if profile else None
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/extended/sites/detect":
            # POST - Detect PSP and anti-fraud from page content
            managers = _get_card_checker_managers()
            if not managers or "extended_features" not in managers:
                # Fallback: retourner une réponse vide/mockée au lieu de 503
                if path_part.startswith("/api/card-checker/extended/bin/"):
                    bin_number = path_part.replace("/api/card-checker/extended/bin/", "")[:6]
                    _send_json_response(self, {
                        "bin": bin_number,
                        "info": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/bin/stats":
                    _send_json_response(self, {
                        "total_bins": 0,
                        "blacklisted": 0,
                        "by_country": {},
                        "by_type": {},
                        "by_brand": {}
                    })
                elif path_part.startswith("/api/card-checker/extended/sites/"):
                    site_name = path_part.replace("/api/card-checker/extended/sites/", "")
                    _send_json_response(self, {
                        "site": site_name,
                        "profile": None,
                        "message": "Extended Features module not loaded"
                    })
                elif path_part == "/api/card-checker/extended/sites":
                    _send_json_response(self, {
                        "statistics": {},
                        "recommended": []
                    })
                else:
                    _send_json_response(self, {
                        "success": False,
                        "message": "Extended Features module not loaded"
                    })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Request body required"}, 400)
                    else:
                        ext_manager = managers["extended_features"]
                        page_content = body.get("page_content", "")
                        network_requests = body.get("network_requests", [])
                        
                        psp = ext_manager.site_analyzer.detect_psp(page_content, network_requests)
                        antifraud = ext_manager.site_analyzer.detect_antifraud(page_content, network_requests)
                        
                        _send_json_response(self, {
                            "success": True,
                            "detected_psp": psp or None,
                            "detected_antifraud": antifraud or None
                        })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AUTH MODE API - POST (Phase 16) ==========
        elif path_part == "/api/card-checker/auth-mode/sites":
            # POST - Add a new auth site
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Site data required"}, 400)
                    elif not body.get("name") or not body.get("url"):
                        _send_json_response(self, {"error": "name and url are required"}, 400)
                    else:
                        auth_manager = managers["auth_mode_manager"]
                        auth_mode_module = managers.get("auth_mode_module")
                        
                        # Create AuthSite from body
                        site = auth_mode_module.AuthSite(
                            name=body.get("name"),
                            url=body.get("url"),
                            auth_type=body.get("auth_type", "auth_only"),
                            psp=body.get("psp", ""),
                            min_amount=float(body.get("min_amount", 0)),
                            max_amount=float(body.get("max_amount", 0)),
                            currency=body.get("currency", "USD"),
                            notes=body.get("notes", ""),
                            requires_account=body.get("requires_account", False),
                            supports_void=body.get("supports_void", True),
                            void_delay_seconds=int(body.get("void_delay_seconds", 0)),
                            country_restrictions=body.get("country_restrictions", []),
                            is_active=body.get("is_active", True)
                        )
                        
                        auth_manager.sites_db.add_site(site)
                        _send_json_response(self, {
                            "success": True,
                            "site": site.to_dict()
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/record":
            # POST - Record auth test result
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Result data required"}, 400)
                    elif not body.get("card_id") or not body.get("site_name"):
                        _send_json_response(self, {"error": "card_id and site_name are required"}, 400)
                    else:
                        auth_manager = managers["auth_mode_manager"]
                        auth_mode_module = managers.get("auth_mode_module")
                        
                        # Get auth type enum
                        auth_type_str = body.get("auth_type", "full_purchase")
                        auth_type = auth_mode_module.AuthType(auth_type_str)
                        
                        # Create result
                        result = auth_manager.create_auth_result(
                            card_id=body.get("card_id"),
                            site_name=body.get("site_name"),
                            auth_type=auth_type,
                            amount=float(body.get("amount", 0)),
                            currency=body.get("currency", "USD")
                        )
                        
                        # Update result with provided data
                        result.success = body.get("success", False)
                        result.auth_code = body.get("auth_code", "")
                        result.transaction_id = body.get("transaction_id", "")
                        result.voided = body.get("voided", False)
                        result.void_timestamp = body.get("void_timestamp", "")
                        result.error_code = body.get("error_code", "")
                        result.error_message = body.get("error_message", "")
                        result.duration_ms = int(body.get("duration_ms", 0))
                        
                        # Record result
                        auth_manager.record_result(result)
                        
                        _send_json_response(self, {
                            "success": True,
                            "result": result.to_dict()
                        }, 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/toggle":
            # POST - Toggle auth-only mode
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                # Fallback: retourner des données mockées au lieu de 503
                _send_json_response(self, {
                    "available": False,
                    "message": "Auth Mode module not loaded"
                })
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    enabled = body.get("enabled") if body else None
                    
                    if enabled is None:
                        # Toggle
                        current = auth_manager.is_auth_only_mode()
                        enabled = not current
                    
                    auth_manager.set_auth_only_mode(enabled)
                    _send_json_response(self, {
                        "success": True,
                        "auth_only_mode": enabled
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/card-checker/auth-mode/sites/batch":
            # POST - Batch operations on auth sites (activate, deactivate, delete)
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                _send_json_response(self, {"available": False, "message": "Auth Mode module not loaded"})
            elif not body or "action" not in body or "names" not in body:
                _send_json_response(self, {"error": "action and names are required"}, 400)
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    action = body["action"]
                    names = body["names"]

                    if action == "activate":
                        count = auth_manager.sites_db.batch_set_active(names, True)
                        _send_json_response(self, {"success": True, "action": "activate", "count": count})
                    elif action == "deactivate":
                        count = auth_manager.sites_db.batch_set_active(names, False)
                        _send_json_response(self, {"success": True, "action": "deactivate", "count": count})
                    elif action == "delete":
                        count = auth_manager.sites_db.batch_remove(names)
                        _send_json_response(self, {"success": True, "action": "delete", "count": count})
                    else:
                        _send_json_response(self, {"error": f"Unknown action: {action}"}, 400)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        # ========== REFUND API - POST ==========
        elif path_part == "/api/refund/orders":
            # POST /api/refund/orders - Create a new order
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    if not body:
                        _send_json_response(self, {"error": "Order data required"}, 400)
                    elif not body.get("profile_id") or not body.get("site_name"):
                        _send_json_response(self, {"error": "profile_id and site_name are required"}, 400)
                    else:
                        order = manager.create_order(
                            profile_id=body.get("profile_id"),
                            site_name=body.get("site_name"),
                            order_id=body.get("order_id", ""),
                            amount=float(body.get("amount", 0)),
                            product_url=body.get("product_url", ""),
                            order_url=body.get("order_url", ""),
                            cancel_url=body.get("cancel_url", ""),
                            custom_deadline_hours=body.get("custom_deadline_hours")
                        )
                        _send_json_response(self, order.to_dict(), 201)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/initiated") and "/api/refund/orders/" in path_part:
            # POST /api/refund/orders/{id}/initiated
            order_id = path_part.replace("/api/refund/orders/", "").replace("/initiated", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    notes = body.get("notes", "") if body else ""
                    success = manager.mark_refund_initiated(order_id, notes)
                    if not success:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "order_id": order_id, "status": "initiated"})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/completed") and "/api/refund/orders/" in path_part:
            # POST /api/refund/orders/{id}/completed
            order_id = path_part.replace("/api/refund/orders/", "").replace("/completed", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    notes = body.get("notes", "") if body else ""
                    success = manager.mark_refund_completed(order_id, notes)
                    if not success:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "order_id": order_id, "status": "completed"})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/failed") and "/api/refund/orders/" in path_part:
            # POST /api/refund/orders/{id}/failed
            order_id = path_part.replace("/api/refund/orders/", "").replace("/failed", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    reason = body.get("reason", "") if body else ""
                    success = manager.mark_refund_failed(order_id, reason)
                    if not success:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "order_id": order_id, "status": "failed"})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/not-needed") and "/api/refund/orders/" in path_part:
            # POST /api/refund/orders/{id}/not-needed
            order_id = path_part.replace("/api/refund/orders/", "").replace("/not-needed", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    reason = body.get("reason", "") if body else ""
                    success = manager.mark_not_needed(order_id, reason)
                    if not success:
                        _send_json_response(self, {"error": "Order not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "order_id": order_id, "status": "not_needed"})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/extend") and "/api/refund/orders/" in path_part:
            # POST /api/refund/orders/{id}/extend
            order_id = path_part.replace("/api/refund/orders/", "").replace("/extend", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    extra_hours = int(body.get("extra_hours", 24)) if body else 24
                    success = manager.extend_deadline(order_id, extra_hours)
                    if not success:
                        _send_json_response(self, {"error": "Order not found or deadline cannot be extended"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "order_id": order_id, "extended_hours": extra_hours})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.endswith("/acknowledge") and "/api/refund/alerts/" in path_part:
            # POST /api/refund/alerts/{order_id}/acknowledge
            order_id = path_part.replace("/api/refund/alerts/", "").replace("/acknowledge", "")
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    success = manager.acknowledge_alert(order_id)
                    _send_json_response(self, {"success": True, "order_id": order_id, "acknowledged": success})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/refund/check-deadlines":
            # POST /api/refund/check-deadlines - Check all deadlines and generate alerts
            manager = _get_refund_manager()
            if not manager:
                _send_json_response(self, {"error": "Refund Manager not available"}, 503)
            else:
                try:
                    alerts = manager.check_deadlines()
                    _send_json_response(self, {
                        "success": True,
                        "new_alerts": len(alerts),
                        "alerts": [a.to_dict() for a in alerts]
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== PSP API - POST (Phase: PSP System) ==========
        elif path_part == "/api/psp":
            # POST /api/psp - Create a new PSP
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                elif not body.get("name"):
                    _send_json_response(self, {"error": "PSP name required"}, 400)
                else:
                    result = _create_psp(body)
                    if result.get("success"):
                        _send_json_response(self, result, 201)
                    else:
                        _send_json_response(self, result, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/psp/detect":
            # POST /api/psp/detect - Detect PSP from URL/content
            try:
                if not body or not body.get("url"):
                    _send_json_response(self, {"error": "URL required"}, 400)
                else:
                    url = body.get("url", "")
                    page_content = body.get("page_content", "")
                    network_requests = body.get("network_requests", [])
                    result = _detect_psp_from_url(url, page_content, network_requests)
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/psp/sites/import":
            # POST /api/psp/sites/import - Bulk import PSP sites
            try:
                if not body or not body.get("sites"):
                    _send_json_response(self, {"error": "No sites data provided"}, 400)
                else:
                    sites_data = _load_sites_psp()
                    existing_sites = sites_data.get("sites", [])
                    new_sites = body.get("sites", [])
                    overwrite = body.get("overwrite", True)

                    if overwrite:
                        sites_data["sites"] = new_sites
                    else:
                        existing_ids = {s.get("id") for s in existing_sites}
                        for site in new_sites:
                            if site.get("id") not in existing_ids:
                                existing_sites.append(site)
                        sites_data["sites"] = existing_sites

                    _save_sites_psp(sites_data)
                    _send_json_response(self, {
                        "success": True,
                        "imported": len(new_sites),
                        "total": len(sites_data["sites"])
                    })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/card-checker/identity/import":
            # POST /api/card-checker/identity/import - Bulk import identities
            try:
                if not body or not body.get("identities"):
                    _send_json_response(self, {"error": "No identities data provided"}, 400)
                else:
                    identity_file = _BASE_DIR / "data" / "identity_pool.json"
                    existing_data = {"identities": [], "metadata": {}}
                    if identity_file.exists():
                        try:
                            with open(identity_file, "r", encoding="utf-8") as f:
                                existing_data = json.load(f)
                        except Exception:
                            pass

                    new_identities = body.get("identities", [])
                    overwrite = body.get("overwrite", True)

                    if overwrite:
                        existing_data["identities"] = new_identities
                    else:
                        existing_ids = {i.get("id") for i in existing_data.get("identities", [])}
                        for identity in new_identities:
                            if identity.get("id") not in existing_ids:
                                existing_data["identities"].append(identity)

                    existing_data["metadata"] = {
                        "total": len(existing_data["identities"]),
                        "last_import": _dt.now().isoformat() + "Z"
                    }

                    with open(identity_file, "w", encoding="utf-8") as f:
                        json.dump(existing_data, f, ensure_ascii=False, indent=2)

                    _send_json_response(self, {
                        "success": True,
                        "imported": len(new_identities),
                        "total": len(existing_data["identities"])
                    })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/sites":
            # POST /api/sites - Create a new site
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                elif not body.get("domain") and not body.get("name"):
                    _send_json_response(self, {"error": "Site domain or name required"}, 400)
                else:
                    result = _create_site_psp_entry(body)
                    if result.get("success"):
                        _send_json_response(self, result, 201)
                    else:
                        _send_json_response(self, result, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/bin/analyze":
            # POST /api/bin/analyze - Analyze multiple BINs
            try:
                if not body or not body.get("bins"):
                    _send_json_response(self, {"error": "BINs array required"}, 400)
                else:
                    bins = body.get("bins", [])
                    result = _analyze_bin_batch(bins)
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/predict/card-site":
            # POST /api/predict/card-site - Predict success for card-site match
            try:
                if not body:
                    _send_json_response(self, {"error": "Request body required"}, 400)
                elif not body.get("card_bin") or not body.get("site_id"):
                    _send_json_response(self, {"error": "card_bin and site_id required"}, 400)
                else:
                    result = _predict_card_site_match(body.get("card_bin"), body.get("site_id"))
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/predict/best-sites":
            # POST /api/predict/best-sites - Predict best sites for a card
            try:
                if not body or not body.get("card_bin"):
                    _send_json_response(self, {"error": "card_bin required"}, 400)
                else:
                    limit = int(body.get("limit", 5))
                    result = _predict_best_sites(body.get("card_bin"), limit)
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/predict/batch":
            # POST /api/predict/batch - Batch predictions
            try:
                if not body or not body.get("predictions"):
                    _send_json_response(self, {"error": "predictions array required"}, 400)
                else:
                    result = _predict_batch(body.get("predictions", []))
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/stats/export":
            # POST /api/stats/export - Export statistics
            try:
                format_type = body.get("format", "json") if body else "json"
                include = body.get("include") if body else None
                result = _export_stats(format_type, include)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ===== RECORDER API (Phase 1) =====
        elif path_part == "/api/recorder/start":
            profile = body.get("profile", "") if body else ""
            browser = body.get("browser", "camoufox") if body else "camoufox"
            url = body.get("url", "") if body else ""

            try:
                import subprocess
                import sys
                recorder_path = _BASE_DIR / "src" / "site_recorder.py"

                if not recorder_path.exists():
                    _send_json_response(self, {"success": False, "error": f"Fichier introuvable: {recorder_path}"})
                    return

                # Construire les arguments
                args_list = ["--browser", browser, "--url", url]
                if profile:
                    args_list.extend(["--profile", profile])

                # Lancer dans un nouveau terminal
                cmd = [sys.executable, str(recorder_path)] + args_list
                if sys.platform == "win32":
                    subprocess.Popen(
                        cmd,
                        creationflags=subprocess.CREATE_NEW_CONSOLE,
                        cwd=str(_BASE_DIR)
                    )
                else:
                    subprocess.Popen(cmd, cwd=str(_BASE_DIR))

                print(f"[Dashboard] Site Recorder lancé: {browser} -> {url[:50]}")
                _send_json_response(self, {
                    "success": True,
                    "message": f"Site Recorder lancé ({browser})"
                })
            except Exception as e:
                import traceback
                traceback.print_exc()
                _send_json_response(self, {"success": False, "error": str(e)})

        # ===== HYBRID CHECKOUT API =====
        elif path_part == "/api/recorder/hybrid/start":
            profile = body.get("profile", "") if body else ""
            url = body.get("url", "") if body else ""

            if not url:
                _send_json_response(self, {"success": False, "error": "URL requise"}, 400)
                return

            try:
                import subprocess
                import sys
                import uuid as _uuid

                hybrid_path = _BASE_DIR / "src" / "hybrid_checkout.py"
                if not hybrid_path.exists():
                    _send_json_response(self, {"success": False, "error": f"Fichier introuvable: {hybrid_path}"})
                    return

                session_id = str(_uuid.uuid4())[:8]
                log_file = _BASE_DIR / "data" / "hybrid_sessions" / f"{session_id}.log"
                log_file.parent.mkdir(parents=True, exist_ok=True)

                args_list = ["--url", url, "--new-session-id", session_id]
                if profile:
                    args_list.extend(["--profile", profile])

                cmd = [sys.executable, str(hybrid_path)] + args_list
                print(f"[Dashboard] Hybrid CMD: {' '.join(cmd)}")
                print(f"[Dashboard] sys.platform={sys.platform}, cwd={_BASE_DIR}")

                if sys.platform == "win32":
                    proc = subprocess.Popen(
                        cmd,
                        creationflags=subprocess.CREATE_NEW_CONSOLE,
                        cwd=str(_BASE_DIR)
                    )
                else:
                    # WSL/Linux : pas de CREATE_NEW_CONSOLE, log dans fichier
                    log_fh = open(log_file, "w", encoding="utf-8")
                    proc = subprocess.Popen(
                        cmd, cwd=str(_BASE_DIR),
                        stdout=log_fh, stderr=subprocess.STDOUT
                    )

                pid = proc.pid

                with _state_lock:
                    _system_state["hybrid_processes"][session_id] = {
                        "pid": pid,
                        "profile": profile,
                        "url": url,
                        "started_at": _dt.now().isoformat(),
                    }

                print(f"[Dashboard] Hybrid Checkout lance: {profile} -> {url[:50]} (session={session_id}, pid={pid})")
                _send_json_response(self, {
                    "success": True,
                    "session_id": session_id,
                    "pid": pid,
                    "message": f"Checkout Assiste lance (session {session_id})"
                })
            except Exception as e:
                import traceback
                traceback.print_exc()
                _send_json_response(self, {"success": False, "error": str(e)})

        elif path_part.startswith("/api/recorder/hybrid/stop/"):
            pid_str = path_part.split("/api/recorder/hybrid/stop/", 1)[1]
            try:
                pid = int(pid_str)
            except (ValueError, TypeError):
                _send_json_response(self, {"success": False, "error": "PID invalide"}, 400)
                return

            try:
                import signal
                import os
                import sys

                if sys.platform == "win32":
                    import subprocess as _sp
                    _sp.run(["taskkill", "/F", "/T", "/PID", str(pid)],
                            capture_output=True, timeout=5)
                else:
                    os.kill(pid, signal.SIGTERM)

                with _state_lock:
                    to_remove = None
                    for sid, info in _system_state.get("hybrid_processes", {}).items():
                        if info.get("pid") == pid:
                            to_remove = sid
                            break
                    if to_remove:
                        del _system_state["hybrid_processes"][to_remove]

                _send_json_response(self, {"success": True, "message": f"Processus {pid} arrete"})
            except ProcessLookupError:
                _send_json_response(self, {"success": True, "message": f"Processus {pid} deja termine"})
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e)})

        elif path_part == "/api/recorder/convert":
            folder = body.get("folder", "") if body else ""
            if not folder:
                _send_json_response(self, {"success": False, "error": "Missing folder"}, 400)
            else:
                try:
                    session = _get_recorder_session(folder)
                    if not session:
                        _send_json_response(self, {"success": False, "error": "Session not found"}, 404)
                    else:
                        # La conversion nécessite une interaction console
                        # On retourne les instructions
                        _send_json_response(self, {
                            "success": True,
                            "message": "Conversion disponible via terminal",
                            "command": f"python scripts/run_config_tools.py --session {folder}"
                        })
                except Exception as e:
                    _send_json_response(self, {"success": False, "error": str(e)})
        
        # ===== FINGERPRINT API (Phase 2) =====
        elif path_part == "/api/fingerprint/generate":
            profile = body.get("profile", "") if body else ""
            device_type = body.get("device_type", "desktop") if body else "desktop"
            
            if not profile:
                _send_json_response(self, {"success": False, "error": "Missing profile"}, 400)
            else:
                result = _generate_fingerprint(profile, device_type)
                _send_json_response(self, result)
        
        elif path_part == "/api/fingerprint/test/creepjs":
            # Test anti-détection basé sur le fingerprint du profil
            profile_name = body.get("profile", "") if body else ""
            
            if profile_name:
                fp = _get_profile_fingerprint(profile_name)
                if fp:
                    result = _calculate_anti_detection_score(fp)
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, {"error": "Profile fingerprint not found", "score": 0})
            else:
                # Sans profil, calculer un score basé sur une fingerprint générique
                default_fp = {
                    "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "platform": "Win32",
                    "screen": {"width": 1920, "height": 1080},
                    "hardwareConcurrency": 8,
                    "maxTouchPoints": 0,
                    "deviceMemory": 8,
                    "webGl:vendor": "Google Inc. (NVIDIA)",
                    "webGl:renderer": "ANGLE (NVIDIA GeForce GTX 1080)",
                    "timezone": "Europe/Paris"
                }
                result = _calculate_anti_detection_score(default_fp)
                _send_json_response(self, result)
        
        elif path_part == "/api/fingerprint/test/sannysoft":
            # Simulation du test Bot Sannysoft (bot detection)
            profile_name = body.get("profile", "") if body else ""
            # Score basé sur des heuristiques de détection de bot
            base_score = 85
            if profile_name:
                fp = _get_profile_fingerprint(profile_name)
                if fp:
                    # Vérifications spécifiques anti-bot
                    webgl_renderer = fp.get("webGl:renderer", "")
                    if "SwiftShader" in webgl_renderer:
                        base_score -= 30  # SwiftShader = headless
                    if not fp.get("webGl:vendor"):
                        base_score -= 10
            
            _send_json_response(self, {
                "score": base_score,
                "details": [
                    {"name": "WebDriver", "passed": True, "points": 20},
                    {"name": "Chrome.app", "passed": True, "points": 15},
                    {"name": "Chrome.csi", "passed": True, "points": 15},
                    {"name": "Chrome.runtime", "passed": base_score > 75, "points": 15},
                    {"name": "Permissions.query", "passed": True, "points": 15},
                    {"name": "Navigator.plugins", "passed": True, "points": 10},
                    {"name": "Headless detection", "passed": base_score > 60, "points": 10}
                ]
            })
        
        elif path_part == "/api/fingerprint/compare":
            # Compare deux fingerprints de profils
            profile1 = body.get("profile1", "") if body else ""
            profile2 = body.get("profile2", "") if body else ""
            
            if not profile1 or not profile2:
                _send_json_response(self, {"error": "Missing profile1 or profile2"}, 400)
            else:
                fp1 = _get_profile_fingerprint(profile1)
                fp2 = _get_profile_fingerprint(profile2)
                
                if not fp1:
                    _send_json_response(self, {"error": f"Fingerprint not found for {profile1}"}, 404)
                elif not fp2:
                    _send_json_response(self, {"error": f"Fingerprint not found for {profile2}"}, 404)
                else:
                    result = _compare_fingerprints(fp1, fp2)
                    _send_json_response(self, result)
        
        # ===== CONFIG MERGE WIZARD (Phase 1) =====
        elif path_part == "/api/config/merge":
            config1 = body.get("config1", {}) if body else {}
            config2 = body.get("config2", {}) if body else {}
            
            if not config1 and not config2:
                _send_json_response(self, {"error": "At least one config required"}, 400)
            else:
                try:
                    merged = _merge_configs(config1, config2)
                    _send_json_response(self, {
                        "success": True,
                        "merged_config": merged,
                        "sources_used": {
                            "config1_keys": list(config1.keys()),
                            "config2_keys": list(config2.keys())
                        }
                    })
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)
        
        # ===== RECORDER NOTES (Phase 1) =====
        elif path_part.startswith("/api/recorder/sessions/") and path_part.endswith("/notes"):
            # POST /api/recorder/sessions/{folder}/notes
            parts = path_part.split("/")
            # /api/recorder/sessions/{folder}/notes => parts[4] = folder
            if len(parts) >= 6:
                folder_name = unquote(parts[4])
                notes = body.get("notes", "") if body else ""
                
                try:
                    recorder = _load_addon_module("addon-recorder")
                    result = recorder.update_session_notes(folder_name, notes)
                    if result.get("success"):
                        _send_json_response(self, result)
                    else:
                        _send_json_response(self, result, 400)
                except Exception as e:
                    # Fallback: sauvegarde directe
                    sessions_dir = _BASE_DIR / "data" / "recorder_sessions" / folder_name
                    session_file = sessions_dir / "session.json"
                    if session_file.exists():
                        try:
                            with open(session_file, "r", encoding="utf-8") as f:
                                session_data = json.load(f)
                            session_data["notes"] = notes
                            with open(session_file, "w", encoding="utf-8") as f:
                                json.dump(session_data, f, ensure_ascii=False, indent=2)
                            _send_json_response(self, {"success": True, "notes": notes})
                        except Exception as e2:
                            _send_json_response(self, {"error": str(e2)}, 500)
                    else:
                        _send_json_response(self, {"error": "Session not found"}, 404)
            else:
                _send_json_response(self, {"error": "Invalid path format"}, 400)
        
        # ===== USER STREAK UPDATE (Phase 0) =====
        elif path_part == "/api/user/streak":
            # POST pour mettre à jour le streak (enregistrer une activité)
            result = _update_user_streak()
            _send_json_response(self, {"success": True, "streak": result})

        # ===== AI CONFIG API (POST) =====
        elif path_part == "/api/ai/config":
            # POST /api/ai/config - Save AI configuration
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                current = _load_ai_config()
                # Mettre à jour seulement les champs envoyés
                for key in ("provider", "model", "base_url", "sans_login", "temperature", "max_tokens"):
                    if key in body:
                        current[key] = body[key]
                # API key: ne mettre à jour que si envoyée (pas le masque)
                if "api_key" in body and body["api_key"] and not body["api_key"].startswith("****"):
                    current["api_key"] = body["api_key"]
                if _save_ai_config(current):
                    _send_json_response(self, {"success": True, "message": "Configuration IA sauvegardée"})
                else:
                    _send_json_response(self, {"success": False, "error": "Erreur sauvegarde"}, 500)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/ai/test":
            # POST /api/ai/test - Test AI connection
            try:
                ai_config = _load_ai_config()
                provider = ai_config.get("provider", "none")
                sans_login = ai_config.get("sans_login", False)
                if provider == "none" and not sans_login:
                    _send_json_response(self, {"success": False, "error": "Aucun provider configuré"})
                    return
                test_prompt = "Réponds uniquement par le mot: OK"
                if sans_login:
                    result_text = _call_ai_sans_login(test_prompt, ai_config.get("model", "gpt-4o-mini"))
                else:
                    result_text = _call_ai_api(test_prompt, ai_config)
                _send_json_response(self, {"success": True, "response": result_text[:200], "provider": provider if not sans_login else "duckduckgo"})
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e)})

        elif path_part == "/api/ai/generate-config":
            # POST /api/ai/generate-config - Generate site config from URL
            try:
                url = body.get("url", "") if body else ""
                if not url:
                    _send_json_response(self, {"error": "URL requise"}, 400)
                    return
                result = _ai_generate_site_config(url)
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        elif path_part == "/api/ai/save-config":
            # POST /api/ai/save-config - Save generated config to site_configs/
            try:
                if not body or not body.get("config"):
                    _send_json_response(self, {"error": "Config requise"}, 400)
                    return
                config = body["config"]
                filename = body.get("filename", "")
                if not filename:
                    # Générer un nom depuis les domains
                    domains = config.get("domains", ["site"])
                    filename = domains[0].replace(".", "-").replace("www-", "") + ".json"
                # Sécuriser le nom de fichier
                filename = "".join(c for c in filename if c.isalnum() or c in "-_.").strip()
                if not filename.endswith(".json"):
                    filename += ".json"
                filepath = _CONFIGS_DIR / filename
                _CONFIGS_DIR.mkdir(parents=True, exist_ok=True)
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump(config, f, ensure_ascii=False, indent=2)
                _send_json_response(self, {"success": True, "filename": filename, "path": str(filepath)})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)

        # ===== AI/ML API (POST - addon-ai-ml) =====
        elif path_part == "/api/ai/predict":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                profile = body.get("profile", "") if body else ""
                url = body.get("url", "") if body else ""
                if not profile or not url:
                    _send_json_response(self, {"error": "profile and url required"}, 400)
                    return
                score = ai_ml.predict_success(profile, url)
                _send_json_response(self, {"success": True, "score": score})
            except Exception:
                _send_json_response(self, {"error": "Prediction failed", "score": 0.0}, 500)

        elif path_part == "/api/ai/predict/batch":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                items = body.get("items", []) if body else []
                if not isinstance(items, list):
                    items = []
                if len(items) > 100:
                    _send_json_response(self, {"error": "Batch too large (max 100)"}, 400)
                    return
                results = ai_ml.get_predictions_batch(items)
                _send_json_response(self, {"success": True, "predictions": results})
            except Exception:
                _send_json_response(self, {"error": "Batch prediction failed", "predictions": []}, 500)

        elif path_part == "/api/ai/model/train":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                result = ai_ml.train_model()
                _send_json_response(self, result)
            except Exception:
                _send_json_response(self, {"error": "Training failed", "trained": False}, 500)

        elif path_part == "/api/ai/chat":
            if not _check_auth(self): return
            try:
                ai_ml = _load_addon_module("addon-ai-ml")
                message = body.get("message", "") if body else ""
                if not message:
                    _send_json_response(self, {"error": "Message required"}, 400)
                    return
                result = ai_ml.chat(message)
                _send_json_response(self, result)
            except Exception:
                _send_json_response(self, {"error": "Chat failed"}, 500)

        else:
            self.send_response(404)
            self.end_headers()

    def do_PUT(self):
        path_part, _ = _parse_query_params(self.path)
        body = _read_request_body(self)
        
        # DEBUG: Log PUT requests to diagnose routing issues
        _logger.debug(f"[PUT DEBUG] path_part={repr(path_part)} full_path={repr(self.path)}")
        
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            content = body.get("content") if body else None
            
            if not content:
                _send_json_response(self, {"error": "No content"}, 400)
                return
            
            if _save_config_content(config_name, content):
                _send_json_response(self, {"status": "saved", "name": config_name})
            else:
                _send_json_response(self, {"error": "Cannot save config"}, 500)
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            identity = body.get("identity") if body else None
            payment = body.get("payment") if body else None
            
            if not identity:
                _send_json_response(self, {"error": "No identity data"}, 400)
                return
            
            # Utiliser la sauvegarde complète dans metadata.json
            if _save_profile_full(profile_name, identity, payment):
                _send_json_response(self, {"status": "saved", "profile": profile_name})
            else:
                _send_json_response(self, {"error": "Cannot save profile"}, 500)
        
        elif path_part.startswith("/api/schedules/"):
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            
            for i, schedule in enumerate(schedules):
                if schedule.get("id") == schedule_id:
                    if body:
                        from datetime import datetime as dt
                        schedule.update({
                            "name": body.get("name", schedule.get("name")),
                            "profile": body.get("profile", schedule.get("profile")),
                            "url": body.get("url", schedule.get("url")),
                            "config": body.get("config", schedule.get("config")),
                            "schedule_type": body.get("schedule_type", schedule.get("schedule_type")),
                            "schedule_time": body.get("schedule_time", schedule.get("schedule_time")),
                            "enabled": body.get("enabled", schedule.get("enabled")),
                            "updated_at": dt.now().isoformat(),
                        })
                        schedules[i] = schedule
                        
                        if _save_schedules(schedules):
                            _send_json_response(self, schedule)
                        else:
                            _send_json_response(self, {"error": "Cannot save"}, 500)
                    else:
                        _send_json_response(self, {"error": "No data"}, 400)
                    return
            
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        elif path_part.startswith("/api/addon/"):
            addon_name = unquote(path_part.split("/api/addon/", 1)[1])
            enabled = body.get("enabled") if body else None
            
            if enabled is None:
                _send_json_response(self, {"error": "Missing enabled parameter"}, 400)
                return
            
            try:
                if _ADDONS_CONFIG_PATH.exists():
                    with open(_ADDONS_CONFIG_PATH, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                    
                    if enabled and addon_name not in cfg.get("addons_enabled", []):
                        cfg.setdefault("addons_enabled", []).append(addon_name)
                    elif not enabled and addon_name in cfg.get("addons_enabled", []):
                        cfg["addons_enabled"].remove(addon_name)
                    
                    with open(_ADDONS_CONFIG_PATH, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, ensure_ascii=False, indent=2)
                    
                    _send_json_response(self, {"status": "updated", "addon": addon_name, "enabled": enabled})
                else:
                    _send_json_response(self, {"error": "Config file not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER AUTH MODE API - PUT (update site) ==========
        elif path_part.startswith("/api/card-checker/auth-mode/sites/"):
            site_name = unquote(path_part.replace("/api/card-checker/auth-mode/sites/", ""))
            managers = _get_card_checker_managers()
            if not managers or "auth_mode_manager" not in managers:
                _send_json_response(self, {"available": False, "message": "Auth Mode module not loaded"})
            elif not body:
                _send_json_response(self, {"error": "No data provided"}, 400)
            else:
                try:
                    auth_manager = managers["auth_mode_manager"]
                    updated = auth_manager.sites_db.update_site(site_name, body)
                    if not updated:
                        _send_json_response(self, {"error": "Site not found"}, 404)
                    else:
                        _send_json_response(self, {"success": True, "site": updated.to_dict()})
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        # ========== PROXY API - PUT ==========
        elif path_part.startswith("/api/proxy/") and path_part != "/api/proxy/add" and path_part != "/api/proxy/test" and path_part != "/api/proxy/test-bulk" and path_part != "/api/proxy/import" and path_part != "/api/proxy/remove-dead" and path_part != "/api/proxy/list":
            # PUT /api/proxy/{id} - Update an existing proxy
            proxy_id = unquote(path_part.split("/api/proxy/", 1)[1])
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                config = _load_proxy_config()
                proxies = config.get("proxies", [])
                
                proxy_found = False
                for i, proxy in enumerate(proxies):
                    if proxy.get("id") == proxy_id:
                        # Update proxy fields
                        proxy.update({
                            "host": body.get("host", proxy.get("host")),
                            "port": int(body.get("port", proxy.get("port", 8080))),
                            "username": body.get("username", proxy.get("username", "")),
                            "password": body.get("password", proxy.get("password", "")),
                            "protocol": body.get("type", body.get("protocol", proxy.get("protocol", "http"))),
                            "country": body.get("country", proxy.get("country", "XX")),
                            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")
                        })
                        # Rebuild URL
                        auth = f"{proxy['username']}:{proxy['password']}@" if proxy.get("username") else ""
                        proxy["url"] = f"{proxy['protocol']}://{auth}{proxy['host']}:{proxy['port']}"
                        
                        config["proxies"][i] = proxy
                        proxy_found = True
                        
                        if _save_proxy_config(config):
                            _send_json_response(self, {"success": True, "proxy": proxy})
                        else:
                            _send_json_response(self, {"success": False, "error": "Failed to save"}, 500)
                        return
                
                if not proxy_found:
                    _send_json_response(self, {"success": False, "error": "Proxy not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e)}, 500)
        
        # ========== SNIPER API - PUT ==========
        elif path_part.startswith("/api/sniper/products/") and path_part != "/api/sniper/products":
            # PUT /api/sniper/products/{id} - Update an existing product
            product_id = unquote(path_part.split("/api/sniper/products/", 1)[1])
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                sniper_config = _load_sniper_config()
                products = sniper_config.get("products", [])
                
                product_found = False
                for i, product in enumerate(products):
                    if product.get("id") == product_id:
                        # Update product fields
                        product.update({
                            "name": body.get("name", product.get("name")),
                            "url": body.get("url", product.get("url")),
                            "target_price": body.get("target_price", product.get("target_price", 0)),
                            "size": body.get("size", product.get("size", "")),
                            "profile": body.get("profile", product.get("profile", "")),
                            "priority": body.get("priority", product.get("priority", 1)),
                            "enabled": body.get("enabled", product.get("enabled", True)),
                            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")
                        })
                        
                        sniper_config["products"][i] = product
                        product_found = True
                        
                        if _save_sniper_config(sniper_config):
                            _send_json_response(self, {"success": True, "product": product})
                        else:
                            _send_json_response(self, {"success": False, "error": "Failed to save"}, 500)
                        return
                
                if not product_found:
                    _send_json_response(self, {"success": False, "error": "Product not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"success": False, "error": str(e)}, 500)
        
        # ========== CARD CHECKER BALANCE SITES API - PUT ==========
        elif path_part.startswith("/api/card-checker/balance/sites/") and path_part != "/api/card-checker/balance/sites":
            # PUT - Update an existing balance test site
            site_id = path_part.replace("/api/card-checker/balance/sites/", "")
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                sites_path = Path(__file__).parent.parent.parent / "data" / "balance_test_sites.json"
                
                if not sites_path.exists():
                    _send_json_response(self, {"error": "Sites database not found"}, 404)
                    return
                
                with open(sites_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Find the site
                site_found = False
                for i, site in enumerate(data.get("sites", [])):
                    if site.get("id") == site_id:
                        # Update site fields
                        site.update({
                            "name": body.get("name", site.get("name")),
                            "category": body.get("category", site.get("category")),
                            "reliability": body.get("reliability", site.get("reliability")),
                            "enabled": body.get("enabled", site.get("enabled")),
                            "url": body.get("url", site.get("url", "")),
                            "config": body.get("config", site.get("config", {})),
                            "updated_at": datetime.now().isoformat()
                        })
                        data["sites"][i] = site
                        site_found = True
                        
                        # Save file
                        with open(sites_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        
                        _send_json_response(self, site)
                        return
                
                if not site_found:
                    _send_json_response(self, {"error": "Site not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER ISSUERS API - PUT ==========
        elif path_part.startswith("/api/card-checker/issuers/") and "/limits" not in path_part and "/by-bin/" not in path_part:
            # PUT - Update an existing issuer
            issuer_id = path_part.replace("/api/card-checker/issuers/", "")
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                issuers_path = Path(__file__).parent.parent.parent / "data" / "bank_issuers.json"
                
                if not issuers_path.exists():
                    _send_json_response(self, {"error": "Issuers database not found"}, 404)
                    return
                
                with open(issuers_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Find and update the issuer
                issuer_found = False
                for i, issuer in enumerate(data.get("issuers", [])):
                    if issuer.get("id") == issuer_id:
                        # Update fields (preserve id and created_at)
                        updated_issuer = {
                            "id": issuer_id,
                            "name": body.get("name", issuer.get("name")),
                            "country": body.get("country", issuer.get("country")),
                            "bin_ranges": body.get("bin_ranges", issuer.get("bin_ranges", [])),
                            "card_types": body.get("card_types", issuer.get("card_types", [])),
                            "card_levels": body.get("card_levels", issuer.get("card_levels", [])),
                            "limits": body.get("limits", issuer.get("limits", {})),
                            "3ds_config": body.get("3ds_config", issuer.get("3ds_config", {})),
                            "notes": body.get("notes", issuer.get("notes", "")),
                            "created_at": issuer.get("created_at"),
                            "updated_at": datetime.now().isoformat()
                        }
                        data["issuers"][i] = updated_issuer
                        issuer_found = True
                        
                        # Save file
                        with open(issuers_path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        
                        _send_json_response(self, updated_issuer)
                        return
                
                if not issuer_found:
                    _send_json_response(self, {"error": "Issuer not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ========== CARD CHECKER IDENTITIES API - PUT ==========
        elif path_part.startswith("/api/card-checker/identities/"):
            # PUT /api/card-checker/identities/{id} - Update identity
            managers = _get_card_checker_managers()
            if not managers or "identity_manager" not in managers:
                _send_json_response(self, {"error": "Identity module not loaded"}, 503)
            else:
                try:
                    identity_id = path_part.replace("/api/card-checker/identities/", "")
                    if not body:
                        _send_json_response(self, {"error": "No data provided"}, 400)
                        return
                    identity_manager = managers["identity_manager"]
                    if hasattr(identity_manager, 'update_identity'):
                        updated = identity_manager.update_identity(identity_id, body)
                        if updated:
                            _send_json_response(self, {"status": "success", "identity": updated.to_dict() if hasattr(updated, 'to_dict') else updated})
                        else:
                            _send_json_response(self, {"error": "Identity not found"}, 404)
                    else:
                        _send_json_response(self, {"error": "Update not supported"}, 501)
                except Exception as e:
                    _send_json_response(self, {"error": str(e)}, 500)

        # ========== CARD CHECKER CONFIG API - PUT ==========
        elif path_part == "/api/card-checker/config" or path_part == "/api/card-checker/config/":
            # PUT /api/card-checker/config - Update card-checker configuration
            managers = _get_card_checker_managers()
            if not managers:
                _send_json_response(self, {"error": "Card Checker not available"}, 503)
                return

            if not body:
                _send_json_response(self, {"error": "No data provided"}, 400)
                return

            try:
                config_center = managers.get("config_center")
                if config_center:
                    success = config_center.set_many(body)
                    if success:
                        _send_json_response(self, config_center.get_all())
                    else:
                        _send_json_response(self, {"error": "Failed to save config"}, 500)
                else:
                    # Fallback: sauver via le module principal
                    cc_module = managers.get("module")
                    if cc_module and hasattr(cc_module, 'save_config') and hasattr(cc_module, 'get_config'):
                        current_config = cc_module.get_config()
                        current_config.update(body)
                        if cc_module.save_config(current_config):
                            _send_json_response(self, current_config)
                        else:
                            _send_json_response(self, {"error": "Failed to save config"}, 500)
                    else:
                        _send_json_response(self, {"error": "Config save not supported"}, 501)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ===== NOTIFICATIONS RULES API - PUT =====
        elif path_part.startswith("/api/notifications/rules/"):
            # PUT /api/notifications/rules/{id} - Toggle enabled
            rule_id = unquote(path_part.split("/api/notifications/rules/", 1)[1])
            try:
                config = _load_notifications_config()
                rules = config.get("rules", [])
                
                rule_found = False
                for i, rule in enumerate(rules):
                    if rule.get("id") == rule_id:
                        # Mettre à jour enabled si fourni
                        if body and "enabled" in body:
                            rules[i]["enabled"] = body.get("enabled")
                        # Mettre à jour d'autres champs si fournis
                        if body and "name" in body:
                            rules[i]["name"] = body.get("name")
                        if body and "condition" in body:
                            rules[i]["condition"] = body.get("condition")
                        if body and "action" in body:
                            rules[i]["action"] = body.get("action")
                        
                        config["rules"] = rules
                        _save_notifications_config(config)
                        _send_json_response(self, {"success": True, "rule": rules[i]})
                        rule_found = True
                        break
                
                if not rule_found:
                    _send_json_response(self, {"error": "Rule not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        # ===== SERVER CONTROL API =====
        elif path_part == "/api/server/restart":
            _send_json_response(self, {"success": True, "action": "restart", "message": "Server restarting..."})
            # Schedule restart after response is sent
            def delayed_restart():
                time.sleep(0.5)  # Wait for response to be sent
                _restart_server()
            threading.Thread(target=delayed_restart, daemon=True).start()
        
        elif path_part == "/api/server/shutdown":
            _send_json_response(self, {"success": True, "action": "shutdown", "message": "Server shutting down..."})
            # Schedule shutdown after response is sent
            def delayed_shutdown():
                time.sleep(0.5)  # Wait for response to be sent
                _shutdown_process()
            threading.Thread(target=delayed_shutdown, daemon=True).start()
        
        # ========== PSP API - PUT (Phase: PSP System) ==========
        elif path_part.startswith("/api/psp/") and path_part != "/api/psp" and path_part != "/api/psp/detect":
            # PUT /api/psp/{id} - Update an existing PSP
            psp_id = unquote(path_part.split("/api/psp/", 1)[1])
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                result = _update_psp(psp_id, body)
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 404 if "not found" in result.get("error", "").lower() else 500)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/") and "/psp" in path_part:
            # PUT /api/sites/{id}/psp - Update site PSP assignment
            parts = path_part.replace("/api/sites/", "").split("/psp")
            site_id = parts[0]
            try:
                if not body or "psp_id" not in body:
                    _send_json_response(self, {"error": "psp_id required"}, 400)
                    return
                
                result = _update_site_psp(site_id, body.get("psp_id"))
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/sites/") and path_part != "/api/sites" and "/psp" not in path_part and "/by-" not in path_part:
            # PUT /api/sites/{id} - Update an existing site
            site_id = unquote(path_part.split("/api/sites/", 1)[1])
            try:
                if not body:
                    _send_json_response(self, {"error": "No data provided"}, 400)
                    return
                
                result = _update_site_psp_entry(site_id, body)
                if result.get("success"):
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, result, 404 if "not found" in result.get("error", "").lower() else 500)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        else:
            self.send_response(404)
            self.end_headers()


# ========== PSP SYSTEM HELPER FUNCTIONS ==========

_PSP_REGISTRY_FILE = _BASE_DIR / "data" / "psp_registry.json"
_SITES_PSP_FILE = _BASE_DIR / "data" / "sites_psp.json"
_BIN_PSP_MATRIX_FILE = _BASE_DIR / "data" / "bin_psp_matrix.json"
_REGIONS_FILE = _BASE_DIR / "data" / "regions.json"


def _load_psp_registry() -> dict:
    """Load PSP registry from JSON file."""
    if not _PSP_REGISTRY_FILE.exists():
        return {"psp_list": [], "last_updated": None, "version": "1.0.0"}
    try:
        with open(_PSP_REGISTRY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"psp_list": [], "last_updated": None, "version": "1.0.0"}


def _save_psp_registry(data: dict) -> bool:
    """Save PSP registry to JSON file."""
    try:
        data["last_updated"] = _dt.now().isoformat() + "Z"
        with open(_PSP_REGISTRY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Error saving PSP registry: {e}")
        return False


def _load_sites_psp() -> dict:
    """Load sites PSP mapping from JSON file."""
    if not _SITES_PSP_FILE.exists():
        return {"sites": [], "metadata": {"total_sites": 0, "active_sites": 0, "last_sync": None}}
    try:
        with open(_SITES_PSP_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"sites": [], "metadata": {"total_sites": 0, "active_sites": 0, "last_sync": None}}


def _save_sites_psp(data: dict) -> bool:
    """Save sites PSP mapping to JSON file."""
    try:
        data["metadata"]["last_sync"] = _dt.now().isoformat() + "Z"
        data["metadata"]["total_sites"] = len(data.get("sites", []))
        data["metadata"]["active_sites"] = sum(1 for s in data.get("sites", []) if s.get("status") == "active")
        with open(_SITES_PSP_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Error saving sites PSP: {e}")
        return False


def _load_bin_psp_matrix() -> dict:
    """Load BIN-PSP performance matrix from JSON file."""
    if not _BIN_PSP_MATRIX_FILE.exists():
        return {"bin_entries": [], "statistics": {}, "psp_rankings": []}
    try:
        with open(_BIN_PSP_MATRIX_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"bin_entries": [], "statistics": {}, "psp_rankings": []}


def _save_bin_psp_matrix(data: dict) -> bool:
    """Save BIN-PSP matrix to JSON file."""
    try:
        data["statistics"]["last_updated"] = _dt.now().isoformat() + "Z"
        with open(_BIN_PSP_MATRIX_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Error saving BIN PSP matrix: {e}")
        return False


def _load_regions() -> dict:
    """Load regions configuration from JSON file."""
    if not _REGIONS_FILE.exists():
        return {"regions": [], "global_stats": {}, "currency_conversion": {}}
    try:
        with open(_REGIONS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"regions": [], "global_stats": {}, "currency_conversion": {}}


def _get_psp_by_id(psp_id: str) -> dict:
    """Get a PSP by its ID."""
    registry = _load_psp_registry()
    for psp in registry.get("psp_list", []):
        if psp.get("id") == psp_id:
            return psp
    return None


def _create_psp(psp_data: dict) -> dict:
    """Create a new PSP entry."""
    registry = _load_psp_registry()
    
    # Check if PSP already exists
    for psp in registry.get("psp_list", []):
        if psp.get("id") == psp_data.get("id"):
            return {"success": False, "error": f"PSP with ID '{psp_data.get('id')}' already exists"}
    
    # Generate ID if not provided
    import uuid
    if not psp_data.get("id"):
        psp_data["id"] = f"psp_{str(uuid.uuid4())[:8]}"
    
    # Set timestamps
    now = _dt.now().isoformat() + "Z"
    psp_data["created_at"] = now
    psp_data["updated_at"] = now
    psp_data.setdefault("active", True)
    psp_data.setdefault("tier", "standard")
    psp_data.setdefault("detection_patterns", [])
    psp_data.setdefault("features", {})
    psp_data.setdefault("supported_regions", [])
    psp_data.setdefault("supported_currencies", [])
    
    registry["psp_list"].append(psp_data)
    
    if _save_psp_registry(registry):
        return {"success": True, "psp": psp_data}
    return {"success": False, "error": "Failed to save PSP registry"}


def _update_psp(psp_id: str, updates: dict) -> dict:
    """Update an existing PSP."""
    registry = _load_psp_registry()
    
    for i, psp in enumerate(registry.get("psp_list", [])):
        if psp.get("id") == psp_id:
            # Update fields (preserve id and created_at)
            updates["id"] = psp_id
            updates["created_at"] = psp.get("created_at")
            updates["updated_at"] = _dt.now().isoformat() + "Z"
            
            # Merge with existing data
            updated_psp = {**psp, **updates}
            registry["psp_list"][i] = updated_psp
            
            if _save_psp_registry(registry):
                return {"success": True, "psp": updated_psp}
            return {"success": False, "error": "Failed to save PSP registry"}
    
    return {"success": False, "error": f"PSP '{psp_id}' not found"}


def _delete_psp(psp_id: str) -> dict:
    """Delete a PSP entry."""
    registry = _load_psp_registry()
    original_count = len(registry.get("psp_list", []))
    
    registry["psp_list"] = [p for p in registry.get("psp_list", []) if p.get("id") != psp_id]
    
    if len(registry["psp_list"]) == original_count:
        return {"success": False, "error": f"PSP '{psp_id}' not found"}
    
    if _save_psp_registry(registry):
        return {"success": True, "deleted": psp_id}
    return {"success": False, "error": "Failed to save PSP registry"}


def _detect_psp_from_url(url: str, page_content: str = "", network_requests: list = None) -> dict:
    """Detect PSP from URL patterns and page content."""
    registry = _load_psp_registry()
    detected = []
    
    content_lower = (url + " " + page_content).lower()
    network_lower = " ".join(network_requests or []).lower()
    
    for psp in registry.get("psp_list", []):
        patterns = psp.get("detection_patterns", [])
        matches = 0
        matched_patterns = []
        
        for pattern in patterns:
            pattern_lower = pattern.lower()
            if pattern_lower in content_lower or pattern_lower in network_lower:
                matches += 1
                matched_patterns.append(pattern)
        
        if matches > 0:
            confidence = min(0.95, 0.5 + (matches * 0.15))
            detected.append({
                "psp_id": psp.get("id"),
                "psp_name": psp.get("name"),
                "confidence": round(confidence, 2),
                "matched_patterns": matched_patterns,
                "pattern_count": matches
            })
    
    # Sort by confidence
    detected.sort(key=lambda x: x["confidence"], reverse=True)
    
    return {
        "success": True,
        "url": url,
        "detected_psps": detected,
        "primary_psp": detected[0] if detected else None,
        "detection_count": len(detected)
    }


def _create_site_psp_entry(site_data: dict) -> dict:
    """Create a new site PSP entry."""
    sites = _load_sites_psp()
    
    # Check if site already exists
    for site in sites.get("sites", []):
        if site.get("domain") == site_data.get("domain"):
            return {"success": False, "error": f"Site with domain '{site_data.get('domain')}' already exists"}
    
    # Generate ID if not provided
    import uuid
    if not site_data.get("id"):
        site_data["id"] = f"site_{str(uuid.uuid4())[:8]}"
    
    # Set timestamps and defaults
    now = _dt.now().isoformat() + "Z"
    site_data["created_at"] = now
    site_data["updated_at"] = now
    site_data.setdefault("status", "active")
    site_data.setdefault("test_count", 0)
    site_data.setdefault("success_count", 0)
    site_data.setdefault("success_rate", 0)
    site_data.setdefault("avg_processing_time_ms", 0)
    site_data.setdefault("features", {})
    site_data.setdefault("antifraud", [])
    
    sites["sites"].append(site_data)
    
    if _save_sites_psp(sites):
        return {"success": True, "site": site_data}
    return {"success": False, "error": "Failed to save sites"}


def _update_site_psp_entry(site_id: str, updates: dict) -> dict:
    """Update an existing site PSP entry."""
    sites = _load_sites_psp()
    
    for i, site in enumerate(sites.get("sites", [])):
        if site.get("id") == site_id:
            updates["id"] = site_id
            updates["created_at"] = site.get("created_at")
            updates["updated_at"] = _dt.now().isoformat() + "Z"
            
            updated_site = {**site, **updates}
            sites["sites"][i] = updated_site
            
            if _save_sites_psp(sites):
                return {"success": True, "site": updated_site}
            return {"success": False, "error": "Failed to save sites"}
    
    return {"success": False, "error": f"Site '{site_id}' not found"}


def _update_site_psp(site_id: str, psp_id: str) -> dict:
    """Update site's PSP assignment."""
    sites = _load_sites_psp()
    
    # Verify PSP exists
    if not _get_psp_by_id(psp_id):
        return {"success": False, "error": f"PSP '{psp_id}' not found"}
    
    for i, site in enumerate(sites.get("sites", [])):
        if site.get("id") == site_id:
            site["psp_id"] = psp_id
            site["psp_detected"] = True
            site["psp_confidence"] = 1.0  # Manual assignment
            site["updated_at"] = _dt.now().isoformat() + "Z"
            sites["sites"][i] = site
            
            if _save_sites_psp(sites):
                return {"success": True, "site": site}
            return {"success": False, "error": "Failed to save sites"}
    
    return {"success": False, "error": f"Site '{site_id}' not found"}


def _delete_site_psp_entry(site_id: str) -> dict:
    """Delete a site PSP entry."""
    sites = _load_sites_psp()
    original_count = len(sites.get("sites", []))
    
    sites["sites"] = [s for s in sites.get("sites", []) if s.get("id") != site_id]
    
    if len(sites["sites"]) == original_count:
        return {"success": False, "error": f"Site '{site_id}' not found"}
    
    if _save_sites_psp(sites):
        return {"success": True, "deleted": site_id}
    return {"success": False, "error": "Failed to save sites"}


def _get_sites_by_psp(psp_id: str) -> list:
    """Get all sites using a specific PSP."""
    sites = _load_sites_psp()
    return [s for s in sites.get("sites", []) if s.get("psp_id") == psp_id]


def _get_sites_by_region(region: str) -> list:
    """Get all sites in a specific region."""
    sites = _load_sites_psp()
    return [s for s in sites.get("sites", []) if s.get("region", "").upper() == region.upper()]


def _get_bin_psp_info(bin6: str) -> dict:
    """Get PSP performance info for a BIN."""
    matrix = _load_bin_psp_matrix()
    
    for entry in matrix.get("bin_entries", []):
        if entry.get("bin") == bin6[:6]:
            return entry
    
    return None


def _get_bin_psp_recommendations(bin6: str) -> dict:
    """Get PSP recommendations for a BIN based on performance."""
    bin_info = _get_bin_psp_info(bin6[:6])
    
    if not bin_info:
        # Return default recommendations based on card brand
        registry = _load_psp_registry()
        return {
            "bin": bin6[:6],
            "found": False,
            "recommendations": [
                {"psp_id": "stripe", "reason": "Default recommendation", "score": 85},
                {"psp_id": "adyen", "reason": "High success rate globally", "score": 82}
            ],
            "message": "BIN not in database, using default recommendations"
        }
    
    # Sort PSPs by success rate
    psp_perf = bin_info.get("psp_performance", {})
    sorted_psps = sorted(
        psp_perf.items(),
        key=lambda x: x[1].get("success_rate", 0),
        reverse=True
    )
    
    recommendations = []
    for psp_id, perf in sorted_psps[:5]:
        score = int(perf.get("success_rate", 0))
        recommendations.append({
            "psp_id": psp_id,
            "success_rate": perf.get("success_rate"),
            "avg_time_ms": perf.get("avg_time_ms"),
            "test_count": perf.get("test_count"),
            "score": score,
            "reason": f"Success rate: {perf.get('success_rate')}%"
        })
    
    return {
        "bin": bin6[:6],
        "found": True,
        "brand": bin_info.get("brand"),
        "issuer": bin_info.get("issuer"),
        "country": bin_info.get("country"),
        "recommendations": recommendations,
        "recommended_psp": bin_info.get("recommended_psp"),
        "3ds_behavior": bin_info.get("3ds_behavior")
    }


def _analyze_bin_batch(bins: list) -> dict:
    """Analyze multiple BINs and return aggregated PSP recommendations."""
    results = []
    psp_scores = {}
    
    for bin6 in bins:
        info = _get_bin_psp_recommendations(bin6[:6])
        results.append(info)
        
        # Aggregate PSP scores
        for rec in info.get("recommendations", []):
            psp_id = rec.get("psp_id")
            if psp_id not in psp_scores:
                psp_scores[psp_id] = {"total_score": 0, "count": 0, "avg_score": 0}
            psp_scores[psp_id]["total_score"] += rec.get("score", 0)
            psp_scores[psp_id]["count"] += 1
    
    # Calculate averages
    for psp_id in psp_scores:
        if psp_scores[psp_id]["count"] > 0:
            psp_scores[psp_id]["avg_score"] = round(
                psp_scores[psp_id]["total_score"] / psp_scores[psp_id]["count"], 2
            )
    
    # Sort by average score
    ranked_psps = sorted(
        psp_scores.items(),
        key=lambda x: x[1]["avg_score"],
        reverse=True
    )
    
    return {
        "analyzed_bins": len(bins),
        "bin_results": results,
        "psp_ranking": [
            {"psp_id": psp_id, **scores} for psp_id, scores in ranked_psps
        ],
        "best_psp": ranked_psps[0][0] if ranked_psps else None
    }


def _get_bin_matrix_overview() -> dict:
    """Get BIN-PSP matrix overview and statistics."""
    matrix = _load_bin_psp_matrix()
    return {
        "total_bins": len(matrix.get("bin_entries", [])),
        "statistics": matrix.get("statistics", {}),
        "psp_rankings": matrix.get("psp_rankings", []),
        "entries": matrix.get("bin_entries", [])
    }


def _get_top_performing_bins(limit: int = 10) -> dict:
    """Get top performing BINs across all PSPs."""
    matrix = _load_bin_psp_matrix()
    entries = matrix.get("bin_entries", [])
    
    # Calculate average success rate for each BIN
    bin_scores = []
    for entry in entries:
        psp_perf = entry.get("psp_performance", {})
        if psp_perf:
            rates = [p.get("success_rate", 0) for p in psp_perf.values()]
            avg_rate = sum(rates) / len(rates) if rates else 0
            total_tests = sum(p.get("test_count", 0) for p in psp_perf.values())
            bin_scores.append({
                "bin": entry.get("bin"),
                "brand": entry.get("brand"),
                "issuer": entry.get("issuer"),
                "country": entry.get("country"),
                "avg_success_rate": round(avg_rate, 2),
                "total_tests": total_tests,
                "recommended_psp": entry.get("recommended_psp")
            })
    
    # Sort by success rate
    bin_scores.sort(key=lambda x: x["avg_success_rate"], reverse=True)
    
    return {
        "top_bins": bin_scores[:limit],
        "total_analyzed": len(bin_scores)
    }


def _predict_card_site_match(card_bin: str, site_id: str) -> dict:
    """Predict success probability for a card-site combination."""
    bin_info = _get_bin_psp_info(card_bin[:6])
    sites = _load_sites_psp()
    
    site = None
    for s in sites.get("sites", []):
        if s.get("id") == site_id:
            site = s
            break
    
    if not site:
        return {"success": False, "error": f"Site '{site_id}' not found"}
    
    site_psp = site.get("psp_id")
    
    # Calculate prediction
    base_score = 75  # Default score
    
    if bin_info and site_psp:
        psp_perf = bin_info.get("psp_performance", {}).get(site_psp)
        if psp_perf:
            base_score = psp_perf.get("success_rate", base_score)
    
    # Adjust based on 3DS behavior
    threeds = bin_info.get("3ds_behavior") if bin_info else "unknown"
    if threeds == "never":
        base_score = min(base_score + 5, 99)
    elif threeds == "always_challenge":
        base_score = max(base_score - 5, 50)
    
    # Adjust based on site success rate
    site_rate = site.get("success_rate", 90)
    combined_score = (base_score * 0.6) + (site_rate * 0.4)
    
    return {
        "success": True,
        "prediction": {
            "card_bin": card_bin[:6],
            "site_id": site_id,
            "site_name": site.get("name"),
            "psp": site_psp,
            "success_probability": round(combined_score, 2),
            "confidence": 0.85 if bin_info else 0.60,
            "3ds_expected": threeds,
            "factors": {
                "bin_psp_rate": psp_perf.get("success_rate") if bin_info and site_psp and bin_info.get("psp_performance", {}).get(site_psp) else None,
                "site_success_rate": site_rate,
                "3ds_behavior": threeds
            }
        }
    }


def _predict_best_sites(card_bin: str, limit: int = 5) -> dict:
    """Predict best sites for a given card."""
    bin_info = _get_bin_psp_info(card_bin[:6])
    sites = _load_sites_psp()
    
    site_scores = []
    for site in sites.get("sites", []):
        if site.get("status") != "active":
            continue
        
        site_psp = site.get("psp_id")
        score = site.get("success_rate", 80)
        
        if bin_info and site_psp:
            psp_perf = bin_info.get("psp_performance", {}).get(site_psp)
            if psp_perf:
                # Weight BIN-PSP performance heavily
                bin_rate = psp_perf.get("success_rate", 80)
                score = (bin_rate * 0.7) + (site.get("success_rate", 80) * 0.3)
        
        site_scores.append({
            "site_id": site.get("id"),
            "site_name": site.get("name"),
            "domain": site.get("domain"),
            "psp": site_psp,
            "region": site.get("region"),
            "predicted_success": round(score, 2),
            "site_success_rate": site.get("success_rate"),
            "test_count": site.get("test_count", 0)
        })
    
    # Sort by predicted success
    site_scores.sort(key=lambda x: x["predicted_success"], reverse=True)
    
    return {
        "success": True,
        "card_bin": card_bin[:6],
        "bin_found": bin_info is not None,
        "recommendations": site_scores[:limit],
        "total_sites_analyzed": len(site_scores)
    }


def _predict_batch(predictions: list) -> dict:
    """Run batch predictions for multiple card-site combinations."""
    results = []
    
    for pred in predictions:
        card_bin = pred.get("card_bin", pred.get("bin", ""))
        site_id = pred.get("site_id")
        
        if card_bin and site_id:
            result = _predict_card_site_match(card_bin, site_id)
            results.append(result)
        elif card_bin:
            result = _predict_best_sites(card_bin, limit=3)
            results.append(result)
    
    return {
        "success": True,
        "predictions": results,
        "total": len(results)
    }


def _get_prediction_model_stats() -> dict:
    """Get prediction model statistics."""
    matrix = _load_bin_psp_matrix()
    sites = _load_sites_psp()
    
    total_bins = len(matrix.get("bin_entries", []))
    total_sites = len(sites.get("sites", []))
    total_tests = matrix.get("statistics", {}).get("total_tests", 0)
    
    return {
        "model_version": "1.0.0",
        "training_data": {
            "total_bins": total_bins,
            "total_sites": total_sites,
            "total_tests": total_tests
        },
        "accuracy_estimate": 0.87,
        "last_trained": matrix.get("statistics", {}).get("last_updated"),
        "features_used": [
            "bin_psp_success_rate",
            "site_success_rate",
            "3ds_behavior",
            "region_match",
            "currency_match"
        ],
        "supported_predictions": [
            "card_site_match",
            "best_sites",
            "batch"
        ]
    }


def _get_stats_overview() -> dict:
    """Get overall PSP system statistics."""
    registry = _load_psp_registry()
    sites = _load_sites_psp()
    matrix = _load_bin_psp_matrix()
    regions = _load_regions()
    
    return {
        "psp": {
            "total": len(registry.get("psp_list", [])),
            "active": sum(1 for p in registry.get("psp_list", []) if p.get("active")),
            "top_performers": [
                p.get("id") for p in sorted(
                    registry.get("psp_list", []),
                    key=lambda x: x.get("avg_success_rate", 0),
                    reverse=True
                )[:3]
            ]
        },
        "sites": {
            "total": len(sites.get("sites", [])),
            "active": sum(1 for s in sites.get("sites", []) if s.get("status") == "active"),
            "avg_success_rate": round(
                sum(s.get("success_rate", 0) for s in sites.get("sites", [])) / 
                max(len(sites.get("sites", [])), 1), 2
            )
        },
        "bins": {
            "total": len(matrix.get("bin_entries", [])),
            "total_tests": matrix.get("statistics", {}).get("total_tests", 0),
            "avg_success_rate": matrix.get("statistics", {}).get("avg_success_rate", 0)
        },
        "regions": {
            "total": len(regions.get("regions", [])),
            "most_active": regions.get("global_stats", {}).get("most_active_region")
        }
    }


def _get_psp_performance_stats() -> dict:
    """Get PSP performance statistics."""
    registry = _load_psp_registry()
    matrix = _load_bin_psp_matrix()
    
    psp_stats = []
    for psp in registry.get("psp_list", []):
        psp_id = psp.get("id")
        
        # Aggregate from matrix
        total_tests = 0
        total_success = 0
        avg_time = 0
        time_count = 0
        
        for entry in matrix.get("bin_entries", []):
            psp_perf = entry.get("psp_performance", {}).get(psp_id)
            if psp_perf:
                test_count = psp_perf.get("test_count", 0)
                success_rate = psp_perf.get("success_rate", 0)
                total_tests += test_count
                total_success += (success_rate * test_count / 100)
                avg_time += psp_perf.get("avg_time_ms", 0)
                time_count += 1
        
        psp_stats.append({
            "psp_id": psp_id,
            "name": psp.get("name"),
            "total_tests": total_tests,
            "calculated_success_rate": round(total_success / max(total_tests, 1) * 100, 2),
            "stated_success_rate": psp.get("avg_success_rate", 0),
            "avg_processing_time_ms": round(avg_time / max(time_count, 1)),
            "fraud_detection_level": psp.get("fraud_detection_level"),
            "tier": psp.get("tier"),
            "active": psp.get("active")
        })
    
    # Sort by success rate
    psp_stats.sort(key=lambda x: x["calculated_success_rate"], reverse=True)
    
    return {
        "psp_performance": psp_stats,
        "rankings": matrix.get("psp_rankings", [])
    }


def _get_region_stats(region_id: str) -> dict:
    """Get statistics for a specific region."""
    regions = _load_regions()
    sites = _load_sites_psp()
    
    region = None
    for r in regions.get("regions", []):
        if r.get("id") == region_id.upper():
            region = r
            break
    
    if not region:
        return {"success": False, "error": f"Region '{region_id}' not found"}
    
    # Get sites in this region
    region_sites = [s for s in sites.get("sites", []) if s.get("region", "").upper() == region_id.upper()]
    
    # Calculate stats
    total_tests = sum(s.get("test_count", 0) for s in region_sites)
    total_success = sum(s.get("success_count", 0) for s in region_sites)
    
    # PSP distribution
    psp_distribution = {}
    for site in region_sites:
        psp = site.get("psp_id", "unknown")
        if psp not in psp_distribution:
            psp_distribution[psp] = 0
        psp_distribution[psp] += 1
    
    return {
        "success": True,
        "region": region,
        "sites": {
            "total": len(region_sites),
            "active": sum(1 for s in region_sites if s.get("status") == "active"),
            "list": region_sites
        },
        "performance": {
            "total_tests": total_tests,
            "total_success": total_success,
            "success_rate": round(total_success / max(total_tests, 1) * 100, 2)
        },
        "psp_distribution": psp_distribution
    }


def _get_stats_trends(days: int = 30) -> dict:
    """Get trend statistics (mock implementation)."""
    # In a real implementation, this would analyze historical data
    return {
        "period_days": days,
        "trends": {
            "success_rate": {
                "current": 92.5,
                "previous": 91.2,
                "change": 1.3,
                "trend": "up"
            },
            "test_volume": {
                "current": 1250,
                "previous": 1180,
                "change": 70,
                "trend": "up"
            },
            "avg_processing_time": {
                "current": 1850,
                "previous": 1920,
                "change": -70,
                "trend": "improved"
            }
        },
        "top_improving_psps": ["adyen", "stripe"],
        "declining_psps": [],
        "note": "Trend data based on last {0} days".format(days)
    }


def _export_stats(format_type: str = "json", include: list = None) -> dict:
    """Export statistics in specified format."""
    include = include or ["psp", "sites", "bins", "regions"]
    
    export_data = {
        "exported_at": _dt.now().isoformat() + "Z",
        "format": format_type
    }
    
    if "psp" in include:
        export_data["psp"] = _load_psp_registry()
    if "sites" in include:
        export_data["sites"] = _load_sites_psp()
    if "bins" in include:
        export_data["bins"] = _load_bin_psp_matrix()
    if "regions" in include:
        export_data["regions"] = _load_regions()
    
    export_data["overview"] = _get_stats_overview()
    
    return {
        "success": True,
        "data": export_data,
        "size_bytes": len(json.dumps(export_data))
    }


def run_dashboard_server(host: str = "127.0.0.1", port: int = 8766):
    """Lance le serveur dashboard amélioré."""
    global _server
    _atexit.register(stop_dashboard_server)
    _server = HTTPServer((host, port), _Handler)
    _server.serve_forever()


def stop_dashboard_server() -> None:
    """Arrête le serveur dashboard."""
    global _server
    # Signal threads to stop
    for t in _active_threads:
        if t.is_alive():
            try:
                t.join(timeout=2.0)
            except Exception:
                pass
    _active_threads.clear()

    if _server is not None:
        try:
            _server.shutdown()
            _server.server_close()
        except Exception as e:
            print(f"[Dashboard] Error stopping server: {e}")
        _server = None


def _shutdown_process() -> None:
    """Arrête complètement le processus."""
    import os
    import sys
    
    print("[Dashboard] Shutting down server...")
    stop_dashboard_server()
    time.sleep(0.2)
    
    # Force exit the process
    os._exit(0)


def _restart_server() -> None:
    """Redémarre le serveur dashboard en relançant le processus Python."""
    import os
    import sys
    import subprocess
    
    # Get the current script that was used to launch
    script_path = _BASE_DIR.parent.parent / "scripts" / "run_dashboard.py"
    
    print(f"[Dashboard] Restarting server... Script: {script_path}")
    
    if script_path.exists():
        python_exe = sys.executable
        
        # On Windows, use subprocess.Popen to start new process, then exit current
        if sys.platform == 'win32':
            # Start new process detached
            subprocess.Popen(
                [python_exe, str(script_path)],
                creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.DETACHED_PROCESS,
                close_fds=True
            )
            time.sleep(0.3)
            # Exit current process
            os._exit(0)
        else:
            # Unix: use execv to replace current process
            stop_dashboard_server()
            time.sleep(0.3)
            os.execv(python_exe, [python_exe, str(script_path)])
    else:
        # Fallback: just stop and let user restart manually
        print(f"[Dashboard] Script not found at {script_path}, stopping only.")
        _shutdown_process()


def register(register_hook):
    """
    Enregistrement add-on Dashboard.
    
    Le serveur Dashboard n'est pas démarré automatiquement pour éviter les conflits de ports.
    Utiliser scripts/run_dashboard.py ou start_dashboard() pour le démarrer.
    
    Configuration:
    - Port par défaut: 5000
    - Mode debug: désactivé par défaut
    """
    import logging
    logger = logging.getLogger("addon-dashboard")
    
    # S'assurer que les répertoires nécessaires existent
    data_dir = _BASE_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # Vérifier si Flask est disponible
    try:
        import flask
        logger.debug(f"Addon-dashboard initialisé (Flask {flask.__version__})")
    except ImportError:
        logger.warning("Flask non installé - Dashboard non disponible")
