"""
thread_registry.py — Thread registry for the dashboard server.

Tracks all daemon threads so they can be monitored and gracefully
shut down. Prevents "ghost threads" that silently fail and can never
be joined on shutdown.

Usage:
    from addons.addon-dashboard.utils.thread_registry import register_thread, shutdown_all

    t = threading.Thread(target=my_func, daemon=True)
    register_thread(t, name="background_sync")
    t.start()

    # On shutdown:
    shutdown_all(timeout=2.0)
"""
import logging
import threading
from typing import Optional

_logger = logging.getLogger("dashboard")

_registry_lock = threading.Lock()
_registry: list[tuple[threading.Thread, str]] = []


def register_thread(t: threading.Thread, name: str = "") -> threading.Thread:
    """
    Register a thread in the global registry.
    Returns the thread for chaining convenience.

    Args:
        t: The thread to register.
        name: Human-readable name for diagnostics.

    Returns:
        The same thread t.
    """
    label = name or getattr(t, "name", str(id(t)))
    with _registry_lock:
        # Purge dead threads to prevent unbounded growth
        _registry[:] = [(th, n) for th, n in _registry if th.is_alive()]
        _registry.append((t, label))
    return t


def active_threads() -> list[tuple[str, bool]]:
    """Return list of (name, is_alive) for all registered threads."""
    with _registry_lock:
        return [(n, th.is_alive()) for th, n in _registry]


def shutdown_all(timeout: float = 2.0) -> None:
    """
    Join all registered threads with a timeout.
    Logs any thread that did not finish in time.

    Args:
        timeout: Maximum wait per thread in seconds.
    """
    with _registry_lock:
        threads = list(_registry)

    for t, name in threads:
        if t.is_alive():
            _logger.debug(f"Waiting for thread '{name}' to finish...")
            t.join(timeout=timeout)
            if t.is_alive():
                _logger.warning(f"Thread '{name}' did not finish within {timeout}s — forcing shutdown")

    _logger.info("Thread registry: shutdown complete")
