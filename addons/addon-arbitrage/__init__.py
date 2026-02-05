#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Arbitrage : Détection et gestion des opportunités d'arbitrage.
Flask est optionnel - fonctionne aussi en standalone.
"""

from datetime import datetime
import json
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_DATA_DIR = _BASE_DIR / "data"
_CONFIG_PATH = _DATA_DIR / "addon_arbitrage_config.json"

# Configuration par défaut
_arbitrage_config = {
    'enabled': False,
    'min_profit_percent': 10,
    'min_profit_amount': 5,
    'scan_interval': 60,
    'max_threads': 5,
    'auto_buy': True
}

_opportunities = []


def _load_config():
    """Charge la configuration depuis le fichier."""
    global _arbitrage_config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _arbitrage_config.update(loaded)
        except Exception:
            pass


def _save_config():
    """Sauvegarde la configuration."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_arbitrage_config, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_config():
    """Récupérer la configuration d'arbitrage."""
    _load_config()
    return {'success': True, 'config': _arbitrage_config}


def update_config(data):
    """Mettre à jour la configuration d'arbitrage."""
    _arbitrage_config.update(data)
    _save_config()
    return {'success': True, 'config': _arbitrage_config}


def get_opportunities(limit=100):
    """Récupérer les opportunités trouvées."""
    return {
        'success': True,
        'opportunities': _opportunities[:limit],
        'count': len(_opportunities)
    }


def buy_opportunity(opp_id):
    """Déclencher l'achat pour une opportunité."""
    opp = next((o for o in _opportunities if o['id'] == opp_id), None)
    if not opp:
        return {'success': False, 'error': 'Opportunité non trouvée'}
    
    opp['status'] = 'processing'
    opp['buy_triggered_at'] = datetime.now().isoformat()
    
    return {'success': True, 'opportunity': opp}


def toggle_arbitrage():
    """Activer/Désactiver l'arbitrage."""
    _arbitrage_config['enabled'] = not _arbitrage_config['enabled']
    _save_config()
    return {'success': True, 'enabled': _arbitrage_config['enabled']}


def add_opportunity(product_name, buy_price, sell_price, source_site, dest_site):
    """Ajouter une opportunité d'arbitrage."""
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


def clear_opportunities():
    """Effacer toutes les opportunités."""
    global _opportunities
    _opportunities = []
    return {'success': True}


# Flask Blueprint (optionnel)
try:
    from flask import Blueprint, jsonify, request
    
    arbitrage_bp = Blueprint('arbitrage', __name__)
    
    @arbitrage_bp.route('/api/arbitrage/config', methods=['GET'])
    def _get_config():
        return jsonify(get_config())
    
    @arbitrage_bp.route('/api/arbitrage/config', methods=['POST'])
    def _update_config():
        data = request.get_json()
        return jsonify(update_config(data))
    
    @arbitrage_bp.route('/api/arbitrage/opportunities', methods=['GET'])
    def _get_opportunities():
        limit = request.args.get('limit', 100, type=int)
        return jsonify(get_opportunities(limit))
    
    @arbitrage_bp.route('/api/arbitrage/opportunities/<opp_id>/buy', methods=['POST'])
    def _buy_opportunity(opp_id):
        result = buy_opportunity(opp_id)
        status = 200 if result.get('success') else 404
        return jsonify(result), status
    
    @arbitrage_bp.route('/api/arbitrage/toggle', methods=['POST'])
    def _toggle_arbitrage():
        return jsonify(toggle_arbitrage())
    
    def register_arbitrage_routes(app):
        """Enregistrer les routes d'arbitrage."""
        app.register_blueprint(arbitrage_bp)
        return arbitrage_bp

except ImportError:
    arbitrage_bp = None
    
    def register_arbitrage_routes(app):
        """Flask non disponible."""
        return None


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_config()


__all__ = [
    'get_config',
    'update_config',
    'get_opportunities',
    'buy_opportunity',
    'toggle_arbitrage',
    'add_opportunity',
    'clear_opportunities',
    'register',
    'arbitrage_bp',
    'register_arbitrage_routes'
]
