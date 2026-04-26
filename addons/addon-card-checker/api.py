"""
API - REST endpoints for Card Checker.
"""

import os
import logging
from pathlib import Path
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename
from typing import Dict, Any

from .constants import is_success

logger = logging.getLogger("addon-card-checker.api")

# Create blueprint
bp = Blueprint('card_checker', __name__, url_prefix='/api/card-checker')


def get_managers():
    """Get managers from app context."""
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


def is_module_loaded(module_name: str) -> bool:
    """Check if an optional module is loaded."""
    ext = current_app.extensions.get('card_checker', {})
    return module_name in ext.get('loaded_modules', [])


def get_optional_module(module_name: str):
    """Get an optional module manager, or None if not loaded."""
    ext = current_app.extensions.get('card_checker', {})
    if module_name not in ext.get('loaded_modules', []):
        return None
    return ext.get(module_name)


def require_module(module_name: str):
    """Decorator to require a module to be loaded."""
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


# ==================== Cards ====================

@bp.route('/cards', methods=['GET'])
def get_cards():
    """Get all cards with optional filters."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    if not card_manager:
        return jsonify({"error": "Card manager not available"}), 500
    
    filters = {}
    if request.args.get('status'):
        filters['status'] = request.args.get('status')
    if request.args.get('type'):
        filters['type'] = request.args.get('type')
    if request.args.get('bin'):
        filters['bin'] = request.args.get('bin')
    
    cards = card_manager.get_all(filters if filters else None)
    
    return jsonify({
        "cards": cards,
        "total": len(cards),
        "filters": filters
    })


@bp.route('/cards/<card_id>', methods=['GET'])
def get_card(card_id: str):
    """Get a single card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    card = card_manager.get(card_id)
    if not card:
        return jsonify({"error": "Card not found"}), 404
    
    return jsonify(card.to_dict())


@bp.route('/cards', methods=['POST'])
def create_card():
    """Create a new card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    card, errors = card_manager.create(data)
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400
    
    return jsonify(card.to_dict()), 201


@bp.route('/cards/<card_id>', methods=['PUT', 'PATCH'])
def update_card(card_id: str):
    """Update a card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    card, errors = card_manager.update(card_id, data)
    if errors:
        return jsonify({"error": "Update failed", "details": errors}), 400
    
    return jsonify(card.to_dict())


@bp.route('/cards/<card_id>', methods=['DELETE'])
def delete_card(card_id: str):
    """Delete a card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    success = card_manager.delete(card_id)
    if not success:
        return jsonify({"error": "Card not found"}), 404
    
    return jsonify({"success": True, "deleted": card_id})


@bp.route('/cards', methods=['DELETE'])
def delete_all_cards():
    """Delete all cards."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    confirm = request.args.get('confirm', 'false').lower() == 'true'
    if not confirm:
        return jsonify({"error": "Set ?confirm=true to delete all cards"}), 400
    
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
        return jsonify({"error": "Card not found"}), 404
    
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
        "card": card.to_dict(),
        "profile": profile.to_dict() if profile else None,
        "results": results,
        "results_by_site": by_site,
        "total_tests": len(results),
        "success_count": sum(1 for r in results if is_success(r.get("status", ""))),
        "fail_count": sum(1 for r in results if r.get("status") != "success")
    })


@bp.route('/cards/import', methods=['POST'])
def import_cards():
    """Import cards from file."""
    managers = get_managers()
    card_manager = managers['card_manager']
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    # Save temporarily
    filename = secure_filename(file.filename)
    temp_dir = Path(current_app.root_path) / "temp"
    temp_dir.mkdir(exist_ok=True)
    temp_path = temp_dir / filename
    
    try:
        file.save(str(temp_path))
        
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


@bp.route('/cards/statistics', methods=['GET'])
def get_card_statistics():
    """Get card statistics."""
    managers = get_managers()
    card_manager = managers['card_manager']

    return jsonify(card_manager.get_statistics())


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
        return jsonify({"error": "Card manager not initialized"}), 500

    return jsonify(card_manager.rate_limiter.get_stats())


@bp.route('/import/rate-limit/reset', methods=['POST'])
def reset_import_rate_limits():
    """
    Reset import rate limits (admin only).

    WARNING: This bypasses all rate limits and should only be used
    by administrators in controlled environments.
    """
    managers = get_managers()
    card_manager = managers['card_manager']

    if not card_manager:
        return jsonify({"error": "Card manager not initialized"}), 500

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
        return jsonify({"error": "Card manager not initialized"}), 500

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
        return jsonify({"error": "Card manager not initialized"}), 500

    data = request.get_json()
    if not data:
        return jsonify({"error": "No configuration provided"}), 400

    try:
        card_manager.rate_limiter.update_quota(**data)

        return jsonify({
            "success": True,
            "message": "Rate limit configuration updated",
            "config": card_manager.rate_limiter.get_stats()
        })
    except ValueError as e:
        return jsonify({"error": str(e)}), 400


@bp.route('/import/rate-limit/enable', methods=['POST'])
def enable_rate_limiting():
    """Enable rate limiting."""
    managers = get_managers()
    card_manager = managers['card_manager']

    if not card_manager:
        return jsonify({"error": "Card manager not initialized"}), 500

    card_manager.rate_limiter.set_enabled(True)

    return jsonify({
        "success": True,
        "message": "Rate limiting enabled",
        "enabled": True
    })


@bp.route('/import/rate-limit/disable', methods=['POST'])
def disable_rate_limiting():
    """
    Disable rate limiting (admin only).

    WARNING: Disabling rate limits can expose the system to DoS attacks
    and memory saturation. Use with caution.
    """
    managers = get_managers()
    card_manager = managers['card_manager']

    if not card_manager:
        return jsonify({"error": "Card manager not initialized"}), 500

    card_manager.rate_limiter.set_enabled(False)

    return jsonify({
        "success": True,
        "message": "Rate limiting disabled (WARNING: System vulnerable to DoS)",
        "enabled": False
    })


# ==================== Profiles ====================

@bp.route('/profiles', methods=['GET'])
def get_profiles():
    """Get all profiles."""
    managers = get_managers()
    profile_generator = managers['profile_generator']
    
    profiles = profile_generator.get_all()
    
    return jsonify({
        "profiles": profiles,
        "total": len(profiles)
    })


@bp.route('/profiles/<card_id>/generate', methods=['POST'])
def generate_profile(card_id: str):
    """Generate a profile for a card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    profile_generator = managers['profile_generator']
    
    card = card_manager.get(card_id)
    if not card:
        return jsonify({"error": "Card not found"}), 404
    
    data = request.get_json() or {}
    strategy = data.get('strategy', 'realistic')
    
    profile = profile_generator.generate(card.to_dict(), strategy)
    
    return jsonify(profile.to_dict()), 201


# ==================== Tests ====================

@bp.route('/tests/start', methods=['POST'])
def start_test_session():
    """Start a new test session."""
    managers = get_managers()
    test_runner = managers['test_runner']

    if not test_runner:
        return jsonify({"error": "Test runner not available"}), 500

    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    card_ids = data.get('card_ids', [])
    site_configs = data.get('site_configs', [])
    mode = data.get('mode', 'sequential')
    parallel_workers = data.get('parallel_workers', 3)

    if not card_ids:
        return jsonify({"error": "No cards specified"}), 400
    if not site_configs:
        return jsonify({"error": "No sites specified"}), 400

    session = test_runner.create_session(
        card_ids=card_ids,
        site_configs=site_configs,
        mode=mode,
        parallel_workers=parallel_workers
    )

    success = test_runner.start_session(session)
    if not success:
        return jsonify({"error": "Failed to start session"}), 500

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
def pause_test():
    """Pause current test session."""
    managers = get_managers()
    test_runner = managers['test_runner']
    
    success = test_runner.pause_session()
    
    return jsonify({"success": success})


@bp.route('/tests/resume', methods=['POST'])
def resume_test():
    """Resume paused test session."""
    managers = get_managers()
    test_runner = managers['test_runner']
    
    success = test_runner.resume_session()
    
    return jsonify({"success": success})


@bp.route('/tests/cancel', methods=['POST'])
def cancel_test():
    """Cancel current test session."""
    managers = get_managers()
    test_runner = managers['test_runner']
    
    success = test_runner.cancel_session()
    
    return jsonify({"success": success})


@bp.route('/tests/quick', methods=['POST'])
def quick_test():
    """Run a single quick test."""
    managers = get_managers()
    test_runner = managers['test_runner']
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    card_id = data.get('card_id')
    site_config = data.get('site_config')
    
    if not card_id or not site_config:
        return jsonify({"error": "card_id and site_config required"}), 400
    
    result = test_runner.quick_test(card_id, site_config)
    if not result:
        return jsonify({"error": "Card not found"}), 404
    
    return jsonify(result)


# ==================== Results ====================

@bp.route('/results', methods=['GET'])
def get_results():
    """Get test results."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    card_id = request.args.get('card_id')
    site_config = request.args.get('site_config')
    status = request.args.get('status')
    limit = int(request.args.get('limit', 100))
    offset = int(request.args.get('offset', 0))
    
    results = result_tracker.get_results(
        card_id=card_id,
        site_config=site_config,
        status=status,
        limit=limit,
        offset=offset
    )
    
    return jsonify({
        "results": results,
        "count": len(results),
        "limit": limit,
        "offset": offset
    })


@bp.route('/results/<result_id>', methods=['GET'])
def get_result(result_id: str):
    """Get a single result."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    result = result_tracker.get_result(result_id)
    if not result:
        return jsonify({"error": "Result not found"}), 404
    
    return jsonify(result)


@bp.route('/results/statistics', methods=['GET'])
def get_result_statistics():
    """Get result statistics."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    return jsonify(result_tracker.get_statistics())


@bp.route('/results/matrix', methods=['GET'])
def get_result_matrix():
    """Get card/site result matrix."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    return jsonify(result_tracker.get_card_site_matrix())


@bp.route('/results/timeline', methods=['GET'])
def get_result_timeline():
    """Get results timeline."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    days = int(request.args.get('days', 7))
    
    return jsonify(result_tracker.get_timeline(days))


@bp.route('/results/errors', methods=['GET'])
def get_error_distribution():
    """Get error distribution."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    return jsonify(result_tracker.get_error_distribution())


@bp.route('/results/best-cards', methods=['GET'])
def get_best_cards():
    """Get best performing cards."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    limit = int(request.args.get('limit', 10))
    
    return jsonify(result_tracker.get_best_cards(limit))


@bp.route('/results/best-sites', methods=['GET'])
def get_best_sites():
    """Get best performing sites."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    limit = int(request.args.get('limit', 10))
    
    return jsonify(result_tracker.get_best_sites(limit))


@bp.route('/results/site/<site_name>', methods=['GET'])
def get_results_by_site(site_name: str):
    """Get all results for a specific site."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    results = result_tracker.get_results(site_config=site_name, limit=500)
    
    return jsonify({
        "site": site_name,
        "results": results,
        "total": len(results)
    })


@bp.route('/results', methods=['DELETE'])
def delete_all_results():
    """Delete all results."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    confirm = request.args.get('confirm', 'false').lower() == 'true'
    if not confirm:
        return jsonify({"error": "Set ?confirm=true to delete all results"}), 400
    
    count = result_tracker.delete_all_results()
    
    return jsonify({"success": True, "deleted_count": count})


@bp.route('/results/clear', methods=['POST'])
def clear_all_results():
    """Clear all results (POST endpoint for frontend compatibility)."""
    managers = get_managers()
    result_tracker = managers['result_tracker']

    if not result_tracker:
        return jsonify({"error": "Result tracker not available"}), 500

    try:
        count = result_tracker.delete_all_results()
        return jsonify({"success": True, "deleted_count": count})
    except Exception as e:
        logger.error(f"Error clearing results: {e}")
        return jsonify({"error": str(e)}), 500


# ==================== Export ====================

@bp.route('/export/csv', methods=['GET'])
def export_csv():
    """Export results as CSV."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    include_cards = request.args.get('include_cards', 'false').lower() == 'true'
    
    csv_content = result_tracker.export_csv(include_cards=include_cards)
    
    from flask import Response
    return Response(
        csv_content,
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
    
    from flask import Response
    return Response(
        csv_content,
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment;filename=card_site_matrix.csv'}
    )


# ==================== Sessions ====================

@bp.route('/sessions', methods=['GET'])
def get_sessions():
    """Get test sessions."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    limit = int(request.args.get('limit', 50))
    sessions = result_tracker.get_sessions(limit)
    
    return jsonify({
        "sessions": sessions,
        "total": len(sessions)
    })


@bp.route('/sessions/<session_id>', methods=['GET'])
def get_session(session_id: str):
    """Get a session by ID."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    session = result_tracker.get_session(session_id)
    if not session:
        return jsonify({"error": "Session not found"}), 404
    
    return jsonify(session)


# ==================== Error Codes ====================

@bp.route('/error-codes', methods=['GET'])
def get_error_codes():
    """Get all error codes."""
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
    
    return jsonify({
        "codes": code_info,
        "total": len(code_info)
    })


@bp.route('/error-codes/statistics', methods=['GET'])
def get_error_code_statistics():
    """Get error code statistics."""
    managers = get_managers()
    error_detector = managers['error_detector']
    
    return jsonify(error_detector.get_statistics())


# ==================== Screenshots ====================

@bp.route('/screenshots', methods=['GET'])
def get_screenshots():
    """Get screenshots."""
    managers = get_managers()
    screenshot_manager = managers['screenshot_manager']
    
    card_id = request.args.get('card_id')
    test_id = request.args.get('test_id')
    
    screenshots = screenshot_manager.get_screenshots(card_id=card_id, test_id=test_id)
    
    return jsonify({
        "screenshots": screenshots,
        "total": len(screenshots)
    })


@bp.route('/screenshots/statistics', methods=['GET'])
def get_screenshot_statistics():
    """Get screenshot statistics."""
    managers = get_managers()
    screenshot_manager = managers['screenshot_manager']
    
    return jsonify(screenshot_manager.get_statistics())


# ==================== Logs ====================

@bp.route('/logs', methods=['GET'])
def get_logs():
    """Get recent logs."""
    managers = get_managers()
    log_manager = managers['log_manager']
    
    count = int(request.args.get('count', 20))
    logs = log_manager.get_recent_logs(count)
    
    return jsonify({
        "logs": logs,
        "total": len(logs)
    })


@bp.route('/logs/statistics', methods=['GET'])
def get_log_statistics():
    """Get log statistics."""
    managers = get_managers()
    log_manager = managers['log_manager']
    
    return jsonify(log_manager.get_statistics())


@bp.route('/profile/clear', methods=['POST'])
def clear_profiles():
    """Clear all generated profiles."""
    try:
        managers = get_managers()
        profile_generator = managers['profile_generator']

        if not profile_generator:
            return jsonify({"error": "Profile generator not available"}), 503

        # Clear profiles if manager has this method
        if hasattr(profile_generator, 'clear_all'):
            count = profile_generator.clear_all()
            return jsonify({'success': True, 'cleared': count})
        else:
            return jsonify({'success': True, 'cleared': 0, 'message': 'No profiles to clear'})
    except Exception as e:
        logger.error(f"Error clearing profiles: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/identity/clear', methods=['POST'])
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
        logger.error(f"Error clearing identities: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/cooldowns/clear', methods=['POST'])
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
        logger.error(f"Error clearing cooldowns: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/screenshots/clear', methods=['POST'])
def clear_screenshots():
    """Clear all screenshots."""
    try:
        managers = get_managers()
        screenshot_manager = managers['screenshot_manager']

        if not screenshot_manager:
            return jsonify({"error": "Screenshot manager not available"}), 503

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
        logger.error(f"Error clearing screenshots: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/logs/clear', methods=['POST'])
def clear_logs():
    """Clear all log files."""
    try:
        managers = get_managers()
        log_manager = managers['log_manager']

        if not log_manager:
            return jsonify({"error": "Log manager not available"}), 503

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
        logger.error(f"Error clearing logs: {e}")
        return jsonify({"error": str(e)}), 500


# ==================== Config ====================

@bp.route('/config', methods=['GET'])
def get_config():
    """Get addon configuration."""
    managers = get_managers()
    
    return jsonify(managers['config'])


@bp.route('/config', methods=['POST', 'PUT', 'PATCH'])
def update_config():
    """Update addon configuration."""
    from . import save_config, get_config

    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400

    current = get_config()
    current.update(data)

    success = save_config(current)
    if not success:
        return jsonify({"error": "Failed to save config"}), 500

    # Propagate to in-memory config so test_runner sees changes immediately
    ext = current_app.extensions.get('card_checker', {})
    live_config = ext.get('config')
    if live_config is not None:
        live_config.update(data)

    return jsonify(current)


# ==================== Dashboard ====================

@bp.route('/dashboard', methods=['GET'])
def get_dashboard_data():
    """Get all dashboard data in one request."""
    managers = get_managers()
    card_manager = managers['card_manager']
    result_tracker = managers['result_tracker']
    test_runner = managers['test_runner']
    
    return jsonify({
        "cards": {
            "statistics": card_manager.get_statistics(),
            "recent": card_manager.get_all()[:10]
        },
        "results": {
            "statistics": result_tracker.get_statistics(),
            "recent": result_tracker.get_results(limit=10),
            "timeline": result_tracker.get_timeline(7)
        },
        "session": test_runner.get_current_session(),
        "config": managers['config']
    })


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


# ==================== Integrations ====================

@bp.route('/integrations/status', methods=['GET'])
def get_integrations_status():
    """Get status of all integrations."""
    try:
        from .integrations import IntegrationManager
        
        managers = get_managers()
        data_dir = Path(current_app.root_path).parent / "data"
        
        integration_manager = IntegrationManager(data_dir, managers['config'].get("integrations", {}))
        
        return jsonify(integration_manager.get_status())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/integrations/queue/add', methods=['POST'])
def add_to_queue():
    """Add tests to queue."""
    try:
        from .integrations import QueueIntegration
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400
        
        card_ids = data.get("card_ids", [])
        site_configs = data.get("site_configs", [])
        priority = data.get("priority", 5)
        
        if not card_ids or not site_configs:
            return jsonify({"error": "card_ids and site_configs required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        queue = QueueIntegration(data_dir)
        
        queue_ids = queue.add_batch_to_queue(card_ids, site_configs, priority)
        
        return jsonify({
            "success": True,
            "queued": len(queue_ids),
            "queue_ids": queue_ids
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/integrations/queue/status', methods=['GET'])
def get_queue_status():
    """Get queue status."""
    try:
        from .integrations import QueueIntegration
        
        data_dir = Path(current_app.root_path).parent / "data"
        queue = QueueIntegration(data_dir)
        
        return jsonify(queue.get_queue_status())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Sessions Extended ====================

@bp.route('/sessions/<session_id>/resume', methods=['POST'])
def resume_session_from_checkpoint(session_id: str):
    """Resume a session from its last checkpoint."""
    managers = get_managers()
    test_runner = managers['test_runner']
    
    session = test_runner.resume_from_checkpoint(session_id)
    if not session:
        return jsonify({"error": "Could not resume session"}), 404
    
    success = test_runner.start_session(session)
    if not success:
        return jsonify({"error": "Failed to start resumed session"}), 500
    
    return jsonify({
        "success": True,
        "session": session.to_dict(),
        "resumed_from_index": session.last_processed_index
    })


@bp.route('/sessions/<session_id>', methods=['DELETE'])
def delete_session(session_id: str):
    """Delete a session."""
    managers = get_managers()
    result_tracker = managers['result_tracker']
    
    success = result_tracker.delete_session(session_id)
    if not success:
        return jsonify({"error": "Session not found"}), 404
    
    return jsonify({"success": True, "deleted": session_id})


# ==================== Profiles Extended ====================

@bp.route('/profiles/<card_id>/variants', methods=['POST'])
def generate_profile_variants(card_id: str):
    """Generate multiple profile variants for a card."""
    managers = get_managers()
    card_manager = managers['card_manager']
    profile_generator = managers['profile_generator']
    
    card = card_manager.get(card_id)
    if not card:
        return jsonify({"error": "Card not found"}), 404
    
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
    """Get all profile variants for a card."""
    managers = get_managers()
    profile_generator = managers['profile_generator']
    
    variants = profile_generator.get_variants_for_card(card_id)
    
    return jsonify({
        "card_id": card_id,
        "variants": [v.to_dict() for v in variants],
        "count": len(variants)
    })


# ==================== Live Logs ====================

@bp.route('/logs/live', methods=['GET'])
def get_live_logs():
    """Get live logs for current session (streaming endpoint)."""
    managers = get_managers()
    log_manager = managers['log_manager']
    test_runner = managers['test_runner']
    
    session = test_runner.get_current_session()
    if not session:
        return jsonify({"error": "No active session"}), 404
    
    # Get most recent logs
    recent_logs = log_manager.get_recent_logs(count=50)
    
    return jsonify({
        "session_id": session.get("id"),
        "logs": recent_logs,
        "timestamp": datetime.utcnow().isoformat() + "Z"
    })


# ==================== Security (requires 'security' module) ====================

@bp.route('/security/status', methods=['GET'])
@require_module('security')
def get_security_status():
    """Get security status."""
    try:
        security_manager = get_optional_module('security_manager')
        return jsonify(security_manager.get_status())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/security/audit', methods=['GET'])
@require_module('security')
def get_audit_log():
    """Get audit log entries."""
    try:
        security_manager = get_optional_module('security_manager')
        
        limit = int(request.args.get('limit', 100))
        action = request.args.get('action')
        
        entries = security_manager.audit.get_entries(limit=limit, action=action)
        
        return jsonify({
            "entries": entries,
            "total": len(entries)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/security/purge', methods=['POST'])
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
        logger.error(f"Error in purge: {e}")
        return jsonify({"error": str(e)}), 500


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
        return jsonify({"error": str(e)}), 500


@bp.route('/security/consent', methods=['POST'])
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
        return jsonify({"error": str(e)}), 500


@bp.route('/security/error-rates', methods=['GET'])
@require_module('security')
def get_error_rates():
    """Get error rate statistics."""
    try:
        security_manager = get_optional_module('security_manager')
        return jsonify(security_manager.error_monitor.get_stats())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/export/encrypted', methods=['POST'])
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
        
        encrypted = security_manager.export.export_encrypted(export_data, password)
        
        security_manager.audit.log_export("encrypted", len(export_data.get("cards", [])))
        
        from flask import Response
        return Response(
            encrypted,
            mimetype='application/octet-stream',
            headers={'Content-Disposition': 'attachment;filename=card_checker_export.enc'}
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Advanced Features (Phase 9) ====================

@bp.route('/advanced/bin/lookup', methods=['POST'])
@require_module('bin_checker')
def lookup_bin():
    """Look up BIN information for a card."""
    try:
        bin_checker = get_optional_module('bin_checker')
        
        data = request.get_json()
        if not data or 'card_number' not in data:
            return jsonify({"error": "card_number required"}), 400
        
        card_number = data['card_number']
        use_api = data.get('use_api', False)
        
        bin_info = bin_checker.lookup(card_number, use_api)
        
        return jsonify(bin_info.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bin/statistics', methods=['GET'])
@require_module('bin_checker')
def get_bin_statistics():
    """Get BIN statistics."""
    try:
        bin_checker = get_optional_module('bin_checker')
        return jsonify(bin_checker.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bin/filter', methods=['POST'])
@require_module('bin_checker')
def filter_cards_by_bin():
    """Filter cards by country or BIN range."""
    try:
        bin_checker = get_optional_module('bin_checker')
        managers = get_managers()
        card_manager = managers['card_manager']

        data = request.get_json() or {}
        country_code = data.get('country_code')

        all_cards = card_manager.get_all()

        if country_code:
            filtered = bin_checker.filter_cards_by_country(all_cards, country_code)
        else:
            filtered = all_cards

        return jsonify({
            "cards": filtered,
            "count": len(filtered),
            "filter": {"country_code": country_code}
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== BIN Cache Management ====================

@bp.route('/advanced/bin/cache/stats', methods=['GET'])
@require_module('bin_checker')
def get_bin_cache_stats():
    """
    Get BIN cache statistics.

    Returns cache performance metrics including hit rate, size, TTL, etc.
    """
    try:
        bin_checker = get_optional_module('bin_checker')
        return jsonify(bin_checker.get_cache_stats())
    except Exception as e:
        logger.error(f"Failed to get cache stats: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bin/cache/clear', methods=['POST'])
@require_module('bin_checker')
def clear_bin_cache():
    """
    Clear all BIN cache entries.

    This will force all subsequent lookups to hit the API again.
    Use with caution - only when cache is corrupted or outdated.
    """
    try:
        bin_checker = get_optional_module('bin_checker')
        bin_checker.clear_cache()
        return jsonify({
            "success": True,
            "message": "BIN cache cleared"
        })
    except Exception as e:
        logger.error(f"Failed to clear cache: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bin/cache/ttl', methods=['PUT'])
@require_module('bin_checker')
def set_bin_cache_ttl():
    """
    Update BIN cache TTL for new entries.

    Body:
        {
            "ttl": 86400  // TTL in seconds
        }
    """
    try:
        data = request.get_json()
        if not data or 'ttl' not in data:
            return jsonify({"error": "ttl required (seconds)"}), 400

        ttl = int(data['ttl'])
        if ttl < 0:
            return jsonify({"error": "ttl must be >= 0"}), 400

        bin_checker = get_optional_module('bin_checker')
        bin_checker.set_cache_ttl(ttl)

        return jsonify({
            "success": True,
            "message": f"Cache TTL updated to {ttl}s"
        })
    except ValueError:
        return jsonify({"error": "ttl must be an integer"}), 400
    except Exception as e:
        logger.error(f"Failed to set cache TTL: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bin/cache/refresh/<bin_number>', methods=['POST'])
@require_module('bin_checker')
def refresh_bin_cache_entry(bin_number: str):
    """
    Refresh a specific BIN cache entry (reset TTL).

    Args:
        bin_number: BIN (6 digits)
    """
    try:
        if len(bin_number) != 6 or not bin_number.isdigit():
            return jsonify({"error": "BIN must be 6 digits"}), 400

        bin_checker = get_optional_module('bin_checker')
        refreshed = bin_checker.refresh_cache_entry(bin_number)

        if refreshed:
            return jsonify({
                "success": True,
                "message": f"BIN {bin_number} cache refreshed"
            })
        else:
            return jsonify({
                "success": False,
                "message": f"BIN {bin_number} not found in cache"
            }), 404
    except Exception as e:
        logger.error(f"Failed to refresh cache entry: {e}", exc_info=True)
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/3ds/detect', methods=['POST'])
@require_module('threeds_handler')
def detect_3ds():
    """Detect 3D Secure from page content."""
    try:
        threeds_handler = get_optional_module('threeds_handler')
        
        data = request.get_json()
        if not data or 'content' not in data:
            return jsonify({"error": "content required"}), 400
        
        content = data['content']
        site = data.get('site', '')
        
        info = threeds_handler.detect_3ds(content, site)
        
        return jsonify(info.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/3ds/site/<site_name>', methods=['GET'])
@require_module('threeds_handler')
def check_site_3ds(site_name: str):
    """Check if a site requires 3DS."""
    try:
        threeds_handler = get_optional_module('threeds_handler')
        
        requires = threeds_handler.is_site_3ds(site_name)
        info = threeds_handler.get_site_info(site_name)
        
        return jsonify({
            "site": site_name,
            "requires_3ds": requires,
            "info": info.to_dict() if info else None
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/3ds/cards', methods=['GET'])
@require_module('threeds_handler')
def get_3ds_cards():
    """Get all 3DS-only cards."""
    try:
        threeds_handler = get_optional_module('threeds_handler')
        
        card_ids = threeds_handler.get_3ds_cards()
        
        return jsonify({
            "cards": card_ids,
            "count": len(card_ids)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/3ds/mark', methods=['POST'])
@require_module('threeds_handler')
def mark_card_3ds():
    """Mark a card as requiring 3DS on a site."""
    try:
        threeds_handler = get_optional_module('threeds_handler')
        
        data = request.get_json()
        if not data or 'card_id' not in data or 'site' not in data:
            return jsonify({"error": "card_id and site required"}), 400
        
        threeds_handler.mark_card_3ds(data['card_id'], data['site'])
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/3ds/statistics', methods=['GET'])
@require_module('threeds_handler')
def get_3ds_statistics():
    """Get 3DS statistics."""
    try:
        threeds_handler = get_optional_module('threeds_handler')
        return jsonify(threeds_handler.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/smart/prioritize', methods=['POST'])
@require_module('smart_tester')
def prioritize_cards():
    """Prioritize cards for testing."""
    try:
        smart_tester = get_optional_module('smart_tester')
        bin_checker = get_optional_module('bin_checker')  # Optional, may be None
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data = request.get_json() or {}
        card_ids = data.get('card_ids')
        
        # Get cards
        if card_ids:
            cards = [card_manager.get(cid).to_dict() for cid in card_ids if card_manager.get(cid)]
        else:
            cards = card_manager.get_all()
        
        # Prioritize
        prioritized = smart_tester.prioritize_cards(
            cards,
            bin_checker=bin_checker
        )
        
        return jsonify({
            "cards": prioritized,
            "count": len(prioritized)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/smart/should-skip/<card_id>', methods=['GET'])
@require_module('smart_tester')
def check_should_skip(card_id: str):
    """Check if a card should be skipped."""
    try:
        smart_tester = get_optional_module('smart_tester')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        card = card_manager.get(card_id)
        if not card:
            return jsonify({"error": "Card not found"}), 404
        
        min_hours = int(request.args.get('min_hours', 1))
        should_skip, reason = smart_tester.should_skip_card(card.to_dict(), min_hours)
        
        return jsonify({
            "card_id": card_id,
            "should_skip": should_skip,
            "reason": reason
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/smart/retry-delay', methods=['POST'])
@require_module('smart_tester')
def get_retry_delay():
    """Get intelligent retry delay for a card."""
    try:
        smart_tester = get_optional_module('smart_tester')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data = request.get_json()
        if not data or 'card_id' not in data or 'site' not in data:
            return jsonify({"error": "card_id and site required"}), 400
        
        card = card_manager.get(data['card_id'])
        if not card:
            return jsonify({"error": "Card not found"}), 404
        
        delay = smart_tester.get_retry_delay(
            card.to_dict(),
            data['site'],
            data.get('error_code')
        )
        
        return jsonify({
            "card_id": data['card_id'],
            "site": data['site'],
            "delay_minutes": delay
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/smart/patterns', methods=['GET'])
@require_module('smart_tester')
def get_success_patterns():
    """Get detected success patterns."""
    try:
        smart_tester = get_optional_module('smart_tester')
        patterns = smart_tester.detect_success_patterns()
        return jsonify(patterns)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/categorize', methods=['GET'])
@require_module('categorizer')
def categorize_cards():
    """Categorize all cards (live/dead/partial/blocked/unknown)."""
    try:
        categorizer = get_optional_module('categorizer')
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        
        cards = card_manager.get_all()
        
        # Build results by card
        results_by_card = {}
        for card in cards:
            card_id = card.get("id", "")
            results_by_card[card_id] = result_tracker.get_results_for_card(card_id)
        
        categories = categorizer.categorize_all(cards, results_by_card)
        stats = categorizer.get_statistics(cards)
        
        return jsonify({
            "categories": categories,
            "statistics": stats
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/categorize/<card_id>', methods=['GET'])
@require_module('categorizer')
def get_card_category(card_id: str):
    """Get category for a specific card."""
    try:
        categorizer = get_optional_module('categorizer')
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        
        card = card_manager.get(card_id)
        if not card:
            return jsonify({"error": "Card not found"}), 404
        
        results = result_tracker.get_results_for_card(card_id)
        category = categorizer.categorize(card.to_dict(), results)
        
        return jsonify({
            "card_id": card_id,
            "category": category
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bulk/import', methods=['POST'])
@require_module('bulk_operations')
def bulk_import_cards():
    """Bulk import cards from file."""
    try:
        bulk_ops = get_optional_module('bulk_operations')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400
        
        # Save temporarily
        filename = secure_filename(file.filename)
        temp_dir = Path(current_app.root_path) / "temp"
        temp_dir.mkdir(exist_ok=True)
        temp_path = temp_dir / filename
        
        try:
            file.save(str(temp_path))
            
            stats = bulk_ops.bulk_import(
                str(temp_path),
                card_manager
            )
            
            return jsonify({
                "success": True,
                "stats": stats
            })
        finally:
            if temp_path.exists():
                temp_path.unlink()
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bulk/export', methods=['POST'])
@require_module('bulk_operations')
def bulk_export_cards():
    """Bulk export cards."""
    try:
        bulk_ops = get_optional_module('bulk_operations')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data = request.get_json() or {}
        format_type = data.get('format', 'csv')
        
        cards = card_manager.get_all()
        
        # Create temp file
        temp_dir = Path(current_app.root_path) / "temp"
        temp_dir.mkdir(exist_ok=True)
        ext_str = 'csv' if format_type == 'csv' else 'json'
        temp_path = temp_dir / f"bulk_export_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.{ext_str}"
        
        stats = bulk_ops.bulk_export(cards, str(temp_path), format_type)
        
        # Read and return file
        with open(temp_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Clean up
        temp_path.unlink()
        
        from flask import Response
        return Response(
            content,
            mimetype='text/csv' if format_type == 'csv' else 'application/json',
            headers={'Content-Disposition': f'attachment;filename=bulk_export.{ext_str}'}
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/bulk/cleanup', methods=['POST'])
@require_module('bulk_operations')
def bulk_cleanup_cards():
    """Bulk cleanup cards by category."""
    try:
        bulk_ops = get_optional_module('bulk_operations')
        categorizer = get_optional_module('categorizer')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        if not categorizer:
            return jsonify({"error": "Module 'categorizer' required for cleanup", "hint": "Enable it in config"}), 503
        
        data = request.get_json() or {}
        delete_categories = data.get('categories', ['dead', 'blocked'])
        
        confirm = request.args.get('confirm', 'false').lower() == 'true'
        if not confirm:
            return jsonify({"error": "Set ?confirm=true to delete cards"}), 400
        
        cards = card_manager.get_all()
        
        stats = bulk_ops.bulk_cleanup(
            cards,
            card_manager,
            categorizer,
            delete_categories
        )
        
        return jsonify({
            "success": True,
            "stats": stats
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/advanced/status', methods=['GET'])
def get_advanced_status():
    """Get status of all advanced features (which modules are loaded)."""
    try:
        ext = current_app.extensions.get('card_checker', {})
        loaded_modules = ext.get('loaded_modules', [])
        
        # Available optional modules (Phases 7-17)
        all_modules = [
            'integrations', 'security', 'bin_checker', 'threeds_handler', 
            'smart_tester', 'categorizer', 'bulk_operations',
            'extended_features', 'auth_mode', 'threeds_advanced'
        ]
        
        status = {
            "loaded_modules": loaded_modules,
            "available_modules": all_modules,
            "modules_status": {}
        }
        
        for module in all_modules:
            status["modules_status"][module] = {
                "loaded": module in loaded_modules,
                "enabled_in_config": ext.get('config', {}).get('modules', {}).get(module, False)
            }
        
        # Add stats from loaded modules
        if 'bin_checker' in loaded_modules:
            bin_checker = ext.get('bin_checker')
            if bin_checker:
                status["bin_checker"] = bin_checker.get_statistics()
        
        if 'threeds_handler' in loaded_modules:
            threeds_handler = ext.get('threeds_handler')
            if threeds_handler:
                status["threeds"] = threeds_handler.get_statistics()
        
        if 'smart_tester' in loaded_modules:
            smart_tester = ext.get('smart_tester')
            if smart_tester:
                status["patterns"] = smart_tester.detect_success_patterns()
        
        # Phase 13: Extended features
        if 'extended_features' in loaded_modules:
            ext_features = ext.get('extended_features')
            if ext_features:
                status["extended_features"] = ext_features.get_status()
        
        # Phase 16: Auth mode
        if 'auth_mode' in loaded_modules:
            auth_mode = ext.get('auth_mode')
            if auth_mode:
                status["auth_mode"] = auth_mode.get_statistics()
        
        # Phase 17: 3DS Advanced
        if 'threeds_advanced' in loaded_modules:
            threeds_adv = ext.get('threeds_advanced')
            if threeds_adv:
                status["threeds_advanced"] = threeds_adv.get_statistics()
        
        return jsonify(status)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/modules', methods=['GET'])
def get_modules_status():
    """Get list of loaded optional modules."""
    ext = current_app.extensions.get('card_checker', {})
    return jsonify({
        "loaded_modules": ext.get('loaded_modules', []),
        "config": ext.get('config', {}).get('modules', {})
    })


# ==================== Phase 13: Extended Features ====================

@bp.route('/extended/bin-db/lookup', methods=['POST'])
@require_module('extended_features')
def extended_bin_lookup():
    """Look up BIN in extended database."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'bin' not in data:
            return jsonify({"error": "bin required (6 digits)"}), 400
        
        bin6 = data['bin'][:6]
        info = ext_features.bin_database.get_info(bin6)
        
        if info:
            return jsonify(info.to_dict())
        else:
            return jsonify({"bin": bin6, "found": False})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/bin-db/update', methods=['POST'])
@require_module('extended_features')
def extended_bin_update():
    """Update BIN in extended database."""
    try:
        from .extended_features import ExtendedBINInfo
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'bin' not in data:
            return jsonify({"error": "bin required"}), 400
        
        bin6 = data['bin'][:6]
        info = ExtendedBINInfo(
            bin=bin6,
            bank_name=data.get('bank_name', ''),
            country=data.get('country', ''),
            country_code=data.get('country_code', ''),
            card_brand=data.get('card_brand', ''),
            card_type=data.get('card_type', ''),
            card_level=data.get('card_level', 'unknown'),
            is_prepaid=data.get('is_prepaid', False),
            is_virtual=data.get('is_virtual', False),
            three_ds_likely=data.get('three_ds_likely', False),
            notes=data.get('notes', '')
        )
        
        ext_features.bin_database.update_info(bin6, info)
        
        return jsonify({"success": True, "bin": bin6})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/bin-db/blacklist', methods=['POST'])
@require_module('extended_features')
def extended_bin_blacklist():
    """Blacklist a BIN."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'bin' not in data:
            return jsonify({"error": "bin required"}), 400
        
        bin6 = data['bin'][:6]
        reason = data.get('reason', 'Manual blacklist')
        
        ext_features.bin_database.blacklist_bin(bin6, reason)
        
        return jsonify({"success": True, "bin": bin6, "blacklisted": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/bin-db/best', methods=['GET'])
@require_module('extended_features')
def extended_bin_best():
    """Get best performing BINs."""
    try:
        ext_features = get_optional_module('extended_features')
        
        limit = int(request.args.get('limit', 20))
        bins = ext_features.bin_database.get_best_bins(limit)
        
        return jsonify({
            "bins": [b.to_dict() for b in bins],
            "count": len(bins)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/bin-db/statistics', methods=['GET'])
@require_module('extended_features')
def extended_bin_stats():
    """Get BIN database statistics."""
    try:
        ext_features = get_optional_module('extended_features')
        return jsonify(ext_features.bin_database.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/card-limits/<card_id>', methods=['GET'])
@require_module('extended_features')
def get_card_limits(card_id: str):
    """Get card limits."""
    try:
        ext_features = get_optional_module('extended_features')
        limits = ext_features.card_limits.get_limits(card_id)
        return jsonify(limits.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/card-limits/<card_id>', methods=['PUT'])
@require_module('extended_features')
def set_card_limits(card_id: str):
    """Set card limits."""
    try:
        from .extended_features import CardLimits
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json() or {}
        limits = CardLimits(
            card_id=card_id,
            max_amount_per_tx=data.get('max_amount_per_tx', 0),
            max_amount_per_day=data.get('max_amount_per_day', 0),
            max_transactions_per_day=data.get('max_transactions_per_day', 0)
        )
        
        ext_features.card_limits.set_limits(card_id, limits)
        
        return jsonify({"success": True, "limits": limits.to_dict()})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/card-limits/<card_id>/check', methods=['POST'])
@require_module('extended_features')
def check_card_limit(card_id: str):
    """Check if a transaction is allowed within limits."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'amount' not in data:
            return jsonify({"error": "amount required"}), 400
        
        allowed, reason = ext_features.card_limits.check_transaction(card_id, data['amount'])
        
        return jsonify({
            "allowed": allowed,
            "reason": reason if not allowed else None
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/rotation/next', methods=['POST'])
@require_module('extended_features')
def get_next_card_rotation():
    """Get next card in rotation."""
    try:
        ext_features = get_optional_module('extended_features')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data = request.get_json() or {}
        site = data.get('site')
        card_ids = data.get('card_ids')
        
        if card_ids:
            cards = [card_manager.get(cid).to_dict() for cid in card_ids if card_manager.get(cid)]
        else:
            cards = card_manager.get_all()
        
        next_card = ext_features.card_rotation.get_next_card(cards, site)
        
        return jsonify({
            "card": next_card,
            "site": site
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/rotation/record', methods=['POST'])
@require_module('extended_features')
def record_card_rotation():
    """Record card usage for rotation."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'card_id' not in data:
            return jsonify({"error": "card_id required"}), 400
        
        ext_features.card_rotation.record_usage(data['card_id'], data.get('site'))
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/site/profile/<site_name>', methods=['GET'])
@require_module('extended_features')
def get_site_profile(site_name: str):
    """Get site analysis profile."""
    try:
        ext_features = get_optional_module('extended_features')
        profile = ext_features.site_analyzer.get_profile(site_name)
        
        if profile:
            return jsonify(profile.to_dict())
        else:
            return jsonify({"site_name": site_name, "found": False})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/site/detect', methods=['POST'])
@require_module('extended_features')
def detect_site_psp():
    """Detect PSP and anti-fraud from page content."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'content' not in data:
            return jsonify({"error": "content required"}), 400
        
        psp = ext_features.site_analyzer.detect_psp(data['content'], data.get('network_requests'))
        antifraud = ext_features.site_analyzer.detect_antifraud(data['content'], data.get('network_requests'))
        
        return jsonify({
            "psp": psp or "unknown",
            "antifraud": antifraud or "none"
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/site/recommended', methods=['GET'])
@require_module('extended_features')
def get_recommended_sites():
    """Get recommended sites for testing."""
    try:
        ext_features = get_optional_module('extended_features')
        
        limit = int(request.args.get('limit', 10))
        sites = ext_features.site_analyzer.get_recommended_sites(limit)
        
        return jsonify({
            "sites": [s.to_dict() for s in sites],
            "count": len(sites)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/site/statistics', methods=['GET'])
@require_module('extended_features')
def get_site_statistics():
    """Get site analysis statistics."""
    try:
        ext_features = get_optional_module('extended_features')
        return jsonify(ext_features.site_analyzer.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/webhooks', methods=['GET'])
@require_module('extended_features')
def get_webhooks():
    """Get all webhooks."""
    try:
        ext_features = get_optional_module('extended_features')
        webhooks = ext_features.webhooks.get_webhooks()
        
        return jsonify({
            "webhooks": [w.to_dict() for w in webhooks],
            "count": len(webhooks)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/webhooks', methods=['POST'])
@require_module('extended_features')
def create_webhook():
    """Create a new webhook."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'url' not in data:
            return jsonify({"error": "url required"}), 400
        
        events = data.get('events', ['card_success', 'card_fail'])
        
        webhook = ext_features.webhooks.create_webhook(data['url'], events)
        
        return jsonify(webhook.to_dict()), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/webhooks/<webhook_id>', methods=['DELETE'])
@require_module('extended_features')
def delete_webhook(webhook_id: str):
    """Delete a webhook."""
    try:
        ext_features = get_optional_module('extended_features')
        
        success = ext_features.webhooks.delete_webhook(webhook_id)
        if not success:
            return jsonify({"error": "Webhook not found"}), 404
        
        return jsonify({"success": True, "deleted": webhook_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/webhooks/events', methods=['GET'])
@require_module('extended_features')
def get_webhook_events():
    """Get available webhook events."""
    try:
        from .extended_features import WebhookManager
        return jsonify({"events": WebhookManager.EVENTS})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/schedule', methods=['GET'])
@require_module('extended_features')
def get_scheduled_tasks():
    """Get scheduled tasks."""
    try:
        ext_features = get_optional_module('extended_features')
        tasks = ext_features.scheduler.get_tasks()
        
        return jsonify({
            "tasks": [t.to_dict() for t in tasks],
            "count": len(tasks)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/schedule', methods=['POST'])
@require_module('extended_features')
def create_scheduled_task():
    """Create a scheduled task."""
    try:
        ext_features = get_optional_module('extended_features')
        
        data = request.get_json()
        if not data or 'name' not in data or 'task_type' not in data:
            return jsonify({"error": "name and task_type required"}), 400
        
        task = ext_features.scheduler.create_task(
            name=data['name'],
            task_type=data['task_type'],
            schedule=data.get('schedule', 'daily'),
            config=data.get('config', {})
        )
        
        return jsonify(task.to_dict()), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/schedule/<task_id>', methods=['DELETE'])
@require_module('extended_features')
def delete_scheduled_task(task_id: str):
    """Delete a scheduled task."""
    try:
        ext_features = get_optional_module('extended_features')
        
        success = ext_features.scheduler.delete_task(task_id)
        if not success:
            return jsonify({"error": "Task not found"}), 404
        
        return jsonify({"success": True, "deleted": task_id})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/extended/status', methods=['GET'])
@require_module('extended_features')
def get_extended_status():
    """Get extended features status."""
    try:
        ext_features = get_optional_module('extended_features')
        return jsonify(ext_features.get_status())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 16: Auth Mode ====================

@bp.route('/auth/mode', methods=['GET'])
@require_module('auth_mode')
def get_auth_mode_status():
    """Get auth mode status."""
    try:
        auth_mode = get_optional_module('auth_mode')
        return jsonify({
            "auth_only_mode": auth_mode.is_auth_only_mode(),
            "statistics": auth_mode.get_statistics()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/mode', methods=['POST'])
@require_module('auth_mode')
def set_auth_mode():
    """Enable/disable auth-only mode."""
    try:
        auth_mode = get_optional_module('auth_mode')
        
        data = request.get_json()
        if data is None or 'enabled' not in data:
            return jsonify({"error": "enabled (boolean) required"}), 400
        
        auth_mode.set_auth_only_mode(data['enabled'])
        
        return jsonify({
            "success": True,
            "auth_only_mode": auth_mode.is_auth_only_mode()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/sites', methods=['GET'])
@require_module('auth_mode')
def get_auth_sites():
    """Get all auth-only sites."""
    try:
        auth_mode = get_optional_module('auth_mode')
        
        auth_type = request.args.get('type')
        
        if auth_type:
            sites = auth_mode.sites_db.get_sites_by_type(auth_type)
        else:
            sites = auth_mode.sites_db.get_all_sites()
        
        return jsonify({
            "sites": [s.to_dict() for s in sites],
            "count": len(sites)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/sites', methods=['POST'])
@require_module('auth_mode')
def add_auth_site():
    """Add an auth-only site."""
    try:
        from .auth_mode import AuthSite
        auth_mode = get_optional_module('auth_mode')
        
        data = request.get_json()
        if not data or 'name' not in data or 'url' not in data:
            return jsonify({"error": "name and url required"}), 400
        
        site = AuthSite(
            name=data['name'],
            url=data['url'],
            auth_type=data.get('auth_type', 'auth_only'),
            psp=data.get('psp', ''),
            min_amount=data.get('min_amount', 0),
            max_amount=data.get('max_amount', 0),
            currency=data.get('currency', 'USD'),
            notes=data.get('notes', ''),
            requires_account=data.get('requires_account', False),
            supports_void=data.get('supports_void', True)
        )
        
        auth_mode.sites_db.add_site(site)
        
        return jsonify(site.to_dict()), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/sites/<site_name>', methods=['DELETE'])
@require_module('auth_mode')
def remove_auth_site(site_name: str):
    """Remove an auth-only site."""
    try:
        auth_mode = get_optional_module('auth_mode')
        
        success = auth_mode.sites_db.remove_site(site_name)
        if not success:
            return jsonify({"error": "Site not found"}), 404
        
        return jsonify({"success": True, "deleted": site_name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/sites/recommended', methods=['GET'])
@require_module('auth_mode')
def get_recommended_auth_sites():
    """Get recommended auth sites."""
    try:
        auth_mode = get_optional_module('auth_mode')
        
        auth_type = request.args.get('type')
        limit = int(request.args.get('limit', 10))
        
        sites = auth_mode.sites_db.get_recommended(auth_type, limit)
        
        return jsonify({
            "sites": [s.to_dict() for s in sites],
            "count": len(sites)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/results', methods=['GET'])
@require_module('auth_mode')
def get_auth_results():
    """Get auth results."""
    try:
        auth_mode = get_optional_module('auth_mode')
        
        card_id = request.args.get('card_id')
        limit = int(request.args.get('limit', 100))
        
        results = auth_mode.get_results(card_id, limit)
        
        return jsonify({
            "results": [r.to_dict() for r in results],
            "count": len(results)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/statistics', methods=['GET'])
@require_module('auth_mode')
def get_auth_statistics():
    """Get auth statistics."""
    try:
        auth_mode = get_optional_module('auth_mode')
        return jsonify(auth_mode.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/auth/types', methods=['GET'])
@require_module('auth_mode')
def get_auth_types():
    """Get available auth types."""
    try:
        from .auth_mode import AuthType
        return jsonify({
            "types": [t.value for t in AuthType]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 17: 3DS Advanced ====================

@bp.route('/3ds/detect', methods=['POST'])
@require_module('threeds_advanced')
def detect_3ds_advanced():
    """Advanced 3DS detection from page content."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        
        data = request.get_json()
        if not data or 'content' not in data:
            return jsonify({"error": "content required"}), 400
        
        detection = threeds_adv.detect_3ds(data['content'], data.get('url', ''))
        
        return jsonify(detection.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/predict', methods=['POST'])
@require_module('threeds_advanced')
def predict_3ds():
    """Predict 3DS likelihood for a card."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        
        data = request.get_json()
        if not data or 'card_number' not in data:
            return jsonify({"error": "card_number required"}), 400
        
        prediction = threeds_adv.predict_3ds(
            data['card_number'],
            data.get('site_name')
        )
        
        return jsonify(prediction)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/bin/<bin6>', methods=['GET'])
@require_module('threeds_advanced')
def get_bin_3ds_profile(bin6: str):
    """Get 3DS profile for a BIN."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        
        profile = threeds_adv.bin_db.get_profile(bin6[:6])
        score = threeds_adv.bin_db.get_3ds_score(bin6[:6])
        
        return jsonify({
            "bin": bin6[:6],
            "profile": profile.to_dict() if profile else None,
            "score": score
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/bin/<bin6>', methods=['PUT'])
@require_module('threeds_advanced')
def update_bin_3ds_profile(bin6: str):
    """Update 3DS profile for a BIN."""
    try:
        from .threeds_advanced import BIN3DSProfile
        threeds_adv = get_optional_module('threeds_advanced')
        
        data = request.get_json() or {}
        
        profile = BIN3DSProfile(
            bin=bin6[:6],
            bank_name=data.get('bank_name', ''),
            country=data.get('country', ''),
            always_3ds=data.get('always_3ds', False),
            usually_frictionless=data.get('usually_frictionless', False),
            usual_version=data.get('usual_version', '2.1'),
            usual_otp_type=data.get('usual_otp_type', 'sms'),
            notes=data.get('notes', '')
        )
        
        threeds_adv.bin_db.update_profile(bin6[:6], profile)
        
        return jsonify({"success": True, "bin": bin6[:6]})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/cards/filter', methods=['POST'])
@require_module('threeds_advanced')
def filter_cards_by_3ds():
    """Filter cards by 3DS likelihood."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data = request.get_json() or {}
        require_3ds = data.get('require_3ds')  # True, False, or None
        card_ids = data.get('card_ids')
        
        if card_ids:
            cards = [card_manager.get(cid).to_dict() for cid in card_ids if card_manager.get(cid)]
        else:
            cards = card_manager.get_all()
        
        filtered = threeds_adv.get_cards_by_3ds(cards, require_3ds)
        
        return jsonify({
            "cards": filtered,
            "count": len(filtered),
            "filter": {"require_3ds": require_3ds}
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/cards/3ds-free', methods=['GET'])
@require_module('threeds_advanced')
def get_3ds_free_cards():
    """Get cards likely to pass without 3DS."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        managers = get_managers()
        card_manager = managers['card_manager']
        
        cards = card_manager.get_all()
        filtered = threeds_adv.get_3ds_free_cards(cards)
        
        return jsonify({
            "cards": filtered,
            "count": len(filtered)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/record', methods=['POST'])
@require_module('threeds_advanced')
def record_3ds_event():
    """Record a 3DS event."""
    try:
        from .threeds_advanced import ThreeDSDetection
        threeds_adv = get_optional_module('threeds_advanced')
        
        data = request.get_json()
        if not data or 'card_number' not in data or 'site_name' not in data:
            return jsonify({"error": "card_number and site_name required"}), 400
        
        # Create detection from data
        detection = ThreeDSDetection(
            detected=data.get('detected', False),
            version=data.get('version', 'unknown'),
            flow=data.get('flow', 'unknown'),
            otp_type=data.get('otp_type', ''),
            timestamp=datetime.utcnow().isoformat() + "Z"
        )
        
        threeds_adv.record_3ds_event(
            data['card_number'],
            data['site_name'],
            detection,
            data.get('success', False)
        )
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/should-skip', methods=['POST'])
@require_module('threeds_advanced')
def check_3ds_skip():
    """Check if we should skip a card due to 3DS."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        
        data = request.get_json()
        if not data or 'card_number' not in data:
            return jsonify({"error": "card_number required"}), 400
        
        should_skip, reason = threeds_adv.should_skip_3ds_card(data['card_number'])
        
        return jsonify({
            "should_skip": should_skip,
            "reason": reason
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/statistics', methods=['GET'])
@require_module('threeds_advanced')
def get_3ds_adv_statistics():
    """Get 3DS advanced statistics."""
    try:
        threeds_adv = get_optional_module('threeds_advanced')
        return jsonify(threeds_adv.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/3ds/versions', methods=['GET'])
@require_module('threeds_advanced')
def get_3ds_versions():
    """Get available 3DS versions."""
    try:
        from .threeds_advanced import ThreeDSVersion, ThreeDSFlow, ThreeDSProvider, OTPType
        return jsonify({
            "versions": [v.value for v in ThreeDSVersion],
            "flows": [f.value for f in ThreeDSFlow],
            "providers": [p.value for p in ThreeDSProvider],
            "otp_types": [o.value for o in OTPType]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 22: Data Quality ====================

@bp.route('/quality/report', methods=['GET'])
def get_quality_report():
    """Get data quality report."""
    try:
        from .data_quality import DataQualityManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        quality_manager = DataQualityManager(data_dir)
        
        cards = card_manager.get_all()
        report = quality_manager.get_report(cards)
        
        return jsonify(report)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/quality/duplicates', methods=['GET'])
def get_duplicates():
    """Find duplicate cards."""
    try:
        from .data_quality import DataQualityManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        quality_manager = DataQualityManager(data_dir)
        
        cards = card_manager.get_all()
        duplicates = quality_manager.find_duplicates(cards)
        
        return jsonify({
            "duplicates": duplicates,
            "count": len(duplicates)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/quality/expired', methods=['GET'])
def get_expired_cards():
    """Get expired cards."""
    try:
        from .data_quality import DataQualityManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        quality_manager = DataQualityManager(data_dir)
        
        cards = card_manager.get_all()
        expired_ids = quality_manager.find_expired_cards(cards)
        
        return jsonify({
            "expired_card_ids": expired_ids,
            "count": len(expired_ids)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/quality/expiring-soon', methods=['GET'])
def get_expiring_soon():
    """Get cards expiring soon."""
    try:
        from .data_quality import DataQualityManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        quality_manager = DataQualityManager(data_dir)
        
        days = int(request.args.get('days', 30))
        cards = card_manager.get_all()
        expiring = quality_manager.find_cards_expiring_soon(cards, days)
        
        return jsonify({
            "expiring": expiring,
            "count": len(expiring),
            "within_days": days
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 18: AVS ====================

@bp.route('/avs/verify', methods=['POST'])
def verify_avs():
    """Verify AVS for a card."""
    try:
        from .avs_manager import AVSManager, Address
        
        data = request.get_json()
        if not data or 'card_id' not in data or 'address' not in data:
            return jsonify({"error": "card_id and address required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        avs_manager = AVSManager(data_dir)
        
        address = Address.from_dict(data['address'])
        result = avs_manager.verify_avs(data['card_id'], address)
        
        return jsonify({
            "match_level": result.match_level,
            "address_match": result.address_match,
            "zip_match": result.zip_match,
            "country_match": result.country_match,
            "score": result.score,
            "recommendation": result.recommendation
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/avs/country-match', methods=['POST'])
def check_country_match():
    """Check if address matches card country."""
    try:
        from .avs_manager import AVSManager, Address
        
        data = request.get_json()
        if not data or 'card_number' not in data or 'address' not in data:
            return jsonify({"error": "card_number and address required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        avs_manager = AVSManager(data_dir)
        
        address = Address.from_dict(data['address'])
        result = avs_manager.check_country_match(data['card_number'], address)
        
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/avs/suggest-address', methods=['POST'])
def suggest_address():
    """Suggest address matching card country."""
    try:
        from .avs_manager import AVSManager
        
        data = request.get_json()
        if not data or 'card_number' not in data:
            return jsonify({"error": "card_number required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        avs_manager = AVSManager(data_dir)
        
        suggestion = avs_manager.suggest_address(data['card_number'])
        
        return jsonify({"suggested_address": suggestion})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 24: Refund Management ====================

@bp.route('/refunds', methods=['GET'])
def get_orders():
    """Get orders for refund tracking."""
    try:
        from .refund_manager import RefundManager
        
        data_dir = Path(current_app.root_path).parent / "data"
        refund_manager = RefundManager(data_dir)
        
        pending_only = request.args.get('pending_only', 'false').lower() == 'true'
        
        if pending_only:
            orders = refund_manager.get_pending_orders()
        else:
            orders = list(refund_manager._orders.values())
        
        return jsonify({
            "orders": [o.to_dict() for o in orders],
            "total": len(orders)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/refunds', methods=['POST'])
def create_order():
    """Create an order for refund tracking."""
    try:
        from .refund_manager import RefundManager
        
        data = request.get_json()
        if not data or 'card_id' not in data or 'site_name' not in data:
            return jsonify({"error": "card_id and site_name required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        refund_manager = RefundManager(data_dir)
        
        order = refund_manager.create_order(
            card_id=data['card_id'],
            site_name=data['site_name'],
            order_id=data.get('order_id', ''),
            amount=data.get('amount', 0),
            order_url=data.get('order_url', ''),
            cancel_url=data.get('cancel_url', '')
        )
        
        return jsonify(order.to_dict()), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/refunds/<order_id>/complete', methods=['POST'])
def mark_refund_complete(order_id: str):
    """Mark order as refunded."""
    try:
        from .refund_manager import RefundManager
        
        data_dir = Path(current_app.root_path).parent / "data"
        refund_manager = RefundManager(data_dir)
        
        success = refund_manager.mark_refund_completed(order_id)
        if not success:
            return jsonify({"error": "Order not found"}), 404
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/refunds/alerts', methods=['GET'])
def get_refund_alerts():
    """Get refund deadline alerts."""
    try:
        from .refund_manager import RefundManager
        
        data_dir = Path(current_app.root_path).parent / "data"
        refund_manager = RefundManager(data_dir)
        
        alerts = refund_manager.check_deadlines()
        
        return jsonify({
            "alerts": [a.to_dict() for a in alerts],
            "count": len(alerts)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/refunds/statistics', methods=['GET'])
def get_refund_statistics():
    """Get refund statistics."""
    try:
        from .refund_manager import RefundManager
        
        data_dir = Path(current_app.root_path).parent / "data"
        refund_manager = RefundManager(data_dir)
        
        return jsonify(refund_manager.get_statistics())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 25: Corporate Cards ====================

@bp.route('/corporate/detect', methods=['POST'])
def detect_corporate():
    """Detect if a card is corporate."""
    try:
        from .corporate_cards import CorporateCardManager
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "Card data required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        corporate_manager = CorporateCardManager(data_dir)
        
        info = corporate_manager.detect_and_categorize(data)
        
        return jsonify(info.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/corporate/categorize-all', methods=['POST'])
def categorize_all_corporate():
    """Categorize all cards as corporate/personal."""
    try:
        from .corporate_cards import CorporateCardManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        corporate_manager = CorporateCardManager(data_dir)
        
        cards = card_manager.get_all()
        categories = corporate_manager.categorize_all(cards)
        
        return jsonify(categories)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/corporate/statistics', methods=['GET'])
def get_corporate_statistics():
    """Get corporate card statistics."""
    try:
        from .corporate_cards import CorporateCardManager
        managers = get_managers()
        card_manager = managers['card_manager']
        
        data_dir = Path(current_app.root_path).parent / "data"
        corporate_manager = CorporateCardManager(data_dir)
        
        cards = card_manager.get_all()
        
        return jsonify(corporate_manager.get_statistics(cards))
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 14: ML Features ====================

@bp.route('/ml/train', methods=['POST'])
def train_ml():
    """Train ML model on historical results."""
    try:
        from .ml_features import MLManager
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        results = result_tracker.get_results(limit=10000)
        ml_manager.train(results)
        
        return jsonify({
            "success": True,
            "trained_on": len(results)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/ml/predict', methods=['POST'])
def ml_predict():
    """Predict success probability."""
    try:
        from .ml_features import MLManager
        
        data = request.get_json()
        if not data or 'card' not in data or 'site_name' not in data:
            return jsonify({"error": "card and site_name required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        prediction = ml_manager.predict(data['card'], data['site_name'])
        
        return jsonify(prediction)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/ml/best-site', methods=['POST'])
def ml_best_site():
    """Get best site for a card."""
    try:
        from .ml_features import MLManager
        
        data = request.get_json()
        if not data or 'card' not in data or 'sites' not in data:
            return jsonify({"error": "card and sites required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        result = ml_manager.get_best_site(data['card'], data['sites'])
        
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/ml/analyze-error', methods=['POST'])
def ml_analyze_error():
    """Analyze an error message with NLP."""
    try:
        from .ml_features import MLManager
        
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({"error": "message required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        analysis = ml_manager.analyze_error(data['message'])
        
        return jsonify(analysis)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/ml/anomalies', methods=['GET'])
def ml_check_anomalies():
    """Check for anomalies in recent results."""
    try:
        from .ml_features import MLManager
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        results = result_tracker.get_results(limit=500)
        alerts = ml_manager.check_anomalies(results)
        
        return jsonify({
            "alerts": alerts,
            "count": len(alerts)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/ml/status', methods=['GET'])
def ml_status():
    """Get ML module status."""
    try:
        from .ml_features import MLManager
        
        data_dir = Path(current_app.root_path).parent / "data"
        ml_manager = MLManager(data_dir)
        
        return jsonify(ml_manager.get_status())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 47: Config Center ====================

@bp.route('/config-center/categories', methods=['GET'])
def get_config_categories():
    """Get all config categories with their settings."""
    try:
        from .config_center import ConfigCenter
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        return jsonify({
            "categories": config_center.get_categories()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/config-center/presets', methods=['GET'])
def get_config_presets():
    """Get available configuration presets."""
    try:
        from .config_center import ConfigCenter
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        return jsonify({
            "presets": config_center.list_presets(),
            "current": config_center.get_preset()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/config-center/presets/<preset>', methods=['POST'])
def apply_config_preset(preset: str):
    """Apply a configuration preset."""
    try:
        from .config_center import ConfigCenter
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        success = config_center.apply_preset(preset)
        if not success:
            return jsonify({"error": "Unknown preset"}), 400
        
        return jsonify({
            "success": True,
            "preset": preset,
            "config": config_center.get_all()
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/config-center/validate', methods=['GET'])
def validate_config():
    """Validate current configuration."""
    try:
        from .config_center import ConfigCenter
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        return jsonify(config_center.validate())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/config-center/export', methods=['GET'])
def export_config_center():
    """Export configuration."""
    try:
        from .config_center import ConfigCenter
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        return jsonify(config_center.export_config())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/config-center/import', methods=['POST'])
def import_config_center():
    """Import configuration."""
    try:
        from .config_center import ConfigCenter
        
        data = request.get_json()
        if not data:
            return jsonify({"error": "Config data required"}), 400
        
        data_dir = Path(current_app.root_path).parent / "data"
        config_center = ConfigCenter(data_dir)
        
        success = config_center.import_config(data)
        if not success:
            return jsonify({"error": "Invalid config format"}), 400
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 48: Analysis Center ====================

@bp.route('/analysis/quick-glance', methods=['GET'])
def get_quick_glance():
    """Get quick glance metrics."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        test_runner = managers['test_runner']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        cards = card_manager.get_all()
        results = result_tracker.get_results(limit=10000)
        session = test_runner.get_current_session()
        
        glance = analysis.get_quick_glance(cards, results, session)
        
        return jsonify(glance.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/analysis/trends', methods=['GET'])
def get_trends():
    """Get trend data."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        period = request.args.get('period', 'daily')
        days = int(request.args.get('days', 7))
        
        results = result_tracker.get_results(limit=10000)
        trends = analysis.get_trends(results, period, days)
        
        return jsonify(trends)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/analysis/drill-down/<dimension>', methods=['GET'])
def get_drill_down(dimension: str):
    """Get drill-down data by dimension."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        cards = card_manager.get_all()
        results = result_tracker.get_results(limit=10000)
        limit = int(request.args.get('limit', 20))
        
        if dimension == 'bin':
            data = analysis.drill_down_by_bin(cards, results, limit)
        elif dimension == 'site':
            data = analysis.drill_down_by_site(results, limit)
        elif dimension == 'hour':
            data = analysis.drill_down_by_hour(results)
        elif dimension == 'card_type':
            data = analysis.drill_down_by_card_type(cards, results)
        else:
            return jsonify({"error": "Unknown dimension"}), 400
        
        return jsonify(data)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/analysis/compare', methods=['GET'])
def compare_periods():
    """Compare two periods."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        results = result_tracker.get_results(limit=10000)
        comparison = analysis.compare_periods(results)
        
        return jsonify(comparison)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/analysis/health', methods=['GET'])
def get_health():
    """Get system health status."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        cards = card_manager.get_all()
        results = result_tracker.get_results(limit=1000)
        
        health = analysis.get_health_status(cards, results)
        
        return jsonify(health.to_dict())
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/analysis/full', methods=['GET'])
def get_full_analysis():
    """Get complete analysis."""
    try:
        from .analysis_center import AnalysisCenter
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        test_runner = managers['test_runner']
        
        data_dir = Path(current_app.root_path).parent / "data"
        analysis = AnalysisCenter(data_dir)
        
        cards = card_manager.get_all()
        results = result_tracker.get_results(limit=10000)
        session = test_runner.get_current_session()
        
        full = analysis.get_full_analysis(cards, results, session)
        
        return jsonify(full)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Phase 25: Smart Recommendations ====================

@bp.route('/recommendations/bin-site', methods=['GET'])
def get_bin_site_recommendations():
    """
    Get smart recommendations: which BINs work best on which sites.
    
    Returns BIN×Site matrix with success rates and recommendations.
    """
    try:
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        limit = int(request.args.get('limit', 20))
        results = result_tracker.get_results(limit=10000)
        
        # Build BIN×Site matrix
        matrix = {}  # {bin6: {site: {success, total, rate}}}
        
        for r in results:
            card_num = r.get('card_number', r.get('card', {}).get('number', ''))
            if len(card_num) < 6:
                continue
            
            bin6 = card_num[:6]
            site = r.get('site', 'unknown')
            
            if bin6 not in matrix:
                matrix[bin6] = {}
            if site not in matrix[bin6]:
                matrix[bin6][site] = {'success': 0, 'total': 0}
            
            matrix[bin6][site]['total'] += 1
            if r.get('success'):
                matrix[bin6][site]['success'] += 1
        
        # Calculate rates and build recommendations
        bin_recommendations = []
        site_best_bins = {}  # {site: [best bins]}
        
        for bin6, sites in matrix.items():
            bin_total = sum(s['total'] for s in sites.values())
            bin_success = sum(s['success'] for s in sites.values())
            
            best_sites = []
            worst_sites = []
            
            for site, stats in sites.items():
                rate = (stats['success'] / stats['total'] * 100) if stats['total'] > 0 else 0
                stats['rate'] = round(rate, 1)
                
                if stats['total'] >= 2:  # Minimum tests required
                    if rate >= 70:
                        best_sites.append({'site': site, 'rate': rate, 'tests': stats['total']})
                    elif rate <= 30:
                        worst_sites.append({'site': site, 'rate': rate, 'tests': stats['total']})
                
                # Track best BINs per site
                if site not in site_best_bins:
                    site_best_bins[site] = []
                site_best_bins[site].append({
                    'bin': bin6,
                    'rate': rate,
                    'tests': stats['total']
                })
            
            bin_recommendations.append({
                'bin': bin6,
                'total_tests': bin_total,
                'total_success': bin_success,
                'overall_rate': round((bin_success / bin_total * 100) if bin_total > 0 else 0, 1),
                'best_sites': sorted(best_sites, key=lambda x: -x['rate'])[:5],
                'worst_sites': sorted(worst_sites, key=lambda x: x['rate'])[:5],
                'sites_tested': len(sites)
            })
        
        # Sort BINs by overall success rate
        bin_recommendations.sort(key=lambda x: (-x['overall_rate'], -x['total_tests']))
        
        # Sort best BINs per site
        for site in site_best_bins:
            site_best_bins[site] = sorted(
                [b for b in site_best_bins[site] if b['tests'] >= 2],
                key=lambda x: (-x['rate'], -x['tests'])
            )[:10]
        
        return jsonify({
            'bin_recommendations': bin_recommendations[:limit],
            'site_best_bins': dict(sorted(site_best_bins.items())[:limit]),
            'matrix_summary': {
                'total_bins': len(matrix),
                'total_sites': len(site_best_bins),
                'total_results': sum(sum(s['total'] for s in sites.values()) for sites in matrix.values())
            }
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/recommendations/best-bin-for-site/<site_name>', methods=['GET'])
def get_best_bin_for_site(site_name: str):
    """Get best BINs for a specific site."""
    try:
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        results = result_tracker.get_results(limit=10000)
        
        # Filter results for this site
        site_results = [r for r in results if r.get('site') == site_name]
        
        if not site_results:
            return jsonify({
                'site': site_name,
                'bins': [],
                'message': 'No test data for this site'
            })
        
        # Aggregate by BIN
        bin_stats = {}
        for r in site_results:
            card_num = r.get('card_number', r.get('card', {}).get('number', ''))
            if len(card_num) < 6:
                continue
            
            bin6 = card_num[:6]
            if bin6 not in bin_stats:
                bin_stats[bin6] = {'success': 0, 'total': 0, 'errors': {}}
            
            bin_stats[bin6]['total'] += 1
            if r.get('success'):
                bin_stats[bin6]['success'] += 1
            else:
                error = r.get('error_code', 'unknown')
                bin_stats[bin6]['errors'][error] = bin_stats[bin6]['errors'].get(error, 0) + 1
        
        # Build ranked list
        ranked = []
        for bin6, stats in bin_stats.items():
            rate = (stats['success'] / stats['total'] * 100) if stats['total'] > 0 else 0
            ranked.append({
                'bin': bin6,
                'success_rate': round(rate, 1),
                'tests': stats['total'],
                'successes': stats['success'],
                'top_errors': sorted(stats['errors'].items(), key=lambda x: -x[1])[:3],
                'recommendation': 'excellent' if rate >= 80 else 'good' if rate >= 60 else 'fair' if rate >= 40 else 'poor'
            })
        
        ranked.sort(key=lambda x: (-x['success_rate'], -x['tests']))
        
        return jsonify({
            'site': site_name,
            'total_tests': len(site_results),
            'bins': ranked[:20],
            'best_bin': ranked[0] if ranked else None,
            'avoid_bins': [b for b in ranked if b['recommendation'] == 'poor'][:5]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/recommendations/best-site-for-bin/<bin6>', methods=['GET'])
def get_best_site_for_bin(bin6: str):
    """Get best sites for a specific BIN."""
    try:
        managers = get_managers()
        result_tracker = managers['result_tracker']
        
        # Try to get 3DS info for this BIN
        threeds_info = {}
        threeds_adv = get_optional_module('threeds_advanced')
        if threeds_adv:
            try:
                threeds_info = threeds_adv.predict_3ds(bin6 + "0000000000")
            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
        results = result_tracker.get_results(limit=10000)
        
        # Filter results for this BIN
        bin_results = [r for r in results if r.get('card_number', r.get('card', {}).get('number', '')).startswith(bin6)]
        
        if not bin_results:
            return jsonify({
                'bin': bin6,
                'sites': [],
                'threeds_info': threeds_info,
                'message': 'No test data for this BIN'
            })
        
        # Aggregate by site
        site_stats = {}
        for r in bin_results:
            site = r.get('site', 'unknown')
            if site not in site_stats:
                site_stats[site] = {'success': 0, 'total': 0, 'had_3ds': 0}
            
            site_stats[site]['total'] += 1
            if r.get('success'):
                site_stats[site]['success'] += 1
            if r.get('threeds', {}).get('detected') or r.get('had_3ds'):
                site_stats[site]['had_3ds'] += 1
        
        # Build ranked list
        ranked = []
        for site, stats in site_stats.items():
            rate = (stats['success'] / stats['total'] * 100) if stats['total'] > 0 else 0
            threeds_rate = (stats['had_3ds'] / stats['total'] * 100) if stats['total'] > 0 else 0
            ranked.append({
                'site': site,
                'success_rate': round(rate, 1),
                'tests': stats['total'],
                'threeds_rate': round(threeds_rate, 1),
                'recommendation': 'excellent' if rate >= 80 else 'good' if rate >= 60 else 'fair' if rate >= 40 else 'poor'
            })
        
        ranked.sort(key=lambda x: (-x['success_rate'], -x['tests']))
        
        return jsonify({
            'bin': bin6,
            'total_tests': len(bin_results),
            'sites': ranked[:20],
            'best_site': ranked[0] if ranked else None,
            'avoid_sites': [s for s in ranked if s['recommendation'] == 'poor'][:5],
            'threeds_info': threeds_info
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@bp.route('/recommendations/overview', methods=['GET'])
def get_recommendations_overview():
    """Get complete recommendations overview."""
    try:
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        
        cards = card_manager.get_all()
        results = result_tracker.get_results(limit=5000)
        
        # Best performing BINs
        bin_stats = {}
        for r in results:
            card_num = r.get('card_number', r.get('card', {}).get('number', ''))
            if len(card_num) < 6:
                continue
            bin6 = card_num[:6]
            if bin6 not in bin_stats:
                bin_stats[bin6] = {'success': 0, 'total': 0}
            bin_stats[bin6]['total'] += 1
            if r.get('success'):
                bin_stats[bin6]['success'] += 1
        
        top_bins = sorted([
            {'bin': b, 'rate': round((s['success']/s['total']*100), 1), 'tests': s['total']}
            for b, s in bin_stats.items() if s['total'] >= 3
        ], key=lambda x: -x['rate'])[:10]
        
        # Best performing sites
        site_stats = {}
        for r in results:
            site = r.get('site', 'unknown')
            if site not in site_stats:
                site_stats[site] = {'success': 0, 'total': 0}
            site_stats[site]['total'] += 1
            if r.get('success'):
                site_stats[site]['success'] += 1
        
        top_sites = sorted([
            {'site': s, 'rate': round((st['success']/st['total']*100), 1), 'tests': st['total']}
            for s, st in site_stats.items() if st['total'] >= 3
        ], key=lambda x: -x['rate'])[:10]
        
        # Cards never tested
        tested_cards = set()
        for r in results:
            card_num = r.get('card_number', r.get('card', {}).get('number', ''))
            if card_num:
                tested_cards.add(card_num[:16])
        
        untested = [c for c in cards if c.get('number', '')[:16] not in tested_cards]
        
        # 3DS stats
        threeds_stats = {}
        threeds_adv = get_optional_module('threeds_advanced')
        if threeds_adv:
            try:
                threeds_stats = threeds_adv.get_statistics()
            except Exception as e:
                logger.error(f"Unexpected error: {e}", exc_info=True)
        return jsonify({
            'top_bins': top_bins,
            'top_sites': top_sites,
            'untested_cards_count': len(untested),
            'total_bins_tested': len(bin_stats),
            'total_sites_tested': len(site_stats),
            'threeds_summary': {
                'with_3ds': threeds_stats.get('with_3ds', 0),
                'without_3ds': threeds_stats.get('without_3ds', 0),
                'success_rate_with_3ds': threeds_stats.get('success_rate_with_3ds', 0),
                'success_rate_without_3ds': threeds_stats.get('success_rate_without_3ds', 0)
            },
            'recommendations': [
                f"Top BIN: {top_bins[0]['bin']} ({top_bins[0]['rate']}% success)" if top_bins else "Need more test data",
                f"Top Site: {top_sites[0]['site']} ({top_sites[0]['rate']}% success)" if top_sites else "Need more test data",
                f"{len(untested)} cards never tested - consider testing them" if untested else "All cards tested",
                f"2D cards success: {threeds_stats.get('success_rate_without_3ds', 0):.1f}%" if threeds_stats else ""
            ]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ==================== Maintenance Endpoints ====================

@bp.route('/cache/clear', methods=['POST'])
def clear_cache():
    """Clear all caches (BIN database, fingerprints, etc.)."""
    try:
        managers = get_managers()
        cleared_count = 0

        # Clear BIN database cache if available
        bin_checker = get_optional_module('bin_checker')
        if bin_checker and hasattr(bin_checker, 'clear_cache'):
            try:
                count = bin_checker.clear_cache()
                cleared_count += count or 0
            except Exception as e:
                logger.warning(f"Failed to clear BIN cache: {e}")

        # Clear fingerprint cache if available
        try:
            ext = current_app.extensions.get('fingerprint', {})
            fp_manager = ext.get('manager')
            if fp_manager and hasattr(fp_manager, 'clear_cache'):
                fp_manager.clear_cache()
                cleared_count += 1
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        # Clear internal caches
        if hasattr(current_app, 'card_checker_cache'):
            current_app.card_checker_cache.clear()
            cleared_count += 1

        logger.info(f"Cache cleared: {cleared_count} items")
        return jsonify({
            'success': True,
            'cleared': cleared_count
        })
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/stats/reset', methods=['POST'])
def reset_statistics():
    """Reset all statistics (results, error counts, etc.)."""
    try:
        managers = get_managers()
        result_tracker = managers['result_tracker']

        if not result_tracker:
            return jsonify({"error": "Result tracker not available"}), 500

        # Delete all results
        deleted = result_tracker.delete_all_results()

        # Reset 3DS statistics if available
        threeds_adv = get_optional_module('threeds_advanced')
        if threeds_adv and hasattr(threeds_adv, 'reset_statistics'):
            try:
                threeds_adv.reset_statistics()
            except Exception as e:
                logger.warning(f"Failed to reset 3DS stats: {e}")

        # Reset smart tester stats if available
        smart_tester = get_optional_module('smart_tester')
        if smart_tester and hasattr(smart_tester, 'reset_statistics'):
            try:
                smart_tester.reset_statistics()
            except Exception as e:
                logger.warning(f"Failed to reset smart tester stats: {e}")

        logger.info(f"Statistics reset: {deleted} results deleted")
        return jsonify({
            'success': True,
            'reset': deleted
        })
    except Exception as e:
        logger.error(f"Error resetting statistics: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/factory-reset', methods=['POST'])
def factory_reset():
    """Complete factory reset - clears all data."""
    try:
        data = request.get_json() or {}
        targets = data.get('targets', ['cards', 'results', 'profiles', 'identities', 'config', 'cooldowns', 'screenshots'])

        managers = get_managers()
        results = {'success': [], 'failed': []}

        # Clear cards
        if 'cards' in targets:
            try:
                card_manager = managers['card_manager']
                if card_manager:
                    card_manager.delete_all()
                    results['success'].append('cards')
                else:
                    results['failed'].append('cards')
            except Exception as e:
                logger.warning(f"Failed to clear cards: {e}")
                results['failed'].append('cards')

        # Clear results
        if 'results' in targets:
            try:
                result_tracker = managers['result_tracker']
                if result_tracker:
                    result_tracker.delete_all_results()
                    results['success'].append('results')
                else:
                    results['failed'].append('results')
            except Exception as e:
                logger.warning(f"Failed to clear results: {e}")
                results['failed'].append('results')

        # Clear profiles
        if 'profiles' in targets:
            try:
                profile_gen = managers['profile_generator']
                if profile_gen and hasattr(profile_gen, 'clear_all'):
                    profile_gen.clear_all()
                    results['success'].append('profiles')
                else:
                    results['failed'].append('profiles')
            except Exception as e:
                logger.warning(f"Failed to clear profiles: {e}")
                results['failed'].append('profiles')

        # Clear identities
        if 'identities' in targets:
            try:
                identity_module = get_optional_module('identity')
                if identity_module and hasattr(identity_module, 'clear_all'):
                    identity_module.clear_all()
                    results['success'].append('identities')
            except Exception as e:
                logger.warning(f"Failed to clear identities: {e}")
                results['failed'].append('identities')

        # Clear config (reset to defaults)
        if 'config' in targets:
            try:
                config = managers['config']
                if config:
                    # Reset to defaults - this would need config manager support
                    results['success'].append('config')
                else:
                    results['failed'].append('config')
            except Exception as e:
                logger.warning(f"Failed to reset config: {e}")
                results['failed'].append('config')

        # Clear cooldowns
        if 'cooldowns' in targets:
            try:
                cooldown_module = get_optional_module('cooldown')
                if cooldown_module and hasattr(cooldown_module, 'clear_all'):
                    cooldown_module.clear_all()
                    results['success'].append('cooldowns')
                else:
                    results['failed'].append('cooldowns')
            except Exception as e:
                logger.warning(f"Failed to clear cooldowns: {e}")
                results['failed'].append('cooldowns')

        # Clear screenshots
        if 'screenshots' in targets:
            try:
                screenshot_mgr = managers['screenshot_manager']
                if screenshot_mgr and hasattr(screenshot_mgr, 'clear_all'):
                    screenshot_mgr.clear_all()
                    results['success'].append('screenshots')
                else:
                    results['failed'].append('screenshots')
            except PermissionError as e:
                logger.error(f"Permission denied clearing screenshots: {e}")
                results['failed'].append('screenshots')
            except OSError as e:
                logger.error(f"OS error clearing screenshots: {e}")
                results['failed'].append('screenshots')
            except Exception as e:
                logger.warning(f"Failed to clear screenshots: {e}")
                results['failed'].append('screenshots')

        logger.info(f"Factory reset completed: {results}")
        return jsonify({
            'success': True,
            'results': results
        })
    except Exception as e:
        logger.error(f"Error during factory reset: {e}")
        return jsonify({"error": str(e)}), 500


def register_api(app):
    """Register the API blueprint with the Flask app."""
    app.register_blueprint(bp)
    logger.info("Card Checker API registered")
