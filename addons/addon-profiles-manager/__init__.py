#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Profiles Manager : Gestion complète des profils.
CRUD, import/export, tags, favoris, bulk edit, validation.
"""

import json
import logging
import shutil
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-profiles-manager")
_PROFILES_DIR = _BASE_DIR / "profiles"
_BACKUPS_DIR = _DATA_DIR / "profile_backups"
_config: Dict[str, Any] = {}

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "profiles_dir": "profiles",
    "auto_backup": True,
    "validate_on_save": True,
    "max_backups": 10,
    "required_fields": ["first_name", "last_name", "email"]
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration."""
    global _config
    config_path = _DATA_DIR / "addon_profiles_manager_config.json"
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                _config = {**DEFAULT_CONFIG, **json.load(f)}
        except Exception:
            _config = DEFAULT_CONFIG.copy()
    else:
        _config = DEFAULT_CONFIG.copy()
    return _config


def _save_config(config: Dict[str, Any]) -> bool:
    """Sauvegarde la configuration."""
    global _config
    config_path = _DATA_DIR / "addon_profiles_manager_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config profiles-manager: {e}")
        return False


# ========== Tags & Favoris ==========

def _load_profile_meta() -> Dict[str, Any]:
    """Charge les métadonnées globales (tags, favoris)."""
    meta_path = _DATA_DIR / "profiles_metadata.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"favorites": [], "tags": {}}


def _save_profile_meta(meta: Dict[str, Any]) -> bool:
    """Sauvegarde les métadonnées."""
    meta_path = _DATA_DIR / "profiles_metadata.json"
    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ========== CRUD Profils ==========

def list_profiles(
    search: str = None,
    tag: str = None,
    favorites_only: bool = False,
    include_incomplete: bool = True
) -> List[Dict[str, Any]]:
    """Liste tous les profils avec filtres."""
    profiles = []
    meta = _load_profile_meta()
    favorites = set(meta.get("favorites", []))
    all_tags = meta.get("tags", {})
    
    if not _PROFILES_DIR.exists():
        return profiles
    
    for profile_dir in sorted(_PROFILES_DIR.iterdir()):
        if not profile_dir.is_dir():
            continue
        
        profile_name = profile_dir.name
        metadata_file = profile_dir / "metadata.json"
        
        if not metadata_file.exists():
            continue
        
        try:
            with open(metadata_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Extraire l'identité
            identity = data.get("identity", data)
            
            profile = {
                "name": profile_name,
                "first_name": identity.get("first_name", ""),
                "last_name": identity.get("last_name", ""),
                "email": identity.get("email", ""),
                "phone": identity.get("phone", ""),
                "city": identity.get("city", ""),
                "country": identity.get("country", ""),
                "is_favorite": profile_name in favorites,
                "tags": all_tags.get(profile_name, []),
                "completeness": _calculate_completeness(identity),
                "has_payment": bool(data.get("payment") or (profile_dir / "payment.json").exists()),
                "has_fingerprint": (profile_dir / "fingerprint.json").exists(),
                "created_at": data.get("created_at", ""),
                "updated_at": data.get("updated_at", "")
            }
            
            # Filtrer par recherche
            if search:
                search_lower = search.lower()
                searchable = f"{profile_name} {profile['first_name']} {profile['last_name']} {profile['email']} {profile['city']}"
                if search_lower not in searchable.lower():
                    continue
            
            # Filtrer par tag
            if tag and tag not in profile["tags"]:
                continue
            
            # Filtrer favoris
            if favorites_only and not profile["is_favorite"]:
                continue
            
            # Filtrer incomplets
            if not include_incomplete and profile["completeness"] < 100:
                continue
            
            profiles.append(profile)
        
        except Exception as e:
            _logger.warning(f"Erreur lecture profil {profile_name}: {e}")
    
    return profiles


def get_profile(profile_name: str) -> Optional[Dict[str, Any]]:
    """Récupère les détails complets d'un profil."""
    profile_dir = _PROFILES_DIR / profile_name
    metadata_file = profile_dir / "metadata.json"
    
    if not metadata_file.exists():
        return None
    
    try:
        with open(metadata_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Charger le payment séparé si existe
        payment_file = profile_dir / "payment.json"
        if payment_file.exists():
            with open(payment_file, "r", encoding="utf-8") as f:
                data["payment"] = json.load(f)
        
        # Charger le fingerprint si existe
        fingerprint_file = profile_dir / "fingerprint.json"
        if fingerprint_file.exists():
            with open(fingerprint_file, "r", encoding="utf-8") as f:
                data["fingerprint"] = json.load(f)
        
        # Ajouter métadonnées
        meta = _load_profile_meta()
        data["is_favorite"] = profile_name in meta.get("favorites", [])
        data["tags"] = meta.get("tags", {}).get(profile_name, [])
        data["name"] = profile_name
        
        return data
    
    except Exception as e:
        _logger.error(f"Erreur lecture profil {profile_name}: {e}")
        return None


def create_profile(
    name: str,
    identity: Dict[str, Any],
    payment: Dict[str, Any] = None
) -> Dict[str, Any]:
    """Crée un nouveau profil."""
    config = _load_config()
    
    # Valider le nom
    if not name or not re.match(r'^[\w\-]+$', name):
        return {"success": False, "error": "Invalid profile name"}
    
    profile_dir = _PROFILES_DIR / name
    
    if profile_dir.exists():
        return {"success": False, "error": "Profile already exists"}
    
    # Valider si requis
    if config.get("validate_on_save"):
        validation = validate_identity(identity)
        if not validation["valid"]:
            return {"success": False, "error": "Validation failed", "issues": validation["issues"]}
    
    try:
        profile_dir.mkdir(parents=True, exist_ok=True)
        
        # Préparer les données
        now = datetime.now().isoformat()
        data = {
            "identity": identity,
            "created_at": now,
            "updated_at": now
        }
        
        if payment:
            data["payment"] = payment
        
        # Sauvegarder
        with open(profile_dir / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "name": name}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def update_profile(
    name: str,
    identity: Dict[str, Any] = None,
    payment: Dict[str, Any] = None
) -> Dict[str, Any]:
    """Met à jour un profil existant."""
    config = _load_config()
    profile_dir = _PROFILES_DIR / name
    metadata_file = profile_dir / "metadata.json"
    
    if not metadata_file.exists():
        return {"success": False, "error": "Profile not found"}
    
    try:
        # Backup si activé
        if config.get("auto_backup"):
            _backup_profile(name)
        
        # Charger les données existantes
        with open(metadata_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        # Mettre à jour
        if identity:
            if config.get("validate_on_save"):
                validation = validate_identity(identity)
                if not validation["valid"]:
                    return {"success": False, "error": "Validation failed", "issues": validation["issues"]}
            
            data["identity"] = {**data.get("identity", {}), **identity}
        
        if payment:
            data["payment"] = payment
        
        data["updated_at"] = datetime.now().isoformat()
        
        # Sauvegarder
        with open(metadata_file, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def delete_profile(name: str, backup: bool = True) -> Dict[str, Any]:
    """Supprime un profil."""
    profile_dir = _PROFILES_DIR / name
    
    if not profile_dir.exists():
        return {"success": False, "error": "Profile not found"}
    
    try:
        if backup:
            _backup_profile(name)
        
        shutil.rmtree(profile_dir)
        
        # Nettoyer les métadonnées
        meta = _load_profile_meta()
        if name in meta.get("favorites", []):
            meta["favorites"].remove(name)
        if name in meta.get("tags", {}):
            del meta["tags"][name]
        _save_profile_meta(meta)
        
        return {"success": True}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def duplicate_profile(source: str, new_name: str) -> Dict[str, Any]:
    """Duplique un profil."""
    source_dir = _PROFILES_DIR / source
    dest_dir = _PROFILES_DIR / new_name
    
    if not source_dir.exists():
        return {"success": False, "error": "Source profile not found"}
    
    if dest_dir.exists():
        return {"success": False, "error": "Destination profile already exists"}
    
    try:
        shutil.copytree(source_dir, dest_dir)
        
        # Mettre à jour les timestamps
        metadata_file = dest_dir / "metadata.json"
        if metadata_file.exists():
            with open(metadata_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            data["created_at"] = datetime.now().isoformat()
            data["updated_at"] = datetime.now().isoformat()
            data["cloned_from"] = source
            
            with open(metadata_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "name": new_name}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


# ========== Tags & Favoris ==========

def toggle_favorite(name: str) -> Dict[str, Any]:
    """Toggle le statut favori d'un profil."""
    meta = _load_profile_meta()
    favorites = meta.get("favorites", [])
    
    if name in favorites:
        favorites.remove(name)
        is_favorite = False
    else:
        favorites.append(name)
        is_favorite = True
    
    meta["favorites"] = favorites
    _save_profile_meta(meta)
    
    return {"success": True, "is_favorite": is_favorite}


def set_tags(name: str, tags: List[str]) -> Dict[str, Any]:
    """Définit les tags d'un profil."""
    meta = _load_profile_meta()
    
    if "tags" not in meta:
        meta["tags"] = {}
    
    meta["tags"][name] = tags
    _save_profile_meta(meta)
    
    return {"success": True, "tags": tags}


def add_tag(name: str, tag: str) -> Dict[str, Any]:
    """Ajoute un tag à un profil."""
    meta = _load_profile_meta()
    
    if "tags" not in meta:
        meta["tags"] = {}
    
    if name not in meta["tags"]:
        meta["tags"][name] = []
    
    if tag not in meta["tags"][name]:
        meta["tags"][name].append(tag)
    
    _save_profile_meta(meta)
    return {"success": True, "tags": meta["tags"][name]}


def remove_tag(name: str, tag: str) -> Dict[str, Any]:
    """Retire un tag d'un profil."""
    meta = _load_profile_meta()
    
    if name in meta.get("tags", {}) and tag in meta["tags"][name]:
        meta["tags"][name].remove(tag)
        _save_profile_meta(meta)
    
    return {"success": True, "tags": meta.get("tags", {}).get(name, [])}


def get_all_tags() -> List[str]:
    """Retourne tous les tags utilisés."""
    meta = _load_profile_meta()
    all_tags = set()
    
    for tags in meta.get("tags", {}).values():
        all_tags.update(tags)
    
    return sorted(list(all_tags))


# ========== Import/Export ==========

def export_profile(name: str) -> Dict[str, Any]:
    """Exporte un profil en JSON."""
    profile = get_profile(name)
    
    if not profile:
        return {"error": "Profile not found"}
    
    # Retirer les données sensibles pour l'export
    export_data = {
        "name": name,
        "identity": profile.get("identity", {}),
        "payment": profile.get("payment"),
        "exported_at": datetime.now().isoformat(),
        "version": "1.0"
    }
    
    return export_data


def export_all_profiles() -> List[Dict[str, Any]]:
    """Exporte tous les profils."""
    profiles = list_profiles()
    exports = []
    
    for p in profiles:
        export = export_profile(p["name"])
        if "error" not in export:
            exports.append(export)
    
    return exports


def import_profile(data: Dict[str, Any], overwrite: bool = False) -> Dict[str, Any]:
    """Importe un profil depuis JSON."""
    name = data.get("name")
    
    if not name:
        return {"success": False, "error": "Missing profile name"}
    
    profile_dir = _PROFILES_DIR / name
    
    if profile_dir.exists() and not overwrite:
        return {"success": False, "error": "Profile already exists", "exists": True}
    
    return create_profile(
        name=name,
        identity=data.get("identity", {}),
        payment=data.get("payment")
    )


def import_profiles(profiles: List[Dict[str, Any]], overwrite: bool = False) -> Dict[str, Any]:
    """Importe plusieurs profils."""
    results = {"success": 0, "failed": 0, "skipped": 0, "errors": []}
    
    for profile in profiles:
        result = import_profile(profile, overwrite)
        
        if result.get("success"):
            results["success"] += 1
        elif result.get("exists"):
            results["skipped"] += 1
        else:
            results["failed"] += 1
            results["errors"].append({
                "name": profile.get("name"),
                "error": result.get("error")
            })
    
    return results


# ========== Validation ==========

def validate_identity(identity: Dict[str, Any]) -> Dict[str, Any]:
    """Valide une identité."""
    config = _load_config()
    required = config.get("required_fields", [])
    issues = []
    
    # Champs requis
    for field in required:
        if not identity.get(field):
            issues.append(f"Missing required field: {field}")
    
    # Validation email
    email = identity.get("email", "")
    if email and not re.match(r'^[\w\.\-]+@[\w\.\-]+\.\w+$', email):
        issues.append("Invalid email format")
    
    # Validation téléphone
    phone = identity.get("phone", "")
    if phone and not re.match(r'^[\d\s\+\-\(\)]+$', phone):
        issues.append("Invalid phone format")
    
    # Validation code postal
    postal = identity.get("postal_code", "")
    if postal and len(postal) < 3:
        issues.append("Postal code too short")
    
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "completeness": _calculate_completeness(identity)
    }


def _calculate_completeness(identity: Dict[str, Any]) -> int:
    """Calcule le pourcentage de complétion d'une identité."""
    fields = [
        "first_name", "last_name", "email", "phone",
        "address", "city", "postal_code", "country"
    ]
    
    filled = sum(1 for f in fields if identity.get(f))
    return round(filled / len(fields) * 100)


# ========== Backup ==========

def _backup_profile(name: str) -> bool:
    """Crée une sauvegarde d'un profil."""
    config = _load_config()
    profile_dir = _PROFILES_DIR / name
    
    if not profile_dir.exists():
        return False
    
    try:
        _BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = _BACKUPS_DIR / f"{name}_{timestamp}"
        
        shutil.copytree(profile_dir, backup_path)
        
        # Nettoyer les anciens backups
        max_backups = config.get("max_backups", 10)
        _cleanup_backups(name, max_backups)
        
        return True
    except Exception as e:
        _logger.error(f"Erreur backup profil {name}: {e}")
        return False


def _cleanup_backups(name: str, keep: int) -> None:
    """Nettoie les anciens backups."""
    if not _BACKUPS_DIR.exists():
        return
    
    backups = sorted([
        d for d in _BACKUPS_DIR.iterdir()
        if d.is_dir() and d.name.startswith(f"{name}_")
    ], key=lambda x: x.stat().st_mtime, reverse=True)
    
    for backup in backups[keep:]:
        try:
            shutil.rmtree(backup)
        except Exception:
            pass


def restore_backup(backup_name: str, target_name: str = None) -> Dict[str, Any]:
    """Restaure un profil depuis un backup."""
    backup_path = _BACKUPS_DIR / backup_name
    
    if not backup_path.exists():
        return {"success": False, "error": "Backup not found"}
    
    # Extraire le nom original
    if not target_name:
        target_name = backup_name.rsplit("_", 2)[0]
    
    target_path = _PROFILES_DIR / target_name
    
    try:
        if target_path.exists():
            shutil.rmtree(target_path)
        
        shutil.copytree(backup_path, target_path)
        return {"success": True, "name": target_name}
    except Exception as e:
        return {"success": False, "error": str(e)}


def list_backups(profile_name: str = None) -> List[Dict[str, Any]]:
    """Liste les backups disponibles."""
    backups = []
    
    if not _BACKUPS_DIR.exists():
        return backups
    
    for backup in sorted(_BACKUPS_DIR.iterdir(), reverse=True):
        if not backup.is_dir():
            continue
        
        if profile_name and not backup.name.startswith(f"{profile_name}_"):
            continue
        
        # Extraire le nom et la date
        parts = backup.name.rsplit("_", 2)
        name = parts[0] if len(parts) >= 3 else backup.name
        
        backups.append({
            "backup_name": backup.name,
            "profile_name": name,
            "created_at": datetime.fromtimestamp(backup.stat().st_mtime).isoformat(),
            "size_bytes": sum(f.stat().st_size for f in backup.rglob("*") if f.is_file())
        })
    
    return backups


# ========== Bulk Operations ==========

def bulk_delete(names: List[str], backup: bool = True) -> Dict[str, Any]:
    """Supprime plusieurs profils."""
    results = {"success": 0, "failed": 0}
    
    for name in names:
        result = delete_profile(name, backup)
        if result.get("success"):
            results["success"] += 1
        else:
            results["failed"] += 1
    
    return results


def bulk_add_tag(names: List[str], tag: str) -> Dict[str, Any]:
    """Ajoute un tag à plusieurs profils."""
    for name in names:
        add_tag(name, tag)
    
    return {"success": True, "count": len(names)}


def bulk_remove_tag(names: List[str], tag: str) -> Dict[str, Any]:
    """Retire un tag de plusieurs profils."""
    for name in names:
        remove_tag(name, tag)
    
    return {"success": True, "count": len(names)}


# ========== Stats ==========

def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques des profils."""
    profiles = list_profiles()
    
    total = len(profiles)
    favorites = sum(1 for p in profiles if p.get("is_favorite"))
    with_payment = sum(1 for p in profiles if p.get("has_payment"))
    with_fingerprint = sum(1 for p in profiles if p.get("has_fingerprint"))
    
    # Par complétion
    complete = sum(1 for p in profiles if p.get("completeness", 0) >= 100)
    incomplete = total - complete
    
    # Tags
    all_tags = get_all_tags()
    
    return {
        "total_profiles": total,
        "favorites": favorites,
        "with_payment": with_payment,
        "with_fingerprint": with_fingerprint,
        "complete": complete,
        "incomplete": incomplete,
        "avg_completeness": round(sum(p.get("completeness", 0) for p in profiles) / total, 1) if total > 0 else 0,
        "tags_count": len(all_tags),
        "backups_count": len(list_backups())
    }


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("profiles", __name__, url_prefix="/api/profiles")
    
    @bp.route("/", methods=["GET"])
    def api_list():
        search = request.args.get("search")
        tag = request.args.get("tag")
        favorites = request.args.get("favorites", "").lower() == "true"
        return jsonify(list_profiles(search, tag, favorites))
    
    @bp.route("/<name>", methods=["GET"])
    def api_get(name):
        profile = get_profile(name)
        if profile:
            return jsonify(profile)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/", methods=["POST"])
    def api_create():
        data = request.get_json() or {}
        result = create_profile(
            name=data.get("name"),
            identity=data.get("identity", {}),
            payment=data.get("payment")
        )
        status = 201 if result.get("success") else 400
        return jsonify(result), status
    
    @bp.route("/<name>", methods=["PUT"])
    def api_update(name):
        data = request.get_json() or {}
        result = update_profile(
            name=name,
            identity=data.get("identity"),
            payment=data.get("payment")
        )
        return jsonify(result)
    
    @bp.route("/<name>", methods=["DELETE"])
    def api_delete(name):
        result = delete_profile(name)
        return jsonify(result)
    
    @bp.route("/<name>/duplicate", methods=["POST"])
    def api_duplicate(name):
        data = request.get_json() or {}
        result = duplicate_profile(name, data.get("new_name"))
        return jsonify(result)
    
    @bp.route("/<name>/favorite", methods=["POST"])
    def api_toggle_favorite(name):
        result = toggle_favorite(name)
        return jsonify(result)
    
    @bp.route("/<name>/tags", methods=["PUT"])
    def api_set_tags(name):
        data = request.get_json() or {}
        result = set_tags(name, data.get("tags", []))
        return jsonify(result)
    
    @bp.route("/<name>/tags/<tag>", methods=["POST"])
    def api_add_tag(name, tag):
        result = add_tag(name, tag)
        return jsonify(result)
    
    @bp.route("/<name>/tags/<tag>", methods=["DELETE"])
    def api_remove_tag(name, tag):
        result = remove_tag(name, tag)
        return jsonify(result)
    
    @bp.route("/tags", methods=["GET"])
    def api_get_tags():
        return jsonify(get_all_tags())
    
    @bp.route("/export/<name>", methods=["GET"])
    def api_export(name):
        return jsonify(export_profile(name))
    
    @bp.route("/export", methods=["GET"])
    def api_export_all():
        return jsonify(export_all_profiles())
    
    @bp.route("/import", methods=["POST"])
    def api_import():
        data = request.get_json() or {}
        overwrite = data.get("overwrite", False)
        
        if isinstance(data.get("profiles"), list):
            result = import_profiles(data["profiles"], overwrite)
        else:
            result = import_profile(data, overwrite)
        
        return jsonify(result)
    
    @bp.route("/validate", methods=["POST"])
    def api_validate():
        data = request.get_json() or {}
        result = validate_identity(data.get("identity", {}))
        return jsonify(result)
    
    @bp.route("/backups", methods=["GET"])
    def api_list_backups():
        profile = request.args.get("profile")
        return jsonify(list_backups(profile))
    
    @bp.route("/backups/restore", methods=["POST"])
    def api_restore():
        data = request.get_json() or {}
        result = restore_backup(data.get("backup_name"), data.get("target_name"))
        return jsonify(result)
    
    @bp.route("/bulk/delete", methods=["POST"])
    def api_bulk_delete():
        data = request.get_json() or {}
        result = bulk_delete(data.get("names", []), data.get("backup", True))
        return jsonify(result)
    
    @bp.route("/bulk/tag", methods=["POST"])
    def api_bulk_tag():
        data = request.get_json() or {}
        if data.get("action") == "remove":
            result = bulk_remove_tag(data.get("names", []), data.get("tag"))
        else:
            result = bulk_add_tag(data.get("names", []), data.get("tag"))
        return jsonify(result)
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        return jsonify(get_stats())
    
    @bp.route("/config", methods=["GET"])
    def api_get_config():
        return jsonify(_load_config())
    
    @bp.route("/config", methods=["POST"])
    def api_save_config():
        data = request.get_json() or {}
        success = _save_config(data)
        return jsonify({"success": success})

except ImportError:
    bp = None


# ========== Hooks ==========

def on_profile_create(profile: Dict[str, Any]) -> None:
    """Hook création de profil."""
    pass


def on_profile_update(profile: Dict[str, Any]) -> None:
    """Hook mise à jour de profil."""
    pass


def on_profile_delete(name: str) -> None:
    """Hook suppression de profil."""
    pass


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("on_profile_create", on_profile_create)
        register_hook("on_profile_update", on_profile_update)
        register_hook("on_profile_delete", on_profile_delete)
