#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Packaging : scripts et doc pour PyInstaller / Docker.
Voir addons/addon-packaging/README.md pour les commandes.
"""

import logging
import shutil
from pathlib import Path

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-packaging")


def check_pyinstaller() -> bool:
    """Vérifie si PyInstaller est disponible."""
    try:
        import PyInstaller
        return True
    except ImportError:
        return False


def check_docker() -> bool:
    """Vérifie si Docker est disponible."""
    return shutil.which("docker") is not None


def get_packaging_status() -> dict:
    """Retourne l'état des outils de packaging disponibles."""
    return {
        "pyinstaller_available": check_pyinstaller(),
        "docker_available": check_docker(),
        "readme_path": str(_ADDON_DIR / "README.md"),
        "scripts_dir": str(_BASE_DIR / "scripts")
    }


def register(register_hook):
    """
    Enregistrement add-on Packaging.
    
    Cet add-on fournit de la documentation et des utilitaires pour le packaging.
    Les scripts de packaging sont dans scripts/ et la doc dans addons/addon-packaging/README.md.
    """
    status = get_packaging_status()
    
    if not status["pyinstaller_available"]:
        _logger.info("PyInstaller non installé - packaging .exe non disponible")
    
    if not status["docker_available"]:
        _logger.info("Docker non trouvé - packaging container non disponible")
    
    _logger.debug("Addon-packaging initialisé")
