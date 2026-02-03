#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configure la fenêtre console du launcher (taille + option "toujours au premier plan")
selon data/settings.json (launcher.console_cols, console_lines, console_always_on_top).
Windows uniquement.
"""
import json
import sys
from pathlib import Path

def set_console_size(cols: int, lines: int, buffer_lines: int = 3000) -> bool:
    """
    Redimensionne la console actuelle.
    - cols x lines : taille VISIBLE de la fenêtre
    - buffer_lines : hauteur du buffer de défilement (historique)
    Retourne True si OK.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        STD_OUTPUT_HANDLE = -11
        h = kernel32.GetStdHandle(STD_OUTPUT_HANDLE)
        if h is None or h == -1:
            return False
        # COORD: X = colonne, Y = ligne
        class COORD(ctypes.Structure):
            _fields_ = [("X", wintypes.SHORT), ("Y", wintypes.SHORT)]
        class SMALL_RECT(ctypes.Structure):
            _fields_ = [("Left", wintypes.SHORT), ("Top", wintypes.SHORT),
                        ("Right", wintypes.SHORT), ("Bottom", wintypes.SHORT)]
        
        # 1) D'abord réduire la fenêtre visible à une taille minimale (pour éviter erreur si buffer < fenêtre)
        small_rect = SMALL_RECT(0, 0, min(cols - 1, 79), min(lines - 1, 24))
        kernel32.SetConsoleWindowInfo(h, True, ctypes.byref(small_rect))
        
        # 2) Définir le buffer (cols x buffer_lines pour avoir un historique de scroll)
        if not kernel32.SetConsoleScreenBufferSize(h, COORD(cols, buffer_lines)):
            return False
        
        # 3) Définir la fenêtre visible (cols x lines)
        rect = SMALL_RECT(0, 0, cols - 1, lines - 1)
        if not kernel32.SetConsoleWindowInfo(h, True, ctypes.byref(rect)):
            return False
        return True
    except Exception:
        return False


def resize_for_content(lines_needed: int, min_cols: int = 80, min_lines: int = 20, max_lines: int = 55) -> bool:
    """
    Redimensionne la console selon le contenu à afficher.
    - lines_needed : nombre de lignes de contenu
    - min_cols : largeur minimale requise
    - min_lines/max_lines : bornes pour la hauteur
    Retourne True si OK.
    """
    # Lire la config pour obtenir la largeur de base
    try:
        script_dir = Path(__file__).resolve().parent
        base_dir = script_dir.parent
        config_path = base_dir / "data" / "settings.json"
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                launcher_cfg = json.load(f).get("launcher", {})
            base_cols = launcher_cfg.get("console_cols", 80)
        else:
            base_cols = 80
    except Exception:
        base_cols = 80
    
    # Utiliser le max entre la config et le minimum requis
    cols = max(base_cols, min_cols)
    
    # Ajouter une marge pour header/footer/input
    total_lines = lines_needed + 8
    # Appliquer les bornes
    total_lines = max(min_lines, min(total_lines, max_lines))
    return set_console_size(cols, total_lines)


def set_console_position_top_left() -> bool:
    """Place la fenêtre console en haut à gauche de l'écran (0, 0). Windows uniquement."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        hwnd = kernel32.GetConsoleWindow()
        if not hwnd:
            return False
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        # X=0, Y=0 : coin supérieur gauche ; cx,cy=0 avec SWP_NOSIZE : ne pas modifier la taille
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
        return True
    except Exception:
        return False

def main():
    # Chemin direct vers settings.json (évite les problèmes d'import)
    script_dir = Path(__file__).resolve().parent
    base_dir = script_dir.parent
    config_path = base_dir / "data" / "settings.json"
    
    launcher_cfg = {}
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                launcher_cfg = json.load(f).get("launcher", {})
        except Exception as e:
            print(f"[console_window] Erreur lecture: {e}")
    else:
        print(f"[console_window] Fichier non trouve: {config_path}")

    if sys.platform != "win32":
        return 0

    # Taille de la fenêtre (adaptée au contenu, pas trop grande pour laisser voir le site)
    cols = launcher_cfg.get("console_cols", 80)
    lines = launcher_cfg.get("console_lines", 28)
    buffer_lines = launcher_cfg.get("console_buffer_lines", 3000)
    if isinstance(cols, int) and isinstance(lines, int) and 40 <= cols <= 200 and 10 <= lines <= 60:
        set_console_size(cols, lines, buffer_lines)

    # Fenêtre en haut à gauche du bureau
    set_console_position_top_left()

    on_top = launcher_cfg.get("console_always_on_top", False)
    if not on_top:
        return 0

    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return 0

    user32 = ctypes.windll.user32
    HWND_TOPMOST = -1
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    SWP_NOACTIVATE = 0x0010
    FLAGS = SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE

    target_title = "CAMOUFOX"
    found_hwnd = []

    def enum_cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd) + 1
            buf = ctypes.create_unicode_buffer(length)
            user32.GetWindowTextW(hwnd, buf, length)
            if target_title in buf.value:
                found_hwnd.append(hwnd)
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
    if not found_hwnd:
        return 0
    hwnd = found_hwnd[0]
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, FLAGS)
    return 0

if __name__ == "__main__":
    sys.exit(main())
