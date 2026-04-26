#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Anti-Fraud Adaptation Module (P2 item #66)
Adapte le comportement du checkout selon les systemes anti-fraud detectes.
"""

import random
import logging
from typing import Dict, Any, List

_logger = logging.getLogger("checkout.antifraud")

# Adaptations de comportement par systeme anti-fraud
ANTI_FRAUD_ADAPTATIONS = {
    "riskified": {
        "min_session_duration_s": 30,
        "mouse_movements_before_checkout": 10,
        "scroll_pattern": True,
        "typing_speed": "human_slow",
        "avoid_copy_paste": True,
    },
    "signifyd": {
        "min_session_duration_s": 20,
        "avoid_multiple_cards_same_session": True,
        "require_consistent_geo": True,
    },
    "sift": {
        "min_time_on_page_s": 15,
        "simulate_product_browsing": True,
        "mouse_movements_before_checkout": 15,
    },
    "kount": {
        "min_session_duration_s": 25,
        "avoid_fast_typing": True,
    },
    "forter": {
        "min_session_duration_s": 30,
        "mouse_movements_before_checkout": 20,
        "typing_speed": "human_variable",
        "simulate_reading_time": True,
    },
}


def adapt_behavior_for_antifraud(
    config: Dict[str, Any],
    antifraud_systems: List[str],
    logger=None,
) -> Dict[str, Any]:
    """Adapte les parametres de comportement selon les systemes anti-fraud detectes.

    Args:
        config: Configuration du checkout (sera modifiee in-place).
        antifraud_systems: Liste des systemes detectes (ex: ["riskified", "sift"]).
        logger: Logger optionnel.

    Returns:
        Config modifiee.
    """
    if not antifraud_systems:
        return config

    adaptations: Dict[str, Any] = {}
    for system in antifraud_systems:
        system_config = ANTI_FRAUD_ADAPTATIONS.get(system.lower(), {})
        for key, value in system_config.items():
            if key in adaptations:
                if isinstance(value, (int, float)):
                    adaptations[key] = max(adaptations[key], value)
                elif isinstance(value, bool):
                    adaptations[key] = adaptations[key] or value
                else:
                    adaptations[key] = value
            else:
                adaptations[key] = value

    # Appliquer au config
    human = config.setdefault("human_behavior", {})
    if adaptations.get("typing_speed") in ("human_slow", "human_variable"):
        human["typing_delay_min"] = max(human.get("typing_delay_min", 30), 60)
        human["typing_delay_max"] = max(human.get("typing_delay_max", 80), 180)
    if adaptations.get("avoid_fast_typing"):
        human["typing_delay_min"] = max(human.get("typing_delay_min", 30), 50)
    if adaptations.get("min_session_duration_s"):
        config.setdefault("execution_settings", {})["min_session_duration_s"] = adaptations["min_session_duration_s"]
    if adaptations.get("mouse_movements_before_checkout"):
        config["_antifraud_mouse_moves"] = adaptations["mouse_movements_before_checkout"]

    if logger:
        logger.write("ANTIFRAUD", f"Comportement adapte pour: {', '.join(antifraud_systems)}", "CYAN")
    return config


def simulate_human_browsing(page, config: Dict[str, Any], logger=None):
    """Simule un comportement humain avant le checkout (anti-fraud).

    Genere des mouvements de souris et scrolls realistes.
    """
    moves = config.get("_antifraud_mouse_moves", 0)
    if moves <= 0:
        return

    if logger:
        logger.write("ANTIFRAUD", f"Simulation comportement humain ({moves} mouvements)...", "CYAN")

    for i in range(moves):
        try:
            page.mouse.move(
                random.randint(100, 1200),
                random.randint(100, 700),
                steps=random.randint(3, 8),
            )
            page.wait_for_timeout(random.randint(200, 800))
            if i % 3 == 0:
                page.evaluate(f"window.scrollBy(0, {random.randint(-100, 200)})")
                page.wait_for_timeout(random.randint(500, 1500))
        except Exception:
            break
