#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour addons/common/flask_utils.py - Utilitaires Flask.

Ce module teste les fonctions et classes du module addons.common.flask_utils :
- flask_available() : vérification de la disponibilité de Flask
- require_flask() : décorateur pour fonctions nécessitant Flask
- create_blueprint() / register_blueprint() : création de blueprints
- json_response() / success_response() / error_response() : réponses JSON
- FlaskAddonMixin : mixin pour add-ons avec Flask
"""

import json
import unittest
from unittest.mock import patch, MagicMock
import sys
from pathlib import Path

# Ajouter le chemin racine pour les imports
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))

from addons.common.flask_utils import (
    flask_available,
    require_flask,
    json_response,
    success_response,
    error_response,
    HAS_FLASK,
)


class TestFlaskAvailable(unittest.TestCase):
    """Tests pour flask_available()."""

    def test_returns_boolean(self):
        """Vérifie que flask_available retourne un booléen."""
        result = flask_available()
        
        self.assertIsInstance(result, bool)

    def test_matches_has_flask(self):
        """Vérifie que flask_available() correspond à HAS_FLASK."""
        self.assertEqual(flask_available(), HAS_FLASK)


class TestRequireFlask(unittest.TestCase):
    """Tests pour le décorateur require_flask()."""

    def test_decorator_returns_callable(self):
        """Vérifie que le décorateur retourne un callable."""
        @require_flask
        def test_func():
            return "result"
        
        self.assertTrue(callable(test_func))

    def test_decorated_function_without_flask(self):
        """Vérifie le comportement sans Flask."""
        @require_flask
        def test_func():
            return "result"
        
        if not HAS_FLASK:
            # Sans Flask, doit retourner None ou lever une exception
            result = test_func()
            self.assertIsNone(result)
        else:
            # Avec Flask, doit fonctionner normalement
            result = test_func()
            self.assertEqual(result, "result")


@unittest.skipIf(HAS_FLASK, "Ces tests sont pour le mode sans contexte Flask")
class TestJsonResponseWithoutFlask(unittest.TestCase):
    """Tests pour json_response() sans contexte Flask."""

    def test_json_response_without_context(self):
        """Vérifie que json_response fonctionne ou échoue gracieusement."""
        # Sans contexte Flask, la fonction doit soit fonctionner soit lever une erreur
        try:
            result = json_response({"key": "value"})
            # Si ça fonctionne, vérifier le format
            self.assertIsInstance(result, tuple)
        except RuntimeError:
            # Attendu sans contexte Flask
            pass


@unittest.skipIf(HAS_FLASK, "Ces tests sont pour le mode sans contexte Flask")
class TestSuccessResponseWithoutContext(unittest.TestCase):
    """Tests pour success_response() sans contexte Flask."""

    def test_success_response_behavior(self):
        """Vérifie le comportement de success_response."""
        try:
            response, status = success_response({"data": "test"})
            self.assertEqual(status, 200)
        except RuntimeError:
            # Attendu sans contexte Flask
            pass


@unittest.skipIf(HAS_FLASK, "Ces tests sont pour le mode sans contexte Flask")
class TestErrorResponseWithoutContext(unittest.TestCase):
    """Tests pour error_response() sans contexte Flask."""

    def test_error_response_behavior(self):
        """Vérifie le comportement de error_response."""
        try:
            _, status = error_response("Erreur test")
            self.assertIn(status, [400, 500])
        except RuntimeError:
            # Attendu sans contexte Flask
            pass


class TestFlaskImports(unittest.TestCase):
    """Tests pour les imports Flask conditionnels."""

    def test_blueprint_import(self):
        """Vérifie l'import de Blueprint."""
        from addons.common.flask_utils import Blueprint
        
        if HAS_FLASK:
            self.assertIsNotNone(Blueprint)
        else:
            self.assertIsNone(Blueprint)

    def test_request_import(self):
        """Vérifie l'import de request."""
        from addons.common.flask_utils import request
        
        if HAS_FLASK:
            self.assertIsNotNone(request)
        else:
            self.assertIsNone(request)

    def test_jsonify_import(self):
        """Vérifie l'import de jsonify."""
        from addons.common.flask_utils import jsonify
        
        if HAS_FLASK:
            self.assertIsNotNone(jsonify)
        else:
            self.assertIsNone(jsonify)


class TestCreateBlueprint(unittest.TestCase):
    """Tests pour create_blueprint()."""

    def test_returns_blueprint_or_none(self):
        """Vérifie que create_blueprint retourne un Blueprint ou None."""
        from addons.common.flask_utils import create_blueprint
        
        result = create_blueprint("test_bp")
        
        if HAS_FLASK:
            self.assertIsNotNone(result)
        else:
            self.assertIsNone(result)

    def test_with_url_prefix(self):
        """Vérifie la création avec un préfixe URL."""
        from addons.common.flask_utils import create_blueprint
        
        result = create_blueprint("test_bp", url_prefix="/api/test")
        
        if HAS_FLASK:
            self.assertEqual(result.url_prefix, "/api/test")


class TestFlaskAddonMixin(unittest.TestCase):
    """Tests pour FlaskAddonMixin."""

    def test_mixin_has_blueprint_property(self):
        """Vérifie que le mixin a la propriété blueprint."""
        from addons.common.flask_utils import FlaskAddonMixin
        
        class TestAddon(FlaskAddonMixin):
            name = "test-addon"
        
        addon = TestAddon()
        
        # La propriété doit exister (peut être None si Flask non installé)
        self.assertTrue(hasattr(addon, 'blueprint') or hasattr(addon, 'get_blueprint'))


if __name__ == "__main__":
    unittest.main(verbosity=2)
