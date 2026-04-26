"""
Profiles Blueprint - Profile generation and management.
"""

import logging
from flask import Blueprint, request, jsonify

from .utils import get_managers, require_admin, error_response
from .pagination import sort_and_paginate

logger = logging.getLogger("addon-card-checker.api.profiles")


def create_profiles_blueprint(ext=None):
    """
    Create and configure the profiles blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_profiles', __name__)

    # ==================== Profiles ====================

    @bp.route('/profiles', methods=['GET'])
    def get_profiles():
        """Get all profiles. Supports pagination and sorting."""
        managers = get_managers()
        profile_generator = managers['profile_generator']

        profiles = profile_generator.get_all()

        # Sort and paginate
        return jsonify(sort_and_paginate(profiles, default_sort_by='created_at'))

    @bp.route('/profiles/<card_id>/generate', methods=['POST'])
    @require_admin
    def generate_profile(card_id: str):
        """Generate a profile for a card."""
        managers = get_managers()
        card_manager = managers['card_manager']
        profile_generator = managers['profile_generator']

        card = card_manager.get(card_id)
        if not card:
            return error_response("Card not found", status_code=404)

        data = request.get_json() or {}
        ALLOWED_STRATEGIES = {'realistic', 'random', 'minimal', 'full'}
        strategy = data.get('strategy', 'realistic')
        if strategy not in ALLOWED_STRATEGIES:
            return error_response(
                f"Invalid strategy. Allowed: {', '.join(sorted(ALLOWED_STRATEGIES))}"
            )

        profile = profile_generator.generate(card.to_dict(), strategy)

        return jsonify(profile.to_dict()), 201

    @bp.route('/profiles/<card_id>/variants', methods=['POST'])
    @require_admin
    def generate_profile_variants(card_id: str):
        """Generate multiple profile variants for a card."""
        managers = get_managers()
        card_manager = managers['card_manager']
        profile_generator = managers['profile_generator']

        card = card_manager.get(card_id)
        if not card:
            return error_response("Card not found", status_code=404)

        data = request.get_json() or {}
        count = data.get('count', 3)
        vary_fields = data.get('vary_fields', None)

        variants = profile_generator.generate_variants(card.to_dict(), count, vary_fields)

        return jsonify({
            "card_id": card_id,
            "variants": [v.to_dict() for v in variants],
            "count": len(variants)
        }), 201

    @bp.route('/profiles/<card_id>/variants', methods=['GET'])
    def get_profile_variants(card_id: str):
        """Get all profile variants for a card. Supports pagination and sorting."""
        managers = get_managers()
        profile_generator = managers['profile_generator']

        variants = profile_generator.get_variants_for_card(card_id)
        variants_dicts = [v.to_dict() for v in variants]

        # Sort and paginate
        response = sort_and_paginate(variants_dicts, default_sort_by='created_at')
        response['card_id'] = card_id

        return jsonify(response)

    @bp.route('/profile/clear', methods=['POST'])
    @require_admin
    def clear_profiles():
        """Clear all generated profiles."""
        try:
            managers = get_managers()
            profile_generator = managers['profile_generator']

            if not profile_generator:
                return error_response("Profile generator not available", status_code=503)

            # Clear profiles if manager has this method
            if hasattr(profile_generator, 'clear_all'):
                count = profile_generator.clear_all()
                return jsonify({'success': True, 'cleared': count})
            else:
                return jsonify({'success': True, 'cleared': 0, 'message': 'No profiles to clear'})
        except Exception as e:
            logger.error(f"Error in clear_profiles: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    return bp
