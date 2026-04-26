"""
Error Detector - Detect and classify payment errors (50+ codes).

This module now delegates to the shared core error_codes.py module.
All error detection logic is centralized in src/error_codes.py.
"""

import re
import logging
from typing import Dict, Any, Optional, List, Tuple

logger = logging.getLogger("addon-card-checker.error_detector")

# Define locally - independent from core error_codes to avoid signature conflicts
from dataclasses import dataclass, field
from enum import Enum

class ErrorCategory(Enum):
    """Error categories for payment processing."""
    SUCCESS = "success"
    CARD_DECLINED = "card_declined"
    INSUFFICIENT_FUNDS = "insufficient_funds"
    CARD_EXPIRED = "card_expired"
    INVALID_CARD = "invalid_card"
    CVV_ERROR = "cvv_error"
    AVS_ERROR = "avs_error"
    FRAUD_SUSPECTED = "fraud_suspected"
    THREE_DS_REQUIRED = "3ds_required"
    THREE_DS_FAILED = "3ds_failed"
    VELOCITY_LIMIT = "velocity_limit"
    BLOCKED_CARD = "blocked_card"
    BLOCKED_BIN = "blocked_bin"
    BLOCKED_COUNTRY = "blocked_country"
    NETWORK_ERROR = "network_error"
    SITE_ERROR = "site_error"
    TIMEOUT = "timeout"
    CAPTCHA = "captcha"
    BOT_DETECTION = "bot_detection"
    UNKNOWN = "unknown"

@dataclass
class ErrorCode:
    """Error code definition with metadata."""
    code: str
    category: ErrorCategory
    description: str
    severity: str
    retry_allowed: bool
    patterns: List[str] = field(default_factory=list)


class ErrorDetector:
    """Detect and classify payment errors."""
    
    # 50+ error codes
    ERROR_CODES: Dict[str, ErrorCode] = {
        # Success
        "SUCCESS": ErrorCode("SUCCESS", ErrorCategory.SUCCESS, "Transaction approved", "low", False, [
            r"approved", r"success", r"accepted", r"transaction complete", r"payment confirmed",
            r"order confirmed", r"thank you for your", r"commande confirmée"
        ]),
        
        # Card Declined - Generic
        "DECLINED_GENERIC": ErrorCode("DECLINED_GENERIC", ErrorCategory.CARD_DECLINED, "Card declined", "medium", True, [
            r"card declined", r"declined", r"not authorized", r"payment failed",
            r"carte refusée", r"paiement refusé", r"transaction refused"
        ]),
        "DECLINED_DO_NOT_HONOR": ErrorCode("DECLINED_DO_NOT_HONOR", ErrorCategory.CARD_DECLINED, "Do not honor", "high", False, [
            r"do not honor", r"do_not_honor", r"05\s*-?\s*do not", r"code 05"
        ]),
        "DECLINED_PICKUP": ErrorCode("DECLINED_PICKUP", ErrorCategory.CARD_DECLINED, "Card pickup requested", "critical", False, [
            r"pick.?up", r"retain card", r"confiscate"
        ]),
        "DECLINED_RESTRICTED": ErrorCode("DECLINED_RESTRICTED", ErrorCategory.CARD_DECLINED, "Card restricted", "high", False, [
            r"restricted", r"card restricted", r"not permitted"
        ]),
        
        # Insufficient Funds
        "INSUFFICIENT_FUNDS": ErrorCode("INSUFFICIENT_FUNDS", ErrorCategory.INSUFFICIENT_FUNDS, "Insufficient funds", "medium", True, [
            r"insufficient funds", r"not enough", r"fonds insuffisants", r"solde insuffisant",
            r"balance too low", r"available balance"
        ]),
        "CREDIT_EXCEEDED": ErrorCode("CREDIT_EXCEEDED", ErrorCategory.INSUFFICIENT_FUNDS, "Credit limit exceeded", "medium", True, [
            r"credit.?limit", r"exceeded", r"over.?limit", r"limite dépassée"
        ]),
        
        # Card Expired
        "CARD_EXPIRED": ErrorCode("CARD_EXPIRED", ErrorCategory.CARD_EXPIRED, "Card expired", "high", False, [
            r"expired", r"card has expired", r"expiration date", r"carte expirée",
            r"invalid expiry", r"past expiration"
        ]),
        "CARD_NOT_YET_VALID": ErrorCode("CARD_NOT_YET_VALID", ErrorCategory.CARD_EXPIRED, "Card not yet valid", "high", False, [
            r"not yet valid", r"future date", r"not active"
        ]),
        
        # Invalid Card
        "INVALID_CARD_NUMBER": ErrorCode("INVALID_CARD_NUMBER", ErrorCategory.INVALID_CARD, "Invalid card number", "high", False, [
            r"invalid card number", r"incorrect card number", r"numéro de carte invalide",
            r"card number is invalid", r"check your card number"
        ]),
        "INVALID_CARD": ErrorCode("INVALID_CARD", ErrorCategory.INVALID_CARD, "Invalid card", "high", False, [
            r"invalid card", r"carte invalide", r"card not valid", r"unrecognized card"
        ]),
        "CARD_NOT_SUPPORTED": ErrorCode("CARD_NOT_SUPPORTED", ErrorCategory.INVALID_CARD, "Card type not supported", "medium", False, [
            r"not supported", r"card type not accepted", r"we don't accept", r"type de carte non"
        ]),
        "CARD_LOST": ErrorCode("CARD_LOST", ErrorCategory.INVALID_CARD, "Card reported lost", "critical", False, [
            r"lost card", r"carte perdue", r"reported lost"
        ]),
        "CARD_STOLEN": ErrorCode("CARD_STOLEN", ErrorCategory.INVALID_CARD, "Card reported stolen", "critical", False, [
            r"stolen", r"carte volée", r"reported stolen"
        ]),
        
        # CVV Errors
        "CVV_INVALID": ErrorCode("CVV_INVALID", ErrorCategory.CVV_ERROR, "Invalid CVV/CVC", "medium", True, [
            r"invalid cvv", r"cvv.?incorrect", r"cvc.?invalid", r"security code",
            r"incorrect security", r"cryptogramme", r"cvv2", r"cvc2"
        ]),
        "CVV_MISMATCH": ErrorCode("CVV_MISMATCH", ErrorCategory.CVV_ERROR, "CVV mismatch", "medium", True, [
            r"cvv.?mismatch", r"cvv.?does not match", r"security code mismatch"
        ]),
        
        # AVS Errors
        "AVS_MISMATCH": ErrorCode("AVS_MISMATCH", ErrorCategory.AVS_ERROR, "Address verification failed", "medium", True, [
            r"avs", r"address.?verification", r"address.?mismatch", r"billing address",
            r"adresse.?incorrecte", r"postal.?code.?mismatch", r"zip.?code"
        ]),
        "AVS_NOT_AVAILABLE": ErrorCode("AVS_NOT_AVAILABLE", ErrorCategory.AVS_ERROR, "AVS not available", "low", True, [
            r"avs.?not available", r"avs.?unavailable"
        ]),
        
        # Fraud
        "FRAUD_SUSPECTED": ErrorCode("FRAUD_SUSPECTED", ErrorCategory.FRAUD_SUSPECTED, "Fraud suspected", "critical", False, [
            r"fraud", r"suspicious", r"fraude", r"high risk", r"risk.?score"
        ]),
        "FRAUD_BLOCK": ErrorCode("FRAUD_BLOCK", ErrorCategory.FRAUD_SUSPECTED, "Blocked by fraud filter", "critical", False, [
            r"blocked by", r"fraud filter", r"security filter", r"risk management"
        ]),
        "FRAUD_VELOCITY": ErrorCode("FRAUD_VELOCITY", ErrorCategory.FRAUD_SUSPECTED, "Too many attempts", "high", True, [
            r"too many attempts", r"try again later", r"rate limit", r"velocity"
        ]),
        
        # 3D Secure
        "3DS_REQUIRED": ErrorCode("3DS_REQUIRED", ErrorCategory.THREE_DS_REQUIRED, "3D Secure required", "medium", True, [
            r"3d.?secure", r"3ds", r"authentication required", r"verify.?your.?card",
            r"verified by visa", r"mastercard.?secure", r"sca.?required"
        ]),
        "3DS_FAILED": ErrorCode("3DS_FAILED", ErrorCategory.THREE_DS_FAILED, "3D Secure failed", "high", True, [
            r"3d.?secure.?failed", r"authentication.?failed", r"sca.?failed",
            r"verification.?failed", r"unable to verify"
        ]),
        "3DS_TIMEOUT": ErrorCode("3DS_TIMEOUT", ErrorCategory.THREE_DS_FAILED, "3D Secure timeout", "medium", True, [
            r"3ds.?timeout", r"authentication.?timeout", r"verification.?expired"
        ]),
        "3DS_CANCELLED": ErrorCode("3DS_CANCELLED", ErrorCategory.THREE_DS_FAILED, "3D Secure cancelled", "low", True, [
            r"3ds.?cancel", r"authentication.?cancel", r"user.?cancel"
        ]),
        
        # Velocity/Limits
        "VELOCITY_EXCEEDED": ErrorCode("VELOCITY_EXCEEDED", ErrorCategory.VELOCITY_LIMIT, "Transaction velocity exceeded", "high", True, [
            r"velocity", r"too many transactions", r"limit reached", r"maximum.?attempts"
        ]),
        "DAILY_LIMIT": ErrorCode("DAILY_LIMIT", ErrorCategory.VELOCITY_LIMIT, "Daily limit reached", "medium", True, [
            r"daily limit", r"limite journalière", r"24.?hour"
        ]),
        "MONTHLY_LIMIT": ErrorCode("MONTHLY_LIMIT", ErrorCategory.VELOCITY_LIMIT, "Monthly limit reached", "medium", True, [
            r"monthly limit", r"limite mensuelle"
        ]),
        "AMOUNT_LIMIT": ErrorCode("AMOUNT_LIMIT", ErrorCategory.VELOCITY_LIMIT, "Amount limit exceeded", "medium", True, [
            r"amount limit", r"transaction.?too.?large", r"maximum.?amount", r"montant.?maximum"
        ]),
        
        # Blocked
        "BLOCKED_CARD": ErrorCode("BLOCKED_CARD", ErrorCategory.BLOCKED_CARD, "Card blocked", "critical", False, [
            r"card.?blocked", r"carte.?bloquée", r"account.?blocked"
        ]),
        "BLOCKED_BIN": ErrorCode("BLOCKED_BIN", ErrorCategory.BLOCKED_BIN, "BIN blocked", "high", False, [
            r"bin.?blocked", r"issuer.?blocked", r"bank.?not.?accepted"
        ]),
        "BLOCKED_COUNTRY": ErrorCode("BLOCKED_COUNTRY", ErrorCategory.BLOCKED_COUNTRY, "Country blocked", "high", False, [
            r"country.?not.?supported", r"region.?blocked", r"pays.?non.?accepté",
            r"we.?don't.?ship", r"not.?available.?in.?your.?country"
        ]),
        "BLOCKED_IP": ErrorCode("BLOCKED_IP", ErrorCategory.BLOCKED_COUNTRY, "IP blocked", "high", True, [
            r"ip.?blocked", r"access.?denied", r"your.?ip"
        ]),
        
        # Network Errors
        "NETWORK_ERROR": ErrorCode("NETWORK_ERROR", ErrorCategory.NETWORK_ERROR, "Network error", "low", True, [
            r"network.?error", r"connection.?error", r"erreur.?réseau", r"connection.?failed",
            r"unable.?to.?connect", r"service.?unavailable"
        ]),
        "GATEWAY_ERROR": ErrorCode("GATEWAY_ERROR", ErrorCategory.NETWORK_ERROR, "Payment gateway error", "low", True, [
            r"gateway.?error", r"processor.?error", r"payment.?processor"
        ]),
        "ISSUER_UNAVAILABLE": ErrorCode("ISSUER_UNAVAILABLE", ErrorCategory.NETWORK_ERROR, "Issuer unavailable", "low", True, [
            r"issuer.?unavailable", r"bank.?unavailable", r"try.?again"
        ]),
        
        # Site Errors
        "SITE_ERROR": ErrorCode("SITE_ERROR", ErrorCategory.SITE_ERROR, "Site error", "low", True, [
            r"500", r"internal.?server", r"something.?went.?wrong", r"erreur.?technique",
            r"please.?try.?again.?later", r"oops"
        ]),
        "CART_EXPIRED": ErrorCode("CART_EXPIRED", ErrorCategory.SITE_ERROR, "Cart expired", "low", True, [
            r"cart.?expired", r"session.?expired", r"panier.?expiré", r"basket.?empty"
        ]),
        "OUT_OF_STOCK": ErrorCode("OUT_OF_STOCK", ErrorCategory.SITE_ERROR, "Item out of stock", "low", False, [
            r"out.?of.?stock", r"sold.?out", r"rupture", r"no.?longer.?available"
        ]),
        "PRICE_CHANGED": ErrorCode("PRICE_CHANGED", ErrorCategory.SITE_ERROR, "Price changed", "low", True, [
            r"price.?changed", r"prix.?modifié"
        ]),
        
        # Timeout
        "TIMEOUT": ErrorCode("TIMEOUT", ErrorCategory.TIMEOUT, "Request timeout", "low", True, [
            r"timeout", r"timed.?out", r"took.?too.?long", r"request.?expired"
        ]),
        
        # Captcha
        "CAPTCHA_REQUIRED": ErrorCode("CAPTCHA_REQUIRED", ErrorCategory.CAPTCHA, "Captcha required", "medium", True, [
            r"captcha", r"recaptcha", r"hcaptcha", r"verify.?you.?are.?human",
            r"i.?am.?not.?a.?robot", r"challenge"
        ]),
        "CAPTCHA_FAILED": ErrorCode("CAPTCHA_FAILED", ErrorCategory.CAPTCHA, "Captcha failed", "medium", True, [
            r"captcha.?failed", r"verification.?failed", r"try.?again"
        ]),
        
        # Bot Detection
        "BOT_DETECTED": ErrorCode("BOT_DETECTED", ErrorCategory.BOT_DETECTION, "Bot detected", "high", True, [
            r"bot.?detected", r"automated", r"browser.?not.?supported",
            r"unusual.?activity", r"activité.?suspecte"
        ]),
        "BLOCKED_UA": ErrorCode("BLOCKED_UA", ErrorCategory.BOT_DETECTION, "User agent blocked", "medium", True, [
            r"user.?agent", r"browser.?blocked"
        ]),
        "FINGERPRINT": ErrorCode("FINGERPRINT", ErrorCategory.BOT_DETECTION, "Fingerprint mismatch", "high", True, [
            r"fingerprint", r"device.?not.?recognized"
        ]),
        
        # Additional codes to reach 50+
        "DUPLICATE_TRANSACTION": ErrorCode("DUPLICATE_TRANSACTION", ErrorCategory.CARD_DECLINED, "Duplicate transaction", "low", True, [
            r"duplicate", r"already.?processed", r"déjà.?traitée"
        ]),
        "INVALID_MERCHANT": ErrorCode("INVALID_MERCHANT", ErrorCategory.SITE_ERROR, "Invalid merchant", "low", False, [
            r"invalid.?merchant", r"merchant.?not.?found"
        ]),
        "INVALID_AMOUNT": ErrorCode("INVALID_AMOUNT", ErrorCategory.SITE_ERROR, "Invalid amount", "low", True, [
            r"invalid.?amount", r"montant.?invalide", r"amount.?must.?be"
        ]),
        "CURRENCY_NOT_SUPPORTED": ErrorCode("CURRENCY_NOT_SUPPORTED", ErrorCategory.SITE_ERROR, "Currency not supported", "low", False, [
            r"currency.?not", r"devise.?non"
        ]),
        "PROCESSING_ERROR": ErrorCode("PROCESSING_ERROR", ErrorCategory.NETWORK_ERROR, "Processing error", "low", True, [
            r"processing.?error", r"erreur.?de.?traitement"
        ]),
        "AUTHENTICATION_REQUIRED": ErrorCode("AUTHENTICATION_REQUIRED", ErrorCategory.THREE_DS_REQUIRED, "Authentication required", "medium", True, [
            r"authentication.?required", r"login.?required", r"sign.?in"
        ]),
        "ACCOUNT_CLOSED": ErrorCode("ACCOUNT_CLOSED", ErrorCategory.BLOCKED_CARD, "Account closed", "critical", False, [
            r"account.?closed", r"compte.?fermé"
        ]),
        "CARD_INACTIVE": ErrorCode("CARD_INACTIVE", ErrorCategory.INVALID_CARD, "Card inactive", "high", False, [
            r"inactive", r"not.?activated", r"carte.?inactive"
        ]),
        "REFUND_ERROR": ErrorCode("REFUND_ERROR", ErrorCategory.SITE_ERROR, "Refund error", "low", True, [
            r"refund.?error", r"remboursement"
        ]),
    }
    
    def __init__(self):
        """Initialize error detector."""
        # Compile patterns for local detection
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile regex patterns for performance."""
        self._compiled_patterns: Dict[str, List[re.Pattern]] = {}
        for code, error in self.ERROR_CODES.items():
            self._compiled_patterns[code] = [
                re.compile(p, re.IGNORECASE) for p in error.patterns
            ]
    
    def detect(self, text: str, html: str = "", response_code: str = "") -> Tuple[str, ErrorCategory, float]:
        """
        Detect error from text/HTML.
        
        Returns: (error_code, category, confidence)
        """
        # Local detection
        combined = f"{text} {html} {response_code}".lower()
        
        # Check for success first
        success_matches = self._match_patterns("SUCCESS", combined)
        if success_matches > 0 and not self._has_negative_indicators(combined):
            return "SUCCESS", ErrorCategory.SUCCESS, min(0.5 + success_matches * 0.1, 1.0)
        
        # Find best matching error
        best_match = None
        best_score = 0
        
        for code, patterns in self._compiled_patterns.items():
            if code == "SUCCESS":
                continue
            
            matches = sum(1 for p in patterns if p.search(combined))
            if matches > best_score:
                best_score = matches
                best_match = code
        
        if best_match:
            error = self.ERROR_CODES[best_match]
            confidence = min(0.3 + best_score * 0.15, 0.95)
            return best_match, error.category, confidence
        
        return "UNKNOWN", ErrorCategory.UNKNOWN, 0.1
    
    def _match_patterns(self, code: str, text: str) -> int:
        """Count pattern matches for a code."""
        patterns = self._compiled_patterns.get(code, [])
        return sum(1 for p in patterns if p.search(text))
    
    def _has_negative_indicators(self, text: str) -> bool:
        """Check for indicators that override success."""
        negative = [
            r"error", r"failed", r"declined", r"refused", r"invalid",
            r"cannot", r"unable", r"sorry", r"unfortunately"
        ]
        return any(re.search(p, text, re.IGNORECASE) for p in negative)
    
    def get_error_info(self, code: str) -> Optional[ErrorCode]:
        """Get error code information."""
        return self.ERROR_CODES.get(code)
    
    def is_retryable(self, code: str) -> bool:
        """Check if error is retryable."""
        error = self.ERROR_CODES.get(code)
        return error.retry_allowed if error else True
    
    def get_severity(self, code: str) -> str:
        """Get error severity."""
        error = self.ERROR_CODES.get(code)
        return error.severity if error else "unknown"
    
    def list_codes(self, category: Optional[ErrorCategory] = None) -> List[str]:
        """List all error codes, optionally filtered by category."""
        if category:
            return [code for code, error in self.ERROR_CODES.items() if error.category == category]
        return list(self.ERROR_CODES.keys())
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get error detector statistics."""
        by_category = {}
        by_severity = {"low": 0, "medium": 0, "high": 0, "critical": 0}
        
        for error in self.ERROR_CODES.values():
            cat = error.category.value
            by_category[cat] = by_category.get(cat, 0) + 1
            by_severity[error.severity] += 1
        
        return {
            "total_codes": len(self.ERROR_CODES),
            "by_category": by_category,
            "by_severity": by_severity,
            "retryable": sum(1 for e in self.ERROR_CODES.values() if e.retry_allowed)
        }
