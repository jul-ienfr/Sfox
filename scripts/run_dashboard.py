#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lance le serveur Dashboard (addon-dashboard).

Modes de lancement :
  python scripts/run_dashboard.py           → Mode legacy (http.server, single-threaded)
  python scripts/run_dashboard.py --granian  → Mode Granian (Rust ASGI, multi-worker, recommandé)
  python scripts/run_dashboard.py --native   → Mode pywebview (fenêtre native, nécessite pywebview)

Page web sur http://127.0.0.1:8766/ et API /api/status.
Locale : LOCALE=fr|en (addon-i18n si chargé).
"""
import sys
import importlib.util
from pathlib import Path

from common import _msg, load_addons_once, ensure_src_in_path

ROOT = Path(__file__).resolve().parent.parent
ADDON_INIT = ROOT / "addons" / "addon-dashboard" / "__init__.py"


def _run_legacy(host: str = "127.0.0.1", port: int = 8766):
    """Mode legacy : http.server single-threaded (ancien comportement)."""
    spec = importlib.util.spec_from_file_location("addon_dashboard", ADDON_INIT)
    if not spec or not spec.loader:
        print(_msg("dashboard_error_addon", "Erreur: addon-dashboard introuvable."), file=sys.stderr)
        return 1
    mod = importlib.util.module_from_spec(spec)
    sys.modules["addon_dashboard"] = mod
    mod.__package__ = "addon_dashboard"
    mod.__path__ = [str(ADDON_INIT.parent)]
    spec.loader.exec_module(mod)
    print(_msg("dashboard_url_info", f"Dashboard: http://{host}:{port}/  (Ctrl+C pour arreter)"))
    mod.run_dashboard_server(host=host, port=port)
    return 0


def _run_granian(host: str = "127.0.0.1", port: int = 8766, workers: int = 4):
    """Mode Granian : serveur ASGI Rust multi-worker (recommandé)."""
    import platform

    try:
        from granian import Granian
        from granian.constants import Interfaces
    except ImportError:
        print("Granian non installé. Installez avec: pip install granian", file=sys.stderr)
        print("Fallback vers le mode legacy...", file=sys.stderr)
        return _run_legacy(host, port)

    # Granian ne supporte qu'1 worker sur Windows
    if platform.system() == "Windows":
        workers = 1

    print(f"Dashboard (Granian): http://{host}:{port}/  ({workers} worker{'s' if workers > 1 else ''}, Ctrl+C pour arreter)")

    server = Granian(
        "_dashboard_entry:app",
        address=host,
        port=port,
        workers=workers,
        runtime_threads=2,
        interface=Interfaces.ASGI,
        working_dir=ROOT,
    )
    server.serve()
    return 0


def _set_titlebar_dark(title: str, dark: bool):
    """Change la couleur de la barre de titre Windows (dark/light)."""
    try:
        import ctypes
        hwnd = ctypes.windll.user32.FindWindowW(None, title)
        if not hwnd:
            return
        DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        value = ctypes.c_int(1 if dark else 0)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(value), ctypes.sizeof(value),
        )
    except Exception:
        pass


def _load_window_state(state_file: Path) -> dict | None:
    """Charge la position/taille sauvegardée de la fenêtre."""
    import json
    try:
        if state_file.exists():
            data = json.loads(state_file.read_text(encoding="utf-8"))
            if all(k in data for k in ("x", "y", "width", "height")):
                return data
    except Exception:
        pass
    return None


def _save_window_state(state_file: Path, x: int, y: int, w: int, h: int):
    """Sauvegarde la position/taille de la fenêtre."""
    import json
    try:
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(
            json.dumps({"x": x, "y": y, "width": w, "height": h}),
            encoding="utf-8",
        )
    except Exception:
        pass


def _is_position_visible(x: int, y: int, w: int, h: int) -> bool:
    """Vérifie que la fenêtre est au moins partiellement visible sur un moniteur."""
    try:
        import ctypes
        import ctypes.wintypes

        monitors = []

        def _callback(hMonitor, hdcMonitor, lprcMonitor, dwData):
            rect = lprcMonitor.contents
            monitors.append((rect.left, rect.top, rect.right, rect.bottom))
            return True

        MONITORENUMPROC = ctypes.WINFUNCTYPE(
            ctypes.c_int,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.POINTER(ctypes.wintypes.RECT),
            ctypes.c_double,
        )
        ctypes.windll.user32.EnumDisplayMonitors(
            None, None, MONITORENUMPROC(_callback), 0,
        )

        if not monitors:
            return True  # Pas d'info moniteur → accepter

        # La fenêtre doit avoir au moins 100px visibles sur un moniteur
        min_overlap = 100
        for ml, mt, mr, mb in monitors:
            overlap_x = max(0, min(x + w, mr) - max(x, ml))
            overlap_y = max(0, min(y + h, mb) - max(y, mt))
            if overlap_x >= min_overlap and overlap_y >= min_overlap:
                return True
        return False
    except Exception:
        return True  # Non-Windows ou erreur → accepter


def _run_native(host: str = "127.0.0.1", port: int = 8766):
    """Mode pywebview : fenêtre native (nécessite pywebview)."""
    try:
        import webview
    except ImportError:
        print("pywebview non installé. Installez avec: pip install pywebview", file=sys.stderr)
        return 1

    import threading
    import socket

    # Event signalé dès que le serveur a bindé son socket
    _server_ready = threading.Event()

    # Launch legacy server in background thread
    # (Granian ne supporte pas les threads secondaires — signal handlers)
    spec = importlib.util.spec_from_file_location("addon_dashboard", ADDON_INIT)
    if not spec or not spec.loader:
        print("Erreur: addon-dashboard introuvable.", file=sys.stderr)
        return 1
    mod = importlib.util.module_from_spec(spec)
    sys.modules["addon_dashboard"] = mod
    mod.__package__ = "addon_dashboard"
    mod.__path__ = [str(ADDON_INIT.parent)]
    spec.loader.exec_module(mod)
    # Afficher la version chargée pour confirmer que le nouveau code est bien actif
    started_ts = getattr(mod, "_SERVER_START_TIME", None)
    print(f"[Dashboard] Mode: native (BaseHTTPServer) | Version: {started_ts} | Python: {sys.version.split()[0]}", flush=True)
    threading.Thread(
        target=mod.run_dashboard_server,
        kwargs={"host": host, "port": port, "_ready_event": _server_ready},
        daemon=True,
    ).start()

    # Wait for server to be ready via Event, with lightweight socket probe as fallback
    if not _server_ready.wait(timeout=10):
        # Event non reçu (module legacy sans support) : sonder le socket directement
        import time
        for _ in range(50):
            try:
                s = socket.create_connection((host, port), timeout=0.5)
                s.close()
                break
            except OSError:
                time.sleep(0.1)

    # Dossier de persistance WebView2 (localStorage, cookies, cache)
    storage_path = str(ROOT / "data" / "webview_profile_v2")
    state_file = ROOT / "data" / "webview_profile_v2" / "window_state.json"

    window_title = "Swiftfox Dashboard"

    # Restaurer position/taille sauvegardée
    win_kwargs = {"width": 1400, "height": 900}
    saved = _load_window_state(state_file)
    if saved and _is_position_visible(saved["x"], saved["y"], saved["width"], saved["height"]):
        win_kwargs = {
            "x": saved["x"],
            "y": saved["y"],
            "width": saved["width"],
            "height": saved["height"],
        }

    # Open native window
    window = webview.create_window(
        window_title,
        f"http://{host}:{port}/",
        min_size=(1024, 600),
        **win_kwargs,
    )

    # Expose set_titlebar_theme as window.pywebview.api.set_titlebar_theme(theme)
    def set_titlebar_theme(theme):
        _set_titlebar_dark(window_title, theme == "dark")

    window.expose(set_titlebar_theme)

    def _on_loaded():
        """Applique le thème de la barre de titre au chargement."""
        try:
            theme = window.evaluate_js("localStorage.getItem('dashboard-theme')")
            if theme == "dark":
                _set_titlebar_dark(window_title, True)
        except Exception:
            pass

    window.events.loaded += _on_loaded

    def _on_closing():
        """Sauvegarde la position/taille avant fermeture."""
        try:
            _save_window_state(state_file, window.x, window.y, window.width, window.height)
        except Exception:
            pass

    window.events.closing += _on_closing

    import os
    import shutil
    os.makedirs(storage_path, exist_ok=True)

    # Purger le cache HTTP WebView2 uniquement si la version du projet a changé.
    # On ne touche PAS localStorage, cookies ni sessionStorage.
    _cache_version_file = Path(storage_path) / "cache_version.txt"
    _version_file = ROOT / "VERSION"
    try:
        _current_version = _version_file.read_text(encoding="utf-8").strip() if _version_file.exists() else None
    except Exception:
        _current_version = None

    try:
        _cached_version = _cache_version_file.read_text(encoding="utf-8").strip() if _cache_version_file.exists() else None
    except Exception:
        _cached_version = None

    # Purger si VERSION absente (fallback) ou si la version a changé
    _should_purge = (_current_version is None) or (_current_version != _cached_version)

    if _should_purge:
        _webview2_cache_dirs = [
            Path(storage_path) / "EBWebView" / "Default" / "Cache",
            Path(storage_path) / "EBWebView" / "Default" / "Code Cache",
            Path(storage_path) / "EBWebView" / "Default" / "GPUCache",
        ]
        for _cache_dir in _webview2_cache_dirs:
            if _cache_dir.exists():
                shutil.rmtree(_cache_dir, ignore_errors=True)
        # Enregistrer la nouvelle version après purge (seulement si VERSION existe)
        if _current_version is not None:
            try:
                _cache_version_file.write_text(_current_version, encoding="utf-8")
            except Exception:
                pass

    webview.start(
        debug="--debug" in sys.argv,
        storage_path=storage_path,
        private_mode=False,
    )
    return 0


def main():
    ensure_src_in_path()

    host = "127.0.0.1"
    port = 8766

    if "--native" in sys.argv:
        return _run_native(host, port)
    elif "--granian" in sys.argv or "--fast" in sys.argv:
        workers = 4
        for arg in sys.argv:
            if arg.startswith("--workers="):
                workers = int(arg.split("=")[1])
        return _run_granian(host, port, workers)
    else:
        # Default: use Granian if available, else legacy
        try:
            from granian import Granian
            return _run_granian(host, port)
        except ImportError:
            return _run_legacy(host, port)


if __name__ == "__main__":
    sys.exit(main())
