"""
Structured Logger - Logging structuré avec correlation IDs et contexte.

Facilite le tracking des requêtes à travers tout le système.
Output JSON pour parsing et analyse automatique.

Amélioration #6
"""

import logging
import json
import uuid
import time
import traceback
from typing import Dict, Any, Optional
from datetime import datetime
from contextvars import ContextVar
from pathlib import Path

# Context variable pour correlation ID (thread-safe)
correlation_id_var: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)
session_id_var: ContextVar[Optional[str]] = ContextVar('session_id', default=None)


class StructuredLogger:
    """
    Logger structuré avec support JSON et correlation IDs.

    Features:
    - Output JSON structuré
    - Correlation ID automatique
    - Context enrichment (session, user, etc.)
    - Performance tracking
    - Error tracking avec stack trace
    - Multiple outputs (file, console, external)
    """

    def __init__(
        self,
        name: str,
        log_level: str = "INFO",
        json_output: bool = True,
        console_output: bool = True,
        file_output: Optional[Path] = None,
        include_timestamp: bool = True,
        include_caller: bool = True
    ):
        """
        Initialize structured logger.

        Args:
            name: Nom du logger
            log_level: Niveau de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            json_output: Si True, output en JSON
            console_output: Si True, log vers console
            file_output: Chemin du fichier de log (optionnel)
            include_timestamp: Inclure timestamp
            include_caller: Inclure info du caller
        """
        self.name = name
        self.json_output = json_output
        self.include_timestamp = include_timestamp
        self.include_caller = include_caller

        # Logger Python standard
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, log_level.upper()))
        self.logger.handlers.clear()

        # Handler console
        if console_output:
            console_handler = logging.StreamHandler()
            console_handler.setFormatter(self._get_formatter())
            self.logger.addHandler(console_handler)

        # Handler fichier
        if file_output:
            file_output.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(file_output)
            file_handler.setFormatter(self._get_formatter())
            self.logger.addHandler(file_handler)

    def _get_formatter(self) -> logging.Formatter:
        """Retourne le formatter approprié."""
        if self.json_output:
            return JsonFormatter()
        return logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

    def _build_log_entry(
        self,
        level: str,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: Optional[Exception] = None
    ) -> Dict[str, Any]:
        """
        Construit une entrée de log structurée.

        Args:
            level: Niveau de log
            message: Message
            extra: Données supplémentaires
            exc_info: Exception si présente

        Returns:
            Dictionnaire structuré
        """
        entry = {
            "level": level,
            "message": message,
            "logger": self.name
        }

        # Timestamp
        if self.include_timestamp:
            entry["timestamp"] = datetime.utcnow().isoformat()
            entry["timestamp_ms"] = int(time.time() * 1000)

        # Correlation IDs
        correlation_id = correlation_id_var.get()
        if correlation_id:
            entry["correlation_id"] = correlation_id

        session_id = session_id_var.get()
        if session_id:
            entry["session_id"] = session_id

        # Caller info
        if self.include_caller:
            import inspect
            frame = inspect.currentframe()
            if frame and frame.f_back and frame.f_back.f_back:
                caller_frame = frame.f_back.f_back
                entry["caller"] = {
                    "file": caller_frame.f_code.co_filename,
                    "function": caller_frame.f_code.co_name,
                    "line": caller_frame.f_lineno
                }

        # Extra data
        if extra:
            entry["data"] = extra

        # Exception info
        if exc_info:
            entry["exception"] = {
                "type": type(exc_info).__name__,
                "message": str(exc_info),
                "traceback": traceback.format_exc()
            }

        return entry

    def debug(self, message: str, **extra):
        """Log debug."""
        entry = self._build_log_entry("DEBUG", message, extra)
        self.logger.debug(json.dumps(entry) if self.json_output else message, extra=extra)

    def info(self, message: str, **extra):
        """Log info."""
        entry = self._build_log_entry("INFO", message, extra)
        self.logger.info(json.dumps(entry) if self.json_output else message, extra=extra)

    def warning(self, message: str, **extra):
        """Log warning."""
        entry = self._build_log_entry("WARNING", message, extra)
        self.logger.warning(json.dumps(entry) if self.json_output else message, extra=extra)

    def error(self, message: str, exc_info: Optional[Exception] = None, **extra):
        """Log error."""
        entry = self._build_log_entry("ERROR", message, extra, exc_info)
        self.logger.error(json.dumps(entry) if self.json_output else message, extra=extra)

    def critical(self, message: str, exc_info: Optional[Exception] = None, **extra):
        """Log critical."""
        entry = self._build_log_entry("CRITICAL", message, extra, exc_info)
        self.logger.critical(json.dumps(entry) if self.json_output else message, extra=extra)

    def log_event(
        self,
        event_type: str,
        message: str,
        level: str = "INFO",
        **data
    ):
        """
        Log un événement structuré.

        Args:
            event_type: Type d'événement (test_started, test_completed, etc.)
            message: Message
            level: Niveau de log
            **data: Données de l'événement
        """
        extra = {"event_type": event_type, **data}
        entry = self._build_log_entry(level, message, extra)

        log_method = getattr(self.logger, level.lower())
        log_method(json.dumps(entry) if self.json_output else message, extra=extra)

    def log_performance(
        self,
        operation: str,
        duration_ms: float,
        success: bool = True,
        **extra
    ):
        """
        Log une métrique de performance.

        Args:
            operation: Nom de l'opération
            duration_ms: Durée en millisecondes
            success: Si l'opération a réussi
            **extra: Données supplémentaires
        """
        perf_data = {
            "operation": operation,
            "duration_ms": duration_ms,
            "success": success,
            **extra
        }
        self.log_event("performance", f"{operation} completed in {duration_ms:.2f}ms", data=perf_data)

    def log_test_started(
        self,
        card_id: str,
        site: str,
        **extra
    ):
        """Log le début d'un test."""
        self.log_event(
            "test_started",
            f"Test started: {card_id} on {site}",
            card_id=card_id,
            site=site,
            **extra
        )

    def log_test_completed(
        self,
        card_id: str,
        site: str,
        status: str,
        duration_ms: float,
        **extra
    ):
        """Log la fin d'un test."""
        self.log_event(
            "test_completed",
            f"Test completed: {card_id} on {site} - {status}",
            card_id=card_id,
            site=site,
            status=status,
            duration_ms=duration_ms,
            **extra
        )

    def log_test_error(
        self,
        card_id: str,
        site: str,
        error: str,
        exc_info: Optional[Exception] = None,
        **extra
    ):
        """Log une erreur de test."""
        self.error(
            f"Test error: {card_id} on {site} - {error}",
            exc_info=exc_info,
            card_id=card_id,
            site=site,
            error=error,
            **extra
        )


class JsonFormatter(logging.Formatter):
    """Formatter JSON pour logging standard."""

    def format(self, record: logging.LogRecord) -> str:
        """Formate un LogRecord en JSON."""
        log_data = {
            "timestamp": datetime.utcnow().isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage()
        }

        # Ajouter correlation IDs
        correlation_id = correlation_id_var.get()
        if correlation_id:
            log_data["correlation_id"] = correlation_id

        session_id = session_id_var.get()
        if session_id:
            log_data["session_id"] = session_id

        # Ajouter exception si présente
        if record.exc_info:
            log_data["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
                "traceback": self.formatException(record.exc_info)
            }

        # Ajouter extra fields
        for key, value in record.__dict__.items():
            if key not in ['name', 'msg', 'args', 'created', 'filename', 'funcName',
                          'levelname', 'levelno', 'lineno', 'module', 'msecs',
                          'message', 'pathname', 'process', 'processName',
                          'relativeCreated', 'thread', 'threadName', 'exc_info',
                          'exc_text', 'stack_info']:
                log_data[key] = value

        return json.dumps(log_data)


class CorrelationContext:
    """
    Context manager pour correlation ID.

    Usage:
        with CorrelationContext():
            logger.info("This log has a correlation ID")
    """

    def __init__(self, correlation_id: Optional[str] = None, session_id: Optional[str] = None):
        """
        Initialize context.

        Args:
            correlation_id: ID de corrélation (généré si None)
            session_id: ID de session (optionnel)
        """
        self.correlation_id = correlation_id or str(uuid.uuid4())
        self.session_id = session_id
        self._correlation_token = None
        self._session_token = None

    def __enter__(self):
        """Entre dans le contexte."""
        self._correlation_token = correlation_id_var.set(self.correlation_id)
        if self.session_id:
            self._session_token = session_id_var.set(self.session_id)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Sort du contexte."""
        if self._correlation_token:
            correlation_id_var.reset(self._correlation_token)
        if self._session_token:
            session_id_var.reset(self._session_token)


class PerformanceTimer:
    """
    Context manager pour mesurer et logger les performances.

    Usage:
        with PerformanceTimer(logger, "expensive_operation"):
            # code à mesurer
            ...
    """

    def __init__(
        self,
        logger: StructuredLogger,
        operation: str,
        log_on_exit: bool = True,
        **extra
    ):
        """
        Initialize timer.

        Args:
            logger: StructuredLogger instance
            operation: Nom de l'opération
            log_on_exit: Si True, log automatiquement à la fin
            **extra: Données supplémentaires
        """
        self.logger = logger
        self.operation = operation
        self.log_on_exit = log_on_exit
        self.extra = extra
        self.start_time = None
        self.duration_ms = None

    def __enter__(self):
        """Démarre le timer."""
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Arrête le timer et log."""
        self.duration_ms = (time.time() - self.start_time) * 1000

        if self.log_on_exit:
            success = exc_type is None
            self.logger.log_performance(
                self.operation,
                self.duration_ms,
                success=success,
                **self.extra
            )


def get_logger(
    name: str,
    log_level: str = "INFO",
    json_output: bool = True,
    file_output: Optional[Path] = None
) -> StructuredLogger:
    """
    Factory function pour créer un StructuredLogger.

    Args:
        name: Nom du logger
        log_level: Niveau de log
        json_output: Output en JSON
        file_output: Chemin du fichier de log

    Returns:
        StructuredLogger configuré
    """
    return StructuredLogger(
        name=name,
        log_level=log_level,
        json_output=json_output,
        file_output=file_output
    )


def set_correlation_id(correlation_id: str):
    """Définit le correlation ID pour le contexte actuel."""
    correlation_id_var.set(correlation_id)


def get_correlation_id() -> Optional[str]:
    """Récupère le correlation ID du contexte actuel."""
    return correlation_id_var.get()


def set_session_id(session_id: str):
    """Définit le session ID pour le contexte actuel."""
    session_id_var.set(session_id)


def get_session_id() -> Optional[str]:
    """Récupère le session ID du contexte actuel."""
    return session_id_var.get()


# Export
__all__ = [
    'StructuredLogger',
    'CorrelationContext',
    'PerformanceTimer',
    'get_logger',
    'set_correlation_id',
    'get_correlation_id',
    'set_session_id',
    'get_session_id'
]
