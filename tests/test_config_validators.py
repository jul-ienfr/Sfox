"""
Tests parametrés pour les validateurs de config et les field patterns (task 7.8).

Teste :
1. validate_site_config() — cas d'erreur et cas valides (parametrize)
2. resolve_template() — substitution de variables
3. clean_digits() — nettoyage de chaînes
4. FIELD_MAPPING_PATTERNS — regex patterns pour les champs de formulaire
5. AUTOCOMPLETE_MAP — mapping attributs HTML autocomplete -> champs canoniques
"""

import re
import sys
from pathlib import Path
from typing import Dict, List, Any

import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


# ---------------------------------------------------------------------------
# Imports
# ---------------------------------------------------------------------------

try:
    from checkout_runner import validate_site_config, resolve_template, clean_digits
except ImportError:
    pytest.skip("checkout_runner not importable", allow_module_level=True)

try:
    from field_patterns import FIELD_MAPPING_PATTERNS, AUTOCOMPLETE_MAP
except ImportError:
    pytest.skip("field_patterns not importable", allow_module_level=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_valid_config(**overrides) -> Dict[str, Any]:
    """Retourne un config minimal valide avec overrides optionnels."""
    config = {
        "domains": ["example.com"],
        "phases_order": ["billing"],
        "injection_phases": {
            "billing": ["email", "first_name"]
        },
        "selectors": {
            "email": "#email",
            "first_name": "#fname"
        }
    }
    config.update(overrides)
    return config


# ---------------------------------------------------------------------------
# 1. validate_site_config — cas d'erreur (parametrize)
# ---------------------------------------------------------------------------

INVALID_CONFIG_CASES = [
    pytest.param(
        {},
        ["domains", "phases_order", "injection_phases", "selectors"],
        id="empty_config_all_required_missing"
    ),
    pytest.param(
        {"phases_order": ["billing"], "injection_phases": {"billing": []}, "selectors": {}},
        ["domains"],
        id="missing_only_domains"
    ),
    pytest.param(
        {"domains": ["x.com"], "injection_phases": {"billing": []}, "selectors": {}},
        ["phases_order"],
        id="missing_phases_order"
    ),
    pytest.param(
        {"domains": ["x.com"], "phases_order": ["billing"], "selectors": {}},
        ["injection_phases"],
        id="missing_injection_phases"
    ),
    pytest.param(
        {"domains": ["x.com"], "phases_order": ["billing"], "injection_phases": {}, "selectors": {}},
        ["billing"],  # phase dans phases_order mais absente de injection_phases
        id="phase_not_in_injection_phases"
    ),
    pytest.param(
        {
            "domains": ["x.com"],
            "phases_order": ["billing"],
            "injection_phases": {"billing": ["email"]},
            "selectors": {}  # email absent de selectors
        },
        ["email"],
        id="step_not_in_selectors"
    ),
]


@pytest.mark.parametrize("config,expected_error_keywords", INVALID_CONFIG_CASES)
@pytest.mark.unit
def test_validate_site_config_detects_errors(config, expected_error_keywords):
    """validate_site_config doit détecter les erreurs de structure."""
    errors = validate_site_config(config, "test_config")
    assert len(errors) > 0, f"Devrait avoir des erreurs pour: {config}"
    # Vérifier que chaque mot-clé attendu apparaît dans au moins un message d'erreur
    for keyword in expected_error_keywords:
        matching = [e for e in errors if keyword in e]
        assert matching, \
            f"Mot-clé '{keyword}' attendu dans les erreurs, messages: {errors}"


@pytest.mark.parametrize("selectors,checkboxes", [
    pytest.param({"email": "#e", "first_name": "#fn"}, {}, id="steps_in_selectors"),
    pytest.param({"email": "#e"}, {"first_name": "#fn"}, id="step_in_checkboxes"),
    pytest.param({"email": "#e", "first_name": "#fn"}, {"gdpr": "#gdpr"}, id="mixed"),
])
@pytest.mark.unit
def test_validate_site_config_valid_cases(selectors, checkboxes):
    """validate_site_config doit retourner 0 erreurs pour des configs valides."""
    config = {
        "domains": ["example.com"],
        "phases_order": ["billing"],
        "injection_phases": {"billing": list(selectors.keys()) + list(checkboxes.keys())},
        "selectors": selectors,
        "checkboxes": checkboxes,
    }
    errors = validate_site_config(config, "test_valid")
    assert errors == [], f"Aucune erreur attendue, obtenu: {errors}"


@pytest.mark.unit
def test_validate_site_config_returns_list():
    """validate_site_config doit toujours retourner une liste."""
    result = validate_site_config(_make_valid_config())
    assert isinstance(result, list)


@pytest.mark.unit
def test_validate_site_config_empty_phases_order():
    """phases_order vide est valide (aucune phase à vérifier)."""
    config = _make_valid_config(phases_order=[], injection_phases={})
    errors = validate_site_config(config)
    assert errors == []


# ---------------------------------------------------------------------------
# 2. resolve_template — substitution de variables
# ---------------------------------------------------------------------------

TEMPLATE_CASES = [
    pytest.param(
        "{first_name} {last_name}",
        {"first_name": "Jean", "last_name": "Dupont"},
        "Jean Dupont",
        id="full_name"
    ),
    pytest.param(
        "{email}",
        {"email": "test@example.com"},
        "test@example.com",
        id="single_field"
    ),
    pytest.param(
        "No variables here",
        {"key": "value"},
        "No variables here",
        id="no_variables"
    ),
    pytest.param(
        "{a} et {b} et {a}",
        {"a": "X", "b": "Y"},
        "X et Y et X",
        id="repeated_variable"
    ),
    pytest.param(
        "{unknown}",
        {"known": "value"},
        "{unknown}",
        id="unknown_variable_kept"
    ),
    pytest.param(
        "",
        {"key": "value"},
        "",
        id="empty_template"
    ),
]


@pytest.mark.parametrize("template,data,expected", TEMPLATE_CASES)
@pytest.mark.unit
def test_resolve_template(template, data, expected):
    result = resolve_template(template, data)
    assert result == expected


# ---------------------------------------------------------------------------
# 3. clean_digits — nettoyage de chaînes
# ---------------------------------------------------------------------------

CLEAN_DIGITS_CASES = [
    pytest.param("4111111111111111", "4111111111111111", id="pure_digits"),
    pytest.param("4111 1111 1111 1111", "4111111111111111", id="spaces"),
    pytest.param("4111-1111-1111-1111", "4111111111111111", id="dashes"),
    pytest.param("(06) 12-34-56-78", "0612345678", id="phone_formatted"),
    pytest.param("", "", id="empty_string"),
    pytest.param("abc", "", id="no_digits"),
    pytest.param("abc123def456", "123456", id="mixed_letters_digits"),
    pytest.param(42, "42", id="integer_input"),
    pytest.param(None, "", id="none_input"),
]


@pytest.mark.parametrize("value,expected", CLEAN_DIGITS_CASES)
@pytest.mark.unit
def test_clean_digits(value, expected):
    result = clean_digits(value)
    assert result == expected


# ---------------------------------------------------------------------------
# 4. FIELD_MAPPING_PATTERNS — regex patterns pour champs de formulaire
# ---------------------------------------------------------------------------

PATTERN_MATCH_CASES = [
    # (field_name, input_string, should_match)
    pytest.param("email", "email", True, id="email_direct"),
    pytest.param("email", "e-mail", True, id="email_hyphen"),
    pytest.param("email", "courriel", True, id="email_french"),
    pytest.param("first_name", "prenom", True, id="firstname_french_no_accent"),
    pytest.param("first_name", "firstname", True, id="firstname_english"),
    pytest.param("first_name", "vorname", True, id="firstname_german"),
    pytest.param("last_name", "lastname", True, id="lastname_english"),
    pytest.param("last_name", "nom", True, id="lastname_french"),
    pytest.param("last_name", "nachname", True, id="lastname_german"),
    pytest.param("address", "address", True, id="address_english"),
    pytest.param("address", "street", True, id="address_street"),
    pytest.param("zip_code", "zipcode", True, id="zip_english"),
    pytest.param("zip_code", "postal", True, id="zip_postal"),
    pytest.param("zip_code", "plz", True, id="zip_german"),
    pytest.param("city", "city", True, id="city_english"),
    pytest.param("city", "ville", True, id="city_french"),
    pytest.param("phone", "phone", True, id="phone_english"),
    pytest.param("phone", "mobile", True, id="phone_mobile"),
    pytest.param("phone", "gsm", True, id="phone_gsm"),
    pytest.param("card_number", "cardnumber", True, id="card_number_nospace"),
    pytest.param("card_number", "card-number", True, id="card_number_hyphen"),
    pytest.param("cvv", "cvv", True, id="cvv_direct"),
    pytest.param("expiry", "expiry", True, id="expiry_direct"),
    pytest.param("expiry", "exp-date", True, id="expiry_hyphen"),
    # Cas où ça ne doit PAS matcher
    pytest.param("email", "username", False, id="no_match_username_for_email"),
    pytest.param("card_number", "phone", False, id="no_match_phone_for_card"),
]


@pytest.mark.parametrize("field_name,input_str,should_match", PATTERN_MATCH_CASES)
@pytest.mark.unit
def test_field_mapping_patterns(field_name, input_str, should_match):
    """FIELD_MAPPING_PATTERNS doit matcher/rejeter les entrées attendues."""
    patterns = FIELD_MAPPING_PATTERNS.get(field_name, [])
    assert patterns, f"Aucun pattern pour le champ '{field_name}'"
    matched = any(re.search(p, input_str, re.IGNORECASE) for p in patterns)
    if should_match:
        assert matched, \
            f"'{input_str}' devrait matcher le champ '{field_name}' (patterns: {patterns})"
    else:
        assert not matched, \
            f"'{input_str}' ne devrait pas matcher le champ '{field_name}' (patterns: {patterns})"


# ---------------------------------------------------------------------------
# 5. AUTOCOMPLETE_MAP — mapping HTML autocomplete -> champs canoniques
# ---------------------------------------------------------------------------

AUTOCOMPLETE_CASES = [
    pytest.param("email", "email", id="email"),
    pytest.param("given-name", "first_name", id="given_name"),
    pytest.param("family-name", "last_name", id="family_name"),
    pytest.param("address-line1", "address", id="address_line1"),
    pytest.param("postal-code", "zip_code", id="postal_code"),
    pytest.param("address-level2", "city", id="city"),
    pytest.param("country", "country", id="country"),
    pytest.param("tel", "phone", id="tel"),
    pytest.param("cc-number", "card_number", id="cc_number"),
    pytest.param("cc-name", "card_name", id="cc_name"),
    pytest.param("cc-exp", "expiry", id="cc_exp"),
    pytest.param("cc-csc", "cvv", id="cc_csc"),
]


@pytest.mark.parametrize("autocomplete_attr,expected_field", AUTOCOMPLETE_CASES)
@pytest.mark.unit
def test_autocomplete_map(autocomplete_attr, expected_field):
    """AUTOCOMPLETE_MAP doit mapper les attributs HTML autocomplete vers les champs canoniques."""
    assert autocomplete_attr in AUTOCOMPLETE_MAP, \
        f"Attribut autocomplete '{autocomplete_attr}' absent de AUTOCOMPLETE_MAP"
    assert AUTOCOMPLETE_MAP[autocomplete_attr] == expected_field, \
        f"AUTOCOMPLETE_MAP['{autocomplete_attr}'] = '{AUTOCOMPLETE_MAP[autocomplete_attr]}', attendu '{expected_field}'"


@pytest.mark.unit
def test_autocomplete_map_no_unknown_fields():
    """Tous les champs dans AUTOCOMPLETE_MAP doivent être dans FIELD_MAPPING_PATTERNS ou connus."""
    known_fields = set(FIELD_MAPPING_PATTERNS.keys()) | {
        "full_name", "company", "password", "expiry_month", "expiry_year"
    }
    for attr, field in AUTOCOMPLETE_MAP.items():
        assert field in known_fields, \
            f"Champ '{field}' (depuis autocomplete '{attr}') inconnu dans FIELD_MAPPING_PATTERNS"
