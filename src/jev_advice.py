#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Second avis JEV / SystemOne pour le checkout (opt-in, advisory).

Jev n'est NI un LLM de chat, NI un module de checkout : c'est un évaluateur
structuré exposé par le proxy OpenCode sur ``POST {base}/v1/systemone``
(``state`` + questions typées ``noul``/``choice``/``score`` → réponses
chiffrées probas + confidences).

Usage : avis uniquement, baseline déterministe toujours souveraine.
- OFF par défaut (``SFOX_JEV=1`` ou ``config["jev"]["enabled"]`` pour activer).
- En échec (503 pool free, timeout, schéma) → ``status: error`` + baseline.
- ``follow: false`` (défaut) → l'action baseline est gardée, l'avis est
  enregistré dans ``ctx.context_data["jev_advice"]`` pour audit.
- ``follow: true`` + ``confidence >= threshold`` → l'avis peut remplacer
  la baseline (opt-in explicite opérateur).

Env : ``JEV_BASE_URL`` (défaut proxy ``http://192.168.31.59:4000``),
``JEV_MODEL`` (défaut ``jev-1.13-free``), ``JEV_TIMEOUT`` (défaut 60 s).
"""

import json
import os
import time
import urllib.request
from typing import Any, Dict, Optional

DEFAULT_MODEL = "jev-1.13-free"
DEFAULT_BASE_URL = "http://192.168.31.59:4000"
DEFAULT_TIMEOUT = 60

VALID_TYPES = frozenset({"noul", "choice", "score"})

ERROR_ROUTE_OPTIONS = {
    "retry": "Reessayer l'etape (erreur probablement transitoire)",
    "skip": "Passer a l'etape suivante (champ ou etape optionnelle)",
    "stop": "Arreter le checkout (erreur fatale ou blocage)",
    "continue": "Continuer malgre l'erreur (avertissement non bloquant)",
    "heal": "Tenter un self-healing puis reessayer",
}


class JevApiError(RuntimeError):
    """Le endpoint SystemOne est inutilisable (schéma, pool, réseau)."""


def validate_questions(questions: Any) -> None:
    """Valide le mapping ``questions`` localement (lève JevApiError)."""
    if not isinstance(questions, dict) or not questions:
        raise JevApiError("jev_invalid_questions: non-empty object required")
    for qid, q in questions.items():
        if not isinstance(q, dict):
            raise JevApiError(f"jev_invalid_questions: '{qid}' must be an object")
        qtype = q.get("type")
        if qtype not in VALID_TYPES:
            raise JevApiError(f"jev_invalid_questions: '{qid}' unknown type {qtype!r}")
        if not q.get("instructions"):
            raise JevApiError(f"jev_invalid_questions: '{qid}' needs instructions")
        criteria = q.get("criteria")
        if qtype == "choice" and not isinstance(criteria, dict):
            raise JevApiError(f"jev_invalid_questions: choice '{qid}' needs criteria dict")
        if qtype == "score" and not isinstance(criteria, list):
            raise JevApiError(f"jev_invalid_questions: score '{qid}' needs criteria list")


class JevClient:
    """Client SystemOne minimal (lecture seule, stdlib uniquement)."""

    def __init__(
        self,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[int] = None,
    ) -> None:
        self.model = model or os.environ.get("JEV_MODEL", DEFAULT_MODEL)
        self.base_url = (base_url or os.environ.get("JEV_BASE_URL", DEFAULT_BASE_URL)).rstrip("/")
        self.timeout = timeout or int(os.environ.get("JEV_TIMEOUT", str(DEFAULT_TIMEOUT)))

    def evaluate(self, state: str, questions: Dict[str, Any]) -> Dict[str, Any]:
        """POST state+questions, retourne le body amont (dict)."""
        if not state or not str(state).strip():
            raise JevApiError("jev_invalid_state: non-empty string required")
        validate_questions(questions)
        url = f"{self.base_url}/v1/systemone"
        body = json.dumps({"model": self.model, "state": state, "questions": questions}).encode()
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        attempts = 0
        last_error: Optional[Exception] = None
        while attempts < 3:
            attempts += 1
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if resp.status == 503:
                        raise JevApiError("jev_pool_unavailable: free pool intermittent — retry later")
                    if resp.status in (400, 422):
                        raise JevApiError(f"jev_schema_rejected: HTTP {resp.status}")
                    data = json.loads(resp.read().decode("utf-8"))
                    if not isinstance(data, dict) or "answers" not in data:
                        raise JevApiError("jev_bad_response: missing 'answers'")
                    return data
            except JevApiError:
                raise
            except Exception as exc:  # réseau/timeout → backoff puis retry
                last_error = exc
                time.sleep(min(2.0 ** attempts, 4.0))
        raise JevApiError(f"jev_unreachable: {last_error}")


def build_error_state_text(
    error_type: str,
    phase: str,
    step: str,
    error_text: str,
    attempts: int,
    max_attempts: int,
) -> str:
    """Construit le state texte (pur, sans PII : pas d'URL complète, pas de HTML)."""
    return (
        f"Checkout error. phase={phase} step={step} "
        f"classified_type={error_type} attempts={attempts}/{max_attempts} "
        f"message={error_text[:300]}"
    )


def build_jev_error_route_payload(
    state: str,
    options: Optional[Dict[str, str]] = None,
    question_id: str = "route",
    model: Optional[str] = None,
    base_url: Optional[str] = None,
    client: Optional[JevClient] = None,
) -> Dict[str, Any]:
    """Payload pur : Choice de routage retry/skip/stop/continue/heal (avis)."""
    cli = client if client is not None else JevClient(model=model, base_url=base_url)
    payload: Dict[str, Any] = {"provider": "jev", "model": cli.model, "base_url": cli.base_url}
    try:
        data = cli.evaluate(
            state,
            {
                question_id: {
                    "type": "choice",
                    "instructions": (
                        "Given this checkout error, which recovery action is most "
                        "appropriate? Answer with exactly one of the options."
                    ),
                    "criteria": options or ERROR_ROUTE_OPTIONS,
                }
            },
        )
        ans = data.get("answers", {}).get(question_id, {})
        payload.update(
            {
                "status": "ok",
                "state": state,
                "route": {
                    "question_id": question_id,
                    "choice": ans.get("choice"),
                    "confidence": ans.get("confidence"),
                    "probabilities": ans.get("probabilities", {}),
                },
                "usage": data.get("usage", {}),
                "cost": data.get("cost", 0),
            }
        )
        return payload
    except JevApiError as exc:
        payload.update({"status": "error", "error": str(exc)})
        return payload
    except Exception as exc:  # pragma: no cover - défensif
        payload.update({"status": "error", "error": f"jev_unreachable: {exc}"})
        return payload


def is_jev_enabled(config: Optional[Dict[str, Any]] = None) -> bool:
    """OFF par défaut. ON via env SFOX_JEV=1 ou config['jev']['enabled']."""
    if os.environ.get("SFOX_JEV", "") == "1":
        return True
    cfg = config or {}
    return bool(cfg.get("jev", {}).get("enabled", False))


__all__ = [
    "DEFAULT_MODEL",
    "DEFAULT_BASE_URL",
    "DEFAULT_TIMEOUT",
    "ERROR_ROUTE_OPTIONS",
    "JevApiError",
    "JevClient",
    "build_error_state_text",
    "build_jev_error_route_payload",
    "is_jev_enabled",
    "validate_questions",
]
