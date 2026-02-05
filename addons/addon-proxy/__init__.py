"""
API Endpoints pour addon-proxy
Gestion des proxies, rotation et validation
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Dict, List, Optional, Any

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_PROXY_LIST_PATH = _BASE_DIR / "data" / "proxies.json"

# Storage
_proxies: List[Dict] = []
_current_proxy_index: int = 0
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
    if not _PROXY_LIST_PATH.exists():
        return []
    try:
        with open(_PROXY_LIST_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data.get("proxies", []) if isinstance(data, dict) else data
    except Exception:
        return []


def _save_proxies(proxies: List[Dict]) -> bool:
    """Sauvegarde les proxies dans le fichier JSON."""
    try:
        _PROXY_LIST_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_PROXY_LIST_PATH, "w", encoding="utf-8") as f:
            json.dump({"proxies": proxies}, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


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


def _before_run(page=None, profile: str = "", url: str = "") -> None:
    """Hook appelé avant un run pour configurer le proxy."""
    proxy_url = get_next_proxy()
    if proxy_url and page:
        # Configuration du proxy dans Playwright si nécessaire
        pass


def register(register_hook) -> None:
    """Enregistrement add-on."""
    if callable(register_hook):
        register_hook("before_run", _before_run)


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
