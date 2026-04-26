#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Consensus Multi-Provider — Appels parallèles avec comparaison de résultats.

Quand ``consensus_mode`` est activé pour ``suggest_fix``, on appelle N providers
en parallèle et on compare les sélecteurs proposés.
Si >= 2 providers proposent le même sélecteur → confiance haute (>90%).
"""

import json
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable, Dict, List

import logging

_logger = logging.getLogger("addon-ai-assistant")


def consensus_call(
    task: str,
    system: str,
    messages: List[Dict],
    providers_list: List[str],
    config: Dict,
    get_provider_fn: Callable,
    timeout: int = 15,
) -> Dict[str, Any]:
    """
    Call multiple providers in parallel and compare results.

    Args:
        task: Task type for logging
        system: System prompt
        messages: User messages
        providers_list: List of provider names to query
        config: Full addon config
        get_provider_fn: Factory function to get provider instances
        timeout: Timeout per provider call (seconds)

    Returns:
        {
            consensus: bool,
            confidence: float (0-100),
            results: [{provider, text, selector?, parsed}],
            best_result: {parsed result with highest agreement}
        }
    """
    if not providers_list or len(providers_list) < 2:
        return {"consensus": False, "error": "Au moins 2 providers requis", "results": []}

    results = []
    temperature = config.get("temperature", 0.3)

    def _call_provider(pname: str) -> Dict:
        try:
            provider = get_provider_fn(pname, config)
            pcfg = config.get("providers", {}).get(pname, {})
            model = pcfg.get("model", "")
            if model:
                provider._model = model
            response = provider.call(
                system=system,
                messages=messages,
                max_tokens=1024,
                temperature=temperature,
            )
            return {"provider": pname, "response": response, "error": None}
        except Exception as e:
            return {"provider": pname, "response": None, "error": str(e)}

    # Parallel execution
    with ThreadPoolExecutor(max_workers=len(providers_list)) as pool:
        futures = {pool.submit(_call_provider, p): p for p in providers_list}
        for future in as_completed(futures, timeout=timeout + 5):
            try:
                result = future.result(timeout=timeout)
                results.append(result)
            except Exception as e:
                pname = futures[future]
                results.append({"provider": pname, "response": None, "error": str(e)})

    # Parse results and extract selectors
    parsed_results = []
    for r in results:
        if r.get("error") or not r.get("response"):
            parsed_results.append({
                "provider": r["provider"],
                "error": r.get("error", "No response"),
            })
            continue

        text = r["response"].get("text", "")
        parsed = _parse_json(text)
        selector = parsed.get("selector", "")

        parsed_results.append({
            "provider": r["provider"],
            "text": text[:500],
            "selector": selector,
            "parsed": parsed,
            "usage": r["response"].get("usage", {}),
        })

    # Compare selectors for consensus
    selector_counts: Dict[str, List[str]] = {}
    for pr in parsed_results:
        sel = pr.get("selector", "")
        if sel:
            sel_normalized = sel.strip().lower()
            if sel_normalized not in selector_counts:
                selector_counts[sel_normalized] = []
            selector_counts[sel_normalized].append(pr["provider"])

    # Find the selector with most agreement
    best_selector = ""
    best_count = 0
    for sel, providers in selector_counts.items():
        if len(providers) > best_count:
            best_count = len(providers)
            best_selector = sel

    total_valid = len([pr for pr in parsed_results if pr.get("selector")])
    has_consensus = best_count >= 2

    # Find the best result (the one matching consensus selector)
    best_result = {}
    if has_consensus and best_selector:
        for pr in parsed_results:
            if pr.get("selector", "").strip().lower() == best_selector:
                best_result = pr.get("parsed", {})
                best_result["provider"] = pr["provider"]
                break

    confidence = 0.0
    if total_valid > 0:
        confidence = round(best_count / total_valid * 100, 1)

    return {
        "consensus": has_consensus,
        "confidence": confidence,
        "results": parsed_results,
        "best_result": best_result,
        "winning_selector": best_selector if has_consensus else None,
        "agreement_count": best_count,
    }


def _parse_json(text: str) -> Dict:
    """Parse JSON from LLM response, handling markdown fences."""
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        return {"raw_text": text[:500]}
