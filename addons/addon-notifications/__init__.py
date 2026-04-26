#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API Endpoints pour addon-notifications
Gestion des notifications et webhooks avec envoi réel vers:
- Webhooks génériques (POST JSON)
- Discord (via webhook)
- Telegram (via Bot API)
- Email (via SMTP)
"""

from datetime import datetime
import json
import logging
import urllib.request
import urllib.parse
import ssl
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pathlib import Path
from typing import Dict, List, Optional, Any
import threading

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "notifications_config.json"
_HISTORY_PATH = _DATA_DIR / "notifications_history.json"
_logger = setup_logger("addon-notifications")

# Storage simple en mémoire
_notifications: List[Dict] = []
_webhooks: List[Dict] = []

# Configuration par défaut
_config: Dict = {
    "webhook_url": "",
    "discord_webhook": "",
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "email_smtp_host": "",
    "email_smtp_port": 587,
    "email_smtp_user": "",
    "email_smtp_password": "",
    "email_from": "",
    "email_to": "",
    "notify_on_success": True,
    "notify_on_failure": True,
    "async_send": True,
    # Quiet hours settings
    "quiet_hours_enabled": False,
    "quiet_hours_start": "23:00",
    "quiet_hours_end": "08:00",
    "quiet_hours_bypass_urgent": True,
}


# ========== Core Functions (sans dépendance Flask) ==========

def _is_quiet_hours() -> bool:
    """
    Vérifie si on est actuellement dans les heures calmes (quiet hours).
    Retourne True si les notifications doivent être supprimées.
    """
    if not _config.get("quiet_hours_enabled", False):
        return False
    
    now = datetime.now()
    current_time = now.strftime("%H:%M")
    
    start = _config.get("quiet_hours_start", "23:00")
    end = _config.get("quiet_hours_end", "08:00")
    
    # Convertir en minutes pour comparaison
    def time_to_minutes(t: str) -> int:
        parts = t.split(":")
        return int(parts[0]) * 60 + int(parts[1])
    
    current_mins = time_to_minutes(current_time)
    start_mins = time_to_minutes(start)
    end_mins = time_to_minutes(end)
    
    # Cas où les heures calmes traversent minuit (ex: 23:00 - 08:00)
    if start_mins > end_mins:
        return current_mins >= start_mins or current_mins < end_mins
    else:
        # Cas normal (ex: 02:00 - 06:00)
        return start_mins <= current_mins < end_mins


def _load_config() -> Dict:
    """Charge la configuration depuis le fichier JSON."""
    global _config
    
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _config.update(loaded)
        except Exception as e:
            _logger.warning(f"[notifications] Erreur chargement config: {e}")
    
    return _config


def _save_config() -> bool:
    """Sauvegarde la configuration dans le fichier JSON."""
    try:
        _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"[notifications] Erreur sauvegarde config: {e}")
        return False


def _save_history():
    """Sauvegarde l'historique des notifications."""
    try:
        _HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
        # Garder les 500 dernières (configurable)
        max_history = _config.get("max_history", 500)
        to_save = _notifications[:max_history]
        with open(_HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(to_save, f, ensure_ascii=False, indent=2)
    except Exception as e:
        _logger.error(f"[notifications] Erreur sauvegarde historique: {e}")


def _add_to_history(channel: str, title: str, message: str, notif_type: str, success: bool):
    """Ajoute une notification à l'historique."""
    global _notifications
    entry = {
        "id": len(_notifications) + 1,
        "channel": channel,
        "title": title,
        "message": message[:200] if message else "",
        "type": notif_type,
        "success": success,
        "timestamp": datetime.now().isoformat(),
    }
    _notifications.insert(0, entry)
    # Sauvegarder périodiquement (tous les 10 ajouts)
    if len(_notifications) % 10 == 0:
        _save_history()


def get_alert_history(limit: int = 50) -> List[Dict]:
    """Retourne l'historique des alertes envoyées."""
    global _notifications
    # Charger depuis le fichier si la liste est vide
    if not _notifications:
        _load_history()
    return _notifications[:limit]


def clear_alert_history() -> bool:
    """Efface l'historique des alertes."""
    global _notifications
    _notifications = []
    _save_history()
    return True


def _load_history():
    """Charge l'historique des notifications."""
    global _notifications
    if _HISTORY_PATH.exists():
        try:
            with open(_HISTORY_PATH, "r", encoding="utf-8") as f:
                _notifications = json.load(f)
        except Exception as e:
            _logger.warning(f"[notifications] Erreur chargement historique: {e}")


# ========== Envoi réel des notifications ==========

def _send_webhook(url: str, title: str, message: str, notif_type: str) -> bool:
    """Envoie une notification vers un webhook générique (POST JSON)."""
    if not url:
        return False
    try:
        payload = {
            "title": title,
            "message": message,
            "type": notif_type,
            "timestamp": datetime.now().isoformat(),
            "source": "camoufox-optimizer"
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, timeout=_config.get("request_timeout", 10), context=ctx)
        _logger.info(f"[notifications] Webhook envoyé avec succès: {title[:30]}")
        return True
    except Exception as e:
        _logger.error(f"[notifications] Erreur envoi webhook: {e}")
        return False


def _send_discord(webhook_url: str, title: str, message: str, notif_type: str, urgent: bool = False) -> bool:
    """Envoie une notification vers Discord via webhook."""
    if not webhook_url:
        return False
    
    # Check quiet hours
    if _is_quiet_hours():
        if not (urgent and _config.get("quiet_hours_bypass_urgent", True)):
            _logger.info(f"[notifications] Discord bloqué (heures calmes): {title[:30]}")
            return False
    
    try:
        # Couleurs Discord selon le type
        colors = {"success": 0x00FF00, "error": 0xFF0000, "warning": 0xFFA500, "info": 0x0099FF}
        color = colors.get(notif_type, 0x808080)
        
        payload = {
            "embeds": [{
                "title": title,
                "description": message,
                "color": color,
                "timestamp": datetime.now().isoformat(),
                "footer": {"text": "Camoufox Optimizer"}
            }]
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            webhook_url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, timeout=_config.get("request_timeout", 10), context=ctx)
        _logger.info(f"[notifications] Discord envoyé avec succès: {title[:30]}")
        _add_to_history("discord", title, message, notif_type, True)
        return True
    except Exception as e:
        _logger.error(f"[notifications] Erreur envoi Discord: {e}")
        _add_to_history("discord", title, message, notif_type, False)
        return False


def _send_telegram(bot_token: str, chat_id: str, title: str, message: str, notif_type: str, urgent: bool = False) -> bool:
    """Envoie une notification vers Telegram via Bot API."""
    if not bot_token or not chat_id:
        return False
    
    # Check quiet hours
    if _is_quiet_hours():
        if not (urgent and _config.get("quiet_hours_bypass_urgent", True)):
            _logger.info(f"[notifications] Telegram bloqué (heures calmes): {title[:30]}")
            return False
    
    try:
        # Emoji selon le type
        emojis = {"success": "✅", "error": "❌", "warning": "⚠️", "info": "ℹ️"}
        emoji = emojis.get(notif_type, "📢")
        
        text = f"{emoji} *{title}*\n\n{message}"
        
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "Markdown"
        }
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        ctx = ssl.create_default_context()
        urllib.request.urlopen(req, timeout=_config.get("request_timeout", 10), context=ctx)
        _logger.info(f"[notifications] Telegram envoyé avec succès: {title[:30]}")
        _add_to_history("telegram", title, message, notif_type, True)
        return True
    except Exception as e:
        _logger.error(f"[notifications] Erreur envoi Telegram: {e}")
        _add_to_history("telegram", title, message, notif_type, False)
        return False


def _send_email(title: str, message: str, notif_type: str, urgent: bool = False) -> bool:
    """Envoie une notification par email via SMTP."""
    # Check quiet hours
    if _is_quiet_hours():
        if not (urgent and _config.get("quiet_hours_bypass_urgent", True)):
            _logger.info(f"[notifications] Email bloqué (heures calmes): {title[:30]}")
            return False
    
    smtp_host = _config.get("email_smtp_host", "")
    smtp_port = _config.get("email_smtp_port", 587)
    smtp_user = _config.get("email_smtp_user", "")
    smtp_password = _config.get("email_smtp_password", "")
    email_from = _config.get("email_from", "") or smtp_user
    email_to = _config.get("email_to", "")
    
    if not smtp_host or not email_to:
        return False
    
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = f"[Camoufox] {title}"
        msg["From"] = email_from
        msg["To"] = email_to
        
        # Version texte
        text_content = f"{title}\n\n{message}\n\n---\nCamoufox Optimizer"
        
        # Version HTML
        colors = {"success": "#28a745", "error": "#dc3545", "warning": "#ffc107", "info": "#17a2b8"}
        color = colors.get(notif_type, "#6c757d")
        html_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <div style="border-left: 4px solid {color}; padding: 10px 20px; margin: 20px 0;">
                <h2 style="color: {color}; margin: 0;">{title}</h2>
                <p style="white-space: pre-wrap; margin: 10px 0;">{message}</p>
            </div>
            <p style="color: #888; font-size: 12px;">Camoufox Optimizer</p>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(text_content, "plain"))
        msg.attach(MIMEText(html_content, "html"))
        
        with smtplib.SMTP(smtp_host, smtp_port, timeout=_config.get("smtp_timeout", 30)) as server:
            server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            server.sendmail(email_from, [email_to], msg.as_string())
        
        _logger.info(f"[notifications] Email envoyé avec succès à {email_to}: {title[:30]}")
        _add_to_history("email", title, message, notif_type, True)
        return True
    except Exception as e:
        _logger.error(f"[notifications] Erreur envoi email: {e}")
        _add_to_history("email", title, message, notif_type, False)
        return False


def _send_all_channels(title: str, message: str, notif_type: str) -> Dict[str, bool]:
    """Envoie la notification sur tous les canaux configurés."""
    results = {}
    
    # Webhook générique
    if _config.get("webhook_url"):
        results["webhook"] = _send_webhook(_config["webhook_url"], title, message, notif_type)
    
    # Discord
    if _config.get("discord_webhook"):
        results["discord"] = _send_discord(_config["discord_webhook"], title, message, notif_type)
    
    # Telegram
    if _config.get("telegram_bot_token") and _config.get("telegram_chat_id"):
        results["telegram"] = _send_telegram(
            _config["telegram_bot_token"],
            _config["telegram_chat_id"],
            title, message, notif_type
        )
    
    # Email
    if _config.get("email_smtp_host") and _config.get("email_to"):
        results["email"] = _send_email(title, message, notif_type)
    
    return results


def _send_notification(title: str, message: str, notif_type: str = "info") -> bool:
    """Envoie une notification via les canaux configurés."""
    _load_config()
    
    # Ajouter à la liste locale
    notif = {
        'id': f"notif_{len(_notifications) + 1}_{int(datetime.now().timestamp())}",
        'title': title,
        'message': message,
        'type': notif_type,
        'read': False,
        'timestamp': datetime.now().isoformat(),
        'sent_to': []
    }
    _notifications.insert(0, notif)
    
    # Envoyer vers les canaux externes
    def do_send():
        results = _send_all_channels(title, message, notif_type)
        notif['sent_to'] = [k for k, v in results.items() if v]
        _save_history()
    
    if _config.get("async_send", True):
        # Envoi asynchrone pour ne pas bloquer
        thread = threading.Thread(target=do_send, daemon=True)
        thread.start()
    else:
        do_send()
    
    return True


def _on_success(profile: str = "", url: str = "", duration: float = 0, **kwargs) -> None:
    """Hook appelé lors d'un checkout réussi."""
    _load_config()
    if _config.get("notify_on_success", True):
        _send_notification(
            "Checkout reussi",
            f"Profil: {profile}\nURL: {url}\nDuree: {duration:.2f}s",
            "success"
        )


def _on_failure(profile: str = "", url: str = "", error: str = "", **kwargs) -> None:
    """Hook appelé lors d'un checkout échoué."""
    _load_config()
    if _config.get("notify_on_failure", True):
        _send_notification(
            "Checkout echoue",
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
        # Hooks standards (anciens noms pour compatibilité)
        register_hook("on_success", _on_success)
        register_hook("on_failure", _on_failure)
        # Hooks checkout_runner (nouveaux noms)
        register_hook("on_checkout_success", _on_checkout_success)
        register_hook("on_checkout_failure", _on_checkout_failure)


def _on_checkout_success(profile_name: str = "", urls: list = None, **kwargs) -> None:
    """Hook appelé lors d'un checkout réussi (depuis checkout_runner)."""
    _load_config()
    if _config.get("notify_on_success", True):
        url_str = ", ".join(urls) if urls else "N/A"
        _send_notification(
            "✅ Checkout réussi",
            f"Profil: {profile_name}\nURL: {url_str}",
            "success"
        )


def _on_checkout_failure(profile_name: str = "", urls: list = None, **kwargs) -> None:
    """Hook appelé lors d'un checkout échoué (depuis checkout_runner)."""
    _load_config()
    if _config.get("notify_on_failure", True):
        url_str = ", ".join(urls) if urls else "N/A"
        error = kwargs.get("error", "Erreur inconnue")
        _send_notification(
            "❌ Checkout échoué",
            f"Profil: {profile_name}\nURL: {url_str}\nErreur: {error}",
            "error"
        )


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
