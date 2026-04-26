#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Diff : comparer deux site_config (avant/après regen). Sortie texte ou JSON.
Usage : diff_config(old_path, new_path) ou script CLI.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Union

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-diff")


def _deep_diff(a: Any, b: Any, path: str = "") -> List[str]:
    lines = []
    if type(a) != type(b):
        lines.append(f"{path}: type {type(a).__name__} vs {type(b).__name__}")
        return lines
    if isinstance(a, dict):
        all_keys = set(a.keys()) | set(b.keys())
        for k in sorted(all_keys):
            p = f"{path}.{k}" if path else k
            if k not in a:
                lines.append(f"{p}: ajouté (nouveau)")
            elif k not in b:
                lines.append(f"{p}: supprimé")
            else:
                lines.extend(_deep_diff(a[k], b[k], p))
    elif isinstance(a, list):
        if len(a) != len(b):
            lines.append(f"{path}: liste len {len(a)} vs {len(b)}")
        for i, (xa, xb) in enumerate(zip(a, b)):
            lines.extend(_deep_diff(xa, xb, f"{path}[{i}]"))
        if len(a) < len(b):
            for i in range(len(a), len(b)):
                lines.append(f"{path}[{i}]: ajouté")
        elif len(a) > len(b):
            for i in range(len(b), len(a)):
                lines.append(f"{path}[{i}]: supprimé")
    else:
        if a != b:
            lines.append(f"{path}: {repr(a)[:50]} -> {repr(b)[:50]}")
    return lines


def diff_config(old_path: str, new_path: str, output_format: str = "text") -> Union[Dict, str]:
    """
    Compare deux fichiers site_config. output_format: "text" ou "json".
    Retourne une liste de différences (texte) ou un dict avec clé "diffs" (JSON).
    En cas d'erreur (fichier manquant, JSON invalide), retourne un message d'erreur ou {"error": "..."}.
    """
    base = _BASE_DIR
    o_path = Path(old_path) if Path(old_path).is_absolute() else base / old_path
    n_path = Path(new_path) if Path(new_path).is_absolute() else base / new_path
    if not o_path.exists():
        return {"error": f"Fichier introuvable: {o_path}"} if output_format == "json" else f"Erreur: {o_path} introuvable"
    if not n_path.exists():
        return {"error": f"Fichier introuvable: {n_path}"} if output_format == "json" else f"Erreur: {n_path} introuvable"
    try:
        with open(o_path, "r", encoding="utf-8") as f:
            old_c = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        err = f"Erreur lecture {o_path}: {e}"
        return {"error": err} if output_format == "json" else err
    try:
        with open(n_path, "r", encoding="utf-8") as f:
            new_c = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        err = f"Erreur lecture {n_path}: {e}"
        return {"error": err} if output_format == "json" else err
    diffs = _deep_diff(old_c, new_c)
    if output_format == "json":
        return {"diffs": diffs, "old_file": str(o_path), "new_file": str(n_path)}
    return "\n".join(diffs) if diffs else "Aucune différence"


def _deep_merge(base: Dict, override: Dict) -> Dict:
    """Fusion profonde : override écrase base pour les clés communes ; les sous-dicts sont fusionnés récursivement."""
    out = dict(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def merge_config(old_path: str, new_path: str) -> Union[Dict, str]:
    """
    Fusionne deux site_config : ancien + nouveau (le nouveau écrase l'ancien pour les clés communes).
    Retourne le dict fusionné ou une chaîne d'erreur si fichier manquant / JSON invalide.
    """
    base = _BASE_DIR
    o_path = Path(old_path) if Path(old_path).is_absolute() else base / old_path
    n_path = Path(new_path) if Path(new_path).is_absolute() else base / new_path
    if not o_path.exists():
        return f"Fichier introuvable: {o_path}"
    if not n_path.exists():
        return f"Fichier introuvable: {n_path}"
    try:
        with open(o_path, "r", encoding="utf-8") as f:
            old_c = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        return f"Erreur lecture {o_path}: {e}"
    try:
        with open(n_path, "r", encoding="utf-8") as f:
            new_c = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        return f"Erreur lecture {n_path}: {e}"
    if not isinstance(old_c, dict) or not isinstance(new_c, dict):
        return "Les deux fichiers doivent contenir un objet JSON"
    return _deep_merge(old_c, new_c)


def register(register_hook):
    """
    Enregistrement add-on Diff.
    
    Cet add-on n'a pas de hooks car il est utilisé en mode utilitaire (CLI ou API).
    Les fonctions diff_config() et merge_config() sont appelées directement.
    """
    # Pas de hooks requis - usage via fonctions utilitaires
    import logging
    logging.getLogger("addon-diff").debug("Addon-diff initialisé (mode utilitaire)")
