#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Diff : comparer deux site_config (avant/après regen). Sortie texte ou JSON.
Usage : diff_config(old_path, new_path) ou script CLI.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Union

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent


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
    """
    base = _BASE_DIR
    o_path = Path(old_path) if Path(old_path).is_absolute() else base / old_path
    n_path = Path(new_path) if Path(new_path).is_absolute() else base / new_path
    if not o_path.exists():
        return {"error": f"Fichier introuvable: {o_path}"} if output_format == "json" else f"Erreur: {o_path} introuvable"
    if not n_path.exists():
        return {"error": f"Fichier introuvable: {n_path}"} if output_format == "json" else f"Erreur: {n_path} introuvable"
    with open(o_path, "r", encoding="utf-8") as f:
        old_c = json.load(f)
    with open(n_path, "r", encoding="utf-8") as f:
        new_c = json.load(f)
    diffs = _deep_diff(old_c, new_c)
    if output_format == "json":
        return {"diffs": diffs, "old_file": str(o_path), "new_file": str(n_path)}
    return "\n".join(diffs) if diffs else "Aucune différence"


def register(register_hook):
    pass
