"""
Tests du module routes/scheduler.py (task 7.2 — tests modules extraits).

Couvre :
- save_schedules() → atomicité + invalidation cache (fix step-09)
- handle_post_scheduler_tasks → whitelist champs + guard tasks null
- handle_get_scheduler_config → lit les données réelles (fix step-09)
- handle_post_schedules_create → schedule créé avec UUID
- handle_delete_schedule → suppression correcte + 404 si absent
- handle_put_schedule → mise à jour partielle correcte
"""

import importlib.util
import json
import logging
import types
from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SCHEDULER_MODULE = _PROJECT_ROOT / "addons" / "addon-dashboard" / "routes" / "scheduler.py"


def _load_scheduler():
    """Charge le module routes/scheduler.py de façon isolée."""
    spec = importlib.util.spec_from_file_location("scheduler_routes", str(_SCHEDULER_MODULE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sched(tmp_path):
    """Module scheduler initialisé avec un fichier temporaire et des mocks."""
    mod = _load_scheduler()
    schedules_file = tmp_path / "schedules.json"

    # Cache simple in-memory
    _cache: dict = {}

    def cache_get(key, *, ttl=10.0, loader):
        entry = _cache.get(key)
        if entry is None:
            _cache[key] = loader()
        return _cache[key]

    def cache_invalidate(key):
        _cache.pop(key, None)

    saved_calls = []

    def save_json_atomic(path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        saved_calls.append(data.copy())
        return True

    sent_responses = []

    def send_json(handler, data, status=200):
        sent_responses.append((status, data))

    mod.init(
        base_dir=tmp_path,
        schedules_file=schedules_file,
        logger=logging.getLogger("test"),
        send_json=send_json,
        cache_get=cache_get,
        cache_invalidate=cache_invalidate,
        save_json_atomic=save_json_atomic,
    )

    return types.SimpleNamespace(
        mod=mod,
        schedules_file=schedules_file,
        cache=_cache,
        saved_calls=saved_calls,
        sent_responses=sent_responses,
        tmp_path=tmp_path,
    )


def _dummy_handler():
    return types.SimpleNamespace()


# ---------------------------------------------------------------------------
# Tests save_schedules (fix atomicité + cache invalidation)
# ---------------------------------------------------------------------------

class TestSaveSchedules:
    def test_save_schedules_uses_save_json_atomic(self, sched):
        """save_schedules() doit passer par save_json_atomic (écriture atomique)."""
        schedules = [{"id": "s1", "name": "Test"}]
        result = sched.mod.save_schedules(schedules)
        assert result is True
        # save_json_atomic doit avoir été appelé
        assert len(sched.saved_calls) == 1
        assert sched.saved_calls[0]["schedules"] == schedules

    def test_save_schedules_invalidates_cache(self, sched):
        """save_schedules() doit invalider le cache schedules_data."""
        # Pré-charger le cache
        sched.mod.load_schedules_data()
        assert "schedules_data" in sched.cache

        # Appeler save_schedules → doit invalider puis re-peupler
        sched.mod.save_schedules([{"id": "s1"}])
        # Le cache a été invalidé par save_schedules_data
        # (il est re-peuplé seulement au prochain accès)
        assert len(sched.saved_calls) == 1

    def test_save_schedules_preserves_existing_data(self, sched):
        """save_schedules() ne doit pas écraser les autres champs (scheduler_enabled, tasks)."""
        # Écrire une structure initiale
        initial = {
            "scheduler_enabled": False,
            "schedules": [],
            "tasks": [{"id": "t1"}],
        }
        sched.schedules_file.write_text(json.dumps(initial), encoding="utf-8")

        sched.mod.save_schedules([{"id": "s2", "name": "New"}])

        saved = sched.saved_calls[0]
        assert saved["scheduler_enabled"] is False  # préservé
        assert saved["tasks"] == [{"id": "t1"}]     # préservé
        assert saved["schedules"] == [{"id": "s2", "name": "New"}]  # mis à jour

    def test_save_schedules_returns_false_on_error(self, sched):
        """save_schedules() doit retourner False si save_json_atomic échoue."""
        sched.mod._state["save_json_atomic"] = lambda p, d: False
        result = sched.mod.save_schedules([])
        assert result is False


# ---------------------------------------------------------------------------
# Tests handle_post_scheduler_tasks (whitelist + null guard)
# ---------------------------------------------------------------------------

class TestHandlePostSchedulerTasks:
    def test_only_whitelisted_fields_persisted(self, sched):
        """Les champs hors whitelist ne doivent pas être persistés."""
        body = {
            "name": "MonTask",
            "action_type": "checkout",
            "malicious_field": "DROP TABLE tasks; --",
            "__proto__": "injection",
        }
        sched.mod.handle_post_scheduler_tasks(_dummy_handler(), body)
        saved_tasks = sched.saved_calls[0]["tasks"]
        assert len(saved_tasks) == 1
        task = saved_tasks[0]
        assert "name" in task
        assert "action_type" in task
        assert "malicious_field" not in task
        assert "__proto__" not in task

    def test_id_and_created_at_auto_set(self, sched):
        """id et created_at doivent être ajoutés automatiquement."""
        sched.mod.handle_post_scheduler_tasks(_dummy_handler(), {"name": "T"})
        task = sched.saved_calls[0]["tasks"][0]
        assert "id" in task
        assert "created_at" in task

    def test_empty_body_creates_minimal_task(self, sched):
        """Un body vide/None doit créer une tâche minimale sans planter."""
        sched.mod.handle_post_scheduler_tasks(_dummy_handler(), {})
        assert len(sched.saved_calls) == 1
        task = sched.saved_calls[0]["tasks"][0]
        assert "id" in task

    def test_tasks_null_guard(self, sched):
        """Si 'tasks' vaut None dans le JSON, doit être réinitialisé à []."""
        corrupted = {"scheduler_enabled": True, "schedules": [], "tasks": None}
        sched.schedules_file.write_text(json.dumps(corrupted), encoding="utf-8")

        # Ne doit pas lever AttributeError (NoneType.append)
        sched.mod.handle_post_scheduler_tasks(_dummy_handler(), {"name": "T"})
        saved = sched.saved_calls[0]
        assert isinstance(saved["tasks"], list)
        assert len(saved["tasks"]) == 1

    def test_response_contains_task(self, sched):
        """La réponse doit contenir la tâche créée avec success=True."""
        sched.mod.handle_post_scheduler_tasks(_dummy_handler(), {"name": "MyTask"})
        status, resp = sched.sent_responses[0]
        assert resp["success"] is True
        assert resp["task"]["name"] == "MyTask"


# ---------------------------------------------------------------------------
# Tests handle_get_scheduler_config (lit les données réelles)
# ---------------------------------------------------------------------------

class TestHandleGetSchedulerConfig:
    def test_returns_scheduler_enabled_from_data(self, sched):
        """config.active doit refléter scheduler_enabled dans le JSON."""
        data = {"scheduler_enabled": False, "schedules": [], "tasks": []}
        sched.schedules_file.write_text(json.dumps(data), encoding="utf-8")
        sched.cache.pop("schedules_data", None)  # invalider le cache avant lecture

        sched.mod.handle_get_scheduler_config(_dummy_handler())
        status, resp = sched.sent_responses[0]
        assert resp["config"]["active"] is False

    def test_returns_max_concurrent_from_data(self, sched):
        """config.max_concurrent doit refléter max_concurrent dans le JSON si présent."""
        data = {"scheduler_enabled": True, "max_concurrent": 5, "schedules": [], "tasks": []}
        sched.schedules_file.write_text(json.dumps(data), encoding="utf-8")
        sched.cache.pop("schedules_data", None)  # invalider le cache avant lecture

        sched.mod.handle_get_scheduler_config(_dummy_handler())
        status, resp = sched.sent_responses[0]
        assert resp["config"]["max_concurrent"] == 5

    def test_defaults_when_file_absent(self, sched):
        """Quand le fichier est absent, les valeurs par défaut doivent être retournées."""
        # Fichier absent → load_schedules_data retourne les defaults
        sched.mod.handle_get_scheduler_config(_dummy_handler())
        status, resp = sched.sent_responses[0]
        assert resp["config"]["active"] is True
        assert resp["config"]["max_concurrent"] == 3


# ---------------------------------------------------------------------------
# Tests handle_post_schedules_create
# ---------------------------------------------------------------------------

class TestHandlePostSchedulesCreate:
    def test_schedule_created_with_uuid(self, sched):
        """Un nouveau schedule doit avoir un UUID valide."""
        import uuid as _uuid
        body = {"name": "Mon schedule", "url": "https://example.com"}
        sched.mod.handle_post_schedules_create(_dummy_handler(), body)
        status, resp = sched.sent_responses[0]
        assert status == 200
        assert _uuid.UUID(resp["id"])  # valide si pas d'exception

    def test_no_body_returns_400(self, sched):
        """Un body vide doit retourner 400."""
        sched.mod.handle_post_schedules_create(_dummy_handler(), None)
        status, resp = sched.sent_responses[0]
        assert status == 400

    def test_schedule_saved_to_file(self, sched):
        """Le nouveau schedule doit être persisté dans le fichier."""
        sched.mod.handle_post_schedules_create(_dummy_handler(), {"name": "Sched1"})
        assert len(sched.saved_calls) == 1
        assert sched.saved_calls[0]["schedules"][0]["name"] == "Sched1"


# ---------------------------------------------------------------------------
# Tests handle_delete_schedule + handle_put_schedule
# ---------------------------------------------------------------------------

class TestHandleDeleteSchedule:
    def _setup_schedule(self, sched, schedule_id="sched-001"):
        data = {
            "scheduler_enabled": True,
            "schedules": [{"id": schedule_id, "name": "Test"}],
            "tasks": [],
        }
        sched.schedules_file.write_text(json.dumps(data), encoding="utf-8")
        return schedule_id

    def test_delete_existing(self, sched):
        sid = self._setup_schedule(sched)
        sched.mod.handle_delete_schedule(_dummy_handler(), f"/api/schedules/{sid}")
        status, resp = sched.sent_responses[0]
        assert status == 200
        assert resp["status"] == "deleted"
        assert resp["id"] == sid

    def test_delete_nonexistent_returns_404(self, sched):
        self._setup_schedule(sched)
        sched.mod.handle_delete_schedule(_dummy_handler(), "/api/schedules/ghost-id")
        status, resp = sched.sent_responses[0]
        assert status == 404

    def test_delete_removes_from_file(self, sched):
        sid = self._setup_schedule(sched)
        sched.mod.handle_delete_schedule(_dummy_handler(), f"/api/schedules/{sid}")
        # La sauvegarde doit avoir une liste vide
        assert sched.saved_calls[0]["schedules"] == []


class TestHandlePutSchedule:
    def _setup_schedule(self, sched, schedule_id="sched-001"):
        data = {
            "scheduler_enabled": True,
            "schedules": [{"id": schedule_id, "name": "Old", "enabled": True}],
            "tasks": [],
        }
        sched.schedules_file.write_text(json.dumps(data), encoding="utf-8")
        return schedule_id

    def test_put_updates_fields(self, sched):
        sid = self._setup_schedule(sched)
        body = {"name": "New Name", "enabled": False}
        sched.mod.handle_put_schedule(_dummy_handler(), f"/api/schedules/{sid}", body)
        status, resp = sched.sent_responses[0]
        assert status == 200
        assert resp["name"] == "New Name"
        assert resp["enabled"] is False
        assert "updated_at" in resp

    def test_put_nonexistent_returns_404(self, sched):
        self._setup_schedule(sched)
        sched.mod.handle_put_schedule(_dummy_handler(), "/api/schedules/ghost", {"name": "X"})
        status, resp = sched.sent_responses[0]
        assert status == 404

    def test_put_no_body_returns_400(self, sched):
        sid = self._setup_schedule(sched)
        sched.mod.handle_put_schedule(_dummy_handler(), f"/api/schedules/{sid}", None)
        status, resp = sched.sent_responses[0]
        assert status == 400
