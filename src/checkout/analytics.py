#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Funnel Analytics Module (P3 item #34)
Metriques et analytics par run de checkout.
"""

import json
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.analytics")

_DATA_DIR = Path(__file__).resolve().parent.parent.parent / "data"
_ANALYTICS_FILE = _DATA_DIR / "checkout_analytics.json"
_MAX_RUNS = 500


class CheckoutAnalytics:
    """Collecte les metriques d'un run de checkout pour analyse funnel."""

    def __init__(self, site: str = "", profile: str = "", psp: str = ""):
        self.site = site
        self.profile = profile
        self.psp = psp
        self.start_time = time.time()
        self.phases: List[Dict[str, Any]] = []
        self.fields: List[Dict[str, Any]] = []
        self.retries: List[Dict[str, Any]] = []
        self.errors: List[str] = []
        self.result: str = ""

    def record_phase_start(self, phase_name: str):
        """Enregistre le debut d'une phase."""
        self.phases.append({
            "name": phase_name,
            "start": time.time(),
            "end": None,
            "status": "in_progress",
            "fields_count": 0,
        })

    def record_phase_complete(self, phase_name: str, status: str = "ok"):
        """Marque une phase comme terminee."""
        for p in reversed(self.phases):
            if p["name"] == phase_name and p["end"] is None:
                p["end"] = time.time()
                p["status"] = status
                p["duration_ms"] = int((p["end"] - p["start"]) * 1000)
                break

    def record_field(self, field_name: str, phase: str, success: bool, duration_ms: float = 0):
        """Enregistre le resultat d'une injection de champ."""
        self.fields.append({
            "name": field_name,
            "phase": phase,
            "success": success,
            "duration_ms": int(duration_ms),
            "timestamp": time.time(),
        })
        # Compter les champs pour la phase courante
        for p in reversed(self.phases):
            if p["name"] == phase:
                p["fields_count"] = p.get("fields_count", 0) + 1
                break

    def record_retry(self, context: str, attempt: int, reason: str = ""):
        """Enregistre un retry."""
        self.retries.append({
            "context": context,
            "attempt": attempt,
            "reason": reason,
            "timestamp": time.time(),
        })

    def record_error(self, error: str):
        """Enregistre une erreur."""
        self.errors.append(error)

    def finalize(self, success: bool) -> Dict[str, Any]:
        """Finalise le run et retourne le resume.

        Returns:
            Dict avec toutes les metriques du run.
        """
        end_time = time.time()
        self.result = "success" if success else "failed"

        # Fermer les phases encore ouvertes
        for p in self.phases:
            if p["end"] is None:
                p["end"] = end_time
                p["status"] = "abandoned"
                p["duration_ms"] = int((p["end"] - p["start"]) * 1000)

        total_duration = int((end_time - self.start_time) * 1000)
        phases_completed = sum(1 for p in self.phases if p["status"] == "ok")
        fields_ok = sum(1 for f in self.fields if f["success"])
        fields_total = len(self.fields)

        summary = {
            "site": self.site,
            "profile": self.profile,
            "psp": self.psp,
            "result": self.result,
            "timestamp": self.start_time,
            "duration_ms": total_duration,
            "phases_total": len(self.phases),
            "phases_completed": phases_completed,
            "fields_total": fields_total,
            "fields_ok": fields_ok,
            "field_success_rate": round(fields_ok / fields_total, 3) if fields_total else 0,
            "retries": len(self.retries),
            "errors": len(self.errors),
            "phases": self.phases,
        }

        self._persist(summary)
        return summary

    def _persist(self, summary: Dict[str, Any]):
        """Sauvegarde dans checkout_analytics.json avec rotation."""
        try:
            data = []
            if _ANALYTICS_FILE.exists():
                with open(_ANALYTICS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, list):
                    data = []
            data.append(summary)
            # Rotation : garder les N derniers
            if len(data) > _MAX_RUNS:
                data = data[-_MAX_RUNS:]
            with open(_ANALYTICS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            _logger.debug("Analytics persist error: %s", e)
