#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests des addons diff, lint, validate_selectors, dashboard, api.
À lancer depuis la racine du projet : python -m unittest discover -s tests -p test_*.py
"""

import importlib.util
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_addon(name: str, module_name: str):
    init = ROOT / "addons" / name / "__init__.py"
    spec = importlib.util.spec_from_file_location(module_name, init)
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestAddonDiff(unittest.TestCase):
    def test_diff_config_returns_text(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.diff_config("site_configs/kofi.json", "site_configs/norev.json", output_format="text")
        self.assertIsInstance(result, str)
        self.assertGreater(len(result), 0)

    def test_diff_config_returns_json(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.diff_config("site_configs/kofi.json", "site_configs/norev.json", output_format="json")
        self.assertIsInstance(result, dict)
        self.assertIn("diffs", result)
        self.assertIsInstance(result["diffs"], list)

    def test_diff_same_file_no_diffs(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.diff_config("site_configs/kofi.json", "site_configs/kofi.json", output_format="text")
        self.assertEqual(result, "Aucune différence")

    def test_diff_missing_file_returns_error(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.diff_config("site_configs/nonexistent.json", "site_configs/kofi.json", output_format="json")
        self.assertIsInstance(result, dict)
        self.assertIn("error", result)

    def test_diff_invalid_json_returns_error(self):
        import tempfile
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write("{ invalid json")
            bad_path = f.name
        try:
            result = mod.diff_config(bad_path, "site_configs/kofi.json", output_format="json")
            self.assertIsInstance(result, dict)
            self.assertIn("error", result)
        finally:
            Path(bad_path).unlink(missing_ok=True)

    def test_merge_config_same_file_returns_dict(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.merge_config("site_configs/kofi.json", "site_configs/kofi.json")
        self.assertIsInstance(result, dict)
        self.assertGreater(len(result), 0)

    def test_merge_config_two_files_returns_merged(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.merge_config("site_configs/kofi.json", "site_configs/norev.json")
        self.assertIsInstance(result, dict)
        self.assertIn("selectors", result)

    def test_merge_config_missing_file_returns_error(self):
        mod = _load_addon("addon-diff", "addon_diff")
        self.assertIsNotNone(mod)
        result = mod.merge_config("site_configs/nonexistent.json", "site_configs/kofi.json")
        self.assertIsInstance(result, str)
        self.assertIn("introuvable", result)


class TestAddonLint(unittest.TestCase):
    def test_lint_config_returns_tuple(self):
        mod = _load_addon("addon-lint", "addon_lint")
        self.assertIsNotNone(mod)
        ok, messages = mod.lint_config("site_configs/kofi.json")
        self.assertIsInstance(ok, bool)
        self.assertIsInstance(messages, list)

    def test_lint_missing_file_returns_false(self):
        mod = _load_addon("addon-lint", "addon_lint")
        self.assertIsNotNone(mod)
        ok, messages = mod.lint_config("site_configs/nonexistent.json")
        self.assertFalse(ok)
        self.assertGreater(len(messages), 0)


class TestAddonTestSelectors(unittest.TestCase):
    def test_validate_config_returns_dict(self):
        mod = _load_addon("addon-test-selectors", "addon_test_selectors")
        self.assertIsNotNone(mod)
        result = mod.validate_config("site_configs/kofi.json")
        self.assertIsInstance(result, dict)
        self.assertIn("ok", result)
        self.assertIn("phase_results", result)
        self.assertIn("errors", result)

    def test_validate_missing_file_returns_error(self):
        mod = _load_addon("addon-test-selectors", "addon_test_selectors")
        self.assertIsNotNone(mod)
        result = mod.validate_config("site_configs/nonexistent.json")
        self.assertFalse(result.get("ok"))
        self.assertGreater(len(result.get("errors", [])), 0)


class TestAddonI18n(unittest.TestCase):
    def test_get_message_fr_returns_translation(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "get_message"))
        msg = mod.get_message("menu_title", locale="fr")
        self.assertIsInstance(msg, str)
        self.assertIn("CAMOUFOX", msg)
        self.assertIn("MENU", msg)

    def test_get_message_en_returns_translation(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        msg = mod.get_message("menu_title", locale="en")
        self.assertIsInstance(msg, str)
        self.assertIn("CAMOUFOX", msg)
        self.assertIn("MAIN", msg)

    def test_get_message_unknown_key_returns_key(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        msg = mod.get_message("unknown_key_xyz", locale="fr")
        self.assertEqual(msg, "unknown_key_xyz")

    def test_core_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertEqual(mod.get_message("last_used_never", locale="fr"), "Jamais")
        self.assertEqual(mod.get_message("last_used_never", locale="en"), "Never")
        self.assertIn("path", mod.get_message("common_access_denied", locale="fr"))
        self.assertIn("PROFIL", mod.get_message("table_col_profile", locale="fr"))
        self.assertIn("PROFILE", mod.get_message("table_col_profile", locale="en"))

    def test_profile_menu_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("PROFIL", mod.get_message("profile_menu_title", locale="fr"))
        self.assertIn("PROFILE", mod.get_message("profile_menu_title", locale="en"))
        self.assertEqual(mod.get_message("prompt_invalid_choice", locale="fr"), "Choix invalide")
        self.assertEqual(mod.get_message("prompt_invalid_choice", locale="en"), "Invalid choice")
        self.assertIn("ENTREE", mod.get_message("prompt_press_enter", locale="fr"))
        self.assertIn("ENTER", mod.get_message("prompt_press_enter", locale="en"))

    def test_config_tools_and_migrate_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("OUTILS", mod.get_message("config_tools_title", locale="fr"))
        self.assertIn("CONFIG", mod.get_message("config_tools_title", locale="en"))
        self.assertIn("MIGRATION", mod.get_message("migrate_title", locale="fr"))
        self.assertIn("MIGRATION", mod.get_message("migrate_title", locale="en"))

    def test_session_converter_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("SESSION", mod.get_message("session_title", locale="fr"))
        self.assertIn("SESSION", mod.get_message("session_title", locale="en"))
        self.assertEqual(mod.get_message("session_cancel", locale="fr"), "Annuler")
        self.assertEqual(mod.get_message("session_cancel", locale="en"), "Cancel")
        self.assertIn("filename", mod.get_message("session_ok_generated", locale="en").lower() or "filename")

    def test_queue_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("addon-queue", mod.get_message("queue_error_addon", locale="fr"))
        self.assertIn("Queue", mod.get_message("queue_run_info", locale="en"))
        self.assertIn("profile", mod.get_message("queue_run_info", locale="en"))

    def test_fp_migration_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("FINGERPRINTS", mod.get_message("fp_title", locale="fr").upper())
        self.assertIn("FINGERPRINTS", mod.get_message("fp_title", locale="en").upper())
        self.assertIn("migr", mod.get_message("fp_migrated", locale="fr").lower())
        self.assertEqual(mod.get_message("fp_migrated", locale="en"), "migrated")

    def test_playwright_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("PLAYWRIGHT", mod.get_message("playwright_title", locale="fr").upper())
        self.assertIn("PLAYWRIGHT", mod.get_message("playwright_title", locale="en").upper())
        self.assertIn("auto.json", mod.get_message("playwright_no_files", locale="fr"))

    def test_atsc_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("SITE CONFIG", mod.get_message("atsc_title", locale="fr").upper())
        self.assertIn("SITE CONFIG", mod.get_message("atsc_title", locale="en").upper())
        self.assertIn("1/5", mod.get_message("atsc_step1", locale="fr"))
        self.assertIn("reference", mod.get_message("atsc_no_ref", locale="en").lower() or "reference")

    def test_recorder_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("SITE CONFIG", mod.get_message("rec_title", locale="fr").upper())
        self.assertIn("SITE CONFIG", mod.get_message("rec_title", locale="en").upper())
        self.assertIn("1/3", mod.get_message("rec_step1", locale="fr"))
        self.assertIn("phases", mod.get_message("rec_ok_phases", locale="en").lower() or "phases")

    def test_install_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("dependances", mod.get_message("install_check", locale="fr").lower() or "dependances")
        self.assertIn("dependencies", mod.get_message("install_check", locale="en").lower() or "dependencies")
        self.assertIn("Firefox", mod.get_message("install_ok_firefox_installed", locale="en"))

    def test_dashboard_api_keys_fr_en(self):
        mod = _load_addon("addon-i18n", "addon_i18n")
        self.assertIsNotNone(mod)
        self.assertIn("Dashboard", mod.get_message("dashboard_url_info", locale="fr"))
        self.assertIn("8766", mod.get_message("dashboard_url_info", locale="en"))
        self.assertIn("API", mod.get_message("api_url_info", locale="en"))


_TEST_JWT_SECRET = "swiftfox-test-secret-for-unit-tests"

# Set a fixed JWT_SECRET so all addon-security imports share the same key
os.environ.setdefault("JWT_SECRET", _TEST_JWT_SECRET)


def _get_test_auth_token():
    """Generate a valid JWT token for test purposes."""
    try:
        sec_mod = _load_addon("addon-security", "addon_security")
        if sec_mod and hasattr(sec_mod, "_create_jwt_token"):
            return sec_mod._create_jwt_token(user_id=0, username="test", role="admin")
    except Exception:
        pass
    return None


def _auth_urlopen(url, token=None, method="GET", timeout=2):
    """Open URL with optional Bearer auth header."""
    req = urllib.request.Request(url, method=method)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    return urllib.request.urlopen(req, timeout=timeout)


class TestAddonDashboard(unittest.TestCase):
    def test_dashboard_module_has_run_server_and_register(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "run_dashboard_server"))
        self.assertTrue(callable(mod.run_dashboard_server))
        self.assertTrue(hasattr(mod, "stop_dashboard_server"))
        self.assertTrue(callable(mod.stop_dashboard_server))
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))

    def test_dashboard_api_health_returns_ok(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/health", timeout=2
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data.get("status"), "ok")
                self.assertEqual(data.get("service"), "addon-dashboard")
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_api_status_returns_json_structure(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            token = _get_test_auth_token()
            with _auth_urlopen(
                f"http://127.0.0.1:{port}/api/status", token=token
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                data = json.loads(resp.read().decode("utf-8"))
                self.assertIn("runs", data)
                self.assertIn("success_count", data)
                self.assertIn("failure_count", data)
                self.assertIsInstance(data["runs"], list)
                self.assertIsInstance(data["success_count"], (int, float))
                self.assertIsInstance(data["failure_count"], (int, float))
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_api_export_csv_returns_csv(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            token = _get_test_auth_token()
            with _auth_urlopen(
                f"http://127.0.0.1:{port}/api/export/csv", token=token
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("text/csv", resp.headers.get("Content-Type", ""))
                body = resp.read().decode("utf-8-sig")
                self.assertIn("profile", body)
                self.assertIn("url", body)
                self.assertIn("started_at", body)
                self.assertIn("status", body)
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_api_export_json_returns_json(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            token = _get_test_auth_token()
            with _auth_urlopen(
                f"http://127.0.0.1:{port}/api/export/json", token=token
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                body = resp.read().decode("utf-8")
                data = json.loads(body)
                self.assertIn("runs", data)
                self.assertIsInstance(data["runs"], list)
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_index_returns_html(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/", timeout=2
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                body = resp.read().decode("utf-8")
                # Dashboard v2: nouvelle structure (rebrand SwiftFox)
                self.assertIn("SwiftFox", body)
                self.assertIn("analytics", body)
                self.assertIn("checkout", body)
                self.assertIn("tab-content", body)
                self.assertIn("app.js", body)
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_unknown_path_returns_404(self):
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/api/unknown")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=2)
            self.assertEqual(ctx.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_options_api_status_returns_cors(self):
        """Vérifie que OPTIONS /api/status renvoie 204 avec en-têtes CORS."""
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/status",
                method="OPTIONS",
            )
            req.add_header("Origin", "http://localhost:8080")
            with urllib.request.urlopen(req, timeout=2) as resp:
                self.assertEqual(resp.status, 204)
                origin = resp.headers.get("Access-Control-Allow-Origin")
                self.assertIn("localhost", origin)
                self.assertIn("GET", (resp.headers.get("Access-Control-Allow-Methods") or ""))
        finally:
            server.shutdown()
            server.server_close()

    def test_dashboard_api_status_with_query_params_filters(self):
        """Vérifie que /api/status?status=... filtre les runs."""
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        tmpdir = tempfile.mkdtemp()
        try:
            metrics_file = Path(tmpdir) / "addon_monitoring_metrics.json"
            metrics_file.write_text(
                json.dumps({
                    "runs": [
                        {"profile": "P1", "urls": ["https://a.com"], "started_at": "2025-02-01T12:00:00Z", "status": "success", "finished_at": "2025-02-01T12:01:00Z"},
                        {"profile": "P1", "urls": ["https://b.com"], "started_at": "2025-02-01T13:00:00Z", "status": "failure", "finished_at": "2025-02-01T13:01:00Z"},
                    ],
                    "success_count": 1,
                    "failure_count": 1,
                },
                ensure_ascii=False,
            ),
                encoding="utf-8",
            )
            original_path = getattr(mod, "_METRICS_PATH", None)
            mod._METRICS_PATH = metrics_file
            try:
                server = HTTPServer(("127.0.0.1", 0), mod._Handler)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    token = _get_test_auth_token()
                    with _auth_urlopen(
                        f"http://127.0.0.1:{port}/api/status?status=success", token=token
                    ) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(data["runs"]), 1)
                    self.assertEqual(data["runs"][0]["status"], "success")
                    self.assertEqual(data["success_count"], 1)
                    self.assertEqual(data["failure_count"], 0)
                    with _auth_urlopen(
                        f"http://127.0.0.1:{port}/api/status?profile=P1", token=token
                    ) as resp:
                        data2 = json.loads(resp.read().decode("utf-8"))
                    self.assertEqual(len(data2["runs"]), 2)
                finally:
                    server.shutdown()
                    server.server_close()
            finally:
                if original_path is not None:
                    mod._METRICS_PATH = original_path
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_dashboard_api_export_csv_with_query_params_filters(self):
        """Vérifie que /api/export/csv?status=... filtre les runs."""
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        tmpdir = tempfile.mkdtemp()
        try:
            metrics_file = Path(tmpdir) / "addon_monitoring_metrics.json"
            metrics_file.write_text(
                json.dumps({
                    "runs": [
                        {"profile": "P1", "urls": ["https://a.com"], "started_at": "2025-02-01T12:00:00Z", "status": "success", "finished_at": "2025-02-01T12:01:00Z"},
                        {"profile": "P1", "urls": ["https://b.com"], "started_at": "2025-02-01T13:00:00Z", "status": "failure", "finished_at": "2025-02-01T13:01:00Z"},
                    ],
                    "success_count": 1,
                    "failure_count": 1,
                },
                ensure_ascii=False,
            ),
                encoding="utf-8",
            )
            original_path = getattr(mod, "_METRICS_PATH", None)
            mod._METRICS_PATH = metrics_file
            try:
                server = HTTPServer(("127.0.0.1", 0), mod._Handler)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    token = _get_test_auth_token()
                    with _auth_urlopen(
                        f"http://127.0.0.1:{port}/api/export/csv?status=success", token=token
                    ) as resp:
                        body = resp.read().decode("utf-8-sig")
                    lines = [line for line in body.strip().split("\n") if line]
                    self.assertGreaterEqual(len(lines), 1)
                    self.assertIn("profile", lines[0])
                    self.assertIn("status", lines[0])
                    self.assertEqual(len(lines), 2, "header + 1 row (success only)")
                    self.assertIn("success", body)
                finally:
                    server.shutdown()
                    server.server_close()
            finally:
                if original_path is not None:
                    mod._METRICS_PATH = original_path
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

    def test_dashboard_api_export_json_with_query_params_filters(self):
        """Vérifie que /api/export/json?status=... filtre les runs."""
        mod = _load_addon("addon-dashboard", "addon_dashboard")
        self.assertIsNotNone(mod)
        tmpdir = tempfile.mkdtemp()
        try:
            metrics_file = Path(tmpdir) / "addon_monitoring_metrics.json"
            metrics_file.write_text(
                json.dumps({
                    "runs": [
                        {"profile": "P1", "urls": ["https://a.com"], "started_at": "2025-02-01T12:00:00Z", "status": "success", "finished_at": "2025-02-01T12:01:00Z"},
                        {"profile": "P1", "urls": ["https://b.com"], "started_at": "2025-02-01T13:00:00Z", "status": "failure", "finished_at": "2025-02-01T13:01:00Z"},
                    ],
                    "success_count": 1,
                    "failure_count": 1,
                },
                ensure_ascii=False,
            ),
                encoding="utf-8",
            )
            original_path = getattr(mod, "_METRICS_PATH", None)
            mod._METRICS_PATH = metrics_file
            try:
                server = HTTPServer(("127.0.0.1", 0), mod._Handler)
                port = server.server_address[1]
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    token = _get_test_auth_token()
                    with _auth_urlopen(
                        f"http://127.0.0.1:{port}/api/export/json?status=success", token=token
                    ) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    self.assertIn("runs", data)
                    self.assertEqual(len(data["runs"]), 1)
                    self.assertEqual(data["runs"][0]["status"], "success")
                    self.assertEqual(data["success_count"], 1)
                    self.assertEqual(data["failure_count"], 0)
                finally:
                    server.shutdown()
                    server.server_close()
            finally:
                if original_path is not None:
                    mod._METRICS_PATH = original_path
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)


class TestAddonMonitoring(unittest.TestCase):
    def test_monitoring_module_has_register_and_hooks(self):
        mod = _load_addon("addon-monitoring", "addon_monitoring")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))
        self.assertTrue(hasattr(mod, "_before_run"))
        self.assertTrue(callable(mod._before_run))
        self.assertTrue(hasattr(mod, "_on_success"))
        self.assertTrue(callable(mod._on_success))
        self.assertTrue(hasattr(mod, "_on_failure"))
        self.assertTrue(callable(mod._on_failure))
        self.assertTrue(hasattr(mod, "_after_run"))
        self.assertTrue(callable(mod._after_run))

    def test_monitoring_before_run_appends_run(self):
        mod = _load_addon("addon-monitoring", "addon_monitoring")
        self.assertIsNotNone(mod)
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"runs": [], "success_count": 0, "failure_count": 0}, f)
            mod._METRICS_PATH = Path(path)
            mod._load_metrics()
            mod._before_run(profile_name="test_prof", urls=["https://example.com"])
            self.assertEqual(len(mod._metrics["runs"]), 1)
            run = mod._metrics["runs"][0]
            self.assertEqual(run.get("profile"), "test_prof")
            self.assertEqual(run.get("urls"), ["https://example.com"])
            self.assertEqual(run.get("status"), "running")
            self.assertIn("started_at", run)
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestAddonAudit(unittest.TestCase):
    def test_audit_module_has_register_and_hooks(self):
        mod = _load_addon("addon-audit", "addon_audit")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))
        self.assertTrue(hasattr(mod, "_before_run"))
        self.assertTrue(callable(mod._before_run))
        self.assertTrue(hasattr(mod, "_on_success"))
        self.assertTrue(callable(mod._on_success))
        self.assertTrue(hasattr(mod, "_on_failure"))
        self.assertTrue(callable(mod._on_failure))
        self.assertTrue(hasattr(mod, "_append"))
        self.assertTrue(callable(mod._append))

    def test_audit_append_writes_entry(self):
        import tempfile
        mod = _load_addon("addon-audit", "addon_audit")
        self.assertIsNotNone(mod)
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            mod._AUDIT_PATH = Path(path)
            mod._append("test_event", key="value")
            self.assertTrue(Path(path).exists())
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self.assertIn("test_event", content)
            self.assertIn("key", content)
            self.assertIn("value", content)
            self.assertIn("at", content)
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestAddonNotifications(unittest.TestCase):
    def test_notifications_module_has_register_and_hooks(self):
        mod = _load_addon("addon-notifications", "addon_notifications")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))
        self.assertTrue(hasattr(mod, "_on_success"))
        self.assertTrue(callable(mod._on_success))
        self.assertTrue(hasattr(mod, "_on_failure"))
        self.assertTrue(callable(mod._on_failure))

    def test_notifications_load_config_missing_uses_defaults(self):
        mod = _load_addon("addon-notifications", "addon_notifications")
        self.assertIsNotNone(mod)
        orig = getattr(mod, "_CONFIG_PATH", None)
        mod._CONFIG_PATH = ROOT / "data" / "nonexistent_notifications_12345.json"
        self.assertFalse(mod._CONFIG_PATH.exists())
        mod._load_config()
        self.assertIn("webhook_url", mod._config)
        self.assertIn("discord_webhook", mod._config)
        if orig is not None:
            mod._CONFIG_PATH = orig


class TestAddonPackaging(unittest.TestCase):
    def test_packaging_module_has_register(self):
        mod = _load_addon("addon-packaging", "addon_packaging")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))


class TestAddonTelemetry(unittest.TestCase):
    def test_telemetry_module_has_register(self):
        mod = _load_addon("addon-telemetry", "addon_telemetry")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))

    def test_telemetry_load_config_missing_uses_env_defaults(self):
        mod = _load_addon("addon-telemetry", "addon_telemetry")
        self.assertIsNotNone(mod)
        orig = getattr(mod, "_CONFIG_PATH", None)
        mod._CONFIG_PATH = ROOT / "data" / "nonexistent_telemetry_12345.json"
        self.assertFalse(mod._CONFIG_PATH.exists())
        mod._load_config()
        self.assertIsInstance(mod._config["enabled"], bool)
        self.assertIsInstance(mod._config["endpoint_url"], str)
        if orig is not None:
            mod._CONFIG_PATH = orig


class TestAddonVideo(unittest.TestCase):
    def test_video_module_has_register_and_hooks(self):
        mod = _load_addon("addon-video", "addon_video")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))
        self.assertTrue(hasattr(mod, "_load_config"))
        self.assertTrue(callable(mod._load_config))
        self.assertTrue(hasattr(mod, "_on_config_loaded"))
        self.assertTrue(callable(mod._on_config_loaded))

    def test_video_load_config_missing_returns_tuple(self):
        mod = _load_addon("addon-video", "addon_video")
        self.assertIsNotNone(mod)
        orig = getattr(mod, "_CONFIG_PATH", None)
        mod._CONFIG_PATH = ROOT / "data" / "nonexistent_video_12345.json"
        self.assertFalse(mod._CONFIG_PATH.exists())
        result = mod._load_config()
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        self.assertIsInstance(result[0], bool)
        self.assertIsInstance(result[1], str)
        if orig is not None:
            mod._CONFIG_PATH = orig


class TestAddonProxy(unittest.TestCase):
    def test_proxy_module_has_register_and_get_next_proxy(self):
        mod = _load_addon("addon-proxy", "addon_proxy")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))
        self.assertTrue(hasattr(mod, "get_next_proxy"))
        self.assertTrue(callable(mod.get_next_proxy))
        self.assertTrue(hasattr(mod, "_before_run"))
        self.assertTrue(callable(mod._before_run))

    def test_proxy_load_proxies_missing_returns_empty(self):
        mod = _load_addon("addon-proxy", "addon_proxy")
        self.assertIsNotNone(mod)
        orig = getattr(mod, "_PROXY_LIST_PATH", None)
        mod._PROXY_LIST_PATH = ROOT / "data" / "nonexistent_proxy_list_12345.json"
        self.assertFalse(mod._PROXY_LIST_PATH.exists())
        proxies = mod._load_proxies()
        self.assertEqual(proxies, [])
        self.assertEqual(mod.get_next_proxy(), "")
        if orig is not None:
            mod._PROXY_LIST_PATH = orig


class TestAddonQueue(unittest.TestCase):
    def test_queue_module_has_push_pop_register(self):
        mod = _load_addon("addon-queue", "addon_queue")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "push"))
        self.assertTrue(callable(mod.push))
        self.assertTrue(hasattr(mod, "pop_next"))
        self.assertTrue(callable(mod.pop_next))
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))

    def test_pop_next_empty_returns_none(self):
        mod = _load_addon("addon-queue", "addon_queue")
        self.assertIsNotNone(mod)
        # Sans fichier queue ou avec items vide, pop_next retourne None
        result = mod.pop_next()
        self.assertIsNone(result)

    def test_push_then_pop_returns_item(self):
        mod = _load_addon("addon-queue", "addon_queue")
        self.assertIsNotNone(mod)
        import tempfile
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"items": [], "results": []}, f)
            mod._QUEUE_PATH = Path(path)
            mod.push("test_profile", ["https://example.com/product"])
            result = mod.pop_next()
            self.assertIsNotNone(result)
            self.assertEqual(result[0], "test_profile")
            self.assertEqual(result[1], ["https://example.com/product"])
        finally:
            if os.path.exists(path):
                os.unlink(path)


class TestAddonScheduler(unittest.TestCase):
    def test_scheduler_module_has_register(self):
        mod = _load_addon("addon-scheduler", "addon_scheduler")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))

    def test_scheduler_load_schedules_missing_returns_empty(self):
        mod = _load_addon("addon-scheduler", "addon_scheduler")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "_load_schedules"))
        # Sans fichier schedules, _load_schedules retourne liste vide
        orig = getattr(mod, "_SCHEDULES_FILE", None)
        mod._SCHEDULES_FILE = ROOT / "data" / "nonexistent_schedule_12345.json"
        self.assertFalse(mod._SCHEDULES_FILE.exists())
        result = mod._load_schedules()
        self.assertEqual(result, [])
        if orig is not None:
            mod._SCHEDULES_FILE = orig


class TestAddonApi(unittest.TestCase):
    def test_api_module_has_run_server_and_register(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "run_api_server"))
        self.assertTrue(callable(mod.run_api_server))
        self.assertTrue(hasattr(mod, "register"))
        self.assertTrue(callable(mod.register))

    def test_api_health_returns_ok(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/health", timeout=2
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data.get("status"), "ok")
                self.assertEqual(data.get("service"), "addon-api")
        finally:
            server.shutdown()
            server.server_close()

    def test_api_status_returns_json_structure(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/status", timeout=2
            ) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("application/json", resp.headers.get("Content-Type", ""))
                data = json.loads(resp.read().decode("utf-8"))
                self.assertIn("runs", data)
                self.assertIn("success_count", data)
                self.assertIn("failure_count", data)
                self.assertIsInstance(data["runs"], list)
        finally:
            server.shutdown()
            server.server_close()

    def test_api_unknown_path_returns_404(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        server = HTTPServer(("127.0.0.1", 0), mod._Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            req = urllib.request.Request(f"http://127.0.0.1:{port}/unknown")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=2)
            self.assertEqual(ctx.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()

    def test_api_rate_limit_returns_429(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        # Limite à 2 requêtes pour ce test
        orig_limit = getattr(mod, "_RATE_LIMIT_REQUESTS", 60)
        mod._RATE_LIMIT_REQUESTS = 2
        mod._client_timestamps.clear()
        try:
            server = HTTPServer(("127.0.0.1", 0), mod._Handler)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                for _ in range(2):
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health", timeout=2
                    ) as resp:
                        self.assertEqual(resp.status, 200)
                req = urllib.request.Request(f"http://127.0.0.1:{port}/health")
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=2)
                self.assertEqual(ctx.exception.code, 429)
            finally:
                server.shutdown()
                server.server_close()
        finally:
            mod._RATE_LIMIT_REQUESTS = orig_limit
            mod._client_timestamps.clear()

    def test_api_stop_api_server_exists(self):
        mod = _load_addon("addon-api", "addon_api")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "stop_api_server"))
        self.assertTrue(callable(mod.stop_api_server))


class TestAddonCaptcha(unittest.TestCase):
    def test_get_solver_returns_callable(self):
        mod = _load_addon("addon-captcha", "addon_captcha")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "get_solver"))
        solver = mod.get_solver()
        self.assertTrue(callable(solver))

    def test_get_sitekey_and_action_exists(self):
        mod = _load_addon("addon-captcha", "addon_captcha")
        self.assertIsNotNone(mod)
        self.assertTrue(hasattr(mod, "_get_sitekey_and_action"))
        self.assertTrue(callable(mod._get_sitekey_and_action))

    def test_solver_without_api_key_returns_false(self):
        mod = _load_addon("addon-captcha", "addon_captcha")
        self.assertIsNotNone(mod)
        # Sans clé API, le solver doit retourner False (pas d'appel réseau)
        import os
        orig = os.environ.pop("CAPTCHA_API_KEY", None)
        try:
            orig_cfg = getattr(mod, "_config", None)
            mod._config = {}
            orig_fc = mod._load_file_config()
            def empty_fc():
                return {}
            mod._load_file_config = empty_fc
            solver = mod.get_solver()
            mock_page = type("Page", (), {"url": "https://example.com", "evaluate": lambda self, x: None})()
            result = solver({}, mock_page)
            self.assertFalse(result)
        finally:
            if orig is not None:
                os.environ["CAPTCHA_API_KEY"] = orig
            mod._config = orig_cfg if orig_cfg is not None else {}
            mod._load_file_config = orig_fc


if __name__ == "__main__":
    unittest.main()
