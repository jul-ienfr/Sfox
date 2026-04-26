"""
addon-card-checker-bank - BIN Database & Bank Intelligence
===========================================================

TIER 2 module for advanced bank-related card checking features:
- BIN database (local + API lookup)
- Bank behavior patterns
- Issuer intelligence
- Bank blacklist/whitelist
- Bank hours optimization
- Success rate by bank
"""

import json
import logging
import re
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass, asdict, field

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
ADDON_DIR = _paths["addon_dir"]
BASE_DIR = _paths["base_dir"]
DATA_DIR = _paths["data_dir"]
logger = setup_logger("addon-card-checker-bank")

# Paths
BIN_CACHE_FILE = DATA_DIR / "bin_database.json"
BANK_PATTERNS_FILE = DATA_DIR / "bank_patterns.json"

# ========== Data Classes ==========

@dataclass
class BINInfo:
    """Information about a Bank Identification Number (BIN)."""
    bin: str  # First 6-8 digits
    scheme: str = ""  # visa, mastercard, amex, discover, etc.
    type: str = ""  # debit, credit, prepaid
    brand: str = ""  # classic, gold, platinum, business
    issuer: str = ""  # Bank name
    country: str = ""  # ISO 3166-1 alpha-2
    country_name: str = ""
    is_prepaid: bool = False
    is_commercial: bool = False
    currency: str = ""
    last_updated: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BankPattern:
    """Behavior pattern for a specific bank/issuer."""
    issuer: str
    country: str = ""
    
    # Behavior patterns
    typical_decline_reasons: List[str] = field(default_factory=list)
    velocity_limits: Dict[str, int] = field(default_factory=dict)  # per_minute, per_hour, per_day
    preferred_hours_utc: List[int] = field(default_factory=list)  # 0-23
    avoid_hours_utc: List[int] = field(default_factory=list)
    
    # 3DS behavior
    always_3ds: bool = False
    usually_frictionless: bool = False
    preferred_3ds_method: str = ""  # sms, email, app, biometric
    
    # Success tracking
    total_attempts: int = 0
    successful_attempts: int = 0
    
    # Restrictions
    is_blacklisted: bool = False
    blacklist_reason: str = ""
    known_issues: List[str] = field(default_factory=list)
    
    def success_rate(self) -> float:
        if self.total_attempts == 0:
            return 0.0
        return (self.successful_attempts / self.total_attempts) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["success_rate"] = self.success_rate()
        return d


# ========== BIN Database ==========

class BINDatabase:
    """Local BIN database with optional API lookup."""
    
    # Common BIN prefixes (fallback data)
    SCHEME_PREFIXES = {
        "4": "visa",
        "51": "mastercard", "52": "mastercard", "53": "mastercard", "54": "mastercard", "55": "mastercard",
        "2221": "mastercard", "2720": "mastercard",
        "34": "amex", "37": "amex",
        "6011": "discover", "65": "discover",
        "36": "diners", "38": "diners",
        "35": "jcb",
        "62": "unionpay",
        "50": "maestro", "56": "maestro", "57": "maestro", "58": "maestro",
    }
    
    def __init__(self, data_dir: Path = None):
        self.data_dir = data_dir or DATA_DIR
        self._cache: Dict[str, BINInfo] = {}
        self._load_cache()
    
    def _load_cache(self):
        """Load cached BIN data from file."""
        if BIN_CACHE_FILE.exists():
            try:
                with open(BIN_CACHE_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for bin_num, info in data.items():
                        self._cache[bin_num] = BINInfo(**info)
            except Exception as e:
                logger.warning(f"Could not load BIN cache: {e}")
    
    def _save_cache(self):
        """Save BIN cache to file."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            data = {bin_num: info.to_dict() for bin_num, info in self._cache.items()}
            with open(BIN_CACHE_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Could not save BIN cache: {e}")
    
    def lookup(self, card_number: str, use_api: bool = False) -> Optional[BINInfo]:
        """
        Look up BIN information for a card number.
        
        Args:
            card_number: Full or partial card number (at least 6 digits)
            use_api: Whether to use external API for lookup
            
        Returns:
            BINInfo if found, None otherwise
        """
        # Clean card number
        clean = re.sub(r'\D', '', card_number)
        if len(clean) < 6:
            return None
        
        bin6 = clean[:6]
        bin8 = clean[:8] if len(clean) >= 8 else bin6
        
        # Check cache first
        if bin8 in self._cache:
            return self._cache[bin8]
        if bin6 in self._cache:
            return self._cache[bin6]
        
        # Try API lookup
        if use_api:
            info = self._api_lookup(bin6)
            if info:
                self._cache[bin6] = info
                self._save_cache()
                return info
        
        # Fallback to basic detection
        info = self._basic_detection(bin6)
        if info:
            self._cache[bin6] = info
            self._save_cache()
        
        return info
    
    def _api_lookup(self, bin6: str) -> Optional[BINInfo]:
        """Look up BIN via external API."""
        try:
            import urllib.request
            import urllib.error

            url = f"https://lookup.binlist.net/{bin6}"
            req = urllib.request.Request(url, headers={"Accept-Version": "3"})

            with urllib.request.urlopen(req, timeout=5) as response:
                data = json.loads(response.read().decode())

                if not isinstance(data, dict):
                    logger.debug(f"API returned non-dict for {bin6}")
                    return None

                bank = data.get("bank") or {}
                country = data.get("country") or {}
                if not isinstance(bank, dict):
                    bank = {}
                if not isinstance(country, dict):
                    country = {}

                return BINInfo(
                    bin=bin6,
                    scheme=str(data.get("scheme", "") or "").lower(),
                    type=str(data.get("type", "") or "").lower(),
                    brand=str(data.get("brand", "") or ""),
                    issuer=str(bank.get("name", "") or ""),
                    country=str(country.get("alpha2", "") or ""),
                    country_name=str(country.get("name", "") or ""),
                    is_prepaid=bool(data.get("prepaid", False)),
                    currency=str(country.get("currency", "") or ""),
                    last_updated=datetime.now().isoformat()
                )
        except (json.JSONDecodeError, TypeError, KeyError) as e:
            logger.debug(f"API lookup failed for {bin6}: invalid response: {e}")
            return None
        except Exception as e:
            logger.debug(f"API lookup failed for {bin6}: {e}")
            return None
    
    def _basic_detection(self, bin6: str) -> BINInfo:
        """Basic scheme detection from BIN prefix."""
        scheme = "unknown"
        
        for prefix, detected_scheme in self.SCHEME_PREFIXES.items():
            if bin6.startswith(prefix):
                scheme = detected_scheme
                break
        
        return BINInfo(
            bin=bin6,
            scheme=scheme,
            last_updated=datetime.now().isoformat()
        )
    
    def get_by_country(self, country_code: str) -> List[BINInfo]:
        """Get all cached BINs for a specific country."""
        return [info for info in self._cache.values() 
                if info.country.upper() == country_code.upper()]
    
    def get_by_issuer(self, issuer_name: str) -> List[BINInfo]:
        """Get all cached BINs for a specific issuer."""
        issuer_lower = issuer_name.lower()
        return [info for info in self._cache.values() 
                if issuer_lower in info.issuer.lower()]
    
    def add_manual(self, bin_info: BINInfo) -> bool:
        """Manually add or update a BIN entry."""
        bin_info.last_updated = datetime.now().isoformat()
        self._cache[bin_info.bin] = bin_info
        self._save_cache()
        return True
    
    def get_stats(self) -> Dict[str, Any]:
        """Get database statistics."""
        by_scheme = {}
        by_country = {}
        by_type = {}
        
        for info in self._cache.values():
            by_scheme[info.scheme] = by_scheme.get(info.scheme, 0) + 1
            if info.country:
                by_country[info.country] = by_country.get(info.country, 0) + 1
            if info.type:
                by_type[info.type] = by_type.get(info.type, 0) + 1
        
        return {
            "total_bins": len(self._cache),
            "by_scheme": by_scheme,
            "by_country": dict(sorted(by_country.items(), key=lambda x: x[1], reverse=True)[:10]),
            "by_type": by_type
        }


# ========== Bank Patterns ==========

class BankPatternManager:
    """Manage bank behavior patterns and intelligence."""
    
    def __init__(self, data_dir: Path = None):
        self.data_dir = data_dir or DATA_DIR
        self._patterns: Dict[str, BankPattern] = {}
        self._blacklist: List[str] = []
        self._whitelist: List[str] = []
        self._load_patterns()
    
    def _load_patterns(self):
        """Load bank patterns from file."""
        if BANK_PATTERNS_FILE.exists():
            try:
                with open(BANK_PATTERNS_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    
                    for issuer, pattern_data in data.get("patterns", {}).items():
                        self._patterns[issuer.lower()] = BankPattern(**pattern_data)
                    
                    self._blacklist = data.get("blacklist", [])
                    self._whitelist = data.get("whitelist", [])
                    
            except Exception as e:
                logger.warning(f"Could not load bank patterns: {e}")
    
    def _save_patterns(self):
        """Save bank patterns to file."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            data = {
                "patterns": {issuer: pattern.to_dict() for issuer, pattern in self._patterns.items()},
                "blacklist": self._blacklist,
                "whitelist": self._whitelist,
                "last_updated": datetime.now().isoformat()
            }
            with open(BANK_PATTERNS_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.warning(f"Could not save bank patterns: {e}")
    
    def get_pattern(self, issuer: str) -> Optional[BankPattern]:
        """Get behavior pattern for an issuer."""
        return self._patterns.get(issuer.lower())
    
    def record_attempt(self, issuer: str, success: bool, decline_reason: str = None):
        """Record a test attempt for pattern learning."""
        issuer_key = issuer.lower()
        
        if issuer_key not in self._patterns:
            self._patterns[issuer_key] = BankPattern(issuer=issuer)
        
        pattern = self._patterns[issuer_key]
        pattern.total_attempts += 1
        
        if success:
            pattern.successful_attempts += 1
        elif decline_reason and decline_reason not in pattern.typical_decline_reasons:
            pattern.typical_decline_reasons.append(decline_reason)
            # Keep only last 10 reasons
            pattern.typical_decline_reasons = pattern.typical_decline_reasons[-10:]
        
        self._save_patterns()
    
    def is_blacklisted(self, issuer: str) -> bool:
        """Check if issuer is blacklisted."""
        return issuer.lower() in [b.lower() for b in self._blacklist]
    
    def is_whitelisted(self, issuer: str) -> bool:
        """Check if issuer is whitelisted."""
        if not self._whitelist:  # Empty whitelist = all allowed
            return True
        return issuer.lower() in [w.lower() for w in self._whitelist]
    
    def add_to_blacklist(self, issuer: str, reason: str = ""):
        """Add issuer to blacklist."""
        if issuer.lower() not in [b.lower() for b in self._blacklist]:
            self._blacklist.append(issuer)
            
            # Update pattern
            issuer_key = issuer.lower()
            if issuer_key in self._patterns:
                self._patterns[issuer_key].is_blacklisted = True
                self._patterns[issuer_key].blacklist_reason = reason
            
            self._save_patterns()
    
    def remove_from_blacklist(self, issuer: str):
        """Remove issuer from blacklist."""
        self._blacklist = [b for b in self._blacklist if b.lower() != issuer.lower()]
        
        issuer_key = issuer.lower()
        if issuer_key in self._patterns:
            self._patterns[issuer_key].is_blacklisted = False
            self._patterns[issuer_key].blacklist_reason = ""
        
        self._save_patterns()
    
    def get_best_hours(self, issuer: str) -> List[int]:
        """Get best hours to test for an issuer (UTC)."""
        pattern = self.get_pattern(issuer)
        if pattern and pattern.preferred_hours_utc:
            return pattern.preferred_hours_utc
        
        # Default: business hours in common timezones
        return [9, 10, 11, 14, 15, 16]  # UTC
    
    def should_avoid_now(self, issuer: str) -> bool:
        """Check if current hour should be avoided for this issuer."""
        pattern = self.get_pattern(issuer)
        if not pattern or not pattern.avoid_hours_utc:
            return False
        
        current_hour = datetime.utcnow().hour
        return current_hour in pattern.avoid_hours_utc
    
    def get_velocity_limit(self, issuer: str, period: str = "per_hour") -> int:
        """Get velocity limit for an issuer."""
        pattern = self.get_pattern(issuer)
        if pattern and pattern.velocity_limits:
            return pattern.velocity_limits.get(period, 0)
        
        # Default limits
        defaults = {"per_minute": 2, "per_hour": 10, "per_day": 50}
        return defaults.get(period, 0)
    
    def get_top_issuers(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get top performing issuers by success rate."""
        sorted_patterns = sorted(
            self._patterns.values(),
            key=lambda p: (p.success_rate(), p.total_attempts),
            reverse=True
        )
        
        return [p.to_dict() for p in sorted_patterns[:limit] if p.total_attempts >= 5]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get pattern statistics."""
        total_patterns = len(self._patterns)
        total_attempts = sum(p.total_attempts for p in self._patterns.values())
        total_success = sum(p.successful_attempts for p in self._patterns.values())
        
        return {
            "total_issuers": total_patterns,
            "total_attempts": total_attempts,
            "total_successful": total_success,
            "overall_success_rate": (total_success / max(total_attempts, 1)) * 100,
            "blacklisted_count": len(self._blacklist),
            "whitelisted_count": len(self._whitelist)
        }


# ========== Main Manager ==========

class BankManager:
    """Main manager combining BIN database and bank patterns."""
    
    def __init__(self, data_dir: Path = None):
        self.bin_db = BINDatabase(data_dir)
        self.patterns = BankPatternManager(data_dir)
    
    def analyze_card(self, card_number: str, use_api: bool = False) -> Dict[str, Any]:
        """
        Full analysis of a card number.
        
        Returns BIN info + bank pattern + recommendations.
        """
        bin_info = self.bin_db.lookup(card_number, use_api=use_api)
        
        if not bin_info:
            return {"error": "Could not analyze card", "card": card_number[:6] + "****"}
        
        result = {
            "bin_info": bin_info.to_dict(),
            "recommendations": []
        }
        
        # Get bank pattern if issuer known
        if bin_info.issuer:
            pattern = self.patterns.get_pattern(bin_info.issuer)
            
            if pattern:
                result["bank_pattern"] = pattern.to_dict()
                
                # Add recommendations
                if pattern.is_blacklisted:
                    result["recommendations"].append({
                        "type": "warning",
                        "message": f"Issuer {bin_info.issuer} is blacklisted: {pattern.blacklist_reason}"
                    })
                
                if self.patterns.should_avoid_now(bin_info.issuer):
                    result["recommendations"].append({
                        "type": "timing",
                        "message": f"Current hour is not optimal for {bin_info.issuer}"
                    })
                
                if pattern.always_3ds:
                    result["recommendations"].append({
                        "type": "3ds",
                        "message": "This issuer always requires 3DS authentication"
                    })
                
                if pattern.success_rate() < 20 and pattern.total_attempts >= 10:
                    result["recommendations"].append({
                        "type": "warning",
                        "message": f"Low success rate ({pattern.success_rate():.1f}%) for this issuer"
                    })
        
        # Country-based recommendations
        if bin_info.country:
            result["recommendations"].append({
                "type": "geo",
                "message": f"Use proxy from {bin_info.country_name or bin_info.country} for best results"
            })
        
        return result
    
    def should_test_card(self, card_number: str) -> Tuple[bool, str]:
        """
        Check if a card should be tested based on bank patterns.
        
        Returns: (should_test, reason)
        """
        bin_info = self.bin_db.lookup(card_number)
        
        if not bin_info:
            return True, "Unknown BIN - proceed with caution"
        
        if bin_info.issuer:
            if self.patterns.is_blacklisted(bin_info.issuer):
                return False, f"Issuer {bin_info.issuer} is blacklisted"
            
            if self.patterns.should_avoid_now(bin_info.issuer):
                return False, f"Current hour is not optimal for {bin_info.issuer}"
        
        return True, "OK"
    
    def get_optimal_config(self, card_number: str) -> Dict[str, Any]:
        """Get optimal test configuration for a card."""
        bin_info = self.bin_db.lookup(card_number)
        
        config = {
            "proxy_country": None,
            "timing": "normal",
            "expect_3ds": False,
            "velocity_limit": 10
        }
        
        if bin_info:
            if bin_info.country:
                config["proxy_country"] = bin_info.country
            
            if bin_info.issuer:
                pattern = self.patterns.get_pattern(bin_info.issuer)
                if pattern:
                    config["expect_3ds"] = pattern.always_3ds
                    config["velocity_limit"] = self.patterns.get_velocity_limit(bin_info.issuer)
                    
                    if pattern.preferred_hours_utc:
                        current = datetime.utcnow().hour
                        if current in pattern.preferred_hours_utc:
                            config["timing"] = "optimal"
                        elif current in pattern.avoid_hours_utc:
                            config["timing"] = "avoid"
        
        return config


# ========== Flask API ==========

try:
    from flask import Blueprint, jsonify, request
    
    bp = Blueprint("card-checker-bank", __name__, url_prefix="/api/card-checker/bank")
    
    _manager: Optional[BankManager] = None
    
    def _get_manager() -> BankManager:
        global _manager
        if _manager is None:
            _manager = BankManager()
        return _manager
    
    @bp.route("/lookup/<card_number>", methods=["GET"])
    def api_lookup(card_number):
        """Look up BIN information."""
        use_api = request.args.get("use_api", "false").lower() == "true"
        manager = _get_manager()
        result = manager.analyze_card(card_number, use_api=use_api)
        return jsonify(result)
    
    @bp.route("/should-test/<card_number>", methods=["GET"])
    def api_should_test(card_number):
        """Check if card should be tested."""
        manager = _get_manager()
        should_test, reason = manager.should_test_card(card_number)
        return jsonify({"should_test": should_test, "reason": reason})
    
    @bp.route("/optimal-config/<card_number>", methods=["GET"])
    def api_optimal_config(card_number):
        """Get optimal test config for card."""
        manager = _get_manager()
        config = manager.get_optimal_config(card_number)
        return jsonify(config)
    
    @bp.route("/patterns/<issuer>", methods=["GET"])
    def api_get_pattern(issuer):
        """Get bank pattern."""
        manager = _get_manager()
        pattern = manager.patterns.get_pattern(issuer)
        if pattern:
            return jsonify(pattern.to_dict())
        return jsonify({"error": "Pattern not found"}), 404
    
    @bp.route("/patterns/<issuer>/record", methods=["POST"])
    def api_record_attempt(issuer):
        """Record a test attempt."""
        data = request.get_json() or {}
        manager = _get_manager()
        manager.patterns.record_attempt(
            issuer=issuer,
            success=data.get("success", False),
            decline_reason=data.get("decline_reason")
        )
        return jsonify({"success": True})
    
    @bp.route("/blacklist", methods=["GET"])
    def api_get_blacklist():
        """Get blacklisted issuers."""
        manager = _get_manager()
        return jsonify({"blacklist": manager.patterns._blacklist})
    
    @bp.route("/blacklist/<issuer>", methods=["POST"])
    def api_add_blacklist(issuer):
        """Add to blacklist."""
        data = request.get_json() or {}
        manager = _get_manager()
        manager.patterns.add_to_blacklist(issuer, data.get("reason", ""))
        return jsonify({"success": True})
    
    @bp.route("/blacklist/<issuer>", methods=["DELETE"])
    def api_remove_blacklist(issuer):
        """Remove from blacklist."""
        manager = _get_manager()
        manager.patterns.remove_from_blacklist(issuer)
        return jsonify({"success": True})
    
    @bp.route("/top-issuers", methods=["GET"])
    def api_top_issuers():
        """Get top performing issuers."""
        limit = int(request.args.get("limit", 10))
        manager = _get_manager()
        return jsonify(manager.patterns.get_top_issuers(limit))
    
    @bp.route("/stats", methods=["GET"])
    def api_stats():
        """Get combined statistics."""
        manager = _get_manager()
        return jsonify({
            "bin_database": manager.bin_db.get_stats(),
            "patterns": manager.patterns.get_stats()
        })

except ImportError:
    bp = None


# ========== Register ==========

def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-card-checker-bank registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass
