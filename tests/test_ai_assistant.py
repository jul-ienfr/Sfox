#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour addon-ai-assistant.

Exécution:
    python -m pytest tests/test_ai_assistant.py -v

Ces tests fonctionnent SANS aucun SDK LLM installé (mocks).
"""

import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

# Ensure project root is in path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

# ---------------------------------------------------------------------------
# Helper: import addon modules via importlib (same pattern as dashboard)
# ---------------------------------------------------------------------------
import importlib.util

_ADDON_DIR = _PROJECT_ROOT / "addons" / "addon-ai-assistant"


def _import_module(name, filename):
    """Import a module from the addon directory."""
    path = _ADDON_DIR / filename
    spec = importlib.util.spec_from_file_location(f"test_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ================================================================
# Test: Cache
# ================================================================

class TestResponseCache(unittest.TestCase):
    """Tests for cache.py ResponseCache."""

    def setUp(self):
        mod = _import_module("cache", "cache.py")
        self.cache = mod.ResponseCache()

    def test_set_and_get(self):
        self.cache.set("key1", {"text": "hello"})
        result = self.cache.get("key1", ttl_min=60)
        self.assertIsNotNone(result)
        self.assertEqual(result["text"], "hello")

    def test_get_missing_key(self):
        result = self.cache.get("nonexistent", ttl_min=60)
        self.assertIsNone(result)

    def test_ttl_expiry(self):
        self.cache.set("key2", {"text": "test"})
        # Manually set old timestamp
        self.cache._store["key2"]["timestamp"] = time.time() - 3700  # >1 hour
        result = self.cache.get("key2", ttl_min=60)
        self.assertIsNone(result)

    def test_clear(self):
        self.cache.set("a", {"x": 1})
        self.cache.set("b", {"x": 2})
        self.cache.clear()
        self.assertIsNone(self.cache.get("a"))
        self.assertIsNone(self.cache.get("b"))

    def test_stats(self):
        self.cache.clear()
        self.cache.set("s1", {"v": 1})
        self.cache.get("s1", ttl_min=60)  # hit
        self.cache.get("s2", ttl_min=60)  # miss
        stats = self.cache.stats()
        self.assertEqual(stats["hits"], 1)
        self.assertEqual(stats["misses"], 1)
        self.assertEqual(stats["size"], 1)
        self.assertAlmostEqual(stats["hit_rate_pct"], 50.0, places=0)

    def test_invalidate(self):
        self.cache.set("del_me", {"v": 1})
        self.assertTrue(self.cache.invalidate("del_me"))
        self.assertIsNone(self.cache.get("del_me"))

    def test_eviction(self):
        # Fill cache beyond limit (500)
        for i in range(510):
            self.cache.set(f"k{i}", {"v": i})
        self.assertLessEqual(len(self.cache._store), 500)


# ================================================================
# Test: Rate Limiter
# ================================================================

class TestRateLimiter(unittest.TestCase):
    """Tests for rate_limiter.py RateLimiter."""

    def setUp(self):
        mod = _import_module("rate_limiter", "rate_limiter.py")
        self.rl = mod.RateLimiter(limits={"test_provider": 5})

    def test_can_call_under_limit(self):
        self.assertTrue(self.rl.can_call("test_provider", buffer_pct=0))

    def test_can_call_over_limit(self):
        for _ in range(5):
            self.rl.record_call("test_provider")
        self.assertFalse(self.rl.can_call("test_provider", buffer_pct=0))

    def test_buffer_pct(self):
        # Limit 5, buffer 20% → effective limit = 4
        for _ in range(4):
            self.rl.record_call("test_provider")
        self.assertFalse(self.rl.can_call("test_provider", buffer_pct=20))

    def test_window_reset(self):
        self.rl.record_call("test_provider")
        # Manually age the entry beyond 60s
        self.rl._calls["test_provider"][0] = time.time() - 70
        self.assertTrue(self.rl.can_call("test_provider", buffer_pct=0))

    def test_get_remaining_pct(self):
        # 0 calls → 100%
        self.assertEqual(self.rl.get_remaining_pct("test_provider"), 100.0)
        # 3 calls → 40% remaining
        for _ in range(3):
            self.rl.record_call("test_provider")
        self.assertEqual(self.rl.get_remaining_pct("test_provider"), 40.0)

    def test_get_best_available(self):
        mod = _import_module("rate_limiter", "rate_limiter.py")
        rl = mod.RateLimiter(limits={"a": 10, "b": 10})
        for _ in range(8):
            rl.record_call("a")
        for _ in range(2):
            rl.record_call("b")
        best = rl.get_best_available_provider(["a", "b"], buffer_pct=0)
        self.assertEqual(best, "b")

    def test_reset(self):
        self.rl.record_call("test_provider")
        self.rl.reset("test_provider")
        self.assertEqual(self.rl.get_remaining_pct("test_provider"), 100.0)


# ================================================================
# Test: Context Builder
# ================================================================

class TestContextBuilder(unittest.TestCase):
    """Tests for context_builder.py."""

    def setUp(self):
        self.cb = _import_module("context_builder", "context_builder.py")

    def test_compress_dom_removes_scripts(self):
        html = '<div><script>alert("x")</script><input type="text" name="email"></div>'
        result = self.cb.compress_dom(html)
        self.assertNotIn("script", result.lower())
        self.assertIn("input", result)

    def test_compress_dom_removes_styles(self):
        html = '<div><style>.foo{color:red}</style><button>Click</button></div>'
        result = self.cb.compress_dom(html)
        self.assertNotIn("style", result.lower().replace("stylesheet", ""))
        self.assertIn("button", result)

    def test_compress_dom_truncation(self):
        html = "x" * 10000
        result = self.cb.compress_dom(html, max_length=100)
        self.assertLessEqual(len(result), 120)  # 100 + truncation marker

    def test_mask_email(self):
        text = "Contact: user@example.com for info"
        result = self.cb.mask_sensitive_values(text)
        self.assertNotIn("user@example.com", result)
        self.assertIn("***@***.com", result)

    def test_mask_card_number(self):
        text = "Card: 4111-1111-1111-1111"
        result = self.cb.mask_sensitive_values(text)
        self.assertNotIn("4111-1111-1111-1111", result)

    def test_mask_phone(self):
        text = "Tel: +33 6 12 34 56 78"
        result = self.cb.mask_sensitive_values(text)
        self.assertNotIn("12 34 56 78", result)

    def test_build_session_context_truncation(self):
        events = [{"type": "click", "selector": f"#btn{i}", "tag": "button"} for i in range(100)]
        session = {"site": "example.com", "events": events}
        result = self.cb.build_session_context(session, max_events=50)
        parsed = json.loads(result)
        self.assertTrue(parsed["truncated"])
        self.assertEqual(len(parsed["events"]), 50)

    def test_build_session_context_empty(self):
        result = self.cb.build_session_context(None)
        self.assertIn("Aucune", result)

    def test_build_step_failure_context(self):
        result = self.cb.build_step_failure_context(
            step_name="fill_email",
            phase="address",
            diagnostic={"cause": "element_not_found"},
            candidates=[{"selector": "#email", "tag": "input", "text": ""}],
            dom_snippet='<form><input id="email" type="email"></form>',
            config_excerpt={"phases": {"address": {"email": "#email"}}},
        )
        self.assertIn("fill_email", result)
        self.assertIn("address", result)
        self.assertIn("#email", result)

    def test_build_chat_context(self):
        result = self.cb.build_chat_context(
            metrics={"success_count": 10, "failure_count": 3},
            recent_errors=[{"type": "timeout", "message": "Page timed out"}],
            sites=[{"name": "mysite.com"}],
        )
        self.assertIn("10 succès", result)
        self.assertIn("timeout", result)
        self.assertIn("mysite.com", result)


# ================================================================
# Test: Feedback + DOM Index
# ================================================================

class TestFeedback(unittest.TestCase):
    """Tests for feedback.py."""

    def setUp(self):
        self.fb = _import_module("feedback", "feedback.py")
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_record_and_get_feedback(self):
        self.fb.record_feedback(
            task="suggest_fix",
            problem_context="element_not_found on #email",
            suggestion={"selector": "#user-email", "confidence": 85},
            accepted=True,
            data_dir=self.tmpdir,
            domain="example.com",
            step_type="address",
        )
        feedbacks = self.fb.get_relevant_feedbacks(
            task="suggest_fix",
            domain="example.com",
            data_dir=self.tmpdir,
        )
        self.assertEqual(len(feedbacks), 1)
        self.assertTrue(feedbacks[0]["accepted"])

    def test_get_feedbacks_filters_rejected(self):
        self.fb.record_feedback("suggest_fix", "ctx1", {"s": "a"}, True, self.tmpdir)
        self.fb.record_feedback("suggest_fix", "ctx2", {"s": "b"}, False, self.tmpdir)
        feedbacks = self.fb.get_relevant_feedbacks("suggest_fix", data_dir=self.tmpdir)
        self.assertEqual(len(feedbacks), 1)

    def test_get_feedbacks_limit(self):
        for i in range(10):
            self.fb.record_feedback("suggest_fix", f"ctx{i}", {"s": f"v{i}"}, True, self.tmpdir)
        feedbacks = self.fb.get_relevant_feedbacks("suggest_fix", data_dir=self.tmpdir, limit=3)
        self.assertEqual(len(feedbacks), 3)


class TestDOMIndex(unittest.TestCase):
    """Tests for feedback.py DOMIndex."""

    def setUp(self):
        self.fb = _import_module("feedback", "feedback.py")
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_index_and_find_similar(self):
        dom1 = '<form><input id="email" name="email" type="email"><button id="submit">OK</button></form>'
        solution1 = {"selector": "#email", "action": "fill"}
        self.fb.DOMIndex.index_snapshot(dom1, solution1, domain="test.com", data_dir=self.tmpdir)

        # Similar DOM (same inputs)
        dom2 = '<form class="new"><input id="email" name="email" type="email"><button id="submit">Submit</button></form>'
        match = self.fb.DOMIndex.find_similar(dom2, threshold=0.5, data_dir=self.tmpdir)
        self.assertIsNotNone(match)
        self.assertEqual(match["solution"]["selector"], "#email")

    def test_no_match_below_threshold(self):
        dom1 = '<form><input id="email" type="email"></form>'
        self.fb.DOMIndex.index_snapshot(dom1, {"selector": "#email"}, data_dir=self.tmpdir)

        dom2 = '<div><select name="country"><option>FR</option></select></div>'
        match = self.fb.DOMIndex.find_similar(dom2, threshold=0.7, data_dir=self.tmpdir)
        self.assertIsNone(match)


# ================================================================
# Test: Consensus
# ================================================================

class TestConsensus(unittest.TestCase):
    """Tests for consensus.py."""

    def setUp(self):
        self.cons = _import_module("consensus", "consensus.py")

    def test_consensus_same_selector(self):
        """2 providers return same selector → consensus True."""
        def mock_get_provider(name, config):
            mock = MagicMock()
            mock.call.return_value = {
                "text": json.dumps({"selector": "#email", "suggestion": "Use #email", "confidence": 90}),
                "usage": {"input_tokens": 100, "output_tokens": 50},
            }
            mock._model = "test"
            return mock

        result = self.cons.consensus_call(
            task="suggest_fix",
            system="test system",
            messages=[{"role": "user", "content": "test"}],
            providers_list=["provA", "provB"],
            config={"providers": {"provA": {"model": "m"}, "provB": {"model": "m"}}, "temperature": 0.3},
            get_provider_fn=mock_get_provider,
        )
        self.assertTrue(result["consensus"])
        self.assertGreaterEqual(result["confidence"], 90)

    def test_consensus_different_selectors(self):
        """2 providers return different selectors → consensus False."""
        call_count = [0]
        def mock_get_provider(name, config):
            mock = MagicMock()
            call_count[0] += 1
            sel = "#email" if call_count[0] % 2 == 0 else "#user-email"
            mock.call.return_value = {
                "text": json.dumps({"selector": sel, "suggestion": f"Use {sel}", "confidence": 80}),
                "usage": {"input_tokens": 100, "output_tokens": 50},
            }
            mock._model = "test"
            return mock

        result = self.cons.consensus_call(
            task="suggest_fix",
            system="test",
            messages=[{"role": "user", "content": "test"}],
            providers_list=["provA", "provB"],
            config={"providers": {"provA": {"model": "m"}, "provB": {"model": "m"}}, "temperature": 0.3},
            get_provider_fn=mock_get_provider,
        )
        self.assertFalse(result["consensus"])


# ================================================================
# Test: LLM Engine (mocked)
# ================================================================

class TestLLMEngineHelpers(unittest.TestCase):
    """Tests for llm_engine.py helper functions."""

    def setUp(self):
        self.engine = _import_module("llm_engine", "llm_engine.py")

    def test_parse_json_clean(self):
        text = '{"summary": "test", "issues": []}'
        result = self.engine._parse_json_response(text)
        self.assertEqual(result["summary"], "test")

    def test_parse_json_with_markdown(self):
        text = '```json\n{"key": "value"}\n```'
        result = self.engine._parse_json_response(text)
        self.assertEqual(result["key"], "value")

    def test_parse_json_embedded(self):
        text = 'Here is the result:\n{"score": 85}\nDone.'
        result = self.engine._parse_json_response(text)
        self.assertEqual(result["score"], 85)

    def test_parse_json_invalid(self):
        text = 'This is not JSON at all'
        result = self.engine._parse_json_response(text)
        self.assertTrue(result.get("parse_error"))

    def test_resolve_provider_default(self):
        config = {"default_provider": "openai", "task_providers": {"chat": None}}
        result = self.engine._resolve_provider("chat", config)
        self.assertEqual(result, "openai")

    def test_resolve_provider_override(self):
        config = {
            "default_provider": "openai",
            "task_providers": {"chat": "gemini"},
            "providers": {"gemini": {"api_key": "test-key", "model": "gemini-2.0-flash"}},
        }
        # Need to mock credential
        with patch.dict(os.environ, {"GOOGLE_API_KEY": "test-key"}):
            result = self.engine._resolve_provider("chat", config)
            self.assertEqual(result, "gemini")

    def test_should_downgrade_simple_task(self):
        config = {"optimizations": {"auto_downgrade_model": True}}
        self.assertTrue(self.engine._should_downgrade("validate_selector", 100, config))

    def test_should_downgrade_low_tokens(self):
        config = {"optimizations": {"auto_downgrade_model": True}}
        self.assertTrue(self.engine._should_downgrade("chat", 200, config))

    def test_should_not_downgrade_normal(self):
        config = {"optimizations": {"auto_downgrade_model": True}}
        self.assertFalse(self.engine._should_downgrade("chat", 4096, config))

    def test_cache_key_deterministic(self):
        k1 = self.engine._cache_key("p", "m", "sys", [{"role": "user", "content": "hi"}])
        k2 = self.engine._cache_key("p", "m", "sys", [{"role": "user", "content": "hi"}])
        self.assertEqual(k1, k2)

    def test_cache_key_differs(self):
        k1 = self.engine._cache_key("p", "m", "sys", [{"role": "user", "content": "hi"}])
        k2 = self.engine._cache_key("p", "m", "sys", [{"role": "user", "content": "bye"}])
        self.assertNotEqual(k1, k2)


class TestAnthropicProviderMock(unittest.TestCase):
    """Test AnthropicProvider with mocked SDK."""

    def setUp(self):
        self.engine = _import_module("llm_engine", "llm_engine.py")

    @patch.dict("sys.modules", {"anthropic": MagicMock()})
    def test_call_format(self):
        """Verify AnthropicProvider.call() uses correct format."""
        mock_anthropic = sys.modules["anthropic"]
        mock_client = MagicMock()
        mock_anthropic.Anthropic.return_value = mock_client

        mock_response = MagicMock()
        mock_response.content = [MagicMock(text='{"test": true}')]
        mock_response.usage.input_tokens = 100
        mock_response.usage.output_tokens = 50
        mock_response.model = "claude-sonnet-4-5-20250929"
        mock_response.stop_reason = "end_turn"
        mock_client.messages.create.return_value = mock_response

        provider = self.engine.AnthropicProvider(api_key="test-key")
        provider._model = "claude-sonnet-4-5-20250929"
        result = provider.call(
            system="Test system",
            messages=[{"role": "user", "content": "hello"}],
        )

        self.assertEqual(result["text"], '{"test": true}')
        self.assertEqual(result["usage"]["input_tokens"], 100)
        mock_client.messages.create.assert_called_once()


class TestOpenAICompatibleProviderMock(unittest.TestCase):
    """Test OpenAICompatibleProvider with mocked SDK."""

    def setUp(self):
        self.engine = _import_module("llm_engine", "llm_engine.py")

    @patch.dict("sys.modules", {"openai": MagicMock()})
    def test_call_format(self):
        mock_openai = sys.modules["openai"]
        mock_client = MagicMock()
        mock_openai.OpenAI.return_value = mock_client

        mock_choice = MagicMock()
        mock_choice.message.content = '{"result": true}'
        mock_choice.finish_reason = "stop"
        mock_response = MagicMock()
        mock_response.choices = [mock_choice]
        mock_response.usage.prompt_tokens = 80
        mock_response.usage.completion_tokens = 40
        mock_response.model = "gpt-4o"
        mock_client.chat.completions.create.return_value = mock_response

        provider = self.engine.OpenAICompatibleProvider(
            name="openai",
            base_url="https://api.openai.com/v1",
            api_key="test-key",
        )
        provider._model = "gpt-4o"
        result = provider.call(
            system="Test",
            messages=[{"role": "user", "content": "hi"}],
        )

        self.assertEqual(result["text"], '{"result": true}')
        self.assertEqual(result["usage"]["input_tokens"], 80)

    def test_http_fallback_builds_request(self):
        """When no SDK, HTTP fallback should work."""
        provider = self.engine.OpenAICompatibleProvider(
            name="custom",
            base_url="http://localhost:1234",
            api_key="test",
            auth_type="openai",
        )
        provider._client = None  # Force HTTP fallback
        provider._model = "test-model"

        # Mock urllib
        with patch("urllib.request.urlopen") as mock_urlopen:
            mock_resp = MagicMock()
            mock_resp.read.return_value = json.dumps({
                "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5},
                "model": "test-model",
            }).encode("utf-8")
            mock_resp.__enter__ = lambda s: s
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_urlopen.return_value = mock_resp

            result = provider.call("system", [{"role": "user", "content": "test"}])
            self.assertEqual(result["text"], "ok")


# ================================================================
# Test: __init__.py functions
# ================================================================

class TestAddonInit(unittest.TestCase):
    """Test addon __init__.py functions."""

    def setUp(self):
        # Import via importlib to avoid module conflicts
        self.mod = _import_module("init", "__init__.py")

    def test_get_credential_env_var(self):
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test-123"}):
            result = self.mod._get_credential("anthropic")
            self.assertIsNotNone(result)
            self.assertEqual(result[0], "env")
            self.assertEqual(result[1], "sk-test-123")

    def test_get_credential_none(self):
        with patch.dict(os.environ, {}, clear=True):
            # Also clear config
            self.mod._config.set("providers", {
                "anthropic": {"api_key": "", "setup_token": ""},
            })
            result = self.mod._get_credential("anthropic")
            self.assertIsNone(result)

    def test_get_credential_ollama(self):
        result = self.mod._get_credential("ollama")
        self.assertIsNotNone(result)
        self.assertEqual(result[0], "none")

    def test_provider_for_task_default(self):
        self.mod._config.set("default_provider", "openai")
        self.mod._config.set("task_providers", {"chat": None})
        result = self.mod._get_provider_for_task("chat")
        self.assertEqual(result, "openai")

    def test_get_status(self):
        status = self.mod.get_status()
        self.assertIn("available", status)
        self.assertIn("providers_status", status)
        self.assertIn("anthropic", status["providers_status"])

    def test_get_config_masks_keys(self):
        self.mod._config.set("providers", {
            "openai": {"api_key": "sk-1234567890abcdef", "model": "gpt-4o", "max_tokens": 4096},
        })
        cfg = self.mod.get_config()
        openai_cfg = cfg["providers"]["openai"]
        # Key should be masked
        self.assertIn("***", openai_cfg["api_key"])
        self.assertNotEqual(openai_cfg["api_key"], "sk-1234567890abcdef")

    def test_get_usage(self):
        usage = self.mod.get_usage()
        self.assertIn("total_calls", usage)
        self.assertIn("total_input_tokens", usage)

    def test_list_analyses_empty(self):
        analyses = self.mod.list_analyses()
        self.assertIsInstance(analyses, list)


if __name__ == "__main__":
    unittest.main()
