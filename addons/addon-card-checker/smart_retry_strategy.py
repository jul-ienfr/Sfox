"""
Smart Retry Strategy - Stratégie de retry intelligente avec backoff adaptatif.

Gère automatiquement les retries selon :
- Type d'erreur (network, timeout, rate limit, etc.)
- Historique de succès/échec
- Backoff exponentiel avec jitter
- Circuit breaker pour éviter les retries inutiles

Amélioration #2
"""

import logging
import time
import random
from dataclasses import dataclass, field
from typing import Optional, Callable, Any, Dict
from enum import Enum
from datetime import datetime, timedelta

logger = logging.getLogger("addon-card-checker.smart_retry_strategy")


class ErrorCategory(Enum):
    """Catégories d'erreurs pour adapter la stratégie de retry."""
    NETWORK = "network"  # Erreurs réseau (timeout, connection refused)
    RATE_LIMIT = "rate_limit"  # Rate limiting
    SERVER_ERROR = "server_error"  # 5xx errors
    CLIENT_ERROR = "client_error"  # 4xx errors (ne pas retry)
    CAPTCHA = "captcha"  # CAPTCHA détecté
    AUTH_ERROR = "auth_error"  # Erreur d'authentification (ne pas retry)
    UNKNOWN = "unknown"  # Erreur inconnue


class CircuitState(Enum):
    """États du circuit breaker."""
    CLOSED = "closed"  # Normal, requests passent
    OPEN = "open"  # Circuit ouvert, fail fast
    HALF_OPEN = "half_open"  # Test de récupération


@dataclass
class RetryConfig:
    """Configuration de la stratégie de retry."""
    max_retries: int = 3
    base_delay_ms: int = 1000  # Délai de base (1s)
    max_delay_ms: int = 60000  # Délai maximum (60s)
    exponential_base: float = 2.0  # Base pour backoff exponentiel
    jitter: bool = True  # Ajouter du jitter aléatoire

    # Circuit breaker
    circuit_breaker_enabled: bool = True
    failure_threshold: int = 5  # Nombre d'échecs avant ouverture
    recovery_timeout_s: int = 60  # Temps avant test de récupération
    success_threshold: int = 2  # Succès nécessaires pour fermer le circuit

    # Retry selon catégorie d'erreur
    retry_on_network: bool = True
    retry_on_rate_limit: bool = True
    retry_on_server_error: bool = True
    retry_on_captcha: bool = False  # Pas de retry sur CAPTCHA
    retry_on_client_error: bool = False  # Pas de retry sur 4xx
    retry_on_auth_error: bool = False  # Pas de retry sur auth


@dataclass
class RetryStats:
    """Statistiques de retry pour un endpoint/BIN."""
    total_attempts: int = 0
    total_retries: int = 0
    successful_retries: int = 0
    failed_retries: int = 0
    last_attempt: Optional[float] = None

    # Circuit breaker
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    circuit_state: CircuitState = CircuitState.CLOSED
    circuit_opened_at: Optional[float] = None

    # Historique récent
    recent_errors: list = field(default_factory=list)  # Deque des 20 dernières erreurs


@dataclass
class RetryResult:
    """Résultat d'une tentative avec retry."""
    success: bool
    result: Any = None
    error: Optional[Exception] = None
    attempts: int = 0
    total_delay_ms: int = 0
    error_category: Optional[ErrorCategory] = None
    circuit_opened: bool = False


class SmartRetryStrategy:
    """
    Stratégie de retry intelligente avec circuit breaker.

    Features:
    - Backoff exponentiel avec jitter
    - Retry adaptatif selon le type d'erreur
    - Circuit breaker pour éviter les retries inutiles
    - Statistiques par endpoint/BIN
    - Détection automatique de catégorie d'erreur
    """

    def __init__(self, config: Optional[RetryConfig] = None):
        """
        Initialize smart retry strategy.

        Args:
            config: Configuration de retry (utilise défaut si None)
        """
        self.config = config or RetryConfig()

        # Stats par clé (endpoint, BIN, etc.)
        self.stats: Dict[str, RetryStats] = {}

        logger.info(f"Smart Retry Strategy initialized (max_retries={self.config.max_retries})")

    def _get_stats(self, key: str) -> RetryStats:
        """Récupère ou crée les stats pour une clé."""
        if key not in self.stats:
            self.stats[key] = RetryStats()
        return self.stats[key]

    def _categorize_error(self, error: Exception) -> ErrorCategory:
        """
        Catégorise une erreur.

        Args:
            error: Exception à catégoriser

        Returns:
            Catégorie d'erreur
        """
        error_str = str(error).lower()
        error_type = type(error).__name__.lower()

        # Network errors
        if any(kw in error_str for kw in ["timeout", "connection", "network", "unreachable"]):
            return ErrorCategory.NETWORK
        if any(kw in error_type for kw in ["timeout", "connection"]):
            return ErrorCategory.NETWORK

        # Rate limiting
        if any(kw in error_str for kw in ["rate limit", "too many requests", "429"]):
            return ErrorCategory.RATE_LIMIT

        # CAPTCHA
        if any(kw in error_str for kw in ["captcha", "recaptcha", "hcaptcha"]):
            return ErrorCategory.CAPTCHA

        # Auth errors
        if any(kw in error_str for kw in ["unauthorized", "401", "forbidden", "403"]):
            return ErrorCategory.AUTH_ERROR

        # Client errors (4xx)
        if any(kw in error_str for kw in ["400", "404", "client error"]):
            return ErrorCategory.CLIENT_ERROR

        # Server errors (5xx)
        if any(kw in error_str for kw in ["500", "502", "503", "504", "server error"]):
            return ErrorCategory.SERVER_ERROR

        return ErrorCategory.UNKNOWN

    def _should_retry(self, error_category: ErrorCategory) -> bool:
        """
        Détermine si on doit retry selon la catégorie d'erreur.

        Args:
            error_category: Catégorie d'erreur

        Returns:
            True si retry recommandé
        """
        retry_map = {
            ErrorCategory.NETWORK: self.config.retry_on_network,
            ErrorCategory.RATE_LIMIT: self.config.retry_on_rate_limit,
            ErrorCategory.SERVER_ERROR: self.config.retry_on_server_error,
            ErrorCategory.CAPTCHA: self.config.retry_on_captcha,
            ErrorCategory.CLIENT_ERROR: self.config.retry_on_client_error,
            ErrorCategory.AUTH_ERROR: self.config.retry_on_auth_error,
            ErrorCategory.UNKNOWN: True  # Retry par défaut sur erreur inconnue
        }

        return retry_map.get(error_category, True)

    def _calculate_delay(self, attempt: int, error_category: ErrorCategory) -> int:
        """
        Calcule le délai de retry avec backoff exponentiel.

        Args:
            attempt: Numéro de la tentative (0-indexed)
            error_category: Catégorie d'erreur

        Returns:
            Délai en millisecondes
        """
        # Base delay selon catégorie
        base_delay = self.config.base_delay_ms

        # Délai plus long pour rate limiting
        if error_category == ErrorCategory.RATE_LIMIT:
            base_delay *= 5  # 5x plus long

        # Backoff exponentiel
        delay = base_delay * (self.config.exponential_base ** attempt)

        # Ajouter jitter (±25% aléatoire)
        if self.config.jitter:
            jitter_factor = random.uniform(0.75, 1.25)
            delay *= jitter_factor

        # Clamp entre min et max
        delay = max(self.config.base_delay_ms, min(delay, self.config.max_delay_ms))

        return int(delay)

    def _check_circuit_breaker(self, key: str) -> bool:
        """
        Vérifie l'état du circuit breaker.

        Args:
            key: Clé (endpoint/BIN)

        Returns:
            True si la requête peut passer, False si circuit ouvert
        """
        if not self.config.circuit_breaker_enabled:
            return True

        stats = self._get_stats(key)

        # Circuit fermé : OK
        if stats.circuit_state == CircuitState.CLOSED:
            return True

        # Circuit ouvert : vérifier si on doit tester la récupération
        if stats.circuit_state == CircuitState.OPEN:
            if stats.circuit_opened_at:
                time_since_open = time.time() - stats.circuit_opened_at
                if time_since_open >= self.config.recovery_timeout_s:
                    # Passer en half-open pour tester
                    stats.circuit_state = CircuitState.HALF_OPEN
                    logger.info(f"Circuit breaker {key}: OPEN -> HALF_OPEN (testing recovery)")
                    return True
            return False

        # Half-open : autoriser la tentative de test
        if stats.circuit_state == CircuitState.HALF_OPEN:
            return True

        return False

    def _update_circuit_breaker(self, key: str, success: bool):
        """
        Met à jour l'état du circuit breaker.

        Args:
            key: Clé (endpoint/BIN)
            success: True si succès, False si échec
        """
        if not self.config.circuit_breaker_enabled:
            return

        stats = self._get_stats(key)

        if success:
            stats.consecutive_successes += 1
            stats.consecutive_failures = 0

            # Si half-open et assez de succès → fermer
            if stats.circuit_state == CircuitState.HALF_OPEN:
                if stats.consecutive_successes >= self.config.success_threshold:
                    stats.circuit_state = CircuitState.CLOSED
                    logger.info(f"Circuit breaker {key}: HALF_OPEN -> CLOSED (recovered)")
        else:
            stats.consecutive_failures += 1
            stats.consecutive_successes = 0

            # Si closed et trop d'échecs → ouvrir
            if stats.circuit_state == CircuitState.CLOSED:
                if stats.consecutive_failures >= self.config.failure_threshold:
                    stats.circuit_state = CircuitState.OPEN
                    stats.circuit_opened_at = time.time()
                    logger.warning(f"Circuit breaker {key}: CLOSED -> OPEN (too many failures)")

            # Si half-open et échec → ré-ouvrir
            elif stats.circuit_state == CircuitState.HALF_OPEN:
                stats.circuit_state = CircuitState.OPEN
                stats.circuit_opened_at = time.time()
                logger.warning(f"Circuit breaker {key}: HALF_OPEN -> OPEN (recovery failed)")

    def execute_with_retry(
        self,
        func: Callable,
        key: str,
        *args,
        **kwargs
    ) -> RetryResult:
        """
        Exécute une fonction avec retry intelligent.

        Args:
            func: Fonction à exécuter
            key: Clé pour les stats (endpoint, BIN, etc.)
            *args, **kwargs: Arguments pour la fonction

        Returns:
            RetryResult avec résultat et métadonnées
        """
        stats = self._get_stats(key)
        stats.total_attempts += 1
        stats.last_attempt = time.time()

        # Vérifier circuit breaker
        if not self._check_circuit_breaker(key):
            logger.warning(f"Circuit breaker OPEN for {key}, failing fast")
            return RetryResult(
                success=False,
                error=Exception("Circuit breaker is OPEN"),
                circuit_opened=True
            )

        result = RetryResult(success=False)
        total_delay = 0

        for attempt in range(self.config.max_retries + 1):
            result.attempts = attempt + 1

            try:
                # Exécuter la fonction
                result.result = func(*args, **kwargs)
                result.success = True

                # Mettre à jour circuit breaker
                self._update_circuit_breaker(key, success=True)

                if attempt > 0:
                    stats.successful_retries += 1
                    logger.info(f"Retry successful for {key} after {attempt} attempts")

                result.total_delay_ms = total_delay
                return result

            except Exception as e:
                result.error = e
                result.error_category = self._categorize_error(e)

                # Dernier essai ou ne pas retry cette erreur
                if attempt >= self.config.max_retries or not self._should_retry(result.error_category):
                    stats.failed_retries += 1
                    self._update_circuit_breaker(key, success=False)

                    logger.error(
                        f"All retries exhausted for {key} "
                        f"(category={result.error_category.value}, attempts={attempt + 1}): {e}"
                    )
                    result.total_delay_ms = total_delay
                    return result

                # Calculer délai et attendre
                delay_ms = self._calculate_delay(attempt, result.error_category)
                total_delay += delay_ms

                stats.total_retries += 1
                stats.recent_errors.append({
                    "timestamp": time.time(),
                    "error": str(e),
                    "category": result.error_category.value,
                    "attempt": attempt + 1
                })

                # Garder seulement les 20 dernières erreurs
                if len(stats.recent_errors) > 20:
                    stats.recent_errors.pop(0)

                logger.warning(
                    f"Retry {attempt + 1}/{self.config.max_retries} for {key} "
                    f"(category={result.error_category.value}, delay={delay_ms}ms): {e}"
                )

                time.sleep(delay_ms / 1000.0)

        # Ne devrait jamais arriver ici
        result.total_delay_ms = total_delay
        return result

    def get_stats(self, key: Optional[str] = None) -> Dict:
        """
        Récupère les statistiques.

        Args:
            key: Clé spécifique (None = toutes les stats)

        Returns:
            Dictionnaire de statistiques
        """
        if key:
            stats = self._get_stats(key)
            return {
                "total_attempts": stats.total_attempts,
                "total_retries": stats.total_retries,
                "successful_retries": stats.successful_retries,
                "failed_retries": stats.failed_retries,
                "retry_rate": stats.total_retries / max(stats.total_attempts, 1),
                "success_rate": stats.successful_retries / max(stats.total_retries, 1) if stats.total_retries > 0 else 0,
                "circuit_state": stats.circuit_state.value,
                "consecutive_failures": stats.consecutive_failures,
                "recent_errors": stats.recent_errors[-5:]  # 5 dernières erreurs
            }

        return {
            key: {
                "total_attempts": s.total_attempts,
                "total_retries": s.total_retries,
                "retry_rate": s.total_retries / max(s.total_attempts, 1),
                "circuit_state": s.circuit_state.value
            }
            for key, s in self.stats.items()
        }

    def reset_circuit_breaker(self, key: str):
        """
        Réinitialise manuellement le circuit breaker.

        Args:
            key: Clé à réinitialiser
        """
        if key in self.stats:
            stats = self.stats[key]
            stats.circuit_state = CircuitState.CLOSED
            stats.consecutive_failures = 0
            stats.consecutive_successes = 0
            stats.circuit_opened_at = None
            logger.info(f"Circuit breaker manually reset for {key}")


# Export
__all__ = ['SmartRetryStrategy', 'RetryConfig', 'RetryResult', 'ErrorCategory', 'CircuitState']
