#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module commun pour les scripts - fonctions utilitaires partagées.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"

# Cache pour éviter de recharger les addons à chaque appel
_addons_loaded = False


def get_i18n_message(key: str, default: str) -> str:
    """
    Retourne un message traduit si addon-i18n est chargé, sinon default.
    Charge les addons une seule fois (cache).
    """
    global _addons_loaded
    try:
        if str(SRC) not in sys.path:
            sys.path.insert(0, str(SRC))
        
        from addons_loader import load_addons, get_i18n_message as _get_msg
        
        if not _addons_loaded:
            load_addons()
            _addons_loaded = True
        
        return _get_msg(key, default) or default
    except Exception:
        return default


# Alias pour compatibilité avec le code existant
def _msg(key: str, default: str) -> str:
    """Alias pour get_i18n_message (compatibilité)."""
    return get_i18n_message(key, default)


def ensure_src_in_path():
    """Ajoute src/ et ROOT au path Python si nécessaire."""
    # Add ROOT first so 'from addons.common import ...' works
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))


def load_addons_once():
    """Charge les addons une seule fois."""
    global _addons_loaded
    if _addons_loaded:
        return
    
    ensure_src_in_path()
    try:
        from addons_loader import load_addons
        load_addons()
        _addons_loaded = True
    except ImportError:
        pass
