#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Field utilities partages entre hybrid_checkout et supervised_mode.

Extrait de supervised_mode.py pour eliminer la duplication.
"""

from typing import Dict, Any, Optional


# Mapping standardise des noms de champs vers leurs aliases
FIELD_VALUE_MAP = {
    "email": ["email"],
    "first_name": ["first_name", "firstname", "prenom"],
    "last_name": ["last_name", "lastname", "nom"],
    "address": ["address", "address_1", "street", "adresse"],
    "address_2": ["address_2", "address2", "complement"],
    "city": ["city", "ville"],
    "zip_code": ["zip_code", "zip", "postal_code", "code_postal"],
    "state": ["state", "province", "region"],
    "country": ["country", "pays"],
    "phone": ["phone", "telephone", "tel"],
    "company": ["company", "societe", "entreprise"],
    "card_number": ["card_number", "cc_number"],
    "card_name": ["card_name", "cc_name"],
    "expiry": ["expiry", "card_expiry", "cc_exp"],
    "expiry_month": ["expiry_month", "cc_exp_month"],
    "expiry_year": ["expiry_year", "cc_exp_year"],
    "cvv": ["cvv", "cvc", "cc_csc"],
}


def resolve_field_value(field_name: str, profile_data: Dict[str, Any]) -> Optional[str]:
    """Mappe un nom de champ standardise vers la valeur du profil.

    Args:
        field_name: Nom du champ (ex: "email", "first_name", "cc_number")
        profile_data: Dictionnaire du profil utilisateur

    Returns:
        La valeur correspondante ou None si introuvable.
    """
    if not field_name:
        return None

    # Recherche directe
    if field_name in profile_data:
        val = profile_data[field_name]
        if val:
            return str(val)

    # Recherche par aliases
    for standard, aliases in FIELD_VALUE_MAP.items():
        if field_name in aliases or field_name == standard:
            for alias in [standard] + aliases:
                if alias in profile_data and profile_data[alias]:
                    return str(profile_data[alias])

    # card_name special : first_name + last_name
    if field_name in ("card_name", "cc_name"):
        fn = profile_data.get("first_name", "")
        ln = profile_data.get("last_name", "")
        if fn or ln:
            return f"{fn} {ln}".strip()

    return None
