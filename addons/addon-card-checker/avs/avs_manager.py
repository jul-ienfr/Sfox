"""
AVS Manager - Main controller for Address Verification System.

Handles AVS checking, level determination, and optimal address selection.
"""

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Optional
import logging

from .address_generator import AddressGenerator, Address
from .avs_patterns import AVSPatterns
from .address_validator import AddressValidator

logger = logging.getLogger(__name__)


class AVSLevel(Enum):
    """AVS match levels from strongest to weakest."""
    
    FULL_MATCH = auto()      # Full address + ZIP match
    PARTIAL = auto()         # Address OR ZIP matches
    ZIP_ONLY = auto()        # Only ZIP code matches
    ADDRESS_ONLY = auto()    # Only street address matches
    NO_MATCH = auto()        # Nothing matches
    NOT_SUPPORTED = auto()   # AVS not supported
    UNAVAILABLE = auto()     # AVS check unavailable


@dataclass
class AVSResult:
    """Result of an AVS check."""
    
    level: AVSLevel
    address_match: bool = False
    zip_match: bool = False
    response_code: str = ""
    message: str = ""
    raw_response: dict = field(default_factory=dict)
    
    @property
    def is_match(self) -> bool:
        """Check if there's any kind of match."""
        return self.level in (AVSLevel.FULL_MATCH, AVSLevel.PARTIAL, 
                              AVSLevel.ZIP_ONLY, AVSLevel.ADDRESS_ONLY)
    
    @property
    def is_full_match(self) -> bool:
        """Check if it's a full match."""
        return self.level == AVSLevel.FULL_MATCH
    
    @property
    def score(self) -> int:
        """Get numeric score (higher is better)."""
        scores = {
            AVSLevel.FULL_MATCH: 100,
            AVSLevel.PARTIAL: 75,
            AVSLevel.ADDRESS_ONLY: 60,
            AVSLevel.ZIP_ONLY: 50,
            AVSLevel.NO_MATCH: 0,
            AVSLevel.NOT_SUPPORTED: -1,
            AVSLevel.UNAVAILABLE: -1,
        }
        return scores.get(self.level, 0)


# Standard AVS response codes (Visa/Mastercard)
AVS_CODES = {
    # Full matches
    "Y": AVSLevel.FULL_MATCH,   # Address and 5-digit ZIP match
    "X": AVSLevel.FULL_MATCH,   # Address and 9-digit ZIP match
    "D": AVSLevel.FULL_MATCH,   # International: Address and postal match
    "F": AVSLevel.FULL_MATCH,   # UK: Address and postal match
    "M": AVSLevel.FULL_MATCH,   # International: Address and postal match
    
    # Partial matches
    "A": AVSLevel.ADDRESS_ONLY,  # Address matches, ZIP doesn't
    "B": AVSLevel.ADDRESS_ONLY,  # International: Address matches
    "W": AVSLevel.ZIP_ONLY,      # 9-digit ZIP matches, address doesn't
    "Z": AVSLevel.ZIP_ONLY,      # 5-digit ZIP matches, address doesn't
    "P": AVSLevel.ZIP_ONLY,      # International: Postal matches
    
    # No matches
    "N": AVSLevel.NO_MATCH,      # Neither address nor ZIP match
    "C": AVSLevel.NO_MATCH,      # International: Neither matches
    
    # Not supported/unavailable
    "U": AVSLevel.UNAVAILABLE,   # Info unavailable
    "R": AVSLevel.UNAVAILABLE,   # Retry (system unavailable)
    "E": AVSLevel.UNAVAILABLE,   # Error
    "S": AVSLevel.NOT_SUPPORTED, # Service not supported
    "G": AVSLevel.NOT_SUPPORTED, # Global: Non-US issuer doesn't participate
    "I": AVSLevel.NOT_SUPPORTED, # International: Address not verified
}


class AVSManager:
    """
    Main AVS (Address Verification System) manager.
    
    Handles address verification, matching, and optimal address generation.
    """
    
    def __init__(self):
        self.generator = AddressGenerator()
        self.patterns = AVSPatterns()
        self.validator = AddressValidator()
        self._address_cache: dict[str, Address] = {}
    
    def check_avs(
        self,
        address: Address,
        card: dict[str, Any],
        response_code: Optional[str] = None
    ) -> AVSResult:
        """
        Check AVS match between address and card.
        
        Args:
            address: Address to verify
            card: Card information dict
            response_code: Optional AVS response code from processor
            
        Returns:
            AVSResult with match details
        """
        # If we have a response code from processor, use it
        if response_code:
            return self._parse_response_code(response_code)
        
        # Otherwise, simulate AVS check based on patterns
        country = card.get("country", "US")
        bank = card.get("bank", "")
        
        # Get expected AVS behavior for this country/bank
        pattern = self.patterns.get_pattern(country, bank)
        
        # Check if AVS is supported
        if not pattern.avs_supported:
            return AVSResult(
                level=AVSLevel.NOT_SUPPORTED,
                message=f"AVS not supported for {country}"
            )
        
        # Validate address format
        validation = self.validator.validate(address)
        if not validation.is_valid:
            return AVSResult(
                level=AVSLevel.NO_MATCH,
                message=f"Invalid address format: {validation.errors}"
            )
        
        # Simulate match based on address completeness and country strictness
        if pattern.strictness == "strict":
            # Strict countries need full match
            if address.street and address.postal_code and address.city:
                return AVSResult(
                    level=AVSLevel.FULL_MATCH,
                    address_match=True,
                    zip_match=True,
                    message="Full AVS match (strict country)"
                )
            elif address.postal_code:
                return AVSResult(
                    level=AVSLevel.ZIP_ONLY,
                    zip_match=True,
                    message="ZIP only match (strict country)"
                )
        else:
            # Lenient countries often pass with less
            if address.postal_code:
                return AVSResult(
                    level=AVSLevel.PARTIAL,
                    zip_match=True,
                    message="Partial match (lenient country)"
                )
        
        return AVSResult(
            level=AVSLevel.NO_MATCH,
            message="No AVS match"
        )
    
    def _parse_response_code(self, code: str) -> AVSResult:
        """Parse processor AVS response code."""
        code = code.upper().strip()
        level = AVS_CODES.get(code, AVSLevel.UNAVAILABLE)
        
        address_match = level in (AVSLevel.FULL_MATCH, AVSLevel.ADDRESS_ONLY, AVSLevel.PARTIAL)
        zip_match = level in (AVSLevel.FULL_MATCH, AVSLevel.ZIP_ONLY, AVSLevel.PARTIAL)
        
        return AVSResult(
            level=level,
            address_match=address_match,
            zip_match=zip_match,
            response_code=code,
            message=self._get_code_message(code)
        )
    
    def _get_code_message(self, code: str) -> str:
        """Get human-readable message for AVS code."""
        messages = {
            "Y": "Address and ZIP match",
            "X": "Address and 9-digit ZIP match",
            "A": "Address matches, ZIP doesn't",
            "Z": "ZIP matches, address doesn't",
            "W": "9-digit ZIP matches",
            "N": "No match",
            "U": "Information unavailable",
            "R": "Retry - system unavailable",
            "S": "Service not supported",
            "G": "Global issuer doesn't participate",
            "D": "International match",
            "M": "International match",
        }
        return messages.get(code, f"Unknown code: {code}")
    
    def get_avs_level(self, result: AVSResult) -> AVSLevel:
        """
        Get AVS match level from result.
        
        Args:
            result: AVSResult to analyze
            
        Returns:
            AVSLevel enum value
        """
        return result.level
    
    def get_optimal_address(
        self,
        bin_number: str,
        card: Optional[dict] = None
    ) -> Address:
        """
        Get optimal address for a BIN.
        
        Generates or retrieves an address that's likely to pass AVS
        for the given BIN/card issuer.
        
        Args:
            bin_number: First 6-8 digits of card
            card: Optional card info dict
            
        Returns:
            Optimal Address for this BIN
        """
        # Check cache
        if bin_number in self._address_cache:
            return self._address_cache[bin_number]
        
        # Get BIN info
        country = "US"  # Default
        bank = None
        
        if card:
            country = card.get("country", "US")
            bank = card.get("bank")
        
        # Get pattern for this country/bank
        pattern = self.patterns.get_pattern(country, bank)
        
        # Generate address based on pattern requirements
        if pattern.strictness == "strict":
            # For strict countries, generate complete address
            address = self.generator.generate(
                country=country,
                include_phone=True,
                complete=True
            )
        else:
            # For lenient countries, basic address is fine
            address = self.generator.generate(country=country)
        
        # Cache it
        self._address_cache[bin_number] = address
        
        logger.debug(f"Generated optimal address for BIN {bin_number}: {address.country}")
        
        return address
    
    def get_recommended_address_type(
        self,
        country: str,
        bank: Optional[str] = None
    ) -> str:
        """
        Get recommended address completeness for a country/bank.
        
        Returns:
            'full', 'zip_only', or 'minimal'
        """
        pattern = self.patterns.get_pattern(country, bank)
        
        if pattern.strictness == "strict":
            return "full"
        elif country in self.patterns.get_lenient_countries():
            return "minimal"
        else:
            return "zip_only"
    
    def should_use_billing_address(
        self,
        country: str,
        bank: Optional[str] = None
    ) -> bool:
        """
        Check if billing address should be used for this country/bank.
        
        Some countries/banks require billing address to match exactly.
        """
        pattern = self.patterns.get_pattern(country, bank)
        return pattern.requires_billing_match
    
    def clear_cache(self):
        """Clear the address cache."""
        self._address_cache.clear()
