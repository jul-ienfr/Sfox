#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Helpers pour typos réalistes (clés adjacentes QWERTY).
Utilisé par engine.py pour la saisie humaine avec faute puis correction.
"""

import random

# Clés adjacentes QWERTY pour simuler une faute de frappe corrigée ensuite
ADJACENT_KEYS = {
    "q": "wa", "w": "qeas", "e": "rdsw", "r": "etdf", "t": "ryfg", "y": "tugh", "u": "yijh", "i": "uokj", "o": "iplk", "p": "ol",
    "a": "qszw", "s": "awedxz", "d": "serfcx", "f": "drtgvc", "g": "ftyhbv", "h": "gyujnb", "j": "huikmn", "k": "jiolm", "l": "kop",
    "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb", "b": "vghn", "n": "bhjm", "m": "njk",
    "0": "9", "1": "2q", "2": "13w", "3": "24e", "4": "35r", "5": "46t", "6": "57y", "7": "68u", "8": "79i", "9": "80o",
}


def get_typo_char(c: str) -> str:
    """Retourne une clé adjacente plausible pour simuler une faute de frappe (corrigée ensuite)."""
    lower = c.lower() if len(c) == 1 else ""
    if lower in ADJACENT_KEYS:
        return random.choice(ADJACENT_KEYS[lower])
    if c.isalpha():
        return random.choice("abcdefghijklmnopqrstuvwxyz")
    if c.isdigit():
        return random.choice("0123456789")
    return c
