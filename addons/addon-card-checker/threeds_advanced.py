"""
3DS Advanced Module - Phase 17: 3D Secure Advanced.

Features:
- 3DS version detection (1.0, 2.0, 2.1, 2.2)
- Frictionless vs Challenge detection
- Provider identification (Visa, Mastercard, etc.)
- 3DS scoring by BIN
- OTP handling support
- 3DS exemptions detection
- SCA bypass tracking
"""

import json
import logging
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger("addon-card-checker.threeds_advanced")


class ThreeDSVersion(Enum):
    """3D Secure protocol versions."""
    V1_0 = "1.0"
    V2_0 = "2.0"
    V2_1 = "2.1"
    V2_2 = "2.2"
    UNKNOWN = "unknown"


class ThreeDSFlow(Enum):
    """3DS authentication flow types."""
    FRICTIONLESS = "frictionless"  # No user interaction
    CHALLENGE = "challenge"  # User interaction required
    EXEMPTION = "exemption"  # SCA exemption applied
    DECLINE = "decline"  # 3DS declined
    NOT_ENROLLED = "not_enrolled"  # Card not enrolled
    UNKNOWN = "unknown"


class ThreeDSProvider(Enum):
    """3DS provider/program."""
    VERIFIED_BY_VISA = "verified_by_visa"
    MASTERCARD_SECURECODE = "mastercard_securecode"
    MASTERCARD_IDENTITY_CHECK = "mastercard_identity_check"
    AMEX_SAFEKEY = "amex_safekey"
    DISCOVER_PROTECTBUY = "discover_protectbuy"
    JCB_JSECURE = "jcb_jsecure"
    UNKNOWN = "unknown"


class OTPType(Enum):
    """OTP/Challenge types."""
    SMS = "sms"
    EMAIL = "email"
    APP_NOTIFICATION = "app_notification"
    APP_APPROVAL = "app_approval"
    BIOMETRIC = "biometric"
    PASSWORD = "password"
    UNKNOWN = "unknown"


@dataclass
class ThreeDSDetection:
    """3DS detection result."""
    detected: bool
    version: str = "unknown"
    flow: str = "unknown"
    provider: str = "unknown"
    otp_type: str = ""
    exemption_type: str = ""
    challenge_url: str = ""
    iframe_detected: bool = False
    popup_detected: bool = False
    confidence: float = 0.0
    raw_indicators: List[str] = field(default_factory=list)
    timestamp: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BIN3DSProfile:
    """3DS profile for a BIN."""
    bin: str
    bank_name: str = ""
    country: str = ""
    always_3ds: bool = False
    usually_frictionless: bool = False
    usual_version: str = "2.1"
    usual_otp_type: str = "sms"
    success_rate_with_3ds: float = 0.0
    success_rate_without_3ds: float = 0.0
    test_count: int = 0
    notes: str = ""
    last_updated: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SCAExemption:
    """SCA exemption record."""
    type: str  # low_value, tra, recurring, trusted_beneficiary
    applied: bool
    amount_threshold: float = 0
    site_name: str = ""
    success: bool = False
    timestamp: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ThreeDSDetector:
    """Detect 3DS requirements and types."""
    
    # Version detection patterns
    VERSION_PATTERNS = {
        ThreeDSVersion.V2_2: [
            r"3ds2\.2", r"3ds 2\.2", r"3dsecure 2\.2",
            r"emvco 2\.2", r"version.*2\.2"
        ],
        ThreeDSVersion.V2_1: [
            r"3ds2\.1", r"3ds 2\.1", r"3dsecure 2\.1",
            r"emvco 2\.1", r"version.*2\.1"
        ],
        ThreeDSVersion.V2_0: [
            r"3ds2", r"3ds 2\.0", r"3dsecure 2\.0",
            r"3d secure 2", r"emvco 2\.0"
        ],
        ThreeDSVersion.V1_0: [
            r"3dsecure 1", r"3ds 1\.0", r"verified by visa",
            r"securecode", r"payer authentication"
        ],
    }
    
    # Provider patterns
    PROVIDER_PATTERNS = {
        ThreeDSProvider.VERIFIED_BY_VISA: [
            r"verified\s*by\s*visa", r"vbv", r"visa\s*secure"
        ],
        ThreeDSProvider.MASTERCARD_SECURECODE: [
            r"mastercard\s*securecode", r"mc\s*securecode"
        ],
        ThreeDSProvider.MASTERCARD_IDENTITY_CHECK: [
            r"mastercard\s*identity\s*check", r"mc\s*identity"
        ],
        ThreeDSProvider.AMEX_SAFEKEY: [
            r"amex\s*safekey", r"american\s*express\s*safekey"
        ],
        ThreeDSProvider.DISCOVER_PROTECTBUY: [
            r"protectbuy", r"discover\s*protect"
        ],
    }
    
    # Flow detection patterns
    FRICTIONLESS_PATTERNS = [
        r"frictionless", r"no\s*challenge", r"auto.*approved",
        r"seamless", r"risk.*low"
    ]
    
    CHALLENGE_PATTERNS = [
        r"challenge.*required", r"otp", r"one.*time.*password",
        r"enter.*code", r"verify.*identity", r"authentication.*required",
        r"sms.*code", r"email.*code", r"enter.*pin", r"approve.*app"
    ]
    
    # OTP type patterns
    OTP_PATTERNS = {
        OTPType.SMS: [r"sms", r"text\s*message", r"phone.*code", r"mobile.*code"],
        OTPType.EMAIL: [r"email", r"e-mail", r"mail.*code"],
        OTPType.APP_NOTIFICATION: [r"push.*notification", r"app.*notification", r"mobile.*app"],
        OTPType.APP_APPROVAL: [r"approve.*app", r"confirm.*app", r"bank.*app"],
        OTPType.BIOMETRIC: [r"biometric", r"fingerprint", r"face.*id", r"touch.*id"],
        OTPType.PASSWORD: [r"password", r"pin", r"secret.*code"],
    }
    
    # Exemption patterns
    EXEMPTION_PATTERNS = {
        "low_value": [r"low.*value", r"small.*amount", r"under.*30", r"under.*€30"],
        "tra": [r"transaction.*risk", r"tra.*exempt", r"risk.*analysis"],
        "recurring": [r"recurring", r"subscription", r"repeat.*payment"],
        "trusted_beneficiary": [r"trusted", r"whitelisted", r"beneficiary"],
        "merchant_initiated": [r"merchant.*initiated", r"mit"],
    }
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns."""
        self._version_re = {
            v: [re.compile(p, re.IGNORECASE) for p in patterns]
            for v, patterns in self.VERSION_PATTERNS.items()
        }
        self._provider_re = {
            p: [re.compile(pat, re.IGNORECASE) for pat in patterns]
            for p, patterns in self.PROVIDER_PATTERNS.items()
        }
        self._frictionless_re = [re.compile(p, re.IGNORECASE) for p in self.FRICTIONLESS_PATTERNS]
        self._challenge_re = [re.compile(p, re.IGNORECASE) for p in self.CHALLENGE_PATTERNS]
        self._otp_re = {
            t: [re.compile(p, re.IGNORECASE) for p in patterns]
            for t, patterns in self.OTP_PATTERNS.items()
        }
        self._exemption_re = {
            e: [re.compile(p, re.IGNORECASE) for p in patterns]
            for e, patterns in self.EXEMPTION_PATTERNS.items()
        }
    
    def detect(
        self,
        page_content: str,
        url: str = "",
        network_requests: List[str] = None
    ) -> ThreeDSDetection:
        """Detect 3DS from page content."""
        result = ThreeDSDetection(
            detected=False,
            timestamp=datetime.utcnow().isoformat() + "Z"
        )
        
        content = (page_content or "").lower()
        url_lower = (url or "").lower()
        indicators = []
        
        # Check for 3DS iframe
        if "3dsecure" in content or "acs" in url_lower or "pareq" in content:
            result.detected = True
            result.iframe_detected = "iframe" in content
            indicators.append("3ds_keywords_found")
        
        # Detect version
        for version, patterns in self._version_re.items():
            for pattern in patterns:
                if pattern.search(content) or (url and pattern.search(url)):
                    result.version = version.value
                    indicators.append(f"version_{version.value}")
                    result.detected = True
                    break
            if result.version != "unknown":
                break
        
        # Detect provider
        for provider, patterns in self._provider_re.items():
            for pattern in patterns:
                if pattern.search(content):
                    result.provider = provider.value
                    indicators.append(f"provider_{provider.value}")
                    result.detected = True
                    break
            if result.provider != "unknown":
                break
        
        # Detect flow type
        for pattern in self._frictionless_re:
            if pattern.search(content):
                result.flow = ThreeDSFlow.FRICTIONLESS.value
                indicators.append("frictionless_detected")
                break
        
        if result.flow == "unknown":
            for pattern in self._challenge_re:
                if pattern.search(content):
                    result.flow = ThreeDSFlow.CHALLENGE.value
                    indicators.append("challenge_detected")
                    break
        
        # Detect OTP type
        for otp_type, patterns in self._otp_re.items():
            for pattern in patterns:
                if pattern.search(content):
                    result.otp_type = otp_type.value
                    indicators.append(f"otp_{otp_type.value}")
                    break
            if result.otp_type:
                break
        
        # Detect exemptions
        for exemption, patterns in self._exemption_re.items():
            for pattern in patterns:
                if pattern.search(content):
                    result.exemption_type = exemption
                    indicators.append(f"exemption_{exemption}")
                    break
        
        # Calculate confidence
        result.raw_indicators = indicators
        result.confidence = min(100, len(indicators) * 20)
        
        return result


class BIN3DSDatabase:
    """Database of 3DS profiles by BIN."""
    
    # Known high-3DS BINs (banks that always require 3DS)
    HIGH_3DS_BINS = {
        # European banks (PSD2/SCA)
        "400000": {"bank": "Test Bank", "country": "EU", "always_3ds": True},
        # Add more known BINs
    }
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.db_file = self.data_dir / "bin_3ds_profiles.json"
        self._profiles: Dict[str, BIN3DSProfile] = {}
        self._load()
    
    def _load(self):
        """Load profiles."""
        # Load known BINs
        for bin6, info in self.HIGH_3DS_BINS.items():
            self._profiles[bin6] = BIN3DSProfile(
                bin=bin6,
                bank_name=info.get("bank", ""),
                country=info.get("country", ""),
                always_3ds=info.get("always_3ds", False)
            )
        
        # Load saved profiles
        if self.db_file.exists():
            try:
                with open(self.db_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for bin6, profile in data.items():
                        self._profiles[bin6] = BIN3DSProfile(**profile)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        """Save profiles."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.db_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._profiles.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def get_profile(self, bin6: str) -> Optional[BIN3DSProfile]:
        """Get 3DS profile for a BIN."""
        return self._profiles.get(bin6)
    
    def update_profile(self, bin6: str, profile: BIN3DSProfile):
        """Update profile."""
        profile.last_updated = datetime.utcnow().isoformat() + "Z"
        self._profiles[bin6] = profile
        self._save()
    
    def record_3ds_result(self, bin6: str, had_3ds: bool, success: bool):
        """Record a 3DS result for a BIN."""
        if bin6 not in self._profiles:
            self._profiles[bin6] = BIN3DSProfile(bin=bin6)
        
        profile = self._profiles[bin6]
        profile.test_count += 1
        
        # Update success rates with exponential moving average
        alpha = 0.1
        if had_3ds:
            profile.success_rate_with_3ds = alpha * (100 if success else 0) + (1 - alpha) * profile.success_rate_with_3ds
        else:
            profile.success_rate_without_3ds = alpha * (100 if success else 0) + (1 - alpha) * profile.success_rate_without_3ds
        
        profile.last_updated = datetime.utcnow().isoformat() + "Z"
        self._save()
    
    def is_always_3ds(self, bin6: str) -> bool:
        """Check if BIN always requires 3DS."""
        profile = self._profiles.get(bin6)
        return profile.always_3ds if profile else False
    
    def get_3ds_score(self, bin6: str) -> float:
        """Get 3DS likelihood score (0-100)."""
        profile = self._profiles.get(bin6)
        if not profile:
            return 50.0  # Unknown
        
        if profile.always_3ds:
            return 100.0
        
        if profile.test_count < 5:
            return 50.0
        
        # Based on historical data
        # Higher success with 3DS means 3DS is usually triggered
        if profile.success_rate_with_3ds > profile.success_rate_without_3ds:
            return min(90, 50 + profile.success_rate_with_3ds * 0.4)
        
        return max(10, 50 - (profile.success_rate_without_3ds - profile.success_rate_with_3ds) * 0.3)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get 3DS statistics."""
        profiles = list(self._profiles.values())
        tested = [p for p in profiles if p.test_count > 0]
        
        return {
            "total_bins": len(profiles),
            "tested_bins": len(tested),
            "always_3ds_bins": sum(1 for p in profiles if p.always_3ds),
            "usually_frictionless": sum(1 for p in profiles if p.usually_frictionless),
            "avg_success_with_3ds": sum(p.success_rate_with_3ds for p in tested) / max(len(tested), 1),
            "avg_success_without_3ds": sum(p.success_rate_without_3ds for p in tested) / max(len(tested), 1),
            "by_country": self._count_by_country(profiles)
        }
    
    def _count_by_country(self, profiles: List[BIN3DSProfile]) -> Dict[str, int]:
        counts = defaultdict(int)
        for p in profiles:
            counts[p.country or "unknown"] += 1
        return dict(counts)


class ThreeDSAdvancedManager:
    """Advanced 3DS management."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.history_file = self.data_dir / "threeds_history.json"
        
        self.detector = ThreeDSDetector()
        self.bin_db = BIN3DSDatabase(data_dir)
        self._history: List[Dict] = []
        self._load_history()
    
    def _load_history(self):
        """Load 3DS history."""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    self._history = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save_history(self):
        """Save 3DS history."""
        try:
            # Keep last 1000
            self._history = self._history[-1000:]
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self._history, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def detect_3ds(self, page_content: str, url: str = "") -> ThreeDSDetection:
        """Detect 3DS on a page."""
        return self.detector.detect(page_content, url)
    
    def predict_3ds(self, card_number: str, site_name: str = None) -> Dict[str, Any]:
        """Predict 3DS likelihood for a card/site combination."""
        bin6 = card_number[:6]
        
        profile = self.bin_db.get_profile(bin6)
        bin_score = self.bin_db.get_3ds_score(bin6)
        
        # Site-specific adjustments
        site_adjustment = 0
        if site_name:
            # Check history for this site
            site_history = [h for h in self._history if h.get("site") == site_name]
            if site_history:
                had_3ds_count = sum(1 for h in site_history if h.get("had_3ds"))
                site_adjustment = (had_3ds_count / len(site_history) - 0.5) * 20
        
        final_score = min(100, max(0, bin_score + site_adjustment))
        
        return {
            "bin": bin6,
            "likelihood_score": final_score,
            "likelihood": "high" if final_score > 70 else "medium" if final_score > 30 else "low",
            "always_3ds": profile.always_3ds if profile else False,
            "usually_frictionless": profile.usually_frictionless if profile else False,
            "expected_version": profile.usual_version if profile else "2.1",
            "expected_otp": profile.usual_otp_type if profile else "unknown",
            "recommendation": self._get_recommendation(final_score, profile)
        }
    
    def _get_recommendation(self, score: float, profile: Optional[BIN3DSProfile]) -> str:
        """Get recommendation based on 3DS prediction."""
        if score > 80:
            if profile and profile.usually_frictionless:
                return "3DS likely but often frictionless - should pass without user interaction"
            return "3DS very likely - prepare for OTP challenge"
        elif score > 50:
            return "3DS possible - be ready for challenge"
        else:
            return "3DS unlikely - should pass directly"
    
    def record_3ds_event(
        self,
        card_number: str,
        site_name: str,
        detection: ThreeDSDetection,
        success: bool
    ):
        """Record a 3DS event."""
        bin6 = card_number[:6]
        
        event = {
            "bin": bin6,
            "site": site_name,
            "had_3ds": detection.detected,
            "version": detection.version,
            "flow": detection.flow,
            "otp_type": detection.otp_type,
            "success": success,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        self._history.append(event)
        
        # Update BIN profile
        self.bin_db.record_3ds_result(bin6, detection.detected, success)
        
        self._save_history()
    
    def get_cards_by_3ds(self, cards: List[Dict], require_3ds: bool = None) -> List[Dict]:
        """Filter cards by 3DS likelihood."""
        result = []
        
        for card in cards:
            card_number = card.get("number", "")
            if len(card_number) < 6:
                continue
            
            prediction = self.predict_3ds(card_number)
            
            if require_3ds is None:
                result.append({**card, "_3ds_prediction": prediction})
            elif require_3ds and prediction["likelihood_score"] > 50:
                result.append({**card, "_3ds_prediction": prediction})
            elif not require_3ds and prediction["likelihood_score"] <= 50:
                result.append({**card, "_3ds_prediction": prediction})
        
        return result
    
    def get_3ds_free_cards(self, cards: List[Dict]) -> List[Dict]:
        """Get cards likely to pass without 3DS."""
        return self.get_cards_by_3ds(cards, require_3ds=False)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get 3DS statistics."""
        if not self._history:
            return {
                "total_events": 0,
                "with_3ds": 0,
                "frictionless": 0,
                "challenge": 0,
                "success_with_3ds": 0,
                "success_without_3ds": 0
            }
        
        total = len(self._history)
        with_3ds = sum(1 for h in self._history if h.get("had_3ds"))
        frictionless = sum(1 for h in self._history if h.get("flow") == "frictionless")
        challenge = sum(1 for h in self._history if h.get("flow") == "challenge")
        
        success_with = sum(1 for h in self._history if h.get("had_3ds") and h.get("success"))
        success_without = sum(1 for h in self._history if not h.get("had_3ds") and h.get("success"))
        
        return {
            "total_events": total,
            "with_3ds": with_3ds,
            "without_3ds": total - with_3ds,
            "frictionless": frictionless,
            "challenge": challenge,
            "success_rate_with_3ds": (success_with / max(with_3ds, 1)) * 100,
            "success_rate_without_3ds": (success_without / max(total - with_3ds, 1)) * 100,
            "by_version": self._count_by(self._history, "version"),
            "by_otp_type": self._count_by(self._history, "otp_type"),
            "bin_db": self.bin_db.get_statistics()
        }
    
    def _count_by(self, history: List[Dict], field: str) -> Dict[str, int]:
        counts = defaultdict(int)
        for h in history:
            val = h.get(field) or "unknown"
            counts[val] += 1
        return dict(counts)
    
    def should_skip_3ds_card(self, card_number: str) -> Tuple[bool, str]:
        """Check if we should skip a card due to 3DS."""
        if not self.config.get("skip_3ds_cards", False):
            return False, ""
        
        prediction = self.predict_3ds(card_number)
        
        if prediction["always_3ds"]:
            return True, "Card BIN always requires 3DS"
        
        if prediction["likelihood_score"] > self.config.get("3ds_skip_threshold", 80):
            return True, f"3DS likelihood too high ({prediction['likelihood_score']}%)"
        
        return False, ""


# Export
__all__ = [
    'ThreeDSVersion',
    'ThreeDSFlow',
    'ThreeDSProvider',
    'OTPType',
    'ThreeDSDetection',
    'BIN3DSProfile',
    'SCAExemption',
    'ThreeDSDetector',
    'BIN3DSDatabase',
    'ThreeDSAdvancedManager'
]
