#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Video : enregistrement vidéo de session.
Active config["_record_video_dir"] pour que le core crée le contexte avec record_video_dir (Playwright).
Dossier par défaut : data/recordings. Config : data/addon_video_config.json {"enabled": true, "dir": "data/recordings"}.
"""

import os
import json
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_CONFIG_PATH = _BASE_DIR / "data" / "addon_video_config.json"


def _load_config():
    if not _CONFIG_PATH.exists():
        return os.environ.get("ADDON_VIDEO_ENABLED", "").strip() == "1", str(_BASE_DIR / "data" / "recordings")
    try:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        enabled = data.get("enabled", False)
        dir_path = data.get("dir", "data/recordings")
        if not os.path.isabs(dir_path):
            dir_path = str(_BASE_DIR / dir_path.replace("/", os.sep).replace("\\", os.sep))
        return enabled, dir_path
    except Exception:
        return False, str(_BASE_DIR / "data" / "recordings")


def _on_config_loaded(config=None, **kwargs):
    if config is None:
        return
    enabled, dir_path = _load_config()
    if enabled and dir_path:
        (Path(dir_path)).mkdir(parents=True, exist_ok=True)
        config["_record_video_dir"] = dir_path


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
