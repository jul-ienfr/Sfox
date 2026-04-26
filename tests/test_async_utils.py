"""
Tests async — pytest-asyncio (task 7.2)

Valide :
- La configuration asyncio_mode = strict fonctionne
- Les utilitaires de coordination asyncio (Event, gather, timeout)
- Les wrappers sync-safe (_load_json_safe, _save_json_atomic) en contexte async
- Patterns d'intégration async/sync du projet
"""

import asyncio
import json
import sys
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Helpers d'import
# ---------------------------------------------------------------------------

_ADDON_DIR = Path(__file__).parent.parent / "addons" / "addon-dashboard"
if str(_ADDON_DIR) not in sys.path:
    sys.path.insert(0, str(_ADDON_DIR))


@pytest.fixture
def dash():
    """Charge le module dashboard (coûteux — scope=module)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "addon_dashboard_async", _ADDON_DIR / "__init__.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Tests asyncio primitives — vérifient que pytest-asyncio fonctionne
# ---------------------------------------------------------------------------

class TestAsyncioBasePrimitives:
    """Vérifie que l'environnement async est opérationnel."""

    @pytest.mark.asyncio
    async def test_basic_await(self):
        """Un await simple doit fonctionner."""
        await asyncio.sleep(0)  # No-op
        assert True

    @pytest.mark.asyncio
    async def test_asyncio_event_set_wait(self):
        """Event.set() + wait() doit fonctionner en même loop."""
        event = asyncio.Event()
        event.set()
        # wait() retourne True quand l'event est set
        done = await asyncio.wait_for(event.wait(), timeout=1.0)
        assert done is True

    @pytest.mark.asyncio
    async def test_asyncio_gather_parallel(self):
        """gather() doit exécuter des coroutines en parallèle."""
        results = []

        async def task(n: int, delay: float = 0):
            await asyncio.sleep(delay)
            return n * 2

        out = await asyncio.gather(task(1), task(2), task(3))
        assert list(out) == [2, 4, 6]

    @pytest.mark.asyncio
    async def test_asyncio_timeout_raises(self):
        """asyncio.timeout doit lever TimeoutError."""
        with pytest.raises(asyncio.TimeoutError):
            await asyncio.wait_for(asyncio.sleep(999), timeout=0.05)

    @pytest.mark.asyncio
    async def test_asyncio_create_task_completes(self):
        """create_task() doit produire un résultat après await."""
        async def produce(v):
            await asyncio.sleep(0)
            return v

        task = asyncio.create_task(produce(42))
        result = await task
        assert result == 42


# ---------------------------------------------------------------------------
# Tests sync-in-async — appels de fonctions sync dans un contexte async
# ---------------------------------------------------------------------------

class TestSyncCallsFromAsync:
    """Vérifie que les utilitaires sync fonctionnent depuis du code async."""

    @pytest.mark.asyncio
    async def test_load_json_safe_missing_file(self, tmp_path, dash):
        """_load_json_safe doit retourner default pour un fichier absent."""
        result = dash._load_json_safe(tmp_path / "nonexistent.json", default=[])
        assert result == []

    @pytest.mark.asyncio
    async def test_load_json_safe_valid_file(self, tmp_path, dash):
        """_load_json_safe doit lire un JSON valide."""
        p = tmp_path / "data.json"
        p.write_text('{"key": "value"}', encoding="utf-8")
        result = dash._load_json_safe(p, default={})
        assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_load_json_safe_invalid_json_returns_default(self, tmp_path, dash):
        """_load_json_safe doit retourner default sur JSON invalide."""
        p = tmp_path / "bad.json"
        p.write_text("{invalid json", encoding="utf-8")
        result = dash._load_json_safe(p, default={"fallback": True})
        assert result == {"fallback": True}

    @pytest.mark.asyncio
    async def test_save_json_atomic_and_load(self, tmp_path, dash):
        """save + load en boucle async."""
        p = tmp_path / "roundtrip.json"
        data = {"name": "test", "values": [1, 2, 3]}
        ok = dash._save_json_atomic(p, data)
        assert ok is True
        result = dash._load_json_safe(p, default={})
        assert result == data


# ---------------------------------------------------------------------------
# Tests coordination async — simuler des patterns checkout async
# ---------------------------------------------------------------------------

class TestAsyncCoordination:
    """Patterns de coordination qu'un vrai checkout async utiliserait."""

    @pytest.mark.asyncio
    async def test_semaphore_limits_concurrency(self):
        """Un Semaphore(2) doit limiter à 2 tâches simultanées max."""
        sem = asyncio.Semaphore(2)
        active = []
        max_active = [0]

        async def work(name):
            async with sem:
                active.append(name)
                max_active[0] = max(max_active[0], len(active))
                await asyncio.sleep(0.01)
                active.remove(name)

        await asyncio.gather(*[work(f"t{i}") for i in range(6)])
        assert max_active[0] <= 2

    @pytest.mark.asyncio
    async def test_queue_producer_consumer(self):
        """Queue async producer/consumer — modèle checkout pipeline."""
        q = asyncio.Queue(maxsize=5)
        results = []

        async def producer():
            for i in range(5):
                await q.put(i)
            await q.put(None)  # sentinel

        async def consumer():
            while True:
                item = await q.get()
                if item is None:
                    break
                results.append(item * 10)
                q.task_done()

        await asyncio.gather(producer(), consumer())
        assert results == [0, 10, 20, 30, 40]

    @pytest.mark.asyncio
    async def test_run_sync_in_executor(self):
        """run_in_executor doit exécuter du code sync sans bloquer la loop."""
        import time

        def blocking_work(n):
            return n * n

        loop = asyncio.get_running_loop()
        result = await loop.run_in_executor(None, blocking_work, 7)
        assert result == 49

    @pytest.mark.asyncio
    async def test_condition_notify_waiters(self):
        """Condition.notify_all() doit débloquer les waiters."""
        cond = asyncio.Condition()
        ready = False
        woke_up = []

        async def waiter(name):
            async with cond:
                while not ready:
                    await cond.wait()
                woke_up.append(name)

        async def notifier():
            nonlocal ready
            await asyncio.sleep(0.01)
            async with cond:
                ready = True
                cond.notify_all()

        await asyncio.gather(
            waiter("A"), waiter("B"), notifier()
        )
        assert set(woke_up) == {"A", "B"}
