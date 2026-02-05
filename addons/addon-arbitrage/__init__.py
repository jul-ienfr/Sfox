"""
API Endpoints pour addon-arbitrage
Configuration et gestion du bot arbitrage
"""

from flask import Blueprint, jsonify, request
from datetime import datetime
import json

arbitrage_bp = Blueprint('arbitrage', __name__)

# Storage
_arbitrage_config = {
    'enabled': False,
    'min_profit_percent': 10,
    'min_profit_amount': 5,
    'scan_interval': 60,
    'max_threads': 5,
    'auto_buy': True
}

_opportunities = []

@arbitrage_bp.route('/api/arbitrage/config', methods=['GET'])
def get_config():
    """Récupérer la configuration d'arbitrage"""
    try:
        return jsonify({'success': True, 'config': _arbitrage_config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@arbitrage_bp.route('/api/arbitrage/config', methods=['POST'])
def update_config():
    """Mettre à jour la configuration d'arbitrage"""
    try:
        data = request.get_json()
        _arbitrage_config.update(data)
        
        return jsonify({'success': True, 'config': _arbitrage_config})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@arbitrage_bp.route('/api/arbitrage/opportunities', methods=['GET'])
def get_opportunities():
    """Récupérer les opportunités trouvées"""
    try:
        limit = request.args.get('limit', 100, type=int)
        return jsonify({
            'success': True,
            'opportunities': _opportunities[:limit],
            'count': len(_opportunities)
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@arbitrage_bp.route('/api/arbitrage/opportunities/<opp_id>/buy', methods=['POST'])
def buy_opportunity(opp_id):
    """Déclencher l'achat pour une opportunité"""
    try:
        opp = next((o for o in _opportunities if o['id'] == opp_id), None)
        if not opp:
            return jsonify({'success': False, 'error': 'Opportunité non trouvée'}), 404
        
        opp['status'] = 'processing'
        opp['buy_triggered_at'] = datetime.now().isoformat()
        
        # TODO: Lancer le checkout réel
        
        return jsonify({'success': True, 'opportunity': opp})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


@arbitrage_bp.route('/api/arbitrage/toggle', methods=['POST'])
def toggle_arbitrage():
    """Activer/Désactiver l'arbitrage"""
    try:
        _arbitrage_config['enabled'] = not _arbitrage_config['enabled']
        
        return jsonify({
            'success': True,
            'enabled': _arbitrage_config['enabled']
        })
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500


def add_opportunity(product_name, buy_price, sell_price, source_site, dest_site):
    """Fonction helper pour ajouter une opportunité"""
    profit_amount = sell_price - buy_price
    profit_percent = (profit_amount / buy_price) * 100
    
    opp = {
        'id': f"opp_{len(_opportunities) + 1}",
        'product_name': product_name,
        'buy_price': buy_price,
        'sell_price': sell_price,
        'profit_amount': profit_amount,
        'profit_percent': profit_percent,
        'source_site': source_site,
        'dest_site': dest_site,
        'status': 'pending',
        'detected_at': datetime.now().isoformat()
    }
    
    _opportunities.insert(0, opp)
    return opp


def register_arbitrage_routes(app):
    """Enregistrer les routes d'arbitrage"""
    app.register_blueprint(arbitrage_bp)
    return arbitrage_bp
