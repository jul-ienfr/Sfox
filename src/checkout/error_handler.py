#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Gestion d'erreurs centralisée

Ce module fournit une gestion d'erreurs unifiée pour tout le processus de checkout.
Il centralise:
- La détection d'erreurs sur les pages (messages d'erreur, produits épuisés, etc.)
- Les callbacks d'erreur pour les add-ons
- Les stratégies de retry/skip/stop
- Le logging structuré des erreurs
"""

import datetime
import os
from typing import Any, Callable, Dict, List, Optional
from enum import Enum
from dataclasses import dataclass, field

from core.exceptions import (
    CheckoutError,
    CheckoutTimeoutError,
    SelectorNotFound,
    ElementNotVisible,
    IframeNotFoundError,
    DropdownError,
)

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass

from jev_advice import (
    build_error_state_text,
    build_jev_error_route_payload,
    is_jev_enabled,
)


class ErrorAction(Enum):
    """Actions possibles après une erreur."""
    RETRY = "retry"      # Réessayer l'étape
    SKIP = "skip"        # Passer à l'étape suivante
    STOP = "stop"        # Arrêter le checkout
    CONTINUE = "continue" # Continuer malgré l'erreur (warning)
    HEAL = "heal"        # Tenter un self-healing puis retry


@dataclass
class CheckoutErrorContext:
    """
    Contexte enrichi pour une erreur de checkout.
    
    Attrs:
        phase: Nom de la phase où l'erreur s'est produite
        step: Nom de l'étape spécifique
        error: L'exception ou le message d'erreur
        page_url: URL de la page au moment de l'erreur
        selector: Sélecteur impliqué (si applicable)
        screenshot_path: Chemin du screenshot (si pris)
        timestamp: Horodatage de l'erreur
        attempts: Nombre de tentatives effectuées
        max_attempts: Nombre max de tentatives
        context_data: Données additionnelles pour debug
    """
    phase: str
    step: str
    error: Exception | str
    page_url: str = ""
    selector: str = ""
    screenshot_path: str = ""
    timestamp: str = field(default_factory=lambda: datetime.datetime.now().isoformat())
    attempts: int = 1
    max_attempts: int = 3
    context_data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit le contexte en dictionnaire pour sérialisation."""
        return {
            "phase": self.phase,
            "step": self.step,
            "error": str(self.error),
            "error_type": type(self.error).__name__ if isinstance(self.error, Exception) else "str",
            "page_url": self.page_url,
            "selector": self.selector,
            "screenshot_path": self.screenshot_path,
            "timestamp": self.timestamp,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "context_data": self.context_data,
        }


class ErrorHandler:
    """
    Gestionnaire centralisé des erreurs de checkout.
    
    Responsabilités:
    - Classifier les types d'erreurs
    - Déterminer l'action appropriée (retry/skip/stop)
    - Émettre les hooks pour les add-ons
    - Maintenir l'historique des erreurs de la session
    """
    
    def __init__(self, logger=None, config: Dict[str, Any] = None):
        """
        Initialise le gestionnaire d'erreurs.
        
        Args:
            logger: Instance du logger pour les messages
            config: Configuration globale (merged_config)
        """
        self.logger = logger
        self.config = config or {}
        self.error_history: List[CheckoutErrorContext] = []
        self._callbacks: List[Callable] = []
    
    def register_callback(self, callback: Callable[[CheckoutErrorContext], ErrorAction]) -> None:
        """
        Enregistre un callback appelé sur chaque erreur.
        
        Le callback reçoit le contexte d'erreur et peut retourner une ErrorAction
        pour influencer le comportement.
        
        Args:
            callback: Fonction (CheckoutErrorContext) -> ErrorAction
        """
        self._callbacks.append(callback)
    
    def handle_error(
        self,
        error: Exception | str,
        phase: str,
        step: str,
        page=None,
        selector: str = "",
        **context_data
    ) -> ErrorAction:
        """
        Gère une erreur survenue pendant le checkout.
        
        Args:
            error: L'exception ou message d'erreur
            phase: Phase actuelle (ex: "phase_3", "cart")
            step: Étape spécifique (ex: "email", "card_number")
            page: Page Playwright (pour URL et screenshot)
            selector: Sélecteur CSS/XPath impliqué
            **context_data: Données additionnelles pour le contexte
            
        Returns:
            ErrorAction indiquant quoi faire ensuite
        """
        # Créer le contexte d'erreur
        ctx = CheckoutErrorContext(
            phase=phase,
            step=step,
            error=error,
            page_url=page.url if page else "",
            selector=selector,
            context_data=context_data,
        )
        
        # Ajouter à l'historique
        self.error_history.append(ctx)
        
        # Classifier l'erreur
        error_type = self._classify_error(error)
        
        # Déterminer l'action par défaut selon le type
        action = self._determine_default_action(error_type, ctx)
        
        # Émettre le hook pour les add-ons
        emit_hook(
            "on_step_failure",
            phase=phase,
            step_name=step,
            error=str(error),
            error_type=error_type,
            context=ctx.to_dict(),
        )
        
        # Appeler les callbacks enregistrés
        for callback in self._callbacks:
            try:
                callback_action = callback(ctx)
                if callback_action:
                    action = callback_action
            except Exception as cb_error:
                if self.logger:
                    self.logger.write("WARN", f"Erreur callback: {cb_error}", "YELLOW")
        
        # Logger l'erreur selon le niveau
        self._log_error(ctx, action)

        # Second avis JEV (opt-in, advisory) : corrige l'action seulement si
        # l'opérateur a activé le suivi ET que la confiance est suffisante.
        action = self._maybe_apply_jev_advice(ctx, error_type, action)

        return action

    def _maybe_apply_jev_advice(
        self,
        ctx: CheckoutErrorContext,
        error_type: str,
        baseline_action: ErrorAction,
    ) -> ErrorAction:
        """
        Second avis JEV (opt-in, advisory, fail-open).

        - OFF par défaut (``SFOX_JEV=1`` ou ``config['jev']['enabled']``).
        - Baseline toujours souveraine : en échec JEV on garde la baseline.
        - ``follow: false`` (défaut) → avis enregistré dans
          ``ctx.context_data['jev_advice']``, action inchangée.
        - ``follow: true`` + ``confidence >= threshold`` → l'avis corrige
          l'action (opt-in explicite opérateur).

        Args:
            ctx: Contexte d'erreur enrichi (muté : jev_advice).
            error_type: Type classifié de l'erreur.
            baseline_action: Action déterministe (souveraine).

        Returns:
            Action effective (baseline sauf opt-in follow confiant).
        """
        if not is_jev_enabled(self.config):
            return baseline_action

        jev_config = self.config.get("jev", {})
        max_attempts = ctx.max_attempts or 3
        state = build_error_state_text(
            error_type=error_type,
            phase=ctx.phase,
            step=ctx.step,
            error_text=str(ctx.error),
            attempts=ctx.attempts,
            max_attempts=max_attempts,
        )
        try:
            payload = build_jev_error_route_payload(state)
        except Exception as exc:  # fail-open : jamais de crash JEV
            if self.logger:
                self.logger.write("WARN", f"JEV indisponible (fail-open): {exc}", "YELLOW")
            return baseline_action

        advice = {
            "baseline": baseline_action.value,
            "status": payload.get("status"),
            "route": payload.get("route", {}),
            "usage": payload.get("usage", {}),
            "cost": payload.get("cost", 0),
            "error": payload.get("error"),
        }
        ctx.context_data["jev_advice"] = advice
        if self.logger:
            route = advice["route"]
            self.logger.write(
                "INFO",
                f"JEV avis: baseline={advice['baseline']} "
                f"route={route.get('choice')} conf={route.get('confidence')}",
                "CYAN",
            )

        if payload.get("status") != "ok":
            return baseline_action
        if not jev_config.get("follow", False):
            return baseline_action

        route = payload.get("route", {})
        choice = route.get("choice")
        try:
            confidence = float(route.get("confidence") or 0.0)
        except (TypeError, ValueError):
            return baseline_action
        threshold = float(os.environ.get("SFOX_JEV_THRESHOLD", jev_config.get("threshold", 0.8)))
        if confidence < threshold:
            return baseline_action
        try:
            corrected = ErrorAction(choice)
        except ValueError:
            return baseline_action
        if corrected is baseline_action:
            return baseline_action
        advice["followed"] = True
        if self.logger:
            self.logger.write(
                "WARN",
                f"JEV corrige l'action: {baseline_action.value} -> {corrected.value} "
                f"(conf={confidence:.2f} >= {threshold:.2f})",
                "YELLOW",
            )
        return corrected

    def _classify_error(self, error: Exception | str) -> str:
        """
        Classifie une erreur pour déterminer son type.
        
        Returns:
            Type d'erreur: 'timeout', 'not_found', 'not_visible', 'iframe', 
                          'dropdown', 'fatal', 'network', 'unknown'
        """
        if isinstance(error, CheckoutTimeoutError):
            return "timeout"
        elif isinstance(error, SelectorNotFound):
            return "not_found"
        elif isinstance(error, ElementNotVisible):
            return "not_visible"
        elif isinstance(error, IframeNotFoundError):
            return "iframe"
        elif isinstance(error, DropdownError):
            return "dropdown"
        elif isinstance(error, CheckoutError):
            return "checkout"
        
        # Analyser le message pour les strings
        error_str = str(error).lower()
        if "timeout" in error_str:
            return "timeout"
        elif "not found" in error_str or "no element" in error_str:
            return "not_found"
        elif "not visible" in error_str or "hidden" in error_str:
            return "not_visible"
        elif "iframe" in error_str:
            return "iframe"
        elif "network" in error_str or "connection" in error_str:
            return "network"
        elif "fatal" in error_str or "critical" in error_str:
            return "fatal"
        
        return "unknown"
    
    def _determine_default_action(self, error_type: str, ctx: CheckoutErrorContext) -> ErrorAction:
        """
        Détermine l'action par défaut selon le type d'erreur.
        
        Args:
            error_type: Type classifié de l'erreur
            ctx: Contexte d'erreur
            
        Returns:
            Action recommandée
        """
        # Récupérer la config retry
        retry_config = self.config.get("retry", {})
        max_attempts = retry_config.get("field_max_attempts", 3)
        
        # Erreurs fatales → stop immédiat
        if error_type in ("fatal", "checkout"):
            return ErrorAction.STOP
        
        # Erreurs réseau → retry si pas épuisé
        if error_type == "network":
            if ctx.attempts < max_attempts:
                return ErrorAction.RETRY
            return ErrorAction.STOP
        
        # Timeout → retry 1 fois puis skip
        if error_type == "timeout":
            if ctx.attempts < 2:
                return ErrorAction.RETRY
            return ErrorAction.SKIP
        
        # Élément non trouvé/visible → skip (champ optionnel possible)
        if error_type in ("not_found", "not_visible"):
            return ErrorAction.SKIP
        
        # Iframe non trouvée → retry puis stop (paiement critique)
        if error_type == "iframe":
            if ctx.attempts < max_attempts:
                return ErrorAction.RETRY
            return ErrorAction.STOP
        
        # Dropdown → retry une fois puis skip
        if error_type == "dropdown":
            if ctx.attempts < 2:
                return ErrorAction.RETRY
            return ErrorAction.SKIP
        
        # Par défaut : retry puis stop
        if ctx.attempts < max_attempts:
            return ErrorAction.RETRY
        return ErrorAction.STOP
    
    def _log_error(self, ctx: CheckoutErrorContext, action: ErrorAction) -> None:
        """Logue l'erreur avec le niveau approprié."""
        if not self.logger:
            return
        
        action_labels = {
            ErrorAction.RETRY: ("RETRY", "YELLOW"),
            ErrorAction.SKIP: ("SKIP", "YELLOW"),
            ErrorAction.STOP: ("ERR", "RED"),
            ErrorAction.CONTINUE: ("WARN", "YELLOW"),
        }
        
        tag, color = action_labels.get(action, ("ERR", "RED"))
        
        msg = f"[{ctx.phase}/{ctx.step}] {ctx.error}"
        if ctx.selector:
            msg += f" (selector: {ctx.selector[:50]}...)"
        
        self.logger.write(tag, msg, color)
    
    def get_error_summary(self) -> Dict[str, Any]:
        """
        Retourne un résumé des erreurs de la session.
        
        Returns:
            Dict avec statistiques et liste des erreurs
        """
        by_type = {}
        by_phase = {}
        
        for ctx in self.error_history:
            error_type = self._classify_error(ctx.error)
            by_type[error_type] = by_type.get(error_type, 0) + 1
            by_phase[ctx.phase] = by_phase.get(ctx.phase, 0) + 1
        
        return {
            "total_errors": len(self.error_history),
            "by_type": by_type,
            "by_phase": by_phase,
            "errors": [e.to_dict() for e in self.error_history[-10:]],  # Dernières 10
        }
    
    def clear(self) -> None:
        """Réinitialise l'historique des erreurs."""
        self.error_history.clear()


# Fonctions utilitaires pour la détection d'erreurs sur page

def check_for_page_errors(
    page,
    config: Dict[str, Any],
    logger=None,
    check_type: str = "after_submit"
) -> Optional[str]:
    """
    Vérifie si la page contient des messages d'erreur visibles.
    
    Args:
        page: Page Playwright
        config: Configuration du site avec error_indicators
        logger: Logger optionnel
        check_type: Type de vérification ('before_phase', 'after_field', 'after_submit')
        
    Returns:
        Message d'erreur trouvé ou None
    """
    error_config = config.get("error_indicators", {})
    
    # Sélecteurs d'erreur par type de check
    selectors_by_type = {
        "before_phase": error_config.get("fatal_errors", []),
        "after_field": error_config.get("field_errors", []),
        "after_submit": error_config.get("submit_errors", []) + error_config.get("fatal_errors", []),
    }
    
    selectors = selectors_by_type.get(check_type, [])
    
    # Ajouter les sélecteurs génériques
    generic_selectors = error_config.get("generic_error_selectors", [
        ".error-message",
        ".alert-danger",
        ".field-error",
        "[class*='error']",
        "[role='alert']",
    ])
    selectors.extend(generic_selectors)
    
    # Patterns de texte à détecter
    error_patterns = error_config.get("error_text_patterns", [
        "rupture de stock",
        "out of stock",
        "épuisé",
        "indisponible",
        "unavailable",
        "sold out",
        "plus disponible",
        "erreur",
        "error",
        "échec",
        "failed",
    ])
    
    for selector in selectors:
        try:
            elements = page.locator(selector)
            count = elements.count()
            for i in range(min(count, 3)):  # Limiter à 3 éléments
                el = elements.nth(i)
                if el.is_visible():
                    text = el.text_content() or ""
                    text = text.strip()[:200]  # Limiter la longueur
                    
                    # Vérifier si le texte contient un pattern d'erreur
                    text_lower = text.lower()
                    for pattern in error_patterns:
                        if pattern in text_lower:
                            if logger:
                                logger.write("ERR", f"Erreur détectée: {text[:100]}", "RED")
                            return text
        except Exception:
            continue
    
    return None


def check_for_fatal_errors(page, config: Dict[str, Any]) -> Optional[str]:
    """
    Vérifie les erreurs fatales qui doivent stopper le checkout.
    
    Returns:
        Message d'erreur fatale ou None
    """
    fatal_config = config.get("error_indicators", {}).get("fatal_errors_config", {})
    
    # Patterns d'erreurs fatales
    fatal_patterns = fatal_config.get("patterns", [
        "votre session a expiré",
        "session expired",
        "produit épuisé",
        "product sold out",
        "panier vide",
        "cart is empty",
        "paiement refusé",
        "payment declined",
        "carte invalide",
        "invalid card",
    ])
    
    try:
        body_text = page.evaluate("document.body.innerText || ''").lower()
        for pattern in fatal_patterns:
            if pattern in body_text:
                return pattern
    except Exception:
        pass
    
    return None


__all__ = [
    "ErrorAction",
    "CheckoutErrorContext",
    "ErrorHandler",
    "check_for_page_errors",
    "check_for_fatal_errors",
]
