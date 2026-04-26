#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Themes - Système de personnalisation des thèmes et interface
"""

import json
from pathlib import Path
from typing import Dict, Any, List

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_json_file, save_json_file, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_THEMES_DIR = _DATA_DIR / "themes"
_PREFS_FILE = _DATA_DIR / "theme_preferences.json"
_logger = setup_logger("addon-themes")


# Thèmes prédéfinis
PREDEFINED_THEMES = {
    "auto": {
        "id": "auto",
        "name": "🌗 Auto (Système)",
        "description": "Suit les préférences système (clair/sombre)",
        "colors": {}  # Géré par CSS @media prefers-color-scheme
    },
    "light": {
        "id": "light",
        "name": "☀️ Light Mode",
        "description": "Clean and bright interface",
        "colors": {
            "primary": "#2563eb",
            "primary-hover": "#1d4ed8",
            "secondary": "#64748b",
            "background": "#ffffff",
            "card-bg": "#f8fafc",
            "text": "#1e293b",
            "text-muted": "#64748b",
            "border": "#e2e8f0",
            "success": "#22c55e",
            "error": "#ef4444",
            "warning": "#f59e0b"
        }
    },
    "dark": {
        "id": "dark",
        "name": "🌙 Dark Mode",
        "description": "Dark and comfortable interface",
        "colors": {
            "primary": "#3b82f6",
            "primary-hover": "#2563eb",
            "secondary": "#94a3b8",
            "background": "#0f172a",
            "card-bg": "#1e293b",
            "text": "#f1f5f9",
            "text-muted": "#94a3b8",
            "border": "#334155",
            "success": "#22c55e",
            "error": "#ef4444",
            "warning": "#f59e0b"
        }
    },
    "nord": {
        "id": "nord",
        "name": "Nord",
        "description": "Arctic, north-bluish color palette",
        "colors": {
            "primary": "#88c0d0",
            "primary-hover": "#81a1c1",
            "secondary": "#5e81ac",
            "background": "#2e3440",
            "card-bg": "#3b4252",
            "text": "#eceff4",
            "text-muted": "#d8dee9",
            "border": "#434c5e",
            "success": "#a3be8c",
            "error": "#bf616a",
            "warning": "#ebcb8b"
        }
    },
    "dracula": {
        "id": "dracula",
        "name": "Dracula",
        "description": "Dark theme inspired by Dracula",
        "colors": {
            "primary": "#bd93f9",
            "primary-hover": "#b888f9",
            "secondary": "#6272a4",
            "background": "#282a36",
            "card-bg": "#44475a",
            "text": "#f8f8f2",
            "text-muted": "#a6acbe",
            "border": "#6272a4",
            "success": "#50fa7b",
            "error": "#ff5555",
            "warning": "#f1fa8c"
        }
    },
    "solarized": {
        "id": "solarized",
        "name": "Solarized Dark",
        "description": "Precision colors for machines and people",
        "colors": {
            "primary": "#268bd2",
            "primary-hover": "#2aa198",
            "secondary": "#586e75",
            "background": "#002b36",
            "card-bg": "#073642",
            "text": "#839496",
            "text-muted": "#586e75",
            "border": "#073642",
            "success": "#859900",
            "error": "#dc322f",
            "warning": "#b58900"
        }
    }
}


def api_get_themes() -> Dict[str, Any]:
    """
    API: Récupère la liste des thèmes disponibles.
    
    Returns:
        Dict avec liste des thèmes
    """
    themes = list(PREDEFINED_THEMES.values())
    
    # Ajouter les thèmes personnalisés
    if _THEMES_DIR.exists():
        for theme_file in _THEMES_DIR.glob("*.json"):
            try:
                with open(theme_file, "r", encoding="utf-8") as f:
                    custom_theme = json.load(f)
                    if custom_theme not in themes:
                        themes.append(custom_theme)
            except Exception:
                continue
    
    return {"themes": themes}


def api_get_theme(theme_id: str) -> Dict[str, Any]:
    """
    API: Récupère un thème spécifique.
    
    Args:
        theme_id: ID du thème
    
    Returns:
        Dict avec données du thème ou error
    """
    # Vérifier dans les thèmes prédéfinis
    if theme_id in PREDEFINED_THEMES:
        return {"theme": PREDEFINED_THEMES[theme_id]}
    
    # Vérifier dans les thèmes personnalisés
    if _THEMES_DIR.exists():
        theme_file = _THEMES_DIR / f"{theme_id}.json"
        if theme_file.exists():
            try:
                with open(theme_file, "r", encoding="utf-8") as f:
                    return {"theme": json.load(f)}
            except Exception as e:
                return {"error": str(e)}
    
    return {"error": "Theme not found"}


def api_create_custom_theme(theme_id: str, name: str, colors: Dict[str, str]) -> Dict[str, Any]:
    """
    API: Crée un thème personnalisé.
    
    Args:
        theme_id: ID unique du thème
        name: Nom du thème
        colors: Dictionnaire des couleurs
    
    Returns:
        Dict avec success ou error
    """
    try:
        _THEMES_DIR.mkdir(parents=True, exist_ok=True)
        
        theme_data = {
            "id": theme_id,
            "name": name,
            "description": f"Custom theme: {name}",
            "colors": colors,
            "custom": True
        }
        
        theme_file = _THEMES_DIR / f"{theme_id}.json"
        with open(theme_file, "w", encoding="utf-8") as f:
            json.dump(theme_data, f, ensure_ascii=False, indent=2)
        
        return {"success": True, "theme_id": theme_id}
    
    except Exception as e:
        return {"error": str(e)}


def api_delete_theme(theme_id: str) -> Dict[str, Any]:
    """
    API: Supprime un thème personnalisé.
    
    Args:
        theme_id: ID du thème à supprimer
    
    Returns:
        Dict avec success ou error
    """
    # Ne pas permettre la suppression des thèmes prédéfinis
    if theme_id in PREDEFINED_THEMES:
        return {"error": "Cannot delete predefined themes"}
    
    try:
        theme_file = _THEMES_DIR / f"{theme_id}.json"
        if theme_file.exists():
            theme_file.unlink()
            return {"success": True}
        return {"error": "Theme not found"}
    
    except Exception as e:
        return {"error": str(e)}


def api_get_preferences() -> Dict[str, Any]:
    """
    API: Récupère les préférences d'affichage.
    
    Returns:
        Dict avec préférences
    """
    if _PREFS_FILE.exists():
        try:
            with open(_PREFS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    
    # Préférences par défaut
    return {
        "theme": "dark",
        "font_size": "14px",
        "contrast": "normal",
        "reduced_motion": False,
        "keyboard_shortcuts": True,
        "show_tips": True
    }


def api_save_preferences(prefs: Dict[str, Any]) -> Dict[str, Any]:
    """
    API: Sauvegarde les préférences.
    
    Args:
        prefs: Dictionnaire des préférences
    
    Returns:
        Dict avec success ou error
    """
    try:
        _PREFS_FILE.parent.mkdir(parents=True, exist_ok=True)
        
        with open(_PREFS_FILE, "w", encoding="utf-8") as f:
            json.dump(prefs, f, ensure_ascii=False, indent=2)
        
        return {"success": True}
    
    except Exception as e:
        return {"error": str(e)}


def api_get_font_sizes() -> Dict[str, Any]:
    """
    API: Retourne les tailles de police disponibles.
    
    Returns:
        Dict avec liste des tailles
    """
    return {
        "font_sizes": [
            {"label": "Small", "value": "12px"},
            {"label": "Normal", "value": "14px"},
            {"label": "Large", "value": "16px"},
            {"label": "Extra Large", "value": "18px"}
        ]
    }


def api_get_accessibility_options() -> Dict[str, Any]:
    """
    API: Retourne les options d'accessibilité.
    
    Returns:
        Dict avec options d'accessibilité
    """
    return {
        "options": [
            {
                "id": "high_contrast",
                "label": "High Contrast",
                "description": "Enhanced color contrast for better readability",
                "category": "visual"
            },
            {
                "id": "reduced_motion",
                "label": "Reduce Motion",
                "description": "Minimize animations and transitions",
                "category": "motion"
            },
            {
                "id": "larger_text",
                "label": "Larger Text",
                "description": "Increase default font sizes",
                "category": "text"
            },
            {
                "id": "keyboard_nav",
                "label": "Keyboard Navigation",
                "description": "Enhanced keyboard navigation support",
                "category": "navigation"
            },
            {
                "id": "screen_reader",
                "label": "Screen Reader Mode",
                "description": "Optimized for screen readers",
                "category": "assistive"
            }
        ]
    }


def generate_css_variables(theme_id: str = None) -> str:
    """
    Génère les variables CSS pour un thème.
    
    Args:
        theme_id: ID du thème (utilise les préférences si None)
    
    Returns:
        String CSS avec les variables
    """
    if not theme_id:
        prefs = api_get_preferences()
        theme_id = prefs.get("theme", "dark")
    
    theme_result = api_get_theme(theme_id)
    if "error" in theme_result:
        theme_result = api_get_theme("dark")  # Fallback
    
    theme = theme_result.get("theme", {})
    colors = theme.get("colors", {})
    
    css_vars = [":root {"]
    for name, value in colors.items():
        css_vars.append(f"  --color-{name}: {value};")
    css_vars.append("}")
    
    return "\n".join(css_vars)


def export_theme(theme_id: str) -> Dict[str, Any]:
    """
    Exporte un thème au format JSON.
    
    Args:
        theme_id: ID du thème
    
    Returns:
        Dict avec le contenu du thème
    """
    result = api_get_theme(theme_id)
    if "error" in result:
        return result
    
    return {
        "success": True,
        "content": json.dumps(result.get("theme", {}), indent=2, ensure_ascii=False),
        "filename": f"theme_{theme_id}.json"
    }


def import_theme(theme_data: Dict) -> Dict[str, Any]:
    """
    Importe un thème depuis des données JSON.
    
    Args:
        theme_data: Données du thème
    
    Returns:
        Dict avec success ou error
    """
    theme_id = theme_data.get("id")
    name = theme_data.get("name")
    colors = theme_data.get("colors")
    
    if not theme_id or not name or not colors:
        return {"error": "Invalid theme data: missing id, name, or colors"}
    
    return api_create_custom_theme(theme_id, name, colors)


def register(register_hook):
    """Enregistrement add-on (pas de hooks requis)."""
    _THEMES_DIR.mkdir(parents=True, exist_ok=True)


__all__ = [
    "api_get_themes",
    "api_get_theme",
    "api_create_custom_theme",
    "api_delete_theme",
    "api_get_preferences",
    "api_save_preferences",
    "api_get_font_sizes",
    "api_get_accessibility_options",
    "generate_css_variables",
    "export_theme",
    "import_theme",
    "register",
    "PREDEFINED_THEMES"
]
