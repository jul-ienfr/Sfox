"""
Card Checker API - Modular Blueprint Architecture.

This package contains the refactored API endpoints split into logical blueprints:
- cards_bp: Card CRUD and import operations
- profiles_bp: Profile generation and management
- tests_bp: Test execution and session management
- results_bp: Test results analysis and querying
- export_bp: Data export endpoints
- config_bp: Configuration and dashboard
- monitoring_bp: Health checks, logs, screenshots, errors
- security_bp: Security and audit features
- advanced_bp: Advanced features (BIN, 3DS, Smart)
- extended_bp: Extended features (BIN-DB, webhooks, schedule)
- auth_bp: Authentication testing
- modules_bp: Optional modules (Quality, AVS, Refunds, Corporate, ML)
- analysis_bp: Analysis and recommendations
- maintenance_bp: Cache, reset, cleanup operations
"""

import logging
from flask import Flask, request, jsonify

logger = logging.getLogger("addon-card-checker.api")


# File upload routes that legitimately use multipart/form-data
_FILE_UPLOAD_ROUTES = {'/api/card-checker/cards/import'}


def _add_csrf_protection(app: Flask):
    """
    Add CSRF protection for API routes via Content-Type enforcement.

    For state-changing requests (POST/PUT/PATCH/DELETE), requires either:
    - Content-Type: application/json (triggers CORS preflight)
    - Content-Type: multipart/form-data (only for whitelisted file upload routes)

    This prevents cross-origin CSRF attacks because HTML forms cannot
    send application/json without a CORS preflight check.
    """

    @app.before_request
    def csrf_content_type_check():
        # Only check state-changing methods
        if request.method not in ('POST', 'PUT', 'PATCH', 'DELETE'):
            return None

        # Only check our API routes
        if not request.path.startswith('/api/card-checker'):
            return None

        content_type = request.content_type or ''

        # Allow application/json (CSRF-safe: triggers CORS preflight)
        if 'application/json' in content_type:
            return None

        # Allow multipart/form-data only on file upload routes
        if 'multipart/form-data' in content_type:
            if request.path in _FILE_UPLOAD_ROUTES:
                return None

        # Allow empty body on DELETE (no Content-Type needed)
        if request.method == 'DELETE' and not request.data:
            return None

        return jsonify({
            "error": "Invalid Content-Type",
            "hint": "API requests must use Content-Type: application/json"
        }), 415


def _add_security_headers(app: Flask):
    """
    Add security headers to all API responses.

    These headers protect against common web attacks:
    - MIME sniffing, clickjacking, XSS reflection
    """

    @app.after_request
    def set_security_headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        return response


def register_api_blueprints(app: Flask, ext: dict, socketio=None):
    """
    Register all Card Checker API blueprints.

    This function replaces the old monolithic api.py approach with a modular
    blueprint architecture for better maintainability.

    Args:
        app: Flask application instance
        ext: Extension dictionary containing managers and config
        socketio: Optional SocketIO instance for real-time updates

    Returns:
        List of registered blueprint instances
    """
    logger.info("Registering Card Checker API blueprints...")

    # Add CSRF protection (Content-Type enforcement)
    _add_csrf_protection(app)

    # Add security response headers
    _add_security_headers(app)

    # Import blueprints
    from .cards_bp import create_cards_blueprint
    from .profiles_bp import create_profiles_blueprint
    from .tests_bp import create_tests_blueprint
    from .results_bp import create_results_blueprint
    from .export_bp import create_export_blueprint
    from .config_bp import create_config_blueprint
    from .monitoring_bp import create_monitoring_blueprint

    # Create blueprint instances
    blueprints = [
        ("cards", create_cards_blueprint(ext)),
        ("profiles", create_profiles_blueprint(ext)),
        ("tests", create_tests_blueprint(ext, socketio)),
        ("results", create_results_blueprint(ext, socketio)),
        ("export", create_export_blueprint(ext)),
        ("config", create_config_blueprint(ext)),
        ("monitoring", create_monitoring_blueprint(ext)),
    ]

    # Try to import optional blueprints (they may not exist yet)
    try:
        from .security_bp import create_security_blueprint
        blueprints.append(("security", create_security_blueprint(ext)))
    except ImportError:
        logger.debug("security_bp not available yet")

    try:
        from .advanced_bp import create_advanced_blueprint
        blueprints.append(("advanced", create_advanced_blueprint(ext)))
    except ImportError:
        logger.debug("advanced_bp not available yet")

    try:
        from .extended_bp import create_extended_blueprint
        blueprints.append(("extended", create_extended_blueprint(ext)))
    except ImportError:
        logger.debug("extended_bp not available yet")

    try:
        from .auth_bp import create_auth_blueprint
        blueprints.append(("auth", create_auth_blueprint(ext)))
    except ImportError:
        logger.debug("auth_bp not available yet")

    try:
        from .modules_bp import create_modules_blueprint
        blueprints.append(("modules", create_modules_blueprint(ext)))
    except ImportError:
        logger.debug("modules_bp not available yet")

    try:
        from .analysis_bp import create_analysis_blueprint
        blueprints.append(("analysis", create_analysis_blueprint(ext)))
    except ImportError:
        logger.debug("analysis_bp not available yet")

    try:
        from .maintenance_bp import create_maintenance_blueprint
        blueprints.append(("maintenance", create_maintenance_blueprint(ext)))
    except ImportError:
        logger.debug("maintenance_bp not available yet")

    # Register all blueprints with URL prefix
    url_prefix = '/api/card-checker'
    registered = []

    for name, bp in blueprints:
        try:
            app.register_blueprint(bp, url_prefix=url_prefix)
            registered.append(bp)
            logger.info(f"Registered blueprint: {name}")
        except Exception as e:
            logger.error(f"Failed to register blueprint {name}: {e}")

    logger.info(f"Successfully registered {len(registered)}/{len(blueprints)} blueprints")

    return registered


def register_flask(app: Flask, ext: dict, socketio=None):
    """
    Legacy function for backward compatibility.

    This calls the new modular blueprint registration.

    Args:
        app: Flask application instance
        ext: Extension dictionary
        socketio: Optional SocketIO instance
    """
    return register_api_blueprints(app, ext, socketio)
