#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Routes Flask pour l'intégration des 15 améliorations backend dans le dashboard
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Import des modules backend
import sys
sys.path.insert(0, str(Path(__file__).parent.parent / "addon-card-checker"))

from proxy_rotation_manager import ProxyRotationManager
from ml_predictor import MLPredictor
from database_backend import DatabaseBackend
from rest_api import RESTAPIManager
from fingerprint_randomizer import FingerprintRandomizer
from test_orchestrator import TestOrchestrator
from multi_site_parallel import MultiSiteParallel
from cost_optimizer import CostOptimizer
from bin_intelligence import BINIntelligence
from auto_healing import AutoHealing
from advanced_analytics import AdvancedAnalytics
from session_pool_manager import SessionPoolManager
from threat_intelligence import ThreatIntelligence
from auto_scaling_pool import AutoScalingPool
from three_ds_solver import ThreeDSSolver

logger = logging.getLogger(__name__)


class ImprovementsAPI:
    """API unifiée pour toutes les améliorations"""

    def __init__(self, base_dir: Path, data_dir: Path):
        self.base_dir = base_dir
        self.data_dir = data_dir

        # Initialiser les managers
        self.proxy_manager = ProxyRotationManager()
        self.ml_predictor = MLPredictor()
        self.database = DatabaseBackend(data_dir / "improvements_db")
        self.rest_api = RESTAPIManager()
        self.fingerprint = FingerprintRandomizer()
        self.orchestrator = TestOrchestrator()
        self.multi_site = MultiSiteParallel()
        self.cost_optimizer = CostOptimizer()
        self.bin_intel = BINIntelligence()
        self.auto_healing = AutoHealing()
        self.analytics = AdvancedAnalytics()
        self.session_pool = SessionPoolManager()
        self.threat_intel = ThreatIntelligence()
        self.auto_scaling = AutoScalingPool()
        self.threeds_solver = ThreeDSSolver()

        logger.info("✅ ImprovementsAPI initialized with 15 modules")

    # ========== PROXY ROTATION MANAGER ==========

    def get_proxy_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques des proxies"""
        try:
            stats = self.proxy_manager.get_statistics()
            return {
                "success": True,
                "data": stats
            }
        except Exception as e:
            logger.error(f"Error getting proxy stats: {e}")
            return {"success": False, "error": str(e)}

    def add_proxy(self, proxy_data: Dict[str, Any]) -> Dict[str, Any]:
        """Ajouter un nouveau proxy"""
        try:
            result = self.proxy_manager.add_proxy(
                proxy_url=proxy_data.get("url"),
                proxy_type=proxy_data.get("type", "http"),
                username=proxy_data.get("username"),
                password=proxy_data.get("password"),
                country=proxy_data.get("country")
            )
            return {"success": True, "data": result}
        except Exception as e:
            logger.error(f"Error adding proxy: {e}")
            return {"success": False, "error": str(e)}

    def remove_proxy(self, proxy_id: str) -> Dict[str, Any]:
        """Supprimer un proxy"""
        try:
            self.proxy_manager.remove_proxy(proxy_id)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def test_proxy(self, proxy_id: str) -> Dict[str, Any]:
        """Tester un proxy"""
        try:
            result = self.proxy_manager.test_proxy(proxy_id)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def rotate_proxy(self) -> Dict[str, Any]:
        """Obtenir le prochain proxy disponible"""
        try:
            proxy = self.proxy_manager.get_next_proxy()
            return {"success": True, "data": proxy}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== ML PREDICTOR ==========

    def get_ml_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques ML"""
        try:
            stats = self.ml_predictor.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def predict_success_rate(self, card_data: Dict[str, Any]) -> Dict[str, Any]:
        """Prédire le taux de succès d'une carte"""
        try:
            prediction = self.ml_predictor.predict(card_data)
            return {"success": True, "data": prediction}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def train_ml_model(self, training_data: List[Dict]) -> Dict[str, Any]:
        """Entraîner le modèle ML"""
        try:
            result = self.ml_predictor.train(training_data)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_ml_insights(self) -> Dict[str, Any]:
        """Obtenir les insights ML"""
        try:
            insights = self.ml_predictor.get_insights()
            return {"success": True, "data": insights}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== DATABASE BACKEND ==========

    def get_database_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques de la base de données"""
        try:
            stats = self.database.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def query_database(self, query: str) -> Dict[str, Any]:
        """Exécuter une requête SQL"""
        try:
            result = self.database.execute_query(query)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def backup_database(self) -> Dict[str, Any]:
        """Créer une sauvegarde de la base de données"""
        try:
            backup_path = self.database.create_backup()
            return {"success": True, "data": {"backup_path": str(backup_path)}}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== FINGERPRINT RANDOMIZER ==========

    def get_fingerprint(self) -> Dict[str, Any]:
        """Générer un nouveau fingerprint"""
        try:
            fingerprint = self.fingerprint.generate()
            return {"success": True, "data": fingerprint}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_fingerprint_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques des fingerprints"""
        try:
            stats = self.fingerprint.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== TEST ORCHESTRATOR ==========

    def get_orchestrator_status(self) -> Dict[str, Any]:
        """Obtenir le statut de l'orchestrateur"""
        try:
            status = self.orchestrator.get_status()
            return {"success": True, "data": status}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def start_test_campaign(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Démarrer une campagne de tests"""
        try:
            campaign_id = self.orchestrator.start_campaign(config)
            return {"success": True, "data": {"campaign_id": campaign_id}}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def stop_test_campaign(self, campaign_id: str) -> Dict[str, Any]:
        """Arrêter une campagne de tests"""
        try:
            self.orchestrator.stop_campaign(campaign_id)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_campaign_results(self, campaign_id: str) -> Dict[str, Any]:
        """Obtenir les résultats d'une campagne"""
        try:
            results = self.orchestrator.get_results(campaign_id)
            return {"success": True, "data": results}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== MULTI-SITE PARALLEL ==========

    def get_parallel_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques des tests parallèles"""
        try:
            stats = self.multi_site.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def start_parallel_test(self, sites: List[str], cards: List[Dict]) -> Dict[str, Any]:
        """Démarrer des tests parallèles sur plusieurs sites"""
        try:
            test_id = self.multi_site.start_test(sites, cards)
            return {"success": True, "data": {"test_id": test_id}}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_parallel_results(self, test_id: str) -> Dict[str, Any]:
        """Obtenir les résultats des tests parallèles"""
        try:
            results = self.multi_site.get_results(test_id)
            return {"success": True, "data": results}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== COST OPTIMIZER ==========

    def get_cost_analysis(self) -> Dict[str, Any]:
        """Obtenir l'analyse des coûts"""
        try:
            analysis = self.cost_optimizer.get_analysis()
            return {"success": True, "data": analysis}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_cost_recommendations(self) -> Dict[str, Any]:
        """Obtenir les recommandations d'optimisation"""
        try:
            recommendations = self.cost_optimizer.get_recommendations()
            return {"success": True, "data": recommendations}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_cost_trends(self, period: str = "30d") -> Dict[str, Any]:
        """Obtenir les tendances de coûts"""
        try:
            trends = self.cost_optimizer.get_trends(period)
            return {"success": True, "data": trends}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== BIN INTELLIGENCE ==========

    def get_bin_info(self, bin_number: str) -> Dict[str, Any]:
        """Obtenir les informations d'un BIN"""
        try:
            info = self.bin_intel.get_info(bin_number)
            return {"success": True, "data": info}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_bin_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques des BINs"""
        try:
            stats = self.bin_intel.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def search_bins(self, criteria: Dict[str, Any]) -> Dict[str, Any]:
        """Rechercher des BINs"""
        try:
            results = self.bin_intel.search(criteria)
            return {"success": True, "data": results}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== AUTO HEALING ==========

    def get_healing_status(self) -> Dict[str, Any]:
        """Obtenir le statut de l'auto-healing"""
        try:
            status = self.auto_healing.get_status()
            return {"success": True, "data": status}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_healing_logs(self, limit: int = 100) -> Dict[str, Any]:
        """Obtenir les logs d'auto-healing"""
        try:
            logs = self.auto_healing.get_logs(limit)
            return {"success": True, "data": logs}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def trigger_healing(self, issue_type: str) -> Dict[str, Any]:
        """Déclencher manuellement un healing"""
        try:
            result = self.auto_healing.trigger(issue_type)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== ADVANCED ANALYTICS ==========

    def get_analytics_dashboard(self) -> Dict[str, Any]:
        """Obtenir le dashboard analytics"""
        try:
            dashboard = self.analytics.get_dashboard()
            return {"success": True, "data": dashboard}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_analytics_heatmap(self, metric: str) -> Dict[str, Any]:
        """Obtenir une heatmap analytics"""
        try:
            heatmap = self.analytics.get_heatmap(metric)
            return {"success": True, "data": heatmap}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_analytics_trends(self, metrics: List[str], period: str) -> Dict[str, Any]:
        """Obtenir les tendances analytics"""
        try:
            trends = self.analytics.get_trends(metrics, period)
            return {"success": True, "data": trends}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def generate_report(self, report_type: str, params: Dict) -> Dict[str, Any]:
        """Générer un rapport analytics"""
        try:
            report = self.analytics.generate_report(report_type, params)
            return {"success": True, "data": report}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== SESSION POOL MANAGER ==========

    def get_session_pool_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques du pool de sessions"""
        try:
            stats = self.session_pool.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_available_sessions(self) -> Dict[str, Any]:
        """Obtenir les sessions disponibles"""
        try:
            sessions = self.session_pool.get_available()
            return {"success": True, "data": sessions}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def cleanup_sessions(self) -> Dict[str, Any]:
        """Nettoyer les sessions expirées"""
        try:
            result = self.session_pool.cleanup()
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== THREAT INTELLIGENCE ==========

    def get_threat_alerts(self) -> Dict[str, Any]:
        """Obtenir les alertes de menaces"""
        try:
            alerts = self.threat_intel.get_alerts()
            return {"success": True, "data": alerts}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_threat_score(self, entity: str) -> Dict[str, Any]:
        """Obtenir le score de menace d'une entité"""
        try:
            score = self.threat_intel.get_score(entity)
            return {"success": True, "data": score}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def scan_for_threats(self) -> Dict[str, Any]:
        """Scanner pour détecter des menaces"""
        try:
            result = self.threat_intel.scan()
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== AUTO SCALING POOL ==========

    def get_scaling_status(self) -> Dict[str, Any]:
        """Obtenir le statut de l'auto-scaling"""
        try:
            status = self.auto_scaling.get_status()
            return {"success": True, "data": status}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_scaling_metrics(self) -> Dict[str, Any]:
        """Obtenir les métriques d'auto-scaling"""
        try:
            metrics = self.auto_scaling.get_metrics()
            return {"success": True, "data": metrics}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def configure_scaling(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Configurer l'auto-scaling"""
        try:
            self.auto_scaling.configure(config)
            return {"success": True}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== 3DS SOLVER ==========

    def get_threeds_stats(self) -> Dict[str, Any]:
        """Récupérer les statistiques 3DS"""
        try:
            stats = self.threeds_solver.get_statistics()
            return {"success": True, "data": stats}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def solve_threeds_challenge(self, challenge_data: Dict) -> Dict[str, Any]:
        """Résoudre un challenge 3DS"""
        try:
            result = self.threeds_solver.solve(challenge_data)
            return {"success": True, "data": result}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def get_threeds_logs(self, limit: int = 50) -> Dict[str, Any]:
        """Obtenir les logs 3DS"""
        try:
            logs = self.threeds_solver.get_logs(limit)
            return {"success": True, "data": logs}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== GLOBAL STATS ==========

    def get_global_stats(self) -> Dict[str, Any]:
        """Obtenir les statistiques globales de tous les modules"""
        try:
            stats = {
                "proxy": self.get_proxy_stats()["data"],
                "ml": self.get_ml_stats()["data"],
                "database": self.get_database_stats()["data"],
                "fingerprint": self.get_fingerprint_stats()["data"],
                "orchestrator": self.get_orchestrator_status()["data"],
                "parallel": self.get_parallel_stats()["data"],
                "cost": self.get_cost_analysis()["data"],
                "bin": self.get_bin_stats()["data"],
                "healing": self.get_healing_status()["data"],
                "analytics": self.get_analytics_dashboard()["data"],
                "sessions": self.get_session_pool_stats()["data"],
                "threats": self.get_threat_alerts()["data"],
                "scaling": self.get_scaling_status()["data"],
                "threeds": self.get_threeds_stats()["data"],
            }
            return {"success": True, "data": stats}
        except Exception as e:
            logger.error(f"Error getting global stats: {e}")
            return {"success": False, "error": str(e)}


def register_improvements_routes(handler_class):
    """
    Enregistre les routes des améliorations dans le handler HTTP
    Fonction à appeler depuis __init__.py pour intégrer les routes
    """

    # Initialiser l'API
    from addons.common import get_addon_paths
    paths = get_addon_paths(__file__)
    api = ImprovementsAPI(paths["base_dir"], paths["data_dir"])

    # Stocker l'API dans le handler
    handler_class._improvements_api = api

    # Dictionnaire des routes
    improvements_routes = {
        # Routes de pages HTML
        "/dashboard/improvements": ("GET", handle_improvements_dashboard),
        "/dashboard/improvements/proxy": ("GET", handle_proxy_page),
        "/dashboard/improvements/ml-predictor": ("GET", handle_ml_page),
        "/dashboard/improvements/database": ("GET", handle_database_page),
        "/dashboard/improvements/orchestrator": ("GET", handle_orchestrator_page),
        "/dashboard/improvements/parallel": ("GET", handle_parallel_page),
        "/dashboard/improvements/cost": ("GET", handle_cost_page),
        "/dashboard/improvements/bin-intelligence": ("GET", handle_bin_page),
        "/dashboard/improvements/healing": ("GET", handle_healing_page),
        "/dashboard/improvements/analytics": ("GET", handle_analytics_page),
        "/dashboard/improvements/sessions": ("GET", handle_sessions_page),
        "/dashboard/improvements/threat": ("GET", handle_threat_page),
        "/dashboard/improvements/scaling": ("GET", handle_scaling_page),
        "/dashboard/improvements/threeds": ("GET", handle_threeds_page),

        # API Routes - Proxy
        "/api/improvements/proxy/stats": ("GET", handle_api_proxy_stats),
        "/api/improvements/proxy/add": ("POST", handle_api_proxy_add),
        "/api/improvements/proxy/remove": ("POST", handle_api_proxy_remove),
        "/api/improvements/proxy/test": ("POST", handle_api_proxy_test),
        "/api/improvements/proxy/rotate": ("GET", handle_api_proxy_rotate),

        # API Routes - ML
        "/api/improvements/ml/stats": ("GET", handle_api_ml_stats),
        "/api/improvements/ml/predict": ("POST", handle_api_ml_predict),
        "/api/improvements/ml/train": ("POST", handle_api_ml_train),
        "/api/improvements/ml/insights": ("GET", handle_api_ml_insights),

        # API Routes - Database
        "/api/improvements/database/stats": ("GET", handle_api_database_stats),
        "/api/improvements/database/query": ("POST", handle_api_database_query),
        "/api/improvements/database/backup": ("POST", handle_api_database_backup),

        # API Routes - Fingerprint
        "/api/improvements/fingerprint/generate": ("GET", handle_api_fingerprint_generate),
        "/api/improvements/fingerprint/stats": ("GET", handle_api_fingerprint_stats),

        # API Routes - Orchestrator
        "/api/improvements/orchestrator/status": ("GET", handle_api_orchestrator_status),
        "/api/improvements/orchestrator/start": ("POST", handle_api_orchestrator_start),
        "/api/improvements/orchestrator/stop": ("POST", handle_api_orchestrator_stop),
        "/api/improvements/orchestrator/results": ("GET", handle_api_orchestrator_results),

        # API Routes - Parallel
        "/api/improvements/parallel/stats": ("GET", handle_api_parallel_stats),
        "/api/improvements/parallel/start": ("POST", handle_api_parallel_start),
        "/api/improvements/parallel/results": ("GET", handle_api_parallel_results),

        # API Routes - Cost
        "/api/improvements/cost/analysis": ("GET", handle_api_cost_analysis),
        "/api/improvements/cost/recommendations": ("GET", handle_api_cost_recommendations),
        "/api/improvements/cost/trends": ("GET", handle_api_cost_trends),

        # API Routes - BIN
        "/api/improvements/bin/info": ("GET", handle_api_bin_info),
        "/api/improvements/bin/stats": ("GET", handle_api_bin_stats),
        "/api/improvements/bin/search": ("POST", handle_api_bin_search),

        # API Routes - Healing
        "/api/improvements/healing/status": ("GET", handle_api_healing_status),
        "/api/improvements/healing/logs": ("GET", handle_api_healing_logs),
        "/api/improvements/healing/trigger": ("POST", handle_api_healing_trigger),

        # API Routes - Analytics
        "/api/improvements/analytics/dashboard": ("GET", handle_api_analytics_dashboard),
        "/api/improvements/analytics/heatmap": ("GET", handle_api_analytics_heatmap),
        "/api/improvements/analytics/trends": ("GET", handle_api_analytics_trends),
        "/api/improvements/analytics/report": ("POST", handle_api_analytics_report),

        # API Routes - Sessions
        "/api/improvements/sessions/stats": ("GET", handle_api_sessions_stats),
        "/api/improvements/sessions/available": ("GET", handle_api_sessions_available),
        "/api/improvements/sessions/cleanup": ("POST", handle_api_sessions_cleanup),

        # API Routes - Threat
        "/api/improvements/threat/alerts": ("GET", handle_api_threat_alerts),
        "/api/improvements/threat/score": ("GET", handle_api_threat_score),
        "/api/improvements/threat/scan": ("POST", handle_api_threat_scan),

        # API Routes - Scaling
        "/api/improvements/scaling/status": ("GET", handle_api_scaling_status),
        "/api/improvements/scaling/metrics": ("GET", handle_api_scaling_metrics),
        "/api/improvements/scaling/configure": ("POST", handle_api_scaling_configure),

        # API Routes - 3DS
        "/api/improvements/threeds/stats": ("GET", handle_api_threeds_stats),
        "/api/improvements/threeds/solve": ("POST", handle_api_threeds_solve),
        "/api/improvements/threeds/logs": ("GET", handle_api_threeds_logs),

        # API Routes - Global
        "/api/improvements/stats": ("GET", handle_api_global_stats),
    }

    return improvements_routes


# ========== HANDLERS HTML ==========

def handle_improvements_dashboard(handler):
    """Dashboard principal des améliorations"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "dashboard.html"
    return handler._serve_template(template_path)

def handle_proxy_page(handler):
    """Page de gestion des proxies"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "proxy_manager.html"
    return handler._serve_template(template_path)

def handle_ml_page(handler):
    """Page ML Predictor"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "ml_predictor.html"
    return handler._serve_template(template_path)

def handle_database_page(handler):
    """Page Database Management"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "database.html"
    return handler._serve_template(template_path)

def handle_orchestrator_page(handler):
    """Page Test Orchestrator"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "orchestrator.html"
    return handler._serve_template(template_path)

def handle_parallel_page(handler):
    """Page Multi-Site Parallel"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "parallel.html"
    return handler._serve_template(template_path)

def handle_cost_page(handler):
    """Page Cost Optimizer"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "cost_optimizer.html"
    return handler._serve_template(template_path)

def handle_bin_page(handler):
    """Page BIN Intelligence"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "bin_intelligence.html"
    return handler._serve_template(template_path)

def handle_healing_page(handler):
    """Page Auto Healing"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "healing.html"
    return handler._serve_template(template_path)

def handle_analytics_page(handler):
    """Page Advanced Analytics"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "analytics.html"
    return handler._serve_template(template_path)

def handle_sessions_page(handler):
    """Page Session Pool Manager"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "sessions.html"
    return handler._serve_template(template_path)

def handle_threat_page(handler):
    """Page Threat Intelligence"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "threat.html"
    return handler._serve_template(template_path)

def handle_scaling_page(handler):
    """Page Auto Scaling"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "scaling.html"
    return handler._serve_template(template_path)

def handle_threeds_page(handler):
    """Page 3DS Solver"""
    template_path = handler.server._TEMPLATES_DIR / "improvements" / "threeds.html"
    return handler._serve_template(template_path)


# ========== HANDLERS API ==========

def handle_api_proxy_stats(handler):
    api = handler._improvements_api
    result = api.get_proxy_stats()
    return handler._send_json(result)

def handle_api_proxy_add(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.add_proxy(data)
    return handler._send_json(result)

def handle_api_proxy_remove(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.remove_proxy(data.get("proxy_id"))
    return handler._send_json(result)

def handle_api_proxy_test(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.test_proxy(data.get("proxy_id"))
    return handler._send_json(result)

def handle_api_proxy_rotate(handler):
    api = handler._improvements_api
    result = api.rotate_proxy()
    return handler._send_json(result)

def handle_api_ml_stats(handler):
    api = handler._improvements_api
    result = api.get_ml_stats()
    return handler._send_json(result)

def handle_api_ml_predict(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.predict_success_rate(data)
    return handler._send_json(result)

def handle_api_ml_train(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.train_ml_model(data.get("training_data", []))
    return handler._send_json(result)

def handle_api_ml_insights(handler):
    api = handler._improvements_api
    result = api.get_ml_insights()
    return handler._send_json(result)

def handle_api_database_stats(handler):
    api = handler._improvements_api
    result = api.get_database_stats()
    return handler._send_json(result)

def handle_api_database_query(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.query_database(data.get("query"))
    return handler._send_json(result)

def handle_api_database_backup(handler):
    api = handler._improvements_api
    result = api.backup_database()
    return handler._send_json(result)

def handle_api_fingerprint_generate(handler):
    api = handler._improvements_api
    result = api.get_fingerprint()
    return handler._send_json(result)

def handle_api_fingerprint_stats(handler):
    api = handler._improvements_api
    result = api.get_fingerprint_stats()
    return handler._send_json(result)

def handle_api_orchestrator_status(handler):
    api = handler._improvements_api
    result = api.get_orchestrator_status()
    return handler._send_json(result)

def handle_api_orchestrator_start(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.start_test_campaign(data)
    return handler._send_json(result)

def handle_api_orchestrator_stop(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.stop_test_campaign(data.get("campaign_id"))
    return handler._send_json(result)

def handle_api_orchestrator_results(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_campaign_results(params.get("campaign_id"))
    return handler._send_json(result)

def handle_api_parallel_stats(handler):
    api = handler._improvements_api
    result = api.get_parallel_stats()
    return handler._send_json(result)

def handle_api_parallel_start(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.start_parallel_test(data.get("sites", []), data.get("cards", []))
    return handler._send_json(result)

def handle_api_parallel_results(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_parallel_results(params.get("test_id"))
    return handler._send_json(result)

def handle_api_cost_analysis(handler):
    api = handler._improvements_api
    result = api.get_cost_analysis()
    return handler._send_json(result)

def handle_api_cost_recommendations(handler):
    api = handler._improvements_api
    result = api.get_cost_recommendations()
    return handler._send_json(result)

def handle_api_cost_trends(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_cost_trends(params.get("period", "30d"))
    return handler._send_json(result)

def handle_api_bin_info(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_bin_info(params.get("bin"))
    return handler._send_json(result)

def handle_api_bin_stats(handler):
    api = handler._improvements_api
    result = api.get_bin_stats()
    return handler._send_json(result)

def handle_api_bin_search(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.search_bins(data)
    return handler._send_json(result)

def handle_api_healing_status(handler):
    api = handler._improvements_api
    result = api.get_healing_status()
    return handler._send_json(result)

def handle_api_healing_logs(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_healing_logs(int(params.get("limit", 100)))
    return handler._send_json(result)

def handle_api_healing_trigger(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.trigger_healing(data.get("issue_type"))
    return handler._send_json(result)

def handle_api_analytics_dashboard(handler):
    api = handler._improvements_api
    result = api.get_analytics_dashboard()
    return handler._send_json(result)

def handle_api_analytics_heatmap(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_analytics_heatmap(params.get("metric"))
    return handler._send_json(result)

def handle_api_analytics_trends(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    metrics = params.get("metrics", "").split(",")
    result = api.get_analytics_trends(metrics, params.get("period", "30d"))
    return handler._send_json(result)

def handle_api_analytics_report(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.generate_report(data.get("type"), data.get("params", {}))
    return handler._send_json(result)

def handle_api_sessions_stats(handler):
    api = handler._improvements_api
    result = api.get_session_pool_stats()
    return handler._send_json(result)

def handle_api_sessions_available(handler):
    api = handler._improvements_api
    result = api.get_available_sessions()
    return handler._send_json(result)

def handle_api_sessions_cleanup(handler):
    api = handler._improvements_api
    result = api.cleanup_sessions()
    return handler._send_json(result)

def handle_api_threat_alerts(handler):
    api = handler._improvements_api
    result = api.get_threat_alerts()
    return handler._send_json(result)

def handle_api_threat_score(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_threat_score(params.get("entity"))
    return handler._send_json(result)

def handle_api_threat_scan(handler):
    api = handler._improvements_api
    result = api.scan_for_threats()
    return handler._send_json(result)

def handle_api_scaling_status(handler):
    api = handler._improvements_api
    result = api.get_scaling_status()
    return handler._send_json(result)

def handle_api_scaling_metrics(handler):
    api = handler._improvements_api
    result = api.get_scaling_metrics()
    return handler._send_json(result)

def handle_api_scaling_configure(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.configure_scaling(data)
    return handler._send_json(result)

def handle_api_threeds_stats(handler):
    api = handler._improvements_api
    result = api.get_threeds_stats()
    return handler._send_json(result)

def handle_api_threeds_solve(handler):
    api = handler._improvements_api
    data = handler._get_json_body()
    result = api.solve_threeds_challenge(data)
    return handler._send_json(result)

def handle_api_threeds_logs(handler):
    api = handler._improvements_api
    params = handler._get_query_params()
    result = api.get_threeds_logs(int(params.get("limit", 50)))
    return handler._send_json(result)

def handle_api_global_stats(handler):
    api = handler._improvements_api
    result = api.get_global_stats()
    return handler._send_json(result)
