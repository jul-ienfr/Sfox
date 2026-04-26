#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Config Auto-Enrichment Module (P3 item #72)
Enrichit automatiquement la config du site avec les donnees observees.
"""

import json
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.config_enrichment")

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_ENRICHMENT_DIR = _DATA_DIR / "auto_enrichments"


class ConfigAutoEnricher:
    """Collecte et persiste les observations pour enrichir la config du site."""

    def __init__(self, domain: str):
        self.domain = domain
        self.observations: Dict[str, Any] = {
            "platform": None,
            "psp": None,
            "timeouts": [],
            "quirks": [],
            "successful_selectors": {},
            "failed_selectors": {},
            "timestamp": time.time(),
        }

    def record_platform(self, platform: str):
        """Enregistre la plateforme detectee (Shopify, WooCommerce, etc.)."""
        self.observations["platform"] = platform

    def record_psp(self, psp: str):
        """Enregistre le PSP detecte (Stripe, Adyen, etc.)."""
        self.observations["psp"] = psp

    def record_timeout(self, phase: str, duration_ms: float):
        """Enregistre un temps de reponse observe pour une phase."""
        self.observations["timeouts"].append({
            "phase": phase,
            "duration_ms": int(duration_ms),
        })

    def record_quirk(self, quirk: str):
        """Enregistre un comportement particulier du site."""
        if quirk not in self.observations["quirks"]:
            self.observations["quirks"].append(quirk)

    def record_field_selector_success(self, field_name: str, selector: str):
        """Enregistre un selecteur qui a fonctionne pour un champ."""
        if field_name not in self.observations["successful_selectors"]:
            self.observations["successful_selectors"][field_name] = {}
        sel_data = self.observations["successful_selectors"][field_name]
        sel_data[selector] = sel_data.get(selector, 0) + 1

    def record_field_selector_failure(self, field_name: str, selector: str):
        """Enregistre un selecteur qui a echoue pour un champ."""
        if field_name not in self.observations["failed_selectors"]:
            self.observations["failed_selectors"][field_name] = {}
        sel_data = self.observations["failed_selectors"][field_name]
        sel_data[selector] = sel_data.get(selector, 0) + 1

    def save(self) -> Optional[str]:
        """Persiste les enrichissements dans un fichier JSON.

        Fusionne avec les enrichissements existants.

        Returns:
            Chemin du fichier sauvegarde ou None.
        """
        if not self.domain:
            return None

        try:
            _ENRICHMENT_DIR.mkdir(parents=True, exist_ok=True)
            filepath = _ENRICHMENT_DIR / f"{self.domain}_auto.json"

            # Charger l'existant
            existing = {}
            if filepath.exists():
                with open(filepath, "r", encoding="utf-8") as f:
                    existing = json.load(f)

            # Fusionner
            merged = self._merge(existing, self.observations)
            merged["last_updated"] = time.time()
            merged["domain"] = self.domain

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(merged, f, indent=2, ensure_ascii=False)

            return str(filepath)
        except Exception as e:
            _logger.debug("ConfigAutoEnricher save error: %s", e)
            return None

    def _merge(self, existing: Dict, new: Dict) -> Dict:
        """Fusionne les observations nouvelles avec les existantes."""
        result = dict(existing)

        # Platform et PSP : garder le plus recent
        if new.get("platform"):
            result["platform"] = new["platform"]
        if new.get("psp"):
            result["psp"] = new["psp"]

        # Quirks : union
        existing_quirks = set(result.get("quirks", []))
        existing_quirks.update(new.get("quirks", []))
        result["quirks"] = list(existing_quirks)

        # Timeouts : calculer la moyenne
        all_timeouts = result.get("avg_timeouts", {})
        for t in new.get("timeouts", []):
            phase = t["phase"]
            if phase not in all_timeouts:
                all_timeouts[phase] = {"sum": 0, "count": 0}
            all_timeouts[phase]["sum"] += t["duration_ms"]
            all_timeouts[phase]["count"] += 1
        # Calculer les moyennes
        for phase, data in all_timeouts.items():
            data["avg_ms"] = int(data["sum"] / data["count"]) if data["count"] else 0
        result["avg_timeouts"] = all_timeouts

        # Selectors : merge counts
        for key in ("successful_selectors", "failed_selectors"):
            existing_sels = result.get(key, {})
            for field, sels in new.get(key, {}).items():
                if field not in existing_sels:
                    existing_sels[field] = {}
                for sel, count in sels.items():
                    existing_sels[field][sel] = existing_sels[field].get(sel, 0) + count
            result[key] = existing_sels

        return result


def load_enrichments(domain: str) -> Dict[str, Any]:
    """Charge les enrichissements auto pour un domaine.

    Args:
        domain: Nom de domaine du site.

    Returns:
        Dict d'enrichissements ou dict vide.
    """
    try:
        filepath = _ENRICHMENT_DIR / f"{domain}_auto.json"
        if filepath.exists():
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        _logger.debug("load_enrichments error: %s", e)
    return {}
