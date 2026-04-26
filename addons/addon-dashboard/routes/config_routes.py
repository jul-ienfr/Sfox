import json
from urllib.parse import unquote

def handle_config_request(self, method, path_part, params, body, client_ip):
    """
    Handle config-related API routes to reduce the size of the main router.
    Returns True if the request was handled, False otherwise.
    """
    # Imports paresseux pour éviter les imports circulaires
    from ..__init__ import (
        _send_json_response,
        _handle_get_configs,
        _handle_get_config,
        _validate_config,
        _create_config,
        _duplicate_config,
        _merge_configs,
        _delete_config,
        _handle_save_config
    )

    if method == "GET":
        if path_part == "/api/configs":
            _handle_get_configs(self)
            return True
        elif path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            _handle_get_config(self, config_name)
            return True

    elif method == "POST":
        if path_part == "/api/config/validate":
            content = body.get("content") if body else None
            if not content:
                _send_json_response(self, {"error": "No content"}, 400)
                return True
            valid, errors = _validate_config(content)
            _send_json_response(self, {"valid": valid, "errors": errors})
            return True

        elif path_part == "/api/config/create":
            name = body.get("name") if body else None
            content = body.get("content") if body else {}
            if not name:
                _send_json_response(self, {"error": "Name required"}, 400)
                return True
            _send_json_response(self, _create_config(name, content))
            return True

        elif path_part == "/api/config/duplicate":
            source = body.get("source") if body else None
            target = body.get("target") if body else None
            if not source or not target:
                _send_json_response(self, {"error": "Source and target required"}, 400)
                return True
            _send_json_response(self, _duplicate_config(source, target))
            return True

        elif path_part == "/api/config/merge":
            config1 = body.get("config1", {}) if body else {}
            config2 = body.get("config2", {}) if body else {}
            if not config1 and not config2:
                _send_json_response(self, {"error": "At least one config required"}, 400)
                return True

            try:
                merged = _merge_configs(config1, config2)
                _send_json_response(self, {
                    "success": True,
                    "merged_config": merged,
                    "sources_used": {
                        "config1_keys": list(config1.keys()),
                        "config2_keys": list(config2.keys())
                    }
                })
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
            return True

    elif method == "DELETE":
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            create_backup = body.get("create_backup", True) if body else True

            result = _delete_config(config_name, create_backup)
            if "error" in result:
                _send_json_response(self, result, 404)
            else:
                _send_json_response(self, {"status": "deleted", "name": config_name})
            return True

    elif method == "PUT":
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            _handle_save_config(self, config_name, body)
            return True

    return False
