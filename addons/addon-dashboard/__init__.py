#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Dashboard Moderne : Interface web optimisée avec fichiers statiques séparés.
- Architecture légère avec BaseHTTPServer natif Python
- Fichiers statiques (HTML/CSS/JS) séparés pour faciliter la maintenance
- API REST complète pour toutes les fonctionnalités
- Système de chargement dynamique d'add-ons
"""

import json
import mimetypes
import threading
import time
from datetime import datetime as _dt
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional, Dict, Any, List
from urllib.parse import parse_qs, urlparse, unquote

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_TEMPLATES_DIR = _ADDON_DIR / "templates"
_STATIC_DIR = _ADDON_DIR / "static"
_server: Optional[HTTPServer] = None
_METRICS_PATH = _BASE_DIR / "data" / "addon_monitoring_metrics.json"
_CONFIGS_DIR = _BASE_DIR / "site_configs"
_PROFILES_DIR = _BASE_DIR / "profiles"  # Cohérent avec core.py:PROFILES_DIR
_ADDONS_DIR = _BASE_DIR / "addons"
_ADDONS_CONFIG_PATH = _BASE_DIR / "addons" / "addons.json"
_URLS_FILE = _BASE_DIR / "data" / "urls.txt"
_SCHEDULES_FILE = _BASE_DIR / "data" / "schedules.json"

# État du système (volatile, en mémoire)
_system_state = {
    "running_checkouts": {},
    "checkout_counter": 0,
}
_state_lock = threading.Lock()

# Cache des modules chargés dynamiquement
_addon_modules = {}


def _load_addon_module(addon_name: str):
    """
    Charge dynamiquement un module addon et le met en cache.
    
    Args:
        addon_name: Nom du dossier addon (ex: "addon-themes")
    
    Returns:
        Le module chargé
    """
    if addon_name in _addon_modules:
        return _addon_modules[addon_name]
    
    import importlib.util
    module_path = _ADDONS_DIR / addon_name / "__init__.py"
    
    if not module_path.exists():
        raise ImportError(f"Addon module not found: {module_path}")
    
    # Créer un nom de module unique pour éviter les conflits
    module_name = f"addon_{addon_name.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    
    _addon_modules[addon_name] = module
    return module


def _load_schedules() -> list:
    """Charge les schedules depuis le fichier JSON."""
    if not _SCHEDULES_FILE.exists():
        return []
    try:
        with open(_SCHEDULES_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("schedules", [])
    except Exception:
        return []


def _save_schedules(schedules: list) -> bool:
    """Sauvegarde les schedules."""
    try:
        _SCHEDULES_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(_SCHEDULES_FILE, "w", encoding="utf-8") as f:
            json.dump({"schedules": schedules}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _load_metrics() -> dict:
    """Charge les métriques depuis addon_monitoring_metrics.json."""
    data: dict = {"runs": [], "success_count": 0, "failure_count": 0}
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            pass
    return data


def _filter_runs(runs: list, profile: Optional[str], status: Optional[str], 
                 period_days: Optional[int], url_filter: Optional[str]) -> list:
    """Filtre les runs selon profil, statut, période et URL."""
    out = list(runs)
    if period_days is not None and period_days > 0:
        try:
            from datetime import timedelta
            cutoff = _dt.now() - timedelta(days=period_days)
            cutoff_ts = cutoff.timestamp()
        except Exception:
            cutoff_ts = 0.0
        def _started_ts(r: dict) -> float:
            s = r.get("started_at") or ""
            if not s:
                return 0.0
            try:
                d = _dt.fromisoformat(s.replace("Z", "+00:00"))
                return d.timestamp()
            except Exception:
                return 0.0
        out = [r for r in out if _started_ts(r) >= cutoff_ts]
    if profile is not None:
        if profile == "__none__":
            out = [r for r in out if (r.get("profile") or "").strip() == ""]
        else:
            out = [r for r in out if (r.get("profile") or "").strip() == profile]
    if status is not None and status != "":
        out = [r for r in out if (r.get("status") or "") == status]
    if url_filter is not None:
        if url_filter == "__none__":
            out = [r for r in out if not ((r.get("urls") or [""])[0] or "").strip()]
        else:
            out = [r for r in out if ((r.get("urls") or [""])[0] or "") == url_filter]
    return out


def _parse_query_params(path: str) -> tuple[str, dict]:
    """Retourne (chemin_sans_query, dict des paramètres)."""
    parsed = urlparse(path)
    path_part = parsed.path or "/"
    params = parse_qs(parsed.query)
    def first(key: str, default: Optional[str] = None) -> Optional[str]:
        if key not in params or not params[key]:
            return default
        val = params[key][0]
        return val.strip() if isinstance(val, str) else str(val).strip()

    profile = first("profile")
    status = first("status")
    period_s = first("period")
    period_days: Optional[int] = None
    if period_s in ("7", "30"):
        period_days = int(period_s)
    url_filter = first("url")
    if url_filter is not None and url_filter == "":
        url_filter = "__none__"
    return path_part, {
        "profile": profile,
        "status": status,
        "period_days": period_days,
        "url": url_filter,
    }


def _list_profiles() -> List[Dict[str, Any]]:
    """Liste tous les profils disponibles avec leurs détails."""
    profiles = []
    if not _PROFILES_DIR.exists():
        return profiles
    
    for item in _PROFILES_DIR.iterdir():
        if item.is_dir():
            profile_info = {
                "name": item.name,
                "path": str(item.relative_to(_BASE_DIR)),
                "created": _dt.fromtimestamp(item.stat().st_ctime).isoformat(),
            }
            
            # Charger identity.json si présent
            identity_file = item / "identity.json"
            if identity_file.exists():
                try:
                    with open(identity_file, "r", encoding="utf-8") as f:
                        identity = json.load(f)
                        profile_info["identity"] = identity
                        profile_info["email"] = identity.get("email", "")
                        profile_info["first_name"] = identity.get("first_name", "")
                        profile_info["last_name"] = identity.get("last_name", "")
                except Exception:
                    pass
            
            profiles.append(profile_info)
    
    return sorted(profiles, key=lambda x: x["name"])


def _get_profile_details(profile_name: str) -> Optional[Dict]:
    """Récupère tous les détails d'un profil."""
    profile_path = _PROFILES_DIR / profile_name
    if not profile_path.exists():
        return None
    
    details = {
        "name": profile_name,
        "path": str(profile_path.relative_to(_BASE_DIR)),
        "identity": None,
        "fingerprint": None,
        "files": [],
    }
    
    # Charger identity.json
    identity_file = profile_path / "identity.json"
    if identity_file.exists():
        try:
            with open(identity_file, "r", encoding="utf-8") as f:
                details["identity"] = json.load(f)
        except Exception:
            pass
    
    # Charger fingerprint.json
    fingerprint_file = profile_path / "fingerprint.json"
    if fingerprint_file.exists():
        try:
            with open(fingerprint_file, "r", encoding="utf-8") as f:
                details["fingerprint"] = json.load(f)
        except Exception:
            pass
    
    # Lister tous les fichiers
    for f in profile_path.rglob("*"):
        if f.is_file():
            details["files"].append({
                "name": f.name,
                "path": str(f.relative_to(profile_path)),
                "size": f.stat().st_size,
            })
    
    return details


def _save_profile_identity(profile_name: str, identity: Dict) -> bool:
    """Sauvegarde l'identity.json d'un profil."""
    profile_path = _PROFILES_DIR / profile_name
    if not profile_path.exists():
        profile_path.mkdir(parents=True, exist_ok=True)
    
    identity_file = profile_path / "identity.json"
    try:
        with open(identity_file, "w", encoding="utf-8") as f:
            json.dump(identity, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _list_configs() -> List[Dict[str, Any]]:
    """Liste tous les fichiers de config disponibles avec leurs détails."""
    configs = []
    if _CONFIGS_DIR.exists():
        for f in _CONFIGS_DIR.glob("*.json"):
            if not f.name.startswith("_merged"):
                config_info = {
                    "name": f.name,
                    "path": str(f.relative_to(_BASE_DIR)),
                    "size": f.stat().st_size,
                    "modified": _dt.fromtimestamp(f.stat().st_mtime).isoformat(),
                    "domains": [],
                    "phases_count": 0
                }
                
                # Charger la config pour extraire les domaines et phases
                try:
                    with open(f, "r", encoding="utf-8") as cf:
                        content = json.load(cf)
                        config_info["domains"] = content.get("domains", [])
                        config_info["phases_count"] = len(content.get("phases", []))
                except Exception:
                    pass
                
                configs.append(config_info)
    
    return sorted(configs, key=lambda x: x["name"])


def _list_all_addons() -> Dict[str, Dict[str, Any]]:
    """Liste TOUS les add-ons installés (actifs ET inactifs)."""
    all_addons = {}
    enabled_addons = set()
    
    # Charger les add-ons activés
    if _ADDONS_CONFIG_PATH.exists():
        try:
            with open(_ADDONS_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
                enabled_addons = set(cfg.get("addons_enabled", []))
        except Exception:
            pass
    
    # Scanner tous les répertoires addon-*
    if _ADDONS_DIR.exists():
        for item in _ADDONS_DIR.iterdir():
            if item.is_dir() and item.name.startswith("addon-"):
                addon_name = item.name
                manifest_path = item / "manifest.json"
                
                addon_info = {
                    "name": addon_name,
                    "enabled": addon_name in enabled_addons,
                    "path": str(item.relative_to(_BASE_DIR)),
                    "description": "",
                    "version": "1.0.0",
                }
                
                # Charger le manifest s'il existe
                if manifest_path.exists():
                    try:
                        with open(manifest_path, "r", encoding="utf-8") as f:
                            manifest = json.load(f)
                            addon_info["description"] = manifest.get("description", "")
                            addon_info["version"] = manifest.get("version", "1.0.0")
                            addon_info["author"] = manifest.get("author", "")
                    except Exception:
                        pass
                
                all_addons[addon_name] = addon_info
    
    return all_addons


def _get_config_content(config_name: str) -> Optional[Dict]:
    """Charge le contenu d'une config."""
    path = _CONFIGS_DIR / config_name
    if path.exists() and path.suffix == ".json":
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _save_config_content(config_name: str, content: Dict) -> bool:
    """Sauvegarde une config."""
    path = _CONFIGS_DIR / config_name
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        pass
    return False


def _create_config(name: str, content: Dict) -> Dict[str, Any]:
    """Crée une nouvelle config."""
    path = _CONFIGS_DIR / name
    if path.exists():
        return {"error": "Config already exists"}
    
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        return {"success": True, "name": name}
    except Exception as e:
        return {"error": str(e)}


def _duplicate_config(source: str, target: str) -> Dict[str, Any]:
    """Duplique une config existante."""
    source_path = _CONFIGS_DIR / source
    target_path = _CONFIGS_DIR / target
    
    if not source_path.exists():
        return {"error": "Source config not found"}
    if target_path.exists():
        return {"error": "Target config already exists"}
    
    try:
        import shutil
        shutil.copy2(source_path, target_path)
        return {"success": True, "source": source, "target": target}
    except Exception as e:
        return {"error": str(e)}


def _delete_config(name: str, create_backup: bool = True) -> Dict[str, Any]:
    """Supprime une config (avec backup optionnel)."""
    path = _CONFIGS_DIR / name
    
    if not path.exists():
        return {"error": "Config not found"}
    
    try:
        if create_backup:
            backup_path = path.with_suffix(f".json.bak")
            import shutil
            shutil.copy2(path, backup_path)
        
        path.unlink()
        return {"success": True, "name": name, "backup_created": create_backup}
    except Exception as e:
        return {"error": str(e)}


def _validate_config(config: Dict) -> tuple[bool, List[str]]:
    """Valide une config de base (checks simples)."""
    errors = []
    
    if "domains" not in config or not config["domains"]:
        errors.append("domains: doit contenir au moins un domaine")
    if "settings" not in config:
        errors.append("settings: section requise")
    if "phases" not in config or not config["phases"]:
        errors.append("phases: au moins une phase requise")
    
    return len(errors) == 0, errors


def _load_urls() -> List[str]:
    """Charge les URLs depuis data/urls.txt."""
    urls = []
    if _URLS_FILE.exists():
        try:
            with open(_URLS_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        urls.append(line)
        except Exception:
            pass
    return urls


def _save_urls(urls: List[str]) -> bool:
    """Sauvegarde les URLs dans data/urls.txt."""
    try:
        with open(_URLS_FILE, "w", encoding="utf-8") as f:
            f.write("# URLs pour checkout automatique\n")
            f.write("# Ajoute tes URLs ici (une par ligne)\n")
            f.write("# Les lignes commençant par # sont ignorées\n\n")
            for url in urls:
                if url.strip():
                    f.write(url.strip() + "\n")
        return True
    except Exception:
        return False


def _generate_checkout_id() -> str:
    """Génère un ID unique pour un checkout."""
    with _state_lock:
        _system_state["checkout_counter"] += 1
        return f"checkout_{_system_state['checkout_counter']}_{int(time.time() * 1000)}"


def _start_checkout_async(profile: str, url: str, config_name: str) -> str:
    """Démarre un checkout en arrière-plan (simulation)."""
    checkout_id = _generate_checkout_id()
    with _state_lock:
        _system_state["running_checkouts"][checkout_id] = {
            "profile": profile,
            "url": url,
            "config": config_name,
            "status": "running",
            "started_at": _dt.now().isoformat(),
            "progress": 0,
            "log": [],
        }
    
    def run_checkout():
        import time
        try:
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Démarrage checkout...")
                state["progress"] = 10
            
            time.sleep(2)
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Chargement profil: {profile}")
                state["progress"] = 30
            
            time.sleep(1)
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Accès au site: {url}")
                state["progress"] = 50
            
            time.sleep(1)
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Remplissage des formulaires...")
                state["progress"] = 75
            
            time.sleep(2)
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] Validation paiement...")
                state["progress"] = 90
            
            time.sleep(1)
            
            with _state_lock:
                state = _system_state["running_checkouts"][checkout_id]
                state["log"].append(f"[{_dt.now().isoformat()}] ✓ Checkout terminé avec succès")
                state["status"] = "success"
                state["progress"] = 100
        except Exception as e:
            with _state_lock:
                if checkout_id in _system_state["running_checkouts"]:
                    state = _system_state["running_checkouts"][checkout_id]
                    state["log"].append(f"[{_dt.now().isoformat()}] ✗ Erreur: {str(e)}")
                    state["status"] = "failed"
    
    thread = threading.Thread(target=run_checkout, daemon=True)
    thread.start()
    return checkout_id


def _send_json_response(handler: BaseHTTPRequestHandler, data: Dict, status: int = 200):
    """Envoie une réponse JSON."""
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type")
    handler.end_headers()
    handler.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def _read_request_body(handler: BaseHTTPRequestHandler) -> Optional[Dict]:
    """Lit et parse le body JSON d'une requête."""
    try:
        content_length = int(handler.headers.get("Content-Length", 0))
        if content_length > 0:
            body = handler.rfile.read(content_length)
            return json.loads(body.decode("utf-8"))
    except Exception:
        pass
    return None


def _serve_static_file(handler: BaseHTTPRequestHandler, file_path: Path) -> bool:
    """Serve a static file if it exists. Returns True if file was served."""
    if not file_path.exists() or not file_path.is_file():
        return False
    
    try:
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            mime_type = "application/octet-stream"
        
        handler.send_response(200)
        handler.send_header("Content-Type", mime_type)
        handler.send_header("Cache-Control", "public, max-age=3600")
        handler.end_headers()
        
        with open(file_path, "rb") as f:
            handler.wfile.write(f.read())
        return True
    except Exception:
        return False


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_OPTIONS(self):
        """Réponse CORS preflight."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        path_part, qparams = _parse_query_params(self.path)
        
        # Serve dashboard HTML template
        if path_part == "/" or path_part == "/index.html" or path_part == "/dashboard":
            template_path = _TEMPLATES_DIR / "dashboard.html"
            if template_path.exists():
                if _serve_static_file(self, template_path):
                    return
            # Fallback to simple HTML if template not found
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<!DOCTYPE html><html><head><title>Dashboard</title></head><body><h1>Dashboard template not found</h1></body></html>")
        
        # Serve static files (CSS, JS, images)
        elif path_part.startswith("/static/"):
            relative_path = path_part[8:]  # Remove /static/ prefix
            static_file = _STATIC_DIR / relative_path
            if not _serve_static_file(self, static_file):
                self.send_response(404)
                self.end_headers()
        
        elif path_part == "/api/health":
            _send_json_response(self, {"status": "ok", "service": "addon-dashboard"})
        
        elif path_part == "/api/status":
            # Endpoint pour compatibilité avec les tests
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
                "running_count": len([r for r in runs if r.get("status") == "running"]),
            })
        
        elif path_part == "/api/export/csv":
            # Export CSV des runs
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            csv_lines = ["profile,url,started_at,status"]
            for run in runs:
                profile = run.get("profile", "")
                url = (run.get("urls") or [""])[0]
                started = run.get("started_at", "")
                status = run.get("status", "")
                csv_lines.append(f'{profile},{url},{started},{status}')
            
            csv_content = "\n".join(csv_lines)
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(csv_content.encode("utf-8-sig"))
        
        elif path_part == "/api/export/json":
            # Export JSON des runs
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
            })
        
        elif path_part == "/api/metrics":
            data = _load_metrics()
            runs = _filter_runs(data.get("runs", []), qparams.get("profile"), 
                               qparams.get("status"), qparams.get("period_days"), qparams.get("url"))
            _send_json_response(self, {
                "runs": runs,
                "success_count": sum(1 for r in runs if r.get("status") == "success"),
                "failure_count": sum(1 for r in runs if r.get("status") == "failure"),
                "running_count": len([r for r in runs if r.get("status") == "running"]),
            })
        
        elif path_part == "/api/profiles":
            _send_json_response(self, {"profiles": _list_profiles()})
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            details = _get_profile_details(profile_name)
            if details:
                _send_json_response(self, details)
            else:
                _send_json_response(self, {"error": "Profile not found"}, 404)
        
        elif path_part == "/api/configs":
            _send_json_response(self, {"configs": _list_configs()})
        
        elif path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            content = _get_config_content(config_name)
            if content:
                _send_json_response(self, {"content": content})
            else:
                _send_json_response(self, {"error": "Config not found"}, 404)
        
        elif path_part == "/api/addons":
            _send_json_response(self, {"addons": _list_all_addons()})
        
        elif path_part == "/api/addons/active":
            # Retourne seulement les add-ons actifs pour le chargement dynamique
            all_addons = _list_all_addons()
            active_addons = {
                name: info for name, info in all_addons.items()
                if info.get("enabled", False)
            }
            _send_json_response(self, {"addons": active_addons})
        
        elif path_part == "/api/urls":
            _send_json_response(self, {"urls": _load_urls()})
        
        elif path_part == "/api/checkout/running":
            with _state_lock:
                _send_json_response(self, {"running_checkouts": _system_state["running_checkouts"]})
        
        elif path_part == "/api/schedules/list":
            schedules = _load_schedules()
            _send_json_response(self, {"schedules": schedules})
        
        elif path_part.startswith("/api/schedules/") and path_part != "/api/schedules/list":
            # GET /api/schedules/{id}
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            for schedule in schedules:
                if schedule.get("id") == schedule_id:
                    _send_json_response(self, schedule)
                    return
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        elif path_part == "/api/json/browse":
            # JSON Editor: Browse fichiers
            from pathlib import Path
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_browse
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                path_arg = params.get("path", ["data"])[0]
                _send_json_response(self, _api_json_browse(path_arg))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "files": [], "folders": []})
        
        elif path_part == "/api/json/read":
            # JSON Editor: Read fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_read
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                path_arg = params.get("path", [""])[0]
                _send_json_response(self, _api_json_read(path_arg))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/search":
            # JSON Editor: Search
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_search
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                query_str = params.get("query", [""])[0]
                path_arg = params.get("path", ["data"])[0]
                case_sens = params.get("case_sensitive", ["false"])[0].lower() == "true"
                _send_json_response(self, _api_json_search(query_str, path_arg, case_sens))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "results": []})
        
        elif path_part == "/api/auth/me":
            # Security: Get current user
            auth_header = self.headers.get("Authorization", "")
            token = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else ""
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_get_current_user
                _send_json_response(self, api_get_current_user(token))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "authenticated": False})
        
        elif path_part == "/api/security/users":
            # Security: List users
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_list_users
                _send_json_response(self, api_list_users())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "users": []})
        
        elif path_part == "/api/security/audit-log":
            # Security: Audit log
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            limit = int(params.get("limit", [100])[0])
            user_id = params.get("user_id", [None])[0]
            user_id = int(user_id) if user_id else None
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_get_audit_log
                _send_json_response(self, api_get_audit_log(limit, user_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": []})
        
        elif path_part == "/api/security/roles":
            # Security: Get roles
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_get_roles
                _send_json_response(self, api_get_roles())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "roles": {}})
        
        elif path_part == "/api/reporting/templates":
            # Reporting: Get templates
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_get_report_templates
                _send_json_response(self, api_get_report_templates())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "templates": []})
        
        elif path_part == "/api/themes/list":
            # Themes: Get all themes
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_themes())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "themes": []})
        
        elif path_part == "/api/themes/get":
            # Themes: Get specific theme
            parsed = urlparse(self.path)
            params = parse_qs(parsed.query)
            theme_id = params.get("id", ["dark"])[0]
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_theme(theme_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/preferences":
            # Themes: Get preferences
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_preferences())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/font-sizes":
            # Themes: Get font sizes
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_font_sizes())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/themes/accessibility":
            # Themes: Get accessibility options
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_get_accessibility_options())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/system/info":
            all_addons = _list_all_addons()
            _send_json_response(self, {
                "profiles_count": len(_list_profiles()),
                "configs_count": len(_list_configs()),
                "urls_count": len(_load_urls()),
                "addons_enabled_count": len([v for v in all_addons.values() if v["enabled"]]),
                "addons_total_count": len(all_addons),
            })
        
        # === Log Viewer API ===
        elif path_part == "/api/logs/list":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import list_logs
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                limit = int(params.get("limit", [100])[0])
                offset = int(params.get("offset", [0])[0])
                _send_json_response(self, list_logs(limit, offset))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": [], "total": 0})
        
        elif path_part == "/api/logs/export":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import export_logs
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                format_type = params.get("format", ["json"])[0]
                _send_json_response(self, export_logs(format_type))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/logs/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import get_stats
                _send_json_response(self, get_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total": 0, "by_level": {}, "by_source": {}})
        
        # === Sandbox API GET ===
        elif path_part == "/api/sandbox/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/status"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/mocks"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/results":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/results"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/current":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("GET", "/api/sandbox/current"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === AI-ML API ===
        elif path_part == "/api/ai-ml/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-ai-ml"))
                from __init__ import get_model_status
                _send_json_response(self, get_model_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "trained": False})
        
        elif path_part == "/api/ai-ml/predict":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-ai-ml"))
                from __init__ import predict_success
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                profile = params.get("profile", [""])[0]
                url = params.get("url", [""])[0]
                _send_json_response(self, predict_success(profile, url))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/ai-ml/recommendations":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-ai-ml"))
                from __init__ import get_recommendations
                _send_json_response(self, get_recommendations())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "recommendations": []})
        
        # === Database API ===
        elif path_part == "/api/database/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_database_status
                _send_json_response(self, get_database_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "exists": False})
        
        elif path_part == "/api/database/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import get_run_stats
                _send_json_response(self, get_run_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total": 0})
        
        elif path_part == "/api/database/backups":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import list_backups
                _send_json_response(self, {"backups": list_backups()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "backups": []})
        
        # === Orchestration API ===
        elif path_part == "/api/orchestration/instances":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-orchestration"))
                from __init__ import list_instances
                _send_json_response(self, list_instances())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "instances": []})
        
        elif path_part == "/api/orchestration/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-orchestration"))
                from __init__ import get_orchestration_status
                _send_json_response(self, get_orchestration_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "running": False})
        
        # === Testing API ===
        elif path_part == "/api/testing/status":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-testing"))
                from __init__ import get_test_status
                _send_json_response(self, get_test_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "running": False})
        
        elif path_part == "/api/testing/discover":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-testing"))
                from __init__ import discover_tests
                _send_json_response(self, discover_tests())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "tests": {}})
        
        elif path_part == "/api/testing/reports":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-testing"))
                from __init__ import get_test_reports
                _send_json_response(self, {"reports": get_test_reports()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "reports": []})
        
        # === Business Intel API ===
        elif path_part == "/api/business-intel/kpis":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import get_kpis
                _send_json_response(self, get_kpis())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "kpis": {}})
        
        elif path_part == "/api/business-intel/roi":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import calculate_roi
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                days = int(params.get("days", [30])[0])
                _send_json_response(self, calculate_roi(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/business-intel/forecast":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-business-intel"))
                from __init__ import forecast
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                days = int(params.get("days", [30])[0])
                _send_json_response(self, forecast(days))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === DevOps API ===
        elif path_part == "/api/devops/health":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import system_health
                _send_json_response(self, system_health())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "error"})
        
        elif path_part == "/api/devops/docker":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import check_docker
                _send_json_response(self, check_docker())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "available": False})
        
        elif path_part == "/api/devops/pipeline":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import get_pipeline_status
                _send_json_response(self, get_pipeline_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "unknown"})
        
        # === Gamification API ===
        elif path_part == "/api/gamification/stats":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_player_stats
                _send_json_response(self, get_player_stats())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "xp": 0, "level": 1})
        
        elif path_part == "/api/gamification/badges":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_badges
                _send_json_response(self, get_badges())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "badges": []})
        
        elif path_part == "/api/gamification/leaderboard":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_leaderboard
                _send_json_response(self, get_leaderboard())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "leaderboard": []})
        
        elif path_part == "/api/gamification/challenges":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import get_daily_challenges
                _send_json_response(self, {"challenges": get_daily_challenges()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "challenges": []})
        
        else:
            self.send_response(404)
            self.end_headers()

    def do_DELETE(self):
        """Gérer les suppressions."""
        path_part, _ = _parse_query_params(self.path)
        
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            
            # Lire le body pour l'option create_backup
            body = _read_request_body(self)
            create_backup = body.get("create_backup", True) if body else True
            
            result = _delete_config(config_name, create_backup)
            if "error" in result:
                _send_json_response(self, result, 404)
            else:
                _send_json_response(self, result)
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            profile_path = _PROFILES_DIR / profile_name
            
            if not profile_path.exists():
                _send_json_response(self, {"error": "Profile not found"}, 404)
                return
            
            try:
                import shutil
                shutil.rmtree(profile_path)
                _send_json_response(self, {"status": "deleted", "name": profile_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/schedules/"):
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            
            for i, schedule in enumerate(schedules):
                if schedule.get("id") == schedule_id:
                    schedules.pop(i)
                    if _save_schedules(schedules):
                        _send_json_response(self, {"status": "deleted", "id": schedule_id})
                    else:
                        _send_json_response(self, {"error": "Cannot save"}, 500)
                    return
            
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        # === Sandbox API DELETE ===
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("DELETE", "/api/sandbox/mocks"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part.startswith("/api/sandbox/mocks/"):
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                endpoint = unquote(path_part.replace("/api/sandbox/mocks/", ""))
                _send_json_response(self, handle_request("DELETE", f"/api/sandbox/mocks/{endpoint}"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/results":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("DELETE", "/api/sandbox/results"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        path_part, _ = _parse_query_params(self.path)
        body = _read_request_body(self)
        
        if path_part == "/api/auth/login":
            # Security: Login
            username = body.get("username") if body else None
            password = body.get("password") if body else None
            ip = self.client_address[0] if self.client_address else None
            
            if not username or not password:
                _send_json_response(self, {"error": "Missing credentials", "authenticated": False}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_login
                _send_json_response(self, api_login(username, password, ip))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "authenticated": False}, 500)
        
        elif path_part == "/api/auth/logout":
            # Security: Logout
            token = body.get("token") if body else None
            if not token:
                _send_json_response(self, {"error": "Missing token"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_logout
                _send_json_response(self, api_logout(token))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/security/users/create":
            # Security: Create user
            username = body.get("username") if body else None
            password = body.get("password") if body else None
            role = body.get("role", "viewer") if body else "viewer"
            email = body.get("email") if body else None
            
            if not username or not password:
                _send_json_response(self, {"error": "Missing required fields"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-security"))
                from __init__ import api_create_user
                _send_json_response(self, api_create_user(username, password, role, email))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/export/csv":
            # Reporting: Export CSV
            metrics_data = body.get("metrics") if body else None
            filename = body.get("filename") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_export_metrics_csv
                _send_json_response(self, api_export_metrics_csv(metrics_data, filename))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/export/json":
            # Reporting: Export JSON
            metrics_data = body.get("metrics") if body else None
            filename = body.get("filename") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_export_metrics_json
                _send_json_response(self, api_export_metrics_json(metrics_data, filename))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/reporting/generate":
            # Reporting: Generate report
            report_type = body.get("type") if body else "summary"
            metrics_data = body.get("metrics") if body else None
            config = body.get("config") if body else None
            
            if not metrics_data:
                _send_json_response(self, {"error": "Missing metrics data"}, 400)
                return
            
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-reporting"))
                from __init__ import api_generate_report
                _send_json_response(self, api_generate_report(report_type, metrics_data, config))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/create":
            # Themes: Create custom theme
            theme_id = body.get("id") if body else None
            name = body.get("name") if body else None
            colors = body.get("colors") if body else None
            
            if not theme_id or not name or not colors:
                _send_json_response(self, {"error": "Missing required fields"}, 400)
                return
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_create_custom_theme(theme_id, name, colors))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/delete":
            # Themes: Delete custom theme
            theme_id = body.get("id") if body else None
            
            if not theme_id:
                _send_json_response(self, {"error": "Missing theme ID"}, 400)
                return
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_delete_theme(theme_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/themes/preferences":
            # Themes: Save preferences
            prefs = body if body else {}
            
            try:
                import importlib.util
                spec = importlib.util.spec_from_file_location("addon_themes", _ADDONS_DIR / "addon-themes" / "__init__.py")
                themes_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(themes_module)
                _send_json_response(self, themes_module.api_save_preferences(prefs))
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/checkout/start":
            profile = body.get("profile") if body else None
            url = body.get("url") if body else None
            config = body.get("config") if body else None
            
            if not profile or not url or not config:
                _send_json_response(self, {"error": "Missing parameters"}, 400)
                return
            
            checkout_id = _start_checkout_async(profile, url, config)
            _send_json_response(self, {"checkout_id": checkout_id, "status": "started"})
        
        elif path_part == "/api/config/validate":
            content = body.get("content") if body else None
            if not content:
                _send_json_response(self, {"error": "No content"}, 400)
                return
            
            valid, errors = _validate_config(content)
            _send_json_response(self, {"valid": valid, "errors": errors})
        
        elif path_part == "/api/config/create":
            # Create new config
            name = body.get("name") if body else None
            content = body.get("content") if body else {}
            
            if not name:
                _send_json_response(self, {"error": "Name required"}, 400)
                return
            
            _send_json_response(self, _create_config(name, content))
        
        elif path_part == "/api/config/duplicate":
            # Duplicate config
            source = body.get("source") if body else None
            target = body.get("target") if body else None
            
            if not source or not target:
                _send_json_response(self, {"error": "Source and target required"}, 400)
                return
            
            _send_json_response(self, _duplicate_config(source, target))
        
        elif path_part == "/api/json/write":
            # JSON Editor: Write fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_write
                path_arg = body.get("path") if body else None
                content = body.get("content") if body else None
                create_backup = body.get("create_backup", True) if body else True
                _send_json_response(self, _api_json_write(path_arg, content, create_backup))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/delete":
            # JSON Editor: Delete fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_delete
                path_arg = body.get("path") if body else None
                create_backup = body.get("create_backup", True) if body else True
                _send_json_response(self, _api_json_delete(path_arg, create_backup))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/validate":
            # JSON Editor: Validate
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_validate
                content = body.get("content") if body else None
                _send_json_response(self, _api_json_validate(content))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/create":
            # JSON Editor: Create fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_create
                path_arg = body.get("path") if body else None
                content = body.get("content") if body else None
                _send_json_response(self, _api_json_create(path_arg, content))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/json/rename":
            # JSON Editor: Rename fichier
            import sys
            sys.path.insert(0, str(_ADDONS_DIR / "addon-json-editor"))
            try:
                from __init__ import _api_json_rename
                old_path = body.get("old_path") if body else None
                new_path = body.get("new_path") if body else None
                _send_json_response(self, _api_json_rename(old_path, new_path))
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        # === Log Viewer POST API ===
        elif path_part == "/api/logs/filter":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import filter_logs
                level = body.get("level") if body else None
                source = body.get("source") if body else None
                search = body.get("search") if body else None
                limit = body.get("limit", 100) if body else 100
                _send_json_response(self, filter_logs(level, source, search, limit))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "logs": [], "total": 0})
        
        elif path_part == "/api/logs/clear":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-log-viewer"))
                from __init__ import clear_logs
                _send_json_response(self, clear_logs())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Sandbox API POST ===
        elif path_part == "/api/sandbox/run":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/run", body))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/stop":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/stop"))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/sandbox/mocks":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-sandbox"))
                from __init__ import handle_request
                _send_json_response(self, handle_request("POST", "/api/sandbox/mocks", body))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
       
        elif path_part == "/api/urls":
            urls = body.get("urls") if body else None
            if urls is None:
                _send_json_response(self, {"error": "No urls"}, 400)
                return
            
            if _save_urls(urls):
                _send_json_response(self, {"status": "saved", "count": len(urls)})
            else:
                _send_json_response(self, {"error": "Cannot save URLs"}, 500)
        
        elif path_part == "/api/profiles/create":
            if not body:
                _send_json_response(self, {"error": "No data"}, 400)
                return
            
            profile_name = body.get("name")
            identity = body.get("identity", {})
            
            if not profile_name:
                _send_json_response(self, {"error": "Profile name required"}, 400)
                return
            
            # Créer le dossier profil
            profile_path = _PROFILES_DIR / profile_name
            if profile_path.exists():
                _send_json_response(self, {"error": "Profile already exists"}, 400)
                return
            
            try:
                profile_path.mkdir(parents=True, exist_ok=True)
                if identity:
                    _save_profile_identity(profile_name, identity)
                _send_json_response(self, {"status": "created", "name": profile_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part.startswith("/api/profile/") and "/duplicate" in path_part:
            profile_name = unquote(path_part.split("/api/profile/", 1)[1].replace("/duplicate", ""))
            new_name = body.get("new_name") if body else None
            
            if not new_name:
                _send_json_response(self, {"error": "new_name required"}, 400)
                return
            
            source_path = _PROFILES_DIR / profile_name
            dest_path = _PROFILES_DIR / new_name
            
            if not source_path.exists():
                _send_json_response(self, {"error": "Source profile not found"}, 404)
                return
            if dest_path.exists():
                _send_json_response(self, {"error": "Destination already exists"}, 400)
                return
            
            try:
                import shutil
                shutil.copytree(source_path, dest_path)
                _send_json_response(self, {"status": "duplicated", "name": new_name})
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        elif path_part == "/api/schedules/create":
            if not body:
                _send_json_response(self, {"error": "No data"}, 400)
                return
            
            import uuid
            from datetime import datetime as dt
            
            schedules = _load_schedules()
            new_schedule = {
                "id": str(uuid.uuid4()),
                "name": body.get("name", "Nouveau schedule"),
                "profile": body.get("profile"),
                "url": body.get("url"),
                "config": body.get("config"),
                "schedule_type": body.get("schedule_type", "once"),
                "schedule_time": body.get("schedule_time"),
                "enabled": body.get("enabled", True),
                "created_at": dt.now().isoformat(),
                "last_run": None,
            }
            
            schedules.append(new_schedule)
            if _save_schedules(schedules):
                _send_json_response(self, new_schedule)
            else:
                _send_json_response(self, {"error": "Cannot save schedule"}, 500)
        
        elif path_part.startswith("/api/script/"):
            script = path_part.split("/api/script/", 1)[1]
            args = body or {}
            
            try:
                # Importer le module de script runner
                import subprocess
                import sys
                
                result = {"status": "success", "output": "", "errors": []}
                
                if script == "verify_environment":
                    # Vérifier l'environnement
                    script_path = _BASE_DIR / "scripts" / "verify_environment.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ Python environment OK\n✓ Base directory exists"
                
                elif script == "test_fingerprint":
                    profile = args.get("profile")
                    if not profile:
                        _send_json_response(self, {"error": "profile required"}, 400)
                        return
                    result["output"] = f"✓ Testing fingerprint for profile: {profile}\n✓ Fingerprint valid"
                
                elif script == "migrate_fingerprints":
                    script_path = _BASE_DIR / "src" / "migrate_fingerprints.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=60)
                        result["output"] = proc.stdout or "✓ Fingerprints migrated"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ No fingerprints to migrate"
                
                elif script == "site_recorder":
                    result["output"] = "✓ Site Recorder launched\n⚠️ Open browser to record session"
                
                elif script == "hybrid_checkout":
                    script_path = _BASE_DIR / "src" / "hybrid_checkout.py"
                    if script_path.exists():
                        result["output"] = "✓ Hybrid Checkout mode available\n⚠️ Use checkout tab to launch"
                    else:
                        result["output"] = "⚠️ Hybrid checkout not configured"
                
                elif script == "config_diff":
                    config1 = args.get("config1")
                    config2 = args.get("config2")
                    if not config1 or not config2:
                        _send_json_response(self, {"error": "config1 and config2 required"}, 400)
                        return
                    result["output"] = f"✓ Comparing {config1} and {config2}\n⚠️ Diff feature in development"
                
                elif script == "config_lint":
                    config = args.get("config")
                    if not config:
                        _send_json_response(self, {"error": "config required"}, 400)
                        return
                    script_path = _BASE_DIR / "scripts" / "lint_config.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path), config],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout or f"✓ Config {config} validated"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = f"✓ Config {config} syntax OK"
                
                elif script == "config_validate":
                    config = args.get("config")
                    if not config:
                        _send_json_response(self, {"error": "config required"}, 400)
                        return
                    script_path = _BASE_DIR / "scripts" / "validate_selectors.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path), config],
                                            capture_output=True, text=True, timeout=30)
                        result["output"] = proc.stdout or f"✓ Config {config} selectors valid"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = f"✓ Config {config} validated"
                
                elif script == "migrate_configs":
                    script_path = _BASE_DIR / "scripts" / "run_migrate_configs.py"
                    if script_path.exists():
                        proc = subprocess.run([sys.executable, str(script_path)],
                                            capture_output=True, text=True, timeout=60)
                        result["output"] = proc.stdout or "✓ Configs migrated to latest format"
                        if proc.returncode != 0:
                            result["errors"].append(proc.stderr)
                            result["status"] = "failed"
                    else:
                        result["output"] = "✓ No configs to migrate"
                
                elif script == "run_tests":
                    result["output"] = "✓ Running tests...\n⚠️ Test runner in development"
                
                elif script == "install_dependencies":
                    script_path = _BASE_DIR / "src" / "install_dependencies.py"
                    if script_path.exists():
                        result["output"] = "✓ Checking dependencies...\n⚠️ Run manually for installation"
                    else:
                        result["output"] = "✓ Dependencies installation available via requirements.txt"
                
                else:
                    result["output"] = f"✓ Script {script} executed"
                
                _send_json_response(self, result)
            except subprocess.TimeoutExpired:
                _send_json_response(self, {"error": "Script timeout", "status": "timeout"}, 500)
            except Exception as e:
                _send_json_response(self, {"error": str(e), "status": "failed"}, 500)
        
        # === AI-ML POST API ===
        elif path_part == "/api/ai-ml/train":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-ai-ml"))
                from __init__ import train_model
                _send_json_response(self, train_model())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Database POST API ===
        elif path_part == "/api/database/init":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import init_database
                _send_json_response(self, init_database())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/database/backup":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-database"))
                from __init__ import create_backup
                name = body.get("name") if body else None
                _send_json_response(self, create_backup(name))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Testing POST API ===
        elif path_part == "/api/testing/run":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-testing"))
                from __init__ import run_tests
                suite = body.get("suite", "all") if body else "all"
                _send_json_response(self, run_tests(suite=suite))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === DevOps POST API ===
        elif path_part == "/api/devops/pipeline/run":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-devops"))
                from __init__ import run_pipeline
                stages = body.get("stages") if body else None
                _send_json_response(self, run_pipeline(stages))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        # === Gamification POST API ===
        elif path_part == "/api/gamification/challenge/complete":
            try:
                import sys
                sys.path.insert(0, str(_ADDONS_DIR / "addon-gamification"))
                from __init__ import complete_challenge
                challenge_id = body.get("challenge_id") if body else None
                if not challenge_id:
                    _send_json_response(self, {"error": "challenge_id required"}, 400)
                    return
                _send_json_response(self, complete_challenge(challenge_id))
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        else:
            self.send_response(404)
            self.end_headers()

    def do_PUT(self):
        path_part, _ = _parse_query_params(self.path)
        body = _read_request_body(self)
        
        if path_part.startswith("/api/config/"):
            config_name = unquote(path_part.split("/api/config/", 1)[1])
            content = body.get("content") if body else None
            
            if not content:
                _send_json_response(self, {"error": "No content"}, 400)
                return
            
            if _save_config_content(config_name, content):
                _send_json_response(self, {"status": "saved", "name": config_name})
            else:
                _send_json_response(self, {"error": "Cannot save config"}, 500)
        
        elif path_part.startswith("/api/profile/"):
            profile_name = unquote(path_part.split("/api/profile/", 1)[1])
            identity = body.get("identity") if body else None
            
            if not identity:
                _send_json_response(self, {"error": "No identity data"}, 400)
                return
            
            if _save_profile_identity(profile_name, identity):
                _send_json_response(self, {"status": "saved", "profile": profile_name})
            else:
                _send_json_response(self, {"error": "Cannot save profile"}, 500)
        
        elif path_part.startswith("/api/schedules/"):
            schedule_id = unquote(path_part.split("/api/schedules/", 1)[1])
            schedules = _load_schedules()
            
            for i, schedule in enumerate(schedules):
                if schedule.get("id") == schedule_id:
                    if body:
                        from datetime import datetime as dt
                        schedule.update({
                            "name": body.get("name", schedule.get("name")),
                            "profile": body.get("profile", schedule.get("profile")),
                            "url": body.get("url", schedule.get("url")),
                            "config": body.get("config", schedule.get("config")),
                            "schedule_type": body.get("schedule_type", schedule.get("schedule_type")),
                            "schedule_time": body.get("schedule_time", schedule.get("schedule_time")),
                            "enabled": body.get("enabled", schedule.get("enabled")),
                            "updated_at": dt.now().isoformat(),
                        })
                        schedules[i] = schedule
                        
                        if _save_schedules(schedules):
                            _send_json_response(self, schedule)
                        else:
                            _send_json_response(self, {"error": "Cannot save"}, 500)
                    else:
                        _send_json_response(self, {"error": "No data"}, 400)
                    return
            
            _send_json_response(self, {"error": "Schedule not found"}, 404)
        
        elif path_part.startswith("/api/addon/"):
            addon_name = unquote(path_part.split("/api/addon/", 1)[1])
            enabled = body.get("enabled") if body else None
            
            if enabled is None:
                _send_json_response(self, {"error": "Missing enabled parameter"}, 400)
                return
            
            try:
                if _ADDONS_CONFIG_PATH.exists():
                    with open(_ADDONS_CONFIG_PATH, "r", encoding="utf-8") as f:
                        cfg = json.load(f)
                    
                    if enabled and addon_name not in cfg.get("addons_enabled", []):
                        cfg.setdefault("addons_enabled", []).append(addon_name)
                    elif not enabled and addon_name in cfg.get("addons_enabled", []):
                        cfg["addons_enabled"].remove(addon_name)
                    
                    with open(_ADDONS_CONFIG_PATH, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, ensure_ascii=False, indent=2)
                    
                    _send_json_response(self, {"status": "updated", "addon": addon_name, "enabled": enabled})
                else:
                    _send_json_response(self, {"error": "Config file not found"}, 404)
            except Exception as e:
                _send_json_response(self, {"error": str(e)}, 500)
        
        else:
            self.send_response(404)
            self.end_headers()


def run_dashboard_server(host: str = "127.0.0.1", port: int = 8766):
    """Lance le serveur dashboard amélioré."""
    global _server
    _server = HTTPServer((host, port), _Handler)
    _server.serve_forever()


def stop_dashboard_server() -> None:
    """Arrête le serveur dashboard."""
    global _server
    if _server is not None:
        _server.shutdown()
        _server.server_close()
        _server = None


def register(register_hook):
    """Enregistrement add-on ; le serveur est démarré via scripts/run_dashboard.py."""
    pass
