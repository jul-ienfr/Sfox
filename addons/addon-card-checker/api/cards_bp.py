"""
Cards Blueprint - Card CRUD and Import operations.
"""

import logging
from pathlib import Path
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename

from .utils import get_managers, error_response, success_response, require_admin
from .pagination import sort_and_paginate
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.api.cards")


def create_cards_blueprint(ext=None):
    """
    Create and configure the cards blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_cards', __name__)

    # ==================== Cards CRUD ====================

    @bp.route('/cards', methods=['GET'])
    def get_cards():
        """Get all cards with optional filters. Supports pagination and sorting."""
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not available", status_code=500)

        # Validated filter values
        ALLOWED_STATUSES = {'active', 'inactive', 'tested', 'untested', 'blocked', 'expired'}
        ALLOWED_TYPES = {'visa', 'mastercard', 'amex', 'discover', 'diners', 'jcb', 'unionpay', 'unknown'}

        filters = {}
        status = request.args.get('status')
        if status and status.lower() in ALLOWED_STATUSES:
            filters['status'] = status.lower()
        card_type = request.args.get('type')
        if card_type and card_type.lower() in ALLOWED_TYPES:
            filters['type'] = card_type.lower()
        bin_val = request.args.get('bin')
        if bin_val and bin_val.isdigit() and 4 <= len(bin_val) <= 8:
            filters['bin'] = bin_val

        cards = card_manager.get_all(filters if filters else None)

        # Sort and paginate
        response = sort_and_paginate(cards, default_sort_by='created_at')
        response['filters'] = filters

        return jsonify(response)

    @bp.route('/cards/<card_id>', methods=['GET'])
    def get_card(card_id: str):
        """Get a single card (masked)."""
        managers = get_managers()
        card_manager = managers['card_manager']

        card = card_manager.get(card_id)
        if not card:
            return error_response("Card not found", status_code=404)

        return jsonify(card.to_dict_masked())

    @bp.route('/cards', methods=['POST'])
    @require_admin
    def create_card():
        """Create a new card."""
        managers = get_managers()
        card_manager = managers['card_manager']

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        card, errors = card_manager.create(data)
        if errors:
            return error_response("Validation failed", details=errors)

        return jsonify(card.to_dict_masked()), 201

    @bp.route('/cards/<card_id>', methods=['PUT', 'PATCH'])
    @require_admin
    def update_card(card_id: str):
        """Update a card."""
        managers = get_managers()
        card_manager = managers['card_manager']

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        card, errors = card_manager.update(card_id, data)
        if errors:
            return error_response("Update failed", details=errors)

        return jsonify(card.to_dict_masked())

    @bp.route('/cards/<card_id>', methods=['DELETE'])
    @require_admin
    def delete_card(card_id: str):
        """Delete a card."""
        managers = get_managers()
        card_manager = managers['card_manager']

        success = card_manager.delete(card_id)
        if not success:
            return error_response("Card not found", status_code=404)

        return jsonify({"success": True, "deleted": card_id})

    @bp.route('/cards', methods=['DELETE'])
    @require_admin
    def delete_all_cards():
        """Delete all cards. Requires admin access."""
        managers = get_managers()
        card_manager = managers['card_manager']

        confirm = request.args.get('confirm', 'false').lower() == 'true'
        if not confirm:
            return error_response("Set ?confirm=true to delete all cards")

        count = card_manager.delete_all()

        return jsonify({"success": True, "deleted_count": count})

    @bp.route('/cards/<card_id>/detail', methods=['GET'])
    def get_card_detail(card_id: str):
        """Get detailed card view with history and results per site."""
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        profile_generator = managers['profile_generator']

        card = card_manager.get(card_id)
        if not card:
            return error_response("Card not found", status_code=404)

        # Get results for this card
        results = result_tracker.get_results_for_card(card_id)

        # Get profile
        profile = profile_generator.get_by_card(card_id)

        # Group results by site
        by_site = {}
        for r in results:
            site = r.get("site_name", r.get("site_config", "unknown"))
            if site not in by_site:
                by_site[site] = []
            by_site[site].append(r)

        return jsonify({
            "card": card.to_dict_masked(),
            "profile": profile.to_dict() if profile else None,
            "results": results,
            "results_by_site": by_site,
            "total_tests": len(results),
            "success_count": sum(1 for r in results if is_success(r.get("status", ""))),
            "fail_count": sum(1 for r in results if not is_success(r.get("status", "")))
        })

    @bp.route('/cards/statistics', methods=['GET'])
    def get_card_statistics():
        """Get card statistics."""
        managers = get_managers()
        card_manager = managers['card_manager']

        return jsonify(card_manager.get_statistics())

    # ==================== Card Import ====================

    @bp.route('/cards/import', methods=['POST'])
    @require_admin
    def import_cards():
        """Import cards from file."""
        managers = get_managers()
        card_manager = managers['card_manager']

        if 'file' not in request.files:
            return error_response("No file provided")

        file = request.files['file']
        if file.filename == '':
            return error_response("No file selected")

        # Validate file extension
        ALLOWED_EXTENSIONS = {'.csv', '.json', '.txt', '.tsv'}
        filename = secure_filename(file.filename)
        if not filename:
            return error_response("Invalid filename")

        file_ext = Path(filename).suffix.lower()
        if file_ext not in ALLOWED_EXTENSIONS:
            return error_response(
                f"Invalid file type. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )

        temp_dir = Path(current_app.root_path) / "temp"
        temp_dir.mkdir(exist_ok=True)
        temp_path = temp_dir / filename

        try:
            file.save(str(temp_path))

            # Verify saved file stays within temp directory (symlink protection)
            # Compatible Python 3.8+ (is_relative_to requires 3.9+)
            try:
                temp_path.resolve().relative_to(temp_dir.resolve())
            except ValueError:
                temp_path.unlink(missing_ok=True)
                return error_response("Invalid file path")

            imported, skipped, errors = card_manager.import_auto(str(temp_path))

            return jsonify({
                "success": True,
                "imported": imported,
                "skipped": skipped,
                "errors": errors[:10]  # First 10 errors
            })
        finally:
            # Cleanup
            if temp_path.exists():
                temp_path.unlink()

    # ==================== Rate Limiting ====================

    @bp.route('/import/rate-limit/stats', methods=['GET'])
    def get_import_rate_limit_stats():
        """
        Get import rate limiter statistics.

        Returns current quota limits, usage statistics, and remaining capacity.
        """
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        return jsonify(card_manager.rate_limiter.get_stats())

    @bp.route('/import/rate-limit/reset', methods=['POST'])
    @require_admin
    def reset_import_rate_limits():
        """
        Reset import rate limits (admin only).

        WARNING: This bypasses all rate limits and should only be used
        by administrators in controlled environments.
        """
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        card_manager.rate_limiter.reset_stats()

        return jsonify({
            "success": True,
            "message": "Rate limits reset successfully",
            "stats": card_manager.rate_limiter.get_stats()
        })

    @bp.route('/import/rate-limit/config', methods=['GET'])
    def get_rate_limit_config():
        """Get current rate limit configuration."""
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        quota = card_manager.rate_limiter.quota

        return jsonify({
            "enabled": card_manager.rate_limiter.is_enabled(),
            "quota": {
                "max_cards_per_import": quota.max_cards_per_import,
                "max_cards_per_hour": quota.max_cards_per_hour,
                "max_cards_per_day": quota.max_cards_per_day,
                "max_imports_per_minute": quota.max_imports_per_minute,
                "hour_window": quota.hour_window,
                "day_window": quota.day_window,
                "minute_window": quota.minute_window,
            }
        })

    @bp.route('/import/rate-limit/config', methods=['PUT'])
    @require_admin
    def update_rate_limit_config():
        """
        Update rate limit configuration (admin only).

        Body should contain quota parameters to update, e.g.:
        {
            "max_cards_per_import": 5000,
            "max_cards_per_hour": 25000
        }
        """
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        data = request.get_json()
        if not data:
            return error_response("No configuration provided")

        # Whitelist of allowed quota parameters
        ALLOWED_QUOTA_KEYS = {
            'max_cards_per_import', 'max_cards_per_hour', 'max_cards_per_day',
            'max_imports_per_minute', 'hour_window', 'day_window', 'minute_window',
        }

        unknown_keys = set(data.keys()) - ALLOWED_QUOTA_KEYS
        if unknown_keys:
            return error_response(
                f"Unknown parameters: {', '.join(sorted(unknown_keys))}",
                details={"allowed_keys": sorted(ALLOWED_QUOTA_KEYS)}
            )

        # Validate all values are positive numbers
        for key, value in data.items():
            if not isinstance(value, (int, float)) or value < 1:
                return error_response(f"{key} must be a positive number")

        try:
            card_manager.rate_limiter.update_quota(**data)

            return jsonify({
                "success": True,
                "message": "Rate limit configuration updated",
                "config": card_manager.rate_limiter.get_stats()
            })
        except ValueError as e:
            logger.error(f"Error updating rate limit config: {e}", exc_info=True)
            return error_response("Configuration update failed")

    @bp.route('/import/rate-limit/enable', methods=['POST'])
    @require_admin
    def enable_rate_limiting():
        """Enable rate limiting."""
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        card_manager.rate_limiter.set_enabled(True)

        return jsonify({
            "success": True,
            "message": "Rate limiting enabled",
            "enabled": True
        })

    @bp.route('/import/rate-limit/disable', methods=['POST'])
    @require_admin
    def disable_rate_limiting():
        """
        Disable rate limiting (admin only).

        WARNING: Disabling rate limits can expose the system to DoS attacks
        and memory saturation. Use with caution.
        """
        managers = get_managers()
        card_manager = managers['card_manager']

        if not card_manager:
            return error_response("Card manager not initialized", status_code=500)

        card_manager.rate_limiter.set_enabled(False)

        return jsonify({
            "success": True,
            "message": "Rate limiting disabled (WARNING: System vulnerable to DoS)",
            "enabled": False
        })

    return bp
