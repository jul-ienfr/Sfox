#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utilitaires de formatage de tableaux.
Gestion de la longueur visible et du padding.
"""

import re

# OPTIMISATION: Regex pré-compilée pour enlever les codes ANSI
_ANSI_ESCAPE_PATTERN = re.compile(r"\033\[[0-9;]*m")


def visible_len(s: str) -> int:
    """
    Calcule la longueur visible d'une chaîne (sans codes ANSI).
    
    Args:
        s: Chaîne pouvant contenir des codes ANSI
        
    Returns:
        Longueur visible (nombre de caractères affichés)
    """
    return len(_ANSI_ESCAPE_PATTERN.sub("", s))


def pad_visible(s: str, width: int) -> str:
    """
    Pad à droite pour une largeur visible donnée.
    
    Args:
        s: Chaîne à padder
        width: Largeur cible
        
    Returns:
        Chaîne paddée à la largeur spécifiée
    """
    return s + " " * max(0, width - visible_len(s))


# Alias pour compatibilité (anciennes fonctions privées)
_visible_len = visible_len
_pad_visible = pad_visible
