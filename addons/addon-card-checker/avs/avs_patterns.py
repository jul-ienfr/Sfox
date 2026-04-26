"""
AVS Patterns - Country and bank-specific AVS behavior patterns.

Different countries and banks have varying levels of AVS strictness.
"""

from dataclasses import dataclass, field
from typing import Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class AVSPattern:
    """AVS pattern for a country/bank combination."""
    
    country: str
    bank: Optional[str] = None
    
    # AVS support level
    avs_supported: bool = True
    
    # Strictness: 'strict', 'moderate', 'lenient'
    strictness: str = "moderate"
    
    # What's required to pass
    requires_zip: bool = True
    requires_address: bool = False
    requires_billing_match: bool = False
    
    # Response code variations
    common_codes: list[str] = field(default_factory=lambda: ["Y", "N", "U"])
    
    # Additional notes
    notes: str = ""


# Strict countries - require full AVS match
STRICT_COUNTRIES = {
    "US",  # United States - very strict
    "CA",  # Canada - strict
    "GB",  # United Kingdom - strict
    "UK",  # UK alias
    "AU",  # Australia - moderately strict
}

# Lenient countries - often don't check AVS
LENIENT_COUNTRIES = {
    # Latin America
    "MX", "BR", "AR", "CL", "CO", "PE", "VE",
    
    # Asia
    "CN", "JP", "KR", "TW", "HK", "SG", "TH", "MY", "ID", "PH", "VN",
    
    # Middle East
    "AE", "SA", "IL", "TR",
    
    # Africa
    "ZA", "NG", "EG", "KE",
    
    # Eastern Europe
    "RU", "UA", "PL", "CZ", "HU", "RO",
}

# Moderate countries - check ZIP at minimum
MODERATE_COUNTRIES = {
    # Western Europe
    "DE", "FR", "ES", "IT", "NL", "BE", "CH", "AT", "SE", "NO", "DK", "FI", "IE",
    
    # Others
    "NZ", "PT",
}

# Bank-specific strictness overrides
BANK_PATTERNS = {
    # US Banks - generally strict
    "chase": AVSPattern(country="US", bank="chase", strictness="strict", 
                        requires_address=True, requires_billing_match=True),
    "bank of america": AVSPattern(country="US", bank="bank of america", strictness="strict",
                                   requires_address=True),
    "wells fargo": AVSPattern(country="US", bank="wells fargo", strictness="strict",
                              requires_address=True),
    "citi": AVSPattern(country="US", bank="citi", strictness="strict"),
    "capital one": AVSPattern(country="US", bank="capital one", strictness="moderate"),
    
    # UK Banks
    "barclays": AVSPattern(country="GB", bank="barclays", strictness="strict",
                           requires_address=True),
    "hsbc": AVSPattern(country="GB", bank="hsbc", strictness="strict"),
    "lloyds": AVSPattern(country="GB", bank="lloyds", strictness="moderate"),
    "natwest": AVSPattern(country="GB", bank="natwest", strictness="moderate"),
    
    # Canadian Banks
    "td": AVSPattern(country="CA", bank="td", strictness="strict"),
    "rbc": AVSPattern(country="CA", bank="rbc", strictness="strict"),
    "bmo": AVSPattern(country="CA", bank="bmo", strictness="moderate"),
    
    # International
    "deutsche bank": AVSPattern(country="DE", bank="deutsche bank", strictness="moderate"),
    "bnp paribas": AVSPattern(country="FR", bank="bnp paribas", strictness="lenient"),
    "santander": AVSPattern(country="ES", bank="santander", strictness="lenient"),
}

# Country-level default patterns
COUNTRY_PATTERNS = {
    "US": AVSPattern(
        country="US",
        strictness="strict",
        requires_zip=True,
        requires_address=True,
        requires_billing_match=True,
        common_codes=["Y", "A", "Z", "N", "U"],
        notes="Full AVS required. Both address and ZIP checked."
    ),
    "CA": AVSPattern(
        country="CA",
        strictness="strict",
        requires_zip=True,
        requires_address=True,
        common_codes=["Y", "A", "Z", "N"],
        notes="Similar to US. Full AVS common."
    ),
    "GB": AVSPattern(
        country="GB",
        strictness="strict",
        requires_zip=True,
        requires_address=True,
        common_codes=["Y", "A", "Z", "N", "F"],
        notes="UK uses postcode heavily. Address may be numeric only."
    ),
    "AU": AVSPattern(
        country="AU",
        strictness="moderate",
        requires_zip=True,
        requires_address=False,
        common_codes=["Y", "Z", "N", "U"],
        notes="Postcode check common. Address less critical."
    ),
    "DE": AVSPattern(
        country="DE",
        strictness="moderate",
        requires_zip=True,
        requires_address=False,
        avs_supported=True,
        common_codes=["D", "M", "N", "U"],
        notes="International AVS codes. ZIP usually sufficient."
    ),
    "FR": AVSPattern(
        country="FR",
        strictness="lenient",
        requires_zip=True,
        requires_address=False,
        common_codes=["D", "M", "G", "U"],
        notes="AVS less common. ZIP match often enough."
    ),
    "BR": AVSPattern(
        country="BR",
        strictness="lenient",
        requires_zip=False,
        requires_address=False,
        avs_supported=False,
        common_codes=["G", "S", "U"],
        notes="AVS generally not supported."
    ),
    "MX": AVSPattern(
        country="MX",
        strictness="lenient",
        requires_zip=False,
        avs_supported=False,
        common_codes=["G", "S"],
        notes="AVS not typically used."
    ),
    "JP": AVSPattern(
        country="JP",
        strictness="lenient",
        requires_zip=False,
        avs_supported=False,
        common_codes=["G", "I", "U"],
        notes="AVS not common in Japan."
    ),
    "CN": AVSPattern(
        country="CN",
        strictness="lenient",
        requires_zip=False,
        avs_supported=False,
        common_codes=["G", "I"],
        notes="AVS not used for Chinese cards."
    ),
}


class AVSPatterns:
    """
    AVS pattern database.
    
    Provides AVS behavior information for different countries and banks.
    """
    
    def __init__(self):
        self._bank_patterns = BANK_PATTERNS.copy()
        self._country_patterns = COUNTRY_PATTERNS.copy()
    
    def get_pattern(
        self,
        country: str,
        bank: Optional[str] = None
    ) -> AVSPattern:
        """
        Get AVS pattern for a country/bank.
        
        Checks bank-specific patterns first, then falls back to country.
        
        Args:
            country: ISO country code
            bank: Optional bank name
            
        Returns:
            AVSPattern with behavior info
        """
        country = country.upper()
        
        # Check bank-specific pattern first
        if bank:
            bank_lower = bank.lower()
            if bank_lower in self._bank_patterns:
                pattern = self._bank_patterns[bank_lower]
                # Make sure country matches or is generic
                if pattern.country == country or pattern.country is None:
                    return pattern
        
        # Fall back to country pattern
        if country in self._country_patterns:
            return self._country_patterns[country]
        
        # Determine default based on country classification
        if country in STRICT_COUNTRIES:
            return AVSPattern(
                country=country,
                strictness="strict",
                requires_zip=True,
                requires_address=True
            )
        elif country in LENIENT_COUNTRIES:
            return AVSPattern(
                country=country,
                strictness="lenient",
                requires_zip=False,
                avs_supported=False
            )
        else:
            # Default moderate pattern
            return AVSPattern(
                country=country,
                strictness="moderate",
                requires_zip=True
            )
    
    def get_strict_countries(self) -> set[str]:
        """
        Get countries with strict AVS requirements.
        
        Returns:
            Set of country codes
        """
        return STRICT_COUNTRIES.copy()
    
    def get_lenient_countries(self) -> set[str]:
        """
        Get countries with lenient/no AVS.
        
        Returns:
            Set of country codes
        """
        return LENIENT_COUNTRIES.copy()
    
    def get_moderate_countries(self) -> set[str]:
        """
        Get countries with moderate AVS requirements.
        
        Returns:
            Set of country codes
        """
        return MODERATE_COUNTRIES.copy()
    
    def is_avs_supported(self, country: str) -> bool:
        """
        Check if AVS is supported in a country.
        
        Args:
            country: ISO country code
            
        Returns:
            True if AVS is supported
        """
        pattern = self.get_pattern(country)
        return pattern.avs_supported
    
    def get_required_fields(self, country: str, bank: Optional[str] = None) -> list[str]:
        """
        Get required address fields for a country/bank.
        
        Args:
            country: ISO country code
            bank: Optional bank name
            
        Returns:
            List of required field names
        """
        pattern = self.get_pattern(country, bank)
        
        fields = []
        if pattern.requires_zip:
            fields.append("postal_code")
        if pattern.requires_address:
            fields.append("street")
            fields.append("city")
        if pattern.requires_billing_match:
            fields.append("billing_match")
        
        return fields
    
    def add_bank_pattern(self, bank: str, pattern: AVSPattern):
        """Add or update a bank-specific pattern."""
        self._bank_patterns[bank.lower()] = pattern
    
    def add_country_pattern(self, country: str, pattern: AVSPattern):
        """Add or update a country pattern."""
        self._country_patterns[country.upper()] = pattern
    
    def get_strictness_level(self, country: str, bank: Optional[str] = None) -> str:
        """
        Get strictness level as string.
        
        Returns:
            'strict', 'moderate', or 'lenient'
        """
        pattern = self.get_pattern(country, bank)
        return pattern.strictness
    
    def should_include_address(self, country: str, bank: Optional[str] = None) -> bool:
        """Check if street address should be included."""
        pattern = self.get_pattern(country, bank)
        return pattern.requires_address or pattern.strictness == "strict"
    
    def get_common_response_codes(self, country: str) -> list[str]:
        """Get common AVS response codes for a country."""
        pattern = self.get_pattern(country)
        return pattern.common_codes
