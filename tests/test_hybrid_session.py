"""
Tests pour HybridSession, EventCapture, FrameInjector, PageHealthCheck,
DialogHandler et les fonctions de merge/config (tasks 7.5 + 7.6).

Couvre :
1. HybridSession — lifecycle, save/load, to_dict, undo, find_pending
2. EventCapture — register, dedup, clear, eviction
3. FrameInjector — blocklist filtering, frame injection
4. PageHealthCheck — check_alive, start/stop heartbeat
5. DialogHandler — install, handle, dialogs_log
6. Config merge — find_config_path_for_domain, remove_steps_from_config
"""

import json
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------

try:
    from recording_engine import EventCapture, FrameInjector, DialogHandler, PageHealthCheck
except ImportError:
    pytest.skip("recording_engine not importable", allow_module_level=True)

try:
    from hybrid_checkout import (
        HybridSession,
        find_config_path_for_domain,
        remove_steps_from_config,
        merge_learned_into_config,
        HYBRID_SESSIONS_DIR,
        SITE_CONFIGS_DIR,
    )
except ImportError:
    pytest.skip("hybrid_checkout not importable", allow_module_level=True)


# ---------------------------------------------------------------------------
# 1. EventCapture
# ---------------------------------------------------------------------------

class TestEventCapture:
    """Tests dedup, register, clear, eviction."""

    @pytest.mark.unit
    def test_register_returns_true_first_time(self):
        ec = EventCapture()
        event = {"timestamp": 1, "type": "click", "selector": "#btn"}
        assert ec.register(event) is True

    @pytest.mark.unit
    def test_register_returns_false_duplicate(self):
        ec = EventCapture()
        event = {"timestamp": 1, "type": "click", "selector": "#btn"}
        ec.register(event)
        assert ec.register(event) is False

    @pytest.mark.unit
    def test_is_duplicate_after_register(self):
        ec = EventCapture()
        event = {"timestamp": 1, "type": "click", "selector": "#btn"}
        assert ec.is_duplicate(event) is False
        ec.register(event)
        assert ec.is_duplicate(event) is True

    @pytest.mark.unit
    def test_different_events_both_registered(self):
        ec = EventCapture()
        e1 = {"timestamp": 1, "type": "click", "selector": "#a"}
        e2 = {"timestamp": 2, "type": "input", "selector": "#b"}
        assert ec.register(e1) is True
        assert ec.register(e2) is True
        assert ec.count == 2

    @pytest.mark.unit
    def test_clear_resets_all(self):
        ec = EventCapture()
        for i in range(5):
            ec.register({"timestamp": i, "type": "click", "selector": f"#btn{i}"})
        assert ec.count == 5
        ec.clear()
        assert ec.count == 0

    @pytest.mark.unit
    def test_custom_dedup_key(self):
        """Custom key fn should control dedup logic."""
        ec = EventCapture(dedup_key_fn=lambda e: (e.get("id"),))
        e1 = {"id": "x", "timestamp": 1, "type": "click"}
        e2 = {"id": "x", "timestamp": 2, "type": "input"}  # Same id → dup
        assert ec.register(e1) is True
        assert ec.register(e2) is False

    @pytest.mark.unit
    def test_eviction_when_over_max(self):
        """When _MAX_SEEN exceeded, old entries should be evicted."""
        ec = EventCapture()
        ec._MAX_SEEN = 100  # Lower limit for test speed
        for i in range(150):
            ec.register({"timestamp": i, "type": "click", "selector": f"#{i}"})
        # After eviction, count should be less than 150
        assert ec.count < 150

    @pytest.mark.unit
    def test_thread_safety(self):
        """Multiple threads registering concurrently should not crash."""
        ec = EventCapture()
        errors = []

        def worker(start):
            try:
                for i in range(100):
                    ec.register({"timestamp": start + i, "type": "click", "selector": f"#{start}_{i}"})
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=worker, args=(t * 1000,)) for t in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=5)
        assert errors == [], f"Thread errors: {errors}"
        assert ec.count == 400


# ---------------------------------------------------------------------------
# 2. HybridSession
# ---------------------------------------------------------------------------

class TestHybridSession:
    """Tests session lifecycle, save/load, undo, find_pending."""

    @pytest.mark.unit
    def test_init_defaults(self):
        s = HybridSession(domain="example.com")
        assert s.domain == "example.com"
        assert s.status == "in_progress"
        assert s.learned_items == []
        assert s.steps_to_remove == []
        assert len(s.session_id) == 8

    @pytest.mark.unit
    def test_to_dict_contains_all_fields(self):
        s = HybridSession(domain="example.com", start_url="https://example.com", profile_name="test")
        d = s.to_dict()
        assert d["domain"] == "example.com"
        assert d["start_url"] == "https://example.com"
        assert d["profile_name"] == "test"
        assert d["status"] == "in_progress"
        assert "session_id" in d
        assert "started_at" in d
        assert "learned_items" in d
        assert "steps_to_remove" in d

    @pytest.mark.unit
    def test_add_learned_item(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="test.com")
        item = {"step_name": "email", "selector": "#email", "phase": "billing"}
        s.add_learned_item(item)
        assert len(s.learned_items) == 1
        assert s.learned_items[0] == item
        # Should auto-save
        saved = tmp_path / f"{s.session_id}.json"
        assert saved.exists()

    @pytest.mark.unit
    def test_add_step_to_remove_dedup(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="test.com")
        s.add_step_to_remove("old_step")
        s.add_step_to_remove("old_step")  # duplicate
        assert s.steps_to_remove == ["old_step"]

    @pytest.mark.unit
    def test_undo_last_learned(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="test.com")
        s.add_learned_item({"step_name": "a"})
        s.add_learned_item({"step_name": "b"})
        removed = s.undo_last_learned()
        assert removed == {"step_name": "b"}
        assert len(s.learned_items) == 1

    @pytest.mark.unit
    def test_undo_empty_returns_none(self):
        s = HybridSession()
        assert s.undo_last_learned() is None

    @pytest.mark.unit
    def test_save_and_load_roundtrip(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="roundtrip.com", start_url="https://roundtrip.com", profile_name="p1")
        s.learned_items = [{"step_name": "email", "selector": "#email"}]
        s.steps_to_remove = ["old_field"]
        s.status = "paused"
        s.save()

        loaded = HybridSession.load(s.session_id)
        assert loaded is not None
        assert loaded.domain == "roundtrip.com"
        assert loaded.profile_name == "p1"
        assert loaded.status == "paused"
        assert loaded.learned_items == [{"step_name": "email", "selector": "#email"}]
        assert loaded.steps_to_remove == ["old_field"]

    @pytest.mark.unit
    def test_load_nonexistent_returns_none(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        assert HybridSession.load("nonexistent") is None

    @pytest.mark.unit
    def test_load_corrupt_file_returns_none(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        (tmp_path / "corrupt.json").write_text("not json {{{", encoding="utf-8")
        assert HybridSession.load("corrupt") is None

    @pytest.mark.unit
    def test_find_pending(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="pending.com")
        s.status = "in_progress"
        s.save()
        found = HybridSession.find_pending("pending.com")
        assert found is not None
        assert found.session_id == s.session_id

    @pytest.mark.unit
    def test_find_pending_ignores_non_matching(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="other.com")
        s.save()
        assert HybridSession.find_pending("notfound.com") is None

    @pytest.mark.unit
    def test_find_pending_ignores_merged(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.HYBRID_SESSIONS_DIR", tmp_path)
        s = HybridSession(domain="done.com")
        s.status = "merged"
        s.save()
        assert HybridSession.find_pending("done.com") is None

    @pytest.mark.unit
    def test_reset_choice(self):
        s = HybridSession()
        s.user_choice = "stop"
        s.add_mode = True
        s.undo_requested = True
        s.reset_choice()
        assert s.user_choice == ""
        assert s.add_mode is False
        assert s.undo_requested is False


# ---------------------------------------------------------------------------
# 3. FrameInjector
# ---------------------------------------------------------------------------

class TestFrameInjector:
    """Tests blocklist filtering and inject_all."""

    def _make_mock_page(self, frames=None):
        """Create a mock Playwright page."""
        page = MagicMock()
        main_frame = MagicMock()
        page.main_frame = main_frame
        page.frames = [main_frame] + (frames or [])
        return page

    def _make_mock_frame(self, url="https://example.com/frame", visible=True):
        frame = MagicMock()
        frame.url = url
        frame.evaluate = MagicMock(side_effect=lambda expr, **kw:
            True if "innerWidth" in str(expr) else "ok")
        if not visible:
            frame.evaluate = MagicMock(side_effect=lambda expr, **kw:
                False if "innerWidth" in str(expr) else "ok")
        return frame

    @pytest.mark.unit
    def test_inject_main_page_only(self):
        fi = FrameInjector()
        page = self._make_mock_page()
        count = fi.inject_all(page, "console.log('test')")
        assert count == 1
        page.evaluate.assert_called_once_with("console.log('test')")

    @pytest.mark.unit
    def test_inject_page_plus_iframe(self):
        frame = self._make_mock_frame()
        fi = FrameInjector()
        page = self._make_mock_page(frames=[frame])
        count = fi.inject_all(page, "test()")
        assert count == 2  # main + 1 iframe

    @pytest.mark.unit
    @pytest.mark.parametrize("blocked_url", [
        "https://js.stripe.com/v3",
        "https://www.paypal.com/sdk",
        "https://www.google.com/recaptcha/api",
        "https://checkout.adyen.com/v3",
        "https://www.hcaptcha.com/1/api.js",
    ])
    def test_blocklist_filters_third_party(self, blocked_url):
        frame = self._make_mock_frame(url=blocked_url)
        fi = FrameInjector()
        page = self._make_mock_page(frames=[frame])
        count = fi.inject_all(page, "test()")
        assert count == 1  # Only main page, iframe blocked

    @pytest.mark.unit
    @pytest.mark.parametrize("skip_url", [
        "about:blank",
        "about:srcdoc",
        "javascript:void(0)",
        "",
    ])
    def test_skip_non_http_frames(self, skip_url):
        frame = MagicMock()
        frame.url = skip_url
        fi = FrameInjector()
        page = self._make_mock_page(frames=[frame])
        count = fi.inject_all(page, "test()")
        assert count == 1  # Only main page

    @pytest.mark.unit
    def test_custom_blocklist(self):
        fi = FrameInjector(blocklist=("evil.com",))
        frame_ok = self._make_mock_frame(url="https://good.com/frame")
        frame_blocked = self._make_mock_frame(url="https://evil.com/frame")
        page = self._make_mock_page(frames=[frame_ok, frame_blocked])
        count = fi.inject_all(page, "test()")
        assert count == 2  # main + good.com, evil.com blocked

    @pytest.mark.unit
    def test_setup_auto_inject_registers_listener(self):
        fi = FrameInjector()
        page = MagicMock()
        fi.setup_auto_inject(page, "test()")
        page.on.assert_called_once_with("frameattached", pytest.approx(page.on.call_args[0][1]))

    @pytest.mark.unit
    def test_inject_all_handles_exception(self):
        """If main page.evaluate raises, should not crash."""
        fi = FrameInjector()
        page = self._make_mock_page()
        page.evaluate.side_effect = Exception("page crashed")
        count = fi.inject_all(page, "test()")
        assert count == 0


# ---------------------------------------------------------------------------
# 4. PageHealthCheck
# ---------------------------------------------------------------------------

class TestPageHealthCheck:
    """Tests check_alive and heartbeat."""

    @pytest.mark.unit
    def test_check_alive_healthy_page(self):
        page = MagicMock()
        page.evaluate = MagicMock(side_effect=lambda expr, **kw:
            "complete" if "readyState" in expr else 500)
        assert PageHealthCheck.check_alive(page) is True

    @pytest.mark.unit
    def test_check_alive_empty_page(self):
        page = MagicMock()
        page.evaluate = MagicMock(side_effect=lambda expr, **kw:
            "complete" if "readyState" in expr else 10)  # body too small
        assert PageHealthCheck.check_alive(page) is False

    @pytest.mark.unit
    def test_check_alive_crashed_page(self):
        page = MagicMock()
        page.evaluate.side_effect = Exception("Target closed")
        assert PageHealthCheck.check_alive(page) is False

    @pytest.mark.unit
    def test_check_alive_invalid_readystate(self):
        page = MagicMock()
        page.evaluate = MagicMock(side_effect=lambda expr, **kw:
            "uninitialized" if "readyState" in expr else 500)
        assert PageHealthCheck.check_alive(page) is False

    @pytest.mark.unit
    def test_start_stop_heartbeat(self):
        phc = PageHealthCheck()
        page = MagicMock()
        page.evaluate = MagicMock(side_effect=lambda expr, **kw:
            "complete" if "readyState" in expr else 500)
        phc.start_heartbeat(page, interval_ms=50)
        time.sleep(0.15)
        phc.stop_heartbeat()
        assert phc._thread is None

    @pytest.mark.unit
    def test_heartbeat_calls_on_dead_callback(self):
        phc = PageHealthCheck()
        page = MagicMock()
        page.evaluate.side_effect = Exception("crashed")
        callback_called = threading.Event()
        phc.start_heartbeat(page, interval_ms=50, on_dead_cb=lambda: callback_called.set())
        callback_called.wait(timeout=2.0)
        phc.stop_heartbeat()
        assert callback_called.is_set(), "on_dead callback should have been called"


# ---------------------------------------------------------------------------
# 5. DialogHandler
# ---------------------------------------------------------------------------

class TestDialogHandler:
    """Tests dialog handling and logging."""

    @pytest.mark.unit
    def test_install_adds_listener(self):
        dh = DialogHandler()
        page = MagicMock()
        dh.install(page)
        page.on.assert_called_once_with("dialog", dh._handle)

    @pytest.mark.unit
    def test_handle_logs_dialog(self):
        dh = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "Hello World"
        dh._handle(dialog)
        assert len(dh.dialogs_log) == 1
        assert dh.dialogs_log[0]["type"] == "alert"
        assert dh.dialogs_log[0]["message"] == "Hello World"
        dialog.accept.assert_called_once()

    @pytest.mark.unit
    def test_handle_auto_accepts(self):
        dh = DialogHandler()
        dialog = MagicMock()
        dialog.type = "confirm"
        dialog.message = "Are you sure?"
        dh._handle(dialog)
        dialog.accept.assert_called_once()

    @pytest.mark.unit
    def test_custom_callback_takes_priority(self):
        dh = DialogHandler()
        custom_calls = []
        def custom_cb(dialog, info):
            custom_calls.append(info)
        page = MagicMock()
        dh.install(page, on_dialog_cb=custom_cb)

        dialog = MagicMock()
        dialog.type = "prompt"
        dialog.message = "Enter value"
        dh._handle(dialog)

        assert len(custom_calls) == 1
        dialog.accept.assert_not_called()  # Custom handler took over

    @pytest.mark.unit
    def test_clear_resets_log(self):
        dh = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "test"
        dh._handle(dialog)
        assert len(dh.dialogs_log) == 1
        dh.clear()
        assert len(dh.dialogs_log) == 0

    @pytest.mark.unit
    def test_handle_truncates_long_message(self):
        dh = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "x" * 500
        dh._handle(dialog)
        assert len(dh.dialogs_log[0]["message"]) == 200

    @pytest.mark.unit
    def test_handle_fallback_dismiss_on_accept_error(self):
        dh = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "test"
        dialog.accept.side_effect = Exception("accept failed")
        dh._handle(dialog)
        dialog.dismiss.assert_called_once()


# ---------------------------------------------------------------------------
# 6. Config merge functions (find_config_path_for_domain, remove_steps)
# ---------------------------------------------------------------------------

class TestFindConfigPathForDomain:
    """Tests config path resolution."""

    @pytest.mark.unit
    def test_finds_matching_domain(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {"domains": ["example.com", "www.example.com"]}
        (tmp_path / "example.json").write_text(json.dumps(config), encoding="utf-8")
        result = find_config_path_for_domain("example.com")
        assert result is not None
        assert result.name == "example.json"

    @pytest.mark.unit
    def test_returns_none_no_match(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {"domains": ["other.com"]}
        (tmp_path / "other.json").write_text(json.dumps(config), encoding="utf-8")
        assert find_config_path_for_domain("notfound.com") is None

    @pytest.mark.unit
    def test_returns_none_empty_dir(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        assert find_config_path_for_domain("any.com") is None

    @pytest.mark.unit
    def test_skips_corrupt_json(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        (tmp_path / "corrupt.json").write_text("not json {{{", encoding="utf-8")
        config = {"domains": ["ok.com"]}
        (tmp_path / "ok.json").write_text(json.dumps(config), encoding="utf-8")
        result = find_config_path_for_domain("ok.com")
        assert result is not None


class TestRemoveStepsFromConfig:
    """Tests step removal from injection_phases."""

    @pytest.mark.unit
    def test_removes_steps_from_phases(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {
            "domains": ["test.com"],
            "injection_phases": {
                "billing": ["email", "first_name", "last_name"],
                "shipping": ["address", "city"],
            },
        }
        (tmp_path / "test.json").write_text(json.dumps(config), encoding="utf-8")
        result = remove_steps_from_config("test.com", ["first_name", "city"])
        assert result is True
        # Verify file on disk
        updated = json.loads((tmp_path / "test.json").read_text(encoding="utf-8"))
        assert "first_name" not in updated["injection_phases"]["billing"]
        assert "city" not in updated["injection_phases"]["shipping"]
        assert "email" in updated["injection_phases"]["billing"]
        assert "address" in updated["injection_phases"]["shipping"]

    @pytest.mark.unit
    def test_returns_false_no_matching_domain(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        assert remove_steps_from_config("nonexistent.com", ["email"]) is False

    @pytest.mark.unit
    def test_returns_false_empty_steps(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {"domains": ["test.com"], "injection_phases": {"billing": ["email"]}}
        (tmp_path / "test.json").write_text(json.dumps(config), encoding="utf-8")
        assert remove_steps_from_config("test.com", []) is False

    @pytest.mark.unit
    def test_returns_false_step_not_in_phases(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {"domains": ["test.com"], "injection_phases": {"billing": ["email"]}}
        (tmp_path / "test.json").write_text(json.dumps(config), encoding="utf-8")
        result = remove_steps_from_config("test.com", ["nonexistent_step"])
        assert result is False

    @pytest.mark.unit
    def test_removes_all_steps_from_phase(self, tmp_path, monkeypatch):
        monkeypatch.setattr("hybrid_checkout.SITE_CONFIGS_DIR", tmp_path)
        config = {"domains": ["test.com"], "injection_phases": {"billing": ["email"]}}
        (tmp_path / "test.json").write_text(json.dumps(config), encoding="utf-8")
        result = remove_steps_from_config("test.com", ["email"])
        assert result is True
        updated = json.loads((tmp_path / "test.json").read_text(encoding="utf-8"))
        assert updated["injection_phases"]["billing"] == []
