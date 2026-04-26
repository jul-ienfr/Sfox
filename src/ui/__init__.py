#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module UI - Affichage et formatage pour la console.

Exports publics:
    - Colors: Classe de couleurs ANSI
    - visible_len, pad_visible: Utilitaires de formatage tableau
    - print_header, print_separator: En-têtes et séparateurs
    - display_profiles: Affichage du tableau des profils
"""

from .colors import Colors
from .table import visible_len, pad_visible, _visible_len, _pad_visible
from .profile_formatter import (
    print_header,
    print_separator,
    display_profiles,
)

__all__ = [
    # Couleurs
    "Colors",
    # Formatage tableau
    "visible_len",
    "pad_visible",
    "_visible_len",  # Alias compatibilité
    "_pad_visible",  # Alias compatibilité
    # Affichage
    "print_header",
    "print_separator",
    "display_profiles",
]
