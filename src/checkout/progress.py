#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module de suivi de progression

Ce module contient les fonctions de tracking de progression des checkouts.
"""

import datetime
import threading

from addons_loader import emit_hook

# ========== CHECKOUT PROGRESS TRACKING ==========
_checkout_progress = {}
_progress_lock = threading.Lock()


def update_checkout_progress(checkout_id: str, step: str, progress: int, message: str = "") -> None:
    """
    Met à jour la progression d'un checkout.
    Cette fonction peut être appelée depuis n'importe quelle phase du checkout.
    
    Args:
        checkout_id: Identifiant unique du checkout (typiquement profile_name + timestamp)
        step: Nom de l'étape actuelle (ex: "loading", "login", "cart", "payment", "confirmation")
        progress: Pourcentage de progression (0-100)
        message: Message optionnel pour l'UI
    """
    with _progress_lock:
        _checkout_progress[checkout_id] = {
            "step": step,
            "progress": progress,
            "message": message,
            "updated_at": datetime.datetime.now().isoformat()
        }
    # Émettre un hook pour que le dashboard puisse être notifié
    emit_hook("checkout_progress", checkout_id=checkout_id, step=step, progress=progress, message=message)


def get_checkout_progress(checkout_id: str) -> dict:
    """Récupère la progression d'un checkout."""
    with _progress_lock:
        return _checkout_progress.get(checkout_id, {"step": "unknown", "progress": 0})


def clear_checkout_progress(checkout_id: str) -> None:
    """Efface la progression d'un checkout terminé."""
    with _progress_lock:
        _checkout_progress.pop(checkout_id, None)
