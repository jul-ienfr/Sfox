"""
Export Blueprint - Data export endpoints.
"""

import logging
from datetime import datetime
from flask import Blueprint, request, jsonify, Response

from .utils import get_managers, sanitize_csv_field

logger = logging.getLogger("addon-card-checker.api.export")


def create_export_blueprint(ext=None):
    """
    Create and configure the export blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_export', __name__)

    # ==================== Export ====================

    @bp.route('/export/csv', methods=['GET'])
    def export_csv():
        """Export results as CSV with formula injection protection."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        include_cards = request.args.get('include_cards', 'false').lower() == 'true'

        csv_content = result_tracker.export_csv(include_cards=include_cards)

        # Sanitize CSV content to prevent formula injection
        import csv as csv_module
        import io
        sanitized_lines = []
        for line in csv_content.splitlines():
            fields = line.split(',')
            sanitized_fields = [sanitize_csv_field(f) for f in fields]
            sanitized_lines.append(','.join(sanitized_fields))
        sanitized_content = '\n'.join(sanitized_lines)

        return Response(
            sanitized_content,
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment;filename=card_checker_results.csv'}
        )

    @bp.route('/export/json', methods=['GET'])
    def export_json():
        """Export results as JSON."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        card_manager = managers['card_manager']

        export_data = result_tracker.export_json()

        # Include cards if requested
        if request.args.get('include_cards', 'false').lower() == 'true':
            export_data['cards'] = card_manager.get_all()

        return jsonify(export_data)

    @bp.route('/export/report', methods=['GET'])
    def export_report():
        """Export full report with statistics and analysis."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        card_manager = managers['card_manager']

        report = {
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "summary": {
                "total_cards": card_manager.count(),
                "total_tests": result_tracker.count()["results"],
                "total_sessions": result_tracker.count()["sessions"]
            },
            "card_statistics": card_manager.get_statistics(),
            "result_statistics": result_tracker.get_statistics(),
            "error_distribution": result_tracker.get_error_distribution(),
            "timeline_7d": result_tracker.get_timeline(7),
            "best_cards": result_tracker.get_best_cards(10),
            "best_sites": result_tracker.get_best_sites(10),
            "matrix": result_tracker.get_card_site_matrix()
        }

        return jsonify(report)

    @bp.route('/export/matrix', methods=['GET'])
    def export_matrix():
        """Export card/site matrix as CSV."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        csv_content = result_tracker.export_matrix_csv()

        return Response(
            csv_content,
            mimetype='text/csv',
            headers={'Content-Disposition': 'attachment;filename=card_site_matrix.csv'}
        )

    return bp
