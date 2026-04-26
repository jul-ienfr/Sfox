#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Timing Module (P2 items)
Gestion des delais et budgets temps :
- #26 : HumanizedTiming - variation realiste des delais
- #49 : TimeoutBudget - budget temps global pour le checkout
"""

import time
import random
import logging
from typing import Dict, Any, Optional

_logger = logging.getLogger("checkout.timing")


# ─────────────────────────────────────────────────────────
# #26 - HumanizedTiming : variation realiste des delais
# ─────────────────────────────────────────────────────────

class HumanizedTiming:
    """Ajoute une variation humaine aux delais d'action."""

    def __init__(self, speed_profile: str = "moyen"):
        self.base_multiplier = {
            "rapide": 0.7, "moyen": 1.0, "lent": 1.5,
        }.get(speed_profile, 1.0)

    def wait(self, base_ms: float, variation_pct: float = 0.3) -> float:
        """Attente avec variation aleatoire.

        Returns:
            Delai en ms (minimum 50ms).
        """
        adjusted = base_ms * self.base_multiplier
        jitter = adjusted * random.uniform(-variation_pct, variation_pct)
        return max(50, adjusted + jitter)

    def inter_field_pause(self) -> float:
        """Pause entre deux champs (simule le regard qui cherche).

        Returns:
            Delai en ms.
        """
        return random.uniform(200, 800) * self.base_multiplier

    def inter_phase_pause(self) -> float:
        """Pause entre deux phases (simule la lecture/reflexion).

        Returns:
            Delai en ms.
        """
        return random.uniform(1500, 4000) * self.base_multiplier

    def thinking_pause(self) -> float:
        """Micro-pause aleatoire mid-saisie (simule l'hesitation).

        Returns:
            Delai en ms (0 si pas de pause).
        """
        if random.random() < 0.15:  # 15% de chance
            return random.uniform(500, 2000)
        return 0

    def should_scroll_before_fill(self) -> bool:
        """Simule un scroll naturel vers le champ."""
        return random.random() < 0.6  # 60% de chance


# ─────────────────────────────────────────────────────────
# #49 - TimeoutBudget : budget temps global pour le checkout
# ─────────────────────────────────────────────────────────

class TimeoutBudget:
    """Gere un budget temps global pour le checkout."""

    def __init__(self, total_seconds: int = 600):
        self.total = total_seconds
        self.start_time = time.time()
        self.phase_budgets: Dict[str, float] = {}

    @property
    def remaining(self) -> float:
        return max(0, self.total - self.elapsed)

    @property
    def elapsed(self) -> float:
        return time.time() - self.start_time

    def allocate_phase(self, phase_name: str, num_fields: int) -> float:
        """Alloue un budget a une phase en fonction du temps restant.

        Args:
            phase_name: Nom de la phase.
            num_fields: Nombre de champs dans la phase.

        Returns:
            Budget par champ en secondes.
        """
        # Reserver 30s pour le submit final
        available = self.remaining - 30
        if available <= 0:
            return 0
        per_field = available / max(num_fields, 1)
        # Minimum 3s par champ, maximum 15s
        budget = max(3, min(15, per_field))
        self.phase_budgets[phase_name] = budget
        return budget

    def get_field_timeout_ms(self, phase_name: str) -> int:
        """Retourne le timeout pour un champ (en ms) en fonction du budget restant."""
        budget = self.phase_budgets.get(phase_name, 5)
        # Reduire si le temps presse
        if self.remaining < 60:
            budget = min(budget, 3)  # Mode urgence : 3s max par champ
        return int(budget * 1000)

    def is_expired(self) -> bool:
        return self.remaining <= 0

    def should_skip_optional(self) -> bool:
        """Skipper les champs optionnels si le budget est serre."""
        return self.remaining < 120  # Moins de 2 minutes restantes
