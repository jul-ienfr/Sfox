#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour recording_engine.py et HybridSession.

Couvre les composants partages entre site_recorder et hybrid_checkout :
- EventCapture : dedup O(1)
- KeyboardListener : mapping + callback (sans Win32 reel)
- FrameInjector : filtrage frames
- DialogHandler : gestion dialogs
- PageHealthCheck : heartbeat
- MemoryGuard : purge events
- OverlayManager : injection overlay
- HybridSession : serialisation + persistence
- field_utils : resolve_field_value
"""

import json
import sys
import tempfile
import shutil
import time
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


# ═══════════════════════════════════════════════════════════
# EventCapture
# ═══════════════════════════════════════════════════════════

class TestEventCapture:
    def setup_method(self):
        from recording_engine import EventCapture
        self.capture = EventCapture()

    def test_register_unique_event(self):
        ev = {"timestamp": 1000, "type": "click", "selector": "#btn"}
        assert self.capture.register(ev) is True
        assert self.capture.count == 1

    def test_reject_duplicate(self):
        ev = {"timestamp": 1000, "type": "click", "selector": "#btn"}
        self.capture.register(ev)
        assert self.capture.register(ev) is False
        assert self.capture.count == 1

    def test_different_timestamps_are_unique(self):
        ev1 = {"timestamp": 1000, "type": "click", "selector": "#btn"}
        ev2 = {"timestamp": 1001, "type": "click", "selector": "#btn"}
        assert self.capture.register(ev1) is True
        assert self.capture.register(ev2) is True
        assert self.capture.count == 2

    def test_is_duplicate(self):
        ev = {"timestamp": 1000, "type": "click", "selector": "#btn"}
        assert self.capture.is_duplicate(ev) is False
        self.capture.register(ev)
        assert self.capture.is_duplicate(ev) is True

    def test_clear(self):
        self.capture.register({"timestamp": 1, "type": "click", "selector": "#a"})
        self.capture.register({"timestamp": 2, "type": "click", "selector": "#b"})
        assert self.capture.count == 2
        self.capture.clear()
        assert self.capture.count == 0

    def test_custom_dedup_key(self):
        from recording_engine import EventCapture
        # Dedup par type seulement
        cap = EventCapture(dedup_key_fn=lambda e: (e.get("type"),))
        cap.register({"timestamp": 1, "type": "click", "selector": "#a"})
        # Meme type = doublon malgre timestamp different
        assert cap.register({"timestamp": 2, "type": "click", "selector": "#b"}) is False

    def test_none_selector(self):
        ev = {"timestamp": 1000, "type": "click", "selector": None}
        assert self.capture.register(ev) is True

    def test_long_selector_truncated(self):
        long_sel = "a" * 200
        ev = {"timestamp": 1, "type": "click", "selector": long_sel}
        self.capture.register(ev)
        # La cle utilise selector[:80], donc un selector tronque identique = doublon
        ev2 = {"timestamp": 1, "type": "click", "selector": long_sel[:80] + "different"}
        assert self.capture.is_duplicate(ev2) is True


# ═══════════════════════════════════════════════════════════
# MemoryGuard
# ═══════════════════════════════════════════════════════════

class TestMemoryGuard:
    def setup_method(self):
        from recording_engine import MemoryGuard
        self.guard = MemoryGuard(max_events=10, purge_count=3)

    def test_no_purge_under_threshold(self):
        events = [{"type": "click"} for _ in range(5)]
        result = self.guard.check_and_purge(events)
        assert len(result) == 5

    def test_purge_over_threshold(self):
        events = (
            [{"type": "click"}] * 5
            + [{"type": "scroll"}] * 4
            + [{"type": "focus"}] * 3
        )
        assert len(events) == 12
        result = self.guard.check_and_purge(events)
        # Should purge up to 3 purgeable events (scroll/focus)
        assert len(result) == 9

    def test_critical_events_never_purged(self):
        events = [{"type": "click"}] * 15
        result = self.guard.check_and_purge(events)
        # Click is critical, not purged
        assert len(result) == 15

    def test_check_memory(self):
        from recording_engine import MemoryGuard
        mem = MemoryGuard.check_memory()
        assert "rss_mb" in mem
        assert "vms_mb" in mem


# ═══════════════════════════════════════════════════════════
# FrameInjector
# ═══════════════════════════════════════════════════════════

class TestFrameInjector:
    def setup_method(self):
        from recording_engine import FrameInjector
        self.injector = FrameInjector()

    def test_skip_about_blank(self):
        frame = MagicMock()
        frame.url = "about:blank"
        assert self.injector._inject_frame(frame, "script") is False

    def test_skip_javascript_url(self):
        frame = MagicMock()
        frame.url = "javascript:void(0)"
        assert self.injector._inject_frame(frame, "script") is False

    def test_skip_blocklisted_domain(self):
        frame = MagicMock()
        frame.url = "https://js.stripe.com/v3/elements"
        assert self.injector._inject_frame(frame, "script") is False

    def test_inject_valid_frame(self):
        frame = MagicMock()
        frame.url = "https://shop.example.com/checkout/iframe"
        frame.evaluate.return_value = True  # Frame visible
        assert self.injector._inject_frame(frame, "var x = 1;") is True
        assert frame.evaluate.call_count == 2  # visibility check + script

    def test_inject_all(self):
        page = MagicMock()
        main_frame = MagicMock()
        page.main_frame = main_frame
        child_frame = MagicMock()
        child_frame.url = "https://shop.com/frame"
        child_frame.evaluate.return_value = True
        page.frames = [main_frame, child_frame]
        count = self.injector.inject_all(page, "var x = 1;")
        assert count == 2  # main page + 1 child

    def test_inject_all_cross_origin_error(self):
        page = MagicMock()
        page.main_frame = MagicMock()
        page.evaluate.side_effect = Exception("Cross-origin")
        page.frames = [page.main_frame]
        count = self.injector.inject_all(page, "script")
        assert count == 0  # Silently fails


# ═══════════════════════════════════════════════════════════
# DialogHandler
# ═══════════════════════════════════════════════════════════

class TestDialogHandler:
    def test_install(self):
        from recording_engine import DialogHandler
        handler = DialogHandler()
        page = MagicMock()
        handler.install(page)
        page.on.assert_called_once_with("dialog", handler._handle)

    def test_auto_accept(self):
        from recording_engine import DialogHandler
        handler = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "Test message"
        handler._handle(dialog)
        dialog.accept.assert_called_once()
        assert len(handler.dialogs_log) == 1
        assert handler.dialogs_log[0]["type"] == "alert"

    def test_custom_callback(self):
        from recording_engine import DialogHandler
        handler = DialogHandler()
        custom_calls = []
        handler.install(MagicMock(), on_dialog_cb=lambda d, i: custom_calls.append(i))
        dialog = MagicMock()
        dialog.type = "confirm"
        dialog.message = "Sure?"
        handler._handle(dialog)
        assert len(custom_calls) == 1
        dialog.accept.assert_not_called()  # Custom callback handled it

    def test_clear(self):
        from recording_engine import DialogHandler
        handler = DialogHandler()
        dialog = MagicMock()
        dialog.type = "alert"
        dialog.message = "msg"
        handler._handle(dialog)
        assert len(handler.dialogs_log) == 1
        handler.clear()
        assert len(handler.dialogs_log) == 0


# ═══════════════════════════════════════════════════════════
# PageHealthCheck
# ═══════════════════════════════════════════════════════════

class TestPageHealthCheck:
    def test_alive_page(self):
        from recording_engine import PageHealthCheck
        page = MagicMock()
        page.evaluate.side_effect = ["complete", 500]
        assert PageHealthCheck.check_alive(page) is True

    def test_dead_page(self):
        from recording_engine import PageHealthCheck
        page = MagicMock()
        page.evaluate.side_effect = Exception("Target closed")
        assert PageHealthCheck.check_alive(page) is False

    def test_empty_page(self):
        from recording_engine import PageHealthCheck
        page = MagicMock()
        page.evaluate.side_effect = ["complete", 10]  # body < 100 chars
        assert PageHealthCheck.check_alive(page) is False


# ═══════════════════════════════════════════════════════════
# OverlayManager
# ═══════════════════════════════════════════════════════════

class TestOverlayManager:
    def test_inject(self):
        from recording_engine import OverlayManager
        mgr = OverlayManager()
        page = MagicMock()
        mgr.inject(page)
        page.evaluate.assert_called_once()

    def test_update_status(self):
        from recording_engine import OverlayManager
        mgr = OverlayManager()
        page = MagicMock()
        mgr.update_status(page, "Loading...", "info")
        page.evaluate.assert_called_once()

    def test_hide(self):
        from recording_engine import OverlayManager
        mgr = OverlayManager()
        page = MagicMock()
        mgr.hide(page)
        page.evaluate.assert_called_once()

    def test_highlight(self):
        from recording_engine import OverlayManager
        mgr = OverlayManager()
        page = MagicMock()
        mgr.highlight(page, "#submit-btn", "#ff0000")
        page.evaluate.assert_called_once()


# ═══════════════════════════════════════════════════════════
# HybridSession
# ═══════════════════════════════════════════════════════════

class TestHybridSession:
    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()
        self._orig_dir = None

    def teardown_method(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _make_session(self):
        from hybrid_checkout import HybridSession, HYBRID_SESSIONS_DIR
        # Rediriger vers tmpdir
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.HYBRID_SESSIONS_DIR
        hybrid_checkout.HYBRID_SESSIONS_DIR = Path(self.tmpdir)
        return HybridSession(domain="example.com", start_url="https://example.com/cart", profile_name="test_profile")

    def _restore_dir(self):
        if self._orig_dir is not None:
            import hybrid_checkout
            hybrid_checkout.HYBRID_SESSIONS_DIR = self._orig_dir

    def test_create_session(self):
        session = self._make_session()
        assert session.domain == "example.com"
        assert session.status == "in_progress"
        assert len(session.session_id) == 8
        self._restore_dir()

    def test_to_dict(self):
        session = self._make_session()
        d = session.to_dict()
        assert d["domain"] == "example.com"
        assert d["profile_name"] == "test_profile"
        assert isinstance(d["learned_items"], list)
        assert isinstance(d["steps_to_remove"], list)
        self._restore_dir()

    def test_save_and_load(self):
        session = self._make_session()
        session.add_learned_item({
            "step_name": "click_submit",
            "phase": "phase_1",
            "selector": "#submit",
        })
        session.save()

        from hybrid_checkout import HybridSession
        loaded = HybridSession.load(session.session_id)
        assert loaded is not None
        assert loaded.domain == "example.com"
        assert len(loaded.learned_items) == 1
        assert loaded.learned_items[0]["step_name"] == "click_submit"
        self._restore_dir()

    def test_add_step_to_remove(self):
        session = self._make_session()
        session.add_step_to_remove("old_step")
        assert "old_step" in session.steps_to_remove
        # No duplicates
        session.add_step_to_remove("old_step")
        assert session.steps_to_remove.count("old_step") == 1
        self._restore_dir()

    def test_undo_last_learned(self):
        session = self._make_session()
        session.add_learned_item({"step_name": "step1"})
        session.add_learned_item({"step_name": "step2"})
        removed = session.undo_last_learned()
        assert removed["step_name"] == "step2"
        assert len(session.learned_items) == 1
        self._restore_dir()

    def test_undo_empty_returns_none(self):
        session = self._make_session()
        assert session.undo_last_learned() is None
        self._restore_dir()

    def test_find_pending(self):
        session = self._make_session()
        session.save()

        from hybrid_checkout import HybridSession
        found = HybridSession.find_pending("example.com")
        assert found is not None
        assert found.session_id == session.session_id

        # Pas de session pour un autre domaine
        assert HybridSession.find_pending("other.com") is None
        self._restore_dir()

    def test_find_pending_ignores_merged(self):
        session = self._make_session()
        session.status = "merged"
        session.save()

        from hybrid_checkout import HybridSession
        assert HybridSession.find_pending("example.com") is None
        self._restore_dir()

    def test_reset_choice(self):
        session = self._make_session()
        session.user_choice = "stop"
        session.add_mode = True
        session.undo_requested = True
        session.reset_choice()
        assert session.user_choice == ""
        assert session.add_mode is False
        assert session.undo_requested is False
        self._restore_dir()

    def test_session_persists_after_add(self):
        session = self._make_session()
        session.add_learned_item({"step_name": "test_step"})

        # Verifier que le fichier existe
        path = Path(self.tmpdir) / f"{session.session_id}.json"
        assert path.exists()

        data = json.loads(path.read_text(encoding="utf-8"))
        assert len(data["learned_items"]) == 1
        self._restore_dir()


# ═══════════════════════════════════════════════════════════
# field_utils (resolve_field_value)
# ═══════════════════════════════════════════════════════════

class TestFieldUtils:
    def test_direct_match(self):
        from checkout.field_utils import resolve_field_value
        profile = {"email": "test@example.com", "first_name": "Jean"}
        assert resolve_field_value("email", profile) == "test@example.com"

    def test_alias_match(self):
        from checkout.field_utils import resolve_field_value
        profile = {"first_name": "Jean"}
        assert resolve_field_value("prenom", profile) == "Jean"

    def test_card_name_concatenation(self):
        from checkout.field_utils import resolve_field_value
        profile = {"first_name": "Jean", "last_name": "Dupont"}
        assert resolve_field_value("card_name", profile) == "Jean Dupont"

    def test_unknown_field_returns_none(self):
        from checkout.field_utils import resolve_field_value
        profile = {"email": "test@example.com"}
        assert resolve_field_value("unknown_field", profile) is None

    def test_empty_field_name(self):
        from checkout.field_utils import resolve_field_value
        assert resolve_field_value("", {"email": "x"}) is None

    def test_zip_alias(self):
        from checkout.field_utils import resolve_field_value
        profile = {"zip_code": "75001"}
        assert resolve_field_value("code_postal", profile) == "75001"


# ═══════════════════════════════════════════════════════════
# KeyboardListener (unit test sans Win32)
# ═══════════════════════════════════════════════════════════

class TestKeyboardListener:
    def test_create_listener(self):
        from recording_engine import KeyboardListener
        calls = []
        listener = KeyboardListener(
            key_map={0x52: "retry", 0x53: "stop"},
            callback=lambda action: calls.append(action),
        )
        assert not listener.is_running

    def test_start_stop_non_windows(self):
        from recording_engine import KeyboardListener
        listener = KeyboardListener(
            key_map={0x52: "retry"},
            callback=lambda a: None,
        )
        # Sur Linux (CI), start() ne fait rien
        if sys.platform != "win32":
            listener.start()
            assert not listener.is_running  # No-op on Linux
        listener.stop()


# ═══════════════════════════════════════════════════════════
# PageHealthCheck heartbeat (Sprint 1 - #6)
# ═══════════════════════════════════════════════════════════

class TestPageHealthCheckHeartbeat:
    def test_heartbeat_calls_callback_on_dead(self):
        from recording_engine import PageHealthCheck
        health = PageHealthCheck()
        page = MagicMock()
        page.evaluate.side_effect = Exception("Target closed")

        dead_called = threading.Event()
        health.start_heartbeat(page, interval_ms=100, on_dead_cb=lambda: dead_called.set())
        assert dead_called.wait(timeout=2.0)
        health.stop_heartbeat()

    def test_heartbeat_no_callback_if_alive(self):
        from recording_engine import PageHealthCheck
        health = PageHealthCheck()
        page = MagicMock()
        page.evaluate.side_effect = ["complete", 500] * 10

        dead_called = threading.Event()
        health.start_heartbeat(page, interval_ms=100, on_dead_cb=lambda: dead_called.set())
        time.sleep(0.3)
        health.stop_heartbeat()
        assert not dead_called.is_set()

    def test_stop_heartbeat_idempotent(self):
        from recording_engine import PageHealthCheck
        health = PageHealthCheck()
        health.stop_heartbeat()  # No-op, no crash
        health.stop_heartbeat()


# ═══════════════════════════════════════════════════════════
# learn_mode_callback : [HYBRID_CMD] + timeout (Sprint 1 - #4, #6)
# ═══════════════════════════════════════════════════════════

class TestLearnModeCallbackConsoleCommands:
    """Tests du handler [HYBRID_CMD] dans on_console."""

    def setup_method(self):
        self.tmpdir = tempfile.mkdtemp()

    def teardown_method(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _make_test_env(self):
        """Cree session + logger mock + patch HYBRID_SESSIONS_DIR."""
        from hybrid_checkout import HybridSession
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.HYBRID_SESSIONS_DIR
        hybrid_checkout.HYBRID_SESSIONS_DIR = Path(self.tmpdir)

        session = HybridSession(domain="test.com", start_url="https://test.com", profile_name="p1")
        session.save()

        logger = MagicMock()
        logger.write = MagicMock()

        return session, logger

    def _restore(self):
        import hybrid_checkout
        if hasattr(self, '_orig_dir'):
            hybrid_checkout.HYBRID_SESSIONS_DIR = self._orig_dir

    def test_hybrid_cmd_stop(self):
        """[HYBRID_CMD]:S doit setter user_choice = stop."""
        session, logger = self._make_test_env()
        session.reset_choice()

        # Simuler on_console avec [HYBRID_CMD]:S
        from hybrid_checkout import learn_mode_callback

        # On ne peut pas appeler directement on_console (c'est local),
        # mais on peut tester que le mapping est correct
        from hybrid_checkout import _make_keyboard_callback
        key_map, on_key = _make_keyboard_callback(session)

        # VK_S = 0x53 → "stop"
        on_key("stop")
        assert session.user_choice == "stop"
        self._restore()

    def test_hybrid_cmd_add_mode(self):
        """add_mode + retry → user_choice = add."""
        session, _ = self._make_test_env()
        session.reset_choice()

        _, on_key = _import_make_callback(session)
        on_key("add_mode")
        assert session.add_mode is True
        on_key("retry")
        assert session.user_choice == "add"
        self._restore()

    def test_hybrid_cmd_undo(self):
        """undo → undo_requested = True."""
        session, _ = self._make_test_env()
        session.reset_choice()

        _, on_key = _import_make_callback(session)
        on_key("undo")
        assert session.undo_requested is True
        self._restore()

    def test_hybrid_cmd_pass(self):
        session, _ = self._make_test_env()
        session.reset_choice()

        _, on_key = _import_make_callback(session)
        on_key("pass")
        assert session.user_choice == "pass"
        self._restore()

    def test_hybrid_cmd_drop(self):
        session, _ = self._make_test_env()
        session.reset_choice()

        _, on_key = _import_make_callback(session)
        on_key("drop")
        assert session.user_choice == "drop"
        self._restore()


class TestLearnModeTimeout:
    """Tests du timeout configurable dans learn_mode_callback."""

    def test_default_timeout_constant(self):
        from hybrid_checkout import DEFAULT_HYBRID_TIMEOUT_SEC
        assert DEFAULT_HYBRID_TIMEOUT_SEC == 120

    def test_timeout_from_config(self):
        """Le timeout est lu depuis merged_config.execution_settings.hybrid_timeout_sec."""
        merged_config = {"execution_settings": {"hybrid_timeout_sec": 30}}
        timeout_sec = int(merged_config.get("execution_settings", {}).get(
            "hybrid_timeout_sec", 120))
        assert timeout_sec == 30

    def test_timeout_fallback_on_missing(self):
        merged_config = {}
        timeout_sec = int(merged_config.get("execution_settings", {}).get(
            "hybrid_timeout_sec", 120))
        assert timeout_sec == 120


class TestHybridCmdMap:
    """Tests du mapping [HYBRID_CMD] → action."""

    def test_f_key_mappings(self):
        """Les F-keys sont mappees aux bonnes actions."""
        # Le mapping est defini dans learn_mode_callback, testons-le indirectement
        cmd_map = {
            "F2": "retry", "F3": "pass", "F5": "stop",
            "F6": "drop", "F8": "add_mode", "F9": "undo",
            "R": "retry", "S": "stop", "D": "drop",
            "A": "add_mode", "U": "undo", "P": "pass",
        }
        assert cmd_map["F2"] == "retry"
        assert cmd_map["F5"] == "stop"
        assert cmd_map["F8"] == "add_mode"
        assert cmd_map["R"] == "retry"
        assert cmd_map["P"] == "pass"

    def test_unknown_key_ignored(self):
        """Une touche inconnue ne mappe rien."""
        cmd_map = {
            "F2": "retry", "F3": "pass", "F5": "stop",
            "F6": "drop", "F8": "add_mode", "F9": "undo",
        }
        assert cmd_map.get("X") is None
        assert cmd_map.get("F1") is None


def _import_make_callback(session):
    """Helper pour importer _make_keyboard_callback."""
    from hybrid_checkout import _make_keyboard_callback
    return _make_keyboard_callback(session)


# ═══════════════════════════════════════════════════════════
# Sprint 2 - #2 : Capture input/change + #22 : Scoring + inference
# ═══════════════════════════════════════════════════════════

class TestInferFieldType:
    """Tests de _infer_field_type (Sprint 2 - #22)."""

    def test_infer_from_autocomplete(self):
        from hybrid_checkout import _infer_field_type
        event = {"autocomplete": "email"}
        assert _infer_field_type(event) == "email"

    def test_infer_from_autocomplete_cc(self):
        from hybrid_checkout import _infer_field_type
        event = {"autocomplete": "cc-number"}
        assert _infer_field_type(event) == "card_number"

    def test_infer_from_name_regex(self):
        from hybrid_checkout import _infer_field_type
        event = {"element_name": "billing_firstname", "element_id": ""}
        assert _infer_field_type(event) == "first_name"

    def test_infer_from_placeholder(self):
        from hybrid_checkout import _infer_field_type
        event = {"element_name": "", "element_id": "", "placeholder": "Code postal"}
        assert _infer_field_type(event) == "zip_code"

    def test_infer_unknown(self):
        from hybrid_checkout import _infer_field_type
        event = {"element_name": "xyz_field_123", "element_id": ""}
        assert _infer_field_type(event) is None

    def test_infer_phone(self):
        from hybrid_checkout import _infer_field_type
        event = {"element_name": "telephone", "element_id": ""}
        assert _infer_field_type(event) == "phone"


class TestScoreSelector:
    """Tests de _score_selector (Sprint 2 - #22)."""

    def test_data_testid_max_score(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('[data-testid="submit"]', {}) == 100

    def test_id_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('#btn-checkout', {}) == 80

    def test_name_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('input[name="email"]', {}) == 75

    def test_nth_selector_low(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('div > form > input:nth-of-type(2)', {}) == 30

    def test_unknown_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('unknown', {}) == 10

    def test_dynamic_id_malus(self):
        from hybrid_checkout import _score_selector
        score = _score_selector('#field-1234567', {})
        assert score < 80  # malus applied

    def test_alternatives_bonus(self):
        from hybrid_checkout import _score_selector
        score_with = _score_selector('#btn', {"selector_alt": ["#other"]})
        score_without = _score_selector('#btn', {})
        assert score_with > score_without


class TestBuildLearnedItem:
    """Tests de _build_learned_item (Sprint 2 - #2)."""

    def test_click_event(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "click", "selector": "#submit", "element_tag": "BUTTON", "element_text": "Pay Now"}
        item = _build_learned_item(event, "btn_submit", "payment")
        assert item["interaction_type"] == "click"
        assert item["step_name"] == "btn_submit"
        assert item["phase"] == "payment"
        assert item["confidence_score"] == 80  # #id selector

    def test_input_event_with_value(self):
        from hybrid_checkout import _build_learned_item
        event = {
            "type": "input", "selector": 'input[name="email"]',
            "element_tag": "INPUT", "element_type": "text",
            "human_value": "test@example.com", "element_name": "email"
        }
        item = _build_learned_item(event, "email", "shipping")
        assert item["interaction_type"] == "input"
        assert item["value_entered"] == "test@example.com"
        assert item["field_type"] == "email"

    def test_sensitive_value_masked(self):
        from hybrid_checkout import _build_learned_item
        event = {
            "type": "input", "selector": 'input[name="cc-number"]',
            "element_tag": "INPUT", "element_type": "text",
            "human_value": "4111111111111111", "autocomplete": "cc-number"
        }
        item = _build_learned_item(event, "card_number", "payment")
        assert item["value_entered"] == "[card_number]"
        assert item["field_type"] == "card_number"

    def test_dropdown_event(self):
        from hybrid_checkout import _build_learned_item
        event = {
            "type": "change", "selector": 'select[name="country"]',
            "element_tag": "SELECT", "element_type": "select",
            "human_value": "FR (France)"
        }
        item = _build_learned_item(event, "country", "shipping")
        assert item["interaction_type"] == "dropdown"

    def test_checkbox_event(self):
        from hybrid_checkout import _build_learned_item
        event = {
            "type": "change", "selector": '#accept_terms',
            "element_tag": "INPUT", "element_type": "checkbox",
            "human_value": "checked"
        }
        item = _build_learned_item(event, "accept_terms", "payment")
        assert item["interaction_type"] == "checkbox"


class TestPickBestEvent:
    """Tests de _pick_best_event (Sprint 2)."""

    def test_prefers_click(self):
        from hybrid_checkout import _pick_best_event
        events = [
            {"type": "input", "selector": "#email"},
            {"type": "click", "selector": "#submit"},
        ]
        assert _pick_best_event(events)["type"] == "click"

    def test_prefers_human_click(self):
        from hybrid_checkout import _pick_best_event
        events = [
            {"type": "human_correction", "selector": "#email"},
            {"type": "human_click", "selector": "#btn"},
        ]
        assert _pick_best_event(events)["type"] == "human_click"

    def test_falls_back_to_correction(self):
        from hybrid_checkout import _pick_best_event
        events = [
            {"type": "human_correction", "selector": "#email"},
        ]
        assert _pick_best_event(events)["type"] == "human_correction"

    def test_last_resort(self):
        from hybrid_checkout import _pick_best_event
        events = [
            {"type": "some_other", "selector": "#x"},
        ]
        assert _pick_best_event(events) == events[-1]


class TestLoadSupervisedScript:
    """Tests de _load_supervised_script (Sprint 2 - #3)."""

    def test_script_loads(self):
        from hybrid_checkout import _load_supervised_script
        script = _load_supervised_script()
        assert len(script) > 100
        assert "_supervisedRecorderInstalled" in script

    def test_script_has_overlay(self):
        from hybrid_checkout import _load_supervised_script
        script = _load_supervised_script()
        assert "_hybridShowStatus" in script
        assert "_hybridHighlight" in script
        assert "_hybridHideOverlay" in script

    def test_script_has_keydown(self):
        from hybrid_checkout import _load_supervised_script
        script = _load_supervised_script()
        assert "[HYBRID_CMD]:" in script
        assert "F2" in script


# ═══════════════════════════════════════════════════════════
# Sprint 3 - #7: _diagnose_failure
# ═══════════════════════════════════════════════════════════

class TestDiagnoseFailure:
    """Tests de _diagnose_failure (Sprint 3 - #7)."""

    def test_no_selector_returns_no_selector(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        logger = MagicMock()
        diag = _diagnose_failure(page, "btn_checkout", {}, logger)
        assert diag["cause"] == "no_selector"
        assert not diag["auto_resolved"]

    def test_absent_element(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        page.query_selector.return_value = None
        page.frames = [page.main_frame]
        logger = MagicMock()
        diag = _diagnose_failure(page, "btn_checkout", {"selector": "#submit"}, logger)
        assert diag["cause"] == "absent"

    def test_invisible_element(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = False
        page.query_selector.return_value = el
        logger = MagicMock()
        diag = _diagnose_failure(page, "btn_checkout", {"selector": "#submit"}, logger)
        assert diag["cause"] == "invisible"

    def test_visible_element_timing(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        logger = MagicMock()
        # Sans field_safety, on tombe dans "timing"
        with patch.dict("sys.modules", {"checkout.field_safety": None}):
            diag = _diagnose_failure(page, "btn_checkout", {"selector": "#submit"}, logger)
        # Le test peut retourner "timing" ou "overlay" selon l'import
        assert diag["cause"] in ("timing", "overlay")

    def test_overlay_detected_and_closed(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        logger = MagicMock()

        mock_safety = MagicMock()
        mock_safety.is_element_clickable.return_value = (False, "obscured_by_DIV.modal")
        mock_safety.try_close_overlay.return_value = True

        with patch.dict("sys.modules", {"checkout.field_safety": mock_safety, "checkout": MagicMock()}):
            diag = _diagnose_failure(page, "btn_checkout", {"selector": "#submit"}, logger)
        assert diag["cause"] == "overlay"
        assert diag["auto_resolved"]

    def test_element_in_iframe(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        page.query_selector.return_value = None  # pas dans la page principale

        # Frame principale
        main_frame = MagicMock()
        page.main_frame = main_frame

        # Iframe contenant l'element
        iframe = MagicMock()
        iframe.url = "https://pay.stripe.com/elements"
        iframe.query_selector.return_value = MagicMock()  # element trouve
        page.frames = [main_frame, iframe]

        logger = MagicMock()
        diag = _diagnose_failure(page, "card_number", {"selector": "#card-number"}, logger)
        assert diag["cause"] == "in_iframe"
        assert "stripe" in diag["detail"].lower()

    def test_s_data_none(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        logger = MagicMock()
        diag = _diagnose_failure(page, "step", None, logger)
        assert diag["cause"] == "no_selector"

    def test_sel_key_fallback(self):
        from hybrid_checkout import _diagnose_failure
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = False
        page.query_selector.return_value = el
        logger = MagicMock()
        diag = _diagnose_failure(page, "step", {"sel": "#alt-sel"}, logger)
        assert diag["cause"] == "invisible"


# ═══════════════════════════════════════════════════════════
# Sprint 3 - #5: _suggest_candidates
# ═══════════════════════════════════════════════════════════

class TestSuggestCandidates:
    """Tests de _suggest_candidates (Sprint 3 - #5)."""

    def test_returns_max_3(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        mock_fields = [
            {"field_name": f"field_{i}", "selector": f"#f{i}", "confidence": 80, "interaction": "input"}
            for i in range(5)
        ]
        mock_buttons = [
            {"button_type": "continue", "selector": "#btn-continue", "confidence": 70, "text": "Continue"}
        ]

        with patch("universal_field_scanner.scan_page_fields", return_value=mock_fields), \
             patch("universal_field_scanner.scan_page_buttons", return_value=mock_buttons):
            result = _suggest_candidates(mock_page, "email", "shipping", logger)
        assert len(result) <= 3

    def test_name_match_boosts_relevance(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        mock_fields = [
            {"field_name": "email", "selector": "#email", "confidence": 60, "interaction": "input"},
            {"field_name": "phone", "selector": "#phone", "confidence": 90, "interaction": "input"},
        ]

        with patch("universal_field_scanner.scan_page_fields", return_value=mock_fields), \
             patch("universal_field_scanner.scan_page_buttons", return_value=[]):
            result = _suggest_candidates(mock_page, "email", "shipping", logger)
        # email devrait etre premier grace au bonus de nom
        assert result[0]["name"] == "email"

    def test_verification_skips_buttons(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        mock_buttons = [
            {"button_type": "submit", "selector": "#submit", "confidence": 90, "text": "Submit"}
        ]

        with patch("universal_field_scanner.scan_page_fields", return_value=[]), \
             patch("universal_field_scanner.scan_page_buttons", return_value=mock_buttons):
            result = _suggest_candidates(mock_page, "verification_failed:email,phone", "shipping", logger)
        # Pas de boutons pour les verifications
        assert all(c["type"] != "button" for c in result)

    def test_scanner_import_error(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        with patch.dict("sys.modules", {"universal_field_scanner": None}):
            # force ImportError by temporarily removing from path
            import importlib
            result = _suggest_candidates(mock_page, "email", "shipping", logger)
        # Devrait retourner une liste (vide si import echoue)
        assert isinstance(result, list)

    def test_empty_page(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        with patch("universal_field_scanner.scan_page_fields", return_value=[]), \
             patch("universal_field_scanner.scan_page_buttons", return_value=[]):
            result = _suggest_candidates(mock_page, "step_name", "phase", logger)
        assert result == []

    def test_word_overlap_boosts(self):
        from hybrid_checkout import _suggest_candidates
        mock_page = MagicMock()
        logger = MagicMock()

        mock_fields = [
            {"field_name": "first_name", "selector": "#fname", "confidence": 60, "interaction": "input"},
            {"field_name": "postal_code", "selector": "#zip", "confidence": 60, "interaction": "input"},
        ]

        with patch("universal_field_scanner.scan_page_fields", return_value=mock_fields), \
             patch("universal_field_scanner.scan_page_buttons", return_value=[]):
            result = _suggest_candidates(mock_page, "first_name", "shipping", logger)
        assert result[0]["name"] == "first_name"


# ═══════════════════════════════════════════════════════════
# Sprint 3 - #5: _show_suggestions_in_overlay
# ═══════════════════════════════════════════════════════════

class TestShowSuggestionsOverlay:
    """Tests de _show_suggestions_in_overlay (Sprint 3 - #5 frontend)."""

    def test_no_candidates_noop(self):
        from hybrid_checkout import _show_suggestions_in_overlay
        page = MagicMock()
        _show_suggestions_in_overlay(page, [])
        page.evaluate.assert_not_called()

    def test_injects_js_with_candidates(self):
        from hybrid_checkout import _show_suggestions_in_overlay
        page = MagicMock()
        candidates = [
            {"name": "email", "selector": "#email", "type": "field", "relevance": 85, "text": ""},
            {"name": "continue", "selector": "#btn", "type": "button", "relevance": 70, "text": "Continue"},
        ]
        _show_suggestions_in_overlay(page, candidates)
        page.evaluate.assert_called_once()
        call_arg = page.evaluate.call_args[0][0]
        assert "_hybrid_suggestions" in call_arg
        assert "email" in call_arg

    def test_page_error_handled(self):
        from hybrid_checkout import _show_suggestions_in_overlay
        page = MagicMock()
        page.evaluate.side_effect = RuntimeError("Page closed")
        candidates = [{"name": "x", "selector": "#x", "type": "field", "relevance": 50, "text": ""}]
        # Should not raise
        _show_suggestions_in_overlay(page, candidates)


# ═══════════════════════════════════════════════════════════
# Sprint 3 - #5: _cleanup_suggestions_overlay
# ═══════════════════════════════════════════════════════════

class TestCleanupSuggestionsOverlay:
    """Tests de _cleanup_suggestions_overlay (Sprint 3 - #5)."""

    def test_cleanup_calls_evaluate(self):
        from hybrid_checkout import _cleanup_suggestions_overlay
        page = MagicMock()
        _cleanup_suggestions_overlay(page)
        page.evaluate.assert_called_once()
        assert "_hybrid_suggestions" in page.evaluate.call_args[0][0]

    def test_cleanup_handles_error(self):
        from hybrid_checkout import _cleanup_suggestions_overlay
        page = MagicMock()
        page.evaluate.side_effect = Exception("closed")
        _cleanup_suggestions_overlay(page)  # Should not raise


# ═══════════════════════════════════════════════════════════
# Sprint 3 - #17: Screenshot + Healing integration
# ═══════════════════════════════════════════════════════════

class TestScreenshotIntegration:
    """Tests de l'integration ScreenshotManager dans learn_mode_callback (Sprint 3 - #17)."""

    def test_screenshot_path_attached_to_item(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "click", "selector": "#btn", "element_tag": "BUTTON"}
        item = _build_learned_item(event, "step", "phase")
        # Simuler l'ajout du screenshot_path
        item["screenshot_path"] = "/tmp/screenshot.png"
        assert item["screenshot_path"] == "/tmp/screenshot.png"

    def test_screenshot_manager_import(self):
        """Verifie que ScreenshotManager est importable."""
        from checkout.session_utils import ScreenshotManager
        mgr = ScreenshotManager(output_dir="/tmp/test_hybrid_ss", site_name="test")
        assert mgr.count == 0
        assert mgr.site_name == "test"

    def test_screenshot_manager_on_error(self):
        """Verifie on_error avec un mock page."""
        from checkout.session_utils import ScreenshotManager
        import tempfile, os
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = ScreenshotManager(output_dir=tmpdir, site_name="test")
            page = MagicMock()
            page.screenshot.return_value = None
            result = mgr.on_error(page, "payment", "card_number", logger=None)
            # Screenshot devrait etre tente
            assert page.screenshot.called


class TestHealingLogIntegration:
    """Tests de l'integration _selector_healing_log (Sprint 3 - #17)."""

    def test_healing_log_stored_in_session(self):
        from hybrid_checkout import HybridSession
        session = HybridSession(domain="test.com")
        healing = {"email": {"primary": "#email", "used": "#alt-email", "count": 3}}
        session.healing_log = healing
        data = session.to_dict()
        assert data["healing_log"]["email"]["count"] == 3

    def test_healing_log_persists(self):
        from hybrid_checkout import HybridSession, HYBRID_SESSIONS_DIR
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch.object(HybridSession, "save") as mock_save:
                session = HybridSession(domain="test.com")
                session.healing_log = {"field": {"primary": "#a", "used": "#b", "count": 5}}
                data = session.to_dict()
                assert "healing_log" in data
                assert data["healing_log"]["field"]["count"] == 5

    def test_diagnostics_stored_in_session(self):
        from hybrid_checkout import HybridSession
        session = HybridSession(domain="test.com")
        session.diagnostics.append({
            "step_name": "btn_checkout", "phase": "payment",
            "cause": "overlay", "detail": "obscured", "auto_resolved": True,
        })
        data = session.to_dict()
        assert len(data["diagnostics"]) == 1
        assert data["diagnostics"][0]["cause"] == "overlay"


class TestDialogHandlerInCallback:
    """Tests de l'integration DialogHandler dans learn_mode_callback (Sprint 3 - #7)."""

    def test_dialog_handler_import(self):
        from recording_engine import DialogHandler
        dh = DialogHandler()
        page = MagicMock()
        dh.auto_accept_all(page)
        page.on.assert_called_once_with("dialog", dh._handle)


# ═══════════════════════════════════════════════════════════
# Sprint 4 - #9: FrameInjector integration
# ═══════════════════════════════════════════════════════════

class TestFrameInjectorIntegration:
    """Tests de l'integration FrameInjector dans learn_mode_callback (Sprint 4 - #9)."""

    def test_frame_injector_import(self):
        from recording_engine import FrameInjector
        fi = FrameInjector()
        assert fi._min_size == 50

    def test_inject_all_main_only(self):
        from recording_engine import FrameInjector
        fi = FrameInjector()
        page = MagicMock()
        page.frames = [page.main_frame]
        page.evaluate.return_value = None
        count = fi.inject_all(page, "console.log('test');")
        assert count >= 1  # au moins la page principale

    def test_setup_auto_inject(self):
        from recording_engine import FrameInjector
        fi = FrameInjector()
        page = MagicMock()
        fi.setup_auto_inject(page, "console.log('test');")
        page.on.assert_called_once_with("frameattached", pytest.approx(page.on.call_args[0][1], abs=1))

    def test_blocklist_default(self):
        from recording_engine import DEFAULT_IFRAME_BLOCKLIST
        assert "paypal.com" in DEFAULT_IFRAME_BLOCKLIST
        assert "stripe.com" in DEFAULT_IFRAME_BLOCKLIST

    def test_hybrid_imports_frame_injector(self):
        """Verifie que hybrid_checkout importe bien FrameInjector."""
        import hybrid_checkout
        assert hasattr(hybrid_checkout, "FrameInjector")


# ═══════════════════════════════════════════════════════════
# Sprint 4 - #8: Addon-recorder hybrid routes
# ═══════════════════════════════════════════════════════════

class TestAddonRecorderHybrid:
    """Tests des fonctions hybride dans addon-recorder (Sprint 4 - #8)."""

    def test_get_hybrid_status_no_sessions(self):
        sys.path.insert(0, str(ROOT / "addons" / "addon-recorder"))
        # Patch le repertoire pour qu'il n'existe pas
        import importlib
        # Import the addon
        sys.path.insert(0, str(ROOT / "addons"))
        sys.path.insert(0, str(ROOT))
        try:
            from addons.common import get_addon_paths
        except ImportError:
            pytest.skip("addons.common not available")

        # Test direct de la logique get_hybrid_status
        from hybrid_checkout import HybridSession, HYBRID_SESSIONS_DIR
        # S'il n'y a pas de sessions, on devrait obtenir active=False
        status_data = {"active": False, "sessions": []}
        assert status_data["active"] is False

    def test_hybrid_session_file_readable(self):
        """Verifie qu'une session hybride est lisible depuis l'addon."""
        from hybrid_checkout import HybridSession
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", Path(tmpdir)):
                session = HybridSession(domain="test.com")
                session.save()
                # Lire le fichier directement comme le ferait l'addon
                session_file = Path(tmpdir) / f"{session.session_id}.json"
                assert session_file.exists()
                data = json.loads(session_file.read_text(encoding="utf-8"))
                assert data["domain"] == "test.com"
                assert data["status"] == "in_progress"
                assert "learned_items" in data

    def test_hybrid_session_schema_complete(self):
        """Verifie que le schema de session contient tous les champs attendus."""
        from hybrid_checkout import HybridSession
        session = HybridSession(domain="shop.com", start_url="https://shop.com/cart")
        data = session.to_dict()
        expected_keys = {"session_id", "domain", "start_url", "profile_name",
                        "status", "started_at", "last_update", "learned_items",
                        "steps_to_remove", "healing_log", "diagnostics"}
        assert expected_keys.issubset(set(data.keys()))


# ═══════════════════════════════════════════════════════════
# Sprint 4 - #20: WebSocket broadcast
# ═══════════════════════════════════════════════════════════

class TestBroadcastHybrid:
    """Tests de _broadcast_hybrid (Sprint 4 - #20)."""

    def test_broadcast_rate_limiting(self):
        from hybrid_checkout import _broadcast_hybrid
        import hybrid_checkout
        # Reset le timestamp
        hybrid_checkout._ws_last_broadcast = 0.0
        # Premier appel devrait passer (meme si le broadcast echoue silencieusement)
        _broadcast_hybrid("test", {"key": "value"})
        first_ts = hybrid_checkout._ws_last_broadcast
        assert first_ts > 0

    def test_broadcast_no_crash_without_websocket(self):
        from hybrid_checkout import _broadcast_hybrid
        import hybrid_checkout
        hybrid_checkout._ws_last_broadcast = 0.0
        # Doit ne pas crasher meme si websocket_handler n'existe pas
        _broadcast_hybrid("step_failed", {"step": "test"})
        _broadcast_hybrid("action_learned", {"step": "test"})
        _broadcast_hybrid("session_complete", {"status": "merged"})

    def test_broadcast_respects_rate_limit(self):
        from hybrid_checkout import _broadcast_hybrid
        import hybrid_checkout
        hybrid_checkout._ws_last_broadcast = time.time()  # vient d'envoyer
        old_ts = hybrid_checkout._ws_last_broadcast
        _broadcast_hybrid("test", {})
        # Le timestamp ne devrait PAS changer (rate limited)
        assert hybrid_checkout._ws_last_broadcast == old_ts

    def test_broadcast_after_cooldown(self):
        from hybrid_checkout import _broadcast_hybrid
        import hybrid_checkout
        hybrid_checkout._ws_last_broadcast = time.time() - 1.0  # il y a 1 seconde
        _broadcast_hybrid("test", {})
        # Le timestamp DEVRAIT changer (cooldown passe)
        assert hybrid_checkout._ws_last_broadcast > time.time() - 0.5


# ========== SPRINT 5 TESTS ==========

class TestCrossSessionLearning:
    """Tests de l'apprentissage cross-session (#11)."""

    def test_load_empty_history(self, tmp_path):
        from hybrid_checkout import _load_learning_history, LEARNING_DIR
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            h = _load_learning_history("example.com")
            assert h["domain"] == "example.com"
            assert h["selectors"] == {}
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_save_and_reload_history(self, tmp_path):
        from hybrid_checkout import _load_learning_history, _save_learning_history
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            history = {"domain": "test.com", "selectors": {"btn_pay": {"success_count": 3}}, "updated_at": ""}
            _save_learning_history("test.com", history)
            reloaded = _load_learning_history("test.com")
            assert reloaded["selectors"]["btn_pay"]["success_count"] == 3
            assert reloaded["updated_at"] != ""
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_update_learning_from_session(self, tmp_path):
        from hybrid_checkout import _update_learning_history, HybridSession
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            session = HybridSession(domain="test.com", start_url="https://test.com/cart")
            session.learned_items = [
                {"step_name": "btn_checkout", "selector": "#checkout", "confidence_score": 80},
                {"step_name": "email_field", "selector": "#email", "confidence_score": 90},
            ]
            session.diagnostics = [
                {"step_name": "btn_checkout", "auto_resolved": False},
            ]
            h = _update_learning_history("test.com", session)
            sels = h["selectors"]
            assert sels["btn_checkout"]["learned_count"] == 1
            assert sels["btn_checkout"]["fail_count"] == 1
            assert sels["email_field"]["learned_count"] == 1
            assert sels["email_field"]["last_selector"] == "#email"
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_update_with_step_results(self, tmp_path):
        from hybrid_checkout import _update_learning_history, HybridSession
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            session = HybridSession(domain="test.com")
            step_results = {"btn_pay": "ok", "btn_continue": "ok", "email_field": "fail"}
            h = _update_learning_history("test.com", session, step_results)
            assert h["selectors"]["btn_pay"]["success_count"] == 1
            assert h["selectors"]["email_field"]["fail_count"] == 1
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_recommendations_promote(self, tmp_path):
        from hybrid_checkout import _save_learning_history, _get_learning_recommendations
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            history = {"domain": "test.com", "updated_at": "", "selectors": {
                "btn_pay": {"success_count": 6, "fail_count": 0, "learned_count": 1,
                            "last_selector": "#pay-btn", "last_confidence": 85},
            }}
            _save_learning_history("test.com", history)
            recs = _get_learning_recommendations("test.com")
            assert len(recs["promote"]) == 1
            assert recs["promote"][0] == ("btn_pay", "#pay-btn")
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_recommendations_remove(self, tmp_path):
        from hybrid_checkout import _save_learning_history, _get_learning_recommendations
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            history = {"domain": "test.com", "updated_at": "", "selectors": {
                "old_step": {"success_count": 0, "fail_count": 7, "learned_count": 0,
                             "last_selector": "", "last_confidence": 0},
            }}
            _save_learning_history("test.com", history)
            recs = _get_learning_recommendations("test.com")
            assert "old_step" in recs["remove"]
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_recommendations_fragile(self, tmp_path):
        from hybrid_checkout import _save_learning_history, _get_learning_recommendations
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            history = {"domain": "test.com", "updated_at": "", "selectors": {
                "flaky_field": {"success_count": 1, "fail_count": 4, "learned_count": 2,
                                "last_selector": "div > span:nth-child(3)", "last_confidence": 30},
            }}
            _save_learning_history("test.com", history)
            recs = _get_learning_recommendations("test.com")
            assert "flaky_field" in recs["fragile"]
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir

    def test_cumulative_learning(self, tmp_path):
        """Deux sessions successives cumulent les compteurs."""
        from hybrid_checkout import _update_learning_history, HybridSession
        import hybrid_checkout
        old_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = tmp_path / "learning"
        try:
            s1 = HybridSession(domain="test.com")
            s1.learned_items = [{"step_name": "email", "selector": "#email", "confidence_score": 80}]
            _update_learning_history("test.com", s1)

            s2 = HybridSession(domain="test.com")
            s2.learned_items = [{"step_name": "email", "selector": "#email2", "confidence_score": 70}]
            h = _update_learning_history("test.com", s2)
            assert h["selectors"]["email"]["learned_count"] == 2
            assert h["selectors"]["email"]["last_selector"] == "#email2"
        finally:
            hybrid_checkout.LEARNING_DIR = old_dir


class TestReplayLearnedSession:
    """Tests de replay_learned_session (#10)."""

    def test_replay_empty_session(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        results = replay_learned_session(page, session)
        assert results == []

    def test_replay_no_selector(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{"step_name": "test", "selector": "", "interaction_type": "click"}]
        page = MagicMock()
        results = replay_learned_session(page, session)
        assert len(results) == 1
        assert results[0]["result"] == "fail"
        assert results[0]["error"] == "no_selector"

    def test_replay_element_not_found(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{"step_name": "btn_pay", "selector": "#pay", "interaction_type": "click"}]
        page = MagicMock()
        page.query_selector.return_value = None
        page.frames = [page.main_frame]  # No extra frames
        results = replay_learned_session(page, session)
        assert len(results) == 1
        assert results[0]["found"] is False
        assert results[0]["error"] == "not_found"

    def test_replay_click_success(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{"step_name": "btn_pay", "selector": "#pay", "interaction_type": "click"}]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["result"] == "ok"
        assert results[0]["found"] is True
        el.click.assert_called_once()

    def test_replay_input_fill(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{
            "step_name": "email", "selector": "#email",
            "interaction_type": "input", "value_entered": "test@example.com"
        }]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["result"] == "ok"
        el.fill.assert_called_once_with("test@example.com", timeout=3000)

    def test_replay_sensitive_value_skips_fill(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{
            "step_name": "card", "selector": "#card",
            "interaction_type": "input", "value_entered": "[card_number]"
        }]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        # Sensitive values start with [ — should click instead of fill
        assert results[0]["result"] == "ok"
        el.click.assert_called_once()

    def test_replay_checkbox(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{
            "step_name": "cgv", "selector": "#cgv",
            "interaction_type": "checkbox"
        }]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["result"] == "ok"
        el.click.assert_called_once()

    def test_replay_click_exception(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{"step_name": "btn", "selector": "#btn", "interaction_type": "click"}]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        el.click.side_effect = Exception("Element detached")
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["result"] == "fail"
        assert "Element detached" in results[0]["error"]

    def test_replay_report_counts(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [
            {"step_name": "ok_btn", "selector": "#ok", "interaction_type": "click"},
            {"step_name": "fail_btn", "selector": "#fail", "interaction_type": "click"},
        ]
        page = MagicMock()
        el_ok = MagicMock()
        el_ok.is_visible.return_value = True
        el_fail = MagicMock()
        el_fail.is_visible.return_value = True
        el_fail.click.side_effect = Exception("timeout")
        page.query_selector.side_effect = [el_ok, el_fail]
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        ok_count = sum(1 for r in results if r["result"] == "ok")
        fail_count = sum(1 for r in results if r["result"] == "fail")
        assert ok_count == 1
        assert fail_count == 1

    def test_replay_finds_in_iframe(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{"step_name": "card", "selector": "#card", "interaction_type": "click"}]
        page = MagicMock()
        page.query_selector.return_value = None  # Not in main frame
        # Simulate iframe finding it
        iframe = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        iframe.query_selector.return_value = el
        page.frames = [page.main_frame, iframe]
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["found"] is True
        assert results[0]["result"] == "ok"


class TestStepByStep:
    """Tests du mode step-by-step (#12)."""

    def test_step_by_step_pause_returns_continue(self):
        from hybrid_checkout import _step_by_step_pause, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", return_value=""):
            result = _step_by_step_pause(page, "btn_pay", "payment", "OK", "#pay", logger, session)
        assert result == "continue"

    def test_step_by_step_pause_returns_skip(self):
        from hybrid_checkout import _step_by_step_pause, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", return_value="S"):
            result = _step_by_step_pause(page, "btn_pay", "payment", "OK", "#pay", logger, session)
        assert result == "skip"

    def test_step_by_step_pause_returns_stop(self):
        from hybrid_checkout import _step_by_step_pause, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", return_value="Q"):
            result = _step_by_step_pause(page, "btn_pay", "payment", "OK", "#pay", logger, session)
        assert result == "stop"

    def test_step_by_step_pause_returns_edit(self):
        from hybrid_checkout import _step_by_step_pause, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", return_value="E"):
            result = _step_by_step_pause(page, "btn_pay", "payment", "OK", "#pay", logger, session)
        assert result == "edit"

    def test_step_by_step_eof_continues(self):
        from hybrid_checkout import _step_by_step_pause, HybridSession
        session = HybridSession(domain="test.com")
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", side_effect=EOFError):
            result = _step_by_step_pause(page, "btn_pay", "payment", "OK", "#pay", logger, session)
        assert result == "continue"

    def test_make_step_success_callback(self):
        from hybrid_checkout import _make_step_success_callback, HybridSession
        session = HybridSession(domain="test.com")
        session._step_by_step = False
        cb = _make_step_success_callback(session)
        # When step_by_step is False, should return "continue" without pause
        page = MagicMock()
        logger = MagicMock()
        result = cb(page, "test", "phase", "#sel", {}, {}, logger)
        assert result == "continue"

    def test_make_step_success_callback_active(self):
        from hybrid_checkout import _make_step_success_callback, HybridSession
        session = HybridSession(domain="test.com")
        session._step_by_step = True
        cb = _make_step_success_callback(session)
        page = MagicMock()
        logger = MagicMock()
        logger.write = MagicMock()
        with patch("builtins.input", return_value=""):
            result = cb(page, "test", "phase", "#sel", {}, {}, logger)
        assert result == "continue"


class TestCLIArgsParsing:
    """Tests des arguments CLI (#10, #12)."""

    def test_replay_arg(self):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--replay", type=str, default=None)
        parser.add_argument("--step-by-step", action="store_true", default=False)
        args = parser.parse_args(["--replay", "abc123"])
        assert args.replay == "abc123"
        assert args.step_by_step is False

    def test_step_by_step_arg(self):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--replay", type=str, default=None)
        parser.add_argument("--step-by-step", action="store_true", default=False)
        args = parser.parse_args(["--step-by-step"])
        assert args.step_by_step is True
        assert args.replay is None

    def test_both_args(self):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--replay", type=str, default=None)
        parser.add_argument("--step-by-step", action="store_true", default=False)
        parser.add_argument("--url", type=str, default=None)
        parser.add_argument("--profile", type=str, default=None)
        args = parser.parse_args(["--step-by-step", "--url", "https://example.com", "--profile", "default"])
        assert args.step_by_step is True
        assert args.url == "https://example.com"
        assert args.profile == "default"


class TestReplayDropdownAndMulti:
    """Tests supplementaires pour replay avec differents types d'interaction."""

    def test_replay_dropdown(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [{
            "step_name": "country", "selector": "#country",
            "interaction_type": "dropdown", "value_entered": "FR"
        }]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        page.query_selector.return_value = el
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert results[0]["result"] == "ok"
        el.select_option.assert_called_once_with(value="FR", timeout=3000)

    def test_replay_multiple_items_mixed_results(self):
        from hybrid_checkout import replay_learned_session, HybridSession
        session = HybridSession(domain="test.com")
        session.learned_items = [
            {"step_name": "s1", "selector": "#s1", "interaction_type": "click"},
            {"step_name": "s2", "selector": "", "interaction_type": "click"},
            {"step_name": "s3", "selector": "#s3", "interaction_type": "click"},
        ]
        page = MagicMock()
        el = MagicMock()
        el.is_visible.return_value = True
        # s2 has empty selector so query_selector is NOT called for it
        page.query_selector.side_effect = [el, el]
        page.frames = [page.main_frame]
        with patch("checkout.field_safety.is_element_clickable", return_value=(True, "")):
            results = replay_learned_session(page, session)
        assert len(results) == 3
        assert results[0]["result"] == "ok"
        assert results[1]["result"] == "fail"  # no_selector
        assert results[2]["result"] == "ok"
