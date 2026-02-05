"""
API Endpoints pour addon-queue
Gestion de la file d'attente des checkouts
"""

from datetime import datetime
import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_QUEUE_PATH = _BASE_DIR / "data" / "queue.json"

# Storage en mémoire (fallback)
_queue: List[Dict] = []
_queue_history: List[Dict] = []


def _load_queue() -> Dict:
    """Charge la queue depuis le fichier JSON."""
    if _QUEUE_PATH.exists():
        try:
            with open(_QUEUE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"items": [], "results": []}


def _save_queue(data: Dict) -> bool:
    """Sauvegarde la queue dans le fichier JSON."""
    try:
        _QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_QUEUE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ========== Core Functions (API compatible avec tests) ==========

def push(profile: str, urls: List[str]) -> None:
    """Ajouter un élément à la file.
    
    Args:
        profile: Nom du profil
        urls: Liste d'URLs
    """
    data = _load_queue()
    
    item = {
        'profile': profile,
        'urls': urls,
        'created_at': datetime.now().isoformat(),
    }
    
    data["items"].append(item)
    _save_queue(data)


def pop_next() -> Optional[Tuple[str, List[str]]]:
    """Retirer et retourner le prochain élément de la file.
    
    Returns:
        Tuple (profile, urls) ou None si file vide
    """
    data = _load_queue()
    
    if not data["items"]:
        return None
    
    item = data["items"].pop(0)
    _save_queue(data)
    
    return (item["profile"], item["urls"])


def list_items() -> List[Dict]:
    """Lister tous les éléments de la file."""
    data = _load_queue()
    return data.get("items", [])


def get_item(item_id: str) -> Optional[Dict]:
    """Récupérer un élément par son ID."""
    return next((i for i in _queue if i.get('id') == item_id), None)


def remove_item(item_id: str) -> bool:
    """Retirer un élément de la file."""
    global _queue
    original_len = len(_queue)
    _queue = [item for item in _queue if item.get('id') != item_id]
    return len(_queue) < original_len


def clear() -> None:
    """Vider toute la file."""
    data = {"items": [], "results": []}
    _save_queue(data)


def complete_item(item_id: str, success: bool = True, error: Optional[str] = None) -> Optional[Dict]:
    """Marquer un élément comme complété."""
    global _queue, _queue_history
    
    item = next((i for i in _queue if i.get('id') == item_id), None)
    if item:
        item['status'] = 'completed' if success else 'failed'
        item['completed_at'] = datetime.now().isoformat()
        if error:
            item['error'] = error
        
        _queue_history.insert(0, item)
        _queue = [i for i in _queue if i.get('id') != item_id]
        
        return item
    return None


def get_history() -> List[Dict]:
    """Récupérer l'historique de la file."""
    data = _load_queue()
    return data.get("results", [])


def register(register_hook) -> None:
    """Enregistrement add-on (placeholder)."""
    pass


# ========== Flask Routes (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    queue_bp = Blueprint('queue', __name__)

    @queue_bp.route('/api/queue/list', methods=['GET'])
    def api_list_queue():
        """Récupérer tous les éléments de la file"""
        items = list_items()
        return jsonify({'success': True, 'items': items, 'count': len(items)})

    @queue_bp.route('/api/queue/add', methods=['POST'])
    def api_add_to_queue():
        """Ajouter un élément à la file"""
        try:
            data = request.get_json()
            push(data.get('profile', ''), data.get('urls', []))
            return jsonify({'success': True}), 201
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    @queue_bp.route('/api/queue/pop', methods=['POST'])
    def api_pop_next():
        """Retirer le prochain élément de la file"""
        result = pop_next()
        if result:
            return jsonify({'success': True, 'profile': result[0], 'urls': result[1]})
        return jsonify({'success': False, 'error': 'File vide'}), 400

    @queue_bp.route('/api/queue/clear', methods=['POST'])
    def api_clear_queue():
        """Vider toute la file"""
        clear()
        return jsonify({'success': True})

    @queue_bp.route('/api/queue/history', methods=['GET'])
    def api_get_history():
        """Récupérer l'historique de la file"""
        history = get_history()
        return jsonify({'success': True, 'history': history, 'count': len(history)})

    def register_queue_routes(app):
        """Enregistrer les routes de queue dans l'app Flask"""
        app.register_blueprint(queue_bp)
        return queue_bp

except ImportError:
    # Flask non disponible - fonctions core toujours utilisables
    queue_bp = None
    
    def register_queue_routes(app):
        raise ImportError("Flask is required for queue routes")
