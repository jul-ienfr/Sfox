#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon JSON Editor - Éditeur JSON universel avec Monaco Editor
Permet d'éditer tous les fichiers JSON du projet (data/, site_configs/, addons/)
"""

import json
import os
from pathlib import Path
from typing import Optional, Dict, Any, List

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIGS_DIR = _BASE_DIR / "site_configs"
_ADDONS_DIR = _BASE_DIR / "addons"
_logger = setup_logger("addon-json-editor")

# Dossiers autorisés pour l'édition
_ALLOWED_DIRS = {
    "data": _DATA_DIR,
    "site_configs": _CONFIGS_DIR,
    "addons": _ADDONS_DIR
}


def register_dashboard_hooks(dashboard_instance):
    """Enregistre les hooks du dashboard pour cet addon."""
    
    def register_routes():
        """Enregistre les routes API pour le JSON Editor."""
        handler = dashboard_instance.__class__
        
        # Route: Browse fichiers
        handler._api_json_browse = staticmethod(_api_json_browse)
        
        # Route: Read fichier
        handler._api_json_read = staticmethod(_api_json_read)
        
        # Route: Write fichier
        handler._api_json_write = staticmethod(_api_json_write)
        
        # Route: Delete fichier
        handler._api_json_delete = staticmethod(_api_json_delete)
        
        # Route: Validate JSON
        handler._api_json_validate = staticmethod(_api_json_validate)
        
        # Route: Create fichier
        handler._api_json_create = staticmethod(_api_json_create)
        
        # Route: Rename fichier
        handler._api_json_rename = staticmethod(_api_json_rename)
        
        # Route: Search dans fichiers
        handler._api_json_search = staticmethod(_api_json_search)
    
    register_routes()
    
    return {
        "name": "JSON Editor",
        "version": "1.0.0",
        "description": "Éditeur JSON universel avec Monaco Editor",
        "icon": "📁",
        "routes": [
            "/api/json/browse",
            "/api/json/read",
            "/api/json/write",
            "/api/json/delete",
            "/api/json/validate",
            "/api/json/create",
            "/api/json/rename",
            "/api/json/search"
        ]
    }


def _sanitize_path(path_str: str) -> Optional[Path]:
    """Valide et sanitize un chemin pour éviter les path traversal attacks."""
    try:
        # Retirer les caractères dangereux
        path_str = path_str.replace("..", "").replace("~", "")
        
        # Déterminer le dossier racine
        if path_str.startswith("data/"):
            root = _DATA_DIR
            relative = path_str[5:]
        elif path_str.startswith("site_configs/"):
            root = _CONFIGS_DIR
            relative = path_str[14:]
        elif path_str.startswith("addons/"):
            root = _ADDONS_DIR
            relative = path_str[7:]
        else:
            return None
        
        # Construire le chemin complet
        full_path = root / relative
        
        # Vérifier que le chemin est bien dans le dossier autorisé
        try:
            full_path.resolve().relative_to(root.resolve())
        except ValueError:
            return None
        
        return full_path
    except Exception:
        return None


def _api_json_browse(path: str = "data") -> Dict[str, Any]:
    """
    API: Browse un dossier et retourne la liste des fichiers JSON.
    
    Args:
        path: Chemin du dossier (data, site_configs, addons) ou sous-dossier
    
    Returns:
        Dict avec files (liste), folders (sous-dossiers)
    """
    try:
        # Déterminer le dossier racine
        if path == "data":
            root = _DATA_DIR
        elif path == "site_configs":
            root = _CONFIGS_DIR
        elif path == "addons":
            root = _ADDONS_DIR
        else:
            # Pour les sous-dossiers, sanitizer le chemin complet
            full_path = _sanitize_path(path)
            if full_path is None or not full_path.is_dir():
                return {"error": "Invalid path", "files": [], "folders": []}
            root = full_path
        
        if not root.exists():
            return {"files": [], "folders": []}
        
        files = []
        folders = []
        
        # Lister les éléments du dossier
        for item in root.iterdir():
            if item.is_file() and item.suffix == ".json":
                files.append({
                    "name": item.name,
                    "path": str(item.relative_to(_BASE_DIR)),
                    "size": item.stat().st_size,
                    "modified": item.stat().st_mtime
                })
            elif item.is_dir() and not item.name.startswith("_") and not item.name.startswith("."):
                folders.append({
                    "name": item.name,
                    "path": str(item.relative_to(_BASE_DIR))
                })
        
        # Trier par nom
        files.sort(key=lambda x: x["name"])
        folders.sort(key=lambda x: x["name"])
        
        return {"files": files, "folders": folders}
    
    except Exception as e:
        return {"error": str(e), "files": [], "folders": []}


def _api_json_read(path: str) -> Dict[str, Any]:
    """
    API: Lit un fichier JSON et retourne son contenu.
    
    Args:
        path: Chemin relatif depuis la racine du projet
    
    Returns:
        Dict avec content (données JSON) ou error
    """
    try:
        full_path = _sanitize_path(path)
        if full_path is None or not full_path.exists():
            return {"error": "File not found or invalid path"}
        
        with open(full_path, "r", encoding="utf-8") as f:
            content = json.load(f)
        
        return {
            "content": content,
            "path": path,
            "name": full_path.name,
            "size": full_path.stat().st_size
        }
    
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON: {str(e)}"}
    except Exception as e:
        return {"error": str(e)}


def _api_json_write(path: str, content: Any, create_backup: bool = True) -> Dict[str, Any]:
    """
    API: Écrit du contenu JSON dans un fichier.
    
    Args:
        path: Chemin relatif depuis la racine du projet
        content: Contenu JSON à écrire
        create_backup: Créer une sauvegarde avant écrasement
    
    Returns:
        Dict avec success ou error
    """
    try:
        full_path = _sanitize_path(path)
        if full_path is None:
            return {"error": "Invalid path"}
        
        # Créer une sauvegarde si demandé et fichier existe
        if create_backup and full_path.exists():
            backup_path = full_path.with_suffix(f"{full_path.suffix}.bak")
            import shutil
            shutil.copy2(full_path, backup_path)
        
        # Créer les dossiers parents si nécessaire
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Écrire le fichier avec indentation
        with open(full_path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        return {
            "success": True,
            "path": path,
            "backup_created": create_backup and full_path.with_suffix(f"{full_path.suffix}.bak").exists()
        }
    
    except Exception as e:
        return {"error": str(e)}


def _api_json_delete(path: str, create_backup: bool = True) -> Dict[str, Any]:
    """
    API: Supprime un fichier JSON.
    
    Args:
        path: Chemin relatif depuis la racine du projet
        create_backup: Créer une sauvegarde avant suppression
    
    Returns:
        Dict avec success ou error
    """
    try:
        full_path = _sanitize_path(path)
        if full_path is None or not full_path.exists():
            return {"error": "File not found or invalid path"}
        
        # Créer une sauvegarde si demandé
        backup_path = None
        if create_backup:
            backup_path = full_path.with_suffix(f"{full_path.suffix}.bak")
            import shutil
            shutil.copy2(full_path, backup_path)
        
        # Supprimer le fichier
        full_path.unlink()
        
        return {
            "success": True,
            "path": path,
            "backup_path": str(backup_path) if backup_path else None
        }
    
    except Exception as e:
        return {"error": str(e)}


def _api_json_validate(content: Any) -> Dict[str, Any]:
    """
    API: Valide du contenu JSON.
    
    Args:
        content: Contenu à valider
    
    Returns:
        Dict avec valid (bool) et errors (liste)
    """
    try:
        # Convertir en JSON string et reparser pour valider
        json_str = json.dumps(content)
        json.loads(json_str)
        return {"valid": True, "errors": []}
    except Exception as e:
        return {"valid": False, "errors": [str(e)]}


def _api_json_create(path: str, content: Optional[Any] = None) -> Dict[str, Any]:
    """
    API: Crée un nouveau fichier JSON.
    
    Args:
        path: Chemin relatif depuis la racine du projet
        content: Contenu initial (vide par défaut)
    
    Returns:
        Dict avec success ou error
    """
    try:
        full_path = _sanitize_path(path)
        if full_path is None:
            return {"error": "Invalid path"}
        
        if full_path.exists():
            return {"error": "File already exists"}
        
        # Contenu par défaut
        if content is None:
            content = {}
        
        # Créer les dossiers parents
        full_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Écrire le fichier
        with open(full_path, "w", encoding="utf-8") as f:
            json.dump(content, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "path": path}
    
    except Exception as e:
        return {"error": str(e)}


def _api_json_rename(old_path: str, new_path: str) -> Dict[str, Any]:
    """
    API: Renomme un fichier JSON.
    
    Args:
        old_path: Ancien chemin
        new_path: Nouveau chemin
    
    Returns:
        Dict avec success ou error
    """
    try:
        old_full = _sanitize_path(old_path)
        new_full = _sanitize_path(new_path)
        
        if old_full is None or new_full is None:
            return {"error": "Invalid path"}
        
        if not old_full.exists():
            return {"error": "Source file not found"}
        
        if new_full.exists():
            return {"error": "Target file already exists"}
        
        # Renommer
        old_full.rename(new_full)
        
        return {"success": True, "old_path": old_path, "new_path": new_path}
    
    except Exception as e:
        return {"error": str(e)}


def _api_json_search(query: str, path: str = "data", case_sensitive: bool = False) -> Dict[str, Any]:
    """
    API: Recherche du texte dans tous les fichiers JSON d'un dossier.
    
    Args:
        query: Texte à rechercher
        path: Dossier de recherche (data, site_configs, addons)
        case_sensitive: Recherche sensible à la casse
    
    Returns:
        Dict avec results (liste de correspondances)
    """
    try:
        if path == "data":
            root = _DATA_DIR
        elif path == "site_configs":
            root = _CONFIGS_DIR
        elif path == "addons":
            root = _ADDONS_DIR
        else:
            return {"error": "Invalid path", "results": []}
        
        if not root.exists():
            return {"results": []}
        
        results = []
        search_query = query if case_sensitive else query.lower()
        
        # Parcourir tous les fichiers JSON
        for json_file in root.rglob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # Recherche
                search_content = content if case_sensitive else content.lower()
                
                if search_query in search_content:
                    # Trouver les lignes correspondantes
                    lines = content.split("\n")
                    matches = []
                    for i, line in enumerate(lines, 1):
                        line_search = line if case_sensitive else line.lower()
                        if search_query in line_search:
                            matches.append({
                                "line": i,
                                "text": line.strip(),
                                "column": line_search.find(search_query)
                            })
                    
                    results.append({
                        "file": str(json_file.relative_to(_BASE_DIR)),
                        "matches": matches[:10]  # Limiter à 10 matches par fichier
                    })
            except Exception:
                continue
        
        return {"results": results, "total": len(results)}
    
    except Exception as e:
        return {"error": str(e), "results": []}


# Export pour l'import
__all__ = [
    "register_dashboard_hooks",
    "_api_json_browse",
    "_api_json_read",
    "_api_json_write",
    "_api_json_delete",
    "_api_json_validate",
    "_api_json_create",
    "_api_json_rename",
    "_api_json_search"
]
