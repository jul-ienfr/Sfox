#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Phase Informations Client

Ce module gère la phase de saisie des informations client:
- Remplissage des champs (nom, email, adresse, téléphone, etc.)
- Gestion des champs conditionnels (entreprise, TVA)
- Sélection du pays/région
- Validation des champs
- Gestion des erreurs de formulaire

NOTE: Les fonctions principales sont encore dans injection_engine.py.
      Ce module sera enrichi progressivement lors de la migration.
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass


@dataclass
class FieldDefinition:
    """Définition d'un champ de formulaire."""
    name: str
    selector: str
    field_type: str = "text"  # text, email, phone, select, checkbox, radio
    required: bool = True
    value_key: str = ""  # Clé dans les données du profil
    validation_pattern: Optional[str] = None
    max_length: Optional[int] = None
    
    def __post_init__(self):
        if not self.value_key:
            self.value_key = self.name


@dataclass
class InfoPhaseContext:
    """Contexte pour l'exécution de la phase info."""
    identity: Dict[str, Any]
    payment: Dict[str, Any] = field(default_factory=dict)
    country_codes: Dict[str, str] = field(default_factory=dict)
    entity_type: str = "perso"  # perso ou pro
    is_mobile: bool = False
    
    def get_value(self, key: str, default: Any = "") -> Any:
        """Récupère une valeur depuis identity ou payment."""
        if key in self.identity:
            return self.identity[key]
        if key in self.payment:
            return self.payment[key]
        return default
    
    @property
    def is_pro(self) -> bool:
        """Vérifie si c'est un profil pro/entreprise."""
        return self.entity_type.lower() in ("pro", "company", "business")


def get_info_phase_steps(config: Dict[str, Any], phase_name: str) -> List[str]:
    """
    Récupère les étapes de la phase info depuis la config.
    
    Args:
        config: Configuration du site
        phase_name: Nom de la phase (ex: "phase_2", "info")
        
    Returns:
        Liste des noms d'étapes
    """
    phases = config.get("checkout_phases", {})
    phase_data = phases.get(phase_name, {})
    return phase_data.get("steps", [])


def get_field_mapping(config: Dict[str, Any]) -> Dict[str, str]:
    """
    Construit le mapping champ -> valeur du profil.
    
    Args:
        config: Configuration du site
        
    Returns:
        Dict avec le mapping (nom_champ -> clé_profil)
    """
    # Mapping par défaut
    default_mapping = {
        "first_name": "first_name",
        "last_name": "last_name",
        "email": "email",
        "phone": "phone",
        "address": "address",
        "address_line_1": "address",
        "address_line_2": "address2",
        "city": "city",
        "state": "state",
        "province": "state",
        "region": "state",
        "zip_code": "zip_code",
        "postal_code": "zip_code",
        "country": "country",
        "company": "company_name",
        "company_name": "company_name",
        "tax_number": "tax_number",
        "vat_number": "vat_number",
    }
    
    # Surcharges depuis la config
    custom_mapping = config.get("field_mapping", {})
    
    return {**default_mapping, **custom_mapping}


def prepare_field_value(
    field_name: str,
    raw_value: Any,
    field_def: Dict[str, Any],
    context: InfoPhaseContext
) -> str:
    """
    Prépare la valeur d'un champ pour l'injection.
    
    Args:
        field_name: Nom du champ
        raw_value: Valeur brute depuis le profil
        field_def: Définition du champ (sélecteur config)
        context: Contexte d'exécution
        
    Returns:
        Valeur formatée prête à être injectée
    """
    if raw_value is None:
        return ""
    
    value = str(raw_value)
    
    # Appliquer les transformations selon le type
    field_type = field_def.get("type", "text")
    
    if field_type == "phone":
        # Nettoyer le numéro (garder + et chiffres)
        value = ''.join(c for c in value if c.isdigit() or c == '+')
        
        # Ajouter l'indicatif si manquant et pays connu
        if not value.startswith('+'):
            country = context.identity.get("country", "FR")
            dial_codes = {
                "FR": "+33", "US": "+1", "GB": "+44", "DE": "+49",
                "ES": "+34", "IT": "+39", "TR": "+90", "BE": "+32",
            }
            prefix = dial_codes.get(country, "")
            if prefix and value.startswith("0"):
                value = prefix + value[1:]
    
    elif field_type == "email":
        value = value.lower().strip()
    
    elif field_type == "zip_code":
        # Garder uniquement les caractères alphanumériques et espaces
        value = ''.join(c for c in value if c.isalnum() or c == ' ')
    
    # Appliquer max_length si défini
    max_len = field_def.get("max_length")
    if max_len and len(value) > max_len:
        value = value[:max_len]
    
    # Templates {first_name} {last_name}
    if '{' in value and '}' in value:
        for key, val in context.identity.items():
            value = value.replace(f'{{{key}}}', str(val or ''))
    
    return value


def validate_field_value(
    field_name: str,
    value: str,
    field_def: Dict[str, Any]
) -> Tuple[bool, Optional[str]]:
    """
    Valide une valeur de champ.
    
    Args:
        field_name: Nom du champ
        value: Valeur à valider
        field_def: Définition du champ
        
    Returns:
        Tuple (is_valid, error_message)
    """
    import re
    
    # Champ requis vide
    if field_def.get("required", True) and not value.strip():
        return (False, f"Champ {field_name} requis mais vide")
    
    # Pattern de validation
    pattern = field_def.get("validation_pattern")
    if pattern and value:
        if not re.match(pattern, value):
            return (False, f"Champ {field_name} ne correspond pas au pattern attendu")
    
    # Validations spécifiques par type
    field_type = field_def.get("type", "text")
    
    if field_type == "email" and value:
        if '@' not in value or '.' not in value.split('@')[-1]:
            return (False, f"Email invalide: {value}")
    
    elif field_type == "phone" and value:
        digits = ''.join(c for c in value if c.isdigit())
        if len(digits) < 8:
            return (False, f"Numéro de téléphone trop court: {value}")
    
    return (True, None)


def get_conditional_fields(
    config: Dict[str, Any],
    context: InfoPhaseContext
) -> List[str]:
    """
    Détermine les champs conditionnels à afficher/remplir.
    
    Args:
        config: Configuration du site
        context: Contexte avec les infos profil
        
    Returns:
        Liste des champs conditionnels à inclure
    """
    conditional = []
    
    # Champs pro/entreprise
    if context.is_pro:
        pro_fields = config.get("pro_fields", [
            "company_name",
            "tax_number",
            "vat_number",
            "tax_office",
        ])
        conditional.extend(pro_fields)
    
    # Champs selon le pays
    country = context.identity.get("country", "FR")
    country_fields = config.get("country_specific_fields", {}).get(country, [])
    conditional.extend(country_fields)
    
    return conditional


def should_show_field(
    field_name: str,
    field_def: Dict[str, Any],
    context: InfoPhaseContext
) -> bool:
    """
    Détermine si un champ doit être affiché/rempli.
    
    Args:
        field_name: Nom du champ
        field_def: Définition du champ
        context: Contexte d'exécution
        
    Returns:
        True si le champ doit être rempli
    """
    # Champs toujours affichés
    if field_def.get("always_show", False):
        return True
    
    # Condition "only_if_pro"
    if field_def.get("only_if_pro", False):
        return context.is_pro
    
    # Condition "only_if_country"
    allowed_countries = field_def.get("only_if_country", [])
    if allowed_countries:
        country = context.identity.get("country", "")
        return country in allowed_countries
    
    # Condition générique "show_if"
    show_if = field_def.get("show_if", {})
    if show_if:
        for key, expected in show_if.items():
            actual = context.get_value(key, "")
            if str(actual).lower() != str(expected).lower():
                return False
    
    return True


__all__ = [
    "FieldDefinition",
    "InfoPhaseContext",
    "get_info_phase_steps",
    "get_field_mapping",
    "prepare_field_value",
    "validate_field_value",
    "get_conditional_fields",
    "should_show_field",
]
