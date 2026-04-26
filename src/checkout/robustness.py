#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Robustness Module (P2 items)
Fonctions de robustesse pour le checkout :
- #6  : Exponential backoff sur retries
- #7  : Detection page crash/blank
- #9  : Detection erreur HTTP specifique
- #27 : Detection blocage anti-bot mid-checkout
- #45 : Element stability check
"""

import time
import random
import logging
from typing import Optional, Dict, Any, Callable, List

_logger = logging.getLogger("checkout.robustness")


# ─────────────────────────────────────────────────────────
# #6 - Exponential backoff sur retries
# ─────────────────────────────────────────────────────────

def retry_with_backoff(
    func: Callable,
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 30.0,
    logger=None,
    context: str = "",
) -> Any:
    """Execute une fonction avec exponential backoff.

    Args:
        func: Fonction a executer (sans arguments)
        max_attempts: Nombre max de tentatives
        base_delay: Delai de base en secondes
        max_delay: Delai maximum en secondes
        logger: Logger pour les messages
        context: Contexte pour les logs (ex: "navigation")

    Returns:
        Le resultat de func() si succes.

    Raises:
        La derniere exception si toutes les tentatives echouent.
    """
    last_error = None
    for attempt in range(max_attempts):
        try:
            return func()
        except Exception as e:
            last_error = e
            if attempt < max_attempts - 1:
                delay = min(base_delay * (2 ** attempt), max_delay)
                # Jitter 0-30% pour eviter thundering herd
                delay += random.uniform(0, delay * 0.3)
                if logger:
                    logger.write("RETRY", f"{context}: tentative {attempt+2}/{max_attempts} dans {delay:.1f}s ({e})", "YELLOW")
                time.sleep(delay)
            else:
                if logger:
                    logger.write("RETRY", f"{context}: echec apres {max_attempts} tentatives", "RED")
    raise last_error


# ─────────────────────────────────────────────────────────
# #7 - Detection page crash/blank
# ─────────────────────────────────────────────────────────

def check_page_alive(page, timeout_ms: int = 3000) -> bool:
    """Verifie que la page repond et n'est pas vide/crash.

    Returns:
        True si la page est vivante et contient du contenu.
    """
    try:
        result = page.evaluate("() => document.readyState", timeout=timeout_ms)
        if result not in ("complete", "interactive", "loading"):
            return False
        # Verifier que le body n'est pas vide (page blanche)
        body_length = page.evaluate(
            "() => (document.body?.innerHTML || '').length",
            timeout=timeout_ms
        )
        return body_length > 100
    except Exception:
        return False


def check_page_alive_with_recovery(page, url: str, logger=None) -> bool:
    """Verifie la page et tente un recovery si elle est morte.

    Returns:
        True si la page est vivante (ou a ete recuperee).
    """
    if check_page_alive(page):
        return True

    if logger:
        logger.write("CRASH", "Page non responsive, tentative de recovery", "RED")

    # Tenter un reload
    try:
        page.reload(timeout=15000, wait_until="domcontentloaded")
        time.sleep(1.0)
        if check_page_alive(page):
            if logger:
                logger.write("CRASH", "Page recuperee apres reload", "GREEN")
            return True
    except Exception:
        pass

    # Tenter une navigation directe
    if url:
        try:
            page.goto(url, timeout=20000, wait_until="domcontentloaded")
            time.sleep(1.0)
            if check_page_alive(page):
                if logger:
                    logger.write("CRASH", f"Page recuperee via navigation: {url[:60]}", "GREEN")
                return True
        except Exception:
            pass

    if logger:
        logger.write("CRASH", "Page irrecuperable", "RED")
    return False


# ─────────────────────────────────────────────────────────
# #9 - Detection erreur HTTP specifique
# ─────────────────────────────────────────────────────────

class HTTPErrorTracker:
    """Tracker d'erreurs HTTP pendant le checkout."""

    def __init__(self, logger=None):
        self.logger = logger
        self._errors: List[Dict[str, Any]] = []
        self._blocked = False
        self._rate_limited = False
        self._retry_after = 0

    def setup(self, page):
        """Installe le listener de reponses HTTP."""
        page.on("response", self._handle_response)

    def _handle_response(self, response):
        status = response.status
        url = response.url or ""

        # Ignorer les erreurs sur les ressources non-critiques
        if any(p in url.lower() for p in [
            "analytics", "tracking", "pixel", "hotjar", "clarity",
            "facebook", "google-analytics", "doubleclick",
        ]):
            return

        if status == 403:
            self._errors.append({"status": 403, "url": url[:100], "type": "blocked"})
            self._blocked = True
            if self.logger:
                self.logger.write("HTTP", f"403 Forbidden: {url[:60]}", "RED")
        elif status == 429:
            retry_after_str = ""
            try:
                headers = response.headers
                retry_after_str = headers.get("retry-after", "60")
            except Exception:
                retry_after_str = "60"
            try:
                self._retry_after = int(retry_after_str)
            except ValueError:
                self._retry_after = 60
            self._rate_limited = True
            self._errors.append({"status": 429, "url": url[:100], "type": "rate_limit", "retry_after": self._retry_after})
            if self.logger:
                self.logger.write("HTTP", f"429 Rate limited: attendre {self._retry_after}s ({url[:40]})", "YELLOW")
        elif status >= 500:
            self._errors.append({"status": status, "url": url[:100], "type": "server_error"})
            if self.logger:
                self.logger.write("HTTP", f"{status} Server error: {url[:60]}", "RED")

    @property
    def is_blocked(self) -> bool:
        return self._blocked

    @property
    def is_rate_limited(self) -> bool:
        return self._rate_limited

    @property
    def retry_after_seconds(self) -> int:
        return self._retry_after

    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_errors": len(self._errors),
            "blocked": self._blocked,
            "rate_limited": self._rate_limited,
            "errors": self._errors[-10:],  # Garder les 10 dernieres
        }

    def cleanup(self):
        """Reset le tracker."""
        self._errors.clear()
        self._blocked = False
        self._rate_limited = False
        self._retry_after = 0


# ─────────────────────────────────────────────────────────
# #27 - Detection blocage anti-bot mid-checkout
# ─────────────────────────────────────────────────────────

ANTIBOT_SELECTORS = [
    # Cloudflare
    "#cf-challenge-running", "#challenge-stage", ".cf-turnstile",
    "iframe[src*='challenges.cloudflare.com']",
    # hCaptcha
    "[data-hcaptcha-widget-id]", ".h-captcha",
    "iframe[src*='hcaptcha.com']",
    # reCAPTCHA
    ".g-recaptcha", "iframe[src*='recaptcha']",
    # DataDome
    "iframe[src*='datadome']", "#datadome",
    # PerimeterX
    "#px-captcha", "[data-px-captcha]",
    # Kasada
    "iframe[src*='ct.captcha']",
    # Generic
    ".captcha-container", "[aria-label*='captcha']",
]


def check_antibot_challenge(page, logger=None) -> Optional[Dict[str, str]]:
    """Verifie si un challenge anti-bot est apparu pendant le checkout.

    Returns:
        {"type": selector_matched, "provider": provider_name} ou None.
    """
    provider_map = {
        "cf-": "cloudflare", "cloudflare": "cloudflare", "turnstile": "cloudflare",
        "hcaptcha": "hcaptcha", "h-captcha": "hcaptcha",
        "recaptcha": "recaptcha", "g-recaptcha": "recaptcha",
        "datadome": "datadome",
        "px-captcha": "perimeterx",
        "captcha": "generic",
    }

    for sel in ANTIBOT_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                # Identifier le provider
                provider = "unknown"
                sel_lower = sel.lower()
                for key, prov in provider_map.items():
                    if key in sel_lower:
                        provider = prov
                        break
                if logger:
                    logger.write("ANTIBOT", f"Challenge {provider} detecte ({sel[:40]})", "RED")
                return {"type": sel, "provider": provider}
        except Exception:
            continue
    return None


def wait_for_antibot_resolution(page, timeout_sec: int = 30, logger=None) -> bool:
    """Attend que le challenge anti-bot soit resolu (par l'utilisateur ou automatiquement).

    Returns:
        True si le challenge a disparu.
    """
    deadline = time.time() + timeout_sec
    if logger:
        logger.write("ANTIBOT", f"Attente resolution anti-bot ({timeout_sec}s max)...", "YELLOW")

    while time.time() < deadline:
        challenge = check_antibot_challenge(page)
        if challenge is None:
            if logger:
                logger.write("ANTIBOT", "Challenge resolu", "GREEN")
            return True
        time.sleep(2.0)

    if logger:
        logger.write("ANTIBOT", f"Timeout: challenge non resolu apres {timeout_sec}s", "RED")
    return False


# ─────────────────────────────────────────────────────────
# #45 - Element stability check
# ─────────────────────────────────────────────────────────

def wait_for_element_stable(page, element, timeout_ms: int = 3000, check_interval: int = 100) -> bool:
    """Attend que l'element soit stable (position fixe, pas d'animation).

    Returns:
        True si l'element est stable.
    """
    deadline = time.time() + timeout_ms / 1000.0
    prev_rect = None

    while time.time() < deadline:
        try:
            current_rect = element.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                return {
                    x: Math.round(rect.x),
                    y: Math.round(rect.y),
                    w: Math.round(rect.width),
                    h: Math.round(rect.height),
                    animating: style.animationName !== 'none' &&
                               style.animationDuration !== '0s',
                    opacity: parseFloat(style.opacity),
                };
            }""")

            # Attendre si en animation
            if current_rect.get("animating", False):
                time.sleep(check_interval / 1000.0)
                prev_rect = None
                continue

            # Attendre si opacite trop basse
            if current_rect.get("opacity", 1) < 0.5:
                time.sleep(check_interval / 1000.0)
                prev_rect = None
                continue

            # Comparer avec la mesure precedente
            if prev_rect:
                if (prev_rect["x"] == current_rect["x"] and
                    prev_rect["y"] == current_rect["y"] and
                    prev_rect["w"] == current_rect["w"] and
                    prev_rect["h"] == current_rect["h"]):
                    return True  # Position stable

            prev_rect = current_rect
            time.sleep(check_interval / 1000.0)
        except Exception:
            return True  # En cas d'erreur, considerer stable

    return False  # Timeout


# ─────────────────────────────────────────────────────────
# #55 - Detection reCAPTCHA v3 (score silencieux)
# ─────────────────────────────────────────────────────────

def detect_recaptcha_v3(page) -> Optional[Dict[str, str]]:
    """Detecte si reCAPTCHA v3 est present sur la page.

    Returns:
        {"version": "v3", "sitekey": ...} ou None.
    """
    try:
        return page.evaluate("""() => {
            const scripts = document.querySelectorAll('script[src*="recaptcha"]');
            for (const s of scripts) {
                if (s.src.includes('render=') && !s.src.includes('render=explicit')) {
                    return { version: 'v3', sitekey: s.src.match(/render=([^&]+)/)?.[1] || '' };
                }
            }
            if (typeof grecaptcha !== 'undefined' && typeof grecaptcha.execute === 'function') {
                return { version: 'v3', detected: 'true' };
            }
            return null;
        }""")
    except Exception:
        return None


# Patterns indiquant un rejet reCAPTCHA v3 silencieux
_RECAPTCHA_V3_REJECTION_PATTERNS = [
    "verification failed", "verification echouee",
    "unable to verify", "impossible de verifier",
    "please try again", "veuillez reessayer",
    "suspicious activity", "activite suspecte",
    "bot detected", "request blocked",
]


def check_recaptcha_v3_rejection(page, logger=None) -> bool:
    """Verifie si la page affiche des signes de rejet reCAPTCHA v3.

    Returns:
        True si un rejet est detecte.
    """
    try:
        body_text = page.evaluate("() => (document.body?.innerText || '').toLowerCase()")
        for pattern in _RECAPTCHA_V3_REJECTION_PATTERNS:
            if pattern in body_text:
                if logger:
                    logger.write("CAPTCHA", f"Rejet v3 detecte: '{pattern}'", "RED")
                return True
    except Exception:
        pass
    return False
