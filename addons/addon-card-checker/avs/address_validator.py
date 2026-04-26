"""
Address Validator - Validate and normalize addresses.

Provides validation, normalization, and comparison of addresses.
"""

from dataclasses import dataclass, field
from typing import Optional
import re
import logging

from .address_generator import Address

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of address validation."""
    
    is_valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    normalized: Optional[Address] = None
    
    def add_error(self, error: str):
        """Add an error and mark as invalid."""
        self.errors.append(error)
        self.is_valid = False
    
    def add_warning(self, warning: str):
        """Add a warning (doesn't affect validity)."""
        self.warnings.append(warning)


# Postal code patterns by country
POSTAL_PATTERNS = {
    "US": r"^\d{5}(-\d{4})?$",  # 12345 or 12345-6789
    "CA": r"^[A-Z]\d[A-Z] ?\d[A-Z]\d$",  # A1A 1A1
    "GB": r"^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$",  # SW1A 1AA
    "UK": r"^[A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2}$",
    "DE": r"^\d{5}$",  # 12345
    "FR": r"^\d{5}$",
    "ES": r"^\d{5}$",
    "IT": r"^\d{5}$",
    "NL": r"^\d{4} ?[A-Z]{2}$",  # 1234 AB
    "AU": r"^\d{4}$",
    "BR": r"^\d{5}-?\d{3}$",  # 12345-678
    "JP": r"^\d{3}-?\d{4}$",  # 123-4567
    "IN": r"^\d{6}$",
}

# State abbreviations by country
STATE_ABBREVS = {
    "US": {
        "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
        "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
        "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
        "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
        "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
        "DC", "PR", "VI", "GU", "AS", "MP",
    },
    "CA": {
        "AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT",
    },
    "AU": {
        "NSW", "VIC", "QLD", "WA", "SA", "TAS", "ACT", "NT",
    },
}

# Common street abbreviations
STREET_ABBREVS = {
    "street": "st",
    "avenue": "ave",
    "boulevard": "blvd",
    "drive": "dr",
    "lane": "ln",
    "road": "rd",
    "court": "ct",
    "circle": "cir",
    "place": "pl",
    "terrace": "ter",
    "highway": "hwy",
    "parkway": "pkwy",
    "way": "way",
    "apartment": "apt",
    "suite": "ste",
    "building": "bldg",
    "floor": "fl",
    "unit": "unit",
    "room": "rm",
}

# Reverse mapping
STREET_ABBREVS_REVERSE = {v: k for k, v in STREET_ABBREVS.items()}


class AddressValidator:
    """
    Validate and normalize addresses.
    
    Supports multiple countries and validation rules.
    """
    
    def __init__(self):
        self._postal_patterns = POSTAL_PATTERNS.copy()
        self._state_abbrevs = STATE_ABBREVS.copy()
    
    def validate(self, address: Address) -> ValidationResult:
        """
        Validate an address.
        
        Args:
            address: Address to validate
            
        Returns:
            ValidationResult with errors/warnings
        """
        result = ValidationResult()
        
        # Required fields
        if not address.street:
            result.add_error("Street address is required")
        
        if not address.city:
            result.add_error("City is required")
        
        if not address.country:
            result.add_error("Country is required")
        
        # Postal code validation
        if address.postal_code:
            if not self._validate_postal_code(address.postal_code, address.country):
                result.add_error(f"Invalid postal code format for {address.country}")
        else:
            # Some countries require postal code
            if address.country in ("US", "CA", "GB", "UK", "DE", "FR"):
                result.add_error("Postal code is required")
        
        # State validation for applicable countries
        if address.country in self._state_abbrevs:
            if address.state:
                if not self._validate_state(address.state, address.country):
                    result.add_warning(f"Unknown state/province: {address.state}")
            else:
                result.add_warning("State/province is recommended")
        
        # Street address sanity checks
        if address.street:
            if len(address.street) < 5:
                result.add_warning("Street address seems too short")
            if len(address.street) > 100:
                result.add_warning("Street address seems too long")
            if not re.search(r'\d', address.street):
                result.add_warning("Street address has no number")
        
        # Phone validation if provided
        if address.phone:
            if not self._validate_phone(address.phone, address.country):
                result.add_warning("Phone number format may be invalid")
        
        # Email validation if provided
        if address.email:
            if not self._validate_email(address.email):
                result.add_error("Invalid email format")
        
        return result
    
    def _validate_postal_code(self, postal_code: str, country: str) -> bool:
        """Validate postal code format."""
        country = country.upper()
        postal_code = postal_code.upper().strip()
        
        if country not in self._postal_patterns:
            return True  # No pattern = assume valid
        
        pattern = self._postal_patterns[country]
        return bool(re.match(pattern, postal_code, re.IGNORECASE))
    
    def _validate_state(self, state: str, country: str) -> bool:
        """Validate state/province abbreviation."""
        country = country.upper()
        state = state.upper().strip()
        
        if country not in self._state_abbrevs:
            return True  # No list = assume valid
        
        return state in self._state_abbrevs[country]
    
    def _validate_phone(self, phone: str, country: str) -> bool:
        """Basic phone validation."""
        # Remove common formatting
        digits = re.sub(r'[^\d+]', '', phone)
        
        # Should have reasonable number of digits
        if len(digits) < 7 or len(digits) > 15:
            return False
        
        return True
    
    def _validate_email(self, email: str) -> bool:
        """Validate email format."""
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))
    
    def normalize(self, address: Address) -> Address:
        """
        Normalize an address to standard format.
        
        Args:
            address: Address to normalize
            
        Returns:
            Normalized Address copy
        """
        normalized = Address(
            street=self._normalize_street(address.street),
            street2=self._normalize_street(address.street2) if address.street2 else "",
            city=self._normalize_city(address.city),
            state=self._normalize_state(address.state, address.country),
            postal_code=self._normalize_postal_code(address.postal_code, address.country),
            country=address.country.upper(),
            country_name=address.country_name,
            first_name=self._normalize_name(address.first_name),
            last_name=self._normalize_name(address.last_name),
            phone=self._normalize_phone(address.phone, address.country),
            email=address.email.lower().strip() if address.email else "",
            company=address.company.strip() if address.company else "",
            locale=address.locale,
            is_billing=address.is_billing,
            is_shipping=address.is_shipping,
        )
        
        return normalized
    
    def _normalize_street(self, street: str) -> str:
        """Normalize street address."""
        if not street:
            return ""
        
        street = street.strip()
        
        # Capitalize appropriately
        words = street.split()
        normalized_words = []
        
        for word in words:
            lower = word.lower()
            # Keep abbreviations uppercase
            if lower in STREET_ABBREVS:
                normalized_words.append(STREET_ABBREVS[lower].upper())
            elif lower in STREET_ABBREVS_REVERSE:
                normalized_words.append(word.upper())
            elif word.isdigit():
                normalized_words.append(word)
            else:
                normalized_words.append(word.capitalize())
        
        return " ".join(normalized_words)
    
    def _normalize_city(self, city: str) -> str:
        """Normalize city name."""
        if not city:
            return ""
        return city.strip().title()
    
    def _normalize_state(self, state: str, country: str) -> str:
        """Normalize state/province."""
        if not state:
            return ""
        
        state = state.strip().upper()
        country = country.upper()
        
        # For countries with standard abbreviations, use them
        if country in self._state_abbrevs:
            if state in self._state_abbrevs[country]:
                return state
        
        return state
    
    def _normalize_postal_code(self, postal_code: str, country: str) -> str:
        """Normalize postal code format."""
        if not postal_code:
            return ""
        
        postal_code = postal_code.strip().upper()
        country = country.upper()
        
        if country == "US":
            # Remove spaces, ensure format
            postal_code = postal_code.replace(" ", "")
            
        elif country in ("GB", "UK"):
            # Ensure space in right place
            postal_code = postal_code.replace(" ", "")
            if len(postal_code) > 3:
                postal_code = postal_code[:-3] + " " + postal_code[-3:]
                
        elif country == "CA":
            # Ensure space in middle
            postal_code = postal_code.replace(" ", "")
            if len(postal_code) == 6:
                postal_code = postal_code[:3] + " " + postal_code[3:]
                
        elif country == "NL":
            # Ensure space between digits and letters
            postal_code = postal_code.replace(" ", "")
            if len(postal_code) == 6:
                postal_code = postal_code[:4] + " " + postal_code[4:]
        
        return postal_code
    
    def _normalize_name(self, name: str) -> str:
        """Normalize a name."""
        if not name:
            return ""
        return name.strip().title()
    
    def _normalize_phone(self, phone: str, country: str) -> str:
        """Normalize phone number."""
        if not phone:
            return ""
        
        # Remove common formatting but keep + for international
        normalized = re.sub(r'[^\d+]', '', phone)
        
        # Format based on country
        if country == "US" and len(normalized) == 10:
            return f"({normalized[:3]}) {normalized[3:6]}-{normalized[6:]}"
        elif country == "US" and len(normalized) == 11 and normalized.startswith("1"):
            return f"+1 ({normalized[1:4]}) {normalized[4:7]}-{normalized[7:]}"
        
        return phone.strip()
    
    def compare(
        self,
        addr1: Address,
        addr2: Address,
        strict: bool = False
    ) -> dict[str, bool]:
        """
        Compare two addresses.
        
        Args:
            addr1: First address
            addr2: Second address
            strict: Use strict comparison (exact match)
            
        Returns:
            Dict with comparison results for each field
        """
        # Normalize both addresses
        norm1 = self.normalize(addr1)
        norm2 = self.normalize(addr2)
        
        results = {}
        
        # Street comparison
        if strict:
            results["street"] = norm1.street == norm2.street
        else:
            results["street"] = self._fuzzy_match(norm1.street, norm2.street)
        
        results["street2"] = norm1.street2 == norm2.street2 if norm1.street2 or norm2.street2 else True
        results["city"] = norm1.city.lower() == norm2.city.lower()
        results["state"] = norm1.state == norm2.state
        results["postal_code"] = self._compare_postal(norm1.postal_code, norm2.postal_code, norm1.country)
        results["country"] = norm1.country == norm2.country
        
        # Overall match
        results["full_match"] = all(results.values())
        results["partial_match"] = results["postal_code"] or results["street"]
        
        return results
    
    def _fuzzy_match(self, str1: str, str2: str, threshold: float = 0.8) -> bool:
        """Simple fuzzy string matching."""
        if not str1 or not str2:
            return str1 == str2
        
        # Normalize for comparison
        s1 = str1.lower().replace(" ", "").replace(",", "").replace(".", "")
        s2 = str2.lower().replace(" ", "").replace(",", "").replace(".", "")
        
        if s1 == s2:
            return True
        
        # Check if one contains the other
        if s1 in s2 or s2 in s1:
            return True
        
        # Simple character overlap ratio
        common = sum(1 for c in s1 if c in s2)
        ratio = common / max(len(s1), len(s2))
        
        return ratio >= threshold
    
    def _compare_postal(self, postal1: str, postal2: str, country: str) -> bool:
        """Compare postal codes with country-specific logic."""
        if not postal1 or not postal2:
            return postal1 == postal2
        
        # Remove spaces and standardize
        p1 = postal1.replace(" ", "").replace("-", "").upper()
        p2 = postal2.replace(" ", "").replace("-", "").upper()
        
        if p1 == p2:
            return True
        
        # US: 5-digit match is OK even if 9-digit differs
        if country == "US":
            return p1[:5] == p2[:5]
        
        # UK/CA: First part match might be enough
        if country in ("GB", "UK", "CA"):
            return p1[:3] == p2[:3]
        
        return False
    
    def get_match_score(self, addr1: Address, addr2: Address) -> float:
        """
        Get numeric match score between two addresses.
        
        Args:
            addr1: First address
            addr2: Second address
            
        Returns:
            Score from 0.0 to 1.0
        """
        comparison = self.compare(addr1, addr2)
        
        # Weighted scoring
        weights = {
            "street": 0.30,
            "city": 0.20,
            "state": 0.15,
            "postal_code": 0.25,
            "country": 0.10,
        }
        
        score = sum(
            weights.get(field, 0) * (1.0 if match else 0.0)
            for field, match in comparison.items()
            if field in weights
        )
        
        return score
