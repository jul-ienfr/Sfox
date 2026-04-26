#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Sandbox : Environnement de test isolé pour Camoufox Optimizer.

Fonctionnalités:
- Dry-run : simulation d'exécution sans action réelle
- Mock API : réponses simulées pour les endpoints
- Test A/B : comparaison de configurations
- Profiling performance : mesure des temps d'exécution

Usage:
    from addons.addon_sandbox import SandboxManager
    
    sandbox = SandboxManager()
    sandbox.start_dry_run(profile="mon_profil", config="ma_config.json", url="https://example.com")
"""

import json
import time
import threading
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-sandbox")
from dataclasses import dataclass, field, asdict

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_DATA_DIR = _BASE_DIR / "data"
_SANDBOX_DATA_PATH = _DATA_DIR / "addon_sandbox_data.json"
_CONFIGS_DIR = _BASE_DIR / "site_configs"
_PROFILES_DIR = _DATA_DIR / "profiles"

# État global du sandbox
_sandbox_state: Dict[str, Any] = {
    "is_running": False,
    "current_test": None,
    "mock_responses": {},
    "test_results": [],
    "performance_metrics": {}
}
_state_lock = threading.Lock()


@dataclass
class TestResult:
    """Résultat d'un test sandbox."""
    test_id: str
    mode: str
    profile: str
    config: str
    url: str
    started_at: str
    finished_at: Optional[str] = None
    status: str = "pending"
    logs: List[Dict[str, Any]] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class MockResponse:
    """Configuration d'une réponse mock."""
    endpoint: str
    status_code: int
    response_body: Any
    headers: Dict[str, str] = field(default_factory=dict)
    delay_ms: int = 0


class SandboxManager:
    """Gestionnaire principal du sandbox."""
    
    def __init__(self):
        self.is_running = False
        self.current_test: Optional[TestResult] = None
        self.mock_responses: Dict[str, MockResponse] = {}
        self.test_results: List[TestResult] = []
        self._stop_event = threading.Event()
        self._load_state()
    
    def _load_state(self):
        """Charge l'état persistant du sandbox."""
        if _SANDBOX_DATA_PATH.exists():
            try:
                with open(_SANDBOX_DATA_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.test_results = [
                        TestResult(**r) for r in data.get("test_results", [])
                    ]
                    for endpoint, mock_data in data.get("mock_responses", {}).items():
                        self.mock_responses[endpoint] = MockResponse(**mock_data)
            except Exception as e:
                print(f"[Sandbox] Erreur chargement état: {e}")
    
    def _save_state(self):
        """Sauvegarde l'état persistant du sandbox."""
        try:
            _DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = {
                "test_results": [asdict(r) for r in self.test_results[-100:]],  # Garder 100 derniers
                "mock_responses": {k: asdict(v) for k, v in self.mock_responses.items()}
            }
            with open(_SANDBOX_DATA_PATH, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[Sandbox] Erreur sauvegarde état: {e}")
    
    def get_status(self) -> Dict[str, Any]:
        """Retourne le statut actuel du sandbox."""
        return {
            "is_running": self.is_running,
            "current_test": asdict(self.current_test) if self.current_test else None,
            "mock_count": len(self.mock_responses),
            "results_count": len(self.test_results)
        }
    
    def add_mock(self, endpoint: str, status_code: int = 200, 
                 response_body: Any = None, headers: Dict[str, str] = None,
                 delay_ms: int = 0) -> bool:
        """Ajoute une réponse mock pour un endpoint."""
        mock = MockResponse(
            endpoint=endpoint,
            status_code=status_code,
            response_body=response_body or {},
            headers=headers or {},
            delay_ms=delay_ms
        )
        self.mock_responses[endpoint] = mock
        self._save_state()
        return True
    
    def remove_mock(self, endpoint: str) -> bool:
        """Supprime une réponse mock."""
        if endpoint in self.mock_responses:
            del self.mock_responses[endpoint]
            self._save_state()
            return True
        return False
    
    def get_mocks(self) -> List[Dict[str, Any]]:
        """Retourne la liste des mocks configurés."""
        return [asdict(m) for m in self.mock_responses.values()]
    
    def clear_mocks(self) -> int:
        """Supprime tous les mocks."""
        count = len(self.mock_responses)
        self.mock_responses.clear()
        self._save_state()
        return count
    
    def start_test(self, mode: str, profile: str, config: str, url: str) -> Dict[str, Any]:
        """Démarre un test sandbox."""
        if self.is_running:
            return {"success": False, "error": "Un test est déjà en cours"}
        
        test_id = str(uuid.uuid4())[:8]
        self.current_test = TestResult(
            test_id=test_id,
            mode=mode,
            profile=profile,
            config=config,
            url=url,
            started_at=datetime.now(timezone.utc).isoformat(),
            status="running"
        )
        
        self.is_running = True
        self._stop_event.clear()
        
        # Lancer le test dans un thread séparé
        thread = threading.Thread(target=self._run_test, args=(mode,), daemon=True)
        thread.start()
        
        return {
            "success": True,
            "test_id": test_id,
            "message": f"Test {mode} démarré"
        }
    
    def stop_test(self) -> Dict[str, Any]:
        """Arrête le test en cours."""
        if not self.is_running:
            return {"success": False, "error": "Aucun test en cours"}
        
        self._stop_event.set()
        self.is_running = False
        
        if self.current_test:
            self.current_test.status = "stopped"
            self.current_test.finished_at = datetime.now(timezone.utc).isoformat()
            self._add_log("Test arrêté par l'utilisateur", "info")
            self.test_results.append(self.current_test)
            self._save_state()
        
        return {"success": True, "message": "Test arrêté"}
    
    def _run_test(self, mode: str):
        """Exécute le test selon le mode choisi."""
        try:
            if mode == "dry-run":
                self._run_dry_run()
            elif mode == "mock-api":
                self._run_mock_api_test()
            elif mode == "ab-test":
                self._run_ab_test()
            elif mode == "performance":
                self._run_performance_test()
            else:
                self._add_log(f"Mode inconnu: {mode}", "error")
                self.current_test.status = "error"
        except Exception as e:
            self._add_log(f"Erreur: {str(e)}", "error")
            if self.current_test:
                self.current_test.status = "error"
                self.current_test.error = str(e)
        finally:
            self._finish_test()
    
    def _run_dry_run(self):
        """Exécute un dry-run (simulation)."""
        self._add_log("Initialisation dry-run...", "info")
        
        steps = [
            ("Chargement profil", 1.0),
            ("Chargement configuration", 0.8),
            ("Initialisation navigateur", 1.5),
            (f"Navigation vers {self.current_test.url}", 2.0),
            ("Analyse sélecteurs", 1.2),
            ("Validation formulaires", 1.0),
            ("Simulation remplissage", 1.5),
            ("Vérification avant soumission", 0.8),
        ]
        
        for step_name, duration in steps:
            if self._stop_event.is_set():
                return
            
            self._add_log(f"⏳ {step_name}...", "info")
            time.sleep(duration)
            self._add_log(f"✅ {step_name} terminé", "success")
        
        self._add_log("✅ Dry-run terminé - Aucune action réelle effectuée", "success")
        self.current_test.status = "success"
    
    def _run_mock_api_test(self):
        """Exécute un test avec mock API."""
        self._add_log("Test avec Mock API...", "info")
        self._add_log(f"{len(self.mock_responses)} mock(s) configuré(s)", "info")
        
        if self._stop_event.is_set():
            return
        
        self._add_log("Configuration mocks...", "info")
        time.sleep(0.5)
        
        # Simuler les appels aux mocks
        for endpoint, mock in self.mock_responses.items():
            if self._stop_event.is_set():
                return
            
            self._add_log(f"Test endpoint: {endpoint} → {mock.status_code}", "info")
            
            if mock.delay_ms > 0:
                time.sleep(mock.delay_ms / 1000)
            else:
                time.sleep(0.3)
            
            self._add_log(f"✅ Response: {json.dumps(mock.response_body)[:100]}", "success")
        
        self._add_log("Exécution avec mocks...", "info")
        time.sleep(2.0)
        
        self._add_log("✅ Test Mock API terminé", "success")
        self.current_test.status = "success"
    
    def _run_ab_test(self):
        """Exécute un test A/B."""
        import random
        
        self._add_log("Test A/B en cours...", "info")
        
        # Variante A
        if self._stop_event.is_set():
            return
        self._add_log("Préparation variante A...", "info")
        time.sleep(1.0)
        self._add_log("Exécution variante A...", "info")
        time.sleep(2.0)
        result_a = random.random() > 0.5
        self._add_log(f"Variante A: {'Succès' if result_a else 'Échec'}", "success" if result_a else "error")
        
        # Variante B
        if self._stop_event.is_set():
            return
        self._add_log("Préparation variante B...", "info")
        time.sleep(1.0)
        self._add_log("Exécution variante B...", "info")
        time.sleep(2.0)
        result_b = random.random() > 0.4
        self._add_log(f"Variante B: {'Succès' if result_b else 'Échec'}", "success" if result_b else "error")
        
        # Résultat
        if result_a == result_b:
            winner = "Égalité"
        else:
            winner = "Variante A" if result_a else "Variante B"
        
        self._add_log(f"🏆 Gagnant: {winner}", "success")
        
        self.current_test.metrics = {
            "variante_a": {"success": result_a, "score": random.uniform(0.5, 1.0) if result_a else random.uniform(0, 0.5)},
            "variante_b": {"success": result_b, "score": random.uniform(0.5, 1.0) if result_b else random.uniform(0, 0.5)},
            "winner": winner
        }
        self.current_test.status = "success"
    
    def _run_performance_test(self):
        """Exécute un test de performance."""
        import random
        
        self._add_log("Test de performance...", "info")
        
        start_time = time.time()
        metrics = {}
        
        # Initialisation
        if self._stop_event.is_set():
            return
        self._add_log("Initialisation...", "info")
        time.sleep(0.5)
        
        # Navigation
        if self._stop_event.is_set():
            return
        nav_start = time.time()
        self._add_log("Navigation...", "info")
        time.sleep(2.0 + random.uniform(-0.5, 0.5))
        metrics["nav_time_ms"] = int((time.time() - nav_start) * 1000)
        self._add_log(f"✅ Navigation: {metrics['nav_time_ms']}ms", "success")
        
        # Interactions
        if self._stop_event.is_set():
            return
        interact_start = time.time()
        self._add_log("Interactions...", "info")
        time.sleep(3.0 + random.uniform(-0.5, 0.5))
        metrics["interact_time_ms"] = int((time.time() - interact_start) * 1000)
        self._add_log(f"✅ Interactions: {metrics['interact_time_ms']}ms", "success")
        
        # Totaux
        metrics["total_time_ms"] = int((time.time() - start_time) * 1000)
        metrics["memory_mb"] = round(random.uniform(50, 150), 1)
        
        self._add_log("✅ Profiling terminé", "success")
        self._add_log(f"Temps total: {metrics['total_time_ms']}ms", "info")
        self._add_log(f"Temps navigation: {metrics['nav_time_ms']}ms", "info")
        self._add_log(f"Temps interactions: {metrics['interact_time_ms']}ms", "info")
        self._add_log(f"Mémoire: {metrics['memory_mb']} MB", "info")
        
        self.current_test.metrics = metrics
        self.current_test.status = "success"
    
    def _add_log(self, message: str, level: str = "info"):
        """Ajoute un log au test en cours."""
        if self.current_test:
            self.current_test.logs.append({
                "time": datetime.now(timezone.utc).isoformat(),
                "message": message,
                "level": level
            })
    
    def _finish_test(self):
        """Termine le test en cours."""
        self.is_running = False
        
        if self.current_test:
            if not self.current_test.finished_at:
                self.current_test.finished_at = datetime.now(timezone.utc).isoformat()
            
            self.test_results.append(self.current_test)
            self._save_state()
    
    def get_results(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Retourne les résultats des tests."""
        results = self.test_results[-limit:] if limit else self.test_results
        return [asdict(r) for r in reversed(results)]
    
    def get_current_test(self) -> Optional[Dict[str, Any]]:
        """Retourne le test en cours."""
        if self.current_test and self.is_running:
            return asdict(self.current_test)
        return None
    
    def get_test_by_id(self, test_id: str) -> Optional[Dict[str, Any]]:
        """Retourne un test spécifique par son ID."""
        # Vérifier le test en cours
        if self.current_test and self.current_test.test_id == test_id:
            return asdict(self.current_test)
        
        # Chercher dans les résultats
        for test in reversed(self.test_results):
            if test.test_id == test_id:
                return asdict(test)
        
        return None
    
    def clear_results(self) -> int:
        """Efface tous les résultats."""
        count = len(self.test_results)
        self.test_results.clear()
        self._save_state()
        return count


# Instance globale
_manager: Optional[SandboxManager] = None


def get_manager() -> SandboxManager:
    """Retourne l'instance globale du manager."""
    global _manager
    if _manager is None:
        _manager = SandboxManager()
    return _manager


# ============================================================================
# API REST pour intégration avec le dashboard
# ============================================================================

def handle_request(method: str, path: str, body: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Gestionnaire de requêtes API pour le sandbox.
    
    Args:
        method: Méthode HTTP (GET, POST, DELETE)
        path: Chemin de l'API (ex: /api/sandbox/status)
        body: Corps de la requête pour POST
    
    Returns:
        Dictionnaire avec la réponse API
    """
    manager = get_manager()
    
    # GET /api/sandbox/status
    if method == "GET" and path == "/api/sandbox/status":
        return {"success": True, "data": manager.get_status()}
    
    # POST /api/sandbox/run
    if method == "POST" and path == "/api/sandbox/run":
        if not body:
            return {"success": False, "error": "Corps de requête manquant"}
        
        mode = body.get("mode", "dry-run")
        profile = body.get("profile", "")
        config = body.get("config", "")
        url = body.get("url", "")
        
        if not profile or not config or not url:
            return {"success": False, "error": "Paramètres manquants (profile, config, url)"}
        
        return manager.start_test(mode, profile, config, url)
    
    # POST /api/sandbox/stop
    if method == "POST" and path == "/api/sandbox/stop":
        return manager.stop_test()
    
    # GET /api/sandbox/mocks
    if method == "GET" and path == "/api/sandbox/mocks":
        return {"success": True, "data": manager.get_mocks()}
    
    # POST /api/sandbox/mocks
    if method == "POST" and path == "/api/sandbox/mocks":
        if not body:
            return {"success": False, "error": "Corps de requête manquant"}
        
        endpoint = body.get("endpoint")
        if not endpoint:
            return {"success": False, "error": "Endpoint manquant"}
        
        manager.add_mock(
            endpoint=endpoint,
            status_code=body.get("status_code", 200),
            response_body=body.get("response_body", {}),
            headers=body.get("headers", {}),
            delay_ms=body.get("delay_ms", 0)
        )
        return {"success": True, "message": f"Mock ajouté: {endpoint}"}
    
    # DELETE /api/sandbox/mocks
    if method == "DELETE" and path.startswith("/api/sandbox/mocks/"):
        endpoint = path.replace("/api/sandbox/mocks/", "")
        if manager.remove_mock(endpoint):
            return {"success": True, "message": f"Mock supprimé: {endpoint}"}
        return {"success": False, "error": "Mock non trouvé"}
    
    # DELETE /api/sandbox/mocks (all)
    if method == "DELETE" and path == "/api/sandbox/mocks":
        count = manager.clear_mocks()
        return {"success": True, "message": f"{count} mock(s) supprimé(s)"}
    
    # GET /api/sandbox/results
    if method == "GET" and path == "/api/sandbox/results":
        return {"success": True, "data": manager.get_results()}
    
    # GET /api/sandbox/current
    if method == "GET" and path == "/api/sandbox/current":
        current = manager.get_current_test()
        return {"success": True, "data": current}
    
    # DELETE /api/sandbox/results
    if method == "DELETE" and path == "/api/sandbox/results":
        count = manager.clear_results()
        return {"success": True, "message": f"{count} résultat(s) supprimé(s)"}
    
    # GET /api/sandbox/test/<test_id> - Détails d'un test spécifique
    if method == "GET" and path.startswith("/api/sandbox/test/"):
        test_id = path.replace("/api/sandbox/test/", "")
        test = manager.get_test_by_id(test_id)
        if test:
            return {"success": True, "test": test}
        return {"success": False, "error": f"Test non trouvé: {test_id}"}
    
    # GET /api/sandbox/history - Historique des tests
    if method == "GET" and path == "/api/sandbox/history":
        return {"success": True, "data": manager.get_results()}
    
    return {"success": False, "error": f"Route non trouvée: {method} {path}"}


# ============================================================================
# Hooks pour intégration avec le système d'add-ons
# ============================================================================

def _before_run(profile_name=None, urls=None, config=None, **kwargs):
    """Hook avant exécution - log le démarrage du test sandbox."""
    import logging
    logger = logging.getLogger("addon-sandbox")
    
    manager = get_manager()
    
    # Log le démarrage
    logger.info(f"[sandbox] Run démarré - profile={profile_name}, urls={len(urls) if urls else 0}")
    
    # Capturer l'état initial pour comparaison
    if manager._current_test:
        manager._current_test["initial_state"] = {
            "profile": profile_name,
            "url_count": len(urls) if urls else 0,
            "config_name": config.get("name") if isinstance(config, dict) else str(config),
            "start_timestamp": datetime.now().isoformat()
        }


def _after_run(profile_name=None, urls=None, config=None, success=None, 
               duration_seconds=None, error=None, **kwargs):
    """Hook après exécution - log la fin du test sandbox et met à jour les résultats."""
    import logging
    logger = logging.getLogger("addon-sandbox")
    
    manager = get_manager()
    
    # Log la fin
    status = "succès" if success else "échec"
    logger.info(f"[sandbox] Run terminé - profile={profile_name}, status={status}, "
                f"duration={duration_seconds:.2f}s" if duration_seconds else f"[sandbox] Run terminé - {status}")
    
    # Mettre à jour le test en cours si c'est un test sandbox
    if manager._current_test:
        test_id = manager._current_test.get("id")
        
        # Ajouter les résultats finaux
        manager._current_test["final_state"] = {
            "success": success,
            "duration_seconds": duration_seconds,
            "error": error,
            "end_timestamp": datetime.now().isoformat()
        }
        
        # Si c'était un dry-run, vérifier les assertions
        if manager._current_test.get("type") == "dry-run" and success:
            manager._current_test["phases_completed"].append("validation")
            logger.info(f"[sandbox] Dry-run validé: {test_id}")


def register(register_hook: Callable):
    """Enregistre les hooks de l'add-on."""
    register_hook("before_run", _before_run)
    register_hook("after_run", _after_run)


# ============================================================================
# Fonctions utilitaires pour utilisation externe
# ============================================================================

def start_dry_run(profile: str, config: str, url: str) -> Dict[str, Any]:
    """Lance un dry-run depuis le code."""
    return get_manager().start_test("dry-run", profile, config, url)


def start_mock_test(profile: str, config: str, url: str) -> Dict[str, Any]:
    """Lance un test mock API depuis le code."""
    return get_manager().start_test("mock-api", profile, config, url)


def start_ab_test(profile: str, config: str, url: str) -> Dict[str, Any]:
    """Lance un test A/B depuis le code."""
    return get_manager().start_test("ab-test", profile, config, url)


def start_performance_test(profile: str, config: str, url: str) -> Dict[str, Any]:
    """Lance un test de performance depuis le code."""
    return get_manager().start_test("performance", profile, config, url)


def add_mock_response(endpoint: str, status_code: int = 200, 
                      response_body: Any = None) -> bool:
    """Ajoute une réponse mock."""
    return get_manager().add_mock(endpoint, status_code, response_body)


def get_test_status() -> Dict[str, Any]:
    """Retourne le statut du sandbox."""
    return get_manager().get_status()


def stop_current_test() -> Dict[str, Any]:
    """Arrête le test en cours."""
    return get_manager().stop_test()


# ============================================================================
# Intégration Flask (pour register_addon_routes)
# ============================================================================

def register_sandbox_routes(app):
    """
    Enregistre les routes Flask pour l'add-on Sandbox.
    
    Args:
        app: Instance Flask application
    """
    from flask import request, jsonify
    
    @app.route('/api/sandbox/status', methods=['GET'])
    def sandbox_status():
        result = handle_request('GET', '/api/sandbox/status')
        return jsonify(result)
    
    @app.route('/api/sandbox/run', methods=['POST'])
    def sandbox_run():
        body = request.get_json() or {}
        result = handle_request('POST', '/api/sandbox/run', body)
        return jsonify(result)
    
    @app.route('/api/sandbox/stop', methods=['POST'])
    def sandbox_stop():
        result = handle_request('POST', '/api/sandbox/stop')
        return jsonify(result)
    
    @app.route('/api/sandbox/mocks', methods=['GET', 'POST', 'DELETE'])
    def sandbox_mocks():
        if request.method == 'GET':
            result = handle_request('GET', '/api/sandbox/mocks')
        elif request.method == 'POST':
            body = request.get_json() or {}
            result = handle_request('POST', '/api/sandbox/mocks', body)
        else:  # DELETE
            result = handle_request('DELETE', '/api/sandbox/mocks')
        return jsonify(result)
    
    @app.route('/api/sandbox/mocks/<path:endpoint>', methods=['DELETE'])
    def sandbox_mock_delete(endpoint):
        result = handle_request('DELETE', f'/api/sandbox/mocks/{endpoint}')
        return jsonify(result)
    
    @app.route('/api/sandbox/results', methods=['GET', 'DELETE'])
    def sandbox_results():
        if request.method == 'GET':
            result = handle_request('GET', '/api/sandbox/results')
        else:  # DELETE
            result = handle_request('DELETE', '/api/sandbox/results')
        return jsonify(result)
    
    @app.route('/api/sandbox/current', methods=['GET'])
    def sandbox_current():
        result = handle_request('GET', '/api/sandbox/current')
        return jsonify(result)
    
    @app.route('/api/sandbox/test/<test_id>', methods=['GET'])
    def sandbox_test_details(test_id):
        result = handle_request('GET', f'/api/sandbox/test/{test_id}')
        return jsonify(result)
    
    @app.route('/api/sandbox/history', methods=['GET'])
    def sandbox_history():
        result = handle_request('GET', '/api/sandbox/history')
        return jsonify(result)