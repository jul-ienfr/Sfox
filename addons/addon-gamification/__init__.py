#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Gamification : Système de points, badges et récompenses.

Fonctionnalités:
- Points & XP system
- Badges & achievements
- Leaderboards
- Challenges & quêtes
- Rewards system
- Streaks & combos
"""

import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_GAMIFICATION_PATH = _DATA_DIR / "gamification_data.json"
_METRICS_PATH = _DATA_DIR / "addon_monitoring_metrics.json"
_logger = setup_logger("addon-gamification")
_CONFIG_PATH = _DATA_DIR / "addon_gamification_config.json"

# Configuration par défaut (chargée depuis fichier si disponible)
_gamification_config: Dict[str, Any] = {}

# Définitions par défaut des badges (peuvent être surchargées par config)
BADGES = {}

# Niveaux par défaut
LEVELS = []


def _load_gamification_config():
    """Charge la configuration de gamification depuis le fichier JSON."""
    global _gamification_config, BADGES, LEVELS
    
    # Valeurs par défaut
    default_config = {
        "xp_per_success": 100,
        "xp_per_failure": 10,
        "xp_per_level": 1000,
        "speed_bonus_threshold_seconds": 60,
        "speed_bonus_multiplier": 1.5,
        "badges": {
            "first_success": {"id": "first_success", "name": "Premier Succès", "icon": "🎯", "xp": 100, "rarity": "common"},
            "streak_3": {"id": "streak_3", "name": "En Feu", "icon": "🔥", "xp": 150, "rarity": "common"},
            "streak_10": {"id": "streak_10", "name": "Inarrêtable", "icon": "⚡", "xp": 500, "rarity": "rare"},
            "century": {"id": "century", "name": "Centurion", "icon": "💯", "xp": 1000, "rarity": "rare"},
            "perfectionist": {"id": "perfectionist", "name": "Perfectionniste", "icon": "🏆", "xp": 2000, "rarity": "epic"},
            "speed_demon": {"id": "speed_demon", "name": "Speed Demon", "icon": "🚀", "xp": 300, "rarity": "uncommon"},
            "legendary": {"id": "legendary", "name": "Légendaire", "icon": "👑", "xp": 10000, "rarity": "legendary"}
        },
        "levels": [
            {"level": 1, "name": "Débutant", "xp_required": 0},
            {"level": 2, "name": "Apprenti", "xp_required": 100},
            {"level": 3, "name": "Expert", "xp_required": 1000},
            {"level": 5, "name": "Maître", "xp_required": 5000},
            {"level": 10, "name": "Légende", "xp_required": 15000}
        ],
        "badge_thresholds": {
            "streak_3": 3,
            "streak_10": 10,
            "century": 100,
            "legendary": 1000
        }
    }
    
    _gamification_config = default_config.copy()
    
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                # Fusion profonde
                for key, value in loaded.items():
                    if isinstance(value, dict) and key in _gamification_config:
                        _gamification_config[key].update(value)
                    else:
                        _gamification_config[key] = value
        except Exception as e:
            import logging
            logging.getLogger("addon-gamification").warning(f"Erreur chargement config: {e}")
    
    # Mettre à jour les variables globales
    BADGES = _gamification_config.get("badges", {})
    LEVELS = _gamification_config.get("levels", [])

# État du joueur
_player_data: Dict[str, Any] = {
    "xp": 0,
    "level": 1,
    "badges": [],
    "streak_current": 0,
    "streak_best": 0,
    "total_runs": 0,
    "total_success": 0,
    "profiles_used": [],
    "daily_streak": 0,
    "last_activity": None,
    "challenges_completed": []
}


def _load_data():
    """Charge les données de gamification."""
    global _player_data
    
    # D'abord charger la configuration
    _load_gamification_config()
    
    if _GAMIFICATION_PATH.exists():
        try:
            with open(_GAMIFICATION_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                _player_data.update(loaded)
        except Exception as e:
            import logging
            logging.getLogger("addon-gamification").warning(f"Erreur chargement données: {e}")


def _save_data():
    """Sauvegarde les données."""
    try:
        _DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(_GAMIFICATION_PATH, "w", encoding="utf-8") as f:
            json.dump(_player_data, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def _load_metrics() -> Dict:
    """Charge les métriques."""
    if _METRICS_PATH.exists():
        try:
            with open(_METRICS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"runs": [], "success_count": 0, "failure_count": 0}


# ============================================================================
# Points & XP
# ============================================================================

def add_xp(amount: int, reason: str = "") -> Dict[str, Any]:
    """
    Ajoute de l'XP et vérifie les level-ups.
    """
    _load_data()
    
    old_level = _player_data["level"]
    old_xp = _player_data["xp"]
    
    _player_data["xp"] += amount
    
    # Vérifier le level-up
    new_level = 1
    for lvl in LEVELS:
        if _player_data["xp"] >= lvl["xp_required"]:
            new_level = lvl["level"]
    
    _player_data["level"] = new_level
    leveled_up = new_level > old_level
    
    _save_data()
    
    result = {
        "success": True,
        "xp_gained": amount,
        "reason": reason,
        "total_xp": _player_data["xp"],
        "level": new_level,
        "leveled_up": leveled_up
    }
    
    if leveled_up:
        level_info = next((l for l in LEVELS if l["level"] == new_level), None)
        result["new_level_name"] = level_info["name"] if level_info else "Unknown"
    
    return result


def get_level_progress() -> Dict[str, Any]:
    """
    Retourne la progression vers le prochain niveau.
    """
    _load_data()
    
    current_level = _player_data["level"]
    current_xp = _player_data["xp"]
    
    current_level_info = next((l for l in LEVELS if l["level"] == current_level), LEVELS[0])
    next_level_info = next((l for l in LEVELS if l["level"] == current_level + 1), None)
    
    if next_level_info:
        xp_for_current = current_level_info["xp_required"]
        xp_for_next = next_level_info["xp_required"]
        progress = (current_xp - xp_for_current) / (xp_for_next - xp_for_current) * 100
        xp_needed = xp_for_next - current_xp
    else:
        progress = 100
        xp_needed = 0
    
    return {
        "level": current_level,
        "level_name": current_level_info["name"],
        "xp": current_xp,
        "progress_percent": round(progress, 2),
        "xp_to_next_level": xp_needed,
        "next_level_name": next_level_info["name"] if next_level_info else "MAX"
    }


# ============================================================================
# Badges & Achievements
# ============================================================================

def check_badges() -> List[Dict]:
    """
    Vérifie et attribue les badges mérités.
    """
    _load_data()
    metrics = _load_metrics()
    runs = metrics.get("runs", [])
    
    earned_badges = []
    current_badges = _player_data.get("badges", [])
    
    total_success = sum(1 for r in runs if r.get("status") == "success")
    total_runs = len(runs)
    success_rate = total_success / total_runs if total_runs else 0
    
    # First Success
    if "first_success" not in current_badges and total_success >= 1:
        earned_badges.append("first_success")
    
    # Century
    if "century" not in current_badges and total_runs >= 100:
        earned_badges.append("century")
    
    # Legendary
    if "legendary" not in current_badges and total_success >= 1000:
        earned_badges.append("legendary")
    
    # Perfectionist
    if "perfectionist" not in current_badges and total_runs >= 50 and success_rate >= 0.9:
        earned_badges.append("perfectionist")
    
    # Streak badges
    streak = _player_data.get("streak_current", 0)
    if "streak_3" not in current_badges and streak >= 3:
        earned_badges.append("streak_3")
    if "streak_10" not in current_badges and streak >= 10:
        earned_badges.append("streak_10")
    
    # Multi-profile
    profiles_used = set()
    for run in runs:
        if run.get("profile"):
            profiles_used.add(run["profile"])
    if "multi_profile" not in current_badges and len(profiles_used) >= 5:
        earned_badges.append("multi_profile")
    
    # Attribuer les badges et XP
    results = []
    for badge_id in earned_badges:
        badge = BADGES.get(badge_id)
        if badge:
            _player_data["badges"].append(badge_id)
            xp_result = add_xp(badge["xp"], f"Badge: {badge['name']}")
            results.append({
                "badge": badge,
                "xp_earned": badge["xp"],
                "level_up": xp_result.get("leveled_up", False)
            })
    
    _save_data()
    
    return results


def get_badges() -> Dict[str, Any]:
    """
    Retourne tous les badges (obtenus et non obtenus).
    """
    _load_data()
    
    earned = _player_data.get("badges", [])
    
    all_badges = []
    for badge_id, badge in BADGES.items():
        badge_copy = badge.copy()
        badge_copy["earned"] = badge_id in earned
        all_badges.append(badge_copy)
    
    return {
        "earned_count": len(earned),
        "total_count": len(BADGES),
        "badges": all_badges
    }


# ============================================================================
# Leaderboard
# ============================================================================

def get_leaderboard(period: str = "all") -> Dict[str, Any]:
    """
    Retourne le leaderboard basé sur les vraies données des profils.
    Calcule le score de chaque profil à partir de l'historique des runs.
    """
    _load_data()
    
    # Charger les métriques de monitoring pour avoir l'historique des runs
    metrics_file = _DATA_DIR / "addon_monitoring_metrics.json"
    runs = []
    if metrics_file.exists():
        try:
            with open(metrics_file, "r", encoding="utf-8") as f:
                metrics = json.load(f)
                runs = metrics.get("runs", [])
        except Exception:
            pass
    
    # Calculer les scores par profil
    profile_scores = {}
    for run in runs:
        profile_name = run.get("profile", "unknown")
        if profile_name not in profile_scores:
            profile_scores[profile_name] = {
                "name": profile_name,
                "success_count": 0,
                "failure_count": 0,
                "total_runs": 0,
                "xp": 0,
            }
        
        profile_scores[profile_name]["total_runs"] += 1
        
        status = run.get("status", "")
        if status == "success":
            profile_scores[profile_name]["success_count"] += 1
            # XP: 100 par succès + bonus vitesse
            duration = run.get("duration_seconds", 60)
            speed_bonus = max(0, 50 - int(duration / 2))  # Bonus si rapide
            profile_scores[profile_name]["xp"] += 100 + speed_bonus
        else:
            profile_scores[profile_name]["failure_count"] += 1
            # XP: 10 par tentative (même échouée)
            profile_scores[profile_name]["xp"] += 10
    
    # Convertir en liste de joueurs
    players = []
    for profile_name, data in profile_scores.items():
        xp = data["xp"]
        level = 1 + int(xp / 1000)  # 1000 XP par niveau
        
        # Calculer les badges gagnés (basé sur succès et streaks)
        badges_count = 0
        if data["success_count"] >= 1:
            badges_count += 1  # Premier succès
        if data["success_count"] >= 10:
            badges_count += 1  # 10 succès
        if data["success_count"] >= 50:
            badges_count += 1  # 50 succès
        if data["total_runs"] >= 100:
            badges_count += 1  # 100 runs
        
        players.append({
            "name": profile_name,
            "xp": xp,
            "level": level,
            "badges": badges_count,
            "success_count": data["success_count"],
            "total_runs": data["total_runs"],
            "success_rate": round(data["success_count"] / max(data["total_runs"], 1) * 100, 1),
            "is_current_user": profile_name == _player_data.get("current_profile", "")
        })
    
    # Si aucun profil trouvé, ajouter l'utilisateur actuel
    if not players:
        players.append({
            "name": "Vous",
            "xp": _player_data.get("xp", 0),
            "level": _player_data.get("level", 1),
            "badges": len(_player_data.get("badges", [])),
            "success_count": 0,
            "total_runs": 0,
            "success_rate": 0,
            "is_current_user": True
        })
    
    # Trier par XP décroissant
    players.sort(key=lambda x: x["xp"], reverse=True)
    
    # Ajouter les rangs
    for i, player in enumerate(players):
        player["rank"] = i + 1
    
    return {
        "period": period,
        "leaderboard": players,
        "total_players": len(players),
        "your_rank": next((p["rank"] for p in players if p.get("is_current_user")), len(players))
    }


# ============================================================================
# Streaks & Combos
# ============================================================================

def update_streak(success: bool) -> Dict[str, Any]:
    """
    Met à jour le streak après un run.
    """
    _load_data()
    
    if success:
        _player_data["streak_current"] += 1
        if _player_data["streak_current"] > _player_data.get("streak_best", 0):
            _player_data["streak_best"] = _player_data["streak_current"]
        
        # Bonus XP pour les streaks
        streak = _player_data["streak_current"]
        bonus_xp = min(streak * 10, 100)  # Max 100 XP bonus
        
        _save_data()
        
        # Vérifier les badges de streak
        new_badges = check_badges()
        
        return {
            "streak": streak,
            "best_streak": _player_data["streak_best"],
            "bonus_xp": bonus_xp,
            "new_badges": new_badges
        }
    else:
        old_streak = _player_data["streak_current"]
        _player_data["streak_current"] = 0
        _save_data()
        
        return {
            "streak": 0,
            "streak_lost": old_streak,
            "best_streak": _player_data.get("streak_best", 0)
        }


def get_streak_info() -> Dict[str, Any]:
    """Retourne les infos de streak."""
    _load_data()
    
    return {
        "current_streak": _player_data.get("streak_current", 0),
        "best_streak": _player_data.get("streak_best", 0),
        "daily_streak": _player_data.get("daily_streak", 0)
    }


# ============================================================================
# Challenges
# ============================================================================

def get_daily_challenges() -> List[Dict]:
    """
    Génère les défis quotidiens.
    """
    _load_data()
    metrics = _load_metrics()
    
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Défis basiques
    challenges = [
        {
            "id": f"daily_5_success_{today}",
            "name": "5 Succès",
            "description": "Compléter 5 checkouts avec succès aujourd'hui",
            "target": 5,
            "progress": 0,
            "xp_reward": 200,
            "type": "daily"
        },
        {
            "id": f"daily_streak_3_{today}",
            "name": "Mini Streak",
            "description": "Atteindre un streak de 3",
            "target": 3,
            "progress": _player_data.get("streak_current", 0),
            "xp_reward": 150,
            "type": "daily"
        },
        {
            "id": f"daily_10_runs_{today}",
            "name": "Travailleur",
            "description": "Effectuer 10 runs aujourd'hui",
            "target": 10,
            "progress": 0,
            "xp_reward": 100,
            "type": "daily"
        }
    ]
    
    # Calculer la progression
    today_runs = [r for r in metrics.get("runs", []) 
                  if r.get("started_at", "").startswith(today)]
    today_success = sum(1 for r in today_runs if r.get("status") == "success")
    
    challenges[0]["progress"] = today_success
    challenges[0]["completed"] = today_success >= 5
    
    challenges[1]["completed"] = _player_data.get("streak_current", 0) >= 3
    
    challenges[2]["progress"] = len(today_runs)
    challenges[2]["completed"] = len(today_runs) >= 10
    
    return challenges


def complete_challenge(challenge_id: str) -> Dict[str, Any]:
    """
    Marque un défi comme complété et attribue les récompenses.
    """
    _load_data()
    
    challenges = get_daily_challenges()
    challenge = next((c for c in challenges if c["id"] == challenge_id), None)
    
    if not challenge:
        return {"success": False, "error": "Challenge not found"}
    
    if not challenge.get("completed"):
        return {"success": False, "error": "Challenge not completed yet"}
    
    if challenge_id in _player_data.get("challenges_completed", []):
        return {"success": False, "error": "Already claimed"}
    
    # Attribuer les récompenses
    xp_reward = challenge.get("xp_reward", 0)
    xp_result = add_xp(xp_reward, f"Challenge: {challenge['name']}")
    
    _player_data.setdefault("challenges_completed", []).append(challenge_id)
    _save_data()
    
    return {
        "success": True,
        "challenge": challenge["name"],
        "xp_earned": xp_reward,
        "level_up": xp_result.get("leveled_up", False)
    }


# ============================================================================
# Stats
# ============================================================================

def get_player_stats() -> Dict[str, Any]:
    """
    Retourne les statistiques complètes du joueur.
    """
    _load_data()
    metrics = _load_metrics()
    
    total_runs = len(metrics.get("runs", []))
    total_success = sum(1 for r in metrics.get("runs", []) if r.get("status") == "success")
    
    return {
        "xp": _player_data.get("xp", 0),
        "level": _player_data.get("level", 1),
        "level_progress": get_level_progress(),
        "badges_earned": len(_player_data.get("badges", [])),
        "badges_total": len(BADGES),
        "streak_current": _player_data.get("streak_current", 0),
        "streak_best": _player_data.get("streak_best", 0),
        "total_runs": total_runs,
        "total_success": total_success,
        "success_rate": round(total_success / total_runs * 100, 2) if total_runs else 0
    }


# ============================================================================
# Hooks
# ============================================================================

def on_checkout_complete(success: bool, profile: str = "", duration_ms: int = 0):
    """
    Hook appelé après chaque checkout.
    """
    _load_data()
    
    # Base XP
    xp = 50 if success else 10
    
    # Bonus vitesse
    if success and duration_ms < 30000:
        xp += 25
    
    add_xp(xp, "Checkout completed" if success else "Checkout attempted")
    update_streak(success)
    check_badges()
    
    _player_data["total_runs"] = _player_data.get("total_runs", 0) + 1
    if success:
        _player_data["total_success"] = _player_data.get("total_success", 0) + 1
    
    if profile and profile not in _player_data.get("profiles_used", []):
        _player_data.setdefault("profiles_used", []).append(profile)
    
    _player_data["last_activity"] = datetime.now().isoformat()
    _save_data()


def register(register_hook):
    """Enregistre les hooks de l'add-on."""
    _load_data()
    if callable(register_hook):
        register_hook("after_run", lambda **kwargs: on_checkout_complete(
            kwargs.get("success", False),
            kwargs.get("profile", ""),
            kwargs.get("duration_ms", 0)
        ))


# Export
__all__ = [
    "add_xp",
    "get_level_progress",
    "check_badges",
    "get_badges",
    "get_leaderboard",
    "update_streak",
    "get_streak_info",
    "get_daily_challenges",
    "complete_challenge",
    "get_player_stats",
    "on_checkout_complete",
    "register",
    "BADGES",
    "LEVELS"
]
