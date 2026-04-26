#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Error Codes - Shared payment error detection and classification (50+ codes).

This module provides a centralized, reusable error detection system for all
checkout-related operations. It can be used by:
- checkout_runner.py (core checkout)
- addon-card-checker (card testing)
- Any other module that needs to detect payment errors

Usage:
    from error_codes import ErrorDetector, ErrorCategory
    
    detector = ErrorDetector()
    code, category, confidence = detector.detect(text, html)
    
    if detector.is_retryable(code):
        # retry the operation
"""

import re
import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger("error_codes")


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
    severity: str  # low, medium, high, critical
    retry_allowed: bool
    retry_delay_ms: int = 5000  # suggested delay before retry (default 5s)
    patterns: List[str] = None  # regex patterns to match this error


class ErrorDetector:
    """
    Detect and classify payment errors from page content.
    
    Features:
    - 50+ error codes covering all major payment scenarios
    - Multi-language support (FR, EN, DE, ES, TR)
    - Confidence scoring
    - Retry recommendations
    - Category-based filtering
    """
    
    # 50+ error codes with comprehensive patterns
    ERROR_CODES: Dict[str, ErrorCode] = {
        # ========== SUCCESS ==========
        "SUCCESS": ErrorCode(
            "SUCCESS", ErrorCategory.SUCCESS,
            "Transaction approved", "low", False, 0,
            [
                r"approved", r"success", r"accepted", r"transaction complete",
                r"payment confirmed", r"order confirmed", r"thank you for your",
                r"commande confirmée", r"paiement accepté", r"merci pour votre",
                r"bestellung bestätigt", r"zahlung erfolgreich",
                r"pedido confirmado", r"pago aceptado",
                r"sipariş onaylandı", r"ödeme başarılı"
            ]
        ),
        
        # ========== CARD DECLINED - Generic ==========
        "DECLINED_GENERIC": ErrorCode(
            "DECLINED_GENERIC", ErrorCategory.CARD_DECLINED,
            "Card declined", "medium", True, 5000,
            [
                r"card declined", r"declined", r"not authorized", r"payment failed",
                r"carte refusée", r"paiement refusé", r"transaction refused",
                r"karte abgelehnt", r"zahlung fehlgeschlagen",
                r"tarjeta rechazada", r"pago rechazado",
                r"kart reddedildi", r"ödeme başarısız"
            ]
        ),
        "DECLINED_DO_NOT_HONOR": ErrorCode(
            "DECLINED_DO_NOT_HONOR", ErrorCategory.CARD_DECLINED,
            "Do not honor - bank refused", "high", False, 0,
            [r"do not honor", r"do_not_honor", r"05\s*-?\s*do not", r"code 05"]
        ),
        "DECLINED_PICKUP": ErrorCode(
            "DECLINED_PICKUP", ErrorCategory.CARD_DECLINED,
            "Card pickup requested", "critical", False, 0,
            [r"pick.?up", r"retain card", r"confiscate", r"card retained"]
        ),
        "DECLINED_RESTRICTED": ErrorCode(
            "DECLINED_RESTRICTED", ErrorCategory.CARD_DECLINED,
            "Card restricted", "high", False, 0,
            [r"restricted", r"card restricted", r"not permitted", r"service not allowed"]
        ),
        "DECLINED_CALL_ISSUER": ErrorCode(
            "DECLINED_CALL_ISSUER", ErrorCategory.CARD_DECLINED,
            "Call issuer required", "high", False, 0,
            [r"call issuer", r"refer to issuer", r"contact.*bank", r"appelez.*banque"]
        ),
        
        # ========== INSUFFICIENT FUNDS ==========
        "INSUFFICIENT_FUNDS": ErrorCode(
            "INSUFFICIENT_FUNDS", ErrorCategory.INSUFFICIENT_FUNDS,
            "Insufficient funds", "medium", True, 3600000,  # 1 hour
            [
                r"insufficient funds", r"not enough", r"fonds insuffisants",
                r"solde insuffisant", r"balance too low", r"available balance",
                r"unzureichendes guthaben", r"fondos insuficientes",
                r"yetersiz bakiye"
            ]
        ),
        "CREDIT_EXCEEDED": ErrorCode(
            "CREDIT_EXCEEDED", ErrorCategory.INSUFFICIENT_FUNDS,
            "Credit limit exceeded", "medium", True, 86400000,  # 24 hours
            [r"credit.?limit", r"exceeded", r"over.?limit", r"limite dépassée"]
        ),
        
        # ========== CARD EXPIRED ==========
        "CARD_EXPIRED": ErrorCode(
            "CARD_EXPIRED", ErrorCategory.CARD_EXPIRED,
            "Card expired", "high", False, 0,
            [
                r"expired", r"card has expired", r"expiration date", r"carte expirée",
                r"invalid expiry", r"past expiration", r"abgelaufen",
                r"tarjeta vencida", r"kartın süresi dolmuş"
            ]
        ),
        "CARD_NOT_YET_VALID": ErrorCode(
            "CARD_NOT_YET_VALID", ErrorCategory.CARD_EXPIRED,
            "Card not yet valid", "high", False, 0,
            [r"not yet valid", r"future date", r"not active", r"pas encore valide"]
        ),
        
        # ========== INVALID CARD ==========
        "INVALID_CARD_NUMBER": ErrorCode(
            "INVALID_CARD_NUMBER", ErrorCategory.INVALID_CARD,
            "Invalid card number", "high", False, 0,
            [
                r"invalid card number", r"incorrect card number",
                r"numéro de carte invalide", r"card number is invalid",
                r"check your card number", r"ungültige kartennummer"
            ]
        ),
        "INVALID_CARD": ErrorCode(
            "INVALID_CARD", ErrorCategory.INVALID_CARD,
            "Invalid card", "high", False, 0,
            [r"invalid card", r"carte invalide", r"card not valid", r"unrecognized card"]
        ),
        "CARD_NOT_SUPPORTED": ErrorCode(
            "CARD_NOT_SUPPORTED", ErrorCategory.INVALID_CARD,
            "Card type not supported", "medium", False, 0,
            [
                r"not supported", r"card type not accepted", r"we don't accept",
                r"type de carte non", r"not accepted here"
            ]
        ),
        "CARD_LOST": ErrorCode(
            "CARD_LOST", ErrorCategory.INVALID_CARD,
            "Card reported lost", "critical", False, 0,
            [r"lost card", r"carte perdue", r"reported lost", r"verlorene karte"]
        ),
        "CARD_STOLEN": ErrorCode(
            "CARD_STOLEN", ErrorCategory.INVALID_CARD,
            "Card reported stolen", "critical", False, 0,
            [r"stolen", r"carte volée", r"reported stolen", r"gestohlene karte"]
        ),
        "CARD_INACTIVE": ErrorCode(
            "CARD_INACTIVE", ErrorCategory.INVALID_CARD,
            "Card inactive", "high", False, 0,
            [r"inactive", r"not.?activated", r"carte.?inactive", r"card not activated"]
        ),
        
        # ========== CVV ERRORS ==========
        "CVV_INVALID": ErrorCode(
            "CVV_INVALID", ErrorCategory.CVV_ERROR,
            "Invalid CVV/CVC", "medium", True, 0,
            [
                r"invalid cvv", r"cvv.?incorrect", r"cvc.?invalid", r"security code",
                r"incorrect security", r"cryptogramme", r"cvv2", r"cvc2",
                r"wrong security code"
            ]
        ),
        "CVV_MISMATCH": ErrorCode(
            "CVV_MISMATCH", ErrorCategory.CVV_ERROR,
            "CVV mismatch", "medium", True, 0,
            [r"cvv.?mismatch", r"cvv.?does not match", r"security code mismatch"]
        ),
        
        # ========== AVS ERRORS ==========
        "AVS_MISMATCH": ErrorCode(
            "AVS_MISMATCH", ErrorCategory.AVS_ERROR,
            "Address verification failed", "medium", True, 0,
            [
                r"avs", r"address.?verification", r"address.?mismatch",
                r"billing address", r"adresse.?incorrecte",
                r"postal.?code.?mismatch", r"zip.?code"
            ]
        ),
        "AVS_NOT_AVAILABLE": ErrorCode(
            "AVS_NOT_AVAILABLE", ErrorCategory.AVS_ERROR,
            "AVS not available", "low", True, 0,
            [r"avs.?not available", r"avs.?unavailable", r"avs.?not supported"]
        ),
        
        # ========== FRAUD DETECTION ==========
        "FRAUD_SUSPECTED": ErrorCode(
            "FRAUD_SUSPECTED", ErrorCategory.FRAUD_SUSPECTED,
            "Fraud suspected", "critical", False, 0,
            [
                r"fraud", r"suspicious", r"fraude", r"high risk", r"risk.?score",
                r"betrug", r"sospechoso", r"şüpheli"
            ]
        ),
        "FRAUD_BLOCK": ErrorCode(
            "FRAUD_BLOCK", ErrorCategory.FRAUD_SUSPECTED,
            "Blocked by fraud filter", "critical", False, 0,
            [
                r"blocked by", r"fraud filter", r"security filter", r"risk management",
                r"riskified", r"signifyd", r"sift", r"kount", r"forter"
            ]
        ),
        "FRAUD_VELOCITY": ErrorCode(
            "FRAUD_VELOCITY", ErrorCategory.FRAUD_SUSPECTED,
            "Too many attempts", "high", True, 1800000,  # 30 minutes
            [
                r"too many attempts", r"try again later", r"rate limit", r"velocity",
                r"trop de tentatives", r"réessayez plus tard"
            ]
        ),
        
        # ========== 3D SECURE ==========
        "3DS_REQUIRED": ErrorCode(
            "3DS_REQUIRED", ErrorCategory.THREE_DS_REQUIRED,
            "3D Secure authentication required", "medium", True, 0,
            [
                r"3d.?secure", r"3ds", r"authentication required", r"verify.?your.?card",
                r"verified by visa", r"mastercard.?secure", r"sca.?required",
                r"additional.?verification", r"strong.?customer.?authentication"
            ]
        ),
        "3DS_FAILED": ErrorCode(
            "3DS_FAILED", ErrorCategory.THREE_DS_FAILED,
            "3D Secure authentication failed", "high", True, 60000,
            [
                r"3d.?secure.?failed", r"authentication.?failed", r"sca.?failed",
                r"verification.?failed", r"unable to verify", r"authentification échouée"
            ]
        ),
        "3DS_TIMEOUT": ErrorCode(
            "3DS_TIMEOUT", ErrorCategory.THREE_DS_FAILED,
            "3D Secure timeout", "medium", True, 30000,
            [r"3ds.?timeout", r"authentication.?timeout", r"verification.?expired"]
        ),
        "3DS_CANCELLED": ErrorCode(
            "3DS_CANCELLED", ErrorCategory.THREE_DS_FAILED,
            "3D Secure cancelled by user", "low", True, 0,
            [r"3ds.?cancel", r"authentication.?cancel", r"user.?cancel"]
        ),
        
        # ========== VELOCITY / LIMITS ==========
        "VELOCITY_EXCEEDED": ErrorCode(
            "VELOCITY_EXCEEDED", ErrorCategory.VELOCITY_LIMIT,
            "Transaction velocity exceeded", "high", True, 3600000,
            [r"velocity", r"too many transactions", r"limit reached", r"maximum.?attempts"]
        ),
        "DAILY_LIMIT": ErrorCode(
            "DAILY_LIMIT", ErrorCategory.VELOCITY_LIMIT,
            "Daily limit reached", "medium", True, 86400000,
            [r"daily limit", r"limite journalière", r"24.?hour", r"tageslimit"]
        ),
        "MONTHLY_LIMIT": ErrorCode(
            "MONTHLY_LIMIT", ErrorCategory.VELOCITY_LIMIT,
            "Monthly limit reached", "medium", True, 604800000,  # 7 days
            [r"monthly limit", r"limite mensuelle", r"monatliches limit"]
        ),
        "AMOUNT_LIMIT": ErrorCode(
            "AMOUNT_LIMIT", ErrorCategory.VELOCITY_LIMIT,
            "Amount limit exceeded", "medium", True, 0,
            [r"amount limit", r"transaction.?too.?large", r"maximum.?amount", r"montant.?maximum"]
        ),
        
        # ========== BLOCKED ==========
        "BLOCKED_CARD": ErrorCode(
            "BLOCKED_CARD", ErrorCategory.BLOCKED_CARD,
            "Card blocked", "critical", False, 0,
            [r"card.?blocked", r"carte.?bloquée", r"account.?blocked", r"karte.?gesperrt"]
        ),
        "BLOCKED_BIN": ErrorCode(
            "BLOCKED_BIN", ErrorCategory.BLOCKED_BIN,
            "BIN blocked by merchant", "high", False, 0,
            [r"bin.?blocked", r"issuer.?blocked", r"bank.?not.?accepted"]
        ),
        "BLOCKED_COUNTRY": ErrorCode(
            "BLOCKED_COUNTRY", ErrorCategory.BLOCKED_COUNTRY,
            "Country blocked", "high", False, 0,
            [
                r"country.?not.?supported", r"region.?blocked", r"pays.?non.?accepté",
                r"we.?don't.?ship", r"not.?available.?in.?your.?country"
            ]
        ),
        "BLOCKED_IP": ErrorCode(
            "BLOCKED_IP", ErrorCategory.BLOCKED_COUNTRY,
            "IP address blocked", "high", True, 3600000,
            [r"ip.?blocked", r"access.?denied", r"your.?ip", r"ip.?address.?banned"]
        ),
        
        # ========== NETWORK ERRORS ==========
        "NETWORK_ERROR": ErrorCode(
            "NETWORK_ERROR", ErrorCategory.NETWORK_ERROR,
            "Network error", "low", True, 5000,
            [
                r"network.?error", r"connection.?error", r"erreur.?réseau",
                r"connection.?failed", r"unable.?to.?connect", r"service.?unavailable"
            ]
        ),
        "GATEWAY_ERROR": ErrorCode(
            "GATEWAY_ERROR", ErrorCategory.NETWORK_ERROR,
            "Payment gateway error", "low", True, 10000,
            [r"gateway.?error", r"processor.?error", r"payment.?processor", r"gateway.?unavailable"]
        ),
        "ISSUER_UNAVAILABLE": ErrorCode(
            "ISSUER_UNAVAILABLE", ErrorCategory.NETWORK_ERROR,
            "Issuer unavailable", "low", True, 30000,
            [r"issuer.?unavailable", r"bank.?unavailable", r"try.?again", r"temporarily.?unavailable"]
        ),
        
        # ========== SITE ERRORS ==========
        "SITE_ERROR": ErrorCode(
            "SITE_ERROR", ErrorCategory.SITE_ERROR,
            "Site error", "low", True, 10000,
            [
                r"500", r"internal.?server", r"something.?went.?wrong", r"erreur.?technique",
                r"please.?try.?again.?later", r"oops", r"unexpected.?error"
            ]
        ),
        "CART_EXPIRED": ErrorCode(
            "CART_EXPIRED", ErrorCategory.SITE_ERROR,
            "Cart expired", "low", True, 0,
            [r"cart.?expired", r"session.?expired", r"panier.?expiré", r"basket.?empty"]
        ),
        "OUT_OF_STOCK": ErrorCode(
            "OUT_OF_STOCK", ErrorCategory.SITE_ERROR,
            "Item out of stock", "low", False, 0,
            [r"out.?of.?stock", r"sold.?out", r"rupture", r"no.?longer.?available", r"épuisé"]
        ),
        "PRICE_CHANGED": ErrorCode(
            "PRICE_CHANGED", ErrorCategory.SITE_ERROR,
            "Price changed", "low", True, 0,
            [r"price.?changed", r"prix.?modifié", r"price.?updated"]
        ),
        "INVALID_MERCHANT": ErrorCode(
            "INVALID_MERCHANT", ErrorCategory.SITE_ERROR,
            "Invalid merchant", "low", False, 0,
            [r"invalid.?merchant", r"merchant.?not.?found", r"merchant.?disabled"]
        ),
        "INVALID_AMOUNT": ErrorCode(
            "INVALID_AMOUNT", ErrorCategory.SITE_ERROR,
            "Invalid amount", "low", True, 0,
            [r"invalid.?amount", r"montant.?invalide", r"amount.?must.?be"]
        ),
        "CURRENCY_NOT_SUPPORTED": ErrorCode(
            "CURRENCY_NOT_SUPPORTED", ErrorCategory.SITE_ERROR,
            "Currency not supported", "low", False, 0,
            [r"currency.?not", r"devise.?non", r"währung.?nicht"]
        ),
        
        # ========== TIMEOUT ==========
        "TIMEOUT": ErrorCode(
            "TIMEOUT", ErrorCategory.TIMEOUT,
            "Request timeout", "low", True, 10000,
            [r"timeout", r"timed.?out", r"took.?too.?long", r"request.?expired", r"délai.?dépassé"]
        ),
        
        # ========== CAPTCHA ==========
        "CAPTCHA_REQUIRED": ErrorCode(
            "CAPTCHA_REQUIRED", ErrorCategory.CAPTCHA,
            "Captcha required", "medium", True, 0,
            [
                r"captcha", r"recaptcha", r"hcaptcha", r"verify.?you.?are.?human",
                r"i.?am.?not.?a.?robot", r"challenge", r"turnstile"
            ]
        ),
        "CAPTCHA_FAILED": ErrorCode(
            "CAPTCHA_FAILED", ErrorCategory.CAPTCHA,
            "Captcha failed", "medium", True, 5000,
            [r"captcha.?failed", r"verification.?failed", r"challenge.?failed"]
        ),
        
        # ========== BOT DETECTION ==========
        "BOT_DETECTED": ErrorCode(
            "BOT_DETECTED", ErrorCategory.BOT_DETECTION,
            "Bot detected", "high", True, 60000,
            [
                r"bot.?detected", r"automated", r"browser.?not.?supported",
                r"unusual.?activity", r"activité.?suspecte", r"automated.?traffic"
            ]
        ),
        "BLOCKED_UA": ErrorCode(
            "BLOCKED_UA", ErrorCategory.BOT_DETECTION,
            "User agent blocked", "medium", True, 0,
            [r"user.?agent", r"browser.?blocked", r"unsupported.?browser"]
        ),
        "FINGERPRINT_MISMATCH": ErrorCode(
            "FINGERPRINT_MISMATCH", ErrorCategory.BOT_DETECTION,
            "Fingerprint mismatch detected", "high", True, 30000,
            [r"fingerprint", r"device.?not.?recognized", r"new.?device"]
        ),
        
        # ========== ADDITIONAL CODES ==========
        "DUPLICATE_TRANSACTION": ErrorCode(
            "DUPLICATE_TRANSACTION", ErrorCategory.CARD_DECLINED,
            "Duplicate transaction", "low", True, 60000,
            [r"duplicate", r"already.?processed", r"déjà.?traitée", r"already.?submitted"]
        ),
        "PROCESSING_ERROR": ErrorCode(
            "PROCESSING_ERROR", ErrorCategory.NETWORK_ERROR,
            "Processing error", "low", True, 10000,
            [r"processing.?error", r"erreur.?de.?traitement", r"verarbeitungsfehler"]
        ),
        "AUTHENTICATION_REQUIRED": ErrorCode(
            "AUTHENTICATION_REQUIRED", ErrorCategory.THREE_DS_REQUIRED,
            "Authentication required", "medium", True, 0,
            [r"authentication.?required", r"login.?required", r"sign.?in", r"please.?log.?in"]
        ),
        "ACCOUNT_CLOSED": ErrorCode(
            "ACCOUNT_CLOSED", ErrorCategory.BLOCKED_CARD,
            "Account closed", "critical", False, 0,
            [r"account.?closed", r"compte.?fermé", r"konto.?geschlossen"]
        ),
        "REFUND_ERROR": ErrorCode(
            "REFUND_ERROR", ErrorCategory.SITE_ERROR,
            "Refund error", "low", True, 0,
            [r"refund.?error", r"remboursement.?échoué", r"cannot.?refund"]
        ),
    }
    
    def __init__(self):
        """Initialize error detector with compiled regex patterns."""
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Pre-compile regex patterns for better performance."""
        self._compiled_patterns: Dict[str, List[re.Pattern]] = {}
        for code, error in self.ERROR_CODES.items():
            self._compiled_patterns[code] = [
                re.compile(p, re.IGNORECASE) for p in error.patterns
            ]
    
    def detect(
        self,
        text: str = "",
        html: str = "",
        response_code: str = "",
        xhr_responses: List[str] = None
    ) -> Tuple[str, ErrorCategory, float]:
        """
        Detect error from text, HTML, and other sources.
        
        Args:
            text: Page text content
            html: Raw HTML content
            response_code: HTTP response code or PSP error code
            xhr_responses: List of XHR/Fetch response bodies
            
        Returns:
            Tuple of (error_code, category, confidence)
            Confidence is between 0.0 and 1.0
        """
        # Combine all sources
        combined = f"{text} {html} {response_code}"
        if xhr_responses:
            combined += " " + " ".join(xhr_responses)
        combined = combined.lower()
        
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
        """Count pattern matches for a specific code."""
        patterns = self._compiled_patterns.get(code, [])
        return sum(1 for p in patterns if p.search(text))
    
    def _has_negative_indicators(self, text: str) -> bool:
        """Check for indicators that override success detection."""
        negative = [
            r"error", r"failed", r"declined", r"refused", r"invalid",
            r"cannot", r"unable", r"sorry", r"unfortunately", r"problem"
        ]
        return any(re.search(p, text, re.IGNORECASE) for p in negative)
    
    def get_error_info(self, code: str) -> Optional[ErrorCode]:
        """Get full error code information."""
        return self.ERROR_CODES.get(code)
    
    def is_retryable(self, code: str) -> bool:
        """Check if the error allows retry."""
        error = self.ERROR_CODES.get(code)
        return error.retry_allowed if error else True
    
    def get_retry_delay(self, code: str) -> int:
        """Get suggested retry delay in milliseconds."""
        error = self.ERROR_CODES.get(code)
        return error.retry_delay_ms if error else 5000
    
    def get_severity(self, code: str) -> str:
        """Get error severity level."""
        error = self.ERROR_CODES.get(code)
        return error.severity if error else "unknown"
    
    def list_codes(self, category: Optional[ErrorCategory] = None) -> List[str]:
        """List all error codes, optionally filtered by category."""
        if category:
            return [code for code, error in self.ERROR_CODES.items() 
                    if error.category == category]
        return list(self.ERROR_CODES.keys())
    
    def list_categories(self) -> List[str]:
        """List all error categories."""
        return [cat.value for cat in ErrorCategory]
    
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
            "retryable": sum(1 for e in self.ERROR_CODES.values() if e.retry_allowed),
            "categories": len(ErrorCategory)
        }
    
    def detect_from_psp_code(self, psp_name: str, psp_code: str) -> Tuple[str, ErrorCategory, float]:
        """
        Map PSP-specific error codes to normalized codes.
        
        Args:
            psp_name: Payment processor name (stripe, adyen, paypal, etc.)
            psp_code: PSP-specific error code
            
        Returns:
            Tuple of (normalized_code, category, confidence)
        """
        # PSP code mappings
        psp_mappings = {
            "stripe": {
                "card_declined": "DECLINED_GENERIC",
                "insufficient_funds": "INSUFFICIENT_FUNDS",
                "expired_card": "CARD_EXPIRED",
                "incorrect_cvc": "CVV_INVALID",
                "processing_error": "PROCESSING_ERROR",
                "fraudulent": "FRAUD_SUSPECTED",
            },
            "adyen": {
                "Refused": "DECLINED_GENERIC",
                "Not Enough Balance": "INSUFFICIENT_FUNDS",
                "Expired Card": "CARD_EXPIRED",
                "CVC Declined": "CVV_INVALID",
                "FRAUD": "FRAUD_SUSPECTED",
            },
            "paypal": {
                "INSTRUMENT_DECLINED": "DECLINED_GENERIC",
                "INSUFFICIENT_FUNDS": "INSUFFICIENT_FUNDS",
                "TRANSACTION_REFUSED": "DECLINED_GENERIC",
            }
        }
        
        psp_lower = psp_name.lower()
        if psp_lower in psp_mappings:
            mapping = psp_mappings[psp_lower]
            if psp_code in mapping:
                code = mapping[psp_code]
                error = self.ERROR_CODES.get(code)
                if error:
                    return code, error.category, 0.95
        
        # Fallback to text detection
        return self.detect(psp_code)


# Singleton instance for convenient access
_detector_instance = None

def get_detector() -> ErrorDetector:
    """Get or create the singleton ErrorDetector instance."""
    global _detector_instance
    if _detector_instance is None:
        _detector_instance = ErrorDetector()
    return _detector_instance


# Convenience functions
def detect_error(text: str = "", html: str = "") -> Tuple[str, str, float]:
    """
    Detect error from text/HTML.
    
    Returns: (code, category_value, confidence)
    """
    detector = get_detector()
    code, category, confidence = detector.detect(text, html)
    return code, category.value, confidence

def is_retryable(code: str) -> bool:
    """Check if error code allows retry."""
    return get_detector().is_retryable(code)

def get_retry_delay(code: str) -> int:
    """Get retry delay in milliseconds for error code."""
    return get_detector().get_retry_delay(code)
