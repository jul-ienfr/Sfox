#!/usr/bin/env python3
"""
Granian entry point for the Litestar dashboard app.

This module exists because addon-dashboard uses a hyphen (not a valid
Python package name), so Granian can't import it directly.

Usage:
    granian --interface asgi _dashboard_entry:app
"""
import sys
import importlib.util
from pathlib import Path

_BASE = Path(__file__).resolve().parent
for p in [str(_BASE), str(_BASE / "src")]:
    if p not in sys.path:
        sys.path.insert(0, p)

_app_path = _BASE / "addons" / "addon-dashboard" / "app.py"
_spec = importlib.util.spec_from_file_location("addon_dashboard_app", _app_path)
_mod = importlib.util.module_from_spec(_spec)
sys.modules["addon_dashboard_app"] = _mod
_spec.loader.exec_module(_mod)

app = _mod.app
