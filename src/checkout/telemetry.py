#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Télémétrie et monitoring

Ce module fournit des outils de télémétrie pour le suivi des checkouts:
- Métriques de performance (temps par phase, temps total)
- Statistiques de succès/échec
- Événements pour le dashboard
- Export des données de session
"""

import datetime
import json
import threading
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass

from core import DATA_DIR


@dataclass
class PhaseMetrics:
    """Métriques pour une phase de checkout."""
    name: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    duration_ms: int = 0
    steps_count: int = 0
    steps_completed: int = 0
    errors_count: int = 0
    retries_count: int = 0
    success: bool = False
    
    def start(self) -> None:
        """Marque le début de la phase."""
        self.started_at = datetime.datetime.now().isoformat()
        self._start_time = time.time()
    
    def complete(self, success: bool = True) -> None:
        """Marque la fin de la phase."""
        self.completed_at = datetime.datetime.now().isoformat()
        if hasattr(self, '_start_time'):
            self.duration_ms = int((time.time() - self._start_time) * 1000)
        self.success = success


@dataclass
class CheckoutSession:
    """Session complète d'un checkout avec toutes ses métriques."""
    checkout_id: str
    profile_name: str
    urls: List[str]
    device_type: str = "desktop"
    started_at: str = field(default_factory=lambda: datetime.datetime.now().isoformat())
    completed_at: Optional[str] = None
    total_duration_ms: int = 0
    success: bool = False
    test_mode: bool = False
    phases: Dict[str, PhaseMetrics] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    error_summary: Dict[str, Any] = field(default_factory=dict)
    site_domain: str = ""
    ip_used: str = ""
    
    def __post_init__(self):
        self._start_time = time.time()
    
    def add_event(self, event_type: str, **data) -> None:
        """Ajoute un événement à la session."""
        self.events.append({
            "type": event_type,
            "timestamp": datetime.datetime.now().isoformat(),
            "data": data,
        })
    
    def start_phase(self, phase_name: str, steps_count: int = 0) -> PhaseMetrics:
        """Démarre une nouvelle phase."""
        metrics = PhaseMetrics(name=phase_name, steps_count=steps_count)
        metrics.start()
        self.phases[phase_name] = metrics
        self.add_event("phase_started", phase=phase_name)
        return metrics
    
    def complete_phase(self, phase_name: str, success: bool = True) -> None:
        """Complète une phase."""
        if phase_name in self.phases:
            self.phases[phase_name].complete(success)
            self.add_event("phase_completed", phase=phase_name, success=success)
    
    def complete_session(self, success: bool = True, error_summary: Dict = None) -> None:
        """Marque la fin de la session."""
        self.completed_at = datetime.datetime.now().isoformat()
        self.total_duration_ms = int((time.time() - self._start_time) * 1000)
        self.success = success
        if error_summary:
            self.error_summary = error_summary
        self.add_event("session_completed", success=success)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit la session en dictionnaire."""
        return {
            "checkout_id": self.checkout_id,
            "profile_name": self.profile_name,
            "urls": self.urls,
            "device_type": self.device_type,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "total_duration_ms": self.total_duration_ms,
            "success": self.success,
            "test_mode": self.test_mode,
            "site_domain": self.site_domain,
            "ip_used": self.ip_used,
            "phases": {k: asdict(v) for k, v in self.phases.items()},
            "events": self.events,
            "error_summary": self.error_summary,
        }


class TelemetryCollector:
    """
    Collecteur de télémétrie pour les checkouts.
    
    Centralise la collecte des métriques et leur persistence.
    Thread-safe pour les updates concurrents.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        """Singleton pattern pour avoir un collecteur global."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._sessions: Dict[str, CheckoutSession] = {}
        self._session_lock = threading.Lock()
        self._metrics_file = DATA_DIR / "checkout_metrics.json"
        self._initialized = True
    
    def start_session(
        self,
        checkout_id: str,
        profile_name: str,
        urls: List[str],
        device_type: str = "desktop",
        test_mode: bool = False,
        site_domain: str = "",
        ip_used: str = ""
    ) -> CheckoutSession:
        """
        Démarre une nouvelle session de checkout.
        
        Args:
            checkout_id: ID unique du checkout
            profile_name: Nom du profil utilisé
            urls: Liste des URLs à traiter
            device_type: "desktop" ou "mobile"
            test_mode: Si True, checkout en mode test
            site_domain: Domaine du site
            ip_used: Adresse IP utilisée
            
        Returns:
            La session créée
        """
        session = CheckoutSession(
            checkout_id=checkout_id,
            profile_name=profile_name,
            urls=urls,
            device_type=device_type,
            test_mode=test_mode,
            site_domain=site_domain,
            ip_used=ip_used,
        )
        
        with self._session_lock:
            self._sessions[checkout_id] = session
        
        # Émettre un événement pour le dashboard
        emit_hook("telemetry_session_started", session=session.to_dict())
        
        return session
    
    def get_session(self, checkout_id: str) -> Optional[CheckoutSession]:
        """Récupère une session par son ID."""
        with self._session_lock:
            return self._sessions.get(checkout_id)
    
    def update_session(self, checkout_id: str, **updates) -> None:
        """Met à jour une session avec les données fournies."""
        with self._session_lock:
            session = self._sessions.get(checkout_id)
            if session:
                for key, value in updates.items():
                    if hasattr(session, key):
                        setattr(session, key, value)
    
    def record_step(
        self,
        checkout_id: str,
        phase: str,
        step: str,
        success: bool = True,
        duration_ms: int = 0
    ) -> None:
        """
        Enregistre le résultat d'une étape.
        
        Args:
            checkout_id: ID du checkout
            phase: Nom de la phase
            step: Nom de l'étape
            success: Si l'étape a réussi
            duration_ms: Durée de l'étape en ms
        """
        with self._session_lock:
            session = self._sessions.get(checkout_id)
            if not session:
                return
            
            # Créer la phase si elle n'existe pas
            if phase not in session.phases:
                session.phases[phase] = PhaseMetrics(name=phase)
                session.phases[phase].start()
            
            phase_metrics = session.phases[phase]
            phase_metrics.steps_completed += 1
            
            if not success:
                phase_metrics.errors_count += 1
            
            session.add_event("step_completed", phase=phase, step=step, success=success, duration_ms=duration_ms)
        
        # Émettre un événement
        emit_hook("telemetry_step", checkout_id=checkout_id, phase=phase, step=step, success=success)
    
    def record_error(self, checkout_id: str, phase: str, step: str, error: str) -> None:
        """Enregistre une erreur."""
        with self._session_lock:
            session = self._sessions.get(checkout_id)
            if session:
                session.add_event("error", phase=phase, step=step, error=error)
                if phase in session.phases:
                    session.phases[phase].errors_count += 1
    
    def record_retry(self, checkout_id: str, phase: str, step: str) -> None:
        """Enregistre une tentative de retry."""
        with self._session_lock:
            session = self._sessions.get(checkout_id)
            if session:
                session.add_event("retry", phase=phase, step=step)
                if phase in session.phases:
                    session.phases[phase].retries_count += 1
    
    def complete_session(
        self,
        checkout_id: str,
        success: bool = True,
        error_summary: Dict = None
    ) -> Optional[Dict[str, Any]]:
        """
        Complète une session et retourne ses métriques.
        
        Args:
            checkout_id: ID du checkout
            success: Si le checkout a réussi
            error_summary: Résumé des erreurs
            
        Returns:
            Dict des métriques de la session
        """
        with self._session_lock:
            session = self._sessions.get(checkout_id)
            if not session:
                return None
            
            session.complete_session(success, error_summary)
            session_data = session.to_dict()
            
            # Sauvegarder les métriques
            self._persist_session(session_data)
            
            # Émettre un événement
            emit_hook("telemetry_session_completed", session=session_data)
        
        return session_data
    
    def _persist_session(self, session_data: Dict[str, Any]) -> None:
        """Persiste les métriques d'une session dans un fichier."""
        try:
            # Charger les données existantes
            metrics = []
            if self._metrics_file.exists():
                with open(self._metrics_file, 'r', encoding='utf-8') as f:
                    try:
                        metrics = json.load(f)
                    except json.JSONDecodeError:
                        metrics = []
            
            # Ajouter la nouvelle session
            metrics.append(session_data)
            
            # Limiter à 100 dernières sessions
            metrics = metrics[-100:]
            
            # Sauvegarder
            with open(self._metrics_file, 'w', encoding='utf-8') as f:
                json.dump(metrics, f, indent=2, ensure_ascii=False)
                
        except Exception:
            pass  # Silently fail - metrics are nice to have, not critical
    
    def get_stats(self, days: int = 7) -> Dict[str, Any]:
        """
        Calcule des statistiques sur les checkouts récents.
        
        Args:
            days: Nombre de jours à analyser
            
        Returns:
            Dict avec les statistiques
        """
        try:
            if not self._metrics_file.exists():
                return {"total": 0, "success_rate": 0}
            
            with open(self._metrics_file, 'r', encoding='utf-8') as f:
                all_sessions = json.load(f)
            
            # Filtrer par date
            cutoff = (datetime.datetime.now() - datetime.timedelta(days=days)).isoformat()
            recent = [s for s in all_sessions if s.get("started_at", "") >= cutoff]
            
            if not recent:
                return {"total": 0, "success_rate": 0}
            
            total = len(recent)
            success_count = sum(1 for s in recent if s.get("success"))
            test_count = sum(1 for s in recent if s.get("test_mode"))
            
            # Temps moyen
            durations = [s.get("total_duration_ms", 0) for s in recent if s.get("total_duration_ms")]
            avg_duration = sum(durations) / len(durations) if durations else 0
            
            # Par site
            by_site = {}
            for s in recent:
                site = s.get("site_domain", "unknown")
                if site not in by_site:
                    by_site[site] = {"total": 0, "success": 0}
                by_site[site]["total"] += 1
                if s.get("success"):
                    by_site[site]["success"] += 1
            
            return {
                "total": total,
                "success_count": success_count,
                "success_rate": round(success_count / total * 100, 1) if total else 0,
                "test_mode_count": test_count,
                "real_mode_count": total - test_count,
                "avg_duration_sec": round(avg_duration / 1000, 1),
                "by_site": by_site,
                "period_days": days,
            }
            
        except Exception:
            return {"total": 0, "success_rate": 0, "error": "Failed to load metrics"}
    
    def cleanup_old_sessions(self) -> None:
        """Nettoie les sessions en mémoire terminées depuis plus de 1h."""
        cutoff = (datetime.datetime.now() - datetime.timedelta(hours=1)).isoformat()
        
        with self._session_lock:
            to_remove = [
                sid for sid, s in self._sessions.items()
                if s.completed_at and s.completed_at < cutoff
            ]
            for sid in to_remove:
                del self._sessions[sid]


# Instance globale du collecteur
_collector = None

def get_telemetry_collector() -> TelemetryCollector:
    """Retourne l'instance globale du collecteur de télémétrie."""
    global _collector
    if _collector is None:
        _collector = TelemetryCollector()
    return _collector


# Fonctions de convenance

def start_checkout_telemetry(
    checkout_id: str,
    profile_name: str,
    urls: List[str],
    **kwargs
) -> CheckoutSession:
    """Démarre la télémétrie pour un checkout."""
    return get_telemetry_collector().start_session(
        checkout_id=checkout_id,
        profile_name=profile_name,
        urls=urls,
        **kwargs
    )


def record_checkout_step(
    checkout_id: str,
    phase: str,
    step: str,
    success: bool = True,
    duration_ms: int = 0
) -> None:
    """Enregistre une étape de checkout."""
    get_telemetry_collector().record_step(
        checkout_id=checkout_id,
        phase=phase,
        step=step,
        success=success,
        duration_ms=duration_ms
    )


def complete_checkout_telemetry(
    checkout_id: str,
    success: bool = True,
    error_summary: Dict = None
) -> Optional[Dict[str, Any]]:
    """Complète la télémétrie d'un checkout."""
    return get_telemetry_collector().complete_session(
        checkout_id=checkout_id,
        success=success,
        error_summary=error_summary
    )


def get_checkout_stats(days: int = 7) -> Dict[str, Any]:
    """Récupère les statistiques de checkout."""
    return get_telemetry_collector().get_stats(days)


__all__ = [
    "PhaseMetrics",
    "CheckoutSession",
    "TelemetryCollector",
    "get_telemetry_collector",
    "start_checkout_telemetry",
    "record_checkout_step",
    "complete_checkout_telemetry",
    "get_checkout_stats",
]
