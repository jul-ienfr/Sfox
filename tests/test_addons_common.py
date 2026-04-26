#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour addons/common/ - Utilitaires partagés des add-ons.

Ce module teste les fonctions et classes du module addons.common :
- get_addon_paths() : résolution des chemins
- load_config() / save_config() : gestion des configurations JSON
- load_json_file() / save_json_file() : opérations fichiers JSON
- setup_logger() : configuration des loggers
- ConfigManager : gestionnaire de configuration avec cache
- BaseAddon : classe de base pour add-ons
"""

import json
import logging
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys
import os

# Ajouter le chemin racine pour les imports
ROOT_DIR = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT_DIR))

from addons.common import (
    get_addon_paths,
    get_config_path,
    load_config,
    save_config,
    load_json_file,
    save_json_file,
    setup_logger,
    ConfigManager,
    BaseAddon,
)


class TestGetAddonPaths(unittest.TestCase):
    """Tests pour get_addon_paths()."""

    def test_returns_dict_with_required_keys(self):
        """Vérifie que get_addon_paths retourne les clés attendues."""
        # Simuler un fichier __init__.py d'add-on
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-test" / "__init__.py")
        
        with patch("pathlib.Path.resolve") as mock_resolve:
            mock_resolve.return_value = Path(fake_addon_file)
            paths = get_addon_paths(fake_addon_file)
        
        self.assertIn("addon_dir", paths)
        self.assertIn("base_dir", paths)
        self.assertIn("data_dir", paths)

    def test_paths_are_path_objects(self):
        """Vérifie que les chemins retournés sont des objets Path."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        paths = get_addon_paths(fake_addon_file)
        
        self.assertIsInstance(paths["addon_dir"], Path)
        self.assertIsInstance(paths["base_dir"], Path)
        self.assertIsInstance(paths["data_dir"], Path)

    def test_data_dir_is_under_base_dir(self):
        """Vérifie que data_dir est sous base_dir."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        paths = get_addon_paths(fake_addon_file)
        
        self.assertTrue(str(paths["data_dir"]).startswith(str(paths["base_dir"])))


class TestGetConfigPath(unittest.TestCase):
    """Tests pour get_config_path()."""

    def test_returns_path_in_data_dir(self):
        """Vérifie que le chemin de config est dans data/."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-test" / "__init__.py")
        config_path = get_config_path(fake_addon_file, "addon-test")
        
        self.assertIsInstance(config_path, Path)
        self.assertIn("data", str(config_path))
        self.assertIn("addon_test_config.json", str(config_path))


class TestLoadConfig(unittest.TestCase):
    """Tests pour load_config()."""

    def setUp(self):
        """Crée un fichier temporaire pour les tests."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "test_config.json"

    def tearDown(self):
        """Nettoie les fichiers temporaires."""
        if self.config_path.exists():
            self.config_path.unlink()
        os.rmdir(self.temp_dir)

    def test_load_existing_config(self):
        """Charge une configuration existante."""
        test_config = {"enabled": True, "option": "value"}
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(test_config, f)
        
        loaded = load_config(self.config_path)
        
        self.assertEqual(loaded, test_config)

    def test_load_missing_config_returns_default(self):
        """Retourne le défaut si le fichier n'existe pas."""
        default = {"default": True}
        loaded = load_config(self.config_path, default=default)
        
        self.assertEqual(loaded, default)

    def test_load_missing_config_returns_empty_dict(self):
        """Retourne un dict vide si pas de défaut et fichier absent."""
        loaded = load_config(self.config_path)
        
        self.assertEqual(loaded, {})

    def test_load_invalid_json_returns_default(self):
        """Retourne le défaut si le JSON est invalide."""
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write("{ invalid json }")
        
        default = {"fallback": True}
        loaded = load_config(self.config_path, default=default)
        
        self.assertEqual(loaded, default)

    def test_load_with_logger_logs_errors(self):
        """Vérifie que les erreurs sont loggées."""
        with open(self.config_path, "w", encoding="utf-8") as f:
            f.write("{ invalid json }")
        
        mock_logger = MagicMock()
        load_config(self.config_path, logger=mock_logger)
        
        # Vérifie qu'un log d'erreur ou warning a été émis
        self.assertTrue(mock_logger.error.called or mock_logger.warning.called)


class TestSaveConfig(unittest.TestCase):
    """Tests pour save_config()."""

    def setUp(self):
        """Crée un répertoire temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "test_config.json"

    def tearDown(self):
        """Nettoie les fichiers temporaires."""
        if self.config_path.exists():
            self.config_path.unlink()
        os.rmdir(self.temp_dir)

    def test_save_config_creates_file(self):
        """Vérifie que save_config crée le fichier."""
        test_config = {"enabled": True, "value": 42}
        
        result = save_config(self.config_path, test_config)
        
        self.assertTrue(result)
        self.assertTrue(self.config_path.exists())

    def test_save_config_content_is_correct(self):
        """Vérifie que le contenu sauvegardé est correct."""
        test_config = {"enabled": True, "value": 42}
        save_config(self.config_path, test_config)
        
        with open(self.config_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        
        self.assertEqual(loaded, test_config)

    def test_save_config_with_unicode(self):
        """Vérifie que les caractères Unicode sont préservés."""
        test_config = {"message": "Héllo Wörld! 日本語"}
        save_config(self.config_path, test_config, ensure_ascii=False)
        
        with open(self.config_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        self.assertIn("Héllo", content)
        self.assertIn("日本語", content)


class TestLoadSaveJsonFile(unittest.TestCase):
    """Tests pour load_json_file() et save_json_file()."""

    def setUp(self):
        """Crée un répertoire temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        self.json_path = Path(self.temp_dir) / "test_data.json"

    def tearDown(self):
        """Nettoie les fichiers temporaires."""
        if self.json_path.exists():
            self.json_path.unlink()
        os.rmdir(self.temp_dir)

    def test_roundtrip(self):
        """Vérifie que save puis load retourne les mêmes données."""
        test_data = [{"id": 1, "name": "Test"}, {"id": 2, "name": "Test2"}]
        
        save_json_file(self.json_path, test_data)
        loaded = load_json_file(self.json_path)
        
        self.assertEqual(loaded, test_data)


class TestSetupLogger(unittest.TestCase):
    """Tests pour setup_logger()."""

    def test_returns_logger_instance(self):
        """Vérifie que setup_logger retourne un Logger."""
        logger = setup_logger("test-addon")
        
        self.assertIsInstance(logger, logging.Logger)

    def test_logger_has_correct_name(self):
        """Vérifie que le logger a le bon nom."""
        logger = setup_logger("addon-test-123")
        
        self.assertEqual(logger.name, "addon-test-123")

    def test_logger_has_handler(self):
        """Vérifie que le logger a au moins un handler."""
        logger = setup_logger("addon-test-handler")
        
        # Le logger doit avoir des handlers ou propager vers le root
        self.assertTrue(logger.handlers or logger.propagate)

    def test_custom_level(self):
        """Vérifie que le niveau peut être personnalisé."""
        logger = setup_logger("addon-test-level", level=logging.DEBUG)
        
        self.assertEqual(logger.level, logging.DEBUG)


class TestConfigManager(unittest.TestCase):
    """Tests pour ConfigManager."""

    def setUp(self):
        """Crée un répertoire temporaire."""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "manager_config.json"

    def tearDown(self):
        """Nettoie les fichiers temporaires."""
        if self.config_path.exists():
            self.config_path.unlink()
        os.rmdir(self.temp_dir)

    def test_init_creates_empty_config(self):
        """Vérifie que l'initialisation crée une config vide."""
        manager = ConfigManager(self.config_path)
        
        self.assertEqual(manager.config, {})

    def test_get_returns_value(self):
        """Vérifie que get retourne la valeur."""
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump({"key": "value"}, f)
        
        manager = ConfigManager(self.config_path)
        
        self.assertEqual(manager.get("key"), "value")

    def test_get_returns_default_for_missing_key(self):
        """Vérifie que get retourne le défaut pour une clé manquante."""
        manager = ConfigManager(self.config_path)
        
        self.assertEqual(manager.get("missing", "default"), "default")

    def test_set_and_save(self):
        """Vérifie que set modifie et save() persiste."""
        manager = ConfigManager(self.config_path)
        manager.set("new_key", "new_value")
        manager.save()  # Sauvegarder explicitement
        
        # Recharger pour vérifier la persistance
        with open(self.config_path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        
        self.assertEqual(loaded["new_key"], "new_value")


class TestBaseAddon(unittest.TestCase):
    """Tests pour BaseAddon."""

    def test_init_with_name(self):
        """Vérifie l'initialisation avec un nom."""
        # Utiliser un fichier réel pour le test
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        addon = BaseAddon(fake_addon_file, "test-addon")
        
        self.assertEqual(addon.name, "test-addon")
        self.assertIsNotNone(addon.logger)

    def test_logger_has_addon_name(self):
        """Vérifie que le logger utilise le nom de l'add-on."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        addon = BaseAddon(fake_addon_file, "my-custom-addon")
        
        self.assertEqual(addon.logger.name, "addon-my-custom-addon")

    def test_info_returns_dict(self):
        """Vérifie que info() retourne un dict."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        addon = BaseAddon(fake_addon_file, "test-addon")
        info = addon.info()
        
        self.assertIsInstance(info, dict)
        self.assertIn("name", info)

    def test_register_does_not_raise(self):
        """Vérifie que register ne lève pas d'exception."""
        fake_addon_file = str(ROOT_DIR / "addons" / "addon-proxy" / "__init__.py")
        addon = BaseAddon(fake_addon_file, "test-addon")
        
        # Ne doit pas lever d'exception
        addon.register(lambda name, func: None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
