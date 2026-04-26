"""
safe_call.py — Exception wrapper with structured logging.

Usage:
    result = safe_call(some_function, arg1, arg2, default={}, log_prefix="my_handler")

All silent `except: pass` patterns should be replaced with calls to safe_call()
or with explicit `except Exception as e: _logger.warning(...)`.
"""
import logging
from typing import Any, Callable, Optional

_logger = logging.getLogger("dashboard")


def safe_call(
    fn: Callable,
    *args,
    default: Any = None,
    log_prefix: str = "",
    log_level: str = "warning",
    **kwargs,
) -> Any:
    """
    Call fn(*args, **kwargs), returning default on any exception.
    Logs the exception at the specified level instead of swallowing it silently.

    Args:
        fn: The callable to invoke.
        *args: Positional arguments forwarded to fn.
        default: Value returned if fn raises. Defaults to None.
        log_prefix: Prefix for the log message (e.g. function or module name).
        log_level: "debug" | "warning" | "error" (default: "warning").
        **kwargs: Keyword arguments forwarded to fn.

    Returns:
        fn(*args, **kwargs) on success, or default on exception.
    """
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        prefix = f"[{log_prefix}] " if log_prefix else ""
        msg = f"{prefix}{fn.__name__ if hasattr(fn, '__name__') else fn} failed: {e}"
        getattr(_logger, log_level, _logger.warning)(msg)
        return default


def safe_json_load(path, default=None, log_prefix="json_load"):
    """
    Load a JSON file with retry/backoff on OSError or JSONDecodeError.
    Returns default if all attempts fail.
    """
    import json
    import time
    from pathlib import Path

    retries = 3
    backoff = 0.1
    last_error = None

    for attempt in range(retries):
        try:
            with open(Path(path), "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            last_error = e
            if attempt < retries - 1:
                time.sleep(backoff * (2 ** attempt))

    _logger.warning(f"[{log_prefix}] Failed to load {path} after {retries} attempts: {last_error}")
    return default
