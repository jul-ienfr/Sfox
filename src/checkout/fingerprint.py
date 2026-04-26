#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module fingerprint

Ce module contient les fonctions de gestion des fingerprints navigateur.
"""

from typing import Dict, Any


def get_fingerprint_for_browser(fingerprint: dict, browser_type: str = "camoufox") -> dict:
    """
    Extrait le fingerprint adapté au navigateur choisi.
    
    Nouvelle structure supportée:
    {
        "common": { ... },      # Valeurs partagées
        "chrome": { ... },      # Spécifique Chrome
        "camoufox": { ... }     # Spécifique Camoufox/Firefox
    }
    
    Ancienne structure (rétro-compatible):
    { "userAgent": "...", ... }  # Retourné tel quel
    """
    if not fingerprint:
        return {}
    
    # Nouvelle structure avec common/chrome/camoufox
    if "common" in fingerprint or "chrome" in fingerprint or "camoufox" in fingerprint:
        common = fingerprint.get("common", {})
        browser_specific = fingerprint.get(browser_type, {})
        
        # Merger common + browser_specific (browser_specific a priorité)
        merged = {}
        merged.update(common)
        merged.update(browser_specific)
        
        # Gérer les sous-objets (screen, window)
        for key in ["screen", "window"]:
            if key in common or key in browser_specific:
                merged[key] = {}
                if key in common:
                    merged[key].update(common[key])
                if key in browser_specific:
                    merged[key].update(browser_specific[key])
        
        return merged
    
    # Ancienne structure - retourner tel quel
    return fingerprint
