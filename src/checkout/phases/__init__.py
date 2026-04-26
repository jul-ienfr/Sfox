#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Phases de Checkout

Ce package contient les modules pour chaque phase du checkout:
- cart: Phase panier (ajout au panier, gestion intelligente)
- info: Phase informations client (formulaire, validation)
- payment: Phase paiement (carte, iframes, 3DS)
- confirmation: Phase confirmation (détection, extraction)

NOTE: Ces modules contiennent la logique métier extraite progressivement
      depuis injection_engine.py. La migration se fait de manière incrémentale
      pour maintenir la compatibilité.
"""

# Phase panier
from .cart import (
    CartItem,
    CartState,
    get_cart_phase_info,
    should_skip_cart_phase,
    analyze_cart_state,
    compute_cart_diff,
    wait_for_cart_drawer,
)

# Phase informations client
from .info import (
    FieldDefinition,
    InfoPhaseContext,
    get_info_phase_steps,
    get_field_mapping,
    prepare_field_value,
    validate_field_value,
    get_conditional_fields,
    should_show_field,
)

# Phase paiement
from .payment import (
    PaymentMethod,
    PaymentProvider,
    CardInfo,
    PaymentContext,
    detect_payment_provider,
    get_payment_iframe_selector,
    get_payment_method_for_phase,
    prepare_card_fields,
    should_stop_for_test_mode,
    wait_for_payment_iframe,
    get_3ds_handler,
)

# Phase confirmation
from .confirmation import (
    OrderConfirmation,
    detect_confirmation_page,
    extract_order_number,
    extract_number_from_text,
    extract_total_amount,
    capture_confirmation,
    wait_for_confirmation,
    get_confirmation_phase_steps,
)

__all__ = [
    # Cart
    "CartItem",
    "CartState",
    "get_cart_phase_info",
    "should_skip_cart_phase",
    "analyze_cart_state",
    "compute_cart_diff",
    "wait_for_cart_drawer",
    # Info
    "FieldDefinition",
    "InfoPhaseContext",
    "get_info_phase_steps",
    "get_field_mapping",
    "prepare_field_value",
    "validate_field_value",
    "get_conditional_fields",
    "should_show_field",
    # Payment
    "PaymentMethod",
    "PaymentProvider",
    "CardInfo",
    "PaymentContext",
    "detect_payment_provider",
    "get_payment_iframe_selector",
    "get_payment_method_for_phase",
    "prepare_card_fields",
    "should_stop_for_test_mode",
    "wait_for_payment_iframe",
    "get_3ds_handler",
    # Confirmation
    "OrderConfirmation",
    "detect_confirmation_page",
    "extract_order_number",
    "extract_number_from_text",
    "extract_total_amount",
    "capture_confirmation",
    "wait_for_confirmation",
    "get_confirmation_phase_steps",
]
