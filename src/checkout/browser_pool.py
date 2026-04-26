#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Browser Pool & Fallback Module (P4 items #15, #59)
- #15 : Fallback navigateur automatique (Camoufox -> Chromium-FP -> Chromium)
- #59 : Pool de navigateurs reutilisables pour le mode batch
"""

import time
import logging
import threading
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.browser_pool")


# ─────────────────────────────────────────────────────────
# #15 - Browser fallback order
# ─────────────────────────────────────────────────────────

BROWSER_FALLBACK_ORDER = ["camoufox", "chromium-fp", "chromium"]


def get_next_browser_fallback(current: str) -> Optional[str]:
    """Retourne le navigateur suivant dans l'ordre de fallback.

    Args:
        current: Navigateur actuel.

    Returns:
        Navigateur suivant ou None si plus de fallback.
    """
    try:
        idx = BROWSER_FALLBACK_ORDER.index(current)
        if idx + 1 < len(BROWSER_FALLBACK_ORDER):
            return BROWSER_FALLBACK_ORDER[idx + 1]
    except ValueError:
        pass
    return None


def should_fallback_browser(error: Exception) -> bool:
    """Determine si l'erreur justifie un fallback de navigateur.

    Args:
        error: Exception survenue.

    Returns:
        True si un fallback est recommande.
    """
    error_str = str(error).lower()
    # Crash, detection, ou echec de lancement
    crash_patterns = [
        "browser has been closed",
        "browser process",
        "target closed",
        "crashed",
        "connection refused",
        "unable to connect",
        "failed to launch",
    ]
    return any(p in error_str for p in crash_patterns)


# ─────────────────────────────────────────────────────────
# #59 - Browser pool
# ─────────────────────────────────────────────────────────

class BrowserPool:
    """Pool de navigateurs reutilisables pour le mode batch.

    Economise le temps de lancement du navigateur entre les profils.
    Chaque acquisition cree un nouveau context pour l'isolation.
    Supporte min/max pool sizing et rotation de proxy par navigateur.
    """

    def __init__(
        self,
        max_browsers: int = 8,
        min_browsers: int = 2,
        proxy_list: Optional[List[Dict]] = None,
    ):
        if max_browsers < 1:
            raise ValueError(f"max_browsers must be >= 1, got {max_browsers}")
        self.max_browsers = max_browsers
        if min_browsers > max_browsers:
            _logger.warning("min_browsers (%d) > max_browsers (%d), clamping", min_browsers, max_browsers)
        self.min_browsers = min(max(min_browsers, 0), self.max_browsers)
        self._browsers: List[Any] = []
        self._available: List[Any] = []
        self._active_contexts: int = 0
        self._lock = threading.Lock()

        # Proxy rotation : round-robin thread-safe
        self._proxy_list: List[Dict] = proxy_list or []
        self._proxy_index: int = 0
        self._browser_proxy: Dict[int, Optional[Dict]] = {}  # id(browser) → proxy used

    def _next_proxy(self) -> Optional[Dict]:
        """Retourne le proxy suivant en round-robin, ou None si pas de proxy."""
        if not self._proxy_list:
            return None
        idx = self._proxy_index % len(self._proxy_list)
        self._proxy_index += 1
        return self._proxy_list[idx]

    def warmup(self, playwright, browser_type: str = "chromium", launch_options: Optional[Dict] = None):
        """Pre-lance min_browsers navigateurs pour le pool.

        Optionnel : si non appele, les navigateurs sont crees a la demande
        dans acquire(). Reduit la latence des premiers appels acquire().

        Args:
            playwright: Instance Playwright.
            browser_type: Type de navigateur.
            launch_options: Options de lancement.
        """
        opts = launch_options or {}
        for _ in range(self.min_browsers):
            with self._lock:
                if len(self._browsers) >= self.max_browsers:
                    break
                proxy = self._next_proxy()

            # Lancement hors du lock (I/O potentiellement lent)
            try:
                merged = {**opts}
                if proxy:
                    merged["proxy"] = proxy
                browser = self._launch_browser(playwright, browser_type, merged)

                # Bookkeeping sous le lock
                with self._lock:
                    self._browsers.append(browser)
                    self._available.append(browser)
                    self._browser_proxy[id(browser)] = proxy
                _logger.debug("warmup: launched browser %d/%d", len(self._browsers), self.min_browsers)
            except Exception as e:
                _logger.warning("warmup: failed to launch browser: %s", e)

    def health_check(self, browser) -> bool:
        """Verifie qu'un navigateur du pool est sain (check leger).

        Teste la connexion et l'acces a browser.contexts (prouve la
        connectivite CDP sans creer de page temporaire couteuse).

        Returns:
            True si le navigateur est sain.
        """
        try:
            if not browser.is_connected():
                return False
            # Acces aux contexts prouve que le navigateur repond au CDP
            _ = browser.contexts
            return True
        except Exception:
            return False

    def deep_health_check(self, browser) -> bool:
        """Health check approfondi : verifie navigator.webdriver via page temporaire.

        Plus couteux que health_check() — a utiliser dans warmup() ou diagnostic.
        """
        try:
            if not browser.is_connected():
                return False
            page = browser.new_page()
            try:
                wd_value = page.evaluate("() => navigator.webdriver")
                if wd_value:
                    _logger.warning("deep_health_check: navigator.webdriver exposed (stealth compromised)")
                return True
            finally:
                page.close()
        except Exception:
            return False

    def acquire(self, playwright, browser_type: str = "chromium", launch_options: Optional[Dict] = None, context_options: Optional[Dict] = None):
        """Obtient un navigateur du pool ou en cree un nouveau.

        Args:
            playwright: Instance Playwright.
            browser_type: Type de navigateur.
            launch_options: Options de lancement du navigateur.
            context_options: Options du context (viewport, user_agent, etc.).

        Returns:
            (browser, context) tuple.
        """
        browser = None

        # Phase 1 : collecter les candidats sous le lock
        with self._lock:
            candidates = list(self._available)
            self._available.clear()

        # Phase 2 : health check HORS du lock (peut etre lent / bloquer)
        dead = []
        for candidate in candidates:
            if browser is None and self.health_check(candidate):
                browser = candidate
            elif not self.health_check(candidate):
                dead.append(candidate)
            else:
                # Sain mais on a deja un browser — remettre dans le pool
                with self._lock:
                    self._available.append(candidate)

        # Nettoyer les navigateurs morts
        if dead:
            with self._lock:
                for d in dead:
                    self._browsers = [b for b in self._browsers if b is not d]
                    self._browser_proxy.pop(id(d), None)
            for d in dead:
                try:
                    d.close()
                except Exception:
                    pass

        # Phase 3 : creer un nouveau si necessaire (sous lock pour bookkeeping)
        if browser is None:
            with self._lock:
                if len(self._browsers) >= self.max_browsers:
                    # Fermer le plus ancien
                    try:
                        old = self._browsers.pop(0)
                        self._browser_proxy.pop(id(old), None)
                        old.close()
                    except Exception:
                        pass

                proxy = self._next_proxy()
                opts = dict(launch_options or {})
                if proxy:
                    opts["proxy"] = proxy
                browser = self._launch_browser(playwright, browser_type, opts)
                self._browsers.append(browser)
                self._browser_proxy[id(browser)] = proxy

        # Creer un context frais pour l'isolation
        ctx_opts = context_options or {}
        try:
            context = browser.new_context(**ctx_opts)
        except Exception:
            # Context creation echoue — remettre le browser dans le pool
            with self._lock:
                if browser.is_connected() and browser not in self._available:
                    self._available.append(browser)
            raise
        with self._lock:
            self._active_contexts += 1

        return browser, context

    def release(self, browser, context):
        """Remet un navigateur dans le pool apres fermeture du context.

        Args:
            browser: Instance du navigateur.
            context: BrowserContext a fermer.
        """
        try:
            context.close()
        except Exception:
            pass

        with self._lock:
            self._active_contexts = max(0, self._active_contexts - 1)
            # Remettre dans la liste des disponibles
            try:
                if browser.is_connected() and browser not in self._available:
                    self._available.append(browser)
            except Exception:
                pass

    def close_all(self):
        """Ferme tous les navigateurs du pool."""
        with self._lock:
            for browser in self._browsers:
                try:
                    browser.close()
                except Exception:
                    pass
            self._browsers.clear()
            self._available.clear()
            self._browser_proxy.clear()
            self._active_contexts = 0

    def get_browser_proxy(self, browser) -> Optional[Dict]:
        """Retourne le proxy associe a un navigateur."""
        return self._browser_proxy.get(id(browser))

    def _launch_browser(self, playwright, browser_type: str, options: Dict):
        """Lance un nouveau navigateur."""
        launcher = getattr(playwright, browser_type, playwright.chromium)
        return launcher.launch(**options)

    @property
    def stats(self) -> Dict[str, int]:
        return {
            "total": len(self._browsers),
            "available": len(self._available),
            "active_contexts": self._active_contexts,
            "min": self.min_browsers,
            "max": self.max_browsers,
            "proxies": len(self._proxy_list),
        }
