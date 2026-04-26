#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Site Health - Health check utilities for checkout sites.

This module provides site availability and health checking before checkout attempts.
Features:
- Quick ping to verify site is up
- Checkout flow accessibility check
- Maintenance mode detection
- Stock verification (optional)
- Site change detection
- Uptime tracking

Usage:
    from site_health import SiteHealthChecker
    
    checker = SiteHealthChecker()
    result = checker.check_site("https://example.com")
    
    if result.is_healthy:
        # proceed with checkout
    else:
        print(f"Site down: {result.reason}")
"""

import json
import time
import logging
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import urlparse
import re

logger = logging.getLogger("site_health")


@dataclass
class HealthCheckResult:
    """Result of a site health check."""
    url: str
    is_healthy: bool
    reason: str = ""
    response_time_ms: float = 0
    status_code: int = 0
    is_maintenance: bool = False
    is_checkout_available: bool = True
    stock_status: Optional[str] = None  # "in_stock", "out_of_stock", "unknown"
    psp_detected: Optional[str] = None  # Stripe, Adyen, PayPal, etc.
    antifraud_detected: List[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class SiteStats:
    """Uptime statistics for a site."""
    domain: str
    total_checks: int = 0
    successful_checks: int = 0
    failed_checks: int = 0
    avg_response_time_ms: float = 0
    last_check: Optional[str] = None
    last_status: bool = True
    maintenance_history: List[str] = field(default_factory=list)


class SiteHealthChecker:
    """
    Check site health and availability before checkout.
    
    Features:
    - Quick HTTP ping
    - Checkout accessibility verification
    - Maintenance mode detection
    - PSP and anti-fraud detection
    - Uptime tracking with persistence
    """
    
    # Patterns for maintenance mode detection
    MAINTENANCE_PATTERNS = [
        r"maintenance", r"temporarily unavailable", r"we'll be back",
        r"site is down", r"under construction", r"coming soon",
        r"en maintenance", r"momentanément indisponible", r"bientôt de retour",
        r"service unavailable", r"503", r"scheduled maintenance"
    ]
    
    # Patterns for checkout availability
    CHECKOUT_PATTERNS = [
        r"add.?to.?cart", r"buy.?now", r"checkout", r"purchase",
        r"ajouter.?au.?panier", r"acheter", r"commander",
        r"in den warenkorb", r"kaufen", r"añadir.?al.?carrito"
    ]
    
    # PSP detection patterns
    PSP_PATTERNS = {
        "stripe": [r"stripe\.com", r"stripe\.js", r"stripecdn", r"stripe.?elements"],
        "adyen": [r"adyen\.com", r"adyencheckout", r"adyen.?dropin"],
        "paypal": [r"paypal\.com", r"paypalobjects", r"braintree"],
        "klarna": [r"klarna\.com", r"klarna.?payments"],
        "afterpay": [r"afterpay\.com", r"clearpay"],
        "shopify": [r"shopify\.com", r"shopifycheckout"],
        "woocommerce": [r"woocommerce", r"wc-checkout"],
        "magento": [r"magento", r"mage.?checkout"],
        "bigcommerce": [r"bigcommerce"],
        "mollie": [r"mollie\.com"],
        "worldpay": [r"worldpay"],
        "checkout_com": [r"checkout\.com", r"cko.?frames"],
        "square": [r"squareup\.com", r"squarespace"],
    }
    
    # Anti-fraud detection patterns
    ANTIFRAUD_PATTERNS = {
        "riskified": [r"riskified\.com", r"beacon\.riskified"],
        "signifyd": [r"signifyd\.com"],
        "sift": [r"sift\.com", r"siftscience"],
        "kount": [r"kount\.net"],
        "forter": [r"forter\.com"],
        "seon": [r"seon\.io"],
        "clearsale": [r"clearsale\.com"],
        "accertify": [r"accertify\.com"],
        "cybersource": [r"cybersource\.com"],
        "arkose": [r"arkoselabs\.com", r"funcaptcha"],
        "datadome": [r"datadome\.co"],
        "perimeterx": [r"perimeterx\.net", r"px\.js"],
        "shape": [r"shape\.com"],
        "kasada": [r"kasada\.io"],
    }
    
    def __init__(self, data_dir: Path = None, timeout_ms: int = 10000):
        """
        Initialize site health checker.
        
        Args:
            data_dir: Directory for persistent stats storage
            timeout_ms: Default timeout for health checks
        """
        self.timeout_ms = timeout_ms
        self.data_dir = data_dir or Path("data")
        self.stats_file = self.data_dir / "site_health_stats.json"
        self._stats: Dict[str, SiteStats] = {}
        self._load_stats()
    
    def _load_stats(self):
        """Load persisted site statistics."""
        try:
            if self.stats_file.exists():
                with open(self.stats_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for domain, stats_data in data.items():
                    self._stats[domain] = SiteStats(**stats_data)
        except Exception as e:
            logger.warning(f"Could not load site stats: {e}")
    
    def _save_stats(self):
        """Persist site statistics."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            data = {}
            for domain, stats in self._stats.items():
                data[domain] = {
                    "domain": stats.domain,
                    "total_checks": stats.total_checks,
                    "successful_checks": stats.successful_checks,
                    "failed_checks": stats.failed_checks,
                    "avg_response_time_ms": stats.avg_response_time_ms,
                    "last_check": stats.last_check,
                    "last_status": stats.last_status,
                    "maintenance_history": stats.maintenance_history[-10:]  # Keep last 10
                }
            with open(self.stats_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not save site stats: {e}")
    
    def check_site(
        self,
        url: str,
        check_checkout: bool = True,
        detect_psp: bool = True,
        detect_antifraud: bool = True
    ) -> HealthCheckResult:
        """
        Perform a comprehensive health check on a site.
        
        Args:
            url: Site URL to check
            check_checkout: Whether to verify checkout availability
            detect_psp: Whether to detect payment processor
            detect_antifraud: Whether to detect anti-fraud systems
            
        Returns:
            HealthCheckResult with all findings
        """
        start_time = time.time()
        domain = urlparse(url).netloc.replace("www.", "")
        
        result = HealthCheckResult(url=url, is_healthy=False)
        
        try:
            # Quick HTTP request
            from urllib.request import Request, urlopen
            from urllib.error import URLError, HTTPError
            
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9"
            }
            req = Request(url, headers=headers)
            
            try:
                with urlopen(req, timeout=self.timeout_ms / 1000) as resp:
                    result.status_code = resp.status
                    content = resp.read().decode('utf-8', errors='ignore')
                    result.response_time_ms = (time.time() - start_time) * 1000
            except HTTPError as e:
                result.status_code = e.code
                content = ""
                if e.code == 503:
                    result.is_maintenance = True
                    result.reason = "Site returns 503 Service Unavailable"
            except URLError as e:
                result.reason = f"Connection failed: {e.reason}"
                self._update_stats(domain, False, 0)
                return result
            
            # Check for maintenance mode
            if self._detect_maintenance(content):
                result.is_maintenance = True
                result.is_checkout_available = False
                result.reason = "Site is in maintenance mode"
            
            # Check checkout availability
            if check_checkout and not result.is_maintenance:
                result.is_checkout_available = self._detect_checkout(content)
                if not result.is_checkout_available:
                    result.reason = "Checkout not detected on page"
            
            # Detect PSP
            if detect_psp:
                result.psp_detected = self._detect_psp(content)
            
            # Detect anti-fraud
            if detect_antifraud:
                result.antifraud_detected = self._detect_antifraud(content)
            
            # Determine overall health
            if result.status_code == 200 and not result.is_maintenance:
                result.is_healthy = True
                result.reason = "Site is healthy"
            
            self._update_stats(domain, result.is_healthy, result.response_time_ms)
            
        except Exception as e:
            result.reason = f"Health check failed: {str(e)}"
            self._update_stats(domain, False, 0)
        
        return result
    
    def quick_ping(self, url: str, timeout_ms: int = 5000) -> bool:
        """
        Quick ping to check if site is reachable.
        
        Args:
            url: URL to ping
            timeout_ms: Timeout in milliseconds
            
        Returns:
            True if site responds with 2xx status
        """
        try:
            from urllib.request import Request, urlopen
            
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=timeout_ms / 1000) as resp:
                return 200 <= resp.status < 300
        except Exception:
            return False
    
    def check_stock(self, url: str, page_content: str = None) -> Optional[str]:
        """
        Check stock availability from page content.
        
        Args:
            url: Product URL
            page_content: Optional pre-fetched page content
            
        Returns:
            "in_stock", "out_of_stock", or "unknown"
        """
        if not page_content:
            try:
                from urllib.request import Request, urlopen
                req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(req, timeout=self.timeout_ms / 1000) as resp:
                    page_content = resp.read().decode('utf-8', errors='ignore')
            except Exception:
                return "unknown"
        
        content_lower = page_content.lower()
        
        # Out of stock patterns
        out_of_stock = [
            r"out.?of.?stock", r"sold.?out", r"épuisé", r"rupture",
            r"no.?longer.?available", r"nicht.?verfügbar", r"agotado",
            r"currently.?unavailable", r"coming.?soon"
        ]
        
        for pattern in out_of_stock:
            if re.search(pattern, content_lower):
                return "out_of_stock"
        
        # In stock patterns
        in_stock = [
            r"add.?to.?cart", r"buy.?now", r"in.?stock", r"available",
            r"ajouter.?au.?panier", r"en.?stock", r"disponible"
        ]
        
        for pattern in in_stock:
            if re.search(pattern, content_lower):
                return "in_stock"
        
        return "unknown"
    
    def _detect_maintenance(self, content: str) -> bool:
        """Detect if site is in maintenance mode."""
        content_lower = content.lower()
        return any(re.search(p, content_lower) for p in self.MAINTENANCE_PATTERNS)
    
    def _detect_checkout(self, content: str) -> bool:
        """Detect if checkout functionality is available."""
        content_lower = content.lower()
        return any(re.search(p, content_lower) for p in self.CHECKOUT_PATTERNS)
    
    def _detect_psp(self, content: str) -> Optional[str]:
        """Detect payment service provider from page content."""
        content_lower = content.lower()
        for psp, patterns in self.PSP_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, content_lower):
                    return psp
        return None
    
    def _detect_antifraud(self, content: str) -> List[str]:
        """Detect anti-fraud systems from page content."""
        content_lower = content.lower()
        detected = []
        for system, patterns in self.ANTIFRAUD_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, content_lower):
                    detected.append(system)
                    break
        return detected
    
    def _update_stats(self, domain: str, success: bool, response_time_ms: float):
        """Update site statistics."""
        if domain not in self._stats:
            self._stats[domain] = SiteStats(domain=domain)
        
        stats = self._stats[domain]
        stats.total_checks += 1
        if success:
            stats.successful_checks += 1
        else:
            stats.failed_checks += 1
        
        # Update running average
        if stats.avg_response_time_ms == 0:
            stats.avg_response_time_ms = response_time_ms
        else:
            stats.avg_response_time_ms = (
                stats.avg_response_time_ms * 0.9 + response_time_ms * 0.1
            )
        
        stats.last_check = datetime.now().isoformat()
        stats.last_status = success
        
        self._save_stats()
    
    def get_site_stats(self, domain: str) -> Optional[SiteStats]:
        """Get statistics for a specific site."""
        return self._stats.get(domain)
    
    def get_all_stats(self) -> Dict[str, SiteStats]:
        """Get statistics for all monitored sites."""
        return self._stats.copy()
    
    def get_uptime(self, domain: str) -> float:
        """
        Calculate uptime percentage for a site.
        
        Returns:
            Uptime percentage (0-100), or -1 if no data
        """
        stats = self._stats.get(domain)
        if not stats or stats.total_checks == 0:
            return -1
        return (stats.successful_checks / stats.total_checks) * 100
    
    def should_skip_site(
        self,
        url: str,
        min_uptime: float = 80.0,
        max_response_time_ms: float = 5000
    ) -> bool:
        """
        Determine if a site should be skipped based on historical data.
        
        Args:
            url: Site URL
            min_uptime: Minimum required uptime percentage
            max_response_time_ms: Maximum acceptable response time
            
        Returns:
            True if site should be skipped
        """
        domain = urlparse(url).netloc.replace("www.", "")
        stats = self._stats.get(domain)
        
        if not stats or stats.total_checks < 5:
            return False  # Not enough data
        
        uptime = self.get_uptime(domain)
        if uptime < min_uptime:
            logger.info(f"Skipping {domain}: uptime {uptime:.1f}% < {min_uptime}%")
            return True
        
        if stats.avg_response_time_ms > max_response_time_ms:
            logger.info(f"Skipping {domain}: avg response {stats.avg_response_time_ms:.0f}ms > {max_response_time_ms}ms")
            return True
        
        return False
    
    def detect_ui_changes(self, url: str, previous_hash: str = None) -> tuple:
        """
        Detect if site UI has changed (potential selector breakage).
        
        Args:
            url: Site URL
            previous_hash: Previous content hash for comparison
            
        Returns:
            Tuple of (current_hash, has_changed)
        """
        try:
            from urllib.request import Request, urlopen
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=self.timeout_ms / 1000) as resp:
                content = resp.read()
            
            # Hash relevant parts of the page (forms, buttons)
            content_str = content.decode('utf-8', errors='ignore')
            
            # Extract checkout-relevant elements
            forms = re.findall(r'<form[^>]*>.*?</form>', content_str, re.DOTALL | re.IGNORECASE)
            buttons = re.findall(r'<button[^>]*>.*?</button>', content_str, re.DOTALL | re.IGNORECASE)
            inputs = re.findall(r'<input[^>]*>', content_str, re.IGNORECASE)
            
            relevant_content = "".join(forms + buttons + inputs)
            current_hash = hashlib.sha256(relevant_content.encode()).hexdigest()[:16]
            
            has_changed = previous_hash is not None and previous_hash != current_hash
            
            return current_hash, has_changed
            
        except Exception as e:
            logger.warning(f"Could not detect UI changes for {url}: {e}")
            return None, False


# Singleton instance
_checker_instance = None

def get_checker(data_dir: Path = None) -> SiteHealthChecker:
    """Get or create singleton SiteHealthChecker instance."""
    global _checker_instance
    if _checker_instance is None:
        _checker_instance = SiteHealthChecker(data_dir)
    return _checker_instance


def trigger_browser_use_heal(url: str, site_config: Dict, previous_hash: str = None) -> Dict:
    """
    Déclenche un heal proactif via Browser Use si le site a changé.

    Appelé par site_health quand detect_ui_changes() retourne has_changed=True.
    Fonctionne en arrière-plan (non bloquant) si Browser Use est disponible.

    Args:
        url: URL du site à analyser
        site_config: Configuration site à vérifier/réparer
        previous_hash: Hash précédent pour comparaison (None = premier check)

    Returns:
        {"triggered": bool, "hash": str, "changed": bool, "error": str|None}
    """
    checker = get_checker()
    current_hash, has_changed = checker.detect_ui_changes(url, previous_hash)

    result = {
        "triggered": False,
        "hash": current_hash,
        "changed": has_changed,
        "error": None,
    }

    if not has_changed:
        return result

    # UI a changé — tenter un heal proactif via Browser Use
    try:
        from addons_loader import addons_loader
        bu = addons_loader.get_addon("browser-use")
        if not bu or not bu.get("module"):
            result["error"] = "Browser Use non disponible"
            return result
        module = bu["module"]
        if not hasattr(module, "_is_available") or not module._is_available():
            result["error"] = "Browser Use non configuré"
            return result

        # Lancer le heal en arrière-plan pour ne pas bloquer
        import threading
        selectors_to_check = []
        for phase in site_config.get("phases", []):
            for step in phase.get("steps", []):
                sel = step.get("selector") or step.get("css_selector")
                if sel:
                    selectors_to_check.append({
                        "selector": sel,
                        "step_name": step.get("name", ""),
                        "description": step.get("description", ""),
                    })

        if not selectors_to_check:
            return result

        site_name = site_config.get("site", "unknown")
        heal_timeout = 60  # secondes max pour le heal de tous les sélecteurs

        def _heal_in_background():
            # Utilise l'API publique heal_selector_for_url (sans page Playwright)
            # pour ne pas coupler site_health avec l'API interne de l'addon
            heal_fn = getattr(module, "browser_use_heal_selector", None)
            if heal_fn is None:
                logger.debug("[site-health] browser_use_heal_selector non disponible")
                return
            for item in selectors_to_check[:5]:  # Max 5 sélecteurs par run
                try:
                    heal_fn(
                        page_url=url,
                        failed_selector=item["selector"],
                        step_description=item["description"] or item["step_name"],
                        site_name=site_name,
                    )
                except Exception as exc:
                    logger.debug(f"[site-health] heal error pour {item['selector']}: {exc}")

        thread = threading.Thread(target=_heal_in_background, daemon=False, name="bu-proactive-heal")
        thread.start()
        # Pas de join — non bloquant, mais le thread n'est pas daemon pour finir proprement
        # Le timeout est géré côté browser-use (_heal_selector_sync timeout=25s)
        result["triggered"] = True
        result["heal_timeout"] = heal_timeout
        logger.info(f"[site-health] Heal proactif lancé pour {url} ({len(selectors_to_check)} sélecteurs)")

    except Exception as e:
        result["error"] = str(e)

    return result


# Convenience functions
def check_site(url: str) -> HealthCheckResult:
    """Quick health check for a site."""
    return get_checker().check_site(url)

def quick_ping(url: str, timeout_ms: int = 5000) -> bool:
    """Quick ping to check site availability."""
    return get_checker().quick_ping(url, timeout_ms)

def should_skip_site(url: str) -> bool:
    """Check if site should be skipped based on history."""
    return get_checker().should_skip_site(url)
