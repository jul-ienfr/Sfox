"""
Monitoring Blueprint - Health checks, logs, screenshots, errors, and clear operations.
"""

import logging
from pathlib import Path
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app

from .utils import get_managers, get_optional_module, require_admin, error_response
from .pagination import sort_and_paginate

logger = logging.getLogger("addon-card-checker.api.monitoring")


def create_monitoring_blueprint(ext=None):
    """
    Create and configure the monitoring blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_monitoring', __name__)

    # ==================== Health ====================

    @bp.route('/health', methods=['GET'])
    def health_check():
        """Health check endpoint."""
        managers = get_managers()

        return jsonify({
            "status": "healthy",
            "version": "1.0.0",
            "managers": {
                "card_manager": managers['card_manager'] is not None,
                "profile_generator": managers['profile_generator'] is not None,
                "test_runner": managers['test_runner'] is not None,
                "result_tracker": managers['result_tracker'] is not None,
                "error_detector": managers['error_detector'] is not None
            }
        })

    # ==================== Error Codes ====================

    @bp.route('/error-codes', methods=['GET'])
    def get_error_codes():
        """Get all error codes. Supports pagination and sorting."""
        managers = get_managers()
        error_detector = managers['error_detector']

        category = request.args.get('category')

        codes = error_detector.list_codes(category)
        code_info = []

        for code in codes:
            info = error_detector.get_error_info(code)
            if info:
                code_info.append({
                    "code": info.code,
                    "category": info.category.value,
                    "description": info.description,
                    "severity": info.severity,
                    "retry_allowed": info.retry_allowed
                })

        # Sort and paginate
        response = sort_and_paginate(code_info, default_sort_by='code')
        response['category'] = category

        return jsonify(response)

    @bp.route('/error-codes/statistics', methods=['GET'])
    def get_error_code_statistics():
        """Get error code statistics."""
        managers = get_managers()
        error_detector = managers['error_detector']

        return jsonify(error_detector.get_statistics())

    # ==================== Screenshots ====================

    @bp.route('/screenshots', methods=['GET'])
    def get_screenshots():
        """Get screenshots. Supports pagination and sorting."""
        managers = get_managers()
        screenshot_manager = managers['screenshot_manager']

        card_id = request.args.get('card_id')
        test_id = request.args.get('test_id')

        screenshots = screenshot_manager.get_screenshots(card_id=card_id, test_id=test_id)

        # Sort and paginate
        response = sort_and_paginate(screenshots, default_sort_by='timestamp')
        response['filters'] = {'card_id': card_id, 'test_id': test_id}

        return jsonify(response)

    @bp.route('/screenshots/statistics', methods=['GET'])
    def get_screenshot_statistics():
        """Get screenshot statistics."""
        managers = get_managers()
        screenshot_manager = managers['screenshot_manager']

        return jsonify(screenshot_manager.get_statistics())

    # ==================== Logs ====================

    @bp.route('/logs', methods=['GET'])
    def get_logs():
        """Get recent logs. Supports pagination and sorting."""
        managers = get_managers()
        log_manager = managers['log_manager']

        # Get more logs for pagination
        logs = log_manager.get_recent_logs(10000)

        # Sort and paginate
        return jsonify(sort_and_paginate(logs, default_sort_by='timestamp'))

    @bp.route('/logs/statistics', methods=['GET'])
    def get_log_statistics():
        """Get log statistics."""
        managers = get_managers()
        log_manager = managers['log_manager']

        return jsonify(log_manager.get_statistics())

    @bp.route('/logs/live', methods=['GET'])
    def get_live_logs():
        """Get live logs for current session (streaming endpoint)."""
        managers = get_managers()
        log_manager = managers['log_manager']
        test_runner = managers['test_runner']

        session = test_runner.get_current_session()
        if not session:
            return error_response("No active session", status_code=404)

        # Get most recent logs
        recent_logs = log_manager.get_recent_logs(count=50)

        return jsonify({
            "session_id": session.get("id"),
            "logs": recent_logs,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        })

    # ==================== Clear Operations ====================

    @bp.route('/identity/clear', methods=['POST'])
    @require_admin
    def clear_identities():
        """Clear all identity pool entries."""
        try:
            identity_module = get_optional_module('identity')

            if identity_module and hasattr(identity_module, 'clear_all'):
                count = identity_module.clear_all()
                return jsonify({'success': True, 'cleared': count})
            else:
                # Fallback: return success even if module not available
                return jsonify({'success': True, 'cleared': 0, 'message': 'Identity module not available'})
        except Exception as e:
            logger.error(f"Error in clear_identities: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/cooldowns/clear', methods=['POST'])
    @require_admin
    def clear_cooldowns():
        """Clear all cooldowns and blacklist."""
        try:
            cooldown_module = get_optional_module('cooldown')

            if cooldown_module and hasattr(cooldown_module, 'clear_all'):
                count = cooldown_module.clear_all()
                return jsonify({'success': True, 'cleared': count})
            else:
                # Fallback: return success even if module not available
                return jsonify({'success': True, 'cleared': 0, 'message': 'Cooldown module not available'})
        except Exception as e:
            logger.error(f"Error in clear_cooldowns: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/screenshots/clear', methods=['POST'])
    @require_admin
    def clear_screenshots():
        """Clear all screenshots."""
        try:
            managers = get_managers()
            screenshot_manager = managers['screenshot_manager']

            if not screenshot_manager:
                return error_response("Screenshot manager not available", status_code=503)

            # Use purge_old_screenshots from security module if available
            security_module = get_optional_module('security')
            if security_module and hasattr(security_module, 'purge_old_screenshots'):
                count = security_module.purge_old_screenshots(max_age_days=0)
            elif hasattr(screenshot_manager, 'clear_all'):
                count = screenshot_manager.clear_all()
            else:
                count = 0

            return jsonify({'success': True, 'cleared': count})
        except Exception as e:
            logger.error(f"Error in clear_screenshots: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/logs/clear', methods=['POST'])
    @require_admin
    def clear_logs():
        """Clear all log files."""
        try:
            managers = get_managers()
            log_manager = managers['log_manager']

            if not log_manager:
                return error_response("Log manager not available", status_code=503)

            # Use purge_old_logs from security module if available
            security_module = get_optional_module('security')
            if security_module and hasattr(security_module, 'purge_old_logs'):
                count = security_module.purge_old_logs(max_age_days=0)
            elif hasattr(log_manager, 'clear_all'):
                count = log_manager.clear_all()
            else:
                count = 0

            return jsonify({'success': True, 'cleared': count})
        except Exception as e:
            logger.error(f"Error in clear_logs: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    # ==================== Integrations ====================

    @bp.route('/integrations/status', methods=['GET'])
    def get_integrations_status():
        """Get status of all integrations."""
        try:
            from ..integrations import IntegrationManager

            managers = get_managers()
            data_dir = Path(current_app.root_path).parent / "data"

            integration_manager = IntegrationManager(data_dir, managers['config'].get("integrations", {}))

            return jsonify(integration_manager.get_status())
        except Exception as e:
            logger.error(f"Error in get_integrations_status: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/integrations/queue/add', methods=['POST'])
    @require_admin
    def add_to_queue():
        """Add tests to queue."""
        try:
            from ..integrations import QueueIntegration

            data = request.get_json()
            if not data:
                return error_response("No data provided")

            card_ids = data.get("card_ids", [])
            site_configs = data.get("site_configs", [])
            priority = data.get("priority", 5)

            if not card_ids or not site_configs:
                return error_response("card_ids and site_configs required")

            data_dir = Path(current_app.root_path).parent / "data"
            queue = QueueIntegration(data_dir)

            queue_ids = queue.add_batch_to_queue(card_ids, site_configs, priority)

            return jsonify({
                "success": True,
                "queued": len(queue_ids),
                "queue_ids": queue_ids
            })
        except Exception as e:
            logger.error(f"Error in add_to_queue: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/integrations/queue/status', methods=['GET'])
    def get_queue_status():
        """Get queue status."""
        try:
            from ..integrations import QueueIntegration

            data_dir = Path(current_app.root_path).parent / "data"
            queue = QueueIntegration(data_dir)

            return jsonify(queue.get_queue_status())
        except Exception as e:
            logger.error(f"Error in get_queue_status: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    return bp
