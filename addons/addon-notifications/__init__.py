"""
API Endpoints pour addon-notifications
Gestion des notifications et webhooks
"""

from datetime import datetime
import json
from pathlib import Path
from typing import Dict, List, Optional, Any

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_CONFIG_PATH = _BASE_DIR / "data" / "notifications_config.json"

# Storage simple en mémoire
_notifications: List[Dict] = []
_webhooks: List[Dict] = []

# Configuration par défaut
_config: Dict = {
    "webhook_url": "",
    "discord_webhook": "",
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "email_smtp": "",
    "email_to": "",
    "notify_on_success": True,
    "notify_on_failure": True,
}


# ========== Core Functions (sans dépendance Flask) ==========

def _load_config() -> Dict:
    """Charge la configuration depuis le fichier JSON."""
    global _config
    
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception:
            pass
    
    return _config


def _save_config() -> bool:
    """Sauvegarde la configuration dans le fichier JSON."""
    try:
        _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _send_notification(title: str, message: str, notif_type: str = "info") -> bool:
    """Envoie une notification via les canaux configurés."""
    # Ajouter à la liste locale
    notif = {
        'id': f"notif_{len(_notifications) + 1}",
        'title': title,
        'message': message,
        'type': notif_type,
        'read': False,
        'timestamp': datetime.now().isoformat()
    }
    _notifications.insert(0, notif)
    
    # TODO: Implémenter les envois réels (webhook, Discord, Telegram, email)
    return True


def _on_success(profile: str = "", url: str = "", duration: float = 0) -> None:
    """Hook appelé lors d'un checkout réussi."""
    if _config.get("notify_on_success", True):
        _send_notification(
            "✅ Checkout réussi",
            f"Profil: {profile}\nURL: {url}\nDurée: {duration:.2f}s",
            "success"
        )


def _on_failure(profile: str = "", url: str = "", error: str = "") -> None:
    """Hook appelé lors d'un checkout échoué."""
    if _config.get("notify_on_failure", True):
        _send_notification(
            "❌ Checkout échoué",
            f"Profil: {profile}\nURL: {url}\nErreur: {error}",
            "error"
        )


def add_notification(title: str, message: str, notif_type: str = 'info') -> Dict:
    """Ajouter une notification."""
    notif = {
        'id': f"notif_{len(_notifications) + 1}",
        'title': title,
        'message': message,
        'type': notif_type,
        'read': False,
        'timestamp': datetime.now().isoformat()
    }
    _notifications.insert(0, notif)
    return notif


def list_notifications() -> List[Dict]:
    """Lister toutes les notifications."""
    return _notifications.copy()


def mark_as_read(notif_id: str) -> bool:
    """Marquer une notification comme lue."""
    notif = next((n for n in _notifications if n['id'] == notif_id), None)
    if notif:
        notif['read'] = True
        notif['read_at'] = datetime.now().isoformat()
        return True
    return False


def clear_notifications() -> None:
    """Effacer toutes les notifications."""
    global _notifications
    _notifications = []


def register(register_hook) -> None:
    """Enregistrement add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("on_success", _on_success)
        register_hook("on_failure", _on_failure)


# ========== Flask Routes (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    notifications_bp = Blueprint('notifications', __name__)

    @notifications_bp.route('/api/notifications', methods=['GET'])
    def api_get_notifications():
        filter_type = request.args.get('type', 'all')
        notifs = _notifications
        if filter_type != 'all':
            notifs = [n for n in notifs if n.get('type') == filter_type]
        return jsonify({'success': True, 'notifications': notifs, 'count': len(notifs)})

    @notifications_bp.route('/api/notifications/<notif_id>/read', methods=['POST'])
    def api_mark_as_read(notif_id):
        if mark_as_read(notif_id):
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Notification non trouvée'}), 404

    @notifications_bp.route('/api/notifications/read-all', methods=['POST'])
    def api_mark_all_as_read():
        for notif in _notifications:
            notif['read'] = True
            notif['read_at'] = datetime.now().isoformat()
        return jsonify({'success': True, 'count': len(_notifications)})

    @notifications_bp.route('/api/notifications/clear-all', methods=['POST'])
    def api_clear_all():
        clear_notifications()
        return jsonify({'success': True})

    @notifications_bp.route('/api/notifications/config', methods=['GET'])
    def api_get_config():
        return jsonify({'success': True, 'config': _config})

    @notifications_bp.route('/api/notifications/config', methods=['POST'])
    def api_update_config():
        try:
            data = request.get_json()
            _config.update(data)
            _save_config()
            return jsonify({'success': True, 'config': _config})
        except Exception as e:
            return jsonify({'success': False, 'error': str(e)}), 500

    def register_notifications_routes(app):
        """Enregistrer les routes dans l'app Flask"""
        app.register_blueprint(notifications_bp)
        return notifications_bp

except ImportError:
    notifications_bp = None
    
    def register_notifications_routes(app):
        raise ImportError("Flask is required for notifications routes")
