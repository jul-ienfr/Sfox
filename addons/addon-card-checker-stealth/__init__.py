"""
addon-card-checker-stealth - Anti-Detection Module
===================================================
Stealth and anti-detection features for Card Checker.

Features:
- Pre-warming (browse homepage, products before checkout)
- Fingerprint rotation
- User agent matching
- Mouse/keyboard simulation
- Device emulation
- Geo-spoofing

EXECUTION FUNCTIONS:
- execute_prewarm(page, plan) - Executes pre-warming plan with real Playwright actions
- execute_behavior(page, behavior) - Applies human-like behaviors to page interactions
- apply_fingerprint(context, fingerprint) - Configures browser fingerprint settings
"""

import random
import time
import logging
import asyncio
from typing import Dict, Any, Optional, List, Tuple, Union, Callable
from dataclasses import dataclass, field
from enum import Enum

# Utilisation des utilitaires communs
from addons.common import setup_logger

__version__ = "2.0.0"  # Major version bump: now with actual execution
logger = setup_logger("addon-card-checker-stealth")


class PreWarmingStrategy(Enum):
    """Pre-warming strategies."""
    MINIMAL = "minimal"      # Just homepage
    NORMAL = "normal"        # Homepage + product page
    THOROUGH = "thorough"    # Browse multiple pages
    REALISTIC = "realistic"  # Full shopping simulation


@dataclass
class StealthProfile:
    """Stealth profile for a session."""
    user_agent: str = ""
    timezone: str = ""
    language: str = ""
    screen_resolution: Tuple[int, int] = (1920, 1080)
    color_depth: int = 24
    platform: str = ""
    vendor: str = ""
    webgl_vendor: str = ""
    webgl_renderer: str = ""
    geolocation: Optional[Dict[str, float]] = None
    plugins: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_agent": self.user_agent,
            "timezone": self.timezone,
            "language": self.language,
            "screen": f"{self.screen_resolution[0]}x{self.screen_resolution[1]}",
            "color_depth": self.color_depth,
            "platform": self.platform,
            "geolocation": self.geolocation
        }


class PreWarmer:
    """Pre-warm browser session before checkout."""
    
    HOMEPAGE_ACTIONS = [
        {"action": "scroll", "amount": "random", "duration": (1000, 3000)},
        {"action": "hover", "target": "menu", "duration": (500, 1500)},
        {"action": "wait", "duration": (2000, 5000)},
    ]
    
    PRODUCT_ACTIONS = [
        {"action": "scroll", "amount": 0.5, "duration": (1000, 2000)},
        {"action": "hover", "target": "image", "duration": (500, 1000)},
        {"action": "hover", "target": "size_selector", "duration": (300, 800)},
        {"action": "wait", "duration": (1000, 3000)},
    ]
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.enabled = self.config.get("pre_warming_enabled", True)
        self.min_duration = self.config.get("min_duration_ms", 3000)
        self.max_duration = self.config.get("max_duration_ms", 10000)
    
    def get_warm_up_plan(
        self,
        strategy: PreWarmingStrategy,
        site_config: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Generate a warm-up plan based on strategy.
        
        Returns list of actions to perform.
        """
        if not self.enabled:
            return []
        
        plan = []
        
        if strategy == PreWarmingStrategy.MINIMAL:
            # Just visit homepage
            plan.append({
                "type": "navigate",
                "url": site_config.get("base_url", ""),
                "wait_ms": random.randint(2000, 4000)
            })
            plan.extend(self._generate_actions(self.HOMEPAGE_ACTIONS, 2))
            
        elif strategy == PreWarmingStrategy.NORMAL:
            # Homepage + one product
            plan.append({
                "type": "navigate",
                "url": site_config.get("base_url", ""),
                "wait_ms": random.randint(2000, 4000)
            })
            plan.extend(self._generate_actions(self.HOMEPAGE_ACTIONS, 3))
            
            # Navigate to product
            plan.append({
                "type": "click",
                "target": "random_product",
                "wait_ms": random.randint(1500, 3000)
            })
            plan.extend(self._generate_actions(self.PRODUCT_ACTIONS, 3))
            
        elif strategy == PreWarmingStrategy.THOROUGH:
            # Multiple page visits
            plan.append({
                "type": "navigate",
                "url": site_config.get("base_url", ""),
                "wait_ms": random.randint(3000, 5000)
            })
            plan.extend(self._generate_actions(self.HOMEPAGE_ACTIONS, 4))
            
            # Browse 2-3 products
            for _ in range(random.randint(2, 3)):
                plan.append({
                    "type": "click",
                    "target": "random_product",
                    "wait_ms": random.randint(2000, 4000)
                })
                plan.extend(self._generate_actions(self.PRODUCT_ACTIONS, 3))
                plan.append({
                    "type": "back",
                    "wait_ms": random.randint(1000, 2000)
                })
            
        elif strategy == PreWarmingStrategy.REALISTIC:
            # Full shopping simulation
            plan.extend(self._generate_realistic_session(site_config))
        
        return plan
    
    def _generate_actions(self, action_templates: List[Dict], count: int) -> List[Dict]:
        """Generate random actions from templates."""
        actions = []
        selected = random.sample(action_templates, min(count, len(action_templates)))
        
        for template in selected:
            action = template.copy()
            
            # Randomize durations
            if "duration" in action and isinstance(action["duration"], tuple):
                action["duration_ms"] = random.randint(action["duration"][0], action["duration"][1])
                del action["duration"]
            
            # Randomize scroll amount
            if action.get("amount") == "random":
                action["amount"] = random.uniform(0.2, 0.8)
            
            actions.append(action)
        
        return actions
    
    def _generate_realistic_session(self, site_config: Dict[str, Any]) -> List[Dict]:
        """Generate a realistic shopping session."""
        plan = []
        
        # Start at homepage
        plan.append({
            "type": "navigate",
            "url": site_config.get("base_url", ""),
            "wait_ms": random.randint(3000, 6000)
        })
        
        # Scroll and look around
        plan.extend([
            {"type": "scroll", "amount": 0.3, "duration_ms": random.randint(800, 1500)},
            {"type": "wait", "duration_ms": random.randint(1000, 2000)},
            {"type": "scroll", "amount": 0.6, "duration_ms": random.randint(1000, 2000)},
            {"type": "wait", "duration_ms": random.randint(500, 1500)},
        ])
        
        # Maybe check a category
        if random.random() > 0.5:
            plan.append({
                "type": "click",
                "target": "category_link",
                "wait_ms": random.randint(2000, 4000)
            })
            plan.append({"type": "scroll", "amount": 0.5, "duration_ms": random.randint(1000, 2000)})
        
        # Browse 1-3 products
        num_products = random.randint(1, 3)
        for i in range(num_products):
            plan.append({
                "type": "click",
                "target": "product_link",
                "wait_ms": random.randint(2000, 4000)
            })
            
            # Product page actions
            plan.extend([
                {"type": "scroll", "amount": 0.4, "duration_ms": random.randint(800, 1500)},
                {"type": "hover", "target": "product_image", "duration_ms": random.randint(500, 1000)},
                {"type": "wait", "duration_ms": random.randint(2000, 4000)},
            ])
            
            # Maybe check sizes/colors
            if random.random() > 0.6:
                plan.append({
                    "type": "click",
                    "target": "size_selector",
                    "wait_ms": random.randint(500, 1000)
                })
            
            # Go back for next product (except last)
            if i < num_products - 1:
                plan.append({
                    "type": "back",
                    "wait_ms": random.randint(1500, 3000)
                })
        
        return plan


class BehaviorSimulator:
    """Simulate human-like behavior."""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.enabled = self.config.get("simulate_human", True)
    
    def generate_mouse_path(
        self,
        start: Tuple[int, int],
        end: Tuple[int, int],
        steps: int = 50
    ) -> List[Tuple[int, int]]:
        """Generate a human-like mouse movement path."""
        if not self.enabled:
            return [start, end]
        
        path = []
        
        # Use bezier curve with random control points
        cx = start[0] + (end[0] - start[0]) * random.uniform(0.3, 0.7) + random.randint(-50, 50)
        cy = start[1] + (end[1] - start[1]) * random.uniform(0.3, 0.7) + random.randint(-50, 50)
        
        for i in range(steps + 1):
            t = i / steps
            
            # Quadratic bezier
            x = (1-t)**2 * start[0] + 2*(1-t)*t * cx + t**2 * end[0]
            y = (1-t)**2 * start[1] + 2*(1-t)*t * cy + t**2 * end[1]
            
            # Add slight noise
            x += random.gauss(0, 1)
            y += random.gauss(0, 1)
            
            path.append((int(x), int(y)))
        
        return path
    
    def generate_typing_delays(self, text: str) -> List[int]:
        """Generate human-like typing delays in ms."""
        if not self.enabled:
            return [50] * len(text)
        
        delays = []
        
        for i, char in enumerate(text):
            # Base delay
            delay = random.randint(50, 150)
            
            # Slower for first character
            if i == 0:
                delay += random.randint(100, 300)
            
            # Slower after space or punctuation
            if i > 0 and text[i-1] in " .,!?":
                delay += random.randint(50, 150)
            
            # Occasional pause (thinking)
            if random.random() < 0.05:
                delay += random.randint(200, 500)
            
            # Occasional typo simulation (will need correction)
            # This just adds delay, actual typo simulation would be more complex
            if random.random() < 0.02:
                delay += random.randint(300, 600)
            
            delays.append(delay)
        
        return delays
    
    def generate_scroll_behavior(
        self,
        total_amount: float,
        viewport_height: int = 800
    ) -> List[Dict[str, Any]]:
        """Generate human-like scroll behavior."""
        if not self.enabled:
            return [{"amount": total_amount, "duration_ms": 500}]
        
        scrolls = []
        remaining = total_amount
        
        while remaining > 0.05:
            # Variable scroll amounts
            amount = min(remaining, random.uniform(0.15, 0.35))
            
            # Variable speed (slower = more natural)
            duration = random.randint(300, 800)
            
            scrolls.append({
                "amount": amount,
                "duration_ms": duration
            })
            
            # Occasional pause while reading
            if random.random() < 0.3:
                scrolls.append({
                    "type": "pause",
                    "duration_ms": random.randint(500, 2000)
                })
            
            remaining -= amount
        
        return scrolls
    
    def add_random_delay(self, base_ms: int, variance: float = 0.3) -> int:
        """Add random variance to a delay."""
        min_delay = int(base_ms * (1 - variance))
        max_delay = int(base_ms * (1 + variance))
        return random.randint(min_delay, max_delay)


class FingerprintRotator:
    """Rotate browser fingerprints."""
    
    USER_AGENTS = {
        "chrome_windows": [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
        ],
        "chrome_mac": [
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        ],
        "firefox_windows": [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        ],
        "safari_mac": [
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        ]
    }
    
    RESOLUTIONS = [
        (1920, 1080),
        (1366, 768),
        (1536, 864),
        (1440, 900),
        (2560, 1440),
    ]
    
    TIMEZONES = {
        "FR": ["Europe/Paris"],
        "US": ["America/New_York", "America/Los_Angeles", "America/Chicago"],
        "UK": ["Europe/London"],
        "DE": ["Europe/Berlin"],
    }
    
    LANGUAGES = {
        "FR": ["fr-FR", "fr"],
        "US": ["en-US", "en"],
        "UK": ["en-GB", "en"],
        "DE": ["de-DE", "de"],
    }
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.enabled = self.config.get("rotate_fingerprint", True)
    
    def generate_profile(self, country: str = "US") -> StealthProfile:
        """Generate a random fingerprint profile."""
        profile = StealthProfile()
        
        if not self.enabled:
            return profile
        
        # User agent
        ua_category = random.choice(list(self.USER_AGENTS.keys()))
        profile.user_agent = random.choice(self.USER_AGENTS[ua_category])
        
        # Set platform based on UA
        if "Windows" in profile.user_agent:
            profile.platform = "Win32"
            profile.vendor = "Google Inc."
        elif "Macintosh" in profile.user_agent:
            profile.platform = "MacIntel"
            profile.vendor = "Apple Computer, Inc."
        
        # Resolution
        profile.screen_resolution = random.choice(self.RESOLUTIONS)
        
        # Timezone
        timezones = self.TIMEZONES.get(country, self.TIMEZONES["US"])
        profile.timezone = random.choice(timezones)
        
        # Language
        languages = self.LANGUAGES.get(country, self.LANGUAGES["US"])
        profile.language = languages[0]
        
        # WebGL
        profile.webgl_vendor = "Google Inc. (NVIDIA)"
        profile.webgl_renderer = "ANGLE (NVIDIA, NVIDIA GeForce GTX 1060 Direct3D11 vs_5_0 ps_5_0, D3D11)"
        
        return profile
    
    def match_profile_to_card(self, card_country: str) -> StealthProfile:
        """Generate a profile matching the card's country."""
        return self.generate_profile(card_country)


# ============================================================================
# EXECUTION FUNCTIONS - Actually execute the generated plans
# ============================================================================

def execute_prewarm(page, plan: List[Dict[str, Any]], logger_instance=None) -> bool:
    """
    Execute a pre-warming plan with real Playwright actions.
    
    Args:
        page: Playwright Page object
        plan: List of actions from PreWarmer.get_warm_up_plan()
        logger_instance: Optional logger for status messages
        
    Returns:
        True if successful, False otherwise
    """
    if not plan:
        return True
    
    _log = logger_instance.write if logger_instance else lambda *args, **kwargs: None
    _log("INFO", f"Executing pre-warm plan ({len(plan)} actions)", "CYAN")
    
    try:
        viewport = page.viewport_size or {"width": 1920, "height": 1080}
        
        for i, action in enumerate(plan):
            action_type = action.get("type", action.get("action", ""))
            
            try:
                if action_type == "navigate":
                    url = action.get("url", "")
                    if url:
                        _log("INFO", f"  [{i+1}] Navigating to: {url[:60]}...", "CYAN")
                        page.goto(url, wait_until="domcontentloaded", timeout=30000)
                        wait_ms = action.get("wait_ms", 2000)
                        time.sleep(wait_ms / 1000)
                        
                elif action_type == "scroll":
                    amount = action.get("amount", 0.3)
                    duration_ms = action.get("duration_ms", 1000)
                    
                    # Calculate scroll distance
                    scroll_px = int(viewport["height"] * amount)
                    
                    # Smooth scroll using mouse wheel
                    steps = max(5, duration_ms // 100)
                    step_amount = scroll_px // steps
                    
                    for _ in range(steps):
                        page.mouse.wheel(0, step_amount)
                        time.sleep(0.05 + random.uniform(0, 0.05))
                    
                    _log("INFO", f"  [{i+1}] Scrolled {amount*100:.0f}%", "CYAN")
                    
                elif action_type == "click":
                    target = action.get("target", "")
                    wait_ms = action.get("wait_ms", 1500)
                    
                    # Find clickable elements based on target type
                    element = _find_target_element(page, target)
                    if element:
                        # Get element position and move mouse naturally
                        box = element.bounding_box()
                        if box:
                            # Random point within element
                            x = box["x"] + random.uniform(box["width"] * 0.2, box["width"] * 0.8)
                            y = box["y"] + random.uniform(box["height"] * 0.2, box["height"] * 0.8)
                            
                            # Move mouse with bezier path
                            _move_mouse_natural(page, x, y)
                            element.click()
                            _log("INFO", f"  [{i+1}] Clicked {target}", "CYAN")
                            
                            # Wait for navigation if needed
                            try:
                                page.wait_for_load_state("domcontentloaded", timeout=wait_ms)
                            except Exception:
                                pass
                            time.sleep(wait_ms / 1000)
                    
                elif action_type == "hover":
                    target = action.get("target", "")
                    duration_ms = action.get("duration_ms", 500)
                    
                    element = _find_target_element(page, target)
                    if element:
                        box = element.bounding_box()
                        if box:
                            x = box["x"] + box["width"] / 2
                            y = box["y"] + box["height"] / 2
                            _move_mouse_natural(page, x, y)
                            time.sleep(duration_ms / 1000)
                            _log("INFO", f"  [{i+1}] Hovered {target}", "CYAN")
                    
                elif action_type == "wait":
                    duration_ms = action.get("duration_ms", 1000)
                    time.sleep(duration_ms / 1000)
                    
                elif action_type == "back":
                    wait_ms = action.get("wait_ms", 1500)
                    page.go_back(wait_until="domcontentloaded", timeout=10000)
                    time.sleep(wait_ms / 1000)
                    _log("INFO", f"  [{i+1}] Went back", "CYAN")
                    
            except Exception as e:
                _log("WARN", f"  [{i+1}] Action '{action_type}' failed: {e}", "YELLOW")
                continue
        
        _log("OK", f"Pre-warm completed ({len(plan)} actions)", "GREEN")
        return True
        
    except Exception as e:
        _log("ERR", f"Pre-warm execution failed: {e}", "RED")
        return False


def _find_target_element(page, target: str):
    """Find an element by target type for pre-warming actions."""
    try:
        if target in ("random_product", "product_link"):
            # Find product links
            selectors = [
                "a[href*='/product']",
                "a[href*='/p/']",
                "a[href*='/item']",
                ".product-card a",
                ".product-item a",
                "[data-testid='product-link']",
                ".product a",
                "a.product",
            ]
            for sel in selectors:
                elements = page.query_selector_all(sel)
                if elements:
                    return random.choice(elements)
                    
        elif target == "category_link":
            selectors = [
                "nav a[href*='/category']",
                "nav a[href*='/collection']",
                ".menu a",
                ".navigation a",
                "header nav a",
            ]
            for sel in selectors:
                elements = page.query_selector_all(sel)
                visible = [e for e in elements if e.is_visible()]
                if visible:
                    return random.choice(visible)
                    
        elif target in ("menu", "navigation"):
            selectors = ["nav", ".menu", ".navigation", "header"]
            for sel in selectors:
                element = page.query_selector(sel)
                if element and element.is_visible():
                    return element
                    
        elif target in ("product_image", "image"):
            selectors = [
                "img.product-image",
                ".product-image img",
                "[data-testid='product-image']",
                ".gallery img",
                "img[src*='product']",
            ]
            for sel in selectors:
                element = page.query_selector(sel)
                if element and element.is_visible():
                    return element
                    
        elif target == "size_selector":
            selectors = [
                "select[name*='size']",
                "[data-testid='size-select']",
                ".size-selector",
                "button:has-text('Size')",
                "[aria-label*='size']",
            ]
            for sel in selectors:
                element = page.query_selector(sel)
                if element and element.is_visible():
                    return element
                    
    except Exception:
        pass
    return None


def _move_mouse_natural(page, target_x: float, target_y: float, steps: int = 30):
    """Move mouse to target position with human-like bezier curve."""
    try:
        # Get current position (start from center if unknown)
        viewport = page.viewport_size or {"width": 1920, "height": 1080}
        start_x = viewport["width"] / 2
        start_y = viewport["height"] / 2
        
        # Generate bezier curve control point
        cx = start_x + (target_x - start_x) * random.uniform(0.3, 0.7) + random.randint(-30, 30)
        cy = start_y + (target_y - start_y) * random.uniform(0.3, 0.7) + random.randint(-30, 30)
        
        # Move along bezier curve
        for i in range(steps + 1):
            t = i / steps
            
            # Quadratic bezier
            x = (1-t)**2 * start_x + 2*(1-t)*t * cx + t**2 * target_x
            y = (1-t)**2 * start_y + 2*(1-t)*t * cy + t**2 * target_y
            
            # Add slight noise and clamp to viewport
            x += random.gauss(0, 0.5)
            y += random.gauss(0, 0.5)
            x = max(0, min(x, viewport["width"] - 1))
            y = max(0, min(y, viewport["height"] - 1))

            page.mouse.move(x, y)
            time.sleep(random.uniform(0.005, 0.015))
            
    except Exception:
        # Fallback to direct move
        page.mouse.move(target_x, target_y)


def execute_behavior(
    page,
    text: str = "",
    target_element=None,
    behavior_type: str = "type",
    behavior_sim: Optional['BehaviorSimulator'] = None,
    logger_instance=None
) -> bool:
    """
    Execute human-like behavior for page interactions.
    
    Args:
        page: Playwright Page object
        text: Text to type (for 'type' behavior)
        target_element: Element to interact with
        behavior_type: 'type', 'click', 'scroll'
        behavior_sim: BehaviorSimulator instance (uses default if None)
        logger_instance: Optional logger
        
    Returns:
        True if successful
    """
    _log = logger_instance.write if logger_instance else lambda *args, **kwargs: None
    sim = behavior_sim or behavior_simulator
    
    try:
        if behavior_type == "type" and text:
            # Generate typing delays
            delays = sim.generate_typing_delays(text)
            
            for i, char in enumerate(text):
                if target_element:
                    target_element.type(char, delay=0)
                else:
                    page.keyboard.type(char, delay=0)
                    
                # Wait with human-like delay
                time.sleep(delays[i] / 1000)
            
            return True
            
        elif behavior_type == "click" and target_element:
            box = target_element.bounding_box()
            if box:
                # Get current mouse position estimate
                viewport = page.viewport_size or {"width": 1920, "height": 1080}
                start = (viewport["width"] / 2, viewport["height"] / 2)
                end = (
                    box["x"] + box["width"] / 2 + random.uniform(-5, 5),
                    box["y"] + box["height"] / 2 + random.uniform(-5, 5)
                )
                
                # Generate and execute mouse path
                path = sim.generate_mouse_path(
                    (int(start[0]), int(start[1])),
                    (int(end[0]), int(end[1]))
                )
                
                for x, y in path:
                    x = max(0, min(x, viewport["width"] - 1))
                    y = max(0, min(y, viewport["height"] - 1))
                    page.mouse.move(x, y)
                    time.sleep(random.uniform(0.005, 0.015))

                # Click with small delay
                time.sleep(random.uniform(0.05, 0.15))
                target_element.click()
                
            return True
            
        elif behavior_type == "scroll":
            viewport = page.viewport_size or {"width": 1920, "height": 1080}
            scroll_behaviors = sim.generate_scroll_behavior(0.5, viewport["height"])
            
            for scroll in scroll_behaviors:
                if scroll.get("type") == "pause":
                    time.sleep(scroll["duration_ms"] / 1000)
                else:
                    amount = scroll.get("amount", 0.2)
                    scroll_px = int(viewport["height"] * amount)
                    page.mouse.wheel(0, scroll_px)
                    time.sleep(scroll.get("duration_ms", 500) / 1000)
            
            return True
            
    except Exception as e:
        _log("WARN", f"Behavior execution failed: {e}", "YELLOW")
        
    return False


def apply_fingerprint(
    context_or_page,
    fingerprint: Union[StealthProfile, Dict[str, Any]],
    camoufox_config: Optional[Dict[str, Any]] = None,
    logger_instance=None
) -> Dict[str, Any]:
    """
    Apply fingerprint settings to browser context.
    
    Note: Some settings (user-agent, viewport) must be set at context creation.
    This function returns the config dict to be used with Camoufox.
    
    Args:
        context_or_page: Playwright BrowserContext or Page (for viewport changes)
        fingerprint: StealthProfile or fingerprint dict
        camoufox_config: Existing Camoufox config to update
        logger_instance: Optional logger
        
    Returns:
        Updated Camoufox config dict
    """
    _log = logger_instance.write if logger_instance else lambda *args, **kwargs: None
    config = camoufox_config or {}
    
    # Convert StealthProfile to dict if needed
    if isinstance(fingerprint, StealthProfile):
        fp_data = fingerprint.to_dict()
        fp_data["user_agent"] = fingerprint.user_agent
        fp_data["platform"] = fingerprint.platform
        fp_data["vendor"] = fingerprint.vendor
        fp_data["webgl_vendor"] = fingerprint.webgl_vendor
        fp_data["webgl_renderer"] = fingerprint.webgl_renderer
        fp_data["color_depth"] = fingerprint.color_depth
        fp_data["screen_resolution"] = fingerprint.screen_resolution
    else:
        fp_data = fingerprint
    
    try:
        # Update Camoufox config
        if fp_data.get("user_agent"):
            config["navigator.userAgent"] = fp_data["user_agent"]
            
        if fp_data.get("platform"):
            config["navigator.platform"] = fp_data["platform"]
            
        if fp_data.get("timezone"):
            config["timezone"] = fp_data["timezone"]
            
        # Screen resolution
        if fp_data.get("screen_resolution"):
            res = fp_data["screen_resolution"]
            if isinstance(res, tuple):
                config["screen.width"] = res[0]
                config["screen.height"] = res[1]
            elif isinstance(res, str) and "x" in res:
                parts = res.split("x")
                config["screen.width"] = int(parts[0])
                config["screen.height"] = int(parts[1])
                
        if fp_data.get("color_depth"):
            config["screen.colorDepth"] = fp_data["color_depth"]
            config["screen.pixelDepth"] = fp_data["color_depth"]
            
        # WebGL
        if fp_data.get("webgl_vendor"):
            config["webGl:vendor"] = fp_data["webgl_vendor"]
        if fp_data.get("webgl_renderer"):
            config["webGl:renderer"] = fp_data["webgl_renderer"]
            
        # Geolocation
        if fp_data.get("geolocation"):
            geo = fp_data["geolocation"]
            config["geolocation"] = {
                "latitude": geo.get("lat", geo.get("latitude", 48.8566)),
                "longitude": geo.get("lng", geo.get("longitude", 2.3522))
            }
            
        # Apply viewport if we have a page
        if hasattr(context_or_page, 'set_viewport_size') and fp_data.get("screen_resolution"):
            res = fp_data["screen_resolution"]
            if isinstance(res, tuple):
                context_or_page.set_viewport_size({"width": res[0], "height": res[1]})
            elif isinstance(res, str) and "x" in res:
                parts = res.split("x")
                context_or_page.set_viewport_size({
                    "width": int(parts[0]),
                    "height": int(parts[1])
                })
                
        _log("OK", f"Fingerprint applied: {fp_data.get('platform', 'unknown')}", "GREEN")
        
    except Exception as e:
        _log("WARN", f"Failed to apply some fingerprint settings: {e}", "YELLOW")
        
    return config


def get_stealth_config(settings: Dict[str, Any]) -> Dict[str, Any]:
    """
    Get stealth configuration from settings.json.
    
    Args:
        settings: Full settings dict from data/settings.json
        
    Returns:
        Stealth mode configuration
    """
    return settings.get("stealth_mode", {
        "enabled": False,
        "pre_warming": {
            "enabled": True,
            "strategy": "normal"
        },
        "behavior_simulation": {
            "enabled": True,
            "typing_delays": True,
            "mouse_paths": True,
            "scroll_behavior": True
        },
        "fingerprint_rotation": {
            "enabled": True,
            "match_card_country": True
        }
    })


# Main instances
pre_warmer = PreWarmer()
behavior_simulator = BehaviorSimulator()
fingerprint_rotator = FingerprintRotator()


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info(f"addon-card-checker-stealth v{__version__} registered (with execution support)")
    # Cet addon n'a pas de hooks à enregistrer
    pass


__all__ = [
    # Classes
    'PreWarmer',
    'BehaviorSimulator',
    'FingerprintRotator',
    'StealthProfile',
    'PreWarmingStrategy',
    # Instances
    'pre_warmer',
    'behavior_simulator',
    'fingerprint_rotator',
    # Execution functions (NEW in v2.0)
    'execute_prewarm',
    'execute_behavior',
    'apply_fingerprint',
    'get_stealth_config',
    # Registration
    'register'
]
