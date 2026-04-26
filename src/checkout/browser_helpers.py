#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module helpers navigateur

Ce module contient les fonctions de gestion de la fenêtre du navigateur.
"""

import ctypes
import sys


def _move_browser_window_top_right() -> None:
    """Place la fenêtre du navigateur (Firefox/Camoufox) le plus en haut à droite possible. Windows uniquement."""
    if sys.platform != "win32":
        return
    try:
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        SM_CXSCREEN = 0
        screen_width = user32.GetSystemMetrics(SM_CXSCREEN)
        found_hwnd = []

        def enum_cb(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                buf = ctypes.create_unicode_buffer(256)
                user32.GetClassNameW(hwnd, buf, 256)
                if buf.value == "MozillaWindowClass":
                    found_hwnd.append(hwnd)
            return True

        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows(WNDENUMPROC(enum_cb), 0)
        if not found_hwnd:
            return
        hwnd = found_hwnd[0]
        class RECT(ctypes.Structure):
            _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                        ("right", wintypes.LONG), ("bottom", wintypes.LONG)]
        rect = RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return
        w = rect.right - rect.left
        # Coller en haut à droite : bord droit de la fenêtre = bord droit de l'écran, bord haut = 0
        new_x = max(0, screen_width - w)
        new_y = 0
        SWP_NOSIZE = 0x0001
        SWP_NOACTIVATE = 0x0010
        user32.SetWindowPos(hwnd, None, new_x, new_y, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
    except Exception:
        pass
