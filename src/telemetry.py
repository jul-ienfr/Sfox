#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Module de télémétrie et métriques pour Camoufox Optimizer.

Fournit des outils de timing et de mesure de performance pour les fonctions clés.
"""

import time
import logging
from functools import wraps
from typing import Callable, Any, Dict, Optional
from contextlib import contextmanager

logger = logging.getLogger(__name__)

# Stockage des métriques
_metrics: Dict[str, Dict[str, Any]] = {}


class Timer:
    """Context manager pour mesurer le temps d'exécution."""
    
    def __init__(self, name: str, log_result: bool = True):
        self.name = name
        self.log_result = log_result
        self.start_time: Optional[float] = None
        self.elapsed_ms: Optional[float] = None
    
    def __enter__(self):
        self.start_time = time.perf_counter()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        end_time = time.perf_counter()
        self.elapsed_ms = (end_time - self.start_time) * 1000
        
        # Enregistrer la métrique
        if self.name not in _metrics:
            _metrics[self.name] = {
                "count": 0,
                "total_ms": 0,
                "min_ms": float('inf'),
                "max_ms": 0,
                "avg_ms": 0
            }
        
        metrics = _metrics[self.name]
        metrics["count"] += 1
        metrics["total_ms"] += self.elapsed_ms
        metrics["min_ms"] = min(metrics["min_ms"], self.elapsed_ms)
        metrics["max_ms"] = max(metrics["max_ms"], self.elapsed_ms)
        metrics["avg_ms"] = metrics["total_ms"] / metrics["count"]
        
        if self.log_result:
            logger.debug(f"[Timer] {self.name}: {self.elapsed_ms:.2f}ms")
        
        return False  # Ne pas supprimer les exceptions


def timer(name: Optional[str] = None, log_result: bool = True) -> Callable:
    """
    Décorateur pour mesurer le temps d'exécution d'une fonction.
    
    Args:
        name: Nom de la métrique (défaut: nom de la fonction)
        log_result: Si True, log le résultat après chaque appel
    
    Example:
        @timer("checkout_phase")
        def run_checkout_phase():
            # ...
            pass
    """
    def decorator(func: Callable) -> Callable:
        metric_name = name or f"{func.__module__}.{func.__name__}"
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            with Timer(metric_name, log_result=log_result):
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


@contextmanager
def measure(name: str, log_result: bool = True):
    """
    Context manager pour mesurer un bloc de code.
    
    Example:
        with measure("database_query"):
            # ... code à mesurer
            pass
    """
    with Timer(name, log_result=log_result) as t:
        yield t


def get_metrics(name: Optional[str] = None) -> Dict[str, Any]:
    """
    Récupère les métriques enregistrées.
    
    Args:
        name: Nom de la métrique spécifique (None pour toutes)
    
    Returns:
        Dictionnaire des métriques
    """
    if name:
        return _metrics.get(name, {})
    return _metrics.copy()


def reset_metrics(name: Optional[str] = None):
    """
    Réinitialise les métriques.
    
    Args:
        name: Nom de la métrique à réinitialiser (None pour toutes)
    """
    global _metrics
    if name:
        _metrics.pop(name, None)
    else:
        _metrics.clear()


def print_metrics(sort_by: str = "avg_ms"):
    """
    Affiche les métriques de manière formatée.
    
    Args:
        sort_by: Critère de tri (count, total_ms, avg_ms, max_ms, min_ms)
    """
    if not _metrics:
        print("Aucune métrique disponible.")
        return
    
    print("\n" + "="*80)
    print("MÉTRIQUES DE PERFORMANCE")
    print("="*80)
    print(f"{'Fonction':<40} {'Appels':>8} {'Total (ms)':>12} {'Moy (ms)':>10} {'Min (ms)':>10} {'Max (ms)':>10}")
    print("-"*80)
    
    # Trier les métriques
    sorted_metrics = sorted(
        _metrics.items(),
        key=lambda x: x[1].get(sort_by, 0),
        reverse=True
    )
    
    for name, data in sorted_metrics:
        print(f"{name:<40} {data['count']:>8} {data['total_ms']:>12.2f} {data['avg_ms']:>10.2f} {data['min_ms']:>10.2f} {data['max_ms']:>10.2f}")
    
    print("="*80 + "\n")


# Export
__all__ = [
    "Timer",
    "timer",
    "measure",
    "get_metrics",
    "reset_metrics",
    "print_metrics"
]
