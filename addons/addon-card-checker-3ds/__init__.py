"""
addon-card-checker-3ds - 3D Secure Handling Module
===================================================
Complete 3D Secure detection and handling for Card Checker.

Features:
- 3DS 1.0/2.0/2.1/2.2 detection
- Challenge handling (OTP SMS, email, app)
- Frictionless vs challenge detection
- SCA exemptions management
- Stats per BIN
"""

import re
import logging
import threading
from typing import Dict, Any, Optional, List, Tuple, Callable
from enum import Enum
from dataclasses import dataclass

# Utilisation des utilitaires communs
from addons.common import setup_logger

__version__ = "1.0.0"
logger = setup_logger("addon-card-checker-3ds")


class ThreeDSVersion(Enum):
    """3D Secure versions."""
    V1_0 = "1.0"
    V2_0 = "2.0"
    V2_1 = "2.1"
    V2_2 = "2.2"
    UNKNOWN = "unknown"


class ChallengeType(Enum):
    """Types of 3DS challenges."""
    OTP_SMS = "otp_sms"
    OTP_EMAIL = "otp_email"
    OTP_APP = "otp_app"
    BIOMETRIC = "biometric"
    PASSWORD = "password"
    PUSH_NOTIFICATION = "push_notification"
    DECOUPLED = "decoupled"
    UNKNOWN = "unknown"


class ThreeDSResult(Enum):
    """3DS authentication results."""
    SUCCESS = "success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"
    NOT_ENROLLED = "not_enrolled"
    FRICTIONLESS = "frictionless"
    CHALLENGE_REQUIRED = "challenge_required"
    EXEMPTED = "exempted"


@dataclass
class ThreeDSInfo:
    """Information about 3DS on a transaction."""
    detected: bool = False
    version: ThreeDSVersion = ThreeDSVersion.UNKNOWN
    challenge_type: Optional[ChallengeType] = None
    result: Optional[ThreeDSResult] = None
    provider: str = ""  # verified_by_visa, mastercard_secure, etc.
    iframe_url: str = ""
    is_frictionless: bool = False
    exemption_applied: str = ""
    eci: str = ""  # Electronic Commerce Indicator
    cavv: str = ""  # Cardholder Authentication Verification Value


class ThreeDSDetector:
    """Detect 3D Secure requirements and type."""
    
    # Detection patterns
    PATTERNS = {
        "3ds_general": [
            r"3d.?secure", r"3ds", r"verified.?by.?visa", r"mastercard.?secure",
            r"securecard", r"j-?secure", r"safekey", r"protectbuy",
            r"authentication.?required", r"verify.?your.?card"
        ],
        "challenge": [
            r"enter.?code", r"one.?time.?password", r"otp", r"sms.?code",
            r"verification.?code", r"security.?code.?sent", r"code.?received",
            r"authenticate", r"confirm.?identity"
        ],
        "frictionless": [
            r"frictionless", r"no.?additional.?authentication", r"authentication.?successful"
        ],
        "iframe": [
            r"acs", r"pareq", r"pares", r"creq", r"cres", r"threedsmethod"
        ]
    }
    
    PROVIDER_PATTERNS = {
        "verified_by_visa": [r"verified.?by.?visa", r"vbv", r"visa.?secure"],
        "mastercard_secure": [r"mastercard.?(secure|id.?check)", r"securecode"],
        "amex_safekey": [r"safekey", r"american.?express.?safe"],
        "discover_protectbuy": [r"protectbuy", r"discover.?protect"],
        "jcb_jsecure": [r"j-?secure", r"jcb.?secure"]
    }
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns."""
        self._compiled = {}
        for category, patterns in self.PATTERNS.items():
            self._compiled[category] = [re.compile(p, re.IGNORECASE) for p in patterns]
        
        self._provider_compiled = {}
        for provider, patterns in self.PROVIDER_PATTERNS.items():
            self._provider_compiled[provider] = [re.compile(p, re.IGNORECASE) for p in patterns]
    
    def detect(self, page_content: str, page_url: str = "", html: str = "") -> ThreeDSInfo:
        """
        Detect 3DS from page content.
        
        Args:
            page_content: Visible text content
            page_url: Current page URL
            html: Raw HTML
        
        Returns:
            ThreeDSInfo with detection results
        """
        combined = f"{page_content} {page_url} {html}".lower()
        info = ThreeDSInfo()
        
        # Check for 3DS indicators
        if self._matches_category("3ds_general", combined):
            info.detected = True
            
            # Detect version
            info.version = self._detect_version(combined)
            
            # Detect provider
            info.provider = self._detect_provider(combined)
            
            # Check if frictionless
            if self._matches_category("frictionless", combined):
                info.is_frictionless = True
                info.result = ThreeDSResult.FRICTIONLESS
            elif self._matches_category("challenge", combined):
                info.result = ThreeDSResult.CHALLENGE_REQUIRED
                info.challenge_type = self._detect_challenge_type(combined)
            
            # Detect iframe
            if self._matches_category("iframe", combined):
                info.iframe_url = self._extract_iframe_url(html)
        
        return info
    
    def _matches_category(self, category: str, text: str) -> bool:
        """Check if text matches any pattern in category."""
        patterns = self._compiled.get(category, [])
        return any(p.search(text) for p in patterns)
    
    def _detect_version(self, text: str) -> ThreeDSVersion:
        """Detect 3DS version from text."""
        if re.search(r"3ds\s*2\.2|3d\s*secure\s*2\.2", text, re.IGNORECASE):
            return ThreeDSVersion.V2_2
        elif re.search(r"3ds\s*2\.1|3d\s*secure\s*2\.1", text, re.IGNORECASE):
            return ThreeDSVersion.V2_1
        elif re.search(r"3ds\s*2\.?0?|3d\s*secure\s*2", text, re.IGNORECASE):
            return ThreeDSVersion.V2_0
        elif re.search(r"3ds\s*1|3d\s*secure\s*1", text, re.IGNORECASE):
            return ThreeDSVersion.V1_0
        return ThreeDSVersion.UNKNOWN
    
    def _detect_provider(self, text: str) -> str:
        """Detect 3DS provider."""
        for provider, patterns in self._provider_compiled.items():
            if any(p.search(text) for p in patterns):
                return provider
        return ""
    
    def _detect_challenge_type(self, text: str) -> ChallengeType:
        """Detect the type of challenge."""
        if re.search(r"sms|text.?message|mobile.?phone", text, re.IGNORECASE):
            return ChallengeType.OTP_SMS
        elif re.search(r"email|e-?mail", text, re.IGNORECASE):
            return ChallengeType.OTP_EMAIL
        elif re.search(r"app|application|bank.?app", text, re.IGNORECASE):
            return ChallengeType.OTP_APP
        elif re.search(r"biometric|fingerprint|face.?id", text, re.IGNORECASE):
            return ChallengeType.BIOMETRIC
        elif re.search(r"password|pin|secret", text, re.IGNORECASE):
            return ChallengeType.PASSWORD
        elif re.search(r"push|notification", text, re.IGNORECASE):
            return ChallengeType.PUSH_NOTIFICATION
        return ChallengeType.UNKNOWN
    
    def _extract_iframe_url(self, html: str) -> str:
        """Extract 3DS iframe URL from HTML."""
        match = re.search(r'<iframe[^>]+src=["\']([^"\']*(?:acs|3ds|threedsmethod)[^"\']*)["\']', html, re.IGNORECASE)
        if match:
            return match.group(1)
        return ""


class ExemptionHandler:
    """Handle SCA exemptions for 3DS."""
    
    class ExemptionType(Enum):
        LOW_VALUE = "low_value"  # < 30 EUR
        TRUSTED_BENEFICIARY = "trusted_beneficiary"
        RECURRING = "recurring"
        CORPORATE = "corporate"
        TRA = "transaction_risk_analysis"  # Merchant TRA
        SCA_DELEGATION = "sca_delegation"
        OUT_OF_SCOPE = "out_of_scope"  # One-leg, MOTO
        NONE = "none"
    
    # Thresholds by currency
    LOW_VALUE_THRESHOLDS = {
        "EUR": 30,
        "GBP": 25,
        "USD": 35,
        "CHF": 30
    }
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self.exemptions_enabled = self.config.get("exemptions_enabled", True)
    
    def check_eligible_exemptions(
        self,
        amount: float,
        currency: str,
        is_recurring: bool = False,
        is_corporate: bool = False,
        merchant_tra_enabled: bool = False,
        is_trusted: bool = False
    ) -> List['ExemptionHandler.ExemptionType']:
        """
        Check which exemptions are eligible for this transaction.
        
        Returns list of eligible exemption types.
        """
        if not self.exemptions_enabled:
            return []
        
        eligible = []
        
        # Low value
        threshold = self.LOW_VALUE_THRESHOLDS.get(currency.upper(), 30)
        if amount < threshold:
            eligible.append(self.ExemptionType.LOW_VALUE)
        
        # Recurring
        if is_recurring:
            eligible.append(self.ExemptionType.RECURRING)
        
        # Corporate card
        if is_corporate:
            eligible.append(self.ExemptionType.CORPORATE)
        
        # Trusted beneficiary
        if is_trusted:
            eligible.append(self.ExemptionType.TRUSTED_BENEFICIARY)
        
        # Merchant TRA
        if merchant_tra_enabled:
            eligible.append(self.ExemptionType.TRA)
        
        return eligible
    
    def recommend_exemption(
        self,
        amount: float,
        currency: str,
        eligible: List['ExemptionHandler.ExemptionType']
    ) -> 'ExemptionHandler.ExemptionType':
        """Recommend the best exemption to use."""
        if not eligible:
            return self.ExemptionType.NONE
        
        # Priority order
        priority = [
            self.ExemptionType.LOW_VALUE,
            self.ExemptionType.TRUSTED_BENEFICIARY,
            self.ExemptionType.RECURRING,
            self.ExemptionType.TRA,
            self.ExemptionType.CORPORATE
        ]
        
        for exemption in priority:
            if exemption in eligible:
                return exemption
        
        return eligible[0]


class ThreeDSStats:
    """Track 3DS statistics per BIN."""
    
    def __init__(self):
        self._stats: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def record(self, bin_prefix: str, info: ThreeDSInfo, result: ThreeDSResult):
        """Record a 3DS result for a BIN."""
        with self._lock:
            if bin_prefix not in self._stats:
                self._stats[bin_prefix] = {
                    "total": 0,
                    "requires_3ds": 0,
                    "frictionless": 0,
                    "challenge": 0,
                    "success": 0,
                    "failed": 0,
                    "versions": {},
                    "challenge_types": {}
                }

            stats = self._stats[bin_prefix]
            stats["total"] += 1

            if info.detected:
                stats["requires_3ds"] += 1

                if info.is_frictionless:
                    stats["frictionless"] += 1
                else:
                    stats["challenge"] += 1

                # Track version
                version = info.version.value
                stats["versions"][version] = stats["versions"].get(version, 0) + 1

                # Track challenge type
                if info.challenge_type:
                    ctype = info.challenge_type.value
                    stats["challenge_types"][ctype] = stats["challenge_types"].get(ctype, 0) + 1

            # Track result
            if result == ThreeDSResult.SUCCESS:
                stats["success"] += 1
            elif result == ThreeDSResult.FAILED:
                stats["failed"] += 1
    
    def get_stats(self, bin_prefix: Optional[str] = None) -> Dict[str, Any]:
        """Get statistics for a BIN or all BINs."""
        with self._lock:
            if bin_prefix:
                return dict(self._stats.get(bin_prefix, {}))
            return dict(self._stats)

    def get_3ds_rate(self, bin_prefix: str) -> float:
        """Get 3DS requirement rate for a BIN."""
        with self._lock:
            stats = self._stats.get(bin_prefix, {})
            total = stats.get("total", 0)
            if total == 0:
                return 0.0
            return (stats.get("requires_3ds", 0) / total) * 100

    def get_frictionless_rate(self, bin_prefix: str) -> float:
        """Get frictionless rate for a BIN."""
        with self._lock:
            stats = self._stats.get(bin_prefix, {})
            requires = stats.get("requires_3ds", 0)
            if requires == 0:
                return 0.0
            return (stats.get("frictionless", 0) / requires) * 100


# Main module instance
detector = ThreeDSDetector()
exemption_handler = ExemptionHandler()
stats = ThreeDSStats()


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info(f"addon-card-checker-3ds v{__version__} registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass


__all__ = [
    'ThreeDSDetector',
    'ExemptionHandler', 
    'ThreeDSStats',
    'ThreeDSInfo',
    'ThreeDSVersion',
    'ChallengeType',
    'ThreeDSResult',
    'detector',
    'exemption_handler',
    'stats',
    'register'
]
