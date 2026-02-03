#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Lint : règles sur selectors / injection_phases / checkboxes (références croisées, doublons).
Retourne rapport + code de sortie (0 = OK, 1 = erreurs).
"""

import json
from pathlib import Path
from typing import Dict, List, Tuple

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent


def lint_config(config_path: str) -> Tuple[bool, List[str]]:
    """
    Lint un site_config. Retourne (ok, list of messages).
    Règles : sélecteurs référencés dans injection_phases doivent exister ; checkboxes idem ; pas de doublons dans phases.
    """
    path = Path(config_path) if Path(config_path).is_absolute() else _BASE_DIR / config_path
    if not path.exists():
        return False, [f"Fichier introuvable: {path}"]
    try:
        with open(path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception as e:
        return False, [str(e)]
    messages = []
    selectors = set(config.get("selectors", {}).keys())
    checkboxes = set(config.get("checkboxes", {}).keys())
    injection_phases = config.get("injection_phases", {})
    seen_steps = set()
    for phase_name, steps in injection_phases.items():
        if not steps:
            messages.append(f"[warn] Phase vide: {phase_name}")
        for step in steps:
            if step not in selectors and step not in checkboxes:
                messages.append(f"[err] Step inconnu: {phase_name} -> {step}")
            key = (phase_name, step)
            if key in seen_steps:
                messages.append(f"[warn] Doublon step: {phase_name} -> {step}")
            seen_steps.add(key)
    for sel in selectors:
        if not any(sel in injection_phases.get(p, []) for p in injection_phases):
            messages.append(f"[info] Sélecteur non utilisé (code mort?): {sel}")
    ok = not any(m.startswith("[err]") for m in messages)
    return ok, messages


def register(register_hook):
    pass
