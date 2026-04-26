"""
Results Blueprint - Test results analysis and querying.
"""

import logging
from collections import defaultdict
from flask import Blueprint, request, jsonify

from .utils import get_managers, require_admin, error_response
from .pagination import sort_and_paginate
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.api.results")


def _filter_by_mode(results):
    """Filter results by mode query parameter if present."""
    mode_filter = request.args.get('mode')
    if mode_filter:
        return [r for r in results if r.get("mode", "simulation") == mode_filter]
    return results


def create_results_blueprint(ext=None, socketio=None):
    """
    Create and configure the results blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)
        socketio: SocketIO instance for real-time updates

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_results', __name__)

    # ==================== Results ====================

    @bp.route('/results', methods=['GET'])
    def get_results():
        """Get test results. Supports pagination and sorting."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        card_id = request.args.get('card_id')
        site_config = request.args.get('site_config')
        status = request.args.get('status')

        # Validate filter values
        ALLOWED_RESULT_STATUSES = {'success', 'failed', 'error', 'timeout', 'pending', 'skipped'}
        if status and status.lower() not in ALLOWED_RESULT_STATUSES:
            status = None
        elif status:
            status = status.lower()

        # Truncate filter strings to prevent abuse
        if card_id and len(card_id) > 100:
            card_id = card_id[:100]
        if site_config and len(site_config) > 200:
            site_config = site_config[:200]

        # Get all results matching filters (no limit/offset - pagination handles it)
        results = result_tracker.get_results(
            card_id=card_id,
            site_config=site_config,
            status=status,
            limit=None,  # Get all, pagination will slice
            offset=0
        )
        results = _filter_by_mode(results)

        # Sort and paginate
        response = sort_and_paginate(results, default_sort_by='timestamp')
        response['filters'] = {
            'card_id': card_id,
            'site_config': site_config,
            'status': status
        }

        return jsonify(response)

    @bp.route('/results/<result_id>', methods=['GET'])
    def get_result(result_id: str):
        """Get a single result."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        result = result_tracker.get_result(result_id)
        if not result:
            return error_response("Result not found", status_code=404)

        return jsonify(result)

    @bp.route('/results/statistics', methods=['GET'])
    def get_result_statistics():
        """Get result statistics. Supports ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        mode_filter = request.args.get('mode')

        if mode_filter:
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)

            if not filtered:
                return jsonify({
                    "total_tests": 0, "success_rate": 0,
                    "by_status": {}, "by_error_code": {},
                    "by_site": {}, "avg_duration_ms": 0,
                    "mode": mode_filter
                })

            total = len(filtered)
            by_status = defaultdict(int)
            by_error_code = defaultdict(int)
            by_site = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
            total_duration = 0

            for r in filtered:
                s = r.get("status", "unknown")
                by_status[s] += 1
                if r.get("error_code"):
                    by_error_code[r["error_code"]] += 1
                site = r.get("site_name", r.get("site_config", "unknown"))
                by_site[site]["total"] += 1
                if is_success(s):
                    by_site[site]["success"] += 1
                else:
                    by_site[site]["failed"] += 1
                total_duration += r.get("duration_ms", 0)

            success_count = sum(count for status, count in by_status.items() if is_success(status))
            for site in by_site.values():
                site["success_rate"] = (site["success"] / max(site["total"], 1)) * 100

            return jsonify({
                "total_tests": total,
                "success_count": success_count,
                "failed_count": total - success_count,
                "success_rate": round((success_count / total) * 100, 2) if total > 0 else 0,
                "by_status": dict(by_status),
                "by_error_code": dict(by_error_code),
                "by_site": {k: dict(v) for k, v in by_site.items()},
                "avg_duration_ms": int(total_duration / max(total, 1)),
                "mode": mode_filter
            })

        return jsonify(result_tracker.get_statistics())

    @bp.route('/results/matrix', methods=['GET'])
    def get_result_matrix():
        """Get card/site result matrix. Supports ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        mode_filter = request.args.get('mode')

        if mode_filter:
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)
            matrix = defaultdict(dict)
            for r in filtered:
                card_id = r.get("card_id")
                site = r.get("site_name", r.get("site_config", "unknown"))
                status = r.get("status", "unknown")
                if card_id:
                    matrix[card_id][site] = status
            return jsonify(dict(matrix))

        return jsonify(result_tracker.get_card_site_matrix())

    @bp.route('/results/timeline', methods=['GET'])
    def get_result_timeline():
        """Get results timeline. Supports ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        try:
            days = int(request.args.get('days', 7))
            days = max(1, min(days, 365))
        except (ValueError, TypeError):
            days = 7
        mode_filter = request.args.get('mode')

        if mode_filter:
            from datetime import datetime, timedelta
            cutoff = datetime.utcnow() - timedelta(days=days)
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)

            daily_stats = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
            for r in filtered:
                tested_at = r.get("tested_at", "")
                if not tested_at:
                    continue
                try:
                    date = datetime.fromisoformat(tested_at.replace("Z", ""))
                    if date < cutoff:
                        continue
                    day_key = date.strftime("%Y-%m-%d")
                    daily_stats[day_key]["total"] += 1
                    if is_success(r.get("status", "")):
                        daily_stats[day_key]["success"] += 1
                    else:
                        daily_stats[day_key]["failed"] += 1
                except (ValueError, TypeError):
                    continue

            timeline = []
            for day in sorted(daily_stats.keys()):
                s = daily_stats[day]
                s["date"] = day
                s["success_rate"] = round((s["success"] / max(s["total"], 1)) * 100, 2)
                timeline.append(s)
            return jsonify(timeline)

        return jsonify(result_tracker.get_timeline(days))

    @bp.route('/results/errors', methods=['GET'])
    def get_error_distribution():
        """Get error distribution. Supports ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        mode_filter = request.args.get('mode')

        if mode_filter:
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)
            error_dist = defaultdict(int)
            for r in filtered:
                error_code = r.get("error_code")
                if error_code:
                    error_dist[error_code] += 1
            return jsonify(dict(error_dist))

        return jsonify(result_tracker.get_error_distribution())

    @bp.route('/results/best-cards', methods=['GET'])
    def get_best_cards():
        """Get best performing cards. Supports pagination and ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        mode_filter = request.args.get('mode')

        if mode_filter:
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)
            card_stats = defaultdict(lambda: {"total": 0, "success": 0})
            for r in filtered:
                card_id = r.get("card_id")
                if not card_id:
                    continue
                card_stats[card_id]["total"] += 1
                if is_success(r.get("status", "")):
                    card_stats[card_id]["success"] += 1

            best_cards = []
            for card_id, stats in card_stats.items():
                if stats["total"] >= 2:
                    best_cards.append({
                        "card_id": card_id,
                        "total_tests": stats["total"],
                        "success_count": stats["success"],
                        "success_rate": round((stats["success"] / stats["total"]) * 100, 2)
                    })
            best_cards.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)
        else:
            best_cards = result_tracker.get_best_cards(1000)

        # Paginate (default 10 per page)
        return jsonify(sort_and_paginate(best_cards, default_sort_by='success_rate'))

    @bp.route('/results/best-sites', methods=['GET'])
    def get_best_sites():
        """Get best performing sites. Supports pagination and ?mode= filter."""
        managers = get_managers()
        result_tracker = managers['result_tracker']
        mode_filter = request.args.get('mode')

        if mode_filter:
            all_results = result_tracker.get_results(limit=None)
            filtered = _filter_by_mode(all_results)
            site_stats = defaultdict(lambda: {"total": 0, "success": 0})
            for r in filtered:
                site = r.get("site_name", r.get("site_config"))
                if not site:
                    continue
                site_stats[site]["total"] += 1
                if is_success(r.get("status", "")):
                    site_stats[site]["success"] += 1

            best_sites = []
            for site, stats in site_stats.items():
                if stats["total"] >= 2:
                    best_sites.append({
                        "site": site,
                        "total_tests": stats["total"],
                        "success_count": stats["success"],
                        "success_rate": round((stats["success"] / stats["total"]) * 100, 2)
                    })
            best_sites.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)
        else:
            best_sites = result_tracker.get_best_sites(1000)

        # Paginate (default 10 per page)
        return jsonify(sort_and_paginate(best_sites, default_sort_by='success_rate'))

    @bp.route('/results/site/<site_name>', methods=['GET'])
    def get_results_by_site(site_name: str):
        """Get all results for a specific site. Supports pagination and sorting."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        results = result_tracker.get_results(site_config=site_name, limit=None)
        results = _filter_by_mode(results)

        # Sort and paginate
        response = sort_and_paginate(results, default_sort_by='timestamp')
        response['site'] = site_name

        return jsonify(response)

    @bp.route('/results', methods=['DELETE'])
    @require_admin
    def delete_all_results():
        """Delete results. Supports ?mode= to delete only a specific mode."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        confirm = request.args.get('confirm', 'false').lower() == 'true'
        if not confirm:
            return error_response("Set ?confirm=true to delete results")

        mode_filter = request.args.get('mode')
        if mode_filter and hasattr(result_tracker, 'delete_results_by_mode'):
            count = result_tracker.delete_results_by_mode(mode_filter)
            return jsonify({"success": True, "deleted_count": count, "mode": mode_filter})

        count = result_tracker.delete_all_results()
        return jsonify({"success": True, "deleted_count": count})

    @bp.route('/results/clear', methods=['POST'])
    @require_admin
    def clear_all_results():
        """Clear results (POST). Supports ?mode= or body {mode} for mode-specific clear."""
        managers = get_managers()
        result_tracker = managers['result_tracker']

        if not result_tracker:
            return error_response("Result tracker not available", status_code=500)

        try:
            mode_filter = request.args.get('mode') or (request.get_json(silent=True) or {}).get('mode')
            if mode_filter and hasattr(result_tracker, 'delete_results_by_mode'):
                count = result_tracker.delete_results_by_mode(mode_filter)
                return jsonify({"success": True, "deleted_count": count, "mode": mode_filter})
            count = result_tracker.delete_all_results()
            return jsonify({"success": True, "deleted_count": count})
        except Exception as e:
            logger.error(f"Error in clear_all_results: {e}", exc_info=True)
            return error_response("Internal server error", status_code=500)

    return bp
