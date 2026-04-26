#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Checkout Resilience Module
Composants de fiabilite pour le checkout runner :
- SubmitGuard : prevention double-submit (#39)
- with_stale_retry : re-fetch element si detache du DOM (#38)
- PageErrorMonitor : capture erreurs JS et reseau (#43)
- IframeMonitor : cycle de vie des iframes PSP (#40)
"""

import time
import random
import logging

_logger = logging.getLogger("checkout.resilience")


# ─────────────────────────────────────────────────────────
# #38 - Stale element retry
# ─────────────────────────────────────────────────────────

STALE_ERROR_PATTERNS = [
    "not attached", "detached", "stale", "target closed",
    "element is not attached", "node is detached",
    "execution context was destroyed", "frame was detached",
    "element handle refers to a closed",
]


def is_stale_error(error: Exception) -> bool:
    """Detecte si une exception est due a un element detache du DOM."""
    msg = str(error).lower()
    return any(p in msg for p in STALE_ERROR_PATTERNS)


def with_stale_retry(find_fn, action_fn, max_retries=3, logger=None, field_name=""):
    """Execute une action sur un element avec retry si stale.

    Args:
        find_fn: callable qui retourne un element (locator)
        action_fn: callable(element) qui execute l'action
        max_retries: nombre max de tentatives
        logger: logger pour les messages
        field_name: nom du champ pour les logs

    Returns:
        Le resultat de action_fn, ou leve l'exception si tous les retries echouent.
    """
    last_error = None
    for attempt in range(max_retries):
        try:
            element = find_fn()
            if element is None:
                raise Exception(f"Element introuvable: {field_name}")
            return action_fn(element)
        except Exception as e:
            last_error = e
            if is_stale_error(e) and attempt < max_retries - 1:
                wait = 0.2 * (attempt + 1)
                if logger:
                    logger.write("STALE", f"{field_name}: element detache, re-fetch {attempt+2}/{max_retries} (attente {wait:.1f}s)", "YELLOW")
                time.sleep(wait)
                continue
            if attempt >= max_retries - 1:
                raise
            raise
    raise last_error


# ─────────────────────────────────────────────────────────
# #39 - Double-submit prevention
# ─────────────────────────────────────────────────────────

class SubmitGuard:
    """Empeche les double-soumissions de formulaire de paiement."""

    def __init__(self, cooldown_seconds=30):
        self._submitted = False
        self._submit_time = 0
        self._cooldown = cooldown_seconds

    def can_submit(self) -> bool:
        """Retourne True si on peut soumettre."""
        if not self._submitted:
            return True
        elapsed = time.time() - self._submit_time
        if elapsed >= self._cooldown:
            # Cooldown expire, autoriser
            self._submitted = False
            return True
        return False

    def mark_submitted(self):
        """Marque le formulaire comme soumis."""
        self._submitted = True
        self._submit_time = time.time()

    def reset(self):
        """Reset le guard (apres echec, pour permettre un retry)."""
        self._submitted = False
        self._submit_time = 0

    @property
    def elapsed_since_submit(self) -> float:
        """Secondes ecoulees depuis la derniere soumission."""
        if not self._submitted:
            return 0
        return time.time() - self._submit_time


# ─────────────────────────────────────────────────────────
# #43 - JS error monitoring
# ─────────────────────────────────────────────────────────

# Patterns a ignorer (analytics/tracking, pas critique)
_IGNORE_REQUEST_PATTERNS = [
    "google-analytics", "googletagmanager", "facebook.com/tr",
    "hotjar.com", "clarity.ms", "fullstory.com",
    "doubleclick.net", "bat.bing.com", "connect.facebook.net",
    "pixel.quantserve", "adservice.google", "criteo.com",
]

# Patterns d'erreurs JS critiques (cassent le paiement)
_CRITICAL_JS_PATTERNS = [
    "stripe", "adyen", "payment", "checkout", "submit",
    "card", "braintree", "mollie", "paypal", "square",
]


class PageErrorMonitor:
    """Capture les erreurs JavaScript et reseau pour diagnostic."""

    def __init__(self, page, logger=None):
        self.page = page
        self.logger = logger
        self.js_errors = []
        self.failed_requests = []
        self._setup()

    def _setup(self):
        """Installe les listeners sur la page."""
        try:
            self.page.on("pageerror", self._on_js_error)
            self.page.on("requestfailed", self._on_request_failed)
        except Exception as e:
            _logger.debug("PageErrorMonitor setup failed: %s", e)

    def _on_js_error(self, error):
        """Callback pour les erreurs JavaScript."""
        msg = str(error)[:300]
        entry = {"time": time.time(), "message": msg}
        self.js_errors.append(entry)
        # Garder les 100 dernieres
        if len(self.js_errors) > 100:
            self.js_errors = self.js_errors[-100:]

        is_critical = any(p in msg.lower() for p in _CRITICAL_JS_PATTERNS)
        if self.logger:
            if is_critical:
                self.logger.write("JS_ERR", f"CRITIQUE: {msg[:100]}", "RED")
            elif len(self.js_errors) <= 5:  # Limiter le bruit
                self.logger.write("JS_ERR", f"{msg[:80]}", "YELLOW")

    def _on_request_failed(self, request):
        """Callback pour les requetes reseau echouees."""
        url = request.url[:150]
        # Ignorer les analytics/tracking
        if any(p in url.lower() for p in _IGNORE_REQUEST_PATTERNS):
            return
        failure = str(request.failure) if request.failure else "unknown"
        entry = {"time": time.time(), "url": url, "failure": failure}
        self.failed_requests.append(entry)
        if len(self.failed_requests) > 50:
            self.failed_requests = self.failed_requests[-50:]
        if self.logger:
            self.logger.write("NET_FAIL", f"{failure}: {url[:80]}", "YELLOW")

    def has_critical_errors(self, within_seconds=10) -> bool:
        """Verifie s'il y a des erreurs JS critiques recentes."""
        now = time.time()
        recent = [e for e in self.js_errors if now - e["time"] < within_seconds]
        return any(
            any(p in e["message"].lower() for p in _CRITICAL_JS_PATTERNS)
            for e in recent
        )

    def get_summary(self) -> dict:
        """Retourne un resume pour le rapport de fin de run."""
        return {
            "js_errors": len(self.js_errors),
            "failed_requests": len(self.failed_requests),
            "has_critical": self.has_critical_errors(),
        }

    def cleanup(self):
        """Desinscrit les listeners."""
        try:
            self.page.remove_listener("pageerror", self._on_js_error)
            self.page.remove_listener("requestfailed", self._on_request_failed)
        except Exception:
            pass


# ─────────────────────────────────────────────────────────
# #40 - Iframe lifecycle monitoring
# ─────────────────────────────────────────────────────────

class IframeMonitor:
    """Surveille le cycle de vie des iframes de paiement (attach/detach)."""

    PSP_PATTERNS = ["stripe", "adyen", "braintree", "paypal", "square", "mollie", "checkout.com"]

    def __init__(self, page, logger=None):
        self.page = page
        self.logger = logger
        self.detached_frames = []
        self.attached_frames = []
        self._setup()

    def _setup(self):
        try:
            self.page.on("frameattached", self._on_attached)
            self.page.on("framedetached", self._on_detached)
        except Exception as e:
            _logger.debug("IframeMonitor setup failed: %s", e)

    def _on_attached(self, frame):
        url = frame.url or ""
        entry = {"name": frame.name, "url": url, "time": time.time()}
        self.attached_frames.append(entry)
        if any(psp in url.lower() for psp in self.PSP_PATTERNS):
            if self.logger:
                self.logger.write("IFRAME", f"PSP iframe attachee: {url[:60]}", "CYAN")

    def _on_detached(self, frame):
        entry = {"name": frame.name, "time": time.time()}
        self.detached_frames.append(entry)

    def was_recently_reloaded(self, frame_name_pattern, within_seconds=5) -> bool:
        """Verifie si une iframe a ete recemment detachee+reattachee."""
        now = time.time()
        detached = any(
            frame_name_pattern in (f.get("name", "") or "") and now - f["time"] < within_seconds
            for f in self.detached_frames
        )
        reattached = any(
            frame_name_pattern in (f.get("name", "") or "") and now - f["time"] < within_seconds
            for f in self.attached_frames
        )
        return detached and reattached

    def wait_for_iframe_stable(self, frame_name_pattern, timeout_ms=10000) -> bool:
        """Attend qu'une iframe PSP soit stable (pas de reload recent)."""
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            if not self.was_recently_reloaded(frame_name_pattern, within_seconds=2):
                return True
            time.sleep(0.5)
        return False

    def cleanup(self):
        """Desinscrit les listeners."""
        try:
            self.page.remove_listener("frameattached", self._on_attached)
            self.page.remove_listener("framedetached", self._on_detached)
        except Exception:
            pass
