"""
Common utilities for Card Checker API blueprints.
"""

import logging
from flask import current_app, jsonify, request
from typing import Dict, Any, Optional

logger = logging.getLogger("addon-card-checker.api.utils")


def get_managers() -> Dict[str, Any]:
    """
    Get all managers from app context.

    Returns:
        Dictionary with all available managers
    """
    ext = current_app.extensions.get('card_checker', {})
    return {
        'card_manager': ext.get('card_manager'),
        'profile_generator': ext.get('profile_generator'),
        'test_runner': ext.get('test_runner'),
        'result_tracker': ext.get('result_tracker'),
        'error_detector': ext.get('error_detector'),
        'screenshot_manager': ext.get('screenshot_manager'),
        'log_manager': ext.get('log_manager'),
        'config': ext.get('config', {})
    }


def get_extension() -> Dict[str, Any]:
    """
    Get the card_checker extension dictionary.

    Returns:
        Extension dictionary or empty dict
    """
    return current_app.extensions.get('card_checker', {})


def is_module_loaded(module_name: str) -> bool:
    """
    Check if an optional module is loaded.

    Args:
        module_name: Name of the module to check

    Returns:
        True if module is loaded, False otherwise
    """
    ext = get_extension()
    return module_name in ext.get('loaded_modules', [])


def get_optional_module(module_name: str) -> Optional[Any]:
    """
    Get an optional module manager, or None if not loaded.

    Args:
        module_name: Name of the module to get

    Returns:
        Module manager instance or None
    """
    ext = get_extension()
    if module_name not in ext.get('loaded_modules', []):
        return None
    return ext.get(module_name)


def require_module(module_name: str):
    """
    Decorator to require a module to be loaded.

    Args:
        module_name: Name of the required module

    Returns:
        Decorator function
    """
    def decorator(f):
        def wrapper(*args, **kwargs):
            if not is_module_loaded(module_name):
                return jsonify({
                    "error": f"Module '{module_name}' not loaded",
                    "hint": f"Enable it in config: modules.{module_name} = true"
                }), 503
            return f(*args, **kwargs)
        wrapper.__name__ = f.__name__
        return wrapper
    return decorator


def require_admin(f):
    """
    Decorator to restrict access to admin-only endpoints.

    Checks for a valid admin token in the X-Admin-Token header.
    Localhost requests still require an admin token if one is configured.
    """
    from functools import wraps
    import secrets as _secrets

    @wraps(f)
    def wrapper(*args, **kwargs):
        ext = get_extension()
        config = ext.get('config', {})
        admin_token = config.get('admin_token')

        # If admin_token is configured, always require it regardless of source
        if admin_token:
            provided_token = request.headers.get('X-Admin-Token', '')
            if provided_token and _secrets.compare_digest(provided_token, admin_token):
                return f(*args, **kwargs)
            return jsonify({
                "error": "Admin access required",
                "hint": "Set X-Admin-Token header with valid token"
            }), 403

        # No admin_token configured: allow localhost only (initial setup)
        remote_addr = request.remote_addr
        if remote_addr in ('127.0.0.1', '::1'):
            return f(*args, **kwargs)

        return jsonify({
            "error": "Admin access required",
            "hint": "Configure admin_token in card checker config, then set X-Admin-Token header"
        }), 403

    return wrapper


def sanitize_csv_field(value: str) -> str:
    """
    Sanitize a CSV field to prevent CSV injection (formula injection).

    Prefixes dangerous characters (=, +, -, @, \\t, \\r) with a single quote
    to prevent spreadsheet formula execution.

    Args:
        value: The field value to sanitize

    Returns:
        Sanitized field value
    """
    if isinstance(value, str) and value and value[0] in ('=', '+', '-', '@', '\t', '\r'):
        return f"'{value}"
    return value


def success_response(data: Any, message: str = None, status_code: int = 200):
    """
    Create a standardized success response.

    Args:
        data: Data to return
        message: Optional success message
        status_code: HTTP status code

    Returns:
        Flask response tuple
    """
    response = {"success": True}

    if message:
        response["message"] = message

    if isinstance(data, dict):
        response.update(data)
    else:
        response["data"] = data

    return jsonify(response), status_code


def error_response(error: str, details: Any = None, status_code: int = 400):
    """
    Create a standardized error response.

    Args:
        error: Error message
        details: Optional error details
        status_code: HTTP status code

    Returns:
        Flask response tuple
    """
    response = {
        "success": False,
        "error": error
    }

    if details:
        response["details"] = details

    return jsonify(response), status_code


def validate_required_fields(data: dict, required_fields: list) -> Optional[tuple]:
    """
    Validate that required fields are present in data.

    Args:
        data: Data dictionary to validate
        required_fields: List of required field names

    Returns:
        Error response tuple if validation fails, None otherwise
    """
    missing_fields = [field for field in required_fields if field not in data]

    if missing_fields:
        return error_response(
            "Missing required fields",
            {"missing_fields": missing_fields},
            400
        )

    return None


def get_socketio():
    """
    Get SocketIO instance from app extensions.

    Returns:
        SocketIO instance or None
    """
    return current_app.extensions.get('socketio')


def emit_event(event_name: str, data: dict, room: str = None):
    """
    Emit a SocketIO event if available.

    Args:
        event_name: Name of the event
        data: Event data
        room: Optional room to emit to
    """
    socketio = get_socketio()
    if socketio:
        try:
            if room:
                socketio.emit(event_name, data, room=room)
            else:
                socketio.emit(event_name, data)
        except Exception as e:
            logger.warning(f"Failed to emit event {event_name}: {e}")


def log_api_call(endpoint: str, method: str, data: dict = None):
    """
    Log an API call for debugging.

    Args:
        endpoint: Endpoint path
        method: HTTP method
        data: Optional request data
    """
    logger.debug(f"API Call: {method} {endpoint}", extra={
        "endpoint": endpoint,
        "method": method,
        "data": data
    })
