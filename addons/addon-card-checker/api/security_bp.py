"""
Security Blueprint - Security, audit, and compliance features.
"""

import logging
from datetime import datetime
from flask import Blueprint, request, jsonify

from .utils import get_managers, get_optional_module, require_module, require_admin, error_response
from .pagination import sort_and_paginate

logger = logging.getLogger("addon-card-checker.api.security")


def create_security_blueprint(ext=None):
    """
    Create and configure the security blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_security', __name__)

    # ==================== Security ====================

    @bp.route('/security/status', methods=['GET'])
    @require_module('security')
    def get_security_status():
        """Get security status."""
        try:
            security_manager = get_optional_module('security_manager')
            return jsonify(security_manager.get_status())
        except Exception as e:
            logger.error(f"Error in get_security_status: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/security/audit', methods=['GET'])
    @require_module('security')
    def get_audit_log():
        """Get audit log entries. Supports pagination and sorting."""
        try:
            security_manager = get_optional_module('security_manager')

            action = request.args.get('action')

            # Get all entries (pagination will handle limit)
            entries = security_manager.audit.get_entries(limit=None, action=action)

            # Sort and paginate
            response = sort_and_paginate(entries, default_sort_by='timestamp')
            response['action'] = action

            return jsonify(response)
        except Exception as e:
            logger.error(f"Error in get_audit_log: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/security/purge', methods=['POST'])
    @require_admin
    @require_module('security')
    def run_purge():
        """Run data purge."""
        try:
            security_manager = get_optional_module('security_manager')

            data = request.get_json() or {}
            purge_type = data.get('type', 'age')  # 'age' (default) or 'all'

            if purge_type == 'all':
                # Factory reset: delete all data
                results_purged = security_manager.purge.purge_old_results(0) if hasattr(security_manager.purge, 'purge_old_results') else 0
                logs_purged = security_manager.purge.purge_old_logs(0) if hasattr(security_manager.purge, 'purge_old_logs') else 0
                screenshots_purged = security_manager.purge.purge_old_screenshots(0) if hasattr(security_manager.purge, 'purge_old_screenshots') else 0
            else:
                # Age-based purge (default)
                results_age = data.get('results_days', 90)
                logs_age = data.get('logs_days', 30)
                screenshots_age = data.get('screenshots_days', 30)

                results_purged = security_manager.purge.purge_old_results(results_age)
                logs_purged = security_manager.purge.purge_old_logs(logs_age)
                screenshots_purged = security_manager.purge.purge_old_screenshots(screenshots_age)

            # Log to audit
            if security_manager and hasattr(security_manager, 'audit'):
                security_manager.audit.log(
                    action="data_purge",
                    resource_type="system",
                    resource_id="purge",
                    details={
                        "type": purge_type,
                        "results_purged": results_purged,
                        "logs_purged": logs_purged,
                        "screenshots_purged": screenshots_purged
                    }
                )

            return jsonify({
                "success": True,
                "purged": {
                    "results": results_purged,
                    "logs": logs_purged,
                    "screenshots": screenshots_purged
                }
            })
        except Exception as e:
            logger.error(f"Error in run_purge: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/security/consent', methods=['GET'])
    @require_module('security')
    def get_consent_status():
        """Get consent status."""
        try:
            security_manager = get_optional_module('security_manager')
            return jsonify({
                "consent_given": security_manager.compliance.has_consent(),
                "disclaimer": security_manager.compliance.get_disclaimer()
            })
        except Exception as e:
            logger.error(f"Error in get_consent_status: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/security/consent', methods=['POST'])
    @require_admin
    @require_module('security')
    def accept_consent():
        """Accept legal consent."""
        try:
            security_manager = get_optional_module('security_manager')

            data = request.get_json() or {}
            user = data.get('user', 'default')

            security_manager.compliance.record_consent(user)
            security_manager.audit.log(
                action="accept_consent",
                resource_type="compliance",
                resource_id="consent",
                user=user
            )

            return jsonify({"success": True, "consent_given": True})
        except Exception as e:
            logger.error(f"Error in accept_consent: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/security/error-rates', methods=['GET'])
    @require_module('security')
    def get_error_rates():
        """Get error rate statistics."""
        try:
            security_manager = get_optional_module('security_manager')
            return jsonify(security_manager.error_monitor.get_stats())
        except Exception as e:
            logger.error(f"Error in get_error_rates: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    @bp.route('/export/encrypted', methods=['POST'])
    @require_admin
    @require_module('security')
    def export_encrypted():
        """Export data with encryption."""
        try:
            security_manager = get_optional_module('security_manager')
            managers = get_managers()
            result_tracker = managers['result_tracker']
            card_manager = managers['card_manager']

            data = request.get_json() or {}
            password = data.get('password')

            export_data = {
                "exported_at": datetime.utcnow().isoformat() + "Z",
                "results": result_tracker.export_json() if result_tracker else {},
                "cards": card_manager.get_all() if card_manager else []
            }

            # Encrypt if password provided
            if password and hasattr(security_manager, 'encrypt_data'):
                encrypted = security_manager.encrypt_data(export_data, password)
                return jsonify({
                    "success": True,
                    "encrypted": encrypted
                })
            else:
                return jsonify(export_data)

        except Exception as e:
            logger.error(f"Error in export_encrypted: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    return bp
