"""
OTP Parser - Extract OTP codes and verification links from text.
"""

import re
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from enum import Enum


class OTPType(Enum):
    """Types of OTP/verification methods."""
    NUMERIC_4 = "numeric_4"
    NUMERIC_6 = "numeric_6"
    NUMERIC_8 = "numeric_8"
    ALPHANUMERIC = "alphanumeric"
    VERIFICATION_LINK = "verification_link"
    UNKNOWN = "unknown"


@dataclass
class OTPResult:
    """Result of OTP extraction."""
    code: Optional[str]
    otp_type: OTPType
    confidence: float  # 0.0 to 1.0
    raw_match: str
    context: str  # Surrounding text


class OTPParser:
    """
    Parser for extracting OTP codes and verification links from text.
    
    Supports:
    - 4, 6, 8 digit numeric codes
    - Alphanumeric codes
    - Verification/confirmation links
    """
    
    # Common OTP patterns with their types and confidence scores
    PATTERNS = [
        # 6-digit codes (most common)
        (r'\b(?:code|otp|pin|验证码|код)[:\s]*(\d{6})\b', OTPType.NUMERIC_6, 0.95),
        (r'\b(\d{6})\s*(?:is your|est votre|ist Ihr|es tu)\b', OTPType.NUMERIC_6, 0.95),
        (r'(?:verification|confirmation|security)\s*(?:code)?[:\s]*(\d{6})', OTPType.NUMERIC_6, 0.9),
        (r'\b(\d{6})\b(?=.*(?:expire|valid|minute))', OTPType.NUMERIC_6, 0.85),
        
        # 4-digit codes
        (r'\b(?:code|pin|otp)[:\s]*(\d{4})\b', OTPType.NUMERIC_4, 0.9),
        (r'\b(\d{4})\s*(?:is your|est votre)\s*(?:code|pin)', OTPType.NUMERIC_4, 0.9),
        
        # 8-digit codes
        (r'\b(?:code|otp)[:\s]*(\d{8})\b', OTPType.NUMERIC_8, 0.85),
        
        # Alphanumeric codes (e.g., AB12CD)
        (r'\b(?:code|otp)[:\s]*([A-Z0-9]{6,8})\b', OTPType.ALPHANUMERIC, 0.8),
        (r'\b([A-Z]{2}\d{2}[A-Z]{2})\b', OTPType.ALPHANUMERIC, 0.7),
        
        # Generic patterns (lower confidence)
        (r'(?<![0-9])(\d{6})(?![0-9])', OTPType.NUMERIC_6, 0.5),
        (r'(?<![0-9])(\d{4})(?![0-9])', OTPType.NUMERIC_4, 0.4),
    ]
    
    # Link patterns for verification URLs
    LINK_PATTERNS = [
        r'(https?://[^\s<>"]+(?:verify|confirm|activate|validate|auth)[^\s<>"]*)',
        r'(https?://[^\s<>"]+\?(?:[^\s<>"]*token|code|key)[^\s<>"]*)',
        r'(https?://[^\s<>"]+/(?:v|c|a)/[A-Za-z0-9_-]+)',
    ]
    
    # Keywords that indicate OTP context
    OTP_KEYWORDS = [
        'verification', 'verify', 'code', 'otp', 'pin', 'password',
        'confirmation', 'confirm', 'authenticate', 'security',
        'one-time', 'temporary', 'expires', 'valid for',
        'vérification', 'confirmer', 'código', 'verificación',
    ]
    
    def __init__(self):
        """Initialize the OTP parser."""
        self._compiled_patterns = [
            (re.compile(pattern, re.IGNORECASE), otp_type, confidence)
            for pattern, otp_type, confidence in self.PATTERNS
        ]
        self._compiled_link_patterns = [
            re.compile(pattern, re.IGNORECASE) for pattern in self.LINK_PATTERNS
        ]
    
    def extract_code(self, text: str) -> Optional[OTPResult]:
        """
        Extract OTP code from text.
        
        Args:
            text: Text to parse (email body, SMS content, etc.)
            
        Returns:
            OTPResult with the extracted code, or None if no code found.
        """
        if not text:
            return None
        
        # Normalize text
        text_clean = self._normalize_text(text)
        
        # Check for OTP context keywords to boost confidence
        has_otp_context = any(
            keyword in text_clean.lower() for keyword in self.OTP_KEYWORDS
        )
        
        best_result: Optional[OTPResult] = None
        
        for pattern, otp_type, base_confidence in self._compiled_patterns:
            for match in pattern.finditer(text_clean):
                code = match.group(1)
                
                # Skip if it looks like a year, phone number, or other non-OTP
                if self._is_false_positive(code, text_clean, match):
                    continue
                
                # Adjust confidence based on context
                confidence = base_confidence
                if has_otp_context:
                    confidence = min(1.0, confidence + 0.15)
                
                # Get surrounding context
                start = max(0, match.start() - 50)
                end = min(len(text_clean), match.end() + 50)
                context = text_clean[start:end]
                
                result = OTPResult(
                    code=code,
                    otp_type=otp_type,
                    confidence=confidence,
                    raw_match=match.group(0),
                    context=context
                )
                
                # Keep the result with highest confidence
                if best_result is None or result.confidence > best_result.confidence:
                    best_result = result
        
        return best_result
    
    def extract_all_codes(self, text: str) -> List[OTPResult]:
        """
        Extract all possible OTP codes from text.
        
        Args:
            text: Text to parse.
            
        Returns:
            List of OTPResult objects, sorted by confidence (highest first).
        """
        if not text:
            return []
        
        text_clean = self._normalize_text(text)
        results: List[OTPResult] = []
        seen_codes: set = set()
        
        has_otp_context = any(
            keyword in text_clean.lower() for keyword in self.OTP_KEYWORDS
        )
        
        for pattern, otp_type, base_confidence in self._compiled_patterns:
            for match in pattern.finditer(text_clean):
                code = match.group(1)
                
                if code in seen_codes:
                    continue
                
                if self._is_false_positive(code, text_clean, match):
                    continue
                
                seen_codes.add(code)
                
                confidence = base_confidence
                if has_otp_context:
                    confidence = min(1.0, confidence + 0.15)
                
                start = max(0, match.start() - 50)
                end = min(len(text_clean), match.end() + 50)
                context = text_clean[start:end]
                
                results.append(OTPResult(
                    code=code,
                    otp_type=otp_type,
                    confidence=confidence,
                    raw_match=match.group(0),
                    context=context
                ))
        
        return sorted(results, key=lambda r: r.confidence, reverse=True)
    
    def extract_link(self, text: str) -> Optional[str]:
        """
        Extract verification link from text.
        
        Args:
            text: Text to parse.
            
        Returns:
            The verification URL, or None if not found.
        """
        if not text:
            return None
        
        for pattern in self._compiled_link_patterns:
            match = pattern.search(text)
            if match:
                link = match.group(1)
                # Clean up the link
                link = link.rstrip('.,;:!?\'")>')
                return link
        
        return None
    
    def extract_all_links(self, text: str) -> List[str]:
        """
        Extract all verification links from text.
        
        Args:
            text: Text to parse.
            
        Returns:
            List of verification URLs.
        """
        if not text:
            return []
        
        links: List[str] = []
        seen: set = set()
        
        for pattern in self._compiled_link_patterns:
            for match in pattern.finditer(text):
                link = match.group(1).rstrip('.,;:!?\'")>')
                if link not in seen:
                    seen.add(link)
                    links.append(link)
        
        return links
    
    def detect_type(self, text: str) -> OTPType:
        """
        Detect the type of OTP in the text.
        
        Args:
            text: Text to analyze.
            
        Returns:
            The detected OTPType.
        """
        if not text:
            return OTPType.UNKNOWN
        
        # Check for verification links first
        if self.extract_link(text):
            return OTPType.VERIFICATION_LINK
        
        # Try to extract a code
        result = self.extract_code(text)
        if result:
            return result.otp_type
        
        return OTPType.UNKNOWN
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text for parsing."""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove HTML tags if present
        text = re.sub(r'<[^>]+>', ' ', text)
        return text.strip()
    
    def _is_false_positive(self, code: str, text: str, match: re.Match) -> bool:
        """Check if a matched code is likely a false positive."""
        # Check for year patterns (1990-2099)
        if re.match(r'^(19|20)\d{2}$', code):
            return True
        
        # Check for time patterns (e.g., 1234 as 12:34)
        if len(code) == 4 and int(code[:2]) < 24 and int(code[2:]) < 60:
            # Check if surrounded by time context
            context_start = max(0, match.start() - 10)
            context_end = min(len(text), match.end() + 10)
            context = text[context_start:context_end].lower()
            if any(t in context for t in ['am', 'pm', 'hour', 'heure', ':', 'time']):
                return True
        
        # Check for phone number patterns
        if len(code) >= 6:
            context_start = max(0, match.start() - 20)
            context_end = min(len(text), match.end() + 20)
            context = text[context_start:context_end].lower()
            if any(t in context for t in ['phone', 'call', 'tel', 'mobile', 'cell']):
                return True
        
        # Check for price patterns
        if '.' in text[max(0, match.start()-1):match.end()+2] or '$' in text[max(0, match.start()-2):match.start()+1]:
            return True
        
        return False


# Convenience functions
def extract_otp(text: str) -> Optional[str]:
    """
    Quick helper to extract OTP code from text.
    
    Args:
        text: Text to parse.
        
    Returns:
        The OTP code string, or None if not found.
    """
    parser = OTPParser()
    result = parser.extract_code(text)
    return result.code if result else None


def extract_verification_link(text: str) -> Optional[str]:
    """
    Quick helper to extract verification link from text.
    
    Args:
        text: Text to parse.
        
    Returns:
        The verification URL, or None if not found.
    """
    parser = OTPParser()
    return parser.extract_link(text)
