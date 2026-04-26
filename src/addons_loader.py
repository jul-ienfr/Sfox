#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Système de chargement d'add-ons - gestion dynamique des plugins/extensions.
Core → charge addons activés → expose hooks → add-ons s'enregistrent
"""

import json
import logging
import importlib
import importlib.util
import subprocess
import sys
import threading
import concurrent.futures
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
            "before_checkout": [],  # Hook avant le démarrage du checkout
            "before_phase": [],
            "after_phase": [],
            "before_step": [],
            "after_step": [],
            "on_step_failure": [],
            "on_checkout_success": [],
            "on_checkout_failure": [],
            "on_success": [],  # Alias pour on_checkout_success (compatibilité addons)
            "on_failure": [],  # Alias pour on_checkout_failure (compatibilité addons)
            
            # Hooks enregistrement
            "on_session_recorded": [],
            "on_auto_generated": [],
            "on_config_generated": [],
            
            # Hooks config
            "config_loaded": [],
            "config_validating": [],
            
            # Hooks profil
            "on_profile_create": [],  # Quand un profil est créé
            "on_profile_update": [],  # Quand un profil est modifié
            "on_profile_delete": [],  # Quand un profil est supprimé
            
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
            self.hooks[hook_name] = []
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

# Mapping pip name → import name pour les packages dont le nom diffère
_PIP_IMPORT_MAP = {
    "scikit-learn": "sklearn",
    "google-genai": "google.genai",
    "Pillow": "PIL",
    "python-dateutil": "dateutil",
    "beautifulsoup4": "bs4",
    "pyyaml": "yaml",
    "PyJWT": "jwt",
}


def _pip_to_import(pkg_name: str) -> str:
    """Convertir un nom pip en nom d'import Python."""
    if pkg_name in _PIP_IMPORT_MAP:
        return _PIP_IMPORT_MAP[pkg_name]
    # Convention standard : tirets → underscores (ex: price-parser → price_parser)
    return pkg_name.replace("-", "_")


class AddonsLoader:
    """Charge les add-ons activés et gère leur cycle de vie"""
    
    def __init__(self, addons_dir: Path = None, config_path: Path = None):
        self.addons_dir = addons_dir or Path(__file__).parent.parent / "addons"
        self.config_path = config_path or Path(__file__).parent.parent / "addons" / "addons.json"
        self.loaded_addons: Dict[str, Dict[str, Any]] = {}
        self._failed_addons: set = set()  # Cache des addons dont le chargement a échoué
        self._addons_lock = threading.Lock()       # Protège loaded_addons et _failed_addons
        self._sys_modules_lock = threading.Lock()  # Protège sys.modules lors du chargement
    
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
    
    def check_dependencies(self, manifest: Dict[str, Any], visited: set = None) -> bool:
        """Vérifier que les dépendances sont satisfaites.
        
        Gère deux types de dépendances:
        - Addons: noms commençant par 'addon-' (ex: addon-monitoring)
        - Packages Python: noms de modules Python (ex: psutil)
        
        Args:
            manifest: Manifest de l'addon à vérifier
            visited: Set des addons déjà visités (pour détecter cycles)
        
        Returns:
            True si toutes les dépendances sont satisfaites
        """
        if visited is None:
            visited = set()
        
        addon_id = manifest.get("id", manifest.get("name", "unknown"))
        
        # Détecter les dépendances circulaires
        if addon_id in visited:
            logger.error(f"Dépendance circulaire détectée: {addon_id} (chaîne: {' -> '.join(visited)} -> {addon_id})")
            return False
        
        visited.add(addon_id)
        deps = manifest.get("dependencies", [])
        
        for dep in deps:
            if dep.startswith("addon-"):
                # C'est une dépendance vers un autre addon
                addon_name = dep.replace("addon-", "")
                
                # Vérifier si l'addon est déjà chargé
                if addon_name in self.loaded_addons:
                    continue  # Déjà chargé, OK
                
                # Vérifier si l'addon existe sur le disque
                addon_init_path = self.addons_dir / dep / "__init__.py"
                if not addon_init_path.exists():
                    logger.warning(f"Dépendance addon non trouvée: {dep} (sera chargée si disponible)")
                    # Ne pas bloquer - l'addon sera peut-être chargé plus tard
                    continue
                
                # Charger le manifest de la dépendance pour vérifier les cycles
                dep_manifest = self.load_manifest(addon_name)
                if dep_manifest:
                    # Vérification récursive avec le set de visited
                    if not self.check_dependencies(dep_manifest, visited.copy()):
                        logger.error(f"Échec vérification dépendances de {dep}")
                        return False
            else:
                # C'est un package Python standard
                try:
                    importlib.import_module(dep)
                except ImportError:
                    logger.error(f"Dépendance Python manquante: {dep}")
                    return False
        
        return True
    
    def install_optional_dependencies(self, manifest: Dict[str, Any]) -> Dict[str, bool]:
        """Installer les optional_dependencies du manifest si absentes.

        Returns:
            Dict package_name → True si installé/déjà présent, False si échec.
        """
        opt_deps = manifest.get("optional_dependencies", [])
        if not opt_deps:
            return {}

        results: Dict[str, bool] = {}
        for dep_spec in opt_deps:
            # Extraire le nom du package (avant >=, <, ==, etc.)
            pkg_name = dep_spec.split(">")[0].split("<")[0].split("=")[0].split("!")[0].strip()

            # Les dépendances addon- sont des addons locaux, pas des packages PyPI
            if pkg_name.startswith("addon-"):
                addon_init = self.addons_dir / pkg_name / "__init__.py"
                if addon_init.exists():
                    results[pkg_name] = True
                else:
                    logger.debug(f"Addon optionnel non trouvé localement: {pkg_name}")
                    results[pkg_name] = False
                continue

            # Résoudre le nom d'import (pip name ≠ import name pour certains packages)
            import_name = _pip_to_import(pkg_name)
            try:
                importlib.import_module(import_name)
                results[pkg_name] = True
                continue
            except ImportError:
                pass

            # Pas installé → pip install
            logger.info(f"📦 Installation dépendance optionnelle: {dep_spec}")
            try:
                subprocess.check_call(
                    [sys.executable, "-m", "pip", "install", dep_spec, "--quiet"],
                    timeout=120,
                )
                # Vérifier que ça marche maintenant
                importlib.import_module(import_name)
                results[pkg_name] = True
                logger.info(f"✅ {pkg_name} installé avec succès")
            except Exception as e:
                logger.warning(f"⚠️ Impossible d'installer {dep_spec}: {e}")
                results[pkg_name] = False

        return results

    def load_addon(self, addon_name: str) -> bool:
        """Charger un add-on (thread-safe)"""
        # Déjà chargé ? (lecture rapide sans lock)
        if addon_name in self.loaded_addons:
            return True
        # Déjà échoué ? Ne pas re-tenter ni re-logger
        if addon_name in self._failed_addons:
            return False

        logger.info(f"Chargement add-on: {addon_name}")

        # Charger manifest
        manifest = self.load_manifest(addon_name)
        if not manifest:
            with self._addons_lock:
                self._failed_addons.add(addon_name)
            return False

        # Dépendances optionnelles absentes → logger INFO et continuer, sans pip install
        opt_deps = manifest.get("optional_dependencies", [])
        for dep_spec in opt_deps:
            pkg_name = dep_spec.split(">")[0].split("<")[0].split("=")[0].split("!")[0].strip()
            if pkg_name.startswith("addon-"):
                continue  # Addon local, pas de vérification PyPI
            import_name = _pip_to_import(pkg_name)
            try:
                importlib.import_module(import_name)
            except ImportError:
                logger.info(
                    f"Dépendance optionnelle absente pour {addon_name}: {pkg_name} "
                    f"(fonctionnalités réduites — installez-la manuellement si nécessaire)"
                )

        # Vérifier dépendances obligatoires
        if not self.check_dependencies(manifest):
            logger.error(f"Dépendances manquantes pour {addon_name}")
            with self._addons_lock:
                self._failed_addons.add(addon_name)
            return False

        # Importer le module via spec_from_file_location (évite les problèmes de tirets et de package)
        try:
            addon_init_path = self.addons_dir / f"addon-{addon_name}" / "__init__.py"
            module_name = f"addon_{addon_name.replace('-', '_')}"

            if not addon_init_path.exists():
                logger.error(f"Fichier __init__.py manquant: {addon_init_path}")
                with self._addons_lock:
                    self._failed_addons.add(addon_name)
                return False

            # Charger via spec_from_file_location (fonctionne avec les noms contenant des tirets)
            # sys.modules est protégé pour éviter les races entre threads
            with self._sys_modules_lock:
                if module_name not in sys.modules:
                    spec = importlib.util.spec_from_file_location(module_name, addon_init_path)
                    if not spec or not spec.loader:
                        logger.error(f"Impossible de créer spec pour {addon_name}")
                        with self._addons_lock:
                            self._failed_addons.add(addon_name)
                        return False
                    addon_module = importlib.util.module_from_spec(spec)
                    sys.modules[module_name] = addon_module
                    if addon_name not in sys.modules:
                        sys.modules[addon_name] = addon_module  # Compatibility with hyphenated imports
                    spec.loader.exec_module(addon_module)
                else:
                    addon_module = sys.modules[module_name]
                    if addon_name not in sys.modules:
                        sys.modules[addon_name] = addon_module

            # Appeler la fonction register_hooks si elle existe
            if hasattr(addon_module, 'register_hooks'):
                addon_module.register_hooks(hooks_manager)
            # Appeler register() si elle existe (certains addons utilisent register() au lieu de register_hooks())
            elif hasattr(addon_module, 'register'):
                addon_module.register(hooks_manager.register)

            with self._addons_lock:
                self.loaded_addons[addon_name] = {
                    "manifest": manifest,
                    "module": addon_module,
                    "status": "loaded"
                }

            logger.info(f"✅ Add-on chargé: {addon_name}")
            return True

        except Exception as e:
            logger.error(f"Erreur import add-on {addon_name}: {e}")
            with self._addons_lock:
                self._failed_addons.add(addon_name)
            return False
    
    def load_all(self) -> Dict[str, bool]:
        """Charger tous les add-ons activés en parallèle (max 8 workers)."""
        config = self.load_config()
        enabled = config.get("addons_enabled", [])

        logger.info(f"Add-ons activés: {enabled}")

        # Normaliser les noms une seule fois
        addon_names = [addon.replace("addon-", "") for addon in enabled]

        results: Dict[str, bool] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            future_to_name = {
                executor.submit(self.load_addon, name): name
                for name in addon_names
            }
            for future in concurrent.futures.as_completed(future_to_name):
                name = future_to_name[future]
                try:
                    results[name] = future.result()
                except Exception as e:
                    logger.error(f"Erreur inattendue lors du chargement de {name}: {e}")
                    results[name] = False

        return results

    def get_or_load_addon(self, addon_name: str) -> Optional[Dict[str, Any]]:
        """Retourner l'addon s'il est déjà chargé, sinon le charger à la demande (lazy loading).

        Permet d'obtenir un addon sans appeler load_all() au préalable.

        Args:
            addon_name: Nom de l'addon (sans le préfixe 'addon-'), ex: 'monitoring'

        Returns:
            Dict avec les infos de l'addon (manifest, module, status) ou None si échec.
        """
        # Lecture rapide sans lock (cas le plus fréquent)
        addon = self.loaded_addons.get(addon_name)
        if addon is not None:
            return addon

        # Pas encore chargé → tenter le chargement à la demande
        logger.info(f"Lazy loading add-on: {addon_name}")
        success = self.load_addon(addon_name)
        if success:
            return self.loaded_addons.get(addon_name)
        return None
    
    def get_addon(self, addon_name: str) -> Optional[Dict[str, Any]]:
        """Récupérer info sur un add-on chargé"""
        return self.loaded_addons.get(addon_name)
    
    def list_loaded(self) -> Dict[str, str]:
        """Lister tous les add-ons chargés"""
        return {name: info.get("status", "unknown") for name, info in self.loaded_addons.items()}


# Instance globale
addons_loader = AddonsLoader()


# ====================================
# FONCTIONS PUBLIQUES
# ====================================

def load_addons() -> Dict[str, bool]:
    """Wrapper pour charger tous les add-ons activés.
    
    Returns:
        Dict avec nom add-on → succès (True/False)
    """
    return addons_loader.load_all()


def get_i18n_message(key: str, default: str = None) -> str:
    """Récupère un message traduit depuis l'addon-i18n.
    
    Args:
        key: Clé du message à traduire
        default: Valeur par défaut si non trouvée
        
    Returns:
        Message traduit ou default
    """
    try:
        i18n_addon = addons_loader.get_addon("i18n")
        if i18n_addon:
            module = i18n_addon.get("module")
            if module and hasattr(module, "get_message"):
                # Note: get_message(key, locale) - ne pas passer default comme locale!
                result = module.get_message(key)
                # Si le résultat est différent de la clé, c'est une traduction valide
                if result and result != key:
                    return result
    except Exception:
        pass
    return default if default is not None else key


def emit_hook(hook_name: str, **kwargs) -> List[Any]:
    """Déclenche un hook et retourne les résultats.
    
    Args:
        hook_name: Nom du hook à déclencher
        **kwargs: Arguments à passer aux fonctions du hook
        
    Returns:
        Liste des résultats de chaque fonction du hook
    """
    return hooks_manager.trigger(hook_name, **kwargs)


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
