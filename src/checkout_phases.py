#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Structure des phases et étapes d'injection (config JSON).
Fonctions pures : prennent config (et paramètres simples), retournent données dérivées.
Utilisé par engine.py pour ordre des phases, étapes par phase, skip, méthodes checkout/livraison/paiement.
"""

from typing import Dict, Any, List, Set, Optional, Tuple


def get_phases_order(config: Dict[str, Any]) -> List[str]:
    """Retourne la liste ordonnée des noms de phases (ex. phase_0_cart, phase_1_info, ...)."""
    return config.get("phases_order", [])


def get_phase_steps(config: Dict[str, Any], phase_name: str) -> List[str]:
    """Retourne la liste des noms d'étapes (selectors) pour une phase donnée."""
    injection_phases = config.get("injection_phases", {})
    phase_data = injection_phases.get(phase_name, [])
    # Support dict format: {"_comment": "...", "steps": [...]}
    if isinstance(phase_data, dict):
        return phase_data.get("steps", [])
    return phase_data


def get_cart_phase_info(config: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Retourne (nom_phase_cart, add_to_cart_step, proceed_to_checkout_step).
    Si pas de phase "cart", retourne (None, None, None).
    """
    phases_order = get_phases_order(config)
    cart_phase_name = next((p for p in phases_order if p and "cart" in p.lower()), None)
    if not cart_phase_name:
        return (None, None, None)
    steps = get_phase_steps(config, cart_phase_name)
    add_step = steps[0] if steps else None
    proceed_step = steps[1] if len(steps) > 1 else None
    return (cart_phase_name, add_step, proceed_step)


def get_phases_to_skip(config: Dict[str, Any]) -> Set[str]:
    """Retourne l'ensemble des noms de phases à sauter (selon checkout_method_preference)."""
    checkout_pref = config.get("settings", {}).get("checkout_method_preference")
    if not checkout_pref:
        return set()
    method_config = config.get("checkout_methods", {}).get(checkout_pref, {})
    skip_list = method_config.get("skip_phases", [])
    return set(skip_list)


def should_skip_cart_phase(
    phase: str,
    cart_phase_name: Optional[str],
    urls_count: int,
    cart_already_handled: bool,
) -> bool:
    """True si la phase courante est la phase panier et qu'elle a déjà été gérée (multi-URL ou smart_cart)."""
    if not cart_phase_name or phase != cart_phase_name:
        return False
    return urls_count > 1 or cart_already_handled


def get_checkout_method_for_phase(config: Dict[str, Any], phase: str) -> Optional[Dict[str, Any]]:
    """Retourne la config de la méthode de checkout (ex. guest, shop_pay) si elle cible cette phase, sinon None."""
    checkout_pref = config.get("settings", {}).get("checkout_method_preference")
    if not checkout_pref:
        return None
    method = config.get("checkout_methods", {}).get(checkout_pref)
    if not method or method.get("target_phase") != phase:
        return None
    return method


def get_shipping_method_for_phase(config: Dict[str, Any], phase: str) -> Optional[Dict[str, Any]]:
    """Retourne la config de la méthode de livraison si elle cible cette phase, sinon None."""
    shipping_pref = config.get("settings", {}).get("shipping_method_preference")
    if not shipping_pref:
        return None
    method = config.get("shipping_methods", {}).get(shipping_pref)
    if not method or method.get("target_phase") != phase:
        return None
    return method


def get_payment_method_for_phase(config: Dict[str, Any], phase: str) -> Optional[Dict[str, Any]]:
    """Retourne la config de la méthode de paiement si elle cible cette phase, sinon None."""
    payment_pref = config.get("settings", {}).get("payment_method_preference")
    if not payment_pref:
        return None
    method = config.get("payment_methods", {}).get(payment_pref)
    if not method or method.get("target_phase") != phase:
        return None
    return method


def is_payment_click_only(config: Dict[str, Any], payment_method: Dict[str, Any]) -> bool:
    """True si la méthode de paiement ne contient que des étapes bouton (clics)."""
    sel = config.get("selectors", {})
    steps = payment_method.get("steps", [])
    if not steps:
        return False
    return all(
        "button" in step or sel.get(step, {}).get("interaction") == "button"
        for step in steps
    )
