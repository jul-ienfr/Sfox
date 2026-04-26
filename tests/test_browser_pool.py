"""
Tests pour BrowserPool — pool navigateurs, proxy rotation, health check (tasks 5.4, 5.5).

Couvre :
- __init__ : validation max/min_browsers, proxy_list
- _next_proxy : round-robin, liste vide
- warmup : pre-lancement min_browsers
- health_check : check leger (is_connected + contexts)
- acquire / release : cycle complet, dead browser cleanup
- acquire : proxy rotation dans les options de lancement
- acquire : context creation failure → browser returned to pool
- close_all : cleanup complet
- get_browser_proxy : mapping browser → proxy
- stats : toutes les metriques
"""

import sys
import types
import threading
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from checkout.browser_pool import (
    BrowserPool,
    get_next_browser_fallback,
    should_fallback_browser,
    BROWSER_FALLBACK_ORDER,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_browser(connected: bool = True, contexts=None):
    """Cree un mock browser Playwright."""
    browser = MagicMock()
    browser.is_connected.return_value = connected
    browser.contexts = contexts or []
    browser.new_context.return_value = MagicMock()
    browser.new_page.return_value = MagicMock()
    return browser


def _mock_playwright(browser_factory=None):
    """Cree un mock playwright avec un launcher configurable."""
    pw = MagicMock()
    if browser_factory:
        pw.chromium.launch.side_effect = browser_factory
    else:
        pw.chromium.launch.side_effect = lambda **kw: _mock_browser()
    return pw


# ---------------------------------------------------------------------------
# Tests __init__ (validation parametres)
# ---------------------------------------------------------------------------

class TestBrowserPoolInit:
    def test_default_params(self):
        pool = BrowserPool()
        assert pool.max_browsers == 8
        assert pool.min_browsers == 2
        assert pool._proxy_list == []

    def test_custom_params(self):
        proxies = [{"server": "http://p1"}, {"server": "http://p2"}]
        pool = BrowserPool(max_browsers=4, min_browsers=1, proxy_list=proxies)
        assert pool.max_browsers == 4
        assert pool.min_browsers == 1
        assert len(pool._proxy_list) == 2

    def test_max_browsers_zero_raises(self):
        with pytest.raises(ValueError, match="max_browsers must be >= 1"):
            BrowserPool(max_browsers=0)

    def test_max_browsers_negative_raises(self):
        with pytest.raises(ValueError, match="max_browsers must be >= 1"):
            BrowserPool(max_browsers=-5)

    def test_min_greater_than_max_clamped(self):
        pool = BrowserPool(max_browsers=3, min_browsers=10)
        assert pool.min_browsers == 3

    def test_min_browsers_negative_clamped_to_zero(self):
        pool = BrowserPool(max_browsers=5, min_browsers=-1)
        assert pool.min_browsers == 0


# ---------------------------------------------------------------------------
# Tests _next_proxy (round-robin)
# ---------------------------------------------------------------------------

class TestProxyRotation:
    def test_no_proxy_returns_none(self):
        pool = BrowserPool(proxy_list=[])
        assert pool._next_proxy() is None

    def test_none_proxy_returns_none(self):
        pool = BrowserPool(proxy_list=None)
        assert pool._next_proxy() is None

    def test_single_proxy_always_returns_same(self):
        proxy = {"server": "http://proxy1"}
        pool = BrowserPool(proxy_list=[proxy])
        assert pool._next_proxy() == proxy
        assert pool._next_proxy() == proxy

    def test_round_robin_cycles(self):
        proxies = [{"server": f"http://p{i}"} for i in range(3)]
        pool = BrowserPool(proxy_list=proxies)
        results = [pool._next_proxy() for _ in range(6)]
        assert results == proxies + proxies  # Cycle complet

    def test_proxy_index_wraps(self):
        proxies = [{"server": "http://a"}, {"server": "http://b"}]
        pool = BrowserPool(proxy_list=proxies)
        # Avancer l'index loin
        pool._proxy_index = 1000
        result = pool._next_proxy()
        assert result == proxies[0]  # 1000 % 2 == 0


# ---------------------------------------------------------------------------
# Tests health_check
# ---------------------------------------------------------------------------

class TestHealthCheck:
    def test_healthy_browser(self):
        pool = BrowserPool()
        browser = _mock_browser(connected=True, contexts=[])
        assert pool.health_check(browser) is True

    def test_disconnected_browser(self):
        pool = BrowserPool()
        browser = _mock_browser(connected=False)
        assert pool.health_check(browser) is False

    def test_browser_raises_on_contexts(self):
        pool = BrowserPool()
        browser = MagicMock()
        browser.is_connected.return_value = True
        type(browser).contexts = PropertyMock(side_effect=RuntimeError("dead"))
        assert pool.health_check(browser) is False

    def test_browser_is_connected_raises(self):
        pool = BrowserPool()
        browser = MagicMock()
        browser.is_connected.side_effect = RuntimeError("crash")
        assert pool.health_check(browser) is False


# ---------------------------------------------------------------------------
# Tests acquire / release cycle
# ---------------------------------------------------------------------------

class TestAcquireRelease:
    def test_acquire_creates_browser_and_context(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        browser, context = pool.acquire(pw)
        assert browser is not None
        assert context is not None
        assert pool.stats["total"] == 1
        assert pool.stats["active_contexts"] == 1

    def test_release_returns_browser_to_pool(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        browser, context = pool.acquire(pw)
        pool.release(browser, context)
        assert pool.stats["available"] == 1
        assert pool.stats["active_contexts"] == 0

    def test_acquire_reuses_released_browser(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        browser1, ctx1 = pool.acquire(pw)
        pool.release(browser1, ctx1)
        browser2, ctx2 = pool.acquire(pw)
        # Meme browser reutilise
        assert browser2 is browser1
        assert pool.stats["total"] == 1  # pas de nouveau lancement

    def test_acquire_dead_browser_creates_new(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        browser1, ctx1 = pool.acquire(pw)
        # Simuler un browser mort
        browser1.is_connected.return_value = False
        pool.release(browser1, ctx1)
        # Acquire doit creer un nouveau browser (le mort reste dans _browsers)
        browser2, ctx2 = pool.acquire(pw)
        assert browser2 is not browser1

    def test_acquire_at_capacity_evicts_oldest(self):
        pool = BrowserPool(max_browsers=2)
        pw = _mock_playwright()
        b1, c1 = pool.acquire(pw)
        b2, c2 = pool.acquire(pw)
        pool.release(b1, c1)
        pool.release(b2, c2)
        # Pool plein, un de plus
        b3, c3 = pool.acquire(pw)
        b4, c4 = pool.acquire(pw)
        # 3e acquire reutilise un disponible
        # Verifions que le total ne depasse pas max
        assert pool.stats["total"] <= pool.max_browsers


# ---------------------------------------------------------------------------
# Tests proxy dans acquire
# ---------------------------------------------------------------------------

class TestAcquireWithProxy:
    def test_proxy_passed_to_launch(self):
        proxies = [{"server": "http://proxy1:8080"}]
        pool = BrowserPool(max_browsers=3, proxy_list=proxies)
        pw = _mock_playwright()
        pool.acquire(pw)
        # Verifier que launch a ete appele avec proxy
        call_kwargs = pw.chromium.launch.call_args[1]
        assert call_kwargs.get("proxy") == proxies[0]

    def test_proxy_tracked_per_browser(self):
        proxies = [{"server": "http://p1"}, {"server": "http://p2"}]
        pool = BrowserPool(max_browsers=4, proxy_list=proxies)
        pw = _mock_playwright()
        b1, c1 = pool.acquire(pw)
        b2, c2 = pool.acquire(pw)
        p1 = pool.get_browser_proxy(b1)
        p2 = pool.get_browser_proxy(b2)
        assert p1 == proxies[0]
        assert p2 == proxies[1]

    def test_no_proxy_no_proxy_key(self):
        pool = BrowserPool(max_browsers=3, proxy_list=[])
        pw = _mock_playwright()
        pool.acquire(pw)
        call_kwargs = pw.chromium.launch.call_args[1]
        assert "proxy" not in call_kwargs


# ---------------------------------------------------------------------------
# Tests warmup
# ---------------------------------------------------------------------------

class TestWarmup:
    def test_warmup_launches_min_browsers(self):
        pool = BrowserPool(max_browsers=5, min_browsers=3)
        pw = _mock_playwright()
        pool.warmup(pw)
        assert pool.stats["total"] == 3
        assert pool.stats["available"] == 3

    def test_warmup_stops_at_max(self):
        pool = BrowserPool(max_browsers=2, min_browsers=5)
        pw = _mock_playwright()
        pool.warmup(pw)
        assert pool.stats["total"] == 2

    def test_warmup_failure_continues(self):
        call_count = [0]
        def factory(**kw):
            call_count[0] += 1
            if call_count[0] == 2:
                raise RuntimeError("Launch failed")
            return _mock_browser()
        pool = BrowserPool(max_browsers=5, min_browsers=3)
        pw = _mock_playwright(browser_factory=factory)
        pool.warmup(pw)
        # 1er OK, 2e fail, 3e OK
        assert pool.stats["total"] == 2

    def test_warmup_with_proxy_rotation(self):
        proxies = [{"server": "http://a"}, {"server": "http://b"}, {"server": "http://c"}]
        pool = BrowserPool(max_browsers=3, min_browsers=3, proxy_list=proxies)
        pw = _mock_playwright()
        pool.warmup(pw)
        # Chaque browser doit avoir un proxy different
        calls = pw.chromium.launch.call_args_list
        used_proxies = [c[1].get("proxy") for c in calls]
        assert used_proxies == proxies


# ---------------------------------------------------------------------------
# Tests context failure recovery
# ---------------------------------------------------------------------------

class TestContextFailureRecovery:
    def test_context_failure_returns_browser_to_pool(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()

        # Premier acquire OK
        b1, c1 = pool.acquire(pw)

        # Simuler echec de new_context sur le prochain acquire
        def failing_context(**kw):
            raise RuntimeError("context creation failed")

        pool.release(b1, c1)
        b1.new_context.side_effect = failing_context

        # acquire doit remettre le browser et relever l'exception
        with pytest.raises(RuntimeError, match="context creation failed"):
            pool.acquire(pw)

        # Le browser doit etre de retour dans available (si connected)
        assert pool.stats["available"] >= 1


# ---------------------------------------------------------------------------
# Tests close_all
# ---------------------------------------------------------------------------

class TestCloseAll:
    def test_close_all_clears_everything(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        pool.acquire(pw)
        pool.acquire(pw)
        pool.close_all()
        assert pool.stats == {
            "total": 0, "available": 0, "active_contexts": 0,
            "min": 2, "max": 3, "proxies": 0,
        }

    def test_close_all_idempotent(self):
        pool = BrowserPool()
        pool.close_all()
        pool.close_all()
        assert pool.stats["total"] == 0

    def test_close_all_handles_close_errors(self):
        pool = BrowserPool(max_browsers=3)
        pw = _mock_playwright()
        b1, c1 = pool.acquire(pw)
        b1.close.side_effect = RuntimeError("already closed")
        pool.close_all()  # Ne doit pas lever d'exception
        assert pool.stats["total"] == 0


# ---------------------------------------------------------------------------
# Tests stats
# ---------------------------------------------------------------------------

class TestStats:
    def test_stats_reflects_pool_state(self):
        proxies = [{"server": "http://p1"}]
        pool = BrowserPool(max_browsers=5, min_browsers=1, proxy_list=proxies)
        assert pool.stats["min"] == 1
        assert pool.stats["max"] == 5
        assert pool.stats["proxies"] == 1
        assert pool.stats["total"] == 0


# ---------------------------------------------------------------------------
# Tests fallback functions (existantes, regression)
# ---------------------------------------------------------------------------

class TestFallbackFunctions:
    def test_fallback_order(self):
        assert get_next_browser_fallback("camoufox") == "chromium-fp"
        assert get_next_browser_fallback("chromium-fp") == "chromium"
        assert get_next_browser_fallback("chromium") is None

    def test_fallback_unknown_browser(self):
        assert get_next_browser_fallback("firefox") is None

    def test_should_fallback_on_crash(self):
        assert should_fallback_browser(Exception("browser has been closed"))
        assert should_fallback_browser(Exception("target closed unexpectedly"))
        assert should_fallback_browser(Exception("connection refused"))

    def test_should_not_fallback_on_timeout(self):
        assert not should_fallback_browser(Exception("navigation timeout"))
        assert not should_fallback_browser(Exception("element not found"))
