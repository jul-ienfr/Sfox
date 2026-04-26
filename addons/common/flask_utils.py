"""
Flask Utilities - Helpers pour l'intégration Flask optionnelle.

Ce module fournit des patterns standardisés pour:
- Import optionnel de Flask (sans bloquer si non installé)
- Création de Blueprints
- Enregistrement de routes
- Réponses JSON standardisées
"""

from functools import wraps
from typing import Any, Callable, Dict, Optional, Tuple, Union
import json
import logging

# Import optionnel de Flask
try:
    from flask import Blueprint, jsonify, request, Response
    HAS_FLASK = True
except ImportError:
    HAS_FLASK = False
    Blueprint = None
    jsonify = None
    request = None
    Response = None


def flask_available() -> bool:
    """Vérifie si Flask est disponible."""
    return HAS_FLASK


def require_flask(func: Callable) -> Callable:
    """
    Décorateur qui vérifie que Flask est disponible avant d'exécuter.
    
    Raises:
        ImportError si Flask n'est pas installé
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not HAS_FLASK:
            raise ImportError("Flask is required for this function")
        return func(*args, **kwargs)
    return wrapper


@require_flask
def create_blueprint(
    name: str,
    import_name: str = None,
    url_prefix: Optional[str] = None
) -> "Blueprint":
    """
    Crée un Blueprint Flask standardisé.
    
    Args:
        name: Nom du blueprint (ex: "proxy", "notifications")
        import_name: Nom du module (défaut: __name__ de l'appelant)
        url_prefix: Préfixe URL optionnel (ex: "/api/proxy")
        
    Returns:
        Blueprint Flask configuré
        
    Example:
        >>> bp = create_blueprint("proxy", __name__, "/api/proxy")
    """
    if import_name is None:
        import_name = name
    
    return Blueprint(name, import_name, url_prefix=url_prefix)


@require_flask
def register_blueprint(app, blueprint: "Blueprint", url_prefix: Optional[str] = None) -> None:
    """
    Enregistre un blueprint dans une application Flask.
    
    Args:
        app: Application Flask
        blueprint: Blueprint à enregistrer
        url_prefix: Préfixe URL optionnel (override)
    """
    if url_prefix:
        app.register_blueprint(blueprint, url_prefix=url_prefix)
    else:
        app.register_blueprint(blueprint)


def json_response(
    data: Any = None,
    success: bool = True,
    error: Optional[str] = None,
    status_code: int = 200,
    **kwargs
) -> Tuple[Dict[str, Any], int]:
    """
    Crée une réponse JSON standardisée.
    
    Args:
        data: Données à inclure dans la réponse
        success: Indicateur de succès
        error: Message d'erreur (si échec)
        status_code: Code HTTP
        **kwargs: Champs additionnels à inclure
        
    Returns:
        Tuple (dict, status_code) pour Flask
        
    Example:
        >>> return json_response(data={"items": []}, count=0)
        >>> return json_response(success=False, error="Not found", status_code=404)
    """
    response = {"success": success}
    
    if error:
        response["error"] = error
    
    if data is not None:
        if isinstance(data, dict):
            response.update(data)
        else:
            response["data"] = data
    
    response.update(kwargs)
    
    if HAS_FLASK:
        return jsonify(response), status_code
    return response, status_code


def success_response(data: Any = None, status_code: int = 200, **kwargs):
    """Shortcut pour réponse de succès."""
    return json_response(data=data, success=True, status_code=status_code, **kwargs)


def error_response(error: str, status_code: int = 400, **kwargs):
    """Shortcut pour réponse d'erreur."""
    return json_response(success=False, error=error, status_code=status_code, **kwargs)


def get_json_body() -> Optional[Dict[str, Any]]:
    """
    Récupère le body JSON de la requête courante.
    
    Returns:
        Dict du body JSON ou None si pas de body/erreur
    """
    if not HAS_FLASK or not request:
        return None
    
    try:
        return request.get_json() or {}
    except Exception:
        return None


def get_query_param(key: str, default: Any = None, param_type: type = str) -> Any:
    """
    Récupère un paramètre de query string.
    
    Args:
        key: Nom du paramètre
        default: Valeur par défaut
        param_type: Type attendu (str, int, float, bool)
        
    Returns:
        Valeur du paramètre ou default
    """
    if not HAS_FLASK or not request:
        return default
    
    value = request.args.get(key)
    if value is None:
        return default
    
    try:
        if param_type == bool:
            return value.lower() in ('true', '1', 'yes', 'on')
        return param_type(value)
    except (ValueError, TypeError):
        return default


class FlaskAddonMixin:
    """
    Mixin pour ajouter le support Flask à un add-on.
    
    Ajoute les méthodes pour créer et enregistrer des routes.
    
    Example:
        >>> class MyAddon(BaseAddon, FlaskAddonMixin):
        ...     def __init__(self):
        ...         super().__init__(__file__, "my-addon")
        ...         self.init_flask_routes()
    """
    
    _blueprint: Optional["Blueprint"] = None
    _routes_registered: bool = False
    
    def init_flask_routes(self, url_prefix: Optional[str] = None) -> Optional["Blueprint"]:
        """
        Initialise le blueprint Flask pour cet add-on.
        
        Args:
            url_prefix: Préfixe URL (défaut: /api/{addon_name})
            
        Returns:
            Blueprint ou None si Flask non disponible
        """
        if not HAS_FLASK:
            return None
        
        addon_name = getattr(self, 'name', 'addon')
        prefix = url_prefix or f"/api/{addon_name}"
        
        self._blueprint = create_blueprint(addon_name, __name__, prefix)
        return self._blueprint
    
    @property
    def blueprint(self) -> Optional["Blueprint"]:
        """Retourne le blueprint de l'add-on."""
        return self._blueprint
    
    def register_routes(self, app) -> bool:
        """
        Enregistre les routes dans l'application Flask.
        
        Args:
            app: Application Flask
            
        Returns:
            True si enregistré avec succès
        """
        if not HAS_FLASK:
            return False
        
        if self._blueprint is None:
            return False
        
        if self._routes_registered:
            return True
        
        register_blueprint(app, self._blueprint)
        self._routes_registered = True
        return True
    
    def route(self, rule: str, **options):
        """
        Décorateur pour ajouter une route au blueprint.
        
        Example:
            >>> @addon.route('/list', methods=['GET'])
            >>> def list_items():
            ...     return success_response(items=[])
        """
        if self._blueprint is None:
            raise RuntimeError("Blueprint not initialized. Call init_flask_routes() first.")
        
        return self._blueprint.route(rule, **options)


def create_addon_routes(
    addon_name: str,
    route_definitions: Dict[str, Dict[str, Any]]
) -> Optional["Blueprint"]:
    """
    Crée un blueprint avec des routes définies de manière déclarative.
    
    Args:
        addon_name: Nom de l'add-on
        route_definitions: Dict de routes {path: {handler, methods, ...}}
        
    Returns:
        Blueprint configuré ou None si Flask non disponible
        
    Example:
        >>> routes = {
        ...     '/list': {'handler': list_items, 'methods': ['GET']},
        ...     '/add': {'handler': add_item, 'methods': ['POST']},
        ... }
        >>> bp = create_addon_routes("myapp", routes)
    """
    if not HAS_FLASK:
        return None
    
    bp = create_blueprint(addon_name, __name__, f"/api/{addon_name}")
    
    for path, definition in route_definitions.items():
        handler = definition.get('handler')
        methods = definition.get('methods', ['GET'])
        
        if handler:
            bp.add_url_rule(path, handler.__name__, handler, methods=methods)
    
    return bp


# Export des éléments Flask si disponibles
__all__ = [
    'HAS_FLASK',
    'flask_available',
    'require_flask',
    'create_blueprint',
    'register_blueprint',
    'json_response',
    'success_response',
    'error_response',
    'get_json_body',
    'get_query_param',
    'FlaskAddonMixin',
    'create_addon_routes',
    # Re-exports de Flask si disponible
    'Blueprint',
    'jsonify',
    'request',
    'Response',
]
