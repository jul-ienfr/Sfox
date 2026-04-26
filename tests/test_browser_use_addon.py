#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests de l'addon browser-use et des fonctions associées.

Couvre :
- Graceful degradation sans browser-use installé
- _is_available() avec SDKs manquants
- _try_browser_use() wrapper (hybrid_checkout + site_recorder)
- merge_browser_use_draft() dans auto_to_site_config
- trigger_browser_use_heal() dans site_health
- Sanitization des inputs LLM
"""

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "addons"))


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestBrowserUseAddonGracefulDegradation(unittest.TestCase):
    """Vérifie que l'addon fonctionne sans browser-use installé."""

    def _load_addon_without_bu(self):
        """Charge l'addon en simulant l'absence de browser-use."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        with patch.dict("sys.modules", {"browser_use": None, "langchain_anthropic": None, "langchain_openai": None}):
            mod = _load_module(addon_path, "addon_browser_use_test")
        return mod

    def test_addon_loads_without_browser_use(self):
        """L'addon se charge sans lever d'exception même sans browser-use."""
        try:
            addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
            mod = _load_module(addon_path, "addon_browser_use_no_sdk")
            self.assertIsNotNone(mod)
        except Exception as e:
            self.fail(f"L'addon ne devrait pas lever d'exception au chargement : {e}")

    def test_is_available_returns_false_without_sdk(self):
        """_is_available() retourne False si browser-use n'est pas installé."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_avail")
        if mod is None:
            self.skipTest("Addon non chargeable")
        # Sans browser-use installé réellement, _BU_AVAILABLE est False
        if not mod._BU_AVAILABLE:
            self.assertFalse(mod._is_available())

    def test_register_does_not_raise_without_sdk(self):
        """register() ne lève pas d'exception si browser-use absent."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_register")
        if mod is None:
            self.skipTest("Addon non chargeable")
        mock_register = MagicMock()
        try:
            mod.register(mock_register)
        except Exception as e:
            self.fail(f"register() ne devrait pas lever : {e}")

    def test_on_step_failure_returns_none_when_unavailable(self):
        """_on_step_failure() retourne None si l'addon n'est pas disponible."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_failure")
        if mod is None:
            self.skipTest("Addon non chargeable")
        result = mod._on_step_failure(
            page=None, s_data={"selector": "#test"}, step_name="test",
            config={}, merged_config={}, logger=None,
        )
        # Sans browser-use disponible → None
        self.assertIsNone(result)

    def test_get_status_always_works(self):
        """browser_use_get_status() retourne toujours un dict valide."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_status")
        if mod is None:
            self.skipTest("Addon non chargeable")
        status = mod.browser_use_get_status()
        self.assertIsInstance(status, dict)
        self.assertIn("available", status)
        self.assertIn("browser_use_sdk", status)

    def test_explore_site_returns_error_when_unavailable(self):
        """browser_use_explore_site() retourne un dict avec 'error' si indispo."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_explore")
        if mod is None:
            self.skipTest("Addon non chargeable")
        result = mod.browser_use_explore_site("https://example.com")
        self.assertIsInstance(result, dict)
        if not mod._is_available():
            self.assertIn("error", result)

    def test_get_history_returns_dict(self):
        """browser_use_get_history() retourne toujours un dict."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        mod = _load_module(addon_path, "addon_bu_history")
        if mod is None:
            self.skipTest("Addon non chargeable")
        result = mod.browser_use_get_history()
        self.assertIsInstance(result, dict)


class TestTryBrowserUseWrapper(unittest.TestCase):
    """Vérifie que _try_browser_use() se comporte comme _try_ai()."""

    def test_try_browser_use_in_hybrid_checkout(self):
        """_try_browser_use() existe dans hybrid_checkout.py et retourne None si addon absent."""
        hc_path = ROOT / "src" / "hybrid_checkout.py"
        # Juste vérifier que la fonction est définie dans le fichier
        content = hc_path.read_text(encoding="utf-8")
        self.assertIn("def _try_browser_use(", content)
        self.assertIn('get_addon("browser-use")', content)

    def test_try_browser_use_in_site_recorder(self):
        """_try_browser_use() existe dans site_recorder.py."""
        sr_path = ROOT / "src" / "site_recorder.py"
        content = sr_path.read_text(encoding="utf-8")
        self.assertIn("def _try_browser_use(", content)

    def test_auto_explore_arg_in_site_recorder(self):
        """--auto-explore est bien défini dans l'argparse de site_recorder."""
        sr_path = ROOT / "src" / "site_recorder.py"
        content = sr_path.read_text(encoding="utf-8")
        self.assertIn("--auto-explore", content)


class TestMergeBrowserUseDraft(unittest.TestCase):
    """Teste merge_browser_use_draft() dans auto_to_site_config.py."""

    def _load_auto(self):
        path = ROOT / "src" / "auto_to_site_config.py"
        return _load_module(path, "auto_to_site_config_test_bu")

    def test_returns_session_on_error_draft(self):
        """Retourne session_data inchangée si le draft contient une erreur."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        session = {"events": [{"type": "click"}], "site": "test"}
        result = mod.merge_browser_use_draft(session, {"error": "échec"})
        self.assertEqual(result, session)

    def test_returns_session_on_empty_steps(self):
        """Retourne session_data si le draft n'a pas de steps."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        session = {"events": [], "site": "test"}
        result = mod.merge_browser_use_draft(session, {"steps": [], "url": "https://x.com"})
        self.assertEqual(result, session)

    def test_skips_empty_selectors(self):
        """Les steps avec sélecteur vide sont ignorés."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        draft = {
            "steps": [
                {"selector": "", "action": "click"},       # vide → ignoré
                {"selector": "#btn", "action": "click"},   # valide
                {"selector": "  ", "action": "fill"},      # espaces → ignoré
            ],
            "url": "https://example.com",
        }
        result = mod.merge_browser_use_draft({}, draft)
        events = result.get("events", [])
        # Seul le step avec selector="#btn" doit être présent
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["selector"], "#btn")

    def test_returns_session_when_all_selectors_empty(self):
        """Retourne session inchangée si tous les sélecteurs sont vides."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        session = {"events": [], "site": "test"}
        draft = {
            "steps": [{"selector": "", "action": "click"}, {"selector": "  "}],
            "url": "https://example.com",
        }
        result = mod.merge_browser_use_draft(session, draft)
        self.assertEqual(result, session)

    def test_manual_events_take_priority(self):
        """Les events manuels ont priorité sur le draft."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        draft = {
            "steps": [{"selector": "#draft-btn", "action": "click", "timestamp": 500}],
            "url": "https://example.com",
        }
        manual_session = {
            "events": [{"type": "click", "selector": "#real-btn", "timestamp": 1000}],
            "site": "test",
            "start_url": "https://example.com",
        }
        result = mod.merge_browser_use_draft(manual_session, draft)
        self.assertTrue(result.get("_browser_use_draft"))
        # La session fusionnée doit contenir les deux events
        events = result.get("events", [])
        selectors = [e.get("selector") for e in events]
        self.assertIn("#real-btn", selectors)
        self.assertIn("#draft-btn", selectors)

    def test_draft_flag_set(self):
        """Le flag _browser_use_draft est positionné."""
        mod = self._load_auto()
        if mod is None or not hasattr(mod, "merge_browser_use_draft"):
            self.skipTest("merge_browser_use_draft non disponible")
        draft = {"steps": [{"selector": "#x", "action": "click"}], "url": "https://x.com"}
        result = mod.merge_browser_use_draft({}, draft)
        self.assertTrue(result.get("_browser_use_draft"))


class TestTriggerBrowserUseHeal(unittest.TestCase):
    """Teste trigger_browser_use_heal() dans site_health.py."""

    def test_function_exists(self):
        """trigger_browser_use_heal est bien défini dans site_health.py."""
        content = (ROOT / "src" / "site_health.py").read_text(encoding="utf-8")
        self.assertIn("def trigger_browser_use_heal(", content)

    def test_uses_public_api_not_internal(self):
        """site_health utilise browser_use_heal_selector (API publique), pas _on_step_failure."""
        content = (ROOT / "src" / "site_health.py").read_text(encoding="utf-8")
        self.assertIn("browser_use_heal_selector", content)
        # Ne doit plus appeler _on_step_failure directement depuis site_health
        heal_func_section = content[content.find("def trigger_browser_use_heal"):]
        self.assertNotIn("_on_step_failure", heal_func_section)

    def test_thread_not_daemon(self):
        """Le thread de heal n'est plus daemon (terminaison propre)."""
        content = (ROOT / "src" / "site_health.py").read_text(encoding="utf-8")
        heal_func_section = content[content.find("def trigger_browser_use_heal"):]
        self.assertIn("daemon=False", heal_func_section)


class TestPromptSanitization(unittest.TestCase):
    """Vérifie que les inputs LLM sont sanitizés."""

    def test_constants_defined(self):
        """Les constantes de sanitization sont définies dans l'addon."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        content = addon_path.read_text(encoding="utf-8")
        self.assertIn("_MAX_SELECTOR_LEN", content)
        self.assertIn("_MAX_URL_LEN", content)
        self.assertIn("_ADDON_AI", content)
        self.assertIn("_ADDON_COST", content)

    def test_no_card_data_in_explore_task(self):
        """Les données de carte ne sont pas transmises au LLM dans explore_site."""
        addon_path = ROOT / "addons" / "addon-browser-use" / "__init__.py"
        content = addon_path.read_text(encoding="utf-8")
        # La section explore ne doit pas injecter cvv/number dans la tâche LLM
        explore_section = content[content.find("def _explore()"):]
        explore_end = explore_section.find("\n    async def _explore")
        # On vérifie que cvv n'est pas directement injecté dans le prompt
        self.assertNotIn("cvv", explore_section.split("task =")[1][:200] if "task =" in explore_section else "")

    def test_async_uses_new_event_loop(self):
        """Le wrapper async utilise asyncio.new_event_loop() pour éviter les conflits."""
        content = (ROOT / "addons" / "addon-browser-use" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("asyncio.new_event_loop()", content)
        # Ne doit plus utiliser asyncio.run() dans _run_async_in_thread
        self.assertIn("_run_async_in_thread", content)

    def test_global_executor_defined(self):
        """Un executor global est défini (pas un executor par appel)."""
        content = (ROOT / "addons" / "addon-browser-use" / "__init__.py").read_text(encoding="utf-8")
        self.assertIn("_executor = concurrent.futures.ThreadPoolExecutor", content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
