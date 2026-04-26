"""
Advanced Features Module - BIN Checker, 3DS, Smart Testing, Auto-categorization, Bulk ops.

Phase 9: Advanced Features
- BIN Checker (lookup, country/bank/type detection)
- 3D Secure handling
- Smart Testing (prioritization, patterns)
- Auto-categorization
- Bulk operations
"""

import json
import logging
import re
import time
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict, field
from collections import defaultdict
from threading import Lock
import hashlib

from .bin_cache import BINCache

logger = logging.getLogger("addon-card-checker.advanced")


# ==================== BIN Checker ====================

@dataclass
class BINInfo:
    """Information about a BIN (Bank Identification Number)."""
    bin: str
    card_type: str = "unknown"  # visa, mastercard, amex, etc.
    card_category: str = "unknown"  # credit, debit, prepaid
    country: str = ""
    country_code: str = ""
    bank_name: str = ""
    bank_url: str = ""
    bank_phone: str = ""
    is_prepaid: bool = False
    is_commercial: bool = False
    is_regulated: bool = False
    source: str = "local"  # local, api, cache
    confidence: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BINChecker:
    """
    BIN lookup and validation.
    
    Supports:
    - Local BIN database
    - External API lookup (optional)
    - Caching
    """
    
    # Local BIN ranges database (common prefixes)
    LOCAL_BIN_DB = {
        # Visa
        "4": {"type": "visa", "category": "credit"},
        # Mastercard
        "51": {"type": "mastercard", "category": "credit"},
        "52": {"type": "mastercard", "category": "credit"},
        "53": {"type": "mastercard", "category": "credit"},
        "54": {"type": "mastercard", "category": "credit"},
        "55": {"type": "mastercard", "category": "credit"},
        "2221": {"type": "mastercard", "category": "credit"},
        "2720": {"type": "mastercard", "category": "credit"},
        # Amex
        "34": {"type": "amex", "category": "credit"},
        "37": {"type": "amex", "category": "credit"},
        # Discover
        "6011": {"type": "discover", "category": "credit"},
        "65": {"type": "discover", "category": "credit"},
        # Diners
        "36": {"type": "diners", "category": "credit"},
        "38": {"type": "diners", "category": "credit"},
        # JCB
        "35": {"type": "jcb", "category": "credit"},
        # Maestro
        "5018": {"type": "maestro", "category": "debit"},
        "5020": {"type": "maestro", "category": "debit"},
        "5038": {"type": "maestro", "category": "debit"},
        "6304": {"type": "maestro", "category": "debit"},
        # UnionPay
        "62": {"type": "unionpay", "category": "credit"},
    }
    
    # Country detection from BIN ranges (simplified)
    COUNTRY_BINS = {
        "411111": {"country": "United States", "code": "US"},
        "424242": {"country": "United States", "code": "US"},
        "454545": {"country": "United Kingdom", "code": "GB"},
        "497010": {"country": "France", "code": "FR"},
        "516730": {"country": "Germany", "code": "DE"},
        "520082": {"country": "Spain", "code": "ES"},
        "545454": {"country": "Italy", "code": "IT"},
        "401200": {"country": "Canada", "code": "CA"},
        "450360": {"country": "Australia", "code": "AU"},
    }
    
    # Bank detection (common BINs)
    BANK_BINS = {
        "411111": {"bank": "Chase", "phone": "+1-800-935-9935"},
        "424242": {"bank": "Bank of America", "phone": "+1-800-732-9194"},
        "497010": {"bank": "BNP Paribas", "phone": "+33-1-40-14-50-00"},
        "516730": {"bank": "Deutsche Bank", "phone": "+49-69-910-00"},
        "545454": {"bank": "Intesa Sanpaolo", "phone": "+39-02-87943"},
    }
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}

        # NEW: Use BINCache with TTL support
        cache_ttl = self.config.get("bin_cache_ttl", 86400)  # 24h default
        self.cache = BINCache(data_dir, default_ttl=cache_ttl)

        # Legacy: Keep old cache file reference for backward compat
        self.cache_file = self.data_dir / "bin_cache.json"
        self._lock = Lock()

        logger.info(f"BINChecker initialized with cache (TTL={cache_ttl}s)")
    
    def lookup(self, card_number: str, use_api: bool = False) -> BINInfo:
        """
        Look up BIN information with caching.

        Args:
            card_number: Full card number or BIN (6-8 digits)
            use_api: Whether to use external API lookup

        Returns:
            BINInfo object
        """
        # Extract BIN (first 6 digits)
        clean = re.sub(r'\D', '', card_number)
        bin6 = clean[:6] if len(clean) >= 6 else clean
        bin8 = clean[:8] if len(clean) >= 8 else bin6

        # NEW: Check cache with TTL support
        cached = self.cache.get(bin6)
        if cached:
            logger.debug(f"BIN {bin6} cache HIT")
            # Convert cached dict to BINInfo
            return BINInfo(
                bin=cached['bin'],
                card_type=cached['brand'],
                card_category=cached['type'],
                bank_name=cached['bank'],
                country=cached['country'],
                country_code=cached['country_code'],
                source="cache",
                confidence=0.95
            )

        logger.debug(f"BIN {bin6} cache MISS")

        # Local lookup
        info = self._local_lookup(bin6, bin8)

        # API lookup if enabled and local lookup incomplete
        if use_api and self.config.get("bin_api_enabled", False) and info.confidence < 0.8:
            api_info = self._api_lookup(bin6)
            if api_info and api_info.confidence > info.confidence:
                info = api_info

        # NEW: Cache result with TTL
        self.cache.set(bin6, {
            'brand': info.card_type,
            'type': info.card_category,
            'bank': info.bank_name,
            'country': info.country,
            'country_code': info.country_code
        })

        return info
    
    def _local_lookup(self, bin6: str, bin8: str) -> BINInfo:
        """Perform local BIN lookup."""
        info = BINInfo(bin=bin6, source="local")
        confidence = 0.0
        
        # Detect card type from prefix
        for prefix, data in sorted(self.LOCAL_BIN_DB.items(), key=lambda x: -len(x[0])):
            if bin6.startswith(prefix):
                info.card_type = data.get("type", "unknown")
                info.card_category = data.get("category", "unknown")
                confidence += 0.3
                break
        
        # Detect country
        if bin6 in self.COUNTRY_BINS:
            country_data = self.COUNTRY_BINS[bin6]
            info.country = country_data.get("country", "")
            info.country_code = country_data.get("code", "")
            confidence += 0.3
        
        # Detect bank
        if bin6 in self.BANK_BINS:
            bank_data = self.BANK_BINS[bin6]
            info.bank_name = bank_data.get("bank", "")
            info.bank_phone = bank_data.get("phone", "")
            confidence += 0.2
        
        # Prepaid detection (simplified heuristics)
        prepaid_prefixes = ["4000", "4100", "5115", "5131", "5500"]
        if any(bin6.startswith(p) for p in prepaid_prefixes):
            info.is_prepaid = True
            confidence += 0.1
        
        info.confidence = min(confidence, 1.0)
        return info
    
    def _api_lookup(self, bin6: str) -> Optional[BINInfo]:
        """
        External API lookup with fallback support.
        
        Primary: binlist.net (free, no key required)
        Fallback: freebinchecker.com (free, no key required)
        """
        # Try primary API first
        info = self._try_binlist_api(bin6)
        if info:
            return info
        
        # Try fallback API
        info = self._try_freebinchecker_api(bin6)
        if info:
            return info
        
        return None
    
    def _try_binlist_api(self, bin6: str) -> Optional[BINInfo]:
        """Try binlist.net API."""
        api_url = self.config.get("bin_api_url", "https://lookup.binlist.net/")
        api_key = self.config.get("bin_api_key", "")
        
        try:
            import urllib.request
            
            url = f"{api_url}{bin6}"
            headers = {"Accept-Version": "3", "User-Agent": "CardChecker/1.0"}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            
            req = urllib.request.Request(url, headers=headers)
            
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
            
            info = BINInfo(
                bin=bin6,
                card_type=data.get("scheme", "").lower(),
                card_category=data.get("type", "").lower(),
                country=data.get("country", {}).get("name", ""),
                country_code=data.get("country", {}).get("alpha2", ""),
                bank_name=data.get("bank", {}).get("name", ""),
                bank_url=data.get("bank", {}).get("url", ""),
                bank_phone=data.get("bank", {}).get("phone", ""),
                is_prepaid=data.get("prepaid", False),
                source="binlist.net",
                confidence=0.95
            )
            
            logger.debug(f"BIN {bin6} enriched via binlist.net: {info.bank_name}, {info.country}")
            return info
            
        except Exception as e:
            logger.debug(f"binlist.net lookup failed for {bin6}: {e}")
            return None
    
    def _try_freebinchecker_api(self, bin6: str) -> Optional[BINInfo]:
        """Try freebinchecker.com API (fallback)."""
        fallback_url = self.config.get("bin_api_fallback_url", "https://api.freebinchecker.com/bin/")
        
        try:
            import urllib.request
            
            url = f"{fallback_url}{bin6}"
            headers = {"User-Agent": "CardChecker/1.0", "Accept": "application/json"}
            
            req = urllib.request.Request(url, headers=headers)
            
            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())
            
            # freebinchecker returns different format
            info = BINInfo(
                bin=bin6,
                card_type=data.get("card_scheme", data.get("scheme", "")).lower(),
                card_category=data.get("card_type", data.get("type", "")).lower(),
                country=data.get("country", {}).get("name", "") if isinstance(data.get("country"), dict) else data.get("country_name", ""),
                country_code=data.get("country", {}).get("code", "") if isinstance(data.get("country"), dict) else data.get("country_code", ""),
                bank_name=data.get("issuer", {}).get("name", "") if isinstance(data.get("issuer"), dict) else data.get("bank_name", ""),
                bank_url=data.get("issuer", {}).get("url", "") if isinstance(data.get("issuer"), dict) else "",
                bank_phone=data.get("issuer", {}).get("phone", "") if isinstance(data.get("issuer"), dict) else "",
                is_prepaid=data.get("prepaid", False),
                source="freebinchecker.com",
                confidence=0.90
            )
            
            logger.debug(f"BIN {bin6} enriched via freebinchecker: {info.bank_name}, {info.country}")
            return info
            
        except Exception as e:
            logger.debug(f"freebinchecker lookup failed for {bin6}: {e}")
            return None
    
    def get_by_range(self, start_bin: str, end_bin: str) -> List[BINInfo]:
        """Get cached BINs in a range."""
        results = []
        for bin_key, info in self._cache.items():
            if start_bin <= bin_key <= end_bin:
                results.append(info)
        return results
    
    def filter_cards_by_country(self, cards: List[Dict], country_code: str) -> List[Dict]:
        """Filter cards by country."""
        result = []
        for card in cards:
            bin_info = self.lookup(card.get("number", ""))
            if bin_info.country_code == country_code:
                result.append(card)
        return result
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get BIN statistics including cache performance."""
        # NEW: Get cache stats from BINCache
        cache_stats = self.cache.get_stats()

        return {
            "cache_size": cache_stats["total_entries"],
            "cache_active": cache_stats["active_entries"],
            "cache_hits": cache_stats["hits"],
            "cache_misses": cache_stats["misses"],
            "cache_hit_rate": cache_stats["hit_rate"],
            "cache_ttl": cache_stats["default_ttl"]
        }

    def clear_cache(self):
        """Clear all BIN cache entries."""
        self.cache.clear()
        logger.info("BIN cache cleared")

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        Get detailed cache statistics.

        Returns:
            Dict with cache performance metrics
        """
        return self.cache.get_stats()

    def set_cache_ttl(self, ttl_seconds: int):
        """
        Change cache TTL for new entries.

        Args:
            ttl_seconds: New TTL in seconds
        """
        self.cache.set_ttl(ttl_seconds)
        logger.info(f"Cache TTL updated: {ttl_seconds}s")

    def refresh_cache_entry(self, bin_number: str) -> bool:
        """
        Refresh a cache entry (reset TTL).

        Args:
            bin_number: BIN (6 digits)

        Returns:
            True if refreshed, False if not found
        """
        return self.cache.refresh(bin_number)


# ==================== 3D Secure Handler ====================

@dataclass
class ThreeDSInfo:
    """3D Secure information for a site/card combination."""
    site: str
    requires_3ds: bool = False
    version: str = ""  # 1.0, 2.0, 2.1, 2.2
    challenge_type: str = ""  # otp_sms, otp_email, biometric, push, etc.
    success_rate: float = 0.0
    last_seen: str = ""
    notes: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ThreeDSHandler:
    """
    3D Secure detection and handling.
    """
    
    # Known 3DS sites
    KNOWN_3DS_SITES = {
        "amazon": {"requires": True, "version": "2.0", "challenge": "otp_sms"},
        "ebay": {"requires": True, "version": "2.0", "challenge": "push"},
        "paypal": {"requires": True, "version": "2.1", "challenge": "otp_sms"},
        "stripe": {"requires": True, "version": "2.2", "challenge": "biometric"},
        "adyen": {"requires": True, "version": "2.2", "challenge": "push"},
    }
    
    # 3DS detection patterns in page content
    DETECTION_PATTERNS = [
        (r'3d[\s\-_]?secure', 'generic'),
        (r'verified[\s\-_]?by[\s\-_]?visa', 'visa'),
        (r'mastercard[\s\-_]?securecode', 'mastercard'),
        (r'mastercard[\s\-_]?identity[\s\-_]?check', 'mastercard'),
        (r'safekey', 'amex'),
        (r'j/secure', 'jcb'),
        (r'protectbuy', 'discover'),
        (r'authentication[\s\-_]?required', 'generic'),
        (r'verify[\s\-_]?your[\s\-_]?card', 'generic'),
        (r'one[\s\-_]?time[\s\-_]?password', 'otp'),
        (r'sms[\s\-_]?verification', 'otp_sms'),
        (r'enter[\s\-_]?the[\s\-_]?code', 'otp'),
    ]
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.sites_file = self.data_dir / "3ds_sites.json"
        self._sites: Dict[str, ThreeDSInfo] = {}
        self._card_3ds: Dict[str, List[str]] = {}  # card_id -> [sites with 3DS]
        self._lock = Lock()
        self._load()
    
    def _load(self):
        """Load 3DS site data."""
        if self.sites_file.exists():
            try:
                with open(self.sites_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._sites = {k: ThreeDSInfo(**v) for k, v in data.get("sites", {}).items()}
                    self._card_3ds = data.get("card_3ds", {})
            except Exception as e:
                logger.warning(f"Failed to load 3DS data: {e}")
    
    def _save(self):
        """Save 3DS site data."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.sites_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "sites": {k: v.to_dict() for k, v in self._sites.items()},
                    "card_3ds": self._card_3ds
                }, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save 3DS data: {e}")
    
    def detect_3ds(self, page_content: str, site: str = "") -> ThreeDSInfo:
        """
        Detect 3D Secure from page content.
        
        Args:
            page_content: HTML or text content of the page
            site: Site name for caching
        
        Returns:
            ThreeDSInfo object
        """
        content_lower = page_content.lower()
        
        info = ThreeDSInfo(site=site)
        detected_types = []
        
        for pattern, pattern_type in self.DETECTION_PATTERNS:
            if re.search(pattern, content_lower):
                info.requires_3ds = True
                detected_types.append(pattern_type)
        
        if detected_types:
            # Determine version and challenge type
            if 'otp_sms' in detected_types or 'otp' in detected_types:
                info.challenge_type = "otp_sms"
            elif 'biometric' in detected_types:
                info.challenge_type = "biometric"
            else:
                info.challenge_type = "unknown"
            
            # Assume 2.0+ for modern patterns
            info.version = "2.0"
            info.last_seen = datetime.utcnow().isoformat() + "Z"
        
        # Cache if site provided
        if site:
            with self._lock:
                self._sites[site] = info
                self._save()
        
        return info
    
    def is_site_3ds(self, site: str) -> bool:
        """Check if a site requires 3DS."""
        # Check known sites
        site_lower = site.lower()
        for known, data in self.KNOWN_3DS_SITES.items():
            if known in site_lower:
                return data.get("requires", False)
        
        # Check cached data
        if site in self._sites:
            return self._sites[site].requires_3ds
        
        return False
    
    def mark_card_3ds(self, card_id: str, site: str):
        """Mark a card as requiring 3DS on a specific site."""
        with self._lock:
            if card_id not in self._card_3ds:
                self._card_3ds[card_id] = []
            if site not in self._card_3ds[card_id]:
                self._card_3ds[card_id].append(site)
            self._save()
    
    def is_card_3ds_only(self, card_id: str, threshold: int = 3) -> bool:
        """
        Check if a card only works with 3DS.
        
        A card is considered 3DS-only if it has required 3DS
        on multiple sites.
        """
        return len(self._card_3ds.get(card_id, [])) >= threshold
    
    def get_3ds_cards(self) -> List[str]:
        """Get all cards marked as 3DS-only."""
        return [card_id for card_id, sites in self._card_3ds.items() if len(sites) >= 3]
    
    def get_site_info(self, site: str) -> Optional[ThreeDSInfo]:
        """Get 3DS info for a site."""
        return self._sites.get(site)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get 3DS statistics."""
        return {
            "sites_with_3ds": sum(1 for s in self._sites.values() if s.requires_3ds),
            "total_sites": len(self._sites),
            "cards_3ds_only": len(self.get_3ds_cards()),
            "cards_with_3ds": len(self._card_3ds),
            "by_challenge_type": self._count_by_challenge()
        }
    
    def _count_by_challenge(self) -> Dict[str, int]:
        """Count sites by challenge type."""
        counts = defaultdict(int)
        for info in self._sites.values():
            if info.requires_3ds:
                counts[info.challenge_type or "unknown"] += 1
        return dict(counts)


# ==================== Smart Testing ====================

class SmartTester:
    """
    Intelligent test prioritization and optimization.
    
    Features:
    - Prioritize promising cards
    - Skip recently tested
    - Intelligent retry timing
    - Pattern detection
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.patterns_file = self.data_dir / "test_patterns.json"
        self._patterns: Dict[str, Any] = {}
        self._test_history: Dict[str, List[Dict]] = {}
        self._lock = Lock()
        self._load()
    
    def _load(self):
        """Load patterns and history."""
        if self.patterns_file.exists():
            try:
                with open(self.patterns_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._patterns = data.get("patterns", {})
                    self._test_history = data.get("history", {})
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        """Save patterns and history."""
        try:
            with open(self.patterns_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "patterns": self._patterns,
                    "history": self._test_history
                }, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save patterns: {e}")
    
    def prioritize_cards(
        self,
        cards: List[Dict],
        results: List[Dict] = None,
        bin_checker: BINChecker = None
    ) -> List[Dict]:
        """
        Prioritize cards for testing.
        
        Priority factors:
        - Success history (cards with some success ranked higher)
        - BIN success rate (BINs that work well)
        - Time since last test (fresher cards)
        - Card type preference (credit > debit > prepaid)
        """
        scored_cards = []
        
        for card in cards:
            score = 50  # Base score
            
            # Factor 1: Success history
            card_id = card.get("id", "")
            if card.get("success_count", 0) > 0:
                score += 20
            if card.get("test_count", 0) > 0:
                success_rate = card.get("success_count", 0) / card.get("test_count", 1)
                score += success_rate * 15
            
            # Factor 2: BIN success rate
            if bin_checker:
                bin_info = bin_checker.lookup(card.get("number", ""))
                bin_key = bin_info.bin
                if bin_key in self._patterns:
                    pattern = self._patterns[bin_key]
                    bin_success_rate = pattern.get("success_rate", 0.5)
                    score += bin_success_rate * 10
                
                # Card type preference
                if bin_info.card_category == "credit":
                    score += 5
                elif bin_info.card_category == "debit":
                    score += 2
                elif bin_info.is_prepaid:
                    score -= 5
            
            # Factor 3: Time since last test
            last_tested = card.get("last_tested")
            if last_tested:
                try:
                    last_dt = datetime.fromisoformat(last_tested.replace("Z", ""))
                    hours_since = (datetime.utcnow() - last_dt).total_seconds() / 3600
                    if hours_since < 1:
                        score -= 30  # Too recent
                    elif hours_since < 24:
                        score -= 10
                    elif hours_since > 168:  # > 1 week
                        score += 10
                except ValueError:
                    pass
            else:
                score += 15  # Never tested
            
            # Factor 4: Status
            status = card.get("status", "pending")
            if status == "pending":
                score += 10
            elif status == "blocked":
                score -= 50
            
            scored_cards.append((score, card))
        
        # Sort by score descending
        scored_cards.sort(key=lambda x: -x[0])
        
        return [card for _, card in scored_cards]
    
    def should_skip_card(self, card: Dict, min_hours: int = 1) -> Tuple[bool, str]:
        """
        Check if a card should be skipped.
        
        Returns: (should_skip, reason)
        """
        card_id = card.get("id", "")
        
        # Skip blocked cards
        if card.get("status") == "blocked":
            return True, "Card is blocked"
        
        # Skip recently tested
        last_tested = card.get("last_tested")
        if last_tested:
            try:
                last_dt = datetime.fromisoformat(last_tested.replace("Z", ""))
                hours_since = (datetime.utcnow() - last_dt).total_seconds() / 3600
                if hours_since < min_hours:
                    return True, f"Tested {hours_since:.1f}h ago"
            except ValueError:
                pass
        
        # Skip cards with too many failures
        test_count = card.get("test_count", 0)
        success_count = card.get("success_count", 0)
        if test_count >= 10 and success_count == 0:
            return True, "Too many failures"
        
        return False, ""
    
    def get_retry_delay(self, card: Dict, site: str, error_code: str = None) -> int:
        """
        Get intelligent retry delay in minutes.
        
        Based on:
        - Error type
        - Previous retry patterns
        - Time of day
        """
        base_delay = 60  # 1 hour default
        
        # Error-based delays
        if error_code:
            error_upper = error_code.upper()
            if "RATE" in error_upper or "VELOCITY" in error_upper:
                base_delay = 240  # 4 hours
            elif "TIMEOUT" in error_upper or "NETWORK" in error_upper:
                base_delay = 30  # 30 minutes
            elif "FRAUD" in error_upper or "BLOCKED" in error_upper:
                base_delay = 1440  # 24 hours
        
        # Pattern-based adjustment
        card_id = card.get("id", "")
        if card_id in self._test_history:
            history = self._test_history[card_id]
            recent_failures = sum(1 for h in history[-5:] if not h.get("success"))
            if recent_failures >= 3:
                base_delay *= 2
        
        return base_delay
    
    def record_result(self, card: Dict, site: str, success: bool, error_code: str = None):
        """Record a test result for pattern learning."""
        card_id = card.get("id", "")
        bin6 = card.get("number", "")[:6] if card.get("number") else ""
        
        with self._lock:
            # Update card history
            if card_id not in self._test_history:
                self._test_history[card_id] = []
            
            self._test_history[card_id].append({
                "site": site,
                "success": success,
                "error": error_code,
                "timestamp": datetime.utcnow().isoformat() + "Z"
            })
            
            # Keep last 20 results per card
            self._test_history[card_id] = self._test_history[card_id][-20:]
            
            # Update BIN patterns
            if bin6:
                if bin6 not in self._patterns:
                    self._patterns[bin6] = {"total": 0, "success": 0}
                
                self._patterns[bin6]["total"] += 1
                if success:
                    self._patterns[bin6]["success"] += 1
                
                self._patterns[bin6]["success_rate"] = (
                    self._patterns[bin6]["success"] / self._patterns[bin6]["total"]
                )
            
            self._save()
    
    def detect_success_patterns(self) -> Dict[str, Any]:
        """
        Detect patterns in successful tests.
        
        Returns patterns like:
        - Best performing BINs
        - Best time of day
        - Best sites
        """
        patterns = {
            "best_bins": [],
            "best_sites": defaultdict(lambda: {"total": 0, "success": 0}),
            "by_hour": defaultdict(lambda: {"total": 0, "success": 0})
        }
        
        # Best BINs
        bin_scores = []
        for bin6, data in self._patterns.items():
            if data["total"] >= 5:  # Minimum tests
                bin_scores.append({
                    "bin": bin6,
                    "success_rate": data["success_rate"],
                    "total_tests": data["total"]
                })
        
        bin_scores.sort(key=lambda x: -x["success_rate"])
        patterns["best_bins"] = bin_scores[:10]
        
        # Best sites and time analysis
        for card_id, history in self._test_history.items():
            for entry in history:
                site = entry.get("site", "")
                success = entry.get("success", False)
                
                patterns["best_sites"][site]["total"] += 1
                if success:
                    patterns["best_sites"][site]["success"] += 1
                
                # Hour analysis
                try:
                    ts = datetime.fromisoformat(entry.get("timestamp", "").replace("Z", ""))
                    hour = ts.hour
                    patterns["by_hour"][hour]["total"] += 1
                    if success:
                        patterns["by_hour"][hour]["success"] += 1
                except ValueError:
                    pass
        
        # Calculate rates
        for site_data in patterns["best_sites"].values():
            site_data["success_rate"] = (
                site_data["success"] / max(site_data["total"], 1)
            ) * 100
        
        for hour_data in patterns["by_hour"].values():
            hour_data["success_rate"] = (
                hour_data["success"] / max(hour_data["total"], 1)
            ) * 100
        
        # Sort sites by success rate
        patterns["best_sites"] = dict(sorted(
            patterns["best_sites"].items(),
            key=lambda x: -x[1]["success_rate"]
        )[:10])
        
        return patterns


# ==================== Auto-Categorization ====================

class CardCategorizer:
    """
    Automatic card categorization based on test results.
    
    Categories:
    - live: Passes on at least 1 site
    - dead: Fails on all tested sites
    - partial: Passes on some sites
    - blocked: Blocked everywhere
    - unknown: Not yet tested
    """
    
    CATEGORIES = ["live", "dead", "partial", "blocked", "unknown"]
    
    def __init__(self, min_tests: int = 3):
        self.min_tests = min_tests
    
    def categorize(self, card: Dict, results: List[Dict] = None) -> str:
        """
        Categorize a card based on its test history.
        
        Args:
            card: Card data
            results: Optional list of test results for this card
        
        Returns:
            Category string
        """
        test_count = card.get("test_count", 0)
        success_count = card.get("success_count", 0)
        status = card.get("status", "pending")
        
        # Not tested
        if test_count == 0:
            return "unknown"
        
        # Blocked (detected fraud, stolen, etc.)
        if status == "blocked":
            return "blocked"
        
        # Check results if provided
        if results:
            blocked_count = sum(1 for r in results if r.get("error_code", "").upper() in 
                              ["FRAUD", "BLOCKED", "STOLEN", "LOST"])
            if blocked_count >= 2:
                return "blocked"
        
        # Live (at least one success)
        if success_count > 0:
            # Partial if not all sites work
            if test_count >= self.min_tests and success_count < test_count:
                return "partial"
            return "live"
        
        # Dead (all tests failed, enough tests done)
        if test_count >= self.min_tests and success_count == 0:
            return "dead"
        
        # Not enough tests yet
        return "unknown"
    
    def categorize_all(
        self,
        cards: List[Dict],
        results_by_card: Dict[str, List[Dict]] = None
    ) -> Dict[str, List[str]]:
        """
        Categorize all cards.
        
        Returns: Dict mapping category -> list of card_ids
        """
        categories = {cat: [] for cat in self.CATEGORIES}
        
        for card in cards:
            card_id = card.get("id", "")
            card_results = results_by_card.get(card_id, []) if results_by_card else None
            
            category = self.categorize(card, card_results)
            categories[category].append(card_id)
        
        return categories
    
    def get_statistics(self, cards: List[Dict]) -> Dict[str, Any]:
        """Get categorization statistics."""
        categories = self.categorize_all(cards)
        total = len(cards)
        
        return {
            "total": total,
            "by_category": {
                cat: {
                    "count": len(ids),
                    "percentage": (len(ids) / max(total, 1)) * 100
                }
                for cat, ids in categories.items()
            }
        }


# ==================== Bulk Operations ====================

class BulkOperations:
    """
    Bulk operations for large-scale card management.
    
    Features:
    - Import 10k+ cards efficiently
    - Bulk testing with memory management
    - Bulk export
    - Bulk cleanup
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.batch_size = config.get("batch_size", 1000)
        self._lock = Lock()
    
    def bulk_import(
        self,
        file_path: str,
        card_manager,
        progress_callback=None
    ) -> Dict[str, Any]:
        """
        Import large number of cards efficiently.
        
        Uses streaming and batching for memory efficiency.
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        
        stats = {
            "total_lines": 0,
            "imported": 0,
            "skipped": 0,
            "errors": 0,
            "batches": 0,
            "start_time": datetime.utcnow().isoformat()
        }
        
        try:
            if ext == ".csv":
                stats = self._bulk_import_csv(path, card_manager, stats, progress_callback)
            elif ext == ".json":
                stats = self._bulk_import_json(path, card_manager, stats, progress_callback)
            elif ext == ".txt":
                stats = self._bulk_import_txt(path, card_manager, stats, progress_callback)
            else:
                stats["errors"] += 1
                stats["error_message"] = f"Unsupported format: {ext}"
        
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            stats["errors"] += 1
            stats["error_message"] = str(e)
        
        stats["end_time"] = datetime.utcnow().isoformat()
        return stats
    
    def _bulk_import_csv(self, path: Path, card_manager, stats: Dict, callback) -> Dict:
        """Bulk import from CSV."""
        import csv
        
        batch = []
        
        with open(path, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader, None)
            
            for i, row in enumerate(reader, start=2):
                stats["total_lines"] += 1
                
                if len(row) < 5:
                    stats["skipped"] += 1
                    continue
                
                batch.append({
                    "number": row[0].strip(),
                    "expiry_month": row[1].strip(),
                    "expiry_year": row[2].strip(),
                    "cvv": row[3].strip(),
                    "cardholder_name": row[4].strip()
                })
                
                if len(batch) >= self.batch_size:
                    imported, skipped = self._process_batch(batch, card_manager)
                    stats["imported"] += imported
                    stats["skipped"] += skipped
                    stats["batches"] += 1
                    batch = []
                    
                    if callback:
                        callback(stats)
        
        # Process remaining
        if batch:
            imported, skipped = self._process_batch(batch, card_manager)
            stats["imported"] += imported
            stats["skipped"] += skipped
            stats["batches"] += 1
        
        return stats
    
    def _bulk_import_json(self, path: Path, card_manager, stats: Dict, callback) -> Dict:
        """Bulk import from JSON (streaming for large files)."""
        import ijson  # Optional: streaming JSON parser
        
        try:
            # Try streaming parser for large files
            batch = []
            
            with open(path, 'rb') as f:
                parser = ijson.items(f, 'cards.item')
                
                for card_data in parser:
                    stats["total_lines"] += 1
                    
                    batch.append({
                        "number": card_data.get("number", card_data.get("card_number", "")),
                        "expiry_month": str(card_data.get("expiry_month", card_data.get("exp_month", ""))),
                        "expiry_year": str(card_data.get("expiry_year", card_data.get("exp_year", ""))),
                        "cvv": str(card_data.get("cvv", card_data.get("cvc", ""))),
                        "cardholder_name": card_data.get("cardholder_name", card_data.get("name", ""))
                    })
                    
                    if len(batch) >= self.batch_size:
                        imported, skipped = self._process_batch(batch, card_manager)
                        stats["imported"] += imported
                        stats["skipped"] += skipped
                        stats["batches"] += 1
                        batch = []
                        
                        if callback:
                            callback(stats)
            
            if batch:
                imported, skipped = self._process_batch(batch, card_manager)
                stats["imported"] += imported
                stats["skipped"] += skipped
                stats["batches"] += 1

        except ImportError:
            logger.warning(f"Import failed: {e}")
            # Fallback: load entire file (not recommended for very large files)
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            cards = data if isinstance(data, list) else data.get("cards", [])
            stats["total_lines"] = len(cards)
            
            for i in range(0, len(cards), self.batch_size):
                batch = cards[i:i + self.batch_size]
                batch_formatted = [{
                    "number": c.get("number", c.get("card_number", "")),
                    "expiry_month": str(c.get("expiry_month", c.get("exp_month", ""))),
                    "expiry_year": str(c.get("expiry_year", c.get("exp_year", ""))),
                    "cvv": str(c.get("cvv", c.get("cvc", ""))),
                    "cardholder_name": c.get("cardholder_name", c.get("name", ""))
                } for c in batch]
                
                imported, skipped = self._process_batch(batch_formatted, card_manager)
                stats["imported"] += imported
                stats["skipped"] += skipped
                stats["batches"] += 1
                
                if callback:
                    callback(stats)
        
        return stats
    
    def _bulk_import_txt(self, path: Path, card_manager, stats: Dict, callback) -> Dict:
        """Bulk import from TXT."""
        batch = []
        separator = self.config.get("txt_separator", "|")
        
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                
                stats["total_lines"] += 1
                parts = line.split(separator)
                
                if len(parts) < 5:
                    stats["skipped"] += 1
                    continue
                
                batch.append({
                    "number": parts[0].strip(),
                    "expiry_month": parts[1].strip(),
                    "expiry_year": parts[2].strip(),
                    "cvv": parts[3].strip(),
                    "cardholder_name": parts[4].strip()
                })
                
                if len(batch) >= self.batch_size:
                    imported, skipped = self._process_batch(batch, card_manager)
                    stats["imported"] += imported
                    stats["skipped"] += skipped
                    stats["batches"] += 1
                    batch = []
                    
                    if callback:
                        callback(stats)
        
        if batch:
            imported, skipped = self._process_batch(batch, card_manager)
            stats["imported"] += imported
            stats["skipped"] += skipped
            stats["batches"] += 1
        
        return stats
    
    def _process_batch(self, batch: List[Dict], card_manager) -> Tuple[int, int]:
        """Process a batch of cards."""
        imported = 0
        skipped = 0
        
        for card_data in batch:
            card, errors = card_manager.create(card_data)
            if card:
                imported += 1
            else:
                skipped += 1
        
        return imported, skipped
    
    def bulk_export(
        self,
        cards: List[Dict],
        output_path: str,
        format: str = "csv",
        progress_callback=None
    ) -> Dict[str, Any]:
        """
        Export large number of cards efficiently.
        """
        path = Path(output_path)
        stats = {
            "total": len(cards),
            "exported": 0,
            "start_time": datetime.utcnow().isoformat()
        }
        
        if format == "csv":
            self._bulk_export_csv(cards, path, stats, progress_callback)
        elif format == "json":
            self._bulk_export_json(cards, path, stats, progress_callback)
        
        stats["end_time"] = datetime.utcnow().isoformat()
        return stats
    
    def _bulk_export_csv(self, cards: List[Dict], path: Path, stats: Dict, callback):
        """Export to CSV."""
        import csv
        
        with open(path, 'w', encoding='utf-8', newline='') as f:
            fieldnames = ["number", "expiry_month", "expiry_year", "cardholder_name", 
                         "type", "bin", "status", "test_count", "success_count"]
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()
            
            for i, card in enumerate(cards):
                writer.writerow(card)
                stats["exported"] += 1
                
                if callback and i % 1000 == 0:
                    callback(stats)
    
    def _bulk_export_json(self, cards: List[Dict], path: Path, stats: Dict, callback):
        """Export to JSON (streaming)."""
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{"cards": [\n')
            
            for i, card in enumerate(cards):
                if i > 0:
                    f.write(',\n')
                json.dump(card, f)
                stats["exported"] += 1
                
                if callback and i % 1000 == 0:
                    callback(stats)
            
            f.write('\n]}')
    
    def bulk_cleanup(
        self,
        cards: List[Dict],
        card_manager,
        categorizer: CardCategorizer,
        delete_categories: List[str] = None
    ) -> Dict[str, Any]:
        """
        Bulk cleanup of cards.
        
        Args:
            cards: List of cards
            card_manager: CardManager instance
            categorizer: CardCategorizer instance
            delete_categories: Categories to delete (e.g., ["dead", "blocked"])
        """
        if delete_categories is None:
            delete_categories = ["dead", "blocked"]
        
        stats = {
            "total": len(cards),
            "deleted": 0,
            "kept": 0,
            "by_category": {}
        }
        
        categories = categorizer.categorize_all(cards)
        
        for category, card_ids in categories.items():
            stats["by_category"][category] = len(card_ids)
            
            if category in delete_categories:
                for card_id in card_ids:
                    if card_manager.delete(card_id):
                        stats["deleted"] += 1
            else:
                stats["kept"] += len(card_ids)
        
        return stats


# ==================== Advanced Features Manager ====================

class AdvancedFeaturesManager:
    """
    Central manager for all advanced features.
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        
        # Initialize components
        self.bin_checker = BINChecker(data_dir, config.get("bin", {}))
        self.threeds_handler = ThreeDSHandler(data_dir)
        self.smart_tester = SmartTester(data_dir, config.get("smart_testing", {}))
        self.categorizer = CardCategorizer(config.get("min_tests_for_category", 3))
        self.bulk_ops = BulkOperations(data_dir, config.get("bulk", {}))
    
    def get_status(self) -> Dict[str, Any]:
        """Get status of all advanced features."""
        return {
            "bin_checker": self.bin_checker.get_statistics(),
            "threeds": self.threeds_handler.get_statistics(),
            "patterns": self.smart_tester.detect_success_patterns(),
        }


# Export
__all__ = [
    'BINInfo',
    'BINChecker',
    'ThreeDSInfo',
    'ThreeDSHandler',
    'SmartTester',
    'CardCategorizer',
    'BulkOperations',
    'AdvancedFeaturesManager'
]
