
logger = logging.getLogger("addon-card-checker.stealth_executor")
"""
Stealth Executor - Execute stealth plans with Playwright
=========================================================
Module d'exécution des plans stealth pour simuler un comportement humain
réaliste lors des vérifications de cartes.

Fonctionnalités:
- Mouvements souris avec courbes Bézier
- Frappe humaine avec timing variable
- Scrolling naturel
- Prewarm des sessions
- Rotation de fingerprints
- Intégration avec checkout_runner via hooks

Usage:
    from stealth_executor import StealthExecutor
    
    executor = StealthExecutor()
    await executor.execute_prewarming_plan(page, plan)
    await executor.execute_behavior_plan(page, plan)
"""

import asyncio
import json
import logging
import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from base import ADDON_DIR, DATA_DIR, get_logger, load_json, save_json

logger = get_logger("stealth-executor")

# Constants
STEALTH_PLANS_DIR = ADDON_DIR / "stealth" / "plans"
DEFAULT_MOUSE_SPEED = 1.0  # Multiplier for mouse movement duration
DEFAULT_TYPING_SPEED = 1.0  # Multiplier for typing delays


# ============================================================================
# Bézier Curve Helpers
# ============================================================================

def bezier_curve(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    t: float
) -> Tuple[float, float]:
    """
    Calcule un point sur une courbe de Bézier cubique.
    
    Args:
        p0: Point de départ
        p1: Premier point de contrôle
        p2: Second point de contrôle
        p3: Point d'arrivée
        t: Paramètre (0.0 à 1.0)
        
    Returns:
        Tuple (x, y) du point sur la courbe
    """
    t2 = t * t
    t3 = t2 * t
    mt = 1 - t
    mt2 = mt * mt
    mt3 = mt2 * mt
    
    x = mt3 * p0[0] + 3 * mt2 * t * p1[0] + 3 * mt * t2 * p2[0] + t3 * p3[0]
    y = mt3 * p0[1] + 3 * mt2 * t * p1[1] + 3 * mt * t2 * p2[1] + t3 * p3[1]
    
    return (x, y)


def generate_control_points(
    start: Tuple[float, float],
    end: Tuple[float, float],
    randomness: float = 0.3
) -> Tuple[Tuple[float, float], Tuple[float, float]]:
    """
    Génère des points de contrôle pour une courbe Bézier humaine.
    
    Args:
        start: Point de départ
        end: Point d'arrivée
        randomness: Facteur d'aléatoire (0.0 à 1.0)
        
    Returns:
        Tuple de deux points de contrôle
    """
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    distance = math.sqrt(dx * dx + dy * dy)
    
    # Points de contrôle à ~1/3 et ~2/3 du chemin
    offset1 = random.uniform(0.2, 0.4)
    offset2 = random.uniform(0.6, 0.8)
    
    # Déviation perpendiculaire
    perp_x = -dy / distance if distance > 0 else 0
    perp_y = dx / distance if distance > 0 else 0
    
    # Amplitude de la déviation
    deviation1 = distance * randomness * random.uniform(-1, 1)
    deviation2 = distance * randomness * random.uniform(-1, 1)
    
    p1 = (
        start[0] + dx * offset1 + perp_x * deviation1,
        start[1] + dy * offset1 + perp_y * deviation1
    )
    p2 = (
        start[0] + dx * offset2 + perp_x * deviation2,
        start[1] + dy * offset2 + perp_y * deviation2
    )
    
    return p1, p2


def generate_human_path(
    start: Tuple[float, float],
    end: Tuple[float, float],
    steps: int = 50,
    randomness: float = 0.2
) -> List[Tuple[float, float]]:
    """
    Génère un chemin humain entre deux points avec courbe Bézier.
    
    Args:
        start: Point de départ (x, y)
        end: Point d'arrivée (x, y)
        steps: Nombre de points dans le chemin
        randomness: Facteur de courbure aléatoire
        
    Returns:
        Liste de points (x, y)
    """
    p1, p2 = generate_control_points(start, end, randomness)
    
    path = []
    for i in range(steps + 1):
        t = i / steps
        # Easing: accélération/décélération naturelle
        t = ease_out_quad(t)
        point = bezier_curve(start, p1, p2, end, t)
        # Ajouter micro-jitter pour réalisme
        jittered = (
            point[0] + random.gauss(0, 0.5),
            point[1] + random.gauss(0, 0.5)
        )
        path.append(jittered)
    
    return path


def ease_out_quad(t: float) -> float:
    """Fonction d'easing quadratique (décélération)."""
    return t * (2 - t)


def ease_in_out_cubic(t: float) -> float:
    """Fonction d'easing cubique (accélération/décélération)."""
    if t < 0.5:
        return 4 * t * t * t
    else:
        return 1 - pow(-2 * t + 2, 3) / 2


def add_jitter(value: float, percent: float = 0.1) -> float:
    """
    Ajoute du bruit gaussien à une valeur.
    
    Args:
        value: Valeur de base
        percent: Pourcentage de variation (0.0 à 1.0)
        
    Returns:
        Valeur avec jitter
    """
    deviation = value * percent
    return value + random.gauss(0, deviation)


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class PrewarmStep:
    """Étape de prewarm."""
    action: str
    url: Optional[str] = None
    selector: Optional[str] = None
    wait_ms: Optional[int] = None
    description: str = ""


@dataclass
class BehaviorAction:
    """Action de comportement humain."""
    type: str  # mouse_move, click, scroll, type, wait
    params: Dict[str, Any] = field(default_factory=dict)
    timing: Dict[str, Any] = field(default_factory=dict)


@dataclass 
class Fingerprint:
    """Fingerprint de navigateur."""
    user_agent: str = ""
    viewport: Dict[str, int] = field(default_factory=lambda: {"width": 1920, "height": 1080})
    locale: str = "en-US"
    timezone_id: str = "Europe/Paris"
    color_scheme: str = "light"
    webgl_vendor: str = ""
    webgl_renderer: str = ""
    platform: str = "Win32"
    hardware_concurrency: int = 8
    device_memory: int = 8
    extra: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Stealth Plan Loader
# ============================================================================

class StealthPlanLoader:
    """Charge et valide les plans stealth depuis JSON."""
    
    def __init__(self, plans_dir: Optional[Path] = None):
        self.plans_dir = plans_dir or STEALTH_PLANS_DIR
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._ensure_plans_dir()
    
    def _ensure_plans_dir(self) -> None:
        """Crée le répertoire des plans s'il n'existe pas."""
        self.plans_dir.mkdir(parents=True, exist_ok=True)
    
    def load_plan(self, plan_name: str) -> Optional[Dict[str, Any]]:
        """
        Charge un plan par son nom.
        
        Args:
            plan_name: Nom du plan (sans extension)
            
        Returns:
            Plan dict ou None si non trouvé
        """
        if plan_name in self._cache:
            return self._cache[plan_name]
        
        plan_path = self.plans_dir / f"{plan_name}.json"
        if not plan_path.exists():
            logger.warning(f"Plan not found: {plan_name}")
            return None
        
        plan = load_json(plan_path)
        if plan:
            self._cache[plan_name] = plan
        return plan
    
    def list_plans(self) -> List[str]:
        """Liste tous les plans disponibles."""
        if not self.plans_dir.exists():
            return []
        return [f.stem for f in self.plans_dir.glob("*.json")]
    
    def reload(self, plan_name: Optional[str] = None) -> None:
        """Recharge le cache des plans."""
        if plan_name:
            self._cache.pop(plan_name, None)
        else:
            self._cache.clear()


# ============================================================================
# Main Executor Class
# ============================================================================

class StealthExecutor:
    """
    Exécuteur de plans stealth pour simuler un comportement humain.
    
    Intègre:
    - Prewarm de session
    - Mouvements souris Bézier
    - Scrolling naturel
    - Frappe humaine
    - Rotation de fingerprints
    """
    
    # Hooks pour intégration avec checkout_runner
    _hooks: Dict[str, List[Callable]] = {
        "before_prewarm": [],
        "after_prewarm": [],
        "before_behavior": [],
        "after_behavior": [],
        "before_checkout": [],
        "after_checkout": [],
        "on_fingerprint_applied": [],
    }
    
    def __init__(
        self,
        mouse_speed: float = DEFAULT_MOUSE_SPEED,
        typing_speed: float = DEFAULT_TYPING_SPEED,
        plans_dir: Optional[Path] = None
    ):
        """
        Args:
            mouse_speed: Multiplicateur de vitesse souris (< 1 = plus lent)
            typing_speed: Multiplicateur de vitesse frappe
            plans_dir: Répertoire des plans JSON
        """
        self.mouse_speed = mouse_speed
        self.typing_speed = typing_speed
        self.plan_loader = StealthPlanLoader(plans_dir)
        
        # État interne
        self._current_mouse_pos: Tuple[float, float] = (0, 0)
        self._last_action_time: float = 0
        self._session_start: float = 0
        self._actions_count: int = 0
        
        logger.info(f"StealthExecutor initialized (mouse={mouse_speed}x, typing={typing_speed}x)")
    
    # ========================================================================
    # Hooks System
    # ========================================================================
    
    @classmethod
    def register_hook(cls, event: str, callback: Callable) -> None:
        """
        Enregistre un hook pour un événement.
        
        Args:
            event: Nom de l'événement
            callback: Fonction callback
        """
        if event in cls._hooks:
            cls._hooks[event].append(callback)
            logger.debug(f"Hook registered: {event} -> {callback.__name__}")
    
    @classmethod
    def unregister_hook(cls, event: str, callback: Callable) -> bool:
        """Retire un hook."""
        if event in cls._hooks and callback in cls._hooks[event]:
            cls._hooks[event].remove(callback)
            return True
        return False
    
    async def _trigger_hooks(self, event: str, **kwargs) -> None:
        """Déclenche tous les hooks pour un événement."""
        for callback in self._hooks.get(event, []):
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(**kwargs)
                else:
                    callback(**kwargs)
            except Exception as e:
                logger.error(f"Hook error ({event}): {e}")
    
    # ========================================================================
    # Random Pause
    # ========================================================================
    
    async def random_pause(
        self,
        min_ms: int = 50,
        max_ms: int = 200,
        jitter_percent: float = 0.2
    ) -> float:
        """
        Pause aléatoire avec distribution naturelle.
        
        Args:
            min_ms: Délai minimum en ms
            max_ms: Délai maximum en ms
            jitter_percent: Variation supplémentaire
            
        Returns:
            Délai effectif en secondes
        """
        # Distribution log-normale pour des pauses plus naturelles
        mean = (min_ms + max_ms) / 2
        sigma = (max_ms - min_ms) / 4
        
        delay_ms = random.gauss(mean, sigma)
        delay_ms = max(min_ms, min(max_ms, delay_ms))
        delay_ms = add_jitter(delay_ms, jitter_percent)
        
        delay_s = delay_ms / 1000.0
        await asyncio.sleep(delay_s)
        
        return delay_s
    
    # ========================================================================
    # Mouse Movement
    # ========================================================================
    
    async def simulate_mouse_movement(
        self,
        page,
        from_pos: Tuple[float, float],
        to_pos: Tuple[float, float],
        steps: Optional[int] = None,
        duration_ms: Optional[int] = None
    ) -> None:
        """
        Simule un mouvement de souris humain avec courbe Bézier.
        
        Args:
            page: Page Playwright
            from_pos: Position de départ (x, y)
            to_pos: Position d'arrivée (x, y)
            steps: Nombre d'étapes (auto-calculé si None)
            duration_ms: Durée totale en ms (auto-calculé si None)
        """
        # Calculer la distance
        dx = to_pos[0] - from_pos[0]
        dy = to_pos[1] - from_pos[1]
        distance = math.sqrt(dx * dx + dy * dy)
        
        # Nombre d'étapes basé sur la distance
        if steps is None:
            steps = max(10, int(distance / 10))
            steps = min(100, steps)  # Cap à 100 steps
        
        # Durée basée sur la distance (loi de Fitts simplifiée)
        if duration_ms is None:
            base_duration = 100 + distance * 1.5
            duration_ms = int(add_jitter(base_duration, 0.2) / self.mouse_speed)
        
        # Générer le chemin
        path = generate_human_path(from_pos, to_pos, steps)
        
        # Intervalle entre chaque point
        interval = (duration_ms / 1000.0) / len(path)
        
        # Exécuter le mouvement
        for point in path:
            await page.mouse.move(point[0], point[1])
            await asyncio.sleep(add_jitter(interval, 0.3))
        
        # Mettre à jour la position courante
        self._current_mouse_pos = to_pos
        self._actions_count += 1
    
    async def move_to_element(
        self,
        page,
        selector: str,
        offset: Tuple[float, float] = (0, 0)
    ) -> Optional[Tuple[float, float]]:
        """
        Déplace la souris vers un élément.
        
        Args:
            page: Page Playwright
            selector: Sélecteur CSS
            offset: Décalage par rapport au centre
            
        Returns:
            Position finale ou None si élément non trouvé
        """
        try:
            element = await page.wait_for_selector(selector, timeout=5000)
            if not element:
                return None
            
            box = await element.bounding_box()
            if not box:
                return None
            
            # Calculer le centre avec offset et jitter
            target_x = box["x"] + box["width"] / 2 + offset[0]
            target_y = box["y"] + box["height"] / 2 + offset[1]
            
            # Ajouter un petit jitter pour ne pas toujours cliquer au centre exact
            target_x = add_jitter(target_x, 0.05)
            target_y = add_jitter(target_y, 0.05)
            
            target = (target_x, target_y)
            
            await self.simulate_mouse_movement(page, self._current_mouse_pos, target)
            
            return target
            
        except Exception as e:
            logger.debug(f"Failed to move to element {selector}: {e}")
            return None
    
    # ========================================================================
    # Random Scroll
    # ========================================================================
    
    async def random_scroll(
        self,
        page,
        direction: Optional[str] = None,
        min_delta: int = 100,
        max_delta: int = 400
    ) -> int:
        """
        Effectue un scroll naturel.
        
        Args:
            page: Page Playwright
            direction: "up", "down" ou None (aléatoire)
            min_delta: Déplacement minimum en pixels
            max_delta: Déplacement maximum en pixels
            
        Returns:
            Delta de scroll effectué
        """
        if direction is None:
            direction = random.choice(["up", "down"])
        
        # Delta avec distribution naturelle
        delta = int(random.triangular(min_delta, max_delta, (min_delta + max_delta) / 2))
        
        if direction == "up":
            delta = -delta
        
        # Scroll progressif (pas instantané)
        steps = random.randint(3, 8)
        step_delta = delta / steps
        
        for _ in range(steps):
            await page.mouse.wheel(0, step_delta)
            await asyncio.sleep(random.uniform(0.02, 0.08))
        
        # Pause après scroll
        await self.random_pause(100, 300)
        
        self._actions_count += 1
        return delta
    
    async def scroll_to_element(
        self,
        page,
        selector: str,
        smooth: bool = True
    ) -> bool:
        """
        Scroll jusqu'à ce qu'un élément soit visible.
        
        Args:
            page: Page Playwright
            selector: Sélecteur CSS
            smooth: Utiliser un scroll progressif
            
        Returns:
            True si élément trouvé
        """
        try:
            if smooth:
                await page.evaluate(f'''
                    document.querySelector("{selector}")?.scrollIntoView({{
                        behavior: 'smooth',
                        block: 'center'
                    }});
                ''')
                await self.random_pause(300, 600)
            else:
                await page.locator(selector).scroll_into_view_if_needed()
            
            return True
        except Exception as e:
            logger.debug(f"Failed to scroll to {selector}: {e}")
            return False
    
    # ========================================================================
    # Human Typing
    # ========================================================================
    
    async def simulate_human_typing(
        self,
        page,
        selector: str,
        text: str,
        clear_first: bool = True,
        mistakes_rate: float = 0.02
    ) -> bool:
        """
        Simule une frappe humaine avec timing variable et erreurs occasionnelles.
        
        Args:
            page: Page Playwright
            selector: Sélecteur CSS du champ
            text: Texte à taper
            clear_first: Effacer le champ avant de taper
            mistakes_rate: Taux d'erreurs de frappe (0.0 à 0.1)
            
        Returns:
            True si réussi
        """
        try:
            element = await page.wait_for_selector(selector, timeout=5000)
            if not element:
                return False
            
            # Déplacer la souris vers l'élément
            await self.move_to_element(page, selector)
            
            # Clic pour focus
            await element.click()
            await self.random_pause(50, 150)
            
            # Clear si demandé
            if clear_first:
                await page.keyboard.press("Control+a")
                await self.random_pause(30, 80)
                await page.keyboard.press("Backspace")
                await self.random_pause(50, 150)
            
            # Taper caractère par caractère
            for i, char in enumerate(text):
                # Simuler une erreur occasionnelle
                if random.random() < mistakes_rate and char.isalpha():
                    # Taper un mauvais caractère
                    wrong_char = random.choice("azertyuiopqsdfghjklmwxcvbn")
                    await page.keyboard.type(wrong_char, delay=self._get_keystroke_delay())
                    await self.random_pause(100, 300)  # Pause de réflexion
                    await page.keyboard.press("Backspace")
                    await self.random_pause(50, 100)
                
                # Taper le bon caractère
                delay = self._get_keystroke_delay()
                await page.keyboard.type(char, delay=delay)
                
                # Micro-pause entre les mots
                if char == " ":
                    await self.random_pause(50, 150)
            
            self._actions_count += 1
            return True
            
        except Exception as e:
            logger.error(f"Typing failed for {selector}: {e}")
            return False
    
    def _get_keystroke_delay(self) -> int:
        """Retourne un délai de frappe réaliste en ms."""
        # Distribution log-normale centrée sur ~80ms
        base_delay = random.gauss(80, 30)
        base_delay = max(30, min(200, base_delay))
        return int(base_delay / self.typing_speed)
    
    # ========================================================================
    # Fingerprint Rotation
    # ========================================================================
    
    async def apply_fingerprint_rotation(
        self,
        context,
        fingerprint: Union[Fingerprint, Dict[str, Any]]
    ) -> bool:
        """
        Applique un fingerprint au contexte Playwright.
        
        Args:
            context: Contexte Playwright
            fingerprint: Fingerprint à appliquer
            
        Returns:
            True si réussi
        """
        if isinstance(fingerprint, dict):
            fp = Fingerprint(**{k: v for k, v in fingerprint.items() 
                               if k in Fingerprint.__dataclass_fields__})
        else:
            fp = fingerprint
        
        try:
            # Script d'injection pour modifier les propriétés du navigateur
            injection_script = f'''
                // Override navigator properties
                Object.defineProperty(navigator, 'platform', {{
                    get: () => '{fp.platform}'
                }});
                Object.defineProperty(navigator, 'hardwareConcurrency', {{
                    get: () => {fp.hardware_concurrency}
                }});
                Object.defineProperty(navigator, 'deviceMemory', {{
                    get: () => {fp.device_memory}
                }});
                
                // WebGL spoofing
                const getParameter = WebGLRenderingContext.prototype.getParameter;
                WebGLRenderingContext.prototype.getParameter = function(parameter) {{
                    if (parameter === 37445) return '{fp.webgl_vendor}';
                    if (parameter === 37446) return '{fp.webgl_renderer}';
                    return getParameter.call(this, parameter);
                }};
                
                // Also for WebGL2
                if (typeof WebGL2RenderingContext !== 'undefined') {{
                    const getParameter2 = WebGL2RenderingContext.prototype.getParameter;
                    WebGL2RenderingContext.prototype.getParameter = function(parameter) {{
                        if (parameter === 37445) return '{fp.webgl_vendor}';
                        if (parameter === 37446) return '{fp.webgl_renderer}';
                        return getParameter2.call(this, parameter);
                    }};
                }}
            '''
            
            await context.add_init_script(injection_script)
            
            # Déclencher le hook
            await self._trigger_hooks("on_fingerprint_applied", fingerprint=fp)
            
            logger.info(f"Fingerprint applied: {fp.platform}, {fp.hardware_concurrency} cores")
            return True
            
        except Exception as e:
            logger.error(f"Failed to apply fingerprint: {e}")
            return False
    
    def generate_random_fingerprint(self, base: Optional[str] = None) -> Fingerprint:
        """
        Génère un fingerprint aléatoire réaliste.
        
        Args:
            base: Type de base ("windows", "mac", "linux")
            
        Returns:
            Fingerprint généré
        """
        bases = {
            "windows": {
                "platform": "Win32",
                "user_agents": [
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
                ],
                "webgl_vendors": ["Google Inc. (NVIDIA)", "Google Inc. (AMD)", "Google Inc. (Intel)"],
                "webgl_renderers": [
                    "ANGLE (NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0)",
                    "ANGLE (AMD Radeon RX 580 Direct3D11 vs_5_0 ps_5_0)",
                    "ANGLE (Intel(R) UHD Graphics 630 Direct3D11 vs_5_0 ps_5_0)",
                ]
            },
            "mac": {
                "platform": "MacIntel",
                "user_agents": [
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
                ],
                "webgl_vendors": ["Apple Inc."],
                "webgl_renderers": [
                    "Apple M1 Pro",
                    "Apple M2",
                    "AMD Radeon Pro 5500M OpenGL Engine",
                ]
            },
            "linux": {
                "platform": "Linux x86_64",
                "user_agents": [
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
                ],
                "webgl_vendors": ["Mesa", "NVIDIA Corporation"],
                "webgl_renderers": [
                    "Mesa Intel(R) UHD Graphics 630",
                    "NVIDIA GeForce GTX 1080/PCIe/SSE2",
                ]
            }
        }
        
        if base is None:
            base = random.choice(list(bases.keys()))
        
        config = bases.get(base, bases["windows"])
        
        return Fingerprint(
            user_agent=random.choice(config["user_agents"]),
            viewport={
                "width": random.choice([1920, 1680, 1536, 1440, 1366]),
                "height": random.choice([1080, 1050, 864, 900, 768])
            },
            locale=random.choice(["en-US", "en-GB", "fr-FR", "de-DE"]),
            timezone_id=random.choice(["Europe/Paris", "Europe/London", "America/New_York", "Europe/Berlin"]),
            color_scheme=random.choice(["light", "dark"]),
            webgl_vendor=random.choice(config["webgl_vendors"]),
            webgl_renderer=random.choice(config["webgl_renderers"]),
            platform=config["platform"],
            hardware_concurrency=random.choice([4, 8, 12, 16]),
            device_memory=random.choice([4, 8, 16, 32])
        )
    
    # ========================================================================
    # Prewarming Plan Execution
    # ========================================================================
    
    async def execute_prewarming_plan(
        self,
        page,
        plan: Union[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Exécute un plan de prewarm pour établir une session légitime.
        
        Args:
            page: Page Playwright
            plan: Nom du plan ou dict du plan
            
        Returns:
            Dict avec résultats d'exécution
        """
        # Charger le plan si c'est un nom
        if isinstance(plan, str):
            plan = self.plan_loader.load_plan(plan)
            if not plan:
                return {"success": False, "error": f"Plan not found: {plan}"}
        
        self._session_start = time.time()
        results = {
            "success": True,
            "steps_completed": 0,
            "steps_total": 0,
            "duration_ms": 0,
            "errors": []
        }
        
        await self._trigger_hooks("before_prewarm", page=page, plan=plan)
        
        try:
            steps = plan.get("prewarm_steps", plan.get("steps", []))
            results["steps_total"] = len(steps)
            
            for i, step in enumerate(steps):
                action = step.get("action", "")
                logger.debug(f"Prewarm step {i+1}/{len(steps)}: {action}")
                
                try:
                    if action == "visit":
                        url = step.get("url", "")
                        if url:
                            await page.goto(url, wait_until="domcontentloaded")
                            await self.random_pause(
                                step.get("wait_min_ms", 1000),
                                step.get("wait_max_ms", 3000)
                            )
                    
                    elif action == "browse":
                        # Simulation de navigation
                        await self._simulate_browsing(page, step)
                    
                    elif action == "scroll":
                        scroll_count = step.get("count", random.randint(2, 5))
                        for _ in range(scroll_count):
                            await self.random_scroll(page)
                    
                    elif action == "click":
                        selector = step.get("selector")
                        if selector:
                            await self.move_to_element(page, selector)
                            await page.click(selector)
                            await self.random_pause(200, 500)
                    
                    elif action == "wait":
                        await self.random_pause(
                            step.get("min_ms", 500),
                            step.get("max_ms", 2000)
                        )
                    
                    elif action == "mouse_random":
                        await self._random_mouse_movements(page, step)
                    
                    results["steps_completed"] += 1
                    
                except Exception as e:
                    results["errors"].append(f"Step {i+1} ({action}): {str(e)}")
                    logger.warning(f"Prewarm step failed: {e}")
            
            results["duration_ms"] = int((time.time() - self._session_start) * 1000)
            
        except Exception as e:
            results["success"] = False
            results["errors"].append(str(e))
            logger.error(f"Prewarm plan failed: {e}")
        
        await self._trigger_hooks("after_prewarm", page=page, results=results)
        
        return results
    
    async def _simulate_browsing(self, page, step: Dict[str, Any]) -> None:
        """Simule un comportement de navigation."""
        # Mouvements souris aléatoires
        viewport = page.viewport_size or {"width": 1920, "height": 1080}
        
        for _ in range(random.randint(2, 4)):
            target_x = random.randint(100, viewport["width"] - 100)
            target_y = random.randint(100, viewport["height"] - 100)
            
            await self.simulate_mouse_movement(
                page,
                self._current_mouse_pos,
                (target_x, target_y)
            )
            await self.random_pause(200, 600)
        
        # Quelques scrolls
        for _ in range(random.randint(1, 3)):
            await self.random_scroll(page)
    
    async def _random_mouse_movements(self, page, step: Dict[str, Any]) -> None:
        """Effectue des mouvements de souris aléatoires."""
        count = step.get("count", random.randint(3, 7))
        viewport = page.viewport_size or {"width": 1920, "height": 1080}
        
        for _ in range(count):
            target = (
                random.randint(50, viewport["width"] - 50),
                random.randint(50, viewport["height"] - 50)
            )
            await self.simulate_mouse_movement(page, self._current_mouse_pos, target)
            await self.random_pause(100, 400)
    
    # ========================================================================
    # Behavior Plan Execution
    # ========================================================================
    
    async def execute_behavior_plan(
        self,
        page,
        plan: Union[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Exécute un plan de comportement humain.
        
        Args:
            page: Page Playwright
            plan: Nom du plan ou dict du plan
            
        Returns:
            Dict avec résultats
        """
        if isinstance(plan, str):
            plan = self.plan_loader.load_plan(plan)
            if not plan:
                return {"success": False, "error": f"Plan not found: {plan}"}
        
        results = {
            "success": True,
            "actions_completed": 0,
            "actions_total": 0,
            "duration_ms": 0,
            "errors": []
        }
        
        await self._trigger_hooks("before_behavior", page=page, plan=plan)
        
        start_time = time.time()
        
        try:
            actions = plan.get("behavior_actions", plan.get("actions", []))
            results["actions_total"] = len(actions)
            
            for i, action in enumerate(actions):
                action_type = action.get("type", "")
                params = action.get("params", {})
                timing = action.get("timing", {})
                
                logger.debug(f"Behavior action {i+1}/{len(actions)}: {action_type}")
                
                try:
                    # Pause avant l'action
                    if timing.get("delay_before_ms"):
                        await asyncio.sleep(timing["delay_before_ms"] / 1000)
                    
                    # Exécuter l'action
                    await self._execute_behavior_action(page, action_type, params)
                    
                    # Pause après l'action
                    if timing.get("delay_after_ms"):
                        await asyncio.sleep(timing["delay_after_ms"] / 1000)
                    elif timing.get("random_pause"):
                        await self.random_pause(
                            timing.get("min_ms", 100),
                            timing.get("max_ms", 500)
                        )
                    
                    results["actions_completed"] += 1
                    
                except Exception as e:
                    results["errors"].append(f"Action {i+1} ({action_type}): {str(e)}")
                    if not plan.get("continue_on_error", True):
                        raise
            
            results["duration_ms"] = int((time.time() - start_time) * 1000)
            
        except Exception as e:
            results["success"] = False
            results["errors"].append(str(e))
        
        await self._trigger_hooks("after_behavior", page=page, results=results)
        
        return results
    
    async def _execute_behavior_action(
        self,
        page,
        action_type: str,
        params: Dict[str, Any]
    ) -> None:
        """Exécute une action de comportement unique."""
        
        if action_type == "mouse_move":
            from_pos = params.get("from", self._current_mouse_pos)
            to_pos = params.get("to")
            if to_pos:
                await self.simulate_mouse_movement(
                    page,
                    tuple(from_pos),
                    tuple(to_pos),
                    params.get("steps"),
                    params.get("duration_ms")
                )
        
        elif action_type == "mouse_to_element":
            selector = params.get("selector")
            if selector:
                await self.move_to_element(page, selector)
        
        elif action_type == "click":
            selector = params.get("selector")
            if selector:
                await self.move_to_element(page, selector)
                await self.random_pause(50, 150)
                await page.click(selector)
        
        elif action_type == "type":
            selector = params.get("selector")
            text = params.get("text", "")
            if selector and text:
                await self.simulate_human_typing(
                    page,
                    selector,
                    text,
                    params.get("clear_first", True),
                    params.get("mistakes_rate", 0.02)
                )
        
        elif action_type == "scroll":
            direction = params.get("direction")
            await self.random_scroll(
                page,
                direction,
                params.get("min_delta", 100),
                params.get("max_delta", 400)
            )
        
        elif action_type == "scroll_to":
            selector = params.get("selector")
            if selector:
                await self.scroll_to_element(page, selector, params.get("smooth", True))
        
        elif action_type == "wait":
            await self.random_pause(
                params.get("min_ms", 100),
                params.get("max_ms", 500)
            )
        
        elif action_type == "hover":
            selector = params.get("selector")
            if selector:
                await self.move_to_element(page, selector)
                await self.random_pause(200, 500)
        
        else:
            logger.warning(f"Unknown action type: {action_type}")
    
    # ========================================================================
    # Checkout Integration
    # ========================================================================
    
    async def prepare_checkout(
        self,
        page,
        context,
        fingerprint: Optional[Union[Fingerprint, Dict[str, Any]]] = None,
        prewarm_plan: Optional[Union[str, Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Prépare une session de checkout avec fingerprint et prewarm.
        
        Args:
            page: Page Playwright
            context: Contexte Playwright
            fingerprint: Fingerprint à appliquer (ou None pour auto-générer)
            prewarm_plan: Plan de prewarm à exécuter
            
        Returns:
            Dict avec état de préparation
        """
        result = {
            "fingerprint_applied": False,
            "prewarm_completed": False,
            "ready": False,
            "errors": []
        }
        
        await self._trigger_hooks("before_checkout", page=page, context=context)
        
        # Appliquer fingerprint
        if fingerprint is None:
            fingerprint = self.generate_random_fingerprint()
        
        try:
            result["fingerprint_applied"] = await self.apply_fingerprint_rotation(
                context, fingerprint
            )
        except Exception as e:
            result["errors"].append(f"Fingerprint: {str(e)}")
        
        # Exécuter prewarm
        if prewarm_plan:
            try:
                prewarm_result = await self.execute_prewarming_plan(page, prewarm_plan)
                result["prewarm_completed"] = prewarm_result.get("success", False)
                if prewarm_result.get("errors"):
                    result["errors"].extend(prewarm_result["errors"])
            except Exception as e:
                result["errors"].append(f"Prewarm: {str(e)}")
        else:
            result["prewarm_completed"] = True
        
        result["ready"] = result["fingerprint_applied"] and result["prewarm_completed"]
        
        await self._trigger_hooks("after_checkout", page=page, result=result)
        
        return result
    
    # ========================================================================
    # Statistics
    # ========================================================================
    
    def get_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques de la session."""
        return {
            "session_start": self._session_start,
            "session_duration_s": time.time() - self._session_start if self._session_start else 0,
            "actions_count": self._actions_count,
            "current_mouse_pos": self._current_mouse_pos,
            "last_action_time": self._last_action_time
        }
    
    def reset_stats(self) -> None:
        """Réinitialise les statistiques."""
        self._session_start = time.time()
        self._actions_count = 0
        self._last_action_time = 0


# ============================================================================
# Checkout Runner Integration Hooks
# ============================================================================

def setup_checkout_hooks(executor: StealthExecutor) -> None:
    """
    Configure les hooks d'intégration avec checkout_runner.
    
    Usage dans checkout_runner.py:
        from stealth_executor import StealthExecutor, setup_checkout_hooks
        
        executor = StealthExecutor()
        setup_checkout_hooks(executor)
    """
    
    async def on_before_checkout(page=None, context=None, **kwargs):
        """Hook appelé avant le checkout."""
        logger.info("Stealth: Preparing checkout session...")
    
    async def on_after_checkout(page=None, result=None, **kwargs):
        """Hook appelé après le checkout."""
        if result and result.get("ready"):
            logger.info("Stealth: Checkout session ready")
        else:
            logger.warning(f"Stealth: Checkout preparation incomplete: {result}")
    
    StealthExecutor.register_hook("before_checkout", on_before_checkout)
    StealthExecutor.register_hook("after_checkout", on_after_checkout)


# ============================================================================
# Factory Functions
# ============================================================================

def create_executor(
    mouse_speed: float = 1.0,
    typing_speed: float = 1.0,
    setup_hooks: bool = True
) -> StealthExecutor:
    """
    Crée et configure un StealthExecutor.
    
    Args:
        mouse_speed: Multiplicateur vitesse souris
        typing_speed: Multiplicateur vitesse frappe
        setup_hooks: Configurer les hooks checkout_runner
        
    Returns:
        StealthExecutor configuré
    """
    executor = StealthExecutor(mouse_speed, typing_speed)
    
    if setup_hooks:
        setup_checkout_hooks(executor)
    
    return executor


# Export
__all__ = [
    # Classes
    'StealthExecutor',
    'StealthPlanLoader',
    'Fingerprint',
    'PrewarmStep',
    'BehaviorAction',
    # Functions
    'bezier_curve',
    'generate_human_path',
    'generate_control_points',
    'add_jitter',
    'ease_out_quad',
    'ease_in_out_cubic',
    'setup_checkout_hooks',
    'create_executor',
]
