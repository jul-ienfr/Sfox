"""
API Endpoints pour addon-queue
Gestion de la file d'attente des checkouts avec support priorité.
"""

from datetime import datetime
import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple, Callable
import uuid

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_QUEUE_PATH = _DATA_DIR / "queue.json"
_LOG_PATH = _DATA_DIR / "addon_queue.log"

# Logger standardisé
_logger = setup_logger("addon-queue")


def _log(message: str, level: str = "info") -> None:
    """Log un message dans le fichier de log."""
    try:
        timestamp = datetime.now().isoformat()
        with open(_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{timestamp}] [{level.upper()}] {message}\n")
    except Exception as e:
        _logger.warning(f"Erreur log addon-queue: {e}")


def _load_queue() -> Dict:
    """Charge la queue depuis le fichier JSON."""
    if _QUEUE_PATH.exists():
        try:
            with open(_QUEUE_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                _log(f"Queue chargée: {len(data.get('items', []))} items")
                return data
        except json.JSONDecodeError as e:
            _log(f"Queue corrompue (JSON invalide): {e}", "error")
            _logger.error(f"Queue file corrupted: {_QUEUE_PATH}")
            # Backup du fichier corrompu
            import time as _time
            import shutil
            backup_path = _QUEUE_PATH.with_suffix(f".corrupted_{int(_time.time())}.json")
            try:
                shutil.copy2(_QUEUE_PATH, backup_path)
                _log(f"Backup du fichier corrompu: {backup_path}", "error")
            except Exception:
                pass
        except Exception as e:
            _log(f"Erreur chargement queue: {e}", "error")
            _logger.error(f"Queue load error: {e}")
    return {"items": [], "results": [], "config": {"max_history": 100}}


def _save_queue(data: Dict) -> bool:
    """Sauvegarde la queue dans le fichier JSON."""
    try:
        _QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_QUEUE_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _log(f"Erreur sauvegarde queue: {e}", "error")
        return False


# ========== Core Functions (API compatible avec tests) ==========

def push(profile: str, urls: List[str], priority: int = 0, metadata: Dict = None) -> str:
    """Ajouter un élément à la file avec support priorité.
    
    Args:
        profile: Nom du profil
        urls: Liste d'URLs
        priority: Priorité (0=normal, plus élevé=plus prioritaire)
        metadata: Données additionnelles optionnelles
    
    Returns:
        ID unique de l'élément ajouté
    """
    data = _load_queue()
    
    item_id = f"queue_{uuid.uuid4().hex[:8]}_{int(datetime.now().timestamp())}"
    
    item = {
        'id': item_id,
        'profile': profile,
        'urls': urls,
        'priority': priority,
        'status': 'pending',
        'created_at': datetime.now().isoformat(),
        'metadata': metadata or {}
    }
    
    data["items"].append(item)
    _save_queue(data)
    _log(f"Item ajouté: {item_id} (profil={profile}, priority={priority}, urls={len(urls)})")
    
    return item_id


def pop_next() -> Optional[Tuple[str, List[str], str]]:
    """Retirer et retourner le prochain élément de la file (par priorité puis FIFO).
    
    Returns:
        Tuple (profile, urls, item_id) ou None si file vide
    """
    data = _load_queue()
    
    if not data["items"]:
        _log("pop_next: file vide")
        return None
    
    # Trier par priorité décroissante, puis par date de création
    items = sorted(
        data["items"],
        key=lambda x: (-x.get("priority", 0), x.get("created_at", ""))
    )
    
    item = items[0]
    item_id = item.get("id", "")
    
    # Retirer l'item de la liste originale
    data["items"] = [i for i in data["items"] if i.get("id") != item_id]
    
    # Marquer comme en cours
    item["status"] = "processing"
    item["started_at"] = datetime.now().isoformat()
    
    # Ajouter aux résultats en cours
    if "in_progress" not in data:
        data["in_progress"] = []
    data["in_progress"].append(item)
    
    _save_queue(data)
    _log(f"Item pop: {item_id} (profil={item['profile']}, priority={item.get('priority', 0)})")
    
    return (item["profile"], item["urls"], item_id)


def list_items() -> List[Dict]:
    """Lister tous les éléments de la file (triés par priorité)."""
    data = _load_queue()
    items = data.get("items", [])
    # Trier par priorité décroissante
    return sorted(items, key=lambda x: -x.get("priority", 0))


def get_item(item_id: str) -> Optional[Dict]:
    """Récupérer un élément par son ID."""
    data = _load_queue()
    
    # Chercher dans les items en attente
    for item in data.get("items", []):
        if item.get("id") == item_id:
            return item
    
    # Chercher dans les items en cours
    for item in data.get("in_progress", []):
        if item.get("id") == item_id:
            return item
    
    # Chercher dans les résultats
    for item in data.get("results", []):
        if item.get("id") == item_id:
            return item
    
    return None


def remove_item(item_id: str) -> bool:
    """Retirer un élément de la file."""
    data = _load_queue()
    original_count = len(data.get("items", []))
    
    data["items"] = [i for i in data.get("items", []) if i.get("id") != item_id]
    
    if len(data["items"]) < original_count:
        _save_queue(data)
        _log(f"Item supprimé: {item_id}")
        return True
    return False


def clear() -> int:
    """Vider toute la file. Retourne le nombre d'items supprimés."""
    data = _load_queue()
    count = len(data.get("items", []))
    data["items"] = []
    _save_queue(data)
    _log(f"Queue vidée: {count} items supprimés")
    return count


def complete_item(item_id: str, success: bool = True, error: Optional[str] = None, 
                  duration_seconds: float = None) -> Optional[Dict]:
    """Marquer un élément comme complété et l'archiver dans les résultats."""
    data = _load_queue()
    
    # Chercher dans in_progress
    item = None
    for i, it in enumerate(data.get("in_progress", [])):
        if it.get("id") == item_id:
            item = data["in_progress"].pop(i)
            break
    
    if not item:
        # Chercher dans items (au cas où)
        for i, it in enumerate(data.get("items", [])):
            if it.get("id") == item_id:
                item = data["items"].pop(i)
                break
    
    if not item:
        _log(f"complete_item: item non trouvé: {item_id}", "warning")
        return None
    
    # Mettre à jour le statut
    item["status"] = "success" if success else "failed"
    item["completed_at"] = datetime.now().isoformat()
    if error:
        item["error"] = error
    if duration_seconds is not None:
        item["duration_seconds"] = duration_seconds
    
    # Ajouter aux résultats
    data["results"].insert(0, item)
    
    # Limiter l'historique
    max_history = data.get("config", {}).get("max_history", 100)
    data["results"] = data["results"][:max_history]
    
    _save_queue(data)
    _log(f"Item complété: {item_id} (success={success})")
    
    return item


def get_history(limit: int = 50) -> List[Dict]:
    """Récupérer l'historique des items traités."""
    data = _load_queue()
    results = data.get("results", [])
    return results[:limit]


def get_stats() -> Dict[str, Any]:
    """Statistiques de la queue."""
    data = _load_queue()
    
    items = data.get("items", [])
    in_progress = data.get("in_progress", [])
    results = data.get("results", [])
    
    success_count = sum(1 for r in results if r.get("status") == "success")
    failed_count = sum(1 for r in results if r.get("status") == "failed")
    
    return {
        "pending_count": len(items),
        "in_progress_count": len(in_progress),
        "completed_count": len(results),
        "success_count": success_count,
        "failed_count": failed_count,
        "success_rate": round(success_count / max(len(results), 1) * 100, 2)
    }


def update_priority(item_id: str, new_priority: int) -> bool:
    """Modifier la priorité d'un item en attente."""
    data = _load_queue()
    
    for item in data.get("items", []):
        if item.get("id") == item_id:
            item["priority"] = new_priority
            _save_queue(data)
            _log(f"Priorité modifiée: {item_id} -> {new_priority}")
            return True
    
    return False


# ========== Hooks pour intégration système ==========

def _on_checkout_success(profile_name: str = None, url: str = None, 
                         duration_seconds: float = None, **kwargs) -> None:
    """Hook appelé lors d'un checkout réussi."""
    data = _load_queue()
    
    # Chercher l'item en cours correspondant
    for i, item in enumerate(data.get("in_progress", [])):
        if item.get("profile") == profile_name:
            item_id = item.get("id")
            complete_item(item_id, success=True, duration_seconds=duration_seconds)
            _log(f"Checkout success enregistré: {profile_name}")
            return
    
    _log(f"Checkout success (item non trouvé dans queue): {profile_name}", "debug")


def _on_checkout_failure(profile_name: str = None, url: str = None, 
                         error: str = None, **kwargs) -> None:
    """Hook appelé lors d'un checkout échoué."""
    data = _load_queue()
    
    # Chercher l'item en cours correspondant
    for i, item in enumerate(data.get("in_progress", [])):
        if item.get("profile") == profile_name:
            item_id = item.get("id")
            complete_item(item_id, success=False, error=error)
            _log(f"Checkout failure enregistré: {profile_name} - {error}")
            return
    
    _log(f"Checkout failure (item non trouvé dans queue): {profile_name}", "debug")


def register(register_hook: Callable) -> None:
    """Enregistrement de l'add-on avec les hooks."""
    # Initialiser le fichier de log
    _LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    
    # Enregistrer les hooks
    register_hook("on_checkout_success", _on_checkout_success)
    register_hook("on_checkout_failure", _on_checkout_failure)
    
    _log("Addon-queue initialisé avec hooks")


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
            item_id = push(
                data.get('profile', ''), 
                data.get('urls', []),
                priority=data.get('priority', 0),
                metadata=data.get('metadata')
            )
            return jsonify({'success': True, 'item_id': item_id}), 201
        except Exception as e:
            _log(f"Erreur API add: {e}", "error")
            return jsonify({'success': False, 'error': str(e)}), 500

    @queue_bp.route('/api/queue/pop', methods=['POST'])
    def api_pop_next():
        """Retirer le prochain élément de la file"""
        result = pop_next()
        if result:
            return jsonify({
                'success': True, 
                'profile': result[0], 
                'urls': result[1],
                'item_id': result[2]
            })
        return jsonify({'success': False, 'error': 'File vide'}), 400

    @queue_bp.route('/api/queue/item/<item_id>', methods=['GET', 'DELETE'])
    def api_item(item_id):
        """Récupérer ou supprimer un item"""
        if request.method == 'GET':
            item = get_item(item_id)
            if item:
                return jsonify({'success': True, 'item': item})
            return jsonify({'success': False, 'error': 'Item non trouvé'}), 404
        else:  # DELETE
            if remove_item(item_id):
                return jsonify({'success': True})
            return jsonify({'success': False, 'error': 'Item non trouvé'}), 404

    @queue_bp.route('/api/queue/item/<item_id>/priority', methods=['PUT'])
    def api_update_priority(item_id):
        """Modifier la priorité d'un item"""
        data = request.get_json()
        new_priority = data.get('priority', 0)
        if update_priority(item_id, new_priority):
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Item non trouvé'}), 404

    @queue_bp.route('/api/queue/clear', methods=['POST'])
    def api_clear_queue():
        """Vider toute la file"""
        count = clear()
        return jsonify({'success': True, 'cleared': count})

    @queue_bp.route('/api/queue/history', methods=['GET'])
    def api_get_history():
        """Récupérer l'historique de la file"""
        limit = request.args.get('limit', 50, type=int)
        history = get_history(limit)
        return jsonify({'success': True, 'history': history, 'count': len(history)})

    @queue_bp.route('/api/queue/stats', methods=['GET'])
    def api_get_stats():
        """Récupérer les statistiques de la queue"""
        stats = get_stats()
        return jsonify({'success': True, **stats})

    def register_queue_routes(app):
        """Enregistrer les routes de queue dans l'app Flask"""
        app.register_blueprint(queue_bp)
        return queue_bp

except ImportError:
    # Flask non disponible - fonctions core toujours utilisables
    queue_bp = None
    
    def register_queue_routes(app):
        raise ImportError("Flask is required for queue routes")
