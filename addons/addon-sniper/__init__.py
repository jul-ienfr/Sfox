"""
API Endpoints pour addon-sniper
Configuration et gestion du bot sniper
"""

from flask import Blueprint, jsonify, request
from datetime import datetime
import json

sniper_bp = Blueprint('sniper', __name__)

# Storage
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

@sniper_bp.route('/api/sniper/config', methods=['GET'])
def get_config():
    """Récupérer la configuration du sniper"""
    try:
        return jsonify({'success': True, 'config': _sniper_config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/config', methods=['POST'])
def update_config():
    """Mettre à jour la configuration du sniper"""
    try:
        data = request.get_json()
        _sniper_config.update(data)
        
        return jsonify({'success': True, 'config': _sniper_config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/products', methods=['GET'])
def get_products():
    """Récupérer les produits en surveillance"""
    try:
        return jsonify({
            'success': True,
            'products': _monitored_products,
            'count': len(_monitored_products)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/products', methods=['POST'])
def add_product():
    """Ajouter un produit à surveiller"""
    try:
        data = request.get_json()
        
        product = {
            'id': f"prod_{len(_monitored_products) + 1}",
            'name': data.get('name'),
            'url': data.get('url'),
            'target_price': data.get('target_price'),
            'currency': data.get('currency', 'EUR'),
            'status': 'monitoring',
            'created_at': datetime.now().isoformat()
        }
        
        _monitored_products.append(product)
        
        return jsonify({'success': True, 'product': product}), 201
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/products/<product_id>', methods=['DELETE'])
def delete_product(product_id):
    """Supprimer un produit de la surveillance"""
    try:
        global _monitored_products
        _monitored_products = [p for p in _monitored_products if p['id'] != product_id]
        
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/history', methods=['GET'])
def get_history():
    """Récupérer l'historique des achats"""
    try:
        limit = request.args.get('limit', 50, type=int)
        return jsonify({
            'success': True,
            'history': _snipe_history[:limit],
            'count': len(_snipe_history)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@sniper_bp.route('/api/sniper/toggle', methods=['POST'])
def toggle_sniper():
    """Activer/Désactiver le sniper"""
    try:
        _sniper_config['enabled'] = not _sniper_config['enabled']
        
        return jsonify({
            'success': True,
            'enabled': _sniper_config['enabled']
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def log_snipe(product_name, success, timestamp=None):
    """Fonction helper pour enregistrer un achat"""
    entry = {
        'id': f"snipe_{len(_snipe_history) + 1}",
        'product_name': product_name,
        'success': success,
        'timestamp': timestamp or datetime.now().isoformat()
    }
    _snipe_history.insert(0, entry)
    return entry


def register_sniper_routes(app):
    """Enregistrer les routes du sniper"""
    app.register_blueprint(sniper_bp)
    return sniper_bp
