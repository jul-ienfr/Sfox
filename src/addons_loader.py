#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Chargeur d'add-ons pour le core checkout.
Expose des hooks (before_run, after_phase, on_checkout_success, on_checkout_failure, config_loaded).
Les add-ons sont chargés depuis addons/addons.json (liste de noms) et enregistrent leurs callbacks.
"""

from pathlib import Path
from typing import Dict, List, Callable, Any

BASE_DIR = Path(__file__).resolve().parent.parent
ADDONS_DIR = BASE_DIR / "addons"
ADDONS_LIST_PATH = ADDONS_DIR / "addons.json"

_I18N_GET_MESSAGE: Any = None

_HOOKS: Dict[str, List[Callable]] = {
    "before_run": [],
    "after_run": [],
    "before_phase": [],
    "after_phase": [],
    "on_step_failure": [],
    "on_checkout_success": [],
    "on_checkout_failure": [],
    "config_loaded": [],
}


def register_hook(hook_name: str, callback: Callable[..., Any]) -> None:
    """Enregistre un callback pour un hook. hook_name doit être une clé de _HOOKS."""
    if hook_name in _HOOKS:
        _HOOKS[hook_name].append(callback)


def emit_hook(hook_name: str, **kwargs: Any) -> None:
    """Appelle tous les callbacks enregistrés pour ce hook. Les exceptions sont absorbées."""
    for cb in _HOOKS.get(hook_name, []):
        try:
            cb(**kwargs)
        except Exception:
            pass


def get_hooks() -> Dict[str, List[Callable]]:
    """Retourne une copie du registre des hooks (lecture seule)."""
    return {k: list(v) for k, v in _HOOKS.items()}


def load_addons() -> List[str]:
    """
    Charge les add-ons listés dans addons/addons.json.
    Chaque add-on doit avoir un dossier addons/<nom>/ avec manifest.json et une fonction register(register_hook).
    Retourne la liste des noms d'add-ons chargés.
    """
    loaded = []
    if not ADDONS_LIST_PATH.exists():
        return loaded
    try:
        import json
        with open(ADDONS_LIST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        names = data.get("addons_enabled", data if isinstance(data, list) else [])
        for name in names:
            if not name or not isinstance(name, str):
                continue
            addon_dir = ADDONS_DIR / name
            if not addon_dir.is_dir():
                continue
            try:
                manifest_path = addon_dir / "manifest.json"
                if manifest_path.exists():
                    with open(manifest_path, "r", encoding="utf-8") as mf:
                        manifest = json.load(mf)
                    # min_core = manifest.get("min_core_version", "1.0")  # optionnel
                init_py = addon_dir / "__init__.py"
                if init_py.exists():
                    import importlib.util
                    spec = importlib.util.spec_from_file_location(f"addons_{name}", init_py)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        if hasattr(mod, "register"):
                            mod.register(register_hook)
                        loaded.append(name)
                        if name == "addon-i18n" and hasattr(mod, "get_message"):
                            global _I18N_GET_MESSAGE
                            _I18N_GET_MESSAGE = mod.get_message
            except Exception:
                pass
    except Exception:
        pass
    return loaded


def get_i18n_message(key: str, default: Any = None) -> str:
    """
    Retourne le message traduit pour la clé si addon-i18n est chargé, sinon default ou key.
    Utilisable par le core et les scripts après load_addons().
    """
    if _I18N_GET_MESSAGE is not None:
        try:
            return _I18N_GET_MESSAGE(key) or (default if default is not None else key)
        except Exception:
            pass
    return default if default is not None else key
