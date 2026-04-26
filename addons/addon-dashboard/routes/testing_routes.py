import json
from urllib.parse import urlparse, parse_qs
from ..__init__ import _send_json_response, _load_addon_module

def handle_testing_request(self, method, path_part, params, body, client_ip):
    if method == "GET":
        if path_part == "/api/testing/status":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_test_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "running": False})
            return True

        elif path_part == "/api/testing/discover":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.discover_tests())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "tests": {}})
            return True

        elif path_part == "/api/testing/reports":
            try:
                testing_module = _load_addon_module("addon-testing")
                limit = int(params.get("limit", [20])[0])
                _send_json_response(self, {"reports": testing_module.get_test_reports(limit)})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "reports": []})
            return True

        elif path_part == "/api/testing/trends":
            try:
                testing_module = _load_addon_module("addon-testing")
                days = int(params.get("days", [30])[0])
                _send_json_response(self, testing_module.get_test_trends(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

        elif path_part == "/api/testing/coverage":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_coverage_report())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

    elif method == "POST":
        if path_part == "/api/testing/run":
            try:
                testing_module = _load_addon_module("addon-testing")
                suite = body.get("suite", "all") if body else "all"
                pattern = body.get("pattern", "test_*.py") if body else "test_*.py"
                verbose = body.get("verbose", True) if body else True
                coverage = body.get("coverage", False) if body else False
                timeout = body.get("timeout", 300) if body else 300
                _send_json_response(self, testing_module.run_tests(
                    suite=suite, pattern=pattern, verbose=verbose,
                    coverage=coverage, timeout=timeout
                ))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

        elif path_part == "/api/testing/run-single":
            try:
                testing_module = _load_addon_module("addon-testing")
                test_path = body.get("test_path") if body else None
                if not test_path:
                    _send_json_response(self, {"error": "test_path required", "success": False}, 400)
                    return True
                _send_json_response(self, testing_module.run_single_test(test_path))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

        elif path_part == "/api/testing/stop":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.stop_tests())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

        elif path_part == "/api/testing/benchmark":
            try:
                testing_module = _load_addon_module("addon-testing")
                func_name = body.get("func_name") if body else None
                iterations = body.get("iterations", 100) if body else 100
                args = body.get("args", []) if body else []
                kwargs = body.get("kwargs", {}) if body else {}
                if not func_name:
                    _send_json_response(self, {"error": "func_name required", "success": False}, 400)
                    return True
                _send_json_response(self, testing_module.benchmark(func_name, args, kwargs, iterations))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

        elif path_part == "/api/testing/coverage-html":
            try:
                testing_module = _load_addon_module("addon-testing")
                _send_json_response(self, testing_module.get_coverage_html())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
            return True

    return False
