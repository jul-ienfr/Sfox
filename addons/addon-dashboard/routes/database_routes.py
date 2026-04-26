import sys
from ..__init__ import _send_json_response, _ADDONS_DIR

def handle_database_request(self, method, path_part, params, body, client_ip):
    """
    Délégation des requêtes pour /api/database
    Retourne True si la requête a été gérée, False sinon.
    """
    if method == "GET":
        if path_part == "/api/database/status":
            try:
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_database_status
                _send_json_response(self, get_database_status())
                return True
            except Exception as e:
                _send_json_response(self, {"error": str(e), "exists": False})
                return True

        elif path_part == "/api/database/stats":
            try:
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_run_stats
                _send_json_response(self, get_run_stats())
                return True
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total": 0})
                return True

        elif path_part == "/api/database/backups":
            try:
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import list_backups
                _send_json_response(self, {"backups": list_backups()})
                return True
            except Exception as e:
                _send_json_response(self, {"error": str(e), "backups": []})
                return True

    elif method == "POST":
        if path_part == "/api/database/init":
            try:
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import init_database
                _send_json_response(self, init_database())
                return True
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
                return True

        elif path_part == "/api/database/backup":
            try:
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import create_backup
                name = body.get("name") if body else None
                _send_json_response(self, create_backup(name))
                return True
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
                return True

    return False
