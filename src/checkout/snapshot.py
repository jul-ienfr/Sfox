#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Checkout Snapshot Module (P4 item #31)
Sauvegarde/restauration complete de l'etat du checkout pour reprise.
"""

import json
import time
import os
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.snapshot")

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_SNAPSHOT_DIR = _DATA_DIR / "snapshots"


class CheckoutSnapshot:
    """Sauvegarde l'etat complet du checkout pour reprise apres interruption."""

    def __init__(self, site_name: str):
        self.site_name = site_name
        _SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
        self._filepath = _SNAPSHOT_DIR / f"{site_name}_snapshot.json"

    def save(self, page, phase_index: int, completed_fields: List[str], logger=None) -> str:
        """Sauvegarde un snapshot apres chaque phase.

        Args:
            page: Page Playwright.
            phase_index: Index de la phase courante.
            completed_fields: Liste des champs deja remplis.
            logger: Logger optionnel.

        Returns:
            Chemin du fichier sauvegarde.
        """
        snapshot = {
            "timestamp": time.time(),
            "site": self.site_name,
            "phase_index": phase_index,
            "completed_fields": completed_fields,
            "url": page.url or "",
        }

        # Cookies
        try:
            snapshot["cookies"] = page.context.cookies()
        except Exception:
            snapshot["cookies"] = []

        # localStorage
        try:
            snapshot["local_storage"] = page.evaluate("() => JSON.stringify(localStorage)")
        except Exception:
            snapshot["local_storage"] = "{}"

        # sessionStorage
        try:
            snapshot["session_storage"] = page.evaluate("() => JSON.stringify(sessionStorage)")
        except Exception:
            snapshot["session_storage"] = "{}"

        with open(self._filepath, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2, ensure_ascii=False)

        if logger:
            logger.write("SNAPSHOT", f"Phase {phase_index} sauvegardee ({len(completed_fields)} champs)", "CYAN")

        return str(self._filepath)

    def has_snapshot(self) -> bool:
        """Verifie si un snapshot existe pour ce site."""
        return self._filepath.exists()

    def load(self) -> Optional[Dict[str, Any]]:
        """Charge un snapshot existant.

        Returns:
            Dict du snapshot ou None.
        """
        if not self._filepath.exists():
            return None
        try:
            with open(self._filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Verifier la fraicheur (max 1h)
            if time.time() - data.get("timestamp", 0) > 3600:
                _logger.debug("Snapshot trop ancien (>1h), ignore")
                self.delete()
                return None
            return data
        except Exception as e:
            _logger.debug("Snapshot load error: %s", e)
            return None

    def restore(self, page, context, snapshot: Dict[str, Any], logger=None) -> bool:
        """Restaure un snapshot dans la page.

        Args:
            page: Page Playwright.
            context: BrowserContext Playwright.
            snapshot: Donnees du snapshot.
            logger: Logger optionnel.

        Returns:
            True si la restauration a reussi.
        """
        try:
            # Restaurer les cookies
            cookies = snapshot.get("cookies", [])
            if cookies:
                context.add_cookies(cookies)

            # Naviguer vers l'URL sauvegardee
            url = snapshot.get("url", "")
            if url:
                page.goto(url, wait_until="domcontentloaded", timeout=20000)
                time.sleep(2)

            # Restaurer localStorage
            ls_data = snapshot.get("local_storage", "{}")
            if ls_data and ls_data != "{}":
                page.evaluate(f"""(data) => {{
                    const items = JSON.parse(data);
                    for (const [key, value] of Object.entries(items)) {{
                        localStorage.setItem(key, value);
                    }}
                }}""", ls_data)

            # Restaurer sessionStorage
            ss_data = snapshot.get("session_storage", "{}")
            if ss_data and ss_data != "{}":
                page.evaluate(f"""(data) => {{
                    const items = JSON.parse(data);
                    for (const [key, value] of Object.entries(items)) {{
                        sessionStorage.setItem(key, value);
                    }}
                }}""", ss_data)

            if logger:
                logger.write("SNAPSHOT", f"Restaure: phase {snapshot.get('phase_index', 0)}, {len(snapshot.get('completed_fields', []))} champs", "GREEN")

            return True
        except Exception as e:
            _logger.debug("Snapshot restore error: %s", e)
            return False

    def delete(self):
        """Supprime le snapshot."""
        try:
            if self._filepath.exists():
                self._filepath.unlink()
        except Exception:
            pass
