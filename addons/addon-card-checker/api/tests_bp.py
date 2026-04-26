"""
Tests Blueprint - Test execution and session management.
"""

import logging
from flask import Blueprint, request, jsonify

from .utils import get_managers, require_admin, error_response
from .pagination import sort_and_paginate

logger = logging.getLogger("addon-card-checker.api.tests")


def create_tests_blueprint(ext=None, socketio=None):
    """
    Create and configure the tests blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)
        socketio: SocketIO instance for real-time updates

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_tests', __name__)

    # ==================== Tests ====================

    @bp.route('/tests/start', methods=['POST'])
    @require_admin
    def start_test_session():
        """Start a new test session."""
        managers = get_managers()
        test_runner = managers['test_runner']

        if not test_runner:
            return error_response("Test runner not available", status_code=500)

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        card_ids = data.get('card_ids', [])
        site_configs = data.get('site_configs', [])
        mode = data.get('mode', 'sequential')
        parallel_workers = data.get('parallel_workers', 3)
        test_options = data.get('test_options', {})

        if not card_ids:
            return error_response("No cards specified")
        if not site_configs:
            return error_response("No sites specified")

        # Apply per-test overrides to runner config
        if test_options.get('browser_type'):
            test_runner.config['browser_type'] = test_options['browser_type']
        if 'headless' in test_options:
            test_runner.config['headless_mode'] = str(test_options['headless']).lower()
        if test_options.get('execution_mode'):
            test_runner.execution_mode = test_options['execution_mode']
        if test_options.get('amount'):
            test_runner.config['test_amount'] = test_options['amount']

        session = test_runner.create_session(
            card_ids=card_ids,
            site_configs=site_configs,
            mode=mode,
            parallel_workers=parallel_workers
        )

        start_result = test_runner.start_session(session)
        # start_session returns (bool, error_msg) or just bool for backward compat
        if isinstance(start_result, tuple):
            success, error_msg = start_result
        else:
            success, error_msg = start_result, None

        if not success:
            return error_response(error_msg or "Failed to start session", status_code=500)

        return jsonify({
            "success": True,
            "session": session.to_dict()
        })

    @bp.route('/tests/status', methods=['GET'])
    def get_test_status():
        """Get current test session status."""
        managers = get_managers()
        test_runner = managers['test_runner']

        session = test_runner.get_current_session()

        return jsonify({
            "active": session is not None,
            "session": session
        })

    @bp.route('/tests/pause', methods=['POST'])
    @require_admin
    def pause_test():
        """Pause current test session."""
        managers = get_managers()
        test_runner = managers['test_runner']

        success = test_runner.pause_session()

        return jsonify({"success": success})

    @bp.route('/tests/resume', methods=['POST'])
    @require_admin
    def resume_test():
        """Resume paused test session."""
        managers = get_managers()
        test_runner = managers['test_runner']

        success = test_runner.resume_session()

        return jsonify({"success": success})

    @bp.route('/tests/cancel', methods=['POST'])
    @require_admin
    def cancel_test():
        """Cancel current test session."""
        managers = get_managers()
        test_runner = managers['test_runner']

        success = test_runner.cancel_session()

        return jsonify({"success": success})

    @bp.route('/tests/quick', methods=['POST'])
    @require_admin
    def quick_test():
        """Run a single quick test."""
        managers = get_managers()
        test_runner = managers['test_runner']

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        card_id = data.get('card_id')
        site_config = data.get('site_config')

        if not card_id or not site_config:
            return error_response("card_id and site_config required")

        result = test_runner.quick_test(card_id, site_config)
        if not result:
            return error_response("Card not found", status_code=404)

        return jsonify(result)

    # ==================== Sessions ====================

    @bp.route('/sessions', methods=['GET'])
    def get_sessions():
        """Get test sessions. Supports pagination and sorting."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        # Get all sessions (pagination will handle limit)
        sessions = result_tracker.get_sessions(limit=None)

        # Sort and paginate
        return jsonify(sort_and_paginate(sessions, default_sort_by='created_at'))

    @bp.route('/sessions/<session_id>', methods=['GET'])
    def get_session(session_id: str):
        """Get a session by ID."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        session = result_tracker.get_session(session_id)
        if not session:
            return error_response("Session not found", status_code=404)

        return jsonify(session)

    @bp.route('/sessions/<session_id>/resume', methods=['POST'])
    @require_admin
    def resume_session_from_checkpoint(session_id: str):
        """Resume a session from its last checkpoint."""
        managers = get_managers()
        test_runner = managers['test_runner']

        session = test_runner.resume_from_checkpoint(session_id)
        if not session:
            return error_response("Could not resume session", status_code=404)

        start_result = test_runner.start_session(session)
        if isinstance(start_result, tuple):
            success, error_msg = start_result
        else:
            success, error_msg = start_result, None

        if not success:
            return error_response(error_msg or "Failed to start resumed session", status_code=500)

        return jsonify({
            "success": True,
            "session": session.to_dict(),
            "resumed_from_index": session.last_processed_index
        })

    @bp.route('/sessions/<session_id>', methods=['DELETE'])
    @require_admin
    def delete_session(session_id: str):
        """Delete a session."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        success = result_tracker.delete_session(session_id)
        if not success:
            return error_response("Session not found", status_code=404)

        return jsonify({"success": True, "deleted": session_id})

    return bp
