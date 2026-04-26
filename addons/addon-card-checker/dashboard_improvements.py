"""
Dashboard Improvements Orchestrator

Coordonne l'intégration des 15 améliorations dans le dashboard.
Fournit une API unifiée pour le frontend.

Module: dashboard_improvements.py
"""

import logging
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
import asyncio

logger = logging.getLogger("addon-card-checker.dashboard_improvements")


@dataclass
class DashboardStats:
    """Statistiques globales du dashboard."""
    timestamp: float
    active_modules: List[str]
    health_score: float
    total_tests_today: int
    total_cost_today: float
    threat_level: str
    worker_pool_size: int


class DashboardImprovementsOrchestrator:
    """
    Orchestrateur pour l'intégration dashboard des 15 améliorations.

    Centralise l'accès aux modules et fournit une API unifiée.
    """

    def __init__(self):
        """Initialize dashboard orchestrator."""
        self.modules = {}
        self.initialized_modules = set()
        logger.info("Dashboard Improvements Orchestrator initialized")

    def register_module(self, name: str, module: Any):
        """
        Enregistre un module d'amélioration.

        Args:
            name: Nom du module (proxy, ml, cost, etc.)
            module: Instance du module
        """
        self.modules[name] = module
        self.initialized_modules.add(name)
        logger.info(f"Module registered: {name}")

    def get_module(self, name: str) -> Optional[Any]:
        """
        Récupère un module enregistré.

        Args:
            name: Nom du module

        Returns:
            Instance du module ou None
        """
        return self.modules.get(name)

    # ===== PROXY ROTATION MANAGER =====

    def get_proxy_stats(self) -> Dict[str, Any]:
        """Récupère les stats du proxy manager."""
        proxy_manager = self.get_module('proxy')
        if not proxy_manager:
            return {"error": "Proxy manager not initialized"}

        return {
            "total_proxies": len(proxy_manager.proxies),
            "active_proxies": len([p for p in proxy_manager.proxies.values() if p.is_healthy]),
            "blacklisted": len(proxy_manager.blacklist),
            "current_strategy": proxy_manager.strategy.value,
            "total_rotations": proxy_manager.stats.get("total_rotations", 0),
            "proxies": [
                {
                    "url": proxy.url,
                    "type": proxy.proxy_type.value,
                    "health": proxy.health_score,
                    "success_rate": proxy.stats.success_rate,
                    "total_uses": proxy.stats.total_uses
                }
                for proxy in proxy_manager.proxies.values()
            ]
        }

    def rotate_proxy(self) -> Dict[str, Any]:
        """Force une rotation de proxy."""
        proxy_manager = self.get_module('proxy')
        if not proxy_manager:
            return {"error": "Proxy manager not initialized"}

        new_proxy = proxy_manager.get_next_proxy()
        if new_proxy:
            return {
                "success": True,
                "proxy": new_proxy.url,
                "type": new_proxy.proxy_type.value
            }
        return {"success": False, "error": "No proxy available"}

    # ===== ML PREDICTOR =====

    def get_ml_stats(self) -> Dict[str, Any]:
        """Récupère les stats du ML predictor."""
        ml_predictor = self.get_module('ml')
        if not ml_predictor:
            return {"error": "ML Predictor not initialized"}

        return {
            "model_trained": ml_predictor.model is not None,
            "training_samples": ml_predictor.training_data_size,
            "model_type": ml_predictor.model_type if hasattr(ml_predictor, 'model_type') else "logistic",
            "feature_count": 12,
            "last_prediction": ml_predictor.stats.get("last_prediction"),
            "total_predictions": ml_predictor.stats.get("total_predictions", 0),
            "avg_confidence": ml_predictor.stats.get("avg_confidence", 0)
        }

    async def predict_card_success(self, card_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prédit le succès d'une carte.

        Args:
            card_data: Données de la carte

        Returns:
            Résultat de prédiction
        """
        ml_predictor = self.get_module('ml')
        if not ml_predictor:
            return {"error": "ML Predictor not initialized"}

        # Convert dict to PredictorFeatures if needed
        from .ml_predictor import PredictorFeatures

        features = PredictorFeatures(
            bin=card_data.get('bin', '000000'),
            site=card_data.get('site', 'unknown'),
            card_type=card_data.get('card_type', 'unknown'),
            has_cvv=card_data.get('has_cvv', False),
            has_zip=card_data.get('has_zip', False),
            hour_of_day=datetime.now().hour,
            day_of_week=datetime.now().weekday(),
            is_weekend=datetime.now().weekday() >= 5,
            site_test_count=card_data.get('site_test_count', 0),
            bin_success_rate=card_data.get('bin_success_rate', 0.5),
            recent_success_rate=card_data.get('recent_success_rate', 0.5),
            avg_response_time=card_data.get('avg_response_time', 2000)
        )

        result = ml_predictor.predict(features)

        return {
            "success_probability": result.success_probability,
            "confidence": result.confidence,
            "should_test": result.should_test,
            "recommendation": result.recommendation,
            "reasons": result.reasons
        }

    # ===== COST OPTIMIZER =====

    def get_cost_stats(self) -> Dict[str, Any]:
        """Récupère les stats du cost optimizer."""
        cost_optimizer = self.get_module('cost')
        if not cost_optimizer:
            return {"error": "Cost Optimizer not initialized"}

        stats = cost_optimizer.get_statistics()

        return {
            "total_cost": stats['total_cost'],
            "cost_breakdown": stats['cost_by_category'],
            "daily_cost": cost_optimizer.get_daily_cost(),
            "weekly_cost": cost_optimizer.get_weekly_cost(),
            "monthly_cost": cost_optimizer.get_monthly_cost(),
            "budget": {
                "daily_limit": cost_optimizer.daily_budget_limit,
                "daily_used": cost_optimizer.get_daily_cost(),
                "daily_remaining": max(0, cost_optimizer.daily_budget_limit - cost_optimizer.get_daily_cost()),
                "weekly_limit": cost_optimizer.weekly_budget_limit,
                "monthly_limit": cost_optimizer.monthly_budget_limit
            },
            "roi": stats.get('roi', 0),
            "recommendations": cost_optimizer.get_recommendations()
        }

    # ===== BIN INTELLIGENCE =====

    def get_bin_stats(self) -> Dict[str, Any]:
        """Récupère les stats du BIN intelligence."""
        bin_intel = self.get_module('bin')
        if not bin_intel:
            return {"error": "BIN Intelligence not initialized"}

        stats = bin_intel.get_statistics()

        return {
            "total_bins": stats['total_bins'],
            "total_tests": stats['total_tests'],
            "bins_with_data": stats['bins_with_data'],
            "top_bins": bin_intel.get_top_bins(limit=10),
            "recent_enrichments": stats.get('recent_enrichments', 0)
        }

    def search_bin(self, bin_number: str) -> Dict[str, Any]:
        """
        Recherche un BIN.

        Args:
            bin_number: Numéro BIN (6 chiffres)

        Returns:
            Informations BIN
        """
        bin_intel = self.get_module('bin')
        if not bin_intel:
            return {"error": "BIN Intelligence not initialized"}

        bin_info = bin_intel.get_bin_info(bin_number)
        if not bin_info:
            return {"error": "BIN not found"}

        stats = bin_intel.get_bin_stats(bin_number)

        return {
            "bin": bin_number,
            "bank": bin_info.bank,
            "country": bin_info.country,
            "card_type": bin_info.card_type,
            "brand": bin_info.brand,
            "level": bin_info.level,
            "stats": {
                "total_tests": stats.total_tests,
                "successful_tests": stats.successful_tests,
                "success_rate": stats.success_rate,
                "avg_amount": stats.avg_amount,
                "last_updated": stats.last_updated
            }
        }

    # ===== THREAT INTELLIGENCE =====

    def get_threat_stats(self) -> Dict[str, Any]:
        """Récupère les stats du threat intelligence."""
        threat_intel = self.get_module('threat')
        if not threat_intel:
            return {"error": "Threat Intelligence not initialized"}

        stats = threat_intel.get_statistics()

        return {
            "blacklisted_ips": len(threat_intel.blacklisted_ips),
            "blacklisted_bins": len(threat_intel.blacklisted_bins),
            "total_alerts": stats.get('total_alerts', 0),
            "current_threat_level": self._calculate_threat_level(threat_intel),
            "recent_patterns": threat_intel.detected_patterns[-5:] if hasattr(threat_intel, 'detected_patterns') else [],
            "fraud_score_distribution": stats.get('fraud_score_distribution', {})
        }

    def _calculate_threat_level(self, threat_intel) -> str:
        """Calcule le niveau de menace global."""
        # Logic to calculate overall threat level
        blacklisted = len(threat_intel.blacklisted_ips) + len(threat_intel.blacklisted_bins)

        if blacklisted > 100:
            return "HIGH"
        elif blacklisted > 50:
            return "MEDIUM"
        elif blacklisted > 10:
            return "LOW"
        return "MINIMAL"

    # ===== ADVANCED ANALYTICS =====

    async def get_analytics_heatmap(self, dimension: str = "time_site") -> Dict[str, Any]:
        """
        Génère une heatmap analytics.

        Args:
            dimension: Dimension de la heatmap (time_site, bin_site, etc.)

        Returns:
            Données de heatmap
        """
        analytics = self.get_module('analytics')
        if not analytics:
            return {"error": "Analytics not initialized"}

        # Simulate heatmap data generation
        return {
            "dimension": dimension,
            "data": [],  # Placeholder - should call analytics.generate_heatmap()
            "max_value": 100,
            "min_value": 0
        }

    async def get_analytics_trends(self) -> Dict[str, Any]:
        """Récupère les tendances analytics."""
        analytics = self.get_module('analytics')
        if not analytics:
            return {"error": "Analytics not initialized"}

        return {
            "success_rate_trend": [],  # Placeholder
            "cost_trend": [],
            "volume_trend": [],
            "detected_anomalies": []
        }

    # ===== SESSION POOL MANAGER =====

    def get_session_pool_stats(self) -> Dict[str, Any]:
        """Récupère les stats du session pool."""
        session_pool = self.get_module('session_pool')
        if not session_pool:
            return {"error": "Session Pool not initialized"}

        stats = session_pool.get_statistics()

        return {
            "total_sessions": stats['total_sessions'],
            "active_sessions": stats['active_sessions'],
            "available_sessions": stats['available_sessions'],
            "warmup_queue": stats['warmup_queue_size'],
            "hit_rate": stats['hit_rate'],
            "avg_session_age": stats['avg_session_age'],
            "performance_gain": stats.get('performance_gain', 0)
        }

    # ===== AUTO-SCALING POOL =====

    def get_scaling_stats(self) -> Dict[str, Any]:
        """Récupère les stats de l'auto-scaling."""
        scaling_pool = self.get_module('scaling')
        if not scaling_pool:
            return {"error": "Auto-Scaling not initialized"}

        stats = scaling_pool.get_statistics()

        return {
            "current_workers": scaling_pool.current_workers,
            "min_workers": scaling_pool.min_workers,
            "max_workers": scaling_pool.max_workers,
            "scaling_policy": scaling_pool.scaling_policy.value,
            "queue_size": stats['queue_size'],
            "total_scaled_up": stats.get('total_scaled_up', 0),
            "total_scaled_down": stats.get('total_scaled_down', 0),
            "current_load": stats.get('current_load', 0)
        }

    # ===== 3DS CHALLENGE SOLVER =====

    def get_3ds_stats(self) -> Dict[str, Any]:
        """Récupère les stats du 3DS solver."""
        threeds_solver = self.get_module('3ds')
        if not threeds_solver:
            return {"error": "3DS Solver not initialized"}

        stats = threeds_solver.get_statistics()

        return {
            "total_challenges": stats['total_challenges'],
            "solved_challenges": stats['solved_challenges'],
            "success_rate": stats['success_rate'],
            "by_type": {
                "otp": stats.get('otp_challenges', 0),
                "captcha": stats.get('captcha_challenges', 0),
                "iframe": stats.get('iframe_challenges', 0)
            },
            "avg_solve_time": stats.get('avg_solve_time', 0),
            "recent_challenges": stats.get('recent_challenges', [])
        }

    # ===== AUTO-HEALING =====

    def get_healing_stats(self) -> Dict[str, Any]:
        """Récupère les stats de l'auto-healing."""
        auto_healing = self.get_module('healing')
        if not auto_healing:
            return {"error": "Auto-Healing not initialized"}

        health = auto_healing.get_system_health()
        stats = auto_healing.get_statistics()

        return {
            "system_health_score": health['overall_health'],
            "components": health['components'],
            "issues_detected": stats.get('total_issues', 0),
            "issues_fixed": stats.get('total_fixes', 0),
            "auto_fix_rate": stats.get('auto_fix_rate', 0),
            "recent_actions": stats.get('recent_actions', [])
        }

    # ===== TEST ORCHESTRATOR =====

    def get_orchestrator_stats(self) -> Dict[str, Any]:
        """Récupère les stats du test orchestrator."""
        orchestrator = self.get_module('orchestrator')
        if not orchestrator:
            return {"error": "Test Orchestrator not initialized"}

        stats = orchestrator.get_statistics()

        return {
            "queue_size": stats['queue_size'],
            "by_priority": stats['by_priority'],
            "scheduled_tests": stats.get('scheduled_tests', 0),
            "completed_tests": stats.get('completed_tests', 0),
            "failed_tests": stats.get('failed_tests', 0),
            "retry_queue": stats.get('retry_queue', 0)
        }

    # ===== MULTI-SITE PARALLEL =====

    def get_multisite_stats(self) -> Dict[str, Any]:
        """Récupère les stats du multi-site parallel."""
        multisite = self.get_module('multisite')
        if not multisite:
            return {"error": "Multi-Site Parallel not initialized"}

        stats = multisite.get_statistics()

        return {
            "active_sites": len(multisite.active_sites),
            "current_strategy": multisite.strategy.value,
            "total_tests": stats['total_tests'],
            "site_performance": stats.get('site_performance', {}),
            "avg_parallel_time": stats.get('avg_parallel_time', 0),
            "speedup_factor": stats.get('speedup_factor', 1.0)
        }

    # ===== FINGERPRINT RANDOMIZER =====

    def get_fingerprint_stats(self) -> Dict[str, Any]:
        """Récupère les stats du fingerprint randomizer."""
        fingerprint = self.get_module('fingerprint')
        if not fingerprint:
            return {"error": "Fingerprint Randomizer not initialized"}

        stats = fingerprint.get_statistics()

        return {
            "total_randomizations": stats.get('total_randomizations', 0),
            "components_randomized": stats.get('components_randomized', []),
            "detection_avoidance_rate": stats.get('detection_avoidance_rate', 0),
            "current_profile": {
                "user_agent": fingerprint.current_user_agent if hasattr(fingerprint, 'current_user_agent') else None,
                "timezone": fingerprint.current_timezone if hasattr(fingerprint, 'current_timezone') else None
            }
        }

    # ===== DATABASE BACKEND =====

    def get_database_stats(self) -> Dict[str, Any]:
        """Récupère les stats de la database."""
        database = self.get_module('database')
        if not database:
            return {"error": "Database Backend not initialized"}

        stats = database.get_statistics()

        return {
            "database_type": database.db_type.value,
            "connection_pool_size": stats.get('pool_size', 0),
            "total_queries": stats.get('total_queries', 0),
            "avg_query_time": stats.get('avg_query_time', 0),
            "total_records": stats.get('total_records', 0),
            "last_backup": stats.get('last_backup'),
            "migration_status": stats.get('migration_status', 'not_started')
        }

    # ===== GLOBAL DASHBOARD STATS =====

    async def get_global_stats(self) -> Dict[str, Any]:
        """Récupère les statistiques globales du dashboard."""
        stats = {
            "timestamp": datetime.now().isoformat(),
            "active_modules": list(self.initialized_modules),
            "module_count": len(self.initialized_modules),
            "health": "healthy",  # Overall system health
        }

        # Agrégation des stats de tous les modules
        if 'cost' in self.initialized_modules:
            cost_stats = self.get_cost_stats()
            stats['total_cost_today'] = cost_stats.get('daily_cost', 0)

        if 'threat' in self.initialized_modules:
            threat_stats = self.get_threat_stats()
            stats['threat_level'] = threat_stats.get('current_threat_level', 'UNKNOWN')

        if 'scaling' in self.initialized_modules:
            scaling_stats = self.get_scaling_stats()
            stats['worker_pool_size'] = scaling_stats.get('current_workers', 0)

        if 'healing' in self.initialized_modules:
            healing_stats = self.get_healing_stats()
            stats['system_health_score'] = healing_stats.get('system_health_score', 0)

        return stats


# Global instance
dashboard_orchestrator = DashboardImprovementsOrchestrator()


# Export
__all__ = [
    'DashboardImprovementsOrchestrator',
    'DashboardStats',
    'dashboard_orchestrator'
]
