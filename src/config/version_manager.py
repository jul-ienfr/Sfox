#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Config Version Manager - Snapshot and rollback site configurations."""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

_logger = logging.getLogger("config.version_manager")

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
HISTORY_DIR = DATA_DIR / "config_history"


class ConfigVersionManager:
    """Manages snapshots and rollbacks of site configurations."""

    def snapshot(self, site_name: str, config_dict: dict) -> str:
        """Save a config snapshot and return the timestamp string."""
        ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%f")
        site_dir = HISTORY_DIR / site_name
        site_dir.mkdir(parents=True, exist_ok=True)

        path = site_dir / f"{ts}.json"
        path.write_text(json.dumps(config_dict, indent=2, ensure_ascii=False), encoding="utf-8")
        _logger.info("Snapshot saved: %s", path)

        self._enforce_retention(site_name)
        return ts

    def rollback(self, site_name: str, timestamp: str = None) -> Optional[dict]:
        """Restore a previous version by timestamp, or the latest one."""
        versions = self.list_versions(site_name)
        if not versions:
            _logger.warning("No versions found for site '%s'", site_name)
            return None

        if timestamp:
            match = next((v for v in versions if v["timestamp"] == timestamp), None)
            if match is None:
                _logger.warning("Version '%s' not found for site '%s'", timestamp, site_name)
                return None
            target_path = Path(match["path"])
        else:
            # Latest snapshot (newest first, so index 0)
            target_path = Path(versions[0]["path"])

        try:
            config = json.loads(target_path.read_text(encoding="utf-8"))
            _logger.info("Rolled back to %s", target_path.name)
            return config
        except (json.JSONDecodeError, OSError) as e:
            _logger.error("Failed to read version file %s: %s", target_path, e)
            return None

    def list_versions(self, site_name: str) -> List[Dict[str, str]]:
        """Return version metadata sorted newest first."""
        site_dir = HISTORY_DIR / site_name
        if not site_dir.is_dir():
            return []

        versions = []
        for f in site_dir.glob("*.json"):
            versions.append({
                "timestamp": f.stem,
                "path": str(f),
            })

        versions.sort(key=lambda v: v["timestamp"], reverse=True)
        return versions

    def _enforce_retention(self, site_name: str, max_versions: int = 20) -> None:
        """Delete oldest versions when count exceeds max_versions."""
        versions = self.list_versions(site_name)
        if len(versions) <= max_versions:
            return

        to_delete = versions[max_versions:]
        for v in to_delete:
            try:
                Path(v["path"]).unlink()
                _logger.debug("Deleted old version: %s", v["path"])
            except OSError as e:
                _logger.warning("Failed to delete %s: %s", v["path"], e)

    @staticmethod
    def diff(config_a: dict, config_b: dict) -> dict:
        """Return structured diff with added, removed, and changed keys."""
        keys_a = set(config_a.keys())
        keys_b = set(config_b.keys())

        added = {k: config_b[k] for k in keys_b - keys_a}
        removed = {k: config_a[k] for k in keys_a - keys_b}
        changed = {}
        for k in keys_a & keys_b:
            if config_a[k] != config_b[k]:
                changed[k] = {"old": config_a[k], "new": config_b[k]}

        return {"added": added, "removed": removed, "changed": changed}
