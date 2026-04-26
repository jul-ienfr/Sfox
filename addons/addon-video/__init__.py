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

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config as load_json_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_video_config.json"
_logger = setup_logger("addon-video")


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
