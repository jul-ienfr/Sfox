"""
Tests pour HybridSession — checkpoint de phase, save/load atomique, path traversal (task 5.7).

Couvre :
- checkpoint_phase : sauvegarde de l'etat de phase
- complete_phase : marque une phase terminee
- should_skip_phase : detection des phases completees
- save/load roundtrip avec champs checkpoint
- save atomique : fichier tmp + replace
- load path traversal : session_id invalide rejete
- completed_phases dedup sur load
- find_pending avec checkpoint
"""

import json
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from hybrid_checkout import HybridSession
    _SESSION_ID_RE = None
    try:
        from hybrid_checkout import _SESSION_ID_RE
    except ImportError:
        pass
except ImportError:
    pytest.skip("hybrid_checkout not importable", allow_module_level=True)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sessions_dir(tmp_path):
    """Fournit un repertoire temporaire pour les sessions hybrides."""
    d = tmp_path / "hybrid_sessions"
    d.mkdir()
    return d


@pytest.fixture
def session(sessions_dir):
    """HybridSession initialisee pointant vers le repertoire temporaire."""
    with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
        s = HybridSession(domain="shop.com", start_url="https://shop.com/checkout", profile_name="test_profile")
        yield s


# ---------------------------------------------------------------------------
# Tests checkpoint_phase
# ---------------------------------------------------------------------------

class TestCheckpointPhase:
    def test_checkpoint_sets_current_phase(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("cart", step_index=2, url="https://shop.com/cart")
        assert session.current_phase == "cart"
        assert session.current_step_index == 2
        assert session.current_url == "https://shop.com/cart"

    def test_checkpoint_saves_to_disk(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("payment", step_index=0, url="https://shop.com/pay")
        path = sessions_dir / f"{session.session_id}.json"
        assert path.exists()
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["current_phase"] == "payment"
        assert data["current_step_index"] == 0

    def test_checkpoint_overwrites_previous(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("cart", step_index=0)
            session.checkpoint_phase("payment", step_index=3, url="https://shop.com/pay")
        assert session.current_phase == "payment"
        assert session.current_step_index == 3


# ---------------------------------------------------------------------------
# Tests complete_phase
# ---------------------------------------------------------------------------

class TestCompletePhase:
    def test_complete_adds_to_completed_phases(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.complete_phase("cart")
        assert "cart" in session.completed_phases

    def test_complete_resets_current_phase(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("cart", step_index=5)
            session.complete_phase("cart")
        assert session.current_phase == ""
        assert session.current_step_index == 0

    def test_complete_dedup(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.complete_phase("cart")
            session.complete_phase("cart")
        assert session.completed_phases.count("cart") == 1

    def test_complete_empty_phase_ignored(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.complete_phase("")
        assert session.completed_phases == []


# ---------------------------------------------------------------------------
# Tests should_skip_phase
# ---------------------------------------------------------------------------

class TestShouldSkipPhase:
    def test_skip_completed_phase(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.complete_phase("cart")
        assert session.should_skip_phase("cart") is True

    def test_do_not_skip_pending_phase(self, session, sessions_dir):
        assert session.should_skip_phase("payment") is False

    def test_multiple_completed_phases(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.complete_phase("login")
            session.complete_phase("cart")
        assert session.should_skip_phase("login") is True
        assert session.should_skip_phase("cart") is True
        assert session.should_skip_phase("payment") is False


# ---------------------------------------------------------------------------
# Tests save/load roundtrip
# ---------------------------------------------------------------------------

class TestSaveLoadRoundtrip:
    def test_checkpoint_fields_persisted(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("payment", step_index=4, url="https://shop.com/pay")
            session.completed_phases = ["login", "cart"]
            session.save()

            loaded = HybridSession.load(session.session_id)
        assert loaded is not None
        assert loaded.current_phase == "payment"
        assert loaded.current_step_index == 4
        assert loaded.current_url == "https://shop.com/pay"
        assert loaded.completed_phases == ["login", "cart"]

    def test_basic_fields_preserved(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.add_learned_item({"step": "email", "selector": "#email"})
            session.add_step_to_remove("old_step")

            loaded = HybridSession.load(session.session_id)
        assert loaded.domain == "shop.com"
        assert loaded.start_url == "https://shop.com/checkout"
        assert loaded.profile_name == "test_profile"
        assert len(loaded.learned_items) == 1
        assert "old_step" in loaded.steps_to_remove

    def test_load_nonexistent_returns_none(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            result = HybridSession.load("aaaaaaaa")
        assert result is None

    def test_load_corrupt_json_returns_none(self, sessions_dir):
        corrupt = sessions_dir / "bad00001.json"
        corrupt.write_text("{invalid json", encoding="utf-8")
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            result = HybridSession.load("bad00001")
        assert result is None


# ---------------------------------------------------------------------------
# Tests path traversal (securite)
# ---------------------------------------------------------------------------

class TestPathTraversal:
    def test_load_path_traversal_rejected(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            result = HybridSession.load("../../etc/passwd")
        assert result is None

    def test_load_dotdot_rejected(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            result = HybridSession.load("../secrets")
        assert result is None

    def test_save_invalid_session_id_silently_skips(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            s = HybridSession(domain="test.com")
            s.session_id = "../../evil"
            s.save()
        # Aucun fichier ne doit etre cree
        assert not list(sessions_dir.glob("*.json"))

    def test_valid_session_id_accepted(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            result = HybridSession.load("abcdef12")
        # None car le fichier n'existe pas, mais pas rejete par la regex
        assert result is None


# ---------------------------------------------------------------------------
# Tests atomicite save
# ---------------------------------------------------------------------------

class TestAtomicSave:
    def test_save_creates_file(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.save()
        path = sessions_dir / f"{session.session_id}.json"
        assert path.exists()

    def test_no_tmp_file_after_save(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.save()
        tmp_files = list(sessions_dir.glob("*.tmp"))
        assert tmp_files == []

    def test_save_valid_json(self, session, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session.checkpoint_phase("test", step_index=1)
        path = sessions_dir / f"{session.session_id}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        assert data["session_id"] == session.session_id
        assert data["current_phase"] == "test"


# ---------------------------------------------------------------------------
# Tests completed_phases dedup on load
# ---------------------------------------------------------------------------

class TestCompletedPhasesDedup:
    def test_duplicates_removed_on_load(self, sessions_dir):
        session_id = "dede0001"
        data = {
            "session_id": session_id,
            "domain": "test.com",
            "start_url": "",
            "profile_name": "",
            "status": "in_progress",
            "started_at": "",
            "last_update": "",
            "learned_items": [],
            "steps_to_remove": [],
            "healing_log": {},
            "diagnostics": [],
            "current_phase": "",
            "current_step_index": 0,
            "current_url": "",
            "completed_phases": ["login", "cart", "login", "cart", "payment"],
        }
        (sessions_dir / f"{session_id}.json").write_text(json.dumps(data), encoding="utf-8")
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            loaded = HybridSession.load(session_id)
        assert loaded.completed_phases == ["login", "cart", "payment"]


# ---------------------------------------------------------------------------
# Tests find_pending avec checkpoint
# ---------------------------------------------------------------------------

class TestFindPendingWithCheckpoint:
    def test_find_pending_returns_session_with_checkpoint(self, sessions_dir):
        data = {
            "session_id": "fade0001",
            "domain": "shop.fr",
            "start_url": "https://shop.fr",
            "profile_name": "p1",
            "status": "in_progress",
            "started_at": "",
            "last_update": "",
            "learned_items": [],
            "steps_to_remove": [],
            "healing_log": {},
            "diagnostics": [],
            "current_phase": "payment",
            "current_step_index": 2,
            "current_url": "https://shop.fr/pay",
            "completed_phases": ["login", "cart"],
        }
        (sessions_dir / "fade0001.json").write_text(json.dumps(data), encoding="utf-8")
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            session = HybridSession.find_pending("shop.fr")
        assert session is not None
        assert session.current_phase == "payment"
        assert session.should_skip_phase("login") is True
        assert session.should_skip_phase("payment") is False

    def test_find_pending_no_match(self, sessions_dir):
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            assert HybridSession.find_pending("unknown.com") is None

    def test_find_pending_skips_completed_sessions(self, sessions_dir):
        data = {
            "session_id": "d0ed0001",
            "domain": "shop.fr",
            "status": "merged",
            "started_at": "",
            "last_update": "",
            "learned_items": [],
            "steps_to_remove": [],
            "healing_log": {},
            "diagnostics": [],
            "current_phase": "",
            "current_step_index": 0,
            "current_url": "",
            "completed_phases": ["login", "cart", "payment"],
        }
        (sessions_dir / "d0ed0001.json").write_text(json.dumps(data), encoding="utf-8")
        with patch("hybrid_checkout.HYBRID_SESSIONS_DIR", sessions_dir):
            assert HybridSession.find_pending("shop.fr") is None
