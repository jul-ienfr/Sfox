"""
Tests du lifecycle serveur dashboard (task 7.4).

Teste :
1. Format JSON de /api/health (mode natif et batch)
2. _SERVER_START_TIME est un entier Unix valide
3. Comportement du cache TTL au fil du temps
4. Thread registry : enregistrement et statut
5. _ReuseAddrHTTPServer : allow_reuse_address
6. Réponse 404 pour une route inconnue
"""

import importlib.util
import sys
import time
import threading
import types
from pathlib import Path
from types import ModuleType

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DASHBOARD_INIT = _PROJECT_ROOT / "addons" / "addon-dashboard" / "__init__.py"

for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_dashboard_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("addon_dashboard_lc", str(_DASHBOARD_INIT))
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except Exception:
        pass
    return mod


@pytest.fixture(scope="module")
def dash():
    return _load_dashboard_module()


# ---------------------------------------------------------------------------
# 1. _SERVER_START_TIME
# ---------------------------------------------------------------------------

class TestServerStartTime:
    """Vérifie que _SERVER_START_TIME est un entier Unix valide."""

    @pytest.mark.unit
    def test_start_time_is_integer(self, dash):
        assert isinstance(dash._SERVER_START_TIME, int)

    @pytest.mark.unit
    def test_start_time_is_recent(self, dash):
        """_SERVER_START_TIME ne doit pas être dans le passé lointain (< 2020)."""
        # 2020-01-01 en secondes Unix
        _YEAR_2020 = 1577836800
        assert dash._SERVER_START_TIME >= _YEAR_2020, \
            f"_SERVER_START_TIME={dash._SERVER_START_TIME} semble invalide (< 2020)"

    @pytest.mark.unit
    def test_start_time_not_in_future(self, dash):
        """_SERVER_START_TIME ne doit pas être dans le futur (tolérance 60s)."""
        now = int(time.time())
        assert dash._SERVER_START_TIME <= now + 60, \
            f"_SERVER_START_TIME={dash._SERVER_START_TIME} est dans le futur"


# ---------------------------------------------------------------------------
# 2. /api/health — format de réponse
# ---------------------------------------------------------------------------

def _call_internal_get(dash, endpoint: str) -> dict:
    """Appelle _Handler._handle_internal_get avec un self minimal."""
    handler_cls = dash._Handler
    mock_self = types.SimpleNamespace()
    # Bound call en passant mock_self comme premier argument
    return handler_cls._handle_internal_get(mock_self, endpoint)


class TestHealthResponse:
    """Vérifie le format JSON retourné par /api/health (via _handle_internal_get)."""

    @pytest.mark.api
    def test_health_has_status_field(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert "status" in result, "Le champ 'status' doit être présent"

    @pytest.mark.api
    def test_health_status_is_ok(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert result["status"] == "ok"

    @pytest.mark.api
    def test_health_has_service_field(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert "service" in result
        assert result["service"] == "addon-dashboard"

    @pytest.mark.api
    def test_health_has_started_field(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert "started" in result
        assert isinstance(result["started"], int)
        assert result["started"] == dash._SERVER_START_TIME

    @pytest.mark.api
    def test_health_has_mode_field(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert "mode" in result
        assert result["mode"] in ("native", "batch", "granian")

    @pytest.mark.api
    def test_health_returns_dict(self, dash):
        result = _call_internal_get(dash, "/api/health")
        assert isinstance(result, dict)


# ---------------------------------------------------------------------------
# 3. Cache TTL — comportement dans le temps
# ---------------------------------------------------------------------------

class TestCacheTtlLifecycle:
    """Teste le comportement du cache TTL au fil du temps."""

    @pytest.mark.unit
    def test_cache_miss_first_call(self, dash):
        """Premier appel : cache vide, loader appelé."""
        calls = []
        def loader():
            calls.append(1)
            return {"data": "fresh"}

        key = f"lifecycle_test_{time.time()}"
        result = dash._cache_get(key, ttl=60.0, loader=loader)
        assert len(calls) == 1
        assert result == {"data": "fresh"}

    @pytest.mark.unit
    def test_cache_hit_second_call(self, dash):
        """Deuxième appel dans le TTL : loader pas rappelé."""
        calls = []
        def loader():
            calls.append(1)
            return {"data": "fresh"}

        key = f"lifecycle_hit_{time.time()}"
        dash._cache_get(key, ttl=60.0, loader=loader)
        dash._cache_get(key, ttl=60.0, loader=loader)
        assert len(calls) == 1, "Le loader ne doit être appelé qu'une seule fois dans le TTL"

    @pytest.mark.unit
    def test_cache_expired_calls_loader_again(self, dash):
        """Après expiration du TTL, le loader est rappelé."""
        calls = []
        def loader():
            calls.append(1)
            return {"data": f"call_{len(calls)}"}

        key = f"lifecycle_expire_{time.time()}"
        dash._cache_get(key, ttl=0.01, loader=loader)  # TTL = 10ms
        time.sleep(0.05)  # Attendre expiration
        dash._cache_get(key, ttl=0.01, loader=loader)
        assert len(calls) == 2, "Le loader doit être rappelé après expiration du TTL"

    @pytest.mark.unit
    def test_cache_invalidate_forces_reload(self, dash):
        """Après invalidation, le prochain appel recharge les données."""
        calls = []
        def loader():
            calls.append(1)
            return {"data": "fresh"}

        key = f"lifecycle_inval_{time.time()}"
        dash._cache_get(key, ttl=3600.0, loader=loader)
        dash._cache_invalidate(key)
        dash._cache_get(key, ttl=3600.0, loader=loader)
        assert len(calls) == 2

    @pytest.mark.unit
    def test_cache_different_keys_independent(self, dash):
        """Des clés différentes sont indépendantes dans le cache."""
        call_counts = {"a": 0, "b": 0}
        base = str(time.time())

        key_a = f"key_a_{base}"
        key_b = f"key_b_{base}"

        dash._cache_get(key_a, ttl=60.0, loader=lambda: call_counts.__setitem__("a", call_counts["a"]+1) or "val_a")
        dash._cache_get(key_b, ttl=60.0, loader=lambda: call_counts.__setitem__("b", call_counts["b"]+1) or "val_b")
        dash._cache_invalidate(key_a)
        dash._cache_get(key_a, ttl=60.0, loader=lambda: call_counts.__setitem__("a", call_counts["a"]+1) or "val_a")

        # key_b ne doit pas avoir été rechargé
        assert call_counts["b"] == 1, "Invalider key_a ne doit pas affecter key_b"


# ---------------------------------------------------------------------------
# 4. Thread registry
# ---------------------------------------------------------------------------

class TestThreadRegistry:
    """Vérifie le comportement du registre de threads."""

    @pytest.mark.unit
    def test_register_and_check_alive(self):
        """Un thread enregistré et démarré doit apparaître comme alive."""
        _tr_path = _PROJECT_ROOT / "addons" / "addon-dashboard" / "utils" / "thread_registry.py"
        spec = importlib.util.spec_from_file_location("_tr", str(_tr_path))
        tr_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tr_mod)

        barrier = threading.Event()
        t = threading.Thread(target=barrier.wait, daemon=True)
        tr_mod.register_thread(t, name="test_alive_thread")
        t.start()

        names = [name for name, alive in tr_mod.active_threads() if alive]
        assert "test_alive_thread" in names

        barrier.set()
        t.join(timeout=2.0)

    @pytest.mark.unit
    def test_dead_threads_purged(self):
        """Les threads terminés ne doivent plus apparaître comme vivants."""
        _tr_path = _PROJECT_ROOT / "addons" / "addon-dashboard" / "utils" / "thread_registry.py"
        spec = importlib.util.spec_from_file_location("_tr2", str(_tr_path))
        tr_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tr_mod)

        t = threading.Thread(target=lambda: None, daemon=True)
        tr_mod.register_thread(t, name="test_dead_thread")
        t.start()
        t.join(timeout=2.0)

        # Déclencher la purge en enregistrant un nouveau thread
        dummy = threading.Thread(target=lambda: None, daemon=True)
        tr_mod.register_thread(dummy, name="purge_trigger")

        names = [name for name, alive in tr_mod.active_threads()]
        # Le thread mort ne doit plus être dans la liste après purge
        assert "test_dead_thread" not in names


# ---------------------------------------------------------------------------
# 5. _ReuseAddrHTTPServer
# ---------------------------------------------------------------------------

class TestReuseAddrServer:
    """Vérifie que _ReuseAddrHTTPServer permet la réutilisation de port."""

    @pytest.mark.unit
    def test_allow_reuse_address_is_true(self, dash):
        assert hasattr(dash, "_ReuseAddrHTTPServer"), \
            "_ReuseAddrHTTPServer doit être défini dans le module"
        assert dash._ReuseAddrHTTPServer.allow_reuse_address is True


# ---------------------------------------------------------------------------
# 6. Route inconnue — pas de hang
# ---------------------------------------------------------------------------

class TestUnknownRoute:
    """Vérifie que les routes inconnues ne lèvent pas d'exception via _handle_internal_get."""

    @pytest.mark.api
    def test_unknown_route_returns_something(self, dash):
        """Une route inconnue ne doit pas lever d'exception."""
        try:
            result = _call_internal_get(dash, "/api/does_not_exist_xyz_123")
            # Peut retourner None ou un dict d'erreur — les deux sont acceptables
            assert result is None or isinstance(result, dict)
        except Exception as e:
            pytest.fail(f"Route inconnue a levé une exception inattendue: {e}")

    @pytest.mark.api
    def test_health_different_from_unknown(self, dash):
        """/api/health doit retourner un résultat non-None."""
        health = _call_internal_get(dash, "/api/health")
        assert health is not None
        assert health.get("status") == "ok"
