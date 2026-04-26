#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prefetch & Frame Cache Module (P4 items #18, #19)
- #18 : Pre-verification des selecteurs de la phase N+1
- #19 : Cache de localisation iframe pour eviter les recherches repetitives
"""

import time
import threading
import logging
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.prefetch")


# ─────────────────────────────────────────────────────────
# #18 - Prefetch selecteurs phase N+1
# ─────────────────────────────────────────────────────────

def prefetch_next_phase(page, next_phase_steps: List[Dict], results: Dict):
    """Verifie en background les selecteurs de la phase suivante.

    Args:
        page: Page Playwright.
        next_phase_steps: Liste des steps de la phase suivante.
        results: Dict rempli avec les resultats {step_name: {found, selector}}.
    """
    for step in next_phase_steps:
        name = step.get("name", "")
        selector = step.get("selector", "")
        if not selector:
            continue
        try:
            exists = page.query_selector(selector) is not None
            results[name] = {"found": exists, "selector": selector}
            if not exists:
                # Tester les alternatives
                for alt in step.get("selector_alt", []):
                    try:
                        if page.query_selector(alt):
                            results[name] = {"found": True, "selector": alt, "healed": True}
                            break
                    except Exception:
                        continue
        except Exception:
            results[name] = {"found": False, "error": True}


def start_prefetch(page, next_phase_steps: List[Dict]) -> tuple:
    """Lance le prefetch en background.

    Returns:
        (thread, results_dict) - le thread et le dict qui sera rempli.
    """
    results = {}
    t = threading.Thread(
        target=prefetch_next_phase,
        args=(page, next_phase_steps, results),
        daemon=True,
    )
    t.start()
    return t, results


def check_prefetch_results(thread, results: Dict, timeout: float = 5.0, logger=None) -> Dict:
    """Attend le resultat du prefetch et log les problemes.

    Returns:
        Le dict de resultats.
    """
    thread.join(timeout=timeout)
    if results:
        missing = [n for n, r in results.items() if not r.get("found")]
        healed = [n for n, r in results.items() if r.get("healed")]
        if missing and logger:
            logger.write("PREFETCH", f"{len(missing)} selecteurs manquants: {', '.join(missing[:5])}", "YELLOW")
        if healed and logger:
            logger.write("PREFETCH", f"{len(healed)} selecteurs auto-healed: {', '.join(healed[:5])}", "CYAN")
    return results


# ─────────────────────────────────────────────────────────
# #19 - Frame cache
# ─────────────────────────────────────────────────────────

class FrameCache:
    """Memorise dans quelle iframe un selecteur a ete trouve.

    Evite de rechercher dans toutes les iframes a chaque fois.
    """

    def __init__(self):
        self._cache: Dict[str, int] = {}  # selector -> frame_index
        self._hits: int = 0
        self._misses: int = 0

    def get_frame_hint(self, selector: str) -> Optional[int]:
        """Retourne l'index de l'iframe ou le selecteur a ete trouve.

        Returns:
            Index de l'iframe ou None.
        """
        idx = self._cache.get(selector)
        if idx is not None:
            self._hits += 1
        else:
            self._misses += 1
        return idx

    def record(self, selector: str, frame_index: int):
        """Enregistre la localisation d'un selecteur."""
        self._cache[selector] = frame_index

    def invalidate_phase(self):
        """Vide le cache au changement de phase (le DOM peut avoir change)."""
        self._cache.clear()

    def invalidate(self, selector: str):
        """Invalide un selecteur specifique."""
        self._cache.pop(selector, None)

    @property
    def stats(self) -> Dict[str, int]:
        return {"hits": self._hits, "misses": self._misses, "cached": len(self._cache)}
