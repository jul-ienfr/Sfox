#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests de non-regression pour hybrid_checkout.py (#40).

Couvre :
- HybridSession : creation, save, load, to_dict, find_pending
- merge_learned_into_config : ajout, modification
- remove_steps_from_config : suppression correcte
- _build_learned_item : enrichissement events
- _score_selector : scoring 0-100
- _infer_field_type : inference type
- _cleanup_old_sessions : nettoyage automatique (#37)
- _load_hybrid_keybindings : keybindings configurables (#36)
- _print_section, _print_phase_summary : helpers console (#33)
- Silent mode : auto-skip (#34)
- learn_mode_callback : callback avec mock page
"""

import json
import sys
import tempfile
import shutil
import time
import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


# ═══════════════════════════════════════════════════════════
# HybridSession - creation, save, load, to_dict
# ═══════════════════════════════════════════════════════════

class TestHybridSession:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        # Patcher HYBRID_SESSIONS_DIR pour utiliser le tmpdir
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.HYBRID_SESSIONS_DIR
        hybrid_checkout.HYBRID_SESSIONS_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.HYBRID_SESSIONS_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_create_session(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="example.com", start_url="https://example.com", profile_name="test")
        assert s.domain == "example.com"
        assert s.status == "in_progress"
        assert s.learned_items == []
        assert s.steps_to_remove == []
        assert len(s.session_id) == 8

    def test_to_dict(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="shop.com")
        d = s.to_dict()
        assert d["domain"] == "shop.com"
        assert d["status"] == "in_progress"
        assert "session_id" in d
        assert "learned_items" in d
        assert "started_at" in d

    def test_save_and_load(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="test.com", start_url="https://test.com", profile_name="p1")
        s.add_learned_item({"step_name": "btn_submit", "selector": "#submit", "confidence_score": 80})
        s.add_step_to_remove("old_step")

        loaded = HybridSession.load(s.session_id)
        assert loaded is not None
        assert loaded.domain == "test.com"
        assert loaded.session_id == s.session_id
        assert len(loaded.learned_items) == 1
        assert loaded.learned_items[0]["step_name"] == "btn_submit"
        assert loaded.steps_to_remove == ["old_step"]

    def test_load_nonexistent(self):
        from hybrid_checkout import HybridSession
        assert HybridSession.load("nonexistent_id") is None

    def test_find_pending(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="pending.com")
        s.save()

        found = HybridSession.find_pending("pending.com")
        assert found is not None
        assert found.session_id == s.session_id

    def test_find_pending_no_match(self):
        from hybrid_checkout import HybridSession
        assert HybridSession.find_pending("no-match.com") is None

    def test_add_learned_item_autosaves(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="save.com")
        s.save()
        s.add_learned_item({"step_name": "step1"})

        loaded = HybridSession.load(s.session_id)
        assert len(loaded.learned_items) == 1

    def test_undo_last_learned(self):
        from hybrid_checkout import HybridSession
        s = HybridSession(domain="undo.com")
        s.save()
        s.add_learned_item({"step_name": "a"})
        s.add_learned_item({"step_name": "b"})
        removed = s.undo_last_learned()
        assert removed["step_name"] == "b"
        assert len(s.learned_items) == 1

    def test_undo_empty(self):
        from hybrid_checkout import HybridSession
        s = HybridSession()
        assert s.undo_last_learned() is None

    def test_reset_choice(self):
        from hybrid_checkout import HybridSession
        s = HybridSession()
        s.user_choice = "stop"
        s.add_mode = True
        s.undo_requested = True
        s.reset_choice()
        assert s.user_choice == ""
        assert s.add_mode is False
        assert s.undo_requested is False

    def test_add_step_to_remove_dedup(self):
        from hybrid_checkout import HybridSession
        s = HybridSession()
        s.save()
        s.add_step_to_remove("step_x")
        s.add_step_to_remove("step_x")  # doublon
        assert s.steps_to_remove == ["step_x"]


# ═══════════════════════════════════════════════════════════
# _build_learned_item
# ═══════════════════════════════════════════════════════════

class TestBuildLearnedItem:
    def test_click_event(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "click", "selector": "#btn", "element_tag": "BUTTON",
                 "element_text": "Submit"}
        item = _build_learned_item(event, "submit_btn", "phase_3")
        assert item["step_name"] == "submit_btn"
        assert item["phase"] == "phase_3"
        assert item["selector"] == "#btn"
        assert item["interaction_type"] == "click"
        assert item["confidence_score"] == 80  # #id = 80

    def test_input_event(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "input", "selector": 'input[name="email"]',
                 "element_tag": "INPUT", "human_value": "test@test.com",
                 "element_name": "email", "autocomplete": "email"}
        item = _build_learned_item(event, "email", "phase_2")
        assert item["interaction_type"] == "input"
        assert item["value_entered"] == "test@test.com"
        assert item["field_type"] == "email"

    def test_sensitive_value_masked(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "input", "selector": '#card', "element_tag": "INPUT",
                 "human_value": "4111111111111111", "autocomplete": "cc-number"}
        item = _build_learned_item(event, "card_number", "phase_3")
        assert item["value_entered"] == "[card_number]"  # cc-number → card_number via AUTOCOMPLETE_MAP

    def test_dropdown_detection(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "change", "selector": "select", "element_tag": "SELECT",
                 "element_type": "select"}
        item = _build_learned_item(event, "country", "phase_2")
        assert item["interaction_type"] == "dropdown"

    def test_checkbox_detection(self):
        from hybrid_checkout import _build_learned_item
        event = {"type": "change", "selector": "#terms", "element_tag": "INPUT",
                 "element_type": "checkbox"}
        item = _build_learned_item(event, "terms", "phase_3")
        assert item["interaction_type"] == "checkbox"


# ═══════════════════════════════════════════════════════════
# _score_selector
# ═══════════════════════════════════════════════════════════

class TestScoreSelector:
    def test_data_testid(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('[data-testid="submit"]', {}) == 100

    def test_id_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('#submit', {}) == 80

    def test_name_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('input[name="email"]', {}) == 75

    def test_autocomplete_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('input[autocomplete="email"]', {}) == 70

    def test_nth_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector('div:nth-child(3) > button', {}) == 30

    def test_unknown_selector(self):
        from hybrid_checkout import _score_selector
        assert _score_selector("unknown", {}) == 10
        assert _score_selector("", {}) == 10

    def test_dynamic_digits_malus(self):
        from hybrid_checkout import _score_selector
        score = _score_selector('#field-123456', {})
        assert score == 60  # 80 - 20

    def test_alternatives_bonus(self):
        from hybrid_checkout import _score_selector
        score = _score_selector('#btn', {"selector_alt": ["#alt"]})
        assert score == 85  # 80 + 5


# ═══════════════════════════════════════════════════════════
# _cleanup_old_sessions (#37)
# ═══════════════════════════════════════════════════════════

class TestCleanupOldSessions:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.HYBRID_SESSIONS_DIR
        hybrid_checkout.HYBRID_SESSIONS_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.HYBRID_SESSIONS_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_cleanup_abandoned_old(self):
        from hybrid_checkout import _cleanup_old_sessions
        # Create an old abandoned session
        old_date = (datetime.datetime.now() - datetime.timedelta(days=10)).isoformat()
        data = {"session_id": "old1", "status": "abandoned", "last_update": old_date}
        (self.tmpdir / "old1.json").write_text(json.dumps(data), encoding="utf-8")

        cleaned = _cleanup_old_sessions(retention_days=7)
        assert cleaned == 1
        assert not (self.tmpdir / "old1.json").exists()

    def test_keep_recent_abandoned(self):
        from hybrid_checkout import _cleanup_old_sessions
        recent_date = (datetime.datetime.now() - datetime.timedelta(days=2)).isoformat()
        data = {"session_id": "recent1", "status": "abandoned", "last_update": recent_date}
        (self.tmpdir / "recent1.json").write_text(json.dumps(data), encoding="utf-8")

        cleaned = _cleanup_old_sessions(retention_days=7)
        assert cleaned == 0
        assert (self.tmpdir / "recent1.json").exists()

    def test_cleanup_stale_inprogress(self):
        from hybrid_checkout import _cleanup_old_sessions
        old_date = (datetime.datetime.now() - datetime.timedelta(hours=30)).isoformat()
        data = {"session_id": "stale1", "status": "in_progress", "last_update": old_date}
        (self.tmpdir / "stale1.json").write_text(json.dumps(data), encoding="utf-8")

        cleaned = _cleanup_old_sessions(inprogress_hours=24)
        assert cleaned == 1

    def test_keep_merged_sessions(self):
        from hybrid_checkout import _cleanup_old_sessions
        old_date = (datetime.datetime.now() - datetime.timedelta(days=30)).isoformat()
        data = {"session_id": "merged1", "status": "merged", "last_update": old_date}
        (self.tmpdir / "merged1.json").write_text(json.dumps(data), encoding="utf-8")

        cleaned = _cleanup_old_sessions(retention_days=7)
        assert cleaned == 0
        assert (self.tmpdir / "merged1.json").exists()

    def test_cleanup_empty_dir(self):
        from hybrid_checkout import _cleanup_old_sessions
        cleaned = _cleanup_old_sessions()
        assert cleaned == 0


# ═══════════════════════════════════════════════════════════
# _load_hybrid_keybindings (#36)
# ═══════════════════════════════════════════════════════════

class TestLoadKeybindings:
    def test_default_keybindings(self):
        from hybrid_checkout import _load_hybrid_keybindings, DEFAULT_KEYBINDINGS
        with patch("hybrid_checkout.DATA_DIR", Path(tempfile.mkdtemp())):
            bindings = _load_hybrid_keybindings()
        assert bindings == DEFAULT_KEYBINDINGS

    def test_custom_keybindings(self):
        tmpdir = Path(tempfile.mkdtemp())
        settings = {"hybrid": {"hybrid_keybindings": {"retry": "F1", "stop": "F4"}}}
        (tmpdir / "settings.json").write_text(json.dumps(settings), encoding="utf-8")

        with patch("hybrid_checkout.DATA_DIR", tmpdir):
            from hybrid_checkout import _load_hybrid_keybindings
            bindings = _load_hybrid_keybindings()
        assert bindings["retry"] == "F1"
        assert bindings["stop"] == "F4"
        assert bindings["pass"] == "F3"  # Not overridden
        shutil.rmtree(tmpdir, ignore_errors=True)


# ═══════════════════════════════════════════════════════════
# Console helpers (#33)
# ═══════════════════════════════════════════════════════════

class TestConsoleHelpers:
    def test_print_section(self, capsys):
        from hybrid_checkout import _print_section
        _print_section("TEST SECTION", "CYAN")
        captured = capsys.readouterr()
        assert "TEST SECTION" in captured.out
        assert "=" in captured.out

    def test_print_phase_summary(self, capsys):
        from hybrid_checkout import _print_phase_summary
        _print_phase_summary("phase_2", ok=3, fail=1, learned=2)
        captured = capsys.readouterr()
        assert "phase_2" in captured.out
        assert "3 OK" in captured.out
        assert "1 echec" in captured.out
        assert "2 appris" in captured.out

    def test_print_phase_summary_empty(self, capsys):
        from hybrid_checkout import _print_phase_summary
        _print_phase_summary("phase_1", ok=0, fail=0, learned=0)
        captured = capsys.readouterr()
        assert captured.out == ""


# ═══════════════════════════════════════════════════════════
# merge_learned_into_config
# ═══════════════════════════════════════════════════════════

class TestMergeLearnedIntoConfig:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.SITE_CONFIGS_DIR
        hybrid_checkout.SITE_CONFIGS_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.SITE_CONFIGS_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _create_config(self, domain="test.com"):
        config = {
            "domains": [domain],
            "selectors": {
                "existing_step": {"selector": "#old", "selector_alt": []}
            },
            "injection_phases": {"phase_1": ["existing_step"]},
            "phases_order": ["phase_1"],
        }
        path = self.tmpdir / f"{domain.replace('.', '_')}.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def test_merge_new_step(self):
        from hybrid_checkout import merge_learned_into_config
        self._create_config()

        with patch("auto_to_site_config.generate_selector_config",
                   return_value={"selector": "#new", "selector_alt": []}):
            with patch("auto_to_site_config.detect_interaction_type", return_value="click"):
                items = [{"step_name": "new_step", "phase": "phase_1",
                          "event": {"selector": "#new"}, "interaction_type": "input",
                          "field_type": "email"}]
                result = merge_learned_into_config("test.com", items)

        assert result is True
        config = json.loads((self.tmpdir / "test_com.json").read_text())
        assert "new_step" in config["selectors"]
        assert "new_step" in config["injection_phases"]["phase_1"]

    def test_merge_existing_adds_alt(self):
        from hybrid_checkout import merge_learned_into_config
        self._create_config()

        with patch("auto_to_site_config.generate_selector_config",
                   return_value={"selector": "#new_alt", "selector_alt": []}):
            with patch("auto_to_site_config.detect_interaction_type", return_value="click"):
                items = [{"step_name": "existing_step", "phase": "phase_1",
                          "event": {"selector": "#new_alt"}}]
                result = merge_learned_into_config("test.com", items)

        assert result is True
        config = json.loads((self.tmpdir / "test_com.json").read_text())
        assert "#new_alt" in config["selectors"]["existing_step"]["selector_alt"]

    def test_merge_no_config(self):
        from hybrid_checkout import merge_learned_into_config
        result = merge_learned_into_config("nonexistent.com", [{"step_name": "x", "event": {}}])
        assert result is False


# ═══════════════════════════════════════════════════════════
# remove_steps_from_config
# ═══════════════════════════════════════════════════════════

class TestRemoveStepsFromConfig:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.SITE_CONFIGS_DIR
        hybrid_checkout.SITE_CONFIGS_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.SITE_CONFIGS_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _create_config(self, domain="remove.com"):
        config = {
            "domains": [domain],
            "selectors": {},
            "injection_phases": {
                "phase_1": ["step_a", "step_b", "step_c"],
                "phase_2": ["step_d"],
            },
        }
        path = self.tmpdir / f"{domain.replace('.', '_')}.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def test_remove_steps(self):
        from hybrid_checkout import remove_steps_from_config
        self._create_config()
        result = remove_steps_from_config("remove.com", ["step_a", "step_c"])
        assert result is True

        config = json.loads((self.tmpdir / "remove_com.json").read_text())
        assert config["injection_phases"]["phase_1"] == ["step_b"]
        assert config["injection_phases"]["phase_2"] == ["step_d"]

    def test_remove_nonexistent_step(self):
        from hybrid_checkout import remove_steps_from_config
        self._create_config()
        result = remove_steps_from_config("remove.com", ["nonexistent"])
        assert result is False

    def test_remove_no_config(self):
        from hybrid_checkout import remove_steps_from_config
        result = remove_steps_from_config("nothing.com", ["step_a"])
        assert result is False

    def test_remove_empty_list(self):
        from hybrid_checkout import remove_steps_from_config
        self._create_config()
        result = remove_steps_from_config("remove.com", [])
        assert result is False


# ═══════════════════════════════════════════════════════════
# Silent mode (#34) - learn_mode_callback auto-skip
# ═══════════════════════════════════════════════════════════

class TestSilentMode:
    def test_silent_auto_skip(self):
        from hybrid_checkout import learn_mode_callback, HybridSession
        session = HybridSession(domain="silent.com")
        session._silent_mode = True

        mock_page = MagicMock()
        mock_logger = MagicMock()

        result = learn_mode_callback(
            mock_page, "failing_step", "phase_1", {},
            {}, {}, mock_logger, _session=session
        )
        assert result == "skip"
        # Should have logged the silent skip
        mock_logger.write.assert_called()
        # Should have added a diagnostic
        assert len(session.diagnostics) == 1
        assert session.diagnostics[0]["cause"] == "silent_skip"


# ═══════════════════════════════════════════════════════════
# Regression : execute_profile sans callback ne casse rien
# ═══════════════════════════════════════════════════════════

class TestRegression:
    def test_no_callback_compatible(self):
        """Verifie que les fonctions utilitaires fonctionnent sans session active."""
        from hybrid_checkout import _pick_best_event, _build_learned_item, _score_selector

        # _pick_best_event
        events = [{"type": "input"}, {"type": "click"}]
        best = _pick_best_event(events)
        assert best["type"] == "click"

        # _build_learned_item
        item = _build_learned_item({"type": "click", "selector": "#btn"}, "test", "p1")
        assert item["step_name"] == "test"

        # _score_selector
        score = _score_selector("#myid", {})
        assert score == 80

    def test_learn_mode_callback_no_session(self):
        """learn_mode_callback retourne 'stop' si pas de session."""
        from hybrid_checkout import learn_mode_callback
        mock_logger = MagicMock()

        with patch("hybrid_checkout._active_session", None):
            result = learn_mode_callback(
                MagicMock(), "step", "phase", {}, {}, {}, mock_logger
            )
        assert result == "stop"


# ═══════════════════════════════════════════════════════════
# Cross-session learning (#11)
# ═══════════════════════════════════════════════════════════

class TestCrossSessionLearning:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.LEARNING_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_load_save_history(self):
        from hybrid_checkout import _load_learning_history, _save_learning_history
        history = _load_learning_history("test.com")
        assert history["domain"] == "test.com"
        assert history["selectors"] == {}

        history["selectors"]["step_1"] = {"success_count": 3, "fail_count": 0}
        _save_learning_history("test.com", history)

        loaded = _load_learning_history("test.com")
        assert loaded["selectors"]["step_1"]["success_count"] == 3

    def test_recommendations(self):
        from hybrid_checkout import _save_learning_history, _get_learning_recommendations
        history = {
            "domain": "reco.com",
            "selectors": {
                "good_step": {"success_count": 10, "fail_count": 0, "learned_count": 1,
                              "last_selector": "#good", "last_confidence": 90},
                "bad_step": {"success_count": 0, "fail_count": 8, "learned_count": 0,
                             "last_selector": "#bad", "last_confidence": 20},
                "fragile_step": {"success_count": 1, "fail_count": 5, "learned_count": 2,
                                 "last_selector": "#fragile", "last_confidence": 30},
            },
        }
        _save_learning_history("reco.com", history)
        recs = _get_learning_recommendations("reco.com")

        assert ("good_step", "#good") in recs["promote"]
        assert "bad_step" in recs["remove"]
        assert "fragile_step" in recs["fragile"]


# ═══════════════════════════════════════════════════════════
# P2 - Phase detection (#23)
# ═══════════════════════════════════════════════════════════

class TestPhaseDetection:
    def test_detect_current_phase_returns_phase(self):
        from hybrid_checkout import _detect_current_phase, _STATE_TO_PHASE
        mock_page = MagicMock()
        mock_logger = MagicMock()

        # Mock query_selector to return an element for payment selectors
        def fake_query(sel):
            if "card" in sel or "payment" in sel:
                return MagicMock()
            return None
        mock_page.query_selector = fake_query

        phase = _detect_current_phase(mock_page, mock_logger)
        assert phase in _STATE_TO_PHASE.values() or phase is None

    def test_detect_current_phase_exception(self):
        from hybrid_checkout import _detect_current_phase
        mock_page = MagicMock()
        mock_page.query_selector.side_effect = Exception("page closed")
        mock_logger = MagicMock()

        # Should not raise, returns None or current state on error
        result = _detect_current_phase(mock_page, mock_logger)
        # Result can be None or a phase name depending on exception handling
        assert result is None or isinstance(result, str)

    def test_state_to_phase_mapping(self):
        from hybrid_checkout import _STATE_TO_PHASE
        assert _STATE_TO_PHASE["cart"] == "phase_1"
        assert _STATE_TO_PHASE["payment"] == "phase_5"
        assert _STATE_TO_PHASE["shipping_info"] == "phase_2"


# ═══════════════════════════════════════════════════════════
# P2 - AB test selectors (#25)
# ═══════════════════════════════════════════════════════════

class TestABTestSelectors:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.LEARNING_DIR
        hybrid_checkout.LEARNING_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.LEARNING_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_ab_test_primary_wins(self):
        from hybrid_checkout import _ab_test_selectors, _save_learning_history
        mock_page = MagicMock()
        mock_logger = MagicMock()

        # Primary exists and is visible
        mock_el = MagicMock()
        mock_el.is_visible.return_value = True
        mock_page.query_selector.return_value = mock_el

        config = {"selectors": {"step1": {"selector": "#primary"}}}
        _save_learning_history("test.com", {
            "domain": "test.com",
            "selectors": {"step1": {"last_selector": "#learned", "success_count": 0,
                                     "fail_count": 0, "learned_count": 1, "last_confidence": 70}},
        })

        results = _ab_test_selectors(mock_page, config, "test.com", mock_logger)
        assert results.get("step1") == "both_ok"

    def test_ab_test_no_history(self):
        from hybrid_checkout import _ab_test_selectors
        mock_page = MagicMock()
        mock_logger = MagicMock()

        config = {"selectors": {"step1": {"selector": "#primary"}}}
        results = _ab_test_selectors(mock_page, config, "nohistory.com", mock_logger)
        assert results == {}


# ═══════════════════════════════════════════════════════════
# P2 - Timing recommendations (#26)
# ═══════════════════════════════════════════════════════════

class TestTimingRecommendations:
    def test_timing_slow_actions(self):
        from hybrid_checkout import _track_timing_recommendations, HybridSession
        session = HybridSession(domain="timing.com")
        session.learned_items = [
            {"step_name": "step1", "reaction_time_sec": 5.0},
            {"step_name": "step2", "reaction_time_sec": 1.0},
            {"step_name": "step3", "reaction_time_sec": 8.0},
        ]
        mock_logger = MagicMock()
        _track_timing_recommendations(session, mock_logger)

        # Should log timing info
        mock_logger.write.assert_called()
        calls = [str(c) for c in mock_logger.write.call_args_list]
        assert any("TIMING" in c for c in calls)

    def test_timing_no_items(self):
        from hybrid_checkout import _track_timing_recommendations, HybridSession
        session = HybridSession()
        mock_logger = MagicMock()
        _track_timing_recommendations(session, mock_logger)
        mock_logger.write.assert_not_called()

    def test_timing_no_timing_data(self):
        from hybrid_checkout import _track_timing_recommendations, HybridSession
        session = HybridSession()
        session.learned_items = [{"step_name": "a"}]
        mock_logger = MagicMock()
        _track_timing_recommendations(session, mock_logger)
        mock_logger.write.assert_not_called()


# ═══════════════════════════════════════════════════════════
# P2 - Pattern detection (#27)
# ═══════════════════════════════════════════════════════════

class TestPatternDetection:
    def test_detect_patterns_same_phase(self):
        from hybrid_checkout import _detect_patterns, HybridSession
        session = HybridSession()
        session.learned_items = [
            {"selector": "#a", "phase": "phase_1", "step_name": "a"},
            {"selector": "#b", "phase": "phase_1", "step_name": "b"},
            {"selector": "#c", "phase": "phase_1", "step_name": "c"},
        ]
        mock_logger = MagicMock()
        chains = _detect_patterns(session, mock_logger)
        assert len(chains) == 1
        assert chains[0]["count"] == 3

    def test_detect_patterns_different_phases(self):
        from hybrid_checkout import _detect_patterns, HybridSession
        session = HybridSession()
        session.learned_items = [
            {"selector": "#a", "phase": "phase_1"},
            {"selector": "#b", "phase": "phase_2"},
        ]
        mock_logger = MagicMock()
        chains = _detect_patterns(session, mock_logger)
        assert chains == []

    def test_detect_patterns_empty(self):
        from hybrid_checkout import _detect_patterns, HybridSession
        session = HybridSession()
        mock_logger = MagicMock()
        assert _detect_patterns(session, mock_logger) == []


# ═══════════════════════════════════════════════════════════
# P2 - Navigation detection (#28)
# ═══════════════════════════════════════════════════════════

class TestNavigationDetection:
    def test_navigation_detected(self):
        from hybrid_checkout import _detect_navigation_after_action
        mock_page = MagicMock()
        mock_page.url = "https://shop.com/checkout/step2"
        mock_page.wait_for_timeout = MagicMock()
        mock_logger = MagicMock()

        result = _detect_navigation_after_action(mock_page, "https://shop.com/checkout/step1", mock_logger)
        assert result["navigated"] is True
        assert "step2" in result["new_url"]

    def test_no_navigation(self):
        from hybrid_checkout import _detect_navigation_after_action
        mock_page = MagicMock()
        mock_page.url = "https://shop.com/checkout"
        mock_page.wait_for_timeout = MagicMock()
        mock_page.evaluate = MagicMock(return_value=False)
        mock_logger = MagicMock()

        result = _detect_navigation_after_action(mock_page, "https://shop.com/checkout", mock_logger)
        assert result["navigated"] is False


# ═══════════════════════════════════════════════════════════
# P2 - Auto naming (#29)
# ═══════════════════════════════════════════════════════════

class TestAutoNaming:
    def test_auto_name_from_autocomplete(self):
        from hybrid_checkout import _auto_name_step
        name = _auto_name_step({"autocomplete": "email"})
        assert name == "email"

    def test_auto_name_from_name_attr(self):
        from hybrid_checkout import _auto_name_step
        name = _auto_name_step({"element_name": "billing_address", "element_tag": "INPUT"})
        # _infer_field_type matches "address" pattern first, so name is "address"
        assert name == "address"

    def test_auto_name_from_text_fallback(self):
        from hybrid_checkout import _auto_name_step
        name = _auto_name_step({"element_tag": "BUTTON", "element_text": "Continuer"})
        assert "continuer" in name

    def test_auto_name_empty_event(self):
        from hybrid_checkout import _auto_name_step
        name = _auto_name_step({})
        assert name == "etape_ajout"

    def test_auto_name_from_id(self):
        from hybrid_checkout import _auto_name_step
        name = _auto_name_step({"element_id": "checkout-submit", "element_tag": "BUTTON"})
        assert "checkout" in name


# ═══════════════════════════════════════════════════════════
# P2 - Missing phases suggestion (#30)
# ═══════════════════════════════════════════════════════════

class TestMissingPhases:
    def test_obsolete_phase_alert(self):
        from hybrid_checkout import _suggest_missing_phases, HybridSession
        session = HybridSession()
        session.diagnostics = [
            {"phase": "phase_old", "auto_resolved": False},
            {"phase": "phase_old", "auto_resolved": False},
            {"phase": "phase_old", "auto_resolved": False},
        ]
        config = {"injection_phases": {"phase_old": ["step1", "step2"]}}
        mock_logger = MagicMock()

        _suggest_missing_phases(session, config, mock_logger)
        calls = [str(c) for c in mock_logger.write.call_args_list]
        assert any("obsolete" in c.lower() for c in calls)

    def test_orphan_steps(self):
        from hybrid_checkout import _suggest_missing_phases, HybridSession
        session = HybridSession()
        session.learned_items = [
            {"step_name": "new_field", "phase": "phase_new"},
        ]
        session.diagnostics = []
        config = {"injection_phases": {"phase_1": ["existing_step"]}}
        mock_logger = MagicMock()

        _suggest_missing_phases(session, config, mock_logger)
        calls = [str(c) for c in mock_logger.write.call_args_list]
        assert any("PHASE" in c for c in calls)


# ═══════════════════════════════════════════════════════════
# P2 - Snapshot DOM + Reports (#31)
# ═══════════════════════════════════════════════════════════

class TestSnapshotAndReports:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dom_dir = hybrid_checkout.HYBRID_DOM_DIR
        self._orig_reports_dir = hybrid_checkout.HYBRID_REPORTS_DIR
        self._orig_sessions_dir = hybrid_checkout.HYBRID_SESSIONS_DIR
        hybrid_checkout.HYBRID_DOM_DIR = self.tmpdir / "dom"
        hybrid_checkout.HYBRID_REPORTS_DIR = self.tmpdir / "reports"
        hybrid_checkout.HYBRID_SESSIONS_DIR = self.tmpdir / "sessions"

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.HYBRID_DOM_DIR = self._orig_dom_dir
        hybrid_checkout.HYBRID_REPORTS_DIR = self._orig_reports_dir
        hybrid_checkout.HYBRID_SESSIONS_DIR = self._orig_sessions_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_snapshot_dom(self):
        from hybrid_checkout import _snapshot_dom
        mock_page = MagicMock()
        mock_page.content.return_value = "<html><body>Test</body></html>"
        mock_logger = MagicMock()

        path = _snapshot_dom(mock_page, "test.com", "step_1", mock_logger)
        assert path is not None
        assert Path(path).exists()
        assert "test.com" in path

    def test_snapshot_dom_truncation(self):
        from hybrid_checkout import _snapshot_dom
        mock_page = MagicMock()
        mock_page.content.return_value = "x" * 600_000
        mock_logger = MagicMock()

        path = _snapshot_dom(mock_page, "big.com", "step_1", mock_logger)
        assert path is not None
        content = Path(path).read_text(encoding="utf-8")
        assert len(content) <= 550_000  # 500KB + truncation message

    def test_export_session_report(self, capsys):
        from hybrid_checkout import _export_session_report, HybridSession
        session = HybridSession(domain="report.com", start_url="https://report.com")
        session.learned_items = [{"step_name": "step1", "selector": "#a"}]
        session.diagnostics = [{"step_name": "step2", "auto_resolved": True}]
        mock_logger = MagicMock()
        config = {}

        _export_session_report(session, "report.com", config, mock_logger)

        # Check report file created
        reports_dir = self.tmpdir / "reports"
        report_files = list(reports_dir.glob("*.json"))
        assert len(report_files) == 1

        # Check report content
        with open(report_files[0], "r", encoding="utf-8") as f:
            report = json.load(f)
        assert report["domain"] == "report.com"
        assert report["stats"]["learned_items"] == 1


# ═══════════════════════════════════════════════════════════
# P2 - Pre-scan selectors (#32)
# ═══════════════════════════════════════════════════════════

class TestPreScanSelectors:
    def test_pre_scan_all_found(self):
        from hybrid_checkout import _pre_scan_selectors
        mock_page = MagicMock()
        mock_page.query_selector.return_value = MagicMock()  # All found
        mock_logger = MagicMock()

        config = {"selectors": {
            "email": {"selector": "#email"},
            "name": {"selector": "#name"},
        }}

        result = _pre_scan_selectors(mock_page, config, mock_logger)
        assert result["total"] == 2
        assert result["found"] == 2
        assert result["rate"] == 1.0
        assert result["recommendation"] == ""

    def test_pre_scan_zero_match(self):
        from hybrid_checkout import _pre_scan_selectors
        mock_page = MagicMock()
        mock_page.query_selector.return_value = None  # None found
        mock_logger = MagicMock()

        config = {"selectors": {
            "email": {"selector": "#email"},
            "name": {"selector": "#name"},
        }}

        result = _pre_scan_selectors(mock_page, config, mock_logger)
        assert result["total"] == 2
        assert result["found"] == 0
        assert result["recommendation"] == "zero_match"

    def test_pre_scan_partial_match(self):
        from hybrid_checkout import _pre_scan_selectors
        mock_page = MagicMock()
        mock_logger = MagicMock()

        # pre_checkout_validation also calls query_selector, so we need enough side_effects
        # Use a callable instead: only #a returns a result
        def fake_query(sel):
            if sel == "#a":
                return MagicMock()
            return None
        mock_page.query_selector.side_effect = fake_query
        mock_page.title.return_value = "Checkout"
        mock_page.url = "https://shop.com/checkout"

        config = {"selectors": {
            "a": {"selector": "#a"},
            "b": {"selector": "#b"},
            "c": {"selector": "#c"},
            "d": {"selector": "#d"},
        }}

        result = _pre_scan_selectors(mock_page, config, mock_logger)
        assert result["found"] == 1
        assert result["recommendation"] == "step_by_step"


# ═══════════════════════════════════════════════════════════
# P2 - Assisted mode (#24)
# ═══════════════════════════════════════════════════════════

class TestAssistedMode:
    def test_make_assisted_callbacks(self):
        from hybrid_checkout import _make_assisted_callbacks, HybridSession
        session = HybridSession(domain="assisted.com")
        config = {"selectors": {}}

        callback = _make_assisted_callbacks(session, config)
        assert callable(callback)

    def test_assisted_callback_returns_continue(self):
        from hybrid_checkout import _make_assisted_callbacks, HybridSession
        session = HybridSession(domain="assisted.com")
        session.save()
        config = {"selectors": {}}

        callback = _make_assisted_callbacks(session, config)
        mock_page = MagicMock()
        mock_logger = MagicMock()

        # First call initializes supervised session — may fail import, should still return continue
        result = callback(mock_page, "step1", "phase_1", "#sel", config, {}, mock_logger)
        assert result == "continue"

    def test_assisted_chains_existing_callback(self):
        from hybrid_checkout import _make_assisted_callbacks, HybridSession
        session = HybridSession(domain="chain.com")
        config = {}

        existing_calls = []
        def existing_cb(page, step, phase, sel, cfg, merged, logger):
            existing_calls.append(step)
            return "continue"

        callback = _make_assisted_callbacks(session, config, existing_cb)
        mock_page = MagicMock()
        mock_logger = MagicMock()

        callback(mock_page, "step1", "phase_1", "#sel", config, {}, mock_logger)
        assert len(existing_calls) == 1


# ═══════════════════════════════════════════════════════════
# P2 - Diff and backup (#14 — regression)
# ═══════════════════════════════════════════════════════════

class TestDiffAndBackup:
    def setup_method(self):
        self.tmpdir = Path(tempfile.mkdtemp())
        import hybrid_checkout
        self._orig_dir = hybrid_checkout.SITE_CONFIGS_DIR
        hybrid_checkout.SITE_CONFIGS_DIR = self.tmpdir

    def teardown_method(self):
        import hybrid_checkout
        hybrid_checkout.SITE_CONFIGS_DIR = self._orig_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _create_config(self, domain="diff.com"):
        config = {
            "domains": [domain],
            "selectors": {"existing": {"selector": "#old"}},
            "injection_phases": {"phase_1": ["existing"]},
        }
        path = self.tmpdir / f"{domain.replace('.', '_')}.json"
        path.write_text(json.dumps(config), encoding="utf-8")
        return path

    def test_calculate_merge_diff(self):
        from hybrid_checkout import _calculate_merge_diff
        self._create_config()
        diff = _calculate_merge_diff("diff.com",
                                      [{"step_name": "new_step", "selector": "#new"}],
                                      ["removed_step"])
        assert len(diff["added"]) == 1
        assert diff["removed"] == ["removed_step"]

    def test_backup_config(self):
        from hybrid_checkout import _backup_config
        self._create_config()
        bak = _backup_config("diff.com")
        assert bak is not None
        assert Path(bak).exists()
        assert bak.endswith(".bak.json")

    def test_rollback_config(self):
        from hybrid_checkout import _backup_config, _rollback_config
        path = self._create_config()
        original = path.read_text()
        _backup_config("diff.com")

        # Modify the config
        path.write_text('{"domains":["diff.com"],"selectors":{},"modified":true}')

        # Rollback
        result = _rollback_config("diff.com")
        assert result is True
        assert path.read_text() == original
