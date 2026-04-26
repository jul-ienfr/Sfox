"""
API Endpoints pour addon-proxy
Gestion des proxies, rotation et validation
"""

from datetime import datetime
import json
import threading
from pathlib import Path
from typing import Dict, List, Optional, Any

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_PROXY_LIST_PATH = _DATA_DIR / "proxies.json"
_logger = setup_logger("addon-proxy")

# Storage
_proxies: List[Dict] = []
_current_proxy_index: int = 0
_proxy_lock = threading.Lock()
_rotation_config = {
    'rotation_mode': 'sequential',
    'rotate_after': 10,
    'timeout': 10,
    'max_retries': 3,
    'auto_remove_dead': True,
    'enable_sticky_sessions': True
}


# ========== Core Functions (sans dépendance Flask) ==========

def _load_proxies() -> List[Dict]:
    """Charge les proxies depuis le fichier JSON."""
    data = load_json_file(_PROXY_LIST_PATH, {"proxies": []}, _logger)
    return data.get("proxies", []) if isinstance(data, dict) else data


def _save_proxies(proxies: List[Dict]) -> bool:
    """Sauvegarde les proxies dans le fichier JSON."""
    return save_json_file(_PROXY_LIST_PATH, {"proxies": proxies}, _logger)


def get_next_proxy() -> str:
    """Retourne le prochain proxy selon la stratégie de rotation.
    
    Returns:
        URL du proxy ou chaîne vide si aucun disponible
    """
    global _current_proxy_index
    
    proxies = _load_proxies()
    if not proxies:
        return ""
    
    # Filtrer les proxies actifs
    active_proxies = [p for p in proxies if p.get('status', 'unknown') != 'inactive']
    if not active_proxies:
        active_proxies = proxies  # Fallback sur tous si aucun actif
    
    if not active_proxies:
        return ""
    
    mode = _rotation_config.get('rotation_mode', 'sequential')

    with _proxy_lock:
        if mode == 'sequential':
            proxy = active_proxies[_current_proxy_index % len(active_proxies)]
            _current_proxy_index += 1
        elif mode == 'random':
            import random
            proxy = random.choice(active_proxies)
        elif mode == 'round-robin':
            proxy = min(active_proxies, key=lambda p: p.get('usage_count', 0))
        else:
            proxy = active_proxies[0]
    
    # Construire l'URL du proxy
    host = proxy.get('host', '')
    port = proxy.get('port', '')
    proxy_type = proxy.get('type', 'http')
    
    if not host or not port:
        return ""
    
    if proxy.get('auth'):
        return f"{proxy_type}://{proxy['auth']}@{host}:{port}"
    return f"{proxy_type}://{host}:{port}"


def add_proxy(host: str, port: int, proxy_type: str = "http", auth: str = None) -> Dict:
    """Ajouter un proxy."""
    proxies = _load_proxies()
    
    proxy = {
        'id': f"proxy_{len(proxies) + 1}",
        'host': host,
        'port': port,
        'type': proxy_type,
        'auth': auth,
        'status': 'unknown',
        'created_at': datetime.now().isoformat()
    }
    
    proxies.append(proxy)
    _save_proxies(proxies)
    
    return proxy


def remove_proxy(proxy_id: str) -> bool:
    """Supprimer un proxy."""
    proxies = _load_proxies()
    original_len = len(proxies)
    proxies = [p for p in proxies if p.get('id') != proxy_id]
    
    if len(proxies) < original_len:
        _save_proxies(proxies)
        return True
    return False


def list_proxies() -> List[Dict]:
    """Lister tous les proxies."""
    return _load_proxies()


def get_proxy_by_country(country_code: str, fallback: bool = True) -> str:
    """
    Get a proxy matching a specific country code.
    
    Args:
        country_code: ISO 3166-1 alpha-2 country code (e.g., 'FR', 'US', 'DE')
        fallback: If True, return any available proxy if no match found
        
    Returns:
        Proxy URL string or empty string if none available
    """
    proxies = _load_proxies()
    country_upper = country_code.upper()
    
    # Filter by country
    matching = [p for p in proxies 
                if p.get('country', '').upper() == country_upper 
                and p.get('status', 'unknown') != 'inactive']
    
    if matching:
        # Prefer active proxies
        active = [p for p in matching if p.get('status') == 'active']
        proxy = active[0] if active else matching[0]
        return _build_proxy_url(proxy)
    
    # Try partial match (country in name or tags)
    partial = [p for p in proxies 
               if country_upper in p.get('name', '').upper()
               or country_upper in str(p.get('tags', [])).upper()
               and p.get('status', 'unknown') != 'inactive']
    
    if partial:
        return _build_proxy_url(partial[0])
    
    # Fallback to any proxy
    if fallback:
        return get_next_proxy()
    
    return ""


def get_proxy_for_card(card_country: str, site_country: str = None) -> str:
    """
    Get optimal proxy for a card based on geo-matching.
    
    Priority:
    1. Match card issuing country
    2. Match site country (if different)
    3. Any available proxy
    
    Args:
        card_country: Country where card was issued (ISO alpha-2)
        site_country: Country of the site (optional)
        
    Returns:
        Proxy URL string
    """
    # Try card country first
    if card_country:
        proxy = get_proxy_by_country(card_country, fallback=False)
        if proxy:
            return proxy
    
    # Try site country
    if site_country and site_country != card_country:
        proxy = get_proxy_by_country(site_country, fallback=False)
        if proxy:
            return proxy
    
    # Fallback
    return get_next_proxy()


def list_countries() -> List[Dict[str, Any]]:
    """
    List all countries that have available proxies.
    
    Returns:
        List of {country: code, count: number, active: number}
    """
    proxies = _load_proxies()
    countries = {}
    
    for proxy in proxies:
        country = proxy.get('country', '').upper()
        if country:
            if country not in countries:
                countries[country] = {'total': 0, 'active': 0}
            countries[country]['total'] += 1
            if proxy.get('status') == 'active':
                countries[country]['active'] += 1
    
    return [
        {'country': code, 'total': data['total'], 'active': data['active']}
        for code, data in sorted(countries.items())
    ]


def add_proxy_with_country(
    host: str, 
    port: int, 
    country: str,
    proxy_type: str = "http", 
    auth: str = None,
    name: str = None
) -> Dict:
    """Add a proxy with country information."""
    proxies = _load_proxies()
    
    proxy = {
        'id': f"proxy_{len(proxies) + 1}",
        'host': host,
        'port': port,
        'type': proxy_type,
        'auth': auth,
        'country': country.upper(),
        'name': name or f"{country.upper()}_{host}",
        'status': 'unknown',
        'created_at': datetime.now().isoformat()
    }
    
    proxies.append(proxy)
    _save_proxies(proxies)
    
    return proxy


def _build_proxy_url(proxy: Dict) -> str:
    """Build proxy URL from proxy dict."""
    host = proxy.get('host', '')
    port = proxy.get('port', '')
    proxy_type = proxy.get('type', 'http')
    auth = proxy.get('auth', '')
    
    if not host or not port:
        return ""
    
    if auth:
        return f"{proxy_type}://{auth}@{host}:{port}"
    return f"{proxy_type}://{host}:{port}"


def validate_proxy(proxy: Dict, timeout: int = 10) -> Dict[str, Any]:
    """Valide un proxy en testant une connexion."""
    import urllib.request
    import urllib.error
    
    host = proxy.get('host', '')
    port = proxy.get('port', '')
    proxy_type = proxy.get('type', 'http')
    auth = proxy.get('auth', '')
    
    if not host or not port:
        return {"valid": False, "error": "Missing host or port"}
    
    if auth:
        proxy_url = f"{proxy_type}://{auth}@{host}:{port}"
    else:
        proxy_url = f"{proxy_type}://{host}:{port}"
    
    try:
        proxy_handler = urllib.request.ProxyHandler({
            'http': proxy_url,
            'https': proxy_url
        })
        opener = urllib.request.build_opener(proxy_handler)
        
        start_time = datetime.now()
        response = opener.open("http://httpbin.org/ip", timeout=timeout)
        elapsed = (datetime.now() - start_time).total_seconds()
        
        if response.status == 200:
            data = json.loads(response.read().decode())
            return {
                "valid": True,
                "response_time_ms": int(elapsed * 1000),
                "external_ip": data.get("origin", "unknown")
            }
        return {"valid": False, "error": f"HTTP {response.status}"}
    
    except urllib.error.URLError as e:
        return {"valid": False, "error": str(e.reason)}
    except Exception as e:
        return {"valid": False, "error": str(e)}


def validate_all_proxies(timeout: int = 10) -> Dict[str, Any]:
    """Valide tous les proxies et met à jour leur statut."""
    proxies = _load_proxies()
    results = {"total": len(proxies), "valid": 0, "invalid": 0, "details": []}
    
    for proxy in proxies:
        result = validate_proxy(proxy, timeout)
        proxy["status"] = "active" if result["valid"] else "inactive"
        proxy["last_check"] = datetime.now().isoformat()
        proxy["last_response_time"] = result.get("response_time_ms")
        
        if result["valid"]:
            results["valid"] += 1
        else:
            results["invalid"] += 1
        
        results["details"].append({
            "id": proxy.get("id"),
            "host": proxy.get("host"),
            **result
        })
    
    _save_proxies(proxies)
    return results


def get_proxy_for_playwright() -> Optional[Dict[str, str]]:
    """Retourne un proxy formaté pour Playwright browser.launch(proxy=...)."""
    proxy_url = get_next_proxy()
    if not proxy_url:
        return None
    
    return {"server": proxy_url}


def get_proxy_stats() -> Dict[str, Any]:
    """Retourne des statistiques sur les proxies."""
    proxies = _load_proxies()
    
    active = sum(1 for p in proxies if p.get('status') == 'active')
    inactive = sum(1 for p in proxies if p.get('status') == 'inactive')
    unknown = len(proxies) - active - inactive
    
    by_type = {}
    for p in proxies:
        ptype = p.get('type', 'http')
        by_type[ptype] = by_type.get(ptype, 0) + 1
    
    return {
        "total": len(proxies),
        "active": active,
        "inactive": inactive,
        "unknown": unknown,
        "by_type": by_type,
        "rotation_mode": _rotation_config.get("rotation_mode", "sequential"),
        "current_index": _current_proxy_index
    }


def import_proxies_from_text(text: str, proxy_type: str = "http") -> Dict[str, Any]:
    """Importe des proxies depuis un texte (un par ligne, format host:port ou host:port:user:pass)."""
    lines = text.strip().split("\n")
    imported = 0
    errors = []
    
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        
        parts = line.split(":")
        if len(parts) < 2:
            errors.append(f"Format invalide: {line}")
            continue
        
        try:
            host = parts[0]
            port = int(parts[1])
            auth = None
            if len(parts) >= 4:
                auth = f"{parts[2]}:{parts[3]}"
            
            add_proxy(host, port, proxy_type, auth)
            imported += 1
        except Exception as e:
            errors.append(f"Erreur {line}: {e}")
    
    return {"imported": imported, "errors": errors}


def _before_run(context=None, browser_options: Dict = None, **kwargs) -> None:
    """Hook appelé avant un run pour configurer le proxy dans les options du navigateur."""
    if browser_options is None:
        return
    
    proxy_config = get_proxy_for_playwright()
    if proxy_config:
        browser_options["proxy"] = proxy_config


def _build_proxy_url(proxy: Dict) -> str:
    """Construit l'URL d'un proxy à partir de son dict."""
    host = proxy.get('host', '')
    port = proxy.get('port', '')
    proxy_type = proxy.get('type', 'http')
    
    if not host or not port:
        return ""
    
    if proxy.get('auth'):
        return f"{proxy_type}://{proxy['auth']}@{host}:{port}"
    return f"{proxy_type}://{host}:{port}"


def _after_run(success: bool = False, proxy_url: str = None, **kwargs) -> None:
    """Hook appelé après un run pour mettre à jour les stats du proxy utilisé."""
    import logging
    logger = logging.getLogger("addon-proxy")
    
    if not proxy_url:
        return
    
    proxies = _load_proxies()
    updated = False
    
    for proxy in proxies:
        # Construire l'URL du proxy pour comparaison
        built_url = _build_proxy_url(proxy)
        
        # Vérifier si c'est le bon proxy (match exact ou partiel)
        if built_url and (proxy_url == built_url or proxy_url in built_url or 
                          f"{proxy.get('host')}:{proxy.get('port')}" in proxy_url):
            proxy["usage_count"] = proxy.get("usage_count", 0) + 1
            proxy["last_used"] = datetime.now().isoformat()
            if success:
                proxy["success_count"] = proxy.get("success_count", 0) + 1
            else:
                proxy["failure_count"] = proxy.get("failure_count", 0) + 1
            updated = True
            logger.debug(f"[proxy] Stats mises à jour pour {proxy.get('host')}:{proxy.get('port')} (success={success})")
            break
    
    if updated:
        _save_proxies(proxies)
    else:
        logger.debug(f"[proxy] Proxy non trouvé pour mise à jour: {proxy_url}")


def register(register_hook) -> None:
    """Enregistrement add-on."""
    if callable(register_hook):
        register_hook("before_run", _before_run)
        register_hook("after_run", _after_run)


# ========== Flask Routes (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    proxy_bp = Blueprint('proxy', __name__)

    @proxy_bp.route('/api/proxy/list', methods=['GET'])
    def api_list_proxies():
        return jsonify({'success': True, 'proxies': list_proxies(), 'count': len(list_proxies())})

    @proxy_bp.route('/api/proxy', methods=['POST'])
    def api_add_proxy():
        try:
            data = request.get_json()
            proxy = add_proxy(
                data.get('host'),
                data.get('port'),
                data.get('type', 'http'),
                data.get('auth')
            )
            return jsonify({'success': True, 'proxy': proxy}), 201
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @proxy_bp.route('/api/proxy/<proxy_id>', methods=['DELETE'])
    def api_delete_proxy(proxy_id):
        if remove_proxy(proxy_id):
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Proxy not found'}), 404

    @proxy_bp.route('/api/proxy/next', methods=['GET'])
    def api_get_next_proxy():
        proxy_url = get_next_proxy()
        return jsonify({'success': True, 'proxy': proxy_url})

    @proxy_bp.route('/api/proxy/rotation-config', methods=['GET'])
    def api_get_rotation_config():
        return jsonify({'success': True, 'config': _rotation_config})

    @proxy_bp.route('/api/proxy/rotation-config', methods=['POST'])
    def api_update_rotation_config():
        try:
            data = request.get_json()
            _rotation_config.update(data)
            return jsonify({'success': True, 'config': _rotation_config})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    def register_proxy_routes(app):
        """Enregistrer les routes de proxy dans l'app Flask"""
        app.register_blueprint(proxy_bp)
        return proxy_bp

except ImportError:
    proxy_bp = None
    
    def register_proxy_routes(app):
        raise ImportError("Flask is required for proxy routes")
