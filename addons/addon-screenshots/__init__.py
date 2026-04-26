#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Screenshots : Gestion des captures d'écran.
Capture, galerie, extraction, cleanup automatique.
"""

import json
import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-screenshots")
_SCREENSHOTS_DIR = _BASE_DIR / "screenshots"
_config: Dict[str, Any] = {}

# ========== Configuration ==========

DEFAULT_CONFIG = {
    "screenshots_dir": "screenshots",
    "videos_dir": "videos",
    "auto_capture_on_error": True,
    "auto_record_video": False,
    "retention_days": 14,
    "video_retention_days": 7,
    "max_screenshots": 500,
    "max_videos": 100,
    "quality": 90,
    "format": "png",
    "video_format": "webm"
}


def _load_config() -> Dict[str, Any]:
    """Charge la configuration."""
    global _config
    config_path = _DATA_DIR / "addon_screenshots_config.json"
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
    config_path = _DATA_DIR / "addon_screenshots_config.json"
    try:
        _config = {**DEFAULT_CONFIG, **config}
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(_config, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        _logger.error(f"Erreur sauvegarde config screenshots: {e}")
        return False


# ========== Gestion des screenshots ==========

def list_screenshots(
    search: str = None,
    profile: str = None,
    site: str = None,
    error_only: bool = False,
    limit: int = 100,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Liste les screenshots disponibles."""
    screenshots = []
    
    if not _SCREENSHOTS_DIR.exists():
        return screenshots
    
    # Charger les métadonnées
    meta = _load_screenshots_meta()
    
    for file in sorted(_SCREENSHOTS_DIR.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True):
        if not file.is_file() or file.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            continue
        
        file_meta = meta.get(file.name, {})
        
        screenshot = {
            "filename": file.name,
            "path": str(file),
            "size_bytes": file.stat().st_size,
            "created_at": datetime.fromtimestamp(file.stat().st_mtime).isoformat(),
            "profile": file_meta.get("profile"),
            "site": file_meta.get("site"),
            "error": file_meta.get("error"),
            "is_error": file_meta.get("is_error", False),
            "checkout_id": file_meta.get("checkout_id"),
            "tags": file_meta.get("tags", [])
        }
        
        # Filtres
        if search and search.lower() not in file.name.lower():
            continue
        
        if profile and screenshot.get("profile") != profile:
            continue
        
        if site and site.lower() not in (screenshot.get("site") or "").lower():
            continue
        
        if error_only and not screenshot.get("is_error"):
            continue
        
        screenshots.append(screenshot)
    
    return screenshots[offset:offset + limit]


def get_screenshot(filename: str) -> Optional[Dict[str, Any]]:
    """Récupère les détails d'un screenshot."""
    file_path = _SCREENSHOTS_DIR / filename
    
    if not file_path.exists():
        return None
    
    meta = _load_screenshots_meta()
    file_meta = meta.get(filename, {})
    
    return {
        "filename": filename,
        "path": str(file_path),
        "size_bytes": file_path.stat().st_size,
        "created_at": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
        **file_meta
    }


def delete_screenshot(filename: str) -> Dict[str, Any]:
    """Supprime un screenshot."""
    file_path = _SCREENSHOTS_DIR / filename
    
    if not file_path.exists():
        return {"success": False, "error": "Screenshot not found"}
    
    try:
        file_path.unlink()
        
        # Nettoyer les métadonnées
        meta = _load_screenshots_meta()
        if filename in meta:
            del meta[filename]
            _save_screenshots_meta(meta)
        
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def save_screenshot(
    data: bytes,
    filename: str = None,
    profile: str = None,
    site: str = None,
    error: str = None,
    checkout_id: str = None,
    tags: List[str] = None
) -> Dict[str, Any]:
    """Sauvegarde un screenshot avec métadonnées."""
    try:
        _SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        
        # Générer le nom si non fourni
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            prefix = site or "screenshot"
            filename = f"{prefix}_{timestamp}.png"
        
        file_path = _SCREENSHOTS_DIR / filename
        
        # Sauvegarder le fichier
        with open(file_path, "wb") as f:
            f.write(data)
        
        # Sauvegarder les métadonnées
        meta = _load_screenshots_meta()
        meta[filename] = {
            "profile": profile,
            "site": site,
            "error": error,
            "is_error": bool(error),
            "checkout_id": checkout_id,
            "tags": tags or [],
            "saved_at": datetime.now().isoformat()
        }
        _save_screenshots_meta(meta)
        
        # Cleanup si nécessaire
        _cleanup_if_needed()
        
        return {"success": True, "filename": filename, "path": str(file_path)}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def update_screenshot_meta(filename: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Met à jour les métadonnées d'un screenshot."""
    file_path = _SCREENSHOTS_DIR / filename
    
    if not file_path.exists():
        return {"success": False, "error": "Screenshot not found"}
    
    meta = _load_screenshots_meta()
    
    if filename not in meta:
        meta[filename] = {}
    
    meta[filename].update(updates)
    _save_screenshots_meta(meta)
    
    return {"success": True}


def add_tag(filename: str, tag: str) -> Dict[str, Any]:
    """Ajoute un tag à un screenshot."""
    meta = _load_screenshots_meta()
    
    if filename not in meta:
        meta[filename] = {"tags": []}
    
    if "tags" not in meta[filename]:
        meta[filename]["tags"] = []
    
    if tag not in meta[filename]["tags"]:
        meta[filename]["tags"].append(tag)
        _save_screenshots_meta(meta)
    
    return {"success": True, "tags": meta[filename]["tags"]}


def remove_tag(filename: str, tag: str) -> Dict[str, Any]:
    """Retire un tag d'un screenshot."""
    meta = _load_screenshots_meta()
    
    if filename in meta and "tags" in meta[filename]:
        if tag in meta[filename]["tags"]:
            meta[filename]["tags"].remove(tag)
            _save_screenshots_meta(meta)
    
    return {"success": True}


# ========== Métadonnées ==========

def _load_screenshots_meta() -> Dict[str, Any]:
    """Charge les métadonnées des screenshots."""
    meta_path = _DATA_DIR / "screenshots_metadata.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_screenshots_meta(meta: Dict[str, Any]) -> bool:
    """Sauvegarde les métadonnées."""
    meta_path = _DATA_DIR / "screenshots_metadata.json"
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


# ========== Cleanup ==========

def _cleanup_if_needed() -> None:
    """Nettoie si les limites sont dépassées."""
    config = _load_config()
    max_screenshots = config.get("max_screenshots", 500)
    
    screenshots = list_screenshots(limit=99999)
    
    if len(screenshots) > max_screenshots:
        # Supprimer les plus anciens
        to_delete = screenshots[max_screenshots:]
        for s in to_delete:
            delete_screenshot(s["filename"])


def cleanup_old(days: int = None) -> Dict[str, Any]:
    """Supprime les screenshots plus anciens que X jours."""
    config = _load_config()
    days = days or config.get("retention_days", 14)
    
    cutoff = datetime.now() - timedelta(days=days)
    deleted = 0
    
    for file in _SCREENSHOTS_DIR.iterdir():
        if file.is_file():
            mtime = datetime.fromtimestamp(file.stat().st_mtime)
            if mtime < cutoff:
                try:
                    file.unlink()
                    deleted += 1
                except Exception:
                    pass
    
    # Nettoyer les métadonnées orphelines
    _cleanup_orphan_meta()
    
    return {"deleted": deleted}


def _cleanup_orphan_meta() -> None:
    """Supprime les métadonnées orphelines."""
    meta = _load_screenshots_meta()
    
    existing_files = set()
    if _SCREENSHOTS_DIR.exists():
        existing_files = {f.name for f in _SCREENSHOTS_DIR.iterdir() if f.is_file()}
    
    # Supprimer les entrées pour fichiers inexistants
    orphans = [k for k in meta.keys() if k not in existing_files]
    
    for orphan in orphans:
        del meta[orphan]
    
    if orphans:
        _save_screenshots_meta(meta)


def bulk_delete(filenames: List[str]) -> Dict[str, Any]:
    """Supprime plusieurs screenshots."""
    deleted = 0
    failed = 0
    
    for filename in filenames:
        result = delete_screenshot(filename)
        if result.get("success"):
            deleted += 1
        else:
            failed += 1
    
    return {"deleted": deleted, "failed": failed}


# ========== Stats ==========

def get_stats() -> Dict[str, Any]:
    """Retourne les statistiques des screenshots."""
    screenshots = list_screenshots(limit=99999)
    
    total = len(screenshots)
    total_size = sum(s.get("size_bytes", 0) for s in screenshots)
    error_count = sum(1 for s in screenshots if s.get("is_error"))
    
    # Par site
    by_site = {}
    for s in screenshots:
        site = s.get("site", "unknown")
        by_site[site] = by_site.get(site, 0) + 1
    
    # Par jour (7 derniers jours)
    by_day = {}
    for s in screenshots:
        day = s.get("created_at", "")[:10]
        if day:
            by_day[day] = by_day.get(day, 0) + 1
    
    return {
        "total_screenshots": total,
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "error_screenshots": error_count,
        "by_site": dict(sorted(by_site.items(), key=lambda x: x[1], reverse=True)[:10]),
        "by_day": dict(sorted(by_day.items())[-7:])
    }


# ========== Extraction depuis vidéo ==========

def extract_from_video(video_path: str, timestamp_ms: int, output_name: str = None) -> Dict[str, Any]:
    """Extrait une frame d'une vidéo."""
    try:
        import cv2
        
        cap = cv2.VideoCapture(video_path)
        cap.set(cv2.CAP_PROP_POS_MSEC, timestamp_ms)
        
        ret, frame = cap.read()
        cap.release()
        
        if not ret:
            return {"success": False, "error": "Could not extract frame"}
        
        # Générer le nom
        if not output_name:
            video_name = Path(video_path).stem
            output_name = f"{video_name}_{timestamp_ms}ms.png"
        
        output_path = _SCREENSHOTS_DIR / output_name
        _SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        
        cv2.imwrite(str(output_path), frame)
        
        return {"success": True, "filename": output_name, "path": str(output_path)}
    
    except ImportError:
        return {"success": False, "error": "opencv-python not installed"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# ========== API Flask (optionnel) ==========

try:
    from flask import Blueprint, jsonify, request, send_file
    
    bp = Blueprint("screenshots", __name__, url_prefix="/api/screenshots")
    
    @bp.route("/", methods=["GET"])
    def api_list():
        search = request.args.get("search")
        profile = request.args.get("profile")
        site = request.args.get("site")
        error_only = request.args.get("error_only", "").lower() == "true"
        limit = int(request.args.get("limit", 100))
        offset = int(request.args.get("offset", 0))
        
        return jsonify(list_screenshots(search, profile, site, error_only, limit, offset))
    
    @bp.route("/<filename>", methods=["GET"])
    def api_get(filename):
        screenshot = get_screenshot(filename)
        if screenshot:
            return jsonify(screenshot)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/<filename>/file", methods=["GET"])
    def api_serve(filename):
        file_path = _SCREENSHOTS_DIR / filename
        if file_path.exists():
            return send_file(file_path)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/", methods=["POST"])
    def api_save():
        if request.files:
            file = request.files.get("file")
            if file:
                data = file.read()
                result = save_screenshot(
                    data=data,
                    filename=request.form.get("filename"),
                    profile=request.form.get("profile"),
                    site=request.form.get("site"),
                    error=request.form.get("error"),
                    checkout_id=request.form.get("checkout_id")
                )
                return jsonify(result)
        
        return jsonify({"error": "No file provided"}), 400
    
    @bp.route("/<filename>", methods=["DELETE"])
    def api_delete(filename):
        result = delete_screenshot(filename)
        return jsonify(result)
    
    @bp.route("/<filename>/meta", methods=["PUT"])
    def api_update_meta(filename):
        data = request.get_json() or {}
        result = update_screenshot_meta(filename, data)
        return jsonify(result)
    
    @bp.route("/<filename>/tags/<tag>", methods=["POST"])
    def api_add_tag(filename, tag):
        result = add_tag(filename, tag)
        return jsonify(result)
    
    @bp.route("/<filename>/tags/<tag>", methods=["DELETE"])
    def api_remove_tag(filename, tag):
        result = remove_tag(filename, tag)
        return jsonify(result)
    
    @bp.route("/cleanup", methods=["POST"])
    def api_cleanup():
        data = request.get_json() or {}
        result = cleanup_old(data.get("days"))
        return jsonify(result)
    
    @bp.route("/bulk/delete", methods=["POST"])
    def api_bulk_delete():
        data = request.get_json() or {}
        result = bulk_delete(data.get("filenames", []))
        return jsonify(result)
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        return jsonify(get_stats())
    
    @bp.route("/extract", methods=["POST"])
    def api_extract():
        data = request.get_json() or {}
        result = extract_from_video(
            data.get("video_path"),
            data.get("timestamp_ms", 0),
            data.get("output_name")
        )
        return jsonify(result)
    
    @bp.route("/config", methods=["GET"])
    def api_get_config():
        return jsonify(_load_config())
    
    @bp.route("/config", methods=["POST"])
    def api_save_config():
        data = request.get_json() or {}
        success = _save_config(data)
        return jsonify({"success": success})
    
    # ========== Video API Endpoints ==========
    
    @bp.route("/videos", methods=["GET"])
    def api_list_videos():
        search = request.args.get("search")
        profile = request.args.get("profile")
        site = request.args.get("site")
        limit = int(request.args.get("limit", 50))
        offset = int(request.args.get("offset", 0))
        
        return jsonify(list_videos(search, profile, site, limit, offset))
    
    @bp.route("/videos/<filename>", methods=["GET"])
    def api_get_video(filename):
        video = get_video(filename)
        if video:
            return jsonify(video)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/videos/<filename>/file", methods=["GET"])
    def api_serve_video(filename):
        file_path = _VIDEOS_DIR / filename
        if file_path.exists():
            return send_file(file_path)
        return jsonify({"error": "Not found"}), 404
    
    @bp.route("/videos/<filename>", methods=["DELETE"])
    def api_delete_video(filename):
        result = delete_video(filename)
        return jsonify(result)
    
    @bp.route("/videos/cleanup", methods=["POST"])
    def api_cleanup_videos():
        data = request.get_json() or {}
        result = cleanup_old_videos(data.get("days"))
        return jsonify(result)
    
    @bp.route("/videos/stats", methods=["GET"])
    def api_video_stats():
        return jsonify(get_video_stats())
    
    @bp.route("/videos/<filename>/thumbnails", methods=["POST"])
    def api_extract_thumbnails(filename):
        data = request.get_json() or {}
        count = data.get("count", 5)
        results = extract_thumbnails(filename, count)
        return jsonify({"thumbnails": results})

except ImportError:
    bp = None


# ========== Video Support ==========

_VIDEOS_DIR = _BASE_DIR / "videos"


def list_videos(
    search: str = None,
    profile: str = None,
    site: str = None,
    limit: int = 50,
    offset: int = 0
) -> List[Dict[str, Any]]:
    """Liste les enregistrements vidéo disponibles."""
    videos = []
    
    if not _VIDEOS_DIR.exists():
        return videos
    
    # Charger les métadonnées
    meta = _load_videos_meta()
    
    for file in sorted(_VIDEOS_DIR.iterdir(), key=lambda f: f.stat().st_mtime, reverse=True):
        if not file.is_file() or file.suffix.lower() not in (".mp4", ".webm", ".mkv", ".avi"):
            continue
        
        file_meta = meta.get(file.name, {})
        
        video = {
            "filename": file.name,
            "path": str(file),
            "size_bytes": file.stat().st_size,
            "created_at": datetime.fromtimestamp(file.stat().st_mtime).isoformat(),
            "profile": file_meta.get("profile"),
            "site": file_meta.get("site"),
            "duration_seconds": file_meta.get("duration_seconds"),
            "success": file_meta.get("success"),
            "checkout_id": file_meta.get("checkout_id"),
            "tags": file_meta.get("tags", [])
        }
        
        # Filtres
        if search and search.lower() not in file.name.lower():
            continue
        
        if profile and video.get("profile") != profile:
            continue
        
        if site and site.lower() not in (video.get("site") or "").lower():
            continue
        
        videos.append(video)
    
    return videos[offset:offset + limit]


def get_video(filename: str) -> Optional[Dict[str, Any]]:
    """Récupère les détails d'une vidéo."""
    file_path = _VIDEOS_DIR / filename
    
    if not file_path.exists():
        return None
    
    meta = _load_videos_meta()
    file_meta = meta.get(filename, {})
    
    return {
        "filename": filename,
        "path": str(file_path),
        "size_bytes": file_path.stat().st_size,
        "created_at": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
        **file_meta
    }


def save_video(
    source_path: str,
    profile: str = None,
    site: str = None,
    success: bool = None,
    checkout_id: str = None,
    duration_seconds: float = None,
    tags: List[str] = None
) -> Dict[str, Any]:
    """Déplace et enregistre une vidéo avec métadonnées."""
    try:
        source = Path(source_path)
        if not source.exists():
            return {"success": False, "error": "Source video not found"}
        
        _VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
        
        # Générer le nom avec timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = site or "checkout"
        ext = source.suffix or ".webm"
        filename = f"{prefix}_{timestamp}{ext}"
        
        dest_path = _VIDEOS_DIR / filename
        
        # Déplacer ou copier le fichier
        shutil.move(str(source), str(dest_path))
        
        # Sauvegarder les métadonnées
        meta = _load_videos_meta()
        meta[filename] = {
            "profile": profile,
            "site": site,
            "success": success,
            "checkout_id": checkout_id,
            "duration_seconds": duration_seconds,
            "tags": tags or [],
            "saved_at": datetime.now().isoformat()
        }
        _save_videos_meta(meta)
        
        # Cleanup si nécessaire
        _cleanup_videos_if_needed()
        
        return {"success": True, "filename": filename, "path": str(dest_path)}
    
    except Exception as e:
        return {"success": False, "error": str(e)}


def delete_video(filename: str) -> Dict[str, Any]:
    """Supprime une vidéo."""
    file_path = _VIDEOS_DIR / filename
    
    if not file_path.exists():
        return {"success": False, "error": "Video not found"}
    
    try:
        file_path.unlink()
        
        # Nettoyer les métadonnées
        meta = _load_videos_meta()
        if filename in meta:
            del meta[filename]
            _save_videos_meta(meta)
        
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}


def _load_videos_meta() -> Dict[str, Any]:
    """Charge les métadonnées des vidéos."""
    meta_path = _DATA_DIR / "videos_metadata.json"
    if meta_path.exists():
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_videos_meta(meta: Dict[str, Any]) -> bool:
    """Sauvegarde les métadonnées vidéos."""
    meta_path = _DATA_DIR / "videos_metadata.json"
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False


def _cleanup_videos_if_needed() -> None:
    """Nettoie les vidéos si les limites sont dépassées."""
    config = _load_config()
    max_videos = config.get("max_videos", 100)
    
    videos = list_videos(limit=99999)
    
    if len(videos) > max_videos:
        # Supprimer les plus anciennes
        to_delete = videos[max_videos:]
        for v in to_delete:
            delete_video(v["filename"])


def cleanup_old_videos(days: int = None) -> Dict[str, Any]:
    """Supprime les vidéos plus anciennes que X jours."""
    config = _load_config()
    days = days or config.get("video_retention_days", 7)
    
    cutoff = datetime.now() - timedelta(days=days)
    deleted = 0
    
    if not _VIDEOS_DIR.exists():
        return {"deleted": 0}
    
    for file in _VIDEOS_DIR.iterdir():
        if file.is_file():
            mtime = datetime.fromtimestamp(file.stat().st_mtime)
            if mtime < cutoff:
                try:
                    file.unlink()
                    deleted += 1
                except Exception:
                    pass
    
    # Nettoyer les métadonnées orphelines
    meta = _load_videos_meta()
    existing = set()
    if _VIDEOS_DIR.exists():
        existing = {f.name for f in _VIDEOS_DIR.iterdir() if f.is_file()}
    
    orphans = [k for k in meta.keys() if k not in existing]
    for orphan in orphans:
        del meta[orphan]
    if orphans:
        _save_videos_meta(meta)
    
    return {"deleted": deleted}


def get_video_stats() -> Dict[str, Any]:
    """Retourne les statistiques des vidéos."""
    videos = list_videos(limit=99999)
    
    total = len(videos)
    total_size = sum(v.get("size_bytes", 0) for v in videos)
    success_count = sum(1 for v in videos if v.get("success") is True)
    fail_count = sum(1 for v in videos if v.get("success") is False)
    
    # Par site
    by_site = {}
    for v in videos:
        site = v.get("site", "unknown")
        by_site[site] = by_site.get(site, 0) + 1
    
    # Durée totale
    total_duration = sum(v.get("duration_seconds", 0) for v in videos if v.get("duration_seconds"))
    
    return {
        "total_videos": total,
        "total_size_bytes": total_size,
        "total_size_mb": round(total_size / (1024 * 1024), 2),
        "success_videos": success_count,
        "fail_videos": fail_count,
        "total_duration_minutes": round(total_duration / 60, 1),
        "by_site": dict(sorted(by_site.items(), key=lambda x: x[1], reverse=True)[:10])
    }


def extract_thumbnails(filename: str, count: int = 5) -> List[Dict[str, Any]]:
    """Extrait plusieurs thumbnails d'une vidéo."""
    video_path = _VIDEOS_DIR / filename
    
    if not video_path.exists():
        return []
    
    results = []
    
    try:
        import cv2
        cap = cv2.VideoCapture(str(video_path))
        
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS) or 30
        duration_ms = int((total_frames / fps) * 1000)
        
        # Calculer les positions pour les thumbnails
        positions = [int(duration_ms * i / (count + 1)) for i in range(1, count + 1)]
        
        for i, pos_ms in enumerate(positions):
            cap.set(cv2.CAP_PROP_POS_MSEC, pos_ms)
            ret, frame = cap.read()
            
            if ret:
                thumb_name = f"{video_path.stem}_thumb_{i}.jpg"
                thumb_path = _SCREENSHOTS_DIR / thumb_name
                _SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
                
                # Redimensionner pour thumbnail
                height, width = frame.shape[:2]
                new_width = 320
                new_height = int(height * (new_width / width))
                thumb = cv2.resize(frame, (new_width, new_height))
                
                cv2.imwrite(str(thumb_path), thumb)
                
                results.append({
                    "filename": thumb_name,
                    "path": str(thumb_path),
                    "timestamp_ms": pos_ms,
                    "index": i
                })
        
        cap.release()
        
    except ImportError:
        pass
    except Exception as e:
        _logger.error(f"Erreur extraction thumbnails: {e}")
    
    return results


# ========== Hooks ==========

def on_checkout_failed(error: Dict[str, Any]) -> None:
    """Hook appelé quand un checkout échoue."""
    config = _load_config()
    
    if not config.get("auto_capture_on_error"):
        return
    
    # Si un screenshot est fourni dans l'erreur
    screenshot_data = error.get("screenshot_data")
    if screenshot_data:
        save_screenshot(
            data=screenshot_data,
            profile=error.get("profile"),
            site=error.get("site"),
            error=error.get("message"),
            checkout_id=error.get("checkout_id")
        )


def on_error(error: Dict[str, Any]) -> None:
    """Hook générique pour les erreurs."""
    on_checkout_failed(error)


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    _load_config()
    if callable(register_hook):
        register_hook("on_checkout_failure", on_checkout_failed)
        register_hook("on_error", on_error)
