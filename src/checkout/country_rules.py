#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Country-Specific Checkout Rules (P2 item #67)
Regles et formats specifiques par pays pour le checkout.
"""

import re
import logging
from typing import Dict, Any, Optional

_logger = logging.getLogger("checkout.country_rules")

COUNTRY_CHECKOUT_RULES: Dict[str, Dict[str, Any]] = {
    "FR": {
        "phone_format": r"^(\+33|0)[1-9]\d{8}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city"],
        "has_region": False,
        "state_required": False,
    },
    "US": {
        "phone_format": r"^\+?1?\d{10}$",
        "zip_format": r"^\d{5}(-\d{4})?$",
        "address_order": ["street", "city", "state", "zip"],
        "has_region": True,
        "state_type": "dropdown",
        "state_required": True,
    },
    "GB": {
        "phone_format": r"^(\+44|0)\d{10}$",
        "zip_format": r"^[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}$",
        "address_order": ["street", "city", "county", "postcode"],
        "has_region": True,
        "state_type": "text",
        "county_required": True,
    },
    "DE": {
        "phone_format": r"^(\+49|0)\d{6,14}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city"],
        "has_region": False,
        "vat_field": True,
    },
    "NL": {
        "phone_format": r"^(\+31|0)\d{9}$",
        "zip_format": r"^\d{4}\s?[A-Z]{2}$",
        "address_order": ["street", "house_number", "zip", "city"],
        "has_house_number": True,
    },
    "TR": {
        "phone_format": r"^(\+90|0)\d{10}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "district", "city", "zip"],
        "has_district": True,
        "tc_kimlik": True,
        "city_dropdown": True,
    },
    "BE": {
        "phone_format": r"^(\+32|0)\d{8,9}$",
        "zip_format": r"^\d{4}$",
        "address_order": ["street", "zip", "city"],
        "bilingual": True,
    },
    "IT": {
        "phone_format": r"^(\+39|0)\d{6,12}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city", "province"],
        "province_required": True,
        "codice_fiscale": True,
    },
    "ES": {
        "phone_format": r"^(\+34)\d{9}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city", "province"],
        "province_required": True,
    },
    "CH": {
        "phone_format": r"^(\+41|0)\d{9}$",
        "zip_format": r"^\d{4}$",
        "address_order": ["street", "zip", "city"],
        "multilingual": True,
    },
    "AT": {
        "phone_format": r"^(\+43|0)\d{4,13}$",
        "zip_format": r"^\d{4}$",
        "address_order": ["street", "zip", "city"],
    },
    "CA": {
        "phone_format": r"^\+?1?\d{10}$",
        "zip_format": r"^[A-Z]\d[A-Z]\s?\d[A-Z]\d$",
        "address_order": ["street", "city", "province", "zip"],
        "has_region": True,
        "state_type": "dropdown",
        "state_required": True,
    },
    "AU": {
        "phone_format": r"^(\+61|0)\d{9}$",
        "zip_format": r"^\d{4}$",
        "address_order": ["street", "city", "state", "zip"],
        "has_region": True,
        "state_type": "dropdown",
        "state_required": True,
    },
}

# Normaliseurs de telephone par pays
_PHONE_NORMALIZERS = {
    "FR": lambda p: "+33" + re.sub(r"^0", "", re.sub(r"^\+33", "", p.strip())),
    "US": lambda p: "+1" + re.sub(r"\D", "", p)[-10:],
    "GB": lambda p: "+44" + re.sub(r"^0", "", re.sub(r"^\+44", "", p.strip())),
    "DE": lambda p: "+49" + re.sub(r"^0", "", re.sub(r"^\+49", "", p.strip())),
    "NL": lambda p: "+31" + re.sub(r"^0", "", re.sub(r"^\+31", "", p.strip())),
    "TR": lambda p: "+90" + re.sub(r"^0", "", re.sub(r"^\+90", "", p.strip())),
    "BE": lambda p: "+32" + re.sub(r"^0", "", re.sub(r"^\+32", "", p.strip())),
    "IT": lambda p: "+39" + re.sub(r"^0", "", re.sub(r"^\+39", "", p.strip())),
    "ES": lambda p: "+34" + re.sub(r"^\+34", "", p.strip()),
    "CH": lambda p: "+41" + re.sub(r"^0", "", re.sub(r"^\+41", "", p.strip())),
    "CA": lambda p: "+1" + re.sub(r"\D", "", p)[-10:],
    "AU": lambda p: "+61" + re.sub(r"^0", "", re.sub(r"^\+61", "", p.strip())),
}


def get_country_rules(country_code: str) -> Dict[str, Any]:
    """Retourne les regles checkout specifiques au pays.

    Args:
        country_code: Code ISO 2 lettres (ex: "FR", "US").

    Returns:
        Regles pour ce pays ou dict vide.
    """
    return COUNTRY_CHECKOUT_RULES.get(country_code.upper(), {})


def normalize_phone_for_country(phone: str, country_code: str) -> str:
    """Normalise un numero de telephone selon le format du pays.

    Args:
        phone: Numero brut.
        country_code: Code ISO 2 lettres.

    Returns:
        Numero normalise avec indicatif.
    """
    if not phone:
        return phone
    normalizer = _PHONE_NORMALIZERS.get(country_code.upper())
    if normalizer:
        try:
            return normalizer(phone)
        except Exception:
            pass
    return phone


def validate_zip_for_country(zip_code: str, country_code: str) -> bool:
    """Valide un code postal selon le format du pays.

    Args:
        zip_code: Code postal a valider.
        country_code: Code ISO 2 lettres.

    Returns:
        True si le format est valide (ou si pas de regle).
    """
    rules = get_country_rules(country_code)
    pattern = rules.get("zip_format")
    if not pattern:
        return True
    return bool(re.match(pattern, zip_code.strip(), re.IGNORECASE))


def validate_phone_for_country(phone: str, country_code: str) -> bool:
    """Valide un numero de telephone selon le format du pays.

    Args:
        phone: Numero a valider.
        country_code: Code ISO 2 lettres.

    Returns:
        True si le format est valide (ou si pas de regle).
    """
    rules = get_country_rules(country_code)
    pattern = rules.get("phone_format")
    if not pattern:
        return True
    return bool(re.match(pattern, phone.strip()))


def country_requires_state(country_code: str) -> bool:
    """Verifie si le pays necessite un champ etat/province."""
    rules = get_country_rules(country_code)
    return rules.get("state_required", False)


def country_state_type(country_code: str) -> str:
    """Retourne le type de champ etat (dropdown ou text)."""
    rules = get_country_rules(country_code)
    return rules.get("state_type", "text")


# ─────────────────────────────────────────────────────────
# #21 - Detect selected country from page
# ─────────────────────────────────────────────────────────

# Selecteurs courants pour les dropdowns pays
_COUNTRY_SELECT_SELECTORS = [
    "select[name*='country']",
    "select[id*='country']",
    "select[name*='pays']",
    "select[name*='billing_country']",
    "select[name*='shipping_country']",
    "#billing_country",
    "#shipping_country",
    "select[data-field='country']",
    "select.country-select",
]

# Mapping noms de pays -> codes ISO
_COUNTRY_NAME_TO_CODE = {
    "france": "FR", "united states": "US", "usa": "US",
    "united kingdom": "GB", "uk": "GB", "germany": "DE",
    "deutschland": "DE", "netherlands": "NL", "nederland": "NL",
    "turkey": "TR", "türkiye": "TR", "belgium": "BE",
    "belgique": "BE", "italy": "IT", "italia": "IT",
    "spain": "ES", "españa": "ES", "switzerland": "CH",
    "suisse": "CH", "schweiz": "CH", "austria": "AT",
    "österreich": "AT", "canada": "CA", "australia": "AU",
}


def detect_selected_country(page) -> str:
    """Detecte le pays selectionne dans le formulaire de checkout.

    Cherche les selects de pays et lit la valeur selectionnee.

    Args:
        page: Page Playwright.

    Returns:
        Code ISO 2 lettres ou chaine vide si non detecte.
    """
    for sel in _COUNTRY_SELECT_SELECTORS:
        try:
            value = page.evaluate(f"""() => {{
                const el = document.querySelector("{sel}");
                if (!el) return null;
                return el.value || el.options?.[el.selectedIndex]?.text || null;
            }}""")
            if value:
                val = value.strip().upper()
                # Deja un code ISO 2 lettres ?
                if len(val) == 2 and val in COUNTRY_CHECKOUT_RULES:
                    return val
                # Nom complet -> code
                code = _COUNTRY_NAME_TO_CODE.get(value.strip().lower())
                if code:
                    return code
        except Exception:
            continue
    return ""
