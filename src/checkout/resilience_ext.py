#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Extended Resilience Module (P3 items)
Patterns de resilience avances :
- #8  : Circuit breaker pattern
- #11 : Timeouts adaptatifs (P95)
- #12 : Recovery apres crash navigateur
- #28 : Cookie consent mid-checkout
"""

import json
import time
import random
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.resilience_ext")


# ─────────────────────────────────────────────────────────
# #8 - Circuit breaker pattern
# ─────────────────────────────────────────────────────────

class CircuitBreaker:
    """Circuit breaker pour eviter de retenter indefiniment sur un site bloque.

    States:
        CLOSED  : Normal, les operations passent.
        OPEN    : Bloque, les operations sont refusees.
        HALF_OPEN : Tente une seule operation pour verifier si le site repond.
    """

    def __init__(self, failure_threshold: int = 5, reset_timeout: int = 300):
        self.failures = 0
        self.threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.last_failure = 0.0
        self.state = "CLOSED"

    def record_failure(self, logger=None):
        """Enregistre un echec. Ouvre le circuit si le seuil est atteint."""
        self.failures += 1
        self.last_failure = time.time()
        if self.failures >= self.threshold:
            self.state = "OPEN"
            if logger:
                logger.write("CIRCUIT", f"OPEN apres {self.failures} echecs consecutifs", "RED")

    def record_success(self):
        """Enregistre un succes. Ferme le circuit."""
        self.failures = 0
        self.state = "CLOSED"

    def can_proceed(self) -> bool:
        """Verifie si l'operation peut etre tentee."""
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN" and time.time() - self.last_failure > self.reset_timeout:
            self.state = "HALF_OPEN"
            return True
        return self.state == "HALF_OPEN"

    @property
    def is_open(self) -> bool:
        return self.state == "OPEN"


# ─────────────────────────────────────────────────────────
# #11 - Timeouts adaptatifs
# ─────────────────────────────────────────────────────────

class AdaptiveTimeouts:
    """Timeout adaptatif base sur les mesures P95 des temps de reponse.

    Ajuste automatiquement les timeouts en fonction de la vitesse du site.
    """

    def __init__(self, base_timeout_ms: int = 5000, window_size: int = 20):
        self.base = base_timeout_ms
        self.window_size = window_size
        self.measurements: List[float] = []

    def record_response_time(self, duration_ms: float):
        """Enregistre un temps de reponse."""
        self.measurements.append(duration_ms)
        if len(self.measurements) > self.window_size:
            self.measurements = self.measurements[-self.window_size:]

    def get_timeout(self) -> int:
        """Calcule un timeout adaptatif base sur P95 + 50% de marge.

        Returns:
            Timeout en ms (minimum = base).
        """
        if not self.measurements:
            return self.base
        sorted_m = sorted(self.measurements)
        p95_idx = int(len(sorted_m) * 0.95)
        p95_idx = min(p95_idx, len(sorted_m) - 1)
        p95 = sorted_m[p95_idx]
        return max(self.base, int(p95 * 1.5))

    @property
    def avg_ms(self) -> float:
        if not self.measurements:
            return 0
        return sum(self.measurements) / len(self.measurements)


# ─────────────────────────────────────────────────────────
# #12 - Recovery apres crash navigateur
# ─────────────────────────────────────────────────────────

class CheckoutState:
    """Sauvegarde l'etat du checkout pour recovery apres crash."""

    def __init__(self):
        self.current_phase: int = 0
        self.completed_fields: List[str] = []
        self.cookies: List[Dict] = []
        self.last_url: str = ""
        self.cart_confirmed: bool = False
        self.timestamp: float = 0

    def save(self, path: str):
        """Sauvegarde l'etat dans un fichier JSON."""
        self.timestamp = time.time()
        data = {
            "current_phase": self.current_phase,
            "completed_fields": self.completed_fields,
            "cookies": self.cookies,
            "last_url": self.last_url,
            "cart_confirmed": self.cart_confirmed,
            "timestamp": self.timestamp,
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def load(self, path: str) -> bool:
        """Charge l'etat depuis un fichier JSON.

        Returns:
            True si le chargement a reussi.
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.current_phase = data.get("current_phase", 0)
            self.completed_fields = data.get("completed_fields", [])
            self.cookies = data.get("cookies", [])
            self.last_url = data.get("last_url", "")
            self.cart_confirmed = data.get("cart_confirmed", False)
            self.timestamp = data.get("timestamp", 0)
            return True
        except Exception:
            return False

    def is_field_completed(self, field_name: str) -> bool:
        return field_name in self.completed_fields

    def mark_field_completed(self, field_name: str):
        if field_name not in self.completed_fields:
            self.completed_fields.append(field_name)

    def update_from_page(self, page, phase_idx: int):
        """Met a jour l'etat depuis la page courante."""
        try:
            self.last_url = page.url or ""
            self.current_phase = phase_idx
            self.cookies = page.context.cookies()
        except Exception:
            pass


# ─────────────────────────────────────────────────────────
# #28 - Cookie consent mid-checkout
# ─────────────────────────────────────────────────────────

COOKIE_CONSENT_SELECTORS = {
    "onetrust": {
        "banner": "#onetrust-banner-sdk",
        "accept": "#onetrust-accept-btn-handler",
    },
    "cookiebot": {
        "banner": "#CybotCookiebotDialog",
        "accept": "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll",
    },
    "didomi": {
        "banner": "#didomi-popup",
        "accept": "#didomi-notice-agree-button",
    },
    "axeptio": {
        "banner": ".axeptio_widget",
        "accept": "[data-accept-all]",
    },
    "tarteaucitron": {
        "banner": "#tarteaucitronRoot",
        "accept": "#tarteaucitronAllAllowed",
    },
    "generic": {
        "banner": "[class*='cookie-banner'], [class*='cookie-consent'], [id*='cookie-consent']",
        "accept": "[class*='cookie-accept'], [class*='accept-all'], button[class*='agree']",
    },
}


def dismiss_cookie_consent(page, logger=None) -> bool:
    """Detecte et ferme les bandeaux cookies.

    Returns:
        True si un bandeau a ete ferme.
    """
    for provider, selectors in COOKIE_CONSENT_SELECTORS.items():
        try:
            banner_sels = selectors["banner"].split(", ")
            for banner_sel in banner_sels:
                banner = page.query_selector(banner_sel.strip())
                if banner and banner.is_visible():
                    accept_sels = selectors["accept"].split(", ")
                    for accept_sel in accept_sels:
                        accept_btn = page.query_selector(accept_sel.strip())
                        if accept_btn and accept_btn.is_visible():
                            if logger:
                                logger.write("COOKIE", f"Bandeau {provider} detecte, fermeture", "CYAN")
                            time.sleep(random.uniform(0.3, 0.8))
                            accept_btn.click(timeout=2000)
                            time.sleep(0.5)
                            return True
        except Exception:
            continue
    return False
