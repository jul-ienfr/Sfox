"""
API Improvements - Extended API endpoints pour les 15 améliorations

Ces endpoints doivent être intégrés dans api.py principal.

Module: api_improvements.py
"""

from flask import Blueprint, jsonify, request
import logging
from typing import Dict, Any

from .dashboard_improvements import dashboard_orchestrator

logger = logging.getLogger("addon-card-checker.api_improvements")

# Blueprint pour les améliorations
improvements_bp = Blueprint('improvements', __name__, url_prefix='/api/improvements')


# ===== PROXY ROTATION MANAGER =====

@improvements_bp.route('/proxy/stats', methods=['GET'])
def get_proxy_stats():
    """Récupère les statistiques des proxies."""
    try:
        stats = dashboard_orchestrator.get_proxy_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting proxy stats: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/proxy/rotate', methods=['POST'])
def rotate_proxy():
    """Force une rotation de proxy."""
    try:
        result = dashboard_orchestrator.rotate_proxy()
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error rotating proxy: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/proxy/blacklist', methods=['POST'])
def blacklist_proxy():
    """Ajoute un proxy à la blacklist."""
    try:
        data = request.get_json()
        proxy_url = data.get('proxy_url')

        if not proxy_url:
            return jsonify({"error": "proxy_url required"}), 400

        proxy_manager = dashboard_orchestrator.get_module('proxy')
        if not proxy_manager:
            return jsonify({"error": "Proxy manager not initialized"}), 503

        proxy_manager.blacklist_proxy(proxy_url, data.get('reason', 'Manual blacklist'))

        return jsonify({"success": True, "proxy": proxy_url}), 200
    except Exception as e:
        logger.error(f"Error blacklisting proxy: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/proxy/blacklist/<proxy_id>', methods=['DELETE'])
def unblacklist_proxy(proxy_id: str):
    """Retire un proxy de la blacklist."""
    try:
        proxy_manager = dashboard_orchestrator.get_module('proxy')
        if not proxy_manager:
            return jsonify({"error": "Proxy manager not initialized"}), 503

        if proxy_id in proxy_manager.blacklist:
            del proxy_manager.blacklist[proxy_id]
            return jsonify({"success": True}), 200
        else:
            return jsonify({"error": "Proxy not in blacklist"}), 404
    except Exception as e:
        logger.error(f"Error unblacklisting proxy: {e}")
        return jsonify({"error": str(e)}), 500


# ===== ML PREDICTOR =====

@improvements_bp.route('/ml/stats', methods=['GET'])
def get_ml_stats():
    """Récupère les statistiques du ML predictor."""
    try:
        stats = dashboard_orchestrator.get_ml_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting ML stats: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/ml/predict', methods=['POST'])
async def predict_card_success():
    """Prédit le succès d'une carte."""
    try:
        card_data = request.get_json()
        if not card_data:
            return jsonify({"error": "Card data required"}), 400

        result = await dashboard_orchestrator.predict_card_success(card_data)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error predicting card success: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/ml/train', methods=['POST'])
def train_ml_model():
    """Entraîne le modèle ML."""
    try:
        ml_predictor = dashboard_orchestrator.get_module('ml')
        if not ml_predictor:
            return jsonify({"error": "ML Predictor not initialized"}), 503

        # Train model with existing data
        success = ml_predictor.train()

        return jsonify({
            "success": success,
            "training_samples": ml_predictor.training_data_size
        }), 200
    except Exception as e:
        logger.error(f"Error training ML model: {e}")
        return jsonify({"error": str(e)}), 500


# ===== DATABASE BACKEND =====

@improvements_bp.route('/database/stats', methods=['GET'])
def get_database_stats():
    """Récupère les statistiques de la database."""
    try:
        stats = dashboard_orchestrator.get_database_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting database stats: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/database/migrate', methods=['POST'])
def migrate_database():
    """Lance une migration de données."""
    try:
        data = request.get_json()
        source = data.get('source', 'json')

        database = dashboard_orchestrator.get_module('database')
        if not database:
            return jsonify({"error": "Database not initialized"}), 503

        # Delegate to database migration
        result = database.migrate_from(source)
        return jsonify({
            "success": True,
            "message": f"Migration from {source} completed",
            "result": result if isinstance(result, dict) else {"migrated": True}
        }), 200
    except Exception as e:
        logger.error(f"Error migrating database: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/database/health', methods=['GET'])
def get_database_health():
    """Vérifie la santé de la database."""
    try:
        database = dashboard_orchestrator.get_module('database')
        if not database:
            return jsonify({"error": "Database not initialized"}), 503

        # Check database connection
        healthy = database.test_connection()

        return jsonify({
            "healthy": healthy,
            "connection_pool": database.get_pool_status()
        }), 200
    except Exception as e:
        logger.error(f"Error checking database health: {e}")
        return jsonify({"error": str(e)}), 500


# ===== TEST ORCHESTRATOR =====

@improvements_bp.route('/orchestrator/queue', methods=['GET'])
def get_orchestrator_queue():
    """Récupère la queue de l'orchestrateur."""
    try:
        stats = dashboard_orchestrator.get_orchestrator_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting orchestrator queue: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/orchestrator/schedule', methods=['POST'])
def schedule_test():
    """Planifie un test."""
    try:
        data = request.get_json()
        orchestrator = dashboard_orchestrator.get_module('orchestrator')

        if not orchestrator:
            return jsonify({"error": "Orchestrator not initialized"}), 503

        # Schedule test with orchestrator
        test_id = orchestrator.schedule(data)
        return jsonify({"success": True, "test_id": test_id, "message": "Test scheduled"}), 200
    except Exception as e:
        logger.error(f"Error scheduling test: {e}")
        return jsonify({"error": str(e)}), 500


# ===== MULTI-SITE PARALLEL =====

@improvements_bp.route('/multisite/status', methods=['GET'])
def get_multisite_status():
    """Récupère le statut du multi-site parallel."""
    try:
        stats = dashboard_orchestrator.get_multisite_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting multisite status: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/multisite/strategy', methods=['POST'])
def set_multisite_strategy():
    """Change la stratégie multi-site."""
    try:
        data = request.get_json()
        strategy = data.get('strategy')

        if not strategy:
            return jsonify({"error": "strategy required"}), 400

        multisite = dashboard_orchestrator.get_module('multisite')
        if not multisite:
            return jsonify({"error": "Multi-Site not initialized"}), 503

        multisite.set_strategy(strategy)
        return jsonify({"success": True, "strategy": strategy}), 200
    except Exception as e:
        logger.error(f"Error setting multisite strategy: {e}")
        return jsonify({"error": str(e)}), 500


# ===== COST OPTIMIZER =====

@improvements_bp.route('/cost/stats', methods=['GET'])
def get_cost_stats():
    """Récupère les statistiques de coût."""
    try:
        stats = dashboard_orchestrator.get_cost_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting cost stats: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/cost/budget', methods=['GET'])
def get_budget():
    """Récupère les budgets configurés."""
    try:
        cost_optimizer = dashboard_orchestrator.get_module('cost')
        if not cost_optimizer:
            return jsonify({"error": "Cost Optimizer not initialized"}), 503

        return jsonify({
            "daily": cost_optimizer.daily_budget_limit,
            "weekly": cost_optimizer.weekly_budget_limit,
            "monthly": cost_optimizer.monthly_budget_limit
        }), 200
    except Exception as e:
        logger.error(f"Error getting budget: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/cost/budget', methods=['POST'])
def set_budget():
    """Configure les budgets."""
    try:
        data = request.get_json()
        cost_optimizer = dashboard_orchestrator.get_module('cost')

        if not cost_optimizer:
            return jsonify({"error": "Cost Optimizer not initialized"}), 503

        if 'daily' in data:
            cost_optimizer.set_daily_budget(data['daily'])
        if 'weekly' in data:
            cost_optimizer.set_weekly_budget(data['weekly'])
        if 'monthly' in data:
            cost_optimizer.set_monthly_budget(data['monthly'])

        return jsonify({"success": True}), 200
    except Exception as e:
        logger.error(f"Error setting budget: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/cost/recommendations', methods=['GET'])
def get_cost_recommendations():
    """Récupère les recommandations de coût."""
    try:
        cost_optimizer = dashboard_orchestrator.get_module('cost')
        if not cost_optimizer:
            return jsonify({"error": "Cost Optimizer not initialized"}), 503

        recommendations = cost_optimizer.get_recommendations()
        return jsonify({"recommendations": recommendations}), 200
    except Exception as e:
        logger.error(f"Error getting cost recommendations: {e}")
        return jsonify({"error": str(e)}), 500


# ===== BIN INTELLIGENCE =====

@improvements_bp.route('/bin/search', methods=['GET'])
def search_bin():
    """Recherche un BIN."""
    try:
        bin_number = request.args.get('bin')
        if not bin_number:
            return jsonify({"error": "bin parameter required"}), 400

        result = dashboard_orchestrator.search_bin(bin_number)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error searching BIN: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/bin/stats', methods=['GET'])
def get_bin_stats():
    """Récupère les statistiques BIN."""
    try:
        stats = dashboard_orchestrator.get_bin_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting BIN stats: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/bin/enrich', methods=['POST'])
def enrich_bin():
    """Enrichit un BIN avec des métadonnées."""
    try:
        data = request.get_json()
        bin_number = data.get('bin')

        if not bin_number:
            return jsonify({"error": "bin required"}), 400

        bin_intel = dashboard_orchestrator.get_module('bin')
        if not bin_intel:
            return jsonify({"error": "BIN Intelligence not initialized"}), 503

        result = bin_intel.enrich(bin_number)
        return jsonify({"success": True, "enriched": result if isinstance(result, dict) else {}}), 200
    except Exception as e:
        logger.error(f"Error enriching BIN: {e}")
        return jsonify({"error": str(e)}), 500


# ===== AUTO-HEALING =====

@improvements_bp.route('/healing/health', methods=['GET'])
def get_system_health():
    """Récupère la santé du système."""
    try:
        stats = dashboard_orchestrator.get_healing_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting system health: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/healing/history', methods=['GET'])
def get_healing_history():
    """Récupère l'historique des actions de healing."""
    try:
        auto_healing = dashboard_orchestrator.get_module('healing')
        if not auto_healing:
            return jsonify({"error": "Auto-Healing not initialized"}), 503

        history = auto_healing.get_action_history(limit=50)
        return jsonify({"history": history}), 200
    except Exception as e:
        logger.error(f"Error getting healing history: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/healing/issues', methods=['GET'])
def get_current_issues():
    """Récupère les issues actuels."""
    try:
        auto_healing = dashboard_orchestrator.get_module('healing')
        if not auto_healing:
            return jsonify({"error": "Auto-Healing not initialized"}), 503

        issues = auto_healing.get_current_issues()
        return jsonify({"issues": issues}), 200
    except Exception as e:
        logger.error(f"Error getting current issues: {e}")
        return jsonify({"error": str(e)}), 500


# ===== ADVANCED ANALYTICS =====

@improvements_bp.route('/analytics/heatmap', methods=['GET'])
async def get_analytics_heatmap():
    """Récupère une heatmap analytics."""
    try:
        dimension = request.args.get('dimension', 'time_site')
        result = await dashboard_orchestrator.get_analytics_heatmap(dimension)
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error getting analytics heatmap: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/analytics/trends', methods=['GET'])
async def get_analytics_trends():
    """Récupère les tendances analytics."""
    try:
        result = await dashboard_orchestrator.get_analytics_trends()
        return jsonify(result), 200
    except Exception as e:
        logger.error(f"Error getting analytics trends: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/analytics/anomalies', methods=['GET'])
def get_analytics_anomalies():
    """Récupère les anomalies détectées."""
    try:
        analytics = dashboard_orchestrator.get_module('analytics')
        if not analytics:
            return jsonify({"error": "Analytics not initialized"}), 503

        anomalies = analytics.get_anomalies() if hasattr(analytics, 'get_anomalies') else []
        return jsonify({"anomalies": anomalies}), 200
    except Exception as e:
        logger.error(f"Error getting analytics anomalies: {e}")
        return jsonify({"error": str(e)}), 500


# ===== SESSION POOL MANAGER =====

@improvements_bp.route('/sessions/pool', methods=['GET'])
def get_session_pool():
    """Récupère l'état du pool de sessions."""
    try:
        stats = dashboard_orchestrator.get_session_pool_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting session pool: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/sessions/warmup', methods=['POST'])
def warmup_sessions():
    """Lance le warmup de sessions."""
    try:
        data = request.get_json()
        count = data.get('count', 5)

        session_pool = dashboard_orchestrator.get_module('session_pool')
        if not session_pool:
            return jsonify({"error": "Session Pool not initialized"}), 503

        session_pool.warmup(count)
        return jsonify({"success": True, "count": count}), 200
    except Exception as e:
        logger.error(f"Error warming up sessions: {e}")
        return jsonify({"error": str(e)}), 500


# ===== THREAT INTELLIGENCE =====

@improvements_bp.route('/threat/score', methods=['GET'])
def get_threat_score():
    """Récupère le score de menace."""
    try:
        stats = dashboard_orchestrator.get_threat_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting threat score: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/threat/blacklist', methods=['GET'])
def get_threat_blacklist():
    """Récupère la blacklist de menaces."""
    try:
        threat_intel = dashboard_orchestrator.get_module('threat')
        if not threat_intel:
            return jsonify({"error": "Threat Intelligence not initialized"}), 503

        return jsonify({
            "blacklisted_ips": list(threat_intel.blacklisted_ips),
            "blacklisted_bins": list(threat_intel.blacklisted_bins)
        }), 200
    except Exception as e:
        logger.error(f"Error getting threat blacklist: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/threat/patterns', methods=['GET'])
def get_threat_patterns():
    """Récupère les patterns de menace détectés."""
    try:
        threat_intel = dashboard_orchestrator.get_module('threat')
        if not threat_intel:
            return jsonify({"error": "Threat Intelligence not initialized"}), 503

        patterns = getattr(threat_intel, 'detected_patterns', [])
        return jsonify({"patterns": patterns}), 200
    except Exception as e:
        logger.error(f"Error getting threat patterns: {e}")
        return jsonify({"error": str(e)}), 500


# ===== AUTO-SCALING POOL =====

@improvements_bp.route('/scaling/status', methods=['GET'])
def get_scaling_status():
    """Récupère le statut du scaling."""
    try:
        stats = dashboard_orchestrator.get_scaling_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting scaling status: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/scaling/policy', methods=['POST'])
def set_scaling_policy():
    """Configure la politique de scaling."""
    try:
        data = request.get_json()
        policy = data.get('policy')

        if not policy:
            return jsonify({"error": "policy required"}), 400

        scaling_pool = dashboard_orchestrator.get_module('scaling')
        if not scaling_pool:
            return jsonify({"error": "Auto-Scaling not initialized"}), 503

        scaling_pool.set_policy(policy)
        return jsonify({"success": True, "policy": policy}), 200
    except Exception as e:
        logger.error(f"Error setting scaling policy: {e}")
        return jsonify({"error": str(e)}), 500


# ===== 3DS CHALLENGE SOLVER =====

@improvements_bp.route('/3ds/challenges', methods=['GET'])
def get_3ds_challenges():
    """Récupère les challenges 3DS."""
    try:
        threeds_solver = dashboard_orchestrator.get_module('3ds')
        if not threeds_solver:
            return jsonify({"error": "3DS Solver not initialized"}), 503

        stats = threeds_solver.get_statistics()
        return jsonify({
            "recent_challenges": stats.get('recent_challenges', [])
        }), 200
    except Exception as e:
        logger.error(f"Error getting 3DS challenges: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/3ds/stats', methods=['GET'])
def get_3ds_stats():
    """Récupère les statistiques 3DS."""
    try:
        stats = dashboard_orchestrator.get_3ds_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting 3DS stats: {e}")
        return jsonify({"error": str(e)}), 500


# ===== FINGERPRINT RANDOMIZER =====

@improvements_bp.route('/fingerprint/status', methods=['GET'])
def get_fingerprint_status():
    """Récupère le statut du fingerprint randomizer."""
    try:
        stats = dashboard_orchestrator.get_fingerprint_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting fingerprint status: {e}")
        return jsonify({"error": str(e)}), 500


@improvements_bp.route('/fingerprint/regenerate', methods=['POST'])
def regenerate_fingerprint():
    """Régénère un nouveau fingerprint."""
    try:
        fingerprint = dashboard_orchestrator.get_module('fingerprint')
        if not fingerprint:
            return jsonify({"error": "Fingerprint Randomizer not initialized"}), 503

        new_fp = fingerprint.regenerate() if hasattr(fingerprint, 'regenerate') else fingerprint.generate()
        return jsonify({"success": True, "fingerprint": new_fp if isinstance(new_fp, dict) else {}}), 200
    except Exception as e:
        logger.error(f"Error regenerating fingerprint: {e}")
        return jsonify({"error": str(e)}), 500


# ===== GLOBAL DASHBOARD STATS =====

@improvements_bp.route('/dashboard/stats', methods=['GET'])
async def get_dashboard_stats():
    """Récupère les statistiques globales du dashboard."""
    try:
        stats = await dashboard_orchestrator.get_global_stats()
        return jsonify(stats), 200
    except Exception as e:
        logger.error(f"Error getting dashboard stats: {e}")
        return jsonify({"error": str(e)}), 500


# Export
__all__ = ['improvements_bp']
