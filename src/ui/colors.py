#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gestion des couleurs ANSI pour l'affichage console.
Extrait de core.py pour modularisation.
"""

from typing import Any, Dict, Optional

# Import du chargeur de configuration centralisé
try:
    from config_loader import get_ui_value
    _USE_CONFIG_LOADER = True
except ImportError:
    _USE_CONFIG_LOADER = False


class Colors:
    """Couleurs ANSI pour la console (compatible checkout + profile)."""
    # Chargement depuis la configuration si disponible, sinon valeurs par défaut
    _colors_loaded = False
    _colors_data: Dict[str, Any] = {}
    
    @classmethod
    def _load_colors(cls) -> None:
        if cls._colors_loaded:
            return
        if _USE_CONFIG_LOADER:
            cls._colors_data = get_ui_value("colors", default={})
        cls._colors_loaded = True
    
    @classmethod
    def _get(cls, name: str, default: str) -> str:
        cls._load_colors()
        return cls._colors_data.get(name, default)
    
    # Propriétés de classe avec valeurs par défaut hardcodées comme fallback
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    MAGENTA = "\033[95m"
    BLUE = "\033[94m"
    WHITE = "\033[97m"
    RESET = "\033[0m"
    BOLD = "\033[1m"
    # Alias pour compatibilité Profile (END = RESET, HEADER = MAGENTA)
    END = RESET
    HEADER = MAGENTA
