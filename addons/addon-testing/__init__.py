#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Testing : Suite de tests et QA pour Camoufox Optimizer.

Fonctionnalités:
- Test runner (unit/integration/E2E)
- Coverage reporting
- Performance testing
- Mocking & stubbing
- Test reports
"""

import json
import subprocess
import sys
import time
import threading
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_testing_config.json"
_TESTS_DIR = _BASE_DIR / "tests"
_REPORTS_DIR = _DATA_DIR / "test_reports"
_COVERAGE_FILE = _BASE_DIR / ".coverage"
_logger = setup_logger("addon-testing")

# Configuration par défaut
_config: Dict[str, Any] = {
    "test_timeout_seconds": 300,
    "benchmark_iterations": 10,
    "performance_test_iterations": 10,
    "output_truncation_chars": 5000,
    "coverage_enabled": True,
    "parallel_tests": False,
    "max_parallel_workers": 4
}


def _load_testing_config():
    """Charge la configuration depuis le fichier JSON."""
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception as e:
            import logging
            logging.getLogger("addon-testing").warning(f"Erreur chargement config: {e}")


# Charger la config au démarrage
_load_testing_config()

# État des tests
_test_state: Dict[str, Any] = {
    "running": False,
    "current_suite": None,
    "last_run": None,
    "results": []
}
_lock = threading.Lock()


@dataclass
class TestResult:
    """Résultat d'un test."""
    test_id: str
    suite: str
    name: str
    status: str  # passed, failed, skipped, error
    duration_ms: float
    message: str = ""
    traceback: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class TestSuiteResult:
    """Résultat d'une suite de tests."""
    suite_id: str
    suite_name: str
    started_at: str
    finished_at: Optional[str] = None
    status: str = "running"
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    errors: int = 0
    duration_ms: float = 0
    tests: List[TestResult] = field(default_factory=list)
    coverage: Optional[Dict] = None


# ============================================================================
# Test Runner
# ============================================================================

def discover_tests() -> Dict[str, Any]:
    """
    Découvre tous les tests disponibles.
    """
    tests = {
        "unit": [],
        "integration": [],
        "e2e": []
    }
    
    if _TESTS_DIR.exists():
        for test_file in _TESTS_DIR.glob("test_*.py"):
            test_type = "unit"
            if "integration" in test_file.name:
                test_type = "integration"
            elif "e2e" in test_file.name:
                test_type = "e2e"
            
            tests[test_type].append({
                "file": test_file.name,
                "path": str(test_file),
                "type": test_type
            })
    
    return {
        "success": True,
        "tests": tests,
        "total": sum(len(v) for v in tests.values())
    }


def run_tests(
    suite: str = "all",
    pattern: str = "test_*.py",
    verbose: bool = True,
    coverage: bool = False,
    timeout: int = 300
) -> Dict[str, Any]:
    """
    Lance une suite de tests.
    
    Args:
        suite: Type de suite (all, unit, integration, e2e)
        pattern: Pattern des fichiers de test
        verbose: Mode verbeux
        coverage: Activer la couverture de code
        timeout: Timeout en secondes
    """
    global _test_state
    
    with _lock:
        if _test_state["running"]:
            return {"success": False, "error": "Tests déjà en cours"}
        _test_state["running"] = True
        _test_state["current_suite"] = suite
    
    suite_id = f"suite_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    suite_result = TestSuiteResult(
        suite_id=suite_id,
        suite_name=suite,
        started_at=datetime.now().isoformat()
    )
    
    try:
        # Construire la commande
        cmd = [sys.executable, "-m", "unittest", "discover"]
        cmd.extend(["-s", str(_TESTS_DIR)])
        cmd.extend(["-p", pattern])
        
        if verbose:
            cmd.append("-v")
        
        if coverage:
            cmd = [sys.executable, "-m", "coverage", "run", "-m", "unittest", "discover"]
            cmd.extend(["-s", str(_TESTS_DIR)])
            cmd.extend(["-p", pattern])
        
        # Lancer les tests
        start_time = time.time()
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(_BASE_DIR)
        )
        
        duration = (time.time() - start_time) * 1000
        
        # Parser les résultats
        output = result.stdout + result.stderr
        suite_result.duration_ms = duration
        suite_result.finished_at = datetime.now().isoformat()
        
        # Analyser la sortie
        if "OK" in output:
            suite_result.status = "passed"
        elif "FAILED" in output:
            suite_result.status = "failed"
        else:
            suite_result.status = "error" if result.returncode != 0 else "passed"
        
        # Extraire les compteurs
        import re
        
        # Chercher "Ran X tests"
        ran_match = re.search(r"Ran (\d+) tests?", output)
        if ran_match:
            suite_result.total = int(ran_match.group(1))
        
        # Chercher "failures=X"
        fail_match = re.search(r"failures=(\d+)", output)
        if fail_match:
            suite_result.failed = int(fail_match.group(1))
        
        # Chercher "errors=X"
        error_match = re.search(r"errors=(\d+)", output)
        if error_match:
            suite_result.errors = int(error_match.group(1))
        
        # Chercher "skipped=X"
        skip_match = re.search(r"skipped=(\d+)", output)
        if skip_match:
            suite_result.skipped = int(skip_match.group(1))
        
        suite_result.passed = suite_result.total - suite_result.failed - suite_result.errors - suite_result.skipped
        
        # Récupérer la couverture si activée
        if coverage:
            cov_result = get_coverage_report()
            suite_result.coverage = cov_result.get("data")
        
        # Sauvegarder le rapport
        _save_report(suite_result)
        
        with _lock:
            _test_state["last_run"] = asdict(suite_result)
            _test_state["results"].append(asdict(suite_result))
        
        return {
            "success": True,
            "result": asdict(suite_result),
            "output": output[:5000]  # Limiter la taille
        }
    
    except subprocess.TimeoutExpired:
        suite_result.status = "timeout"
        suite_result.finished_at = datetime.now().isoformat()
        return {"success": False, "error": "Tests timeout", "result": asdict(suite_result)}
    
    except Exception as e:
        suite_result.status = "error"
        suite_result.finished_at = datetime.now().isoformat()
        return {"success": False, "error": str(e), "result": asdict(suite_result)}
    
    finally:
        with _lock:
            _test_state["running"] = False
            _test_state["current_suite"] = None


def run_single_test(test_path: str) -> Dict[str, Any]:
    """
    Lance un seul test.
    """
    try:
        start_time = time.time()
        
        result = subprocess.run(
            [sys.executable, "-m", "unittest", test_path],
            capture_output=True,
            text=True,
            timeout=60,
            cwd=str(_BASE_DIR)
        )
        
        duration = (time.time() - start_time) * 1000
        
        return {
            "success": result.returncode == 0,
            "test": test_path,
            "duration_ms": duration,
            "output": result.stdout + result.stderr,
            "status": "passed" if result.returncode == 0 else "failed"
        }
    
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================================
# Coverage
# ============================================================================

def get_coverage_report() -> Dict[str, Any]:
    """
    Génère un rapport de couverture de code.
    """
    try:
        # Lancer coverage report
        result = subprocess.run(
            [sys.executable, "-m", "coverage", "report", "-m", "--format=json"],
            capture_output=True,
            text=True,
            cwd=str(_BASE_DIR)
        )
        
        if result.returncode == 0:
            # Parser le JSON
            try:
                data = json.loads(result.stdout)
                return {
                    "success": True,
                    "data": {
                        "total_coverage": data.get("totals", {}).get("percent_covered", 0),
                        "covered_lines": data.get("totals", {}).get("covered_lines", 0),
                        "missing_lines": data.get("totals", {}).get("missing_lines", 0),
                        "files": len(data.get("files", {}))
                    }
                }
            except json.JSONDecodeError:
                pass
        
        # Fallback: format texte
        result = subprocess.run(
            [sys.executable, "-m", "coverage", "report"],
            capture_output=True,
            text=True,
            cwd=str(_BASE_DIR)
        )
        
        return {
            "success": True,
            "data": {
                "report": result.stdout
            }
        }
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_coverage_html() -> Dict[str, Any]:
    """
    Génère un rapport HTML de couverture.
    """
    html_dir = _REPORTS_DIR / "coverage_html"
    
    try:
        result = subprocess.run(
            [sys.executable, "-m", "coverage", "html", "-d", str(html_dir)],
            capture_output=True,
            text=True,
            cwd=str(_BASE_DIR)
        )
        
        if result.returncode == 0:
            return {
                "success": True,
                "path": str(html_dir / "index.html")
            }
        
        return {"success": False, "error": result.stderr}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


# ============================================================================
# Performance Testing
# ============================================================================

def run_performance_test(
    iterations: int = 10,
    target_function: str = None,
    timeout_per_iteration: int = 30
) -> Dict[str, Any]:
    """
    Lance un test de performance.
    """
    results = []
    
    for i in range(iterations):
        start = time.time()
        
        # Simuler un test de performance
        # En production, ceci appellerait la vraie fonction
        time.sleep(0.1)  # Simulation
        
        duration = (time.time() - start) * 1000
        results.append(duration)
    
    # Calculer les statistiques
    avg = sum(results) / len(results)
    min_val = min(results)
    max_val = max(results)
    
    # Calcul de l'écart-type
    variance = sum((x - avg) ** 2 for x in results) / len(results)
    std_dev = variance ** 0.5
    
    return {
        "success": True,
        "iterations": iterations,
        "results_ms": results,
        "statistics": {
            "average_ms": round(avg, 2),
            "min_ms": round(min_val, 2),
            "max_ms": round(max_val, 2),
            "std_dev_ms": round(std_dev, 2),
            "p95_ms": round(sorted(results)[int(len(results) * 0.95)], 2) if len(results) >= 20 else None
        }
    }


def benchmark(func_name: str, args: List = None, kwargs: Dict = None, iterations: int = 100) -> Dict[str, Any]:
    """
    Benchmark une fonction spécifique.
    
    func_name peut être:
    - Un nom simple (cherche dans les modules du projet)
    - Un chemin complet (ex: "src.injection_engine.fill_field")
    - Un module:fonction (ex: "json:dumps")
    """
    import importlib
    import sys
    
    args = args or []
    kwargs = kwargs or {}
    
    # Essayer de résoudre la fonction
    func = None
    module_name = None
    function_name = func_name
    
    # Format module:fonction
    if ":" in func_name:
        module_name, function_name = func_name.rsplit(":", 1)
    # Format module.fonction
    elif "." in func_name:
        parts = func_name.rsplit(".", 1)
        module_name, function_name = parts[0], parts[1]
    
    try:
        if module_name:
            # Ajouter src au path si nécessaire
            src_path = str(Path(__file__).parent.parent.parent / "src")
            if src_path not in sys.path:
                sys.path.insert(0, src_path)
            
            # Importer le module
            module = importlib.import_module(module_name)
            func = getattr(module, function_name)
        else:
            # Chercher dans les builtins ou modules communs
            import builtins
            if hasattr(builtins, function_name):
                func = getattr(builtins, function_name)
            else:
                return {
                    "success": False,
                    "error": f"Fonction non trouvée: {func_name}",
                    "hint": "Utilisez le format 'module:fonction' ou 'module.fonction'"
                }
    except ImportError as e:
        return {
            "success": False,
            "error": f"Module non trouvé: {module_name}",
            "details": str(e)
        }
    except AttributeError as e:
        return {
            "success": False,
            "error": f"Fonction '{function_name}' non trouvée dans '{module_name}'",
            "details": str(e)
        }
    
    # Exécuter le benchmark
    results = []
    errors = []
    
    for i in range(iterations):
        start = time.time()
        try:
            func(*args, **kwargs)
            duration_ms = (time.time() - start) * 1000
            results.append(duration_ms)
        except Exception as e:
            errors.append({"iteration": i, "error": str(e)})
            if len(errors) >= 10:  # Arrêter après 10 erreurs
                break
    
    if not results:
        return {
            "success": False,
            "function": func_name,
            "error": "Aucune exécution réussie",
            "errors": errors
        }
    
    # Statistiques
    avg = sum(results) / len(results)
    min_val = min(results)
    max_val = max(results)
    variance = sum((x - avg) ** 2 for x in results) / len(results)
    std_dev = variance ** 0.5
    
    return {
        "success": True,
        "function": func_name,
        "iterations": len(results),
        "failed_iterations": len(errors),
        "results_ms": results[:20] if len(results) > 20 else results,  # Limiter pour le JSON
        "statistics": {
            "average_ms": round(avg, 4),
            "min_ms": round(min_val, 4),
            "max_ms": round(max_val, 4),
            "std_dev_ms": round(std_dev, 4),
            "median_ms": round(sorted(results)[len(results) // 2], 4),
            "p95_ms": round(sorted(results)[int(len(results) * 0.95)], 4) if len(results) >= 20 else None,
            "p99_ms": round(sorted(results)[int(len(results) * 0.99)], 4) if len(results) >= 100 else None
        },
        "errors": errors[:5] if errors else []  # Limiter les erreurs affichées
    }


# ============================================================================
# Test Reports
# ============================================================================

def _save_report(suite_result: TestSuiteResult):
    """Sauvegarde un rapport de test."""
    _REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    
    report_path = _REPORTS_DIR / f"{suite_result.suite_id}.json"
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(asdict(suite_result), f, indent=2, ensure_ascii=False)


def get_test_reports(limit: int = 20) -> List[Dict]:
    """Récupère les rapports de tests."""
    reports = []
    
    if _REPORTS_DIR.exists():
        for f in sorted(_REPORTS_DIR.glob("suite_*.json"), reverse=True)[:limit]:
            try:
                with open(f, "r", encoding="utf-8") as file:
                    reports.append(json.load(file))
            except Exception:
                pass
    
    return reports


def get_test_trends(days: int = 30) -> Dict[str, Any]:
    """
    Analyse les tendances des tests sur une période.
    """
    reports = get_test_reports(limit=100)
    
    if not reports:
        return {"success": False, "error": "Aucun rapport disponible"}
    
    # Calculer les tendances
    total_runs = len(reports)
    passed_runs = sum(1 for r in reports if r.get("status") == "passed")
    
    avg_duration = sum(r.get("duration_ms", 0) for r in reports) / total_runs if total_runs else 0
    avg_pass_rate = passed_runs / total_runs if total_runs else 0
    
    return {
        "success": True,
        "period_days": days,
        "total_runs": total_runs,
        "passed_runs": passed_runs,
        "failed_runs": total_runs - passed_runs,
        "pass_rate": round(avg_pass_rate * 100, 2),
        "average_duration_ms": round(avg_duration, 2)
    }


# ============================================================================
# Status
# ============================================================================

def get_test_status() -> Dict[str, Any]:
    """Retourne le statut des tests."""
    return {
        "running": _test_state.get("running", False),
        "current_suite": _test_state.get("current_suite"),
        "last_run": _test_state.get("last_run"),
        "total_results": len(_test_state.get("results", []))
    }


def stop_tests() -> Dict[str, Any]:
    """Arrête les tests en cours."""
    # Note: En production, ceci tuerait le processus de test
    with _lock:
        _test_state["running"] = False
    return {"success": True, "message": "Stop signal sent"}


# ============================================================================
# Hooks
# ============================================================================

def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _REPORTS_DIR.mkdir(parents=True, exist_ok=True)


# Export
__all__ = [
    "discover_tests",
    "run_tests",
    "run_single_test",
    "get_coverage_report",
    "get_coverage_html",
    "run_performance_test",
    "benchmark",
    "get_test_reports",
    "get_test_trends",
    "get_test_status",
    "stop_tests",
    "register"
]
