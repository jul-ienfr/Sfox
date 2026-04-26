#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Sniper : Bot de surveillance et achat automatique.
Flask est optionnel - fonctionne aussi en standalone.
"""

from datetime import datetime
import json
import logging
from pathlib import Path

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_sniper_config.json"
_logger = setup_logger("addon-sniper")

# Configuration par défaut
_sniper_config = {
    'enabled': False,
    'monitoring_mode': 'continuous',
    'check_interval': 5,
    'max_checkout_time': 10000,
    'max_retries': 3,
    'enable_notifications': True,
    'enable_logs': True
}

_monitored_products = []
_snipe_history = []


def _load_config():
    """Charge la configuration depuis le fichier."""
    global _sniper_config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _sniper_config.update(loaded)
        except Exception as e:
            _logger.warning(f"[sniper] Erreur chargement config: {e}")


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_sniper_config, f, indent=2, ensure_ascii=False)
    except Exception as e:
        _logger.error(f"[sniper] Erreur sauvegarde config: {e}")
        pass


def get_config():
    """Récupérer la configuration du sniper."""
    _load_config()
    return {'success': True, 'config': _sniper_config}


def update_config(data):
    """Mettre à jour la configuration du sniper."""
    _sniper_config.update(data)
    _save_config()
    return {'success': True, 'config': _sniper_config}


def get_products():
    """Récupérer les produits en surveillance."""
    return {
        'success': True,
        'products': _monitored_products,
        'count': len(_monitored_products)
    }


def add_product(name, url, target_price, currency='EUR'):
    """Ajouter un produit à surveiller."""
    product = {
        'id': f"prod_{len(_monitored_products) + 1}",
        'name': name,
        'url': url,
        'target_price': target_price,
        'currency': currency,
        'status': 'monitoring',
        'created_at': datetime.now().isoformat()
    }
    
    _monitored_products.append(product)
    return {'success': True, 'product': product}


def delete_product(product_id):
    """Supprimer un produit de la surveillance."""
    global _monitored_products
    before = len(_monitored_products)
    _monitored_products = [p for p in _monitored_products if p['id'] != product_id]
    deleted = before - len(_monitored_products)
    return {'success': True, 'deleted': deleted}


def get_history(limit=50):
    """Récupérer l'historique des achats."""
    return {
        'success': True,
        'history': _snipe_history[:limit],
        'count': len(_snipe_history)
    }


def toggle_sniper():
    """Activer/Désactiver le sniper."""
    _sniper_config['enabled'] = not _sniper_config['enabled']
    _save_config()
    return {'success': True, 'enabled': _sniper_config['enabled']}


def log_snipe(product_name, success, timestamp=None):
    """Enregistrer un achat."""
    entry = {
        'id': f"snipe_{len(_snipe_history) + 1}",
        'product_name': product_name,
        'success': success,
        'timestamp': timestamp or datetime.now().isoformat()
    }
    _snipe_history.insert(0, entry)
    return entry


def clear_history():
    """Effacer l'historique."""
    global _snipe_history
    _snipe_history = []
    return {'success': True}


# Flask Blueprint (optionnel)
try:
    from flask import Blueprint, jsonify, request
    
    sniper_bp = Blueprint('sniper', __name__)
    
    @sniper_bp.route('/api/sniper/config', methods=['GET'])
    def _get_config():
        return jsonify(get_config())
    
    @sniper_bp.route('/api/sniper/config', methods=['POST'])
    def _update_config():
        data = request.get_json()
        return jsonify(update_config(data))
    
    @sniper_bp.route('/api/sniper/products', methods=['GET'])
    def _get_products():
        return jsonify(get_products())
    
    @sniper_bp.route('/api/sniper/products', methods=['POST'])
    def _add_product():
        data = request.get_json()
        result = add_product(
            data.get('name'),
            data.get('url'),
            data.get('target_price'),
            data.get('currency', 'EUR')
        )
        return jsonify(result), 201
    
    @sniper_bp.route('/api/sniper/products/<product_id>', methods=['DELETE'])
    def _delete_product(product_id):
        return jsonify(delete_product(product_id))
    
    @sniper_bp.route('/api/sniper/history', methods=['GET'])
    def _get_history():
        limit = request.args.get('limit', 50, type=int)
        return jsonify(get_history(limit))
    
    @sniper_bp.route('/api/sniper/toggle', methods=['POST'])
    def _toggle_sniper():
        return jsonify(toggle_sniper())
    
    def register_sniper_routes(app):
        """Enregistrer les routes du sniper."""
        app.register_blueprint(sniper_bp)
        return sniper_bp

except ImportError:
    sniper_bp = None
    
    def register_sniper_routes(app):
        """Flask non disponible."""
        return None


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_config()


__all__ = [
    'get_config',
    'update_config',
    'get_products',
    'add_product',
    'delete_product',
    'get_history',
    'toggle_sniper',
    'log_snipe',
    'clear_history',
    'register',
    'sniper_bp',
    'register_sniper_routes'
]
