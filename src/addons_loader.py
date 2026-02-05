#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Système de chargement d'add-ons - gestion dynamique des plugins/extensions.
Core → charge addons activés → expose hooks → add-ons s'enregistrent
"""

import json
import logging
import importlib
import sys
from pathlib import Path
from typing import Dict, List, Callable, Any, Optional

logger = logging.getLogger(__name__)

# ====================================
# HOOKS DISPONIBLES
# ====================================

class HooksManager:
    """Gestionnaire centralisé des hooks pour le système add-ons"""
    
    def __init__(self):
        self.hooks: Dict[str, List[Callable]] = {
            # Hooks d'exécution checkout
            "before_run": [],
            "after_run": [],
            "before_phase": [],
            "after_phase": [],
            "before_step": [],
            "after_step": [],
            "on_step_failure": [],
            "on_checkout_success": [],
            "on_checkout_failure": [],
            
            # Hooks enregistrement
            "on_session_recorded": [],
            "on_auto_generated": [],
            "on_config_generated": [],
            
            # Hooks config
            "config_loaded": [],
            "config_validating": [],
            
            # Hooks système
            "on_error": [],
            "on_notification": [],
        }
    
    def hook(self, hook_name: str):
        """Décorateur pour enregistrer une fonction sur un hook"""
        def decorator(func):
            if hook_name not in self.hooks:
                logger.warning(f"Hook '{hook_name}' non reconnu")
                return func
            self.hooks[hook_name].append(func)
            logger.debug(f"Fonction enregistrée sur hook '{hook_name}'")
            return func
        return decorator
    
    def register(self, hook_name: str, func: Callable):
        """Enregistrer une fonction sur un hook"""
        if hook_name not in self.hooks:
            logger.warning(f"Hook '{hook_name}' non reconnu")
            return
        self.hooks[hook_name].append(func)
    
    def trigger(self, hook_name: str, **kwargs) -> List[Any]:
        """Déclencher un hook et retourner les résultats"""
        if hook_name not in self.hooks:
            logger.warning(f"Hook '{hook_name}' n'existe pas")
            return []
        
        results = []
        for func in self.hooks[hook_name]:
            try:
                result = func(**kwargs)
                results.append(result)
            except Exception as e:
                logger.error(f"Erreur hook '{hook_name}' func '{func.__name__}': {e}")
        
        return results
    
    def list_hooks(self) -> Dict[str, int]:
        """Lister tous les hooks et le nombre de fonctions enregistrées"""
        return {name: len(funcs) for name, funcs in self.hooks.items()}


# Instance globale
hooks_manager = HooksManager()


# ====================================
# CHARGEMENT D'ADD-ONS
# ====================================

class AddonsLoader:
    """Charge les add-ons activés et gère leur cycle de vie"""
    
    def __init__(self, addons_dir: Path = None, config_path: Path = None):
        self.addons_dir = addons_dir or Path(__file__).parent.parent / "addons"
        self.config_path = config_path or Path(__file__).parent.parent / "addons" / "addons.json"
        self.loaded_addons: Dict[str, Dict[str, Any]] = {}
    
    def load_config(self) -> Dict[str, Any]:
        """Charger la config des add-ons activés"""
        if not self.config_path.exists():
            logger.warning(f"Config add-ons non trouvée: {self.config_path}")
            return {"addons_enabled": []}
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Erreur chargement config add-ons: {e}")
            return {"addons_enabled": []}
    
    def load_manifest(self, addon_name: str) -> Optional[Dict[str, Any]]:
        """Charger le manifest d'un add-on"""
        manifest_path = self.addons_dir / f"addon-{addon_name}" / "manifest.json"
        
        if not manifest_path.exists():
            logger.warning(f"Manifest add-on non trouvé: {manifest_path}")
            return None
        
        try:
            with open(manifest_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Erreur chargement manifest {addon_name}: {e}")
            return None
    
    def check_dependencies(self, manifest: Dict[str, Any]) -> bool:
        """Vérifier que les dépendances sont satisfaites"""
        deps = manifest.get("dependencies", [])
        for dep in deps:
            try:
                importlib.import_module(dep)
            except ImportError:
                logger.error(f"Dépendance manquante: {dep}")
                return False
        return True
    
    def load_addon(self, addon_name: str) -> bool:
        """Charger un add-on"""
        logger.info(f"Chargement add-on: {addon_name}")
        
        # Charger manifest
        manifest = self.load_manifest(addon_name)
        if not manifest:
            return False
        
        # Vérifier dépendances
        if not self.check_dependencies(manifest):
            logger.error(f"Dépendances manquantes pour {addon_name}")
            return False
        
        # Importer le module
        try:
            module_name = f"addons.addon-{addon_name}"
            if module_name not in sys.modules:
                addon_module = importlib.import_module(module_name)
            else:
                addon_module = sys.modules[module_name]
            
            # Appeler la fonction register_hooks si elle existe
            if hasattr(addon_module, 'register_hooks'):
                addon_module.register_hooks(hooks_manager)
            
            self.loaded_addons[addon_name] = {
                "manifest": manifest,
                "module": addon_module,
                "status": "loaded"
            }
            
            logger.info(f"✅ Add-on chargé: {addon_name}")
            return True
        
        except Exception as e:
            logger.error(f"Erreur import add-on {addon_name}: {e}")
            return False
    
    def load_all(self) -> Dict[str, bool]:
        """Charger tous les add-ons activés"""
        config = self.load_config()
        enabled = config.get("addons_enabled", [])
        
        logger.info(f"Add-ons activés: {enabled}")
        
        results = {}
        for addon in enabled:
            # Normaliser le nom (addon-monitoring → monitoring)
            addon_name = addon.replace("addon-", "")
            results[addon_name] = self.load_addon(addon_name)
        
        return results
    
    def get_addon(self, addon_name: str) -> Optional[Dict[str, Any]]:
        """Récupérer info sur un add-on chargé"""
        return self.loaded_addons.get(addon_name)
    
    def list_loaded(self) -> Dict[str, str]:
        """Lister tous les add-ons chargés"""
        return {name: info.get("status", "unknown") for name, info in self.loaded_addons.items()}


# Instance globale
addons_loader = AddonsLoader()


# ====================================
# UTILISATION
# ====================================

def initialize_addons() -> AddonsLoader:
    """Initialiser le système d'add-ons au démarrage"""
    logger.info("🚀 Initialisation système add-ons")
    
    loader = AddonsLoader()
    results = loader.load_all()
    
    # Afficher résumé
    loaded = sum(1 for v in results.values() if v)
    total = len(results)
    
    logger.info(f"📦 Add-ons: {loaded}/{total} chargés")
    logger.debug(f"Hooks disponibles: {hooks_manager.list_hooks()}")
    
    return loader


if __name__ == "__main__":
    # Test standalone
    logging.basicConfig(level=logging.INFO)
    
    loader = initialize_addons()
    print(f"✅ Chargement terminé")
    print(f"Hooks: {hooks_manager.list_hooks()}")
    print(f"Add-ons: {loader.list_loaded()}")
