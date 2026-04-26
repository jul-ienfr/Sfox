#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Recording Engine - Module partage entre site_recorder et hybrid_checkout.

Composants reutilisables extraits de site_recorder.py (~2832 lignes)
et hybrid_checkout.py (~482 lignes) pour eliminer la duplication.

Composants :
- EventCapture     : Dedup O(1) par set, normalisation events
- KeyboardListener : Thread polling Win32 GetAsyncKeyState, debounce
- FrameInjector    : Injection JS dans page + iframes
- DialogHandler    : page.on("dialog") auto-accept/log
- PageHealthCheck  : Heartbeat, detection crash, recovery
- MemoryGuard      : Monitoring events, purge quand seuil depasse
- OverlayManager   : Injection/update/hide overlay JS
"""

import json
import sys
import time
import threading
import logging
from typing import Dict, Any, Callable, Optional, List, Set, Tuple

_logger = logging.getLogger("recording_engine")


# ═══════════════════════════════════════════════════════════
# EventCapture - Dedup O(1) par set
# Source: RecorderState._seen_events (site_recorder.py:78-125)
# ═══════════════════════════════════════════════════════════

class EventCapture:
    """Deduplication thread-safe des evenements captures.

    Utilise un set pour la dedup O(1) avec une cle configurable.
    Par defaut : (timestamp, type, selector[:80]).
    """

    # Maximum entries before eviction to prevent unbounded memory growth (#143)
    _MAX_SEEN = 10000

    def __init__(self, dedup_key_fn: Optional[Callable[[dict], tuple]] = None):
        self._lock = threading.Lock()
        self._seen: Set[tuple] = set()
        self._seen_times: Dict[tuple, float] = {}
        self._dedup_key_fn = dedup_key_fn or self._default_key

    @staticmethod
    def _default_key(event: dict) -> tuple:
        return (
            event.get("timestamp"),
            event.get("type", ""),
            (event.get("selector") or "")[:80]
        )

    def is_duplicate(self, event: dict) -> bool:
        key = self._dedup_key_fn(event)
        with self._lock:
            return key in self._seen

    def register(self, event: dict) -> bool:
        """Enregistre un event. Retourne False si c'est un doublon."""
        key = self._dedup_key_fn(event)
        now = time.time()
        with self._lock:
            if key in self._seen:
                return False
            self._seen.add(key)
            self._seen_times[key] = now
            # Evict old entries when over limit (#143)
            if len(self._seen) > self._MAX_SEEN:
                cutoff = now - 60
                expired = [k for k, t in self._seen_times.items() if t < cutoff]
                if not expired:
                    sorted_keys = sorted(self._seen_times, key=self._seen_times.get)
                    expired = sorted_keys[:len(sorted_keys) // 2]
                for k in expired:
                    self._seen.discard(k)
                    self._seen_times.pop(k, None)
            return True

    def clear(self):
        with self._lock:
            self._seen.clear()
            self._seen_times.clear()

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._seen)


# ═══════════════════════════════════════════════════════════
# KeyboardListener - Thread polling Win32
# Source: keyboard_listener_thread() (site_recorder.py:410-458)
#       + _check_keys_win32() (hybrid_checkout.py:44-70)
# ═══════════════════════════════════════════════════════════

class KeyboardListener:
    """Thread Win32 pour ecouter les touches clavier avec debounce.

    Usage:
        listener = KeyboardListener(
            key_map={0x70: "phase", 0x73: "note", 0x1B: "stop"},
            callback=on_key
        )
        listener.start()
        # ... plus tard ...
        listener.stop()
    """

    def __init__(
        self,
        key_map: Dict[int, str],
        callback: Callable[[str], None],
        debounce_ms: int = 250,
        poll_interval: float = 0.05,
    ):
        self._key_map = key_map
        self._callback = callback
        self._debounce_ms = debounce_ms
        self._poll_interval = poll_interval
        self._stop_flag = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._last_pressed: Dict[int, float] = {}

    @property
    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if sys.platform != "win32":
            return
        if self.is_running:
            return
        self._stop_flag.clear()
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_flag.set()
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _poll_loop(self):
        try:
            import ctypes
            user32 = ctypes.windll.user32
        except (OSError, AttributeError):
            return

        last_states: Dict[int, bool] = {}

        while not self._stop_flag.is_set():
            try:
                now = time.time()
                for vk, action_name in self._key_map.items():
                    pressed = (user32.GetAsyncKeyState(vk) & 0x8000) != 0
                    was_pressed = last_states.get(vk, False)

                    # Detecter front montant avec debounce
                    if pressed and not was_pressed:
                        with self._lock:
                            last_time = self._last_pressed.get(vk, 0)
                        if (now - last_time) * 1000 >= self._debounce_ms:
                            with self._lock:
                                self._last_pressed[vk] = now
                            try:
                                self._callback(action_name)
                            except Exception:
                                _logger.warning("KeyboardListener callback error for %s", action_name, exc_info=True)

                    last_states[vk] = pressed
            except OSError:
                pass

            time.sleep(self._poll_interval)


# ═══════════════════════════════════════════════════════════
# FrameInjector - Injection JS dans page + iframes
# Source: _on_frame_attached() (site_recorder.py:1971-1993)
# ═══════════════════════════════════════════════════════════

# Domaines tiers a ne pas instrumenter
DEFAULT_IFRAME_BLOCKLIST = (
    'paypal.com', 'stripe.com', 'recaptcha.net', 'google.com/recaptcha',
    'gstatic.com', 'adyen.com', 'braintree', 'mollie.com', 'mollie.nl',
    'checkout.com', 'worldpay', 'klarna', 'hcaptcha.com',
)


_FRAME_EVAL_TIMEOUT_MS = 2000  # Timeout pour frame.evaluate() - court pour ne pas bloquer l'event loop


class FrameInjector:
    """Injection de scripts JS dans la page principale et ses iframes.

    Gere le filtrage des frames invisibles, blocklist, cross-origin.
    """

    def __init__(self, blocklist: tuple = DEFAULT_IFRAME_BLOCKLIST, min_size: int = 50):
        self._blocklist = blocklist
        self._min_size = min_size

    def inject_all(self, page, script: str) -> int:
        """Injecte le script dans la page et toutes les frames visibles.

        Returns:
            Nombre de frames injectees (page principale = 1).
        """
        count = 0
        # Page principale
        try:
            page.evaluate(script)
            count += 1
        except Exception:
            _logger.debug("Script injection failed on main page", exc_info=True)

        # Iframes existantes
        for frame in page.frames:
            if frame == page.main_frame:
                continue
            if self._inject_frame(frame, script):
                count += 1

        return count

    def setup_auto_inject(self, page, script: str):
        """Installe un listener pour injecter dans les nouvelles frames."""
        def _on_attached(frame):
            try:
                self._inject_frame(frame, script)
            except Exception:
                _logger.debug("Frame auto-inject failed for %s", getattr(frame, 'url', '?'), exc_info=True)
        page.on("frameattached", _on_attached)

    def _inject_frame(self, frame, script: str) -> bool:
        """Injecte dans une frame individuelle avec filtrage."""
        try:
            url = frame.url
            if not url or url in ("about:blank", "about:srcdoc") or url.startswith("javascript:"):
                return False
            url_lower = url.lower()
            if any(domain in url_lower for domain in self._blocklist):
                return False
            # Verifier la taille
            try:
                is_visible = frame.evaluate(
                    f"() => {{ const w = window.innerWidth; const h = window.innerHeight; "
                    f"return w > {self._min_size} && h > {self._min_size}; }}",
                    timeout=_FRAME_EVAL_TIMEOUT_MS
                )
                if not is_visible:
                    return False
            except Exception:
                _logger.debug("Frame visibility check failed, injecting anyway", exc_info=True)
            frame.evaluate(script, timeout=_FRAME_EVAL_TIMEOUT_MS)
            return True
        except Exception:
            _logger.debug("Frame injection failed for %s", getattr(frame, 'url', '?'), exc_info=True)
            return False


# ═══════════════════════════════════════════════════════════
# DialogHandler - Gestion alert/confirm/prompt JS
# GAP: n'existait nulle part dans le codebase
# ═══════════════════════════════════════════════════════════

class DialogHandler:
    """Gestion automatique des dialogs JavaScript (alert, confirm, prompt).

    Installe un listener page.on("dialog") qui auto-accepte les dialogs
    et log chaque occurrence.
    """

    def __init__(self):
        self._dialogs: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._custom_callback: Optional[Callable] = None

    def install(self, page, on_dialog_cb: Optional[Callable] = None):
        """Installe le handler sur une page Playwright."""
        with self._lock:
            self._custom_callback = on_dialog_cb
        page.on("dialog", self._handle)

    def auto_accept_all(self, page):
        """Raccourci : installe le handler en mode auto-accept."""
        self.install(page)

    def _handle(self, dialog):
        try:
            info = {
                "type": dialog.type,
                "message": dialog.message[:200] if dialog.message else "",
                "timestamp": int(time.time() * 1000),
            }
            with self._lock:
                self._dialogs.append(info)

            with self._lock:
                cb = self._custom_callback
            if cb:
                try:
                    cb(dialog, info)
                    return
                except Exception:
                    _logger.warning("Custom dialog callback failed", exc_info=True)

            # Auto-accept par defaut
            dialog.accept()
        except Exception:
            _logger.debug("Dialog handling failed, attempting dismiss", exc_info=True)
            try:
                dialog.dismiss()
            except Exception:
                _logger.debug("Dialog dismiss also failed", exc_info=True)

    @property
    def dialogs_log(self) -> List[Dict]:
        with self._lock:
            return list(self._dialogs)

    def clear(self):
        with self._lock:
            self._dialogs.clear()


# ═══════════════════════════════════════════════════════════
# PageHealthCheck - Heartbeat, detection crash, recovery
# Source: _on_page_crash() (site_recorder.py:1886-1924)
#       + check_page_alive() (checkout/robustness.py:72-89)
# ═══════════════════════════════════════════════════════════

class PageHealthCheck:
    """Monitoring de la sante d'une page Playwright.

    Fournit un heartbeat periodique et une detection de crash.
    """

    def __init__(self):
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._on_dead_callback: Optional[Callable] = None

    @staticmethod
    def check_alive(page, timeout_ms: int = 3000) -> bool:
        """Verifie que la page repond et n'est pas vide/crash."""
        try:
            result = page.evaluate("() => document.readyState", timeout=timeout_ms)
            if result not in ("complete", "interactive", "loading"):
                return False
            body_length = page.evaluate(
                "() => (document.body?.innerHTML || '').length",
                timeout=timeout_ms
            )
            return body_length > 100
        except Exception:
            return False

    def start_heartbeat(self, page, interval_ms: int = 5000, on_dead_cb: Optional[Callable] = None):
        """Lance un thread qui verifie periodiquement la page."""
        with self._lock:
            self._on_dead_callback = on_dead_cb
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._heartbeat_loop,
            args=(page, interval_ms / 1000.0),
            daemon=True
        )
        self._thread.start()

    def stop_heartbeat(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _heartbeat_loop(self, page, interval_sec: float):
        while not self._stop_event.is_set():
            self._stop_event.wait(interval_sec)
            if self._stop_event.is_set():
                break
            try:
                if not self.check_alive(page):
                    with self._lock:
                        cb = self._on_dead_callback
                    if cb:
                        try:
                            cb()
                        except Exception:
                            _logger.warning("PageHealthCheck on_dead callback failed", exc_info=True)
                    break
            except Exception:
                _logger.debug("PageHealthCheck heartbeat error", exc_info=True)
                break


# ═══════════════════════════════════════════════════════════
# MemoryGuard - Monitoring et purge d'events
# Source: RecorderState.add_event() purge logic (site_recorder.py:108-122)
# ═══════════════════════════════════════════════════════════

class MemoryGuard:
    """Surveillance du volume d'evenements et purge automatique.

    Purge les events non-critiques (scroll, focus, blur) quand
    le seuil est depasse pour eviter l'explosion memoire.
    """

    # Types d'events qui peuvent etre purges en priorite
    PURGEABLE_TYPES = {'scroll', 'focus', 'blur', 'keydown', 'mouse_move'}
    # Types critiques a ne jamais purger
    CRITICAL_TYPES = {
        'form_scan', 'navigation', 'wizard_step_change', 'phase_marker',
        'iframe_detected', 'recorder_installed', 'popup_opened',
        'click', 'input', 'change', 'select', 'submit', 'paste',
        'network_response', 'field_error', 'loading_state'
    }

    def __init__(self, max_events: int = 3000, purge_count: int = 500):
        self._max_events = max_events
        self._purge_count = purge_count

    def check_and_purge(self, events: list) -> list:
        """Verifie si purge necessaire et retourne la liste purgee.

        Modifie la liste in-place ET la retourne.
        """
        if len(events) <= self._max_events:
            return events

        kept = []
        purged = 0
        for evt in events:
            if evt.get("type") in self.PURGEABLE_TYPES and purged < self._purge_count:
                purged += 1
            else:
                kept.append(evt)

        events.clear()
        events.extend(kept)
        return events

    @staticmethod
    def check_memory() -> Dict[str, Any]:
        """Retourne les stats memoire du processus (si psutil disponible)."""
        try:
            import psutil
            proc = psutil.Process()
            mem = proc.memory_info()
            return {
                "rss_mb": round(mem.rss / 1024 / 1024, 1),
                "vms_mb": round(mem.vms / 1024 / 1024, 1),
            }
        except ImportError:
            return {"rss_mb": -1, "vms_mb": -1}


# ═══════════════════════════════════════════════════════════
# OverlayManager - Injection/update/hide overlay JS
# ═══════════════════════════════════════════════════════════

class OverlayManager:
    """Gestion d'un overlay HTML injecte dans la page.

    Fournit des methodes pour injecter, mettre a jour le status,
    highlighter des elements, et masquer l'overlay.
    """

    OVERLAY_ID = "_swiftfox_overlay"

    def inject(self, page, html_template: Optional[str] = None):
        """Injecte l'overlay dans la page."""
        template = html_template or self._default_template()
        try:
            page.evaluate(f"""() => {{
                if (!document.body) return;
                if (document.getElementById('{self.OVERLAY_ID}')) return;
                const div = document.createElement('div');
                div.id = '{self.OVERLAY_ID}';
                div.innerHTML = `{template}`;
                document.body.appendChild(div);
            }}""")
        except Exception:
            _logger.debug("Overlay injection failed", exc_info=True)

    def update_status(self, page, msg: str, msg_type: str = "info"):
        """Met a jour le message de status dans l'overlay."""
        colors = {"info": "#3498db", "warn": "#f39c12", "error": "#e74c3c", "ok": "#2ecc71"}
        color = colors.get(msg_type, "#3498db")
        safe_msg = msg.replace("\\", "\\\\").replace("'", "\\'").replace("`", "\\`").replace("\n", "\\n").replace("\r", "\\r")
        try:
            page.evaluate(f"""() => {{
                const el = document.getElementById('{self.OVERLAY_ID}_status');
                if (el) {{ el.textContent = '{safe_msg}'; el.style.color = '{color}'; }}
            }}""")
        except Exception:
            _logger.debug("Overlay status update failed", exc_info=True)

    def highlight(self, page, selector: str, color: str = "#f39c12"):
        """Highlighte un element avec une bordure coloree."""
        safe_sel = selector.replace("\\", "\\\\").replace("'", "\\'").replace("\n", "").replace("\r", "")
        try:
            page.evaluate(f"""() => {{
                // Retirer highlight precedent
                document.querySelectorAll('._swiftfox_highlight').forEach(el => {{
                    el.style.outline = el.dataset.originalOutline || '';
                    el.classList.remove('_swiftfox_highlight');
                }});
                const el = document.querySelector('{safe_sel}');
                if (el) {{
                    el.dataset.originalOutline = el.style.outline;
                    el.style.outline = '3px solid {color}';
                    el.classList.add('_swiftfox_highlight');
                    el.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
                }}
            }}""")
        except Exception:
            _logger.debug("Overlay highlight failed for selector %s", selector[:50], exc_info=True)

    def hide(self, page):
        """Masque l'overlay."""
        try:
            page.evaluate(f"""() => {{
                const el = document.getElementById('{self.OVERLAY_ID}');
                if (el) el.remove();
                document.querySelectorAll('._swiftfox_highlight').forEach(el => {{
                    el.style.outline = el.dataset.originalOutline || '';
                    el.classList.remove('_swiftfox_highlight');
                }});
            }}""")
        except Exception:
            _logger.debug("Overlay hide failed", exc_info=True)

    @staticmethod
    def _default_template() -> str:
        return """
<div style="position:fixed;top:0;left:0;right:0;z-index:2147483647;
            background:rgba(0,0,0,0.85);color:#fff;font-family:monospace;
            font-size:13px;padding:8px 16px;display:flex;align-items:center;
            gap:16px;pointer-events:none;">
    <span style="color:#f39c12;font-weight:bold;">SWIFTFOX</span>
    <span id="_swiftfox_overlay_status" style="flex:1;color:#3498db;">En attente...</span>
    <span id="_swiftfox_overlay_count" style="color:#2ecc71;">0 actions</span>
</div>"""
