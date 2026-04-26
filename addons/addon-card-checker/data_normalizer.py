"""
Data Normalizer - Normalize and clean card data.
Provides comprehensive data cleaning for imported card records.
"""

import re
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
from dataclasses import dataclass, field

logger = logging.getLogger("addon-card-checker.data_normalizer")


@dataclass
class NormalizationResult:
    """Result of card data normalization."""
    data: Dict[str, Any]
    warnings: List[str] = field(default_factory=list)
    changes: List[str] = field(default_factory=list)
    is_valid: bool = True

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'data': self.data,
            'warnings': self.warnings,
            'changes': self.changes,
            'is_valid': self.is_valid
        }


class DataNormalizer:
    """
    Normalizes and cleans card data from various sources.
    
    Features:
    - Removes spaces and dashes from card numbers
    - Pads CVV to required length
    - Capitalizes names properly
    - Normalizes dates (MM/YY, MM/YYYY)
    - Cleans address data
    - Validates format constraints
    """

    # Common name prefixes/suffixes
    NAME_PREFIXES = ['mc', 'mac', 'o\'', 'van', 'von', 'de', 'di', 'la', 'le']
    
    # Months mapping (multiple languages)
    MONTH_MAP = {
        'jan': '01', 'january': '01', 'janvier': '01', 'ene': '01', 'enero': '01',
        'feb': '02', 'february': '02', 'fevrier': '02', 'fev': '02', 'febrero': '02',
        'mar': '03', 'march': '03', 'mars': '03', 'marzo': '03',
        'apr': '04', 'april': '04', 'avril': '04', 'abr': '04', 'abril': '04',
        'may': '05', 'mayo': '05', 'mai': '05',
        'jun': '06', 'june': '06', 'juin': '06', 'junio': '06',
        'jul': '07', 'july': '07', 'juillet': '07', 'julio': '07',
        'aug': '08', 'august': '08', 'aout': '08', 'ago': '08', 'agosto': '08',
        'sep': '09', 'september': '09', 'septembre': '09', 'setiembre': '09',
        'oct': '10', 'october': '10', 'octobre': '10', 'octubre': '10',
        'nov': '11', 'november': '11', 'novembre': '11', 'noviembre': '11',
        'dec': '12', 'december': '12', 'decembre': '12', 'dic': '12', 'diciembre': '12'
    }

    # Country code normalization
    COUNTRY_MAP = {
        'usa': 'US', 'united states': 'US', 'états-unis': 'US', 'eeuu': 'US',
        'uk': 'GB', 'united kingdom': 'GB', 'england': 'GB', 'scotland': 'GB',
        'france': 'FR', 'fr': 'FR',
        'deutschland': 'DE', 'germany': 'DE', 'de': 'DE', 'allemagne': 'DE',
        'italy': 'IT', 'italia': 'IT', 'it': 'IT', 'italie': 'IT',
        'españa': 'ES', 'spain': 'ES', 'es': 'ES', 'espagne': 'ES',
        'canada': 'CA', 'ca': 'CA',
        'australia': 'AU', 'au': 'AU',
        'netherlands': 'NL', 'holland': 'NL', 'nl': 'NL', 'pays-bas': 'NL',
        'belgium': 'BE', 'be': 'BE', 'belgique': 'BE',
        'switzerland': 'CH', 'swiss': 'CH', 'ch': 'CH', 'suisse': 'CH',
    }

    # Address suffixes to normalize
    STREET_SUFFIXES = {
        'st': 'Street', 'str': 'Street', 'street': 'Street',
        'ave': 'Avenue', 'avenue': 'Avenue', 'av': 'Avenue',
        'blvd': 'Boulevard', 'boulevard': 'Boulevard', 'bd': 'Boulevard',
        'rd': 'Road', 'road': 'Road',
        'ln': 'Lane', 'lane': 'Lane',
        'dr': 'Drive', 'drive': 'Drive',
        'ct': 'Court', 'court': 'Court',
        'pl': 'Place', 'place': 'Place',
        'sq': 'Square', 'square': 'Square',
    }

    def __init__(
        self,
        default_country: str = 'US',
        auto_correct_cvv: bool = True,
        auto_correct_dates: bool = True
    ):
        """
        Initialize DataNormalizer.
        
        Args:
            default_country: Default country code for cards without country
            auto_correct_cvv: Whether to pad CVV automatically
            auto_correct_dates: Whether to attempt date corrections
        """
        self.default_country = default_country
        self.auto_correct_cvv = auto_correct_cvv
        self.auto_correct_dates = auto_correct_dates

    def normalize_card(self, card_data: Dict[str, Any]) -> NormalizationResult:
        """
        Normalize a complete card record.
        
        Args:
            card_data: Dictionary containing card data
            
        Returns:
            NormalizationResult with cleaned data and warnings
        """
        result = NormalizationResult(data=card_data.copy())
        data = result.data
        
        # Normalize each field
        data = self._normalize_number(data, result)
        data = self._normalize_expiry(data, result)
        data = self._normalize_cvv(data, result)
        data = self._normalize_name(data, result)
        data = self._normalize_address(data, result)
        data = self._normalize_location(data, result)
        data = self._normalize_metadata(data, result)
        
        result.data = data
        return result

    def normalize_batch(self, cards: List[Dict[str, Any]]) -> List[NormalizationResult]:
        """
        Normalize multiple card records.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            List of NormalizationResult objects
        """
        results = []
        for card in cards:
            results.append(self.normalize_card(card))
        return results

    def _normalize_number(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize card number."""
        number = data.get('number') or data.get('card') or ''

        if not number:
            result.warnings.append("Missing card number")
            result.is_valid = False
            return data
        
        # Remove common separators and spaces
        original = number
        number = str(number)
        number = number.replace(' ', '').replace('-', '').replace('.', '')
        
        # Remove any non-digit characters
        number = re.sub(r'[^\d]', '', number)
        
        # Check length
        if len(number) < 13:
            result.warnings.append(f"Card number too short: {len(number)} digits")
            result.is_valid = False
        elif len(number) > 19:
            result.warnings.append(f"Card number too long: {len(number)} digits")
            result.is_valid = False
        
        if original != number:
            result.changes.append(f"Number cleaned: {original[:6]}... → {number[:6]}...")
        
        data['number'] = number
        return data

    def _normalize_expiry(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize expiry date."""
        # Try multiple field names
        expiry = (
            data.get('expiry') or 
            data.get('expiry_date') or 
            data.get('exp') or 
            data.get('exp_date') or
            data.get('valid_thru') or ''
        )
        
        if not expiry:
            # Check for separate month/year fields
            month = data.get('expiry_month') or data.get('exp_month') or data.get('month')
            year = data.get('expiry_year') or data.get('exp_year') or data.get('year')
            
            if month and year:
                expiry = f"{month}/{year}"
            else:
                result.warnings.append("Missing expiry date")
                result.is_valid = False
                return data
        
        original = expiry
        expiry = str(expiry).strip()
        
        # Try various formats
        month, year = self._parse_expiry(expiry, result)
        
        if month and year:
            # Remove 'expiry' and set separate fields
            data.pop('expiry', None)
            data.pop('expiry_date', None)
            data.pop('exp', None)
            data.pop('exp_date', None)
            data.pop('valid_thru', None)
            
            data['expiry_month'] = month
            data['expiry_year'] = year
            
            result.changes.append(f"Expiry normalized: {original} → {month}/{year}")
        else:
            result.warnings.append(f"Could not parse expiry: {original}")
            result.is_valid = False
        
        return data

    def _parse_expiry(self, expiry: str, result: NormalizationResult) -> Tuple[Optional[str], Optional[str]]:
        """Parse expiry string into month/year components."""
        if not expiry:
            return None, None
        
        expiry = expiry.strip().lower()
        
        # Try MM/YY or MM/YYYY
        match = re.match(r'^(\d{1,2})[/\-\s](\d{2,4})$', expiry)
        if match:
            month, year = match.groups()
            return self._format_my(month, year)
        
        # Try YY/MM
        match = re.match(r'^(\d{2})[/\-\s](\d{1,2})$', expiry)
        if match:
            year, month = match.groups()
            return self._format_my(month, year)
        
        # Try YYYY-MM
        match = re.match(r'^(\d{4})[/\-\s](\d{1,2})$', expiry)
        if match:
            year, month = match.groups()
            return self._format_my(month, year)
        
        # Try month name formats (e.g., "jan-2024", "January 24")
        for month_name, month_num in self.MONTH_MAP.items():
            if month_name in expiry:
                # Extract year
                year_match = re.search(r'\b(\d{2,4})\b', expiry)
                if year_match:
                    year = year_match.group(1)
                    return month_num, self._format_year(year)
        
        # Try just numbers (assume MMYY)
        if re.match(r'^\d{4}$', expiry):
            return expiry[:2], self._format_year(expiry[2:])
        
        # Try just numbers (assume YYMM)
        if re.match(r'^\d{4}$', expiry):
            return expiry[2:], self._format_year(expiry[:2])
        
        return None, None

    def _format_my(self, month: str, year: str) -> Tuple[str, str]:
        """Format month and year to standard format."""
        # Pad month to 2 digits
        month = month.zfill(2)
        year = self._format_year(year)
        return month, year

    def _format_year(self, year: str) -> str:
        """Format year to 4 digits."""
        year = year.strip()
        
        if len(year) == 2:
            # Assume 20xx for years > 50, else 21xx
            if int(year) > 50:
                return '19' + year
            return '20' + year
        
        if len(year) == 4:
            return year
        
        # Default to current century
        return year.zfill(4)

    def _normalize_cvv(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize CVV/CVC."""
        cvv = data.get('cvv') or data.get('cvc') or data.get('security_code') or ''
        
        if not cvv:
            # CVV is optional for some card types
            return data
        
        original = cvv
        cvv = str(cvv).strip()
        cvv = re.sub(r'[^\d]', '', cvv)
        
        # Determine expected length (Amex = 4, others = 3)
        card_type = data.get('type', 'unknown').lower()
        expected_length = 4 if card_type == 'amex' else 3
        
        if self.auto_correct_cvv and len(cvv) < expected_length and len(cvv) > 0:
            # Pad with zeros (with warning)
            result.warnings.append(f"CVV padded: {cvv} → {cvv.zfill(expected_length)}")
            cvv = cvv.zfill(expected_length)
        
        if len(cvv) > 4:
            result.warnings.append(f"CVV too long: {len(cvv)} digits")
            cvv = cvv[:4]
        
        if original != cvv:
            result.changes.append(f"CVV normalized: {original} → {cvv}")
        
        # Store in preferred field
        data['cvv'] = cvv
        data.pop('cvc', None)
        data.pop('security_code', None)
        
        return data

    def _normalize_name(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize cardholder name."""
        name = (
            data.get('cardholder_name') or 
            data.get('name') or 
            data.get('holder') or 
            data.get('holder_name') or ''
        )
        
        if not name:
            result.warnings.append("Missing cardholder name")
            # Name is not critical for validation
            return data
        
        original = name
        name = str(name).strip()
        
        # Remove extra whitespace
        name = re.sub(r'\s+', ' ', name)
        
        # Capitalize properly (handle prefixes like O', Mc, Mac, etc.)
        name = self._capitalize_name(name)
        
        if original != name:
            result.changes.append(f"Name normalized: {original} → {name}")
        
        # Store in preferred field
        data['cardholder_name'] = name
        data.pop('name', None)
        data.pop('holder', None)
        data.pop('holder_name', None)
        
        return data

    def _capitalize_name(self, name: str) -> str:
        """Capitalize name with handling for special cases."""
        words = name.lower().split()
        capitalized = []
        
        for i, word in enumerate(words):
            # Check for prefixes (Mc, Mac, O', etc.)
            is_prefix = False
            for prefix in self.NAME_PREFIXES:
                if word.startswith(prefix):
                    is_prefix = True
                    # Capitalize prefix
                    capitalized.append(prefix.capitalize())
                    # Add the rest of the word capitalized
                    rest = word[len(prefix):]
                    if rest:
                        capitalized.append(rest.capitalize())
                    break
            
            if not is_prefix:
                capitalized.append(word.capitalize())
        
        # Handle special cases
        result = ' '.join(capitalized)
        
        # Fix common issues
        result = re.sub(r" O'", " O'", result)  # "O'brien" not "O'BRIEN"
        result = re.sub(r" Mc([A-Z])", r" Mc\1", result)  # "McDonald" not "Mcdonald"
        result = re.sub(r" Mac([A-Z])", r" Mac\1", result)  # "MacDonald" not "Macdonald"
        
        return result

    def _normalize_address(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize address fields."""
        address = data.get('address') or data.get('addr') or ''
        
        if address:
            original = address
            address = str(address).strip()
            
            # Clean up extra whitespace
            address = re.sub(r'\s+', ' ', address)
            
            # Normalize street suffixes
            words = address.split()
            normalized_words = []
            
            for word in words:
                lower = word.lower()
                if lower in self.STREET_SUFFIXES:
                    normalized_words.append(self.STREET_SUFFIXES[lower])
                else:
                    normalized_words.append(word)
            
            address = ' '.join(normalized_words)
            address = address.strip().title()
            
            if original != address:
                result.changes.append(f"Address normalized")
            
            data['address'] = address
        
        # Normalize ZIP/postal code
        zip_code = data.get('zip') or data.get('postal_code') or data.get('postcode') or ''
        if zip_code:
            original = zip_code
            zip_code = str(zip_code).strip().upper()
            zip_code = re.sub(r'[^\w\s]', '', zip_code)
            
            if original != zip_code:
                result.changes.append(f"ZIP normalized")
            
            data['zip'] = zip_code
            data.pop('postal_code', None)
            data.pop('postcode', None)
        
        return data

    def _normalize_location(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize city, state, country."""
        # City
        city = data.get('city') or ''
        if city:
            data['city'] = str(city).strip().title()
        
        # State
        state = data.get('state') or data.get('province') or data.get('region') or ''
        if state:
            original = state
            state = str(state).strip().upper()
            
            # Try to abbreviate common US states
            state_abbr = {
                'alabama': 'AL', 'alaska': 'AK', 'arizona': 'AZ', 'arkansas': 'AR',
                'california': 'CA', 'colorado': 'CO', 'connecticut': 'CT', 'delaware': 'DE',
                'florida': 'FL', 'georgia': 'GA', 'hawaii': 'HI', 'idaho': 'ID',
                'illinois': 'IL', 'indiana': 'IN', 'iowa': 'IA', 'kansas': 'KS',
                'kentucky': 'KY', 'louisiana': 'LA', 'maine': 'ME', 'maryland': 'MD',
                'massachusetts': 'MA', 'michigan': 'MI', 'minnesota': 'MN', 'mississippi': 'MS',
                'missouri': 'MO', 'montana': 'MT', 'nebraska': 'NE', 'nevada': 'NV',
                'new hampshire': 'NH', 'new jersey': 'NJ', 'new mexico': 'NM', 'new york': 'NY',
                'north carolina': 'NC', 'north dakota': 'ND', 'ohio': 'OH', 'oklahoma': 'OK',
                'oregon': 'OR', 'pennsylvania': 'PA', 'rhode island': 'RI', 'south carolina': 'SC',
                'south dakota': 'SD', 'tennessee': 'TN', 'texas': 'TX', 'utah': 'UT',
                'vermont': 'VT', 'virginia': 'VA', 'washington': 'WA', 'west virginia': 'WV',
                'wisconsin': 'WI', 'wyoming': 'WY',
            }
            
            if state.lower() in state_abbr:
                state = state_abbr[state.lower()]
            
            if original != state:
                result.changes.append(f"State normalized")
            
            data['state'] = state
            data.pop('province', None)
            data.pop('region', None)
        
        # Country
        country = data.get('country') or ''
        if country:
            original = country
            country = str(country).strip().upper()
            
            # Try to map common names to ISO codes
            if country.lower() in self.COUNTRY_MAP:
                country = self.COUNTRY_MAP[country.lower()]
            
            if original != country:
                result.changes.append(f"Country normalized: {original} → {country}")
            
            data['country'] = country
        else:
            # Set default country
            data['country'] = self.default_country
        
        return data

    def _normalize_metadata(self, data: Dict[str, Any], result: NormalizationResult) -> Dict[str, Any]:
        """Normalize metadata and other fields."""
        # Phone
        phone = data.get('phone') or data.get('telephone') or data.get('mobile') or ''
        if phone:
            phone = str(phone).strip()
            # Remove common formatting
            phone = re.sub(r'[^\d+]', '', phone)
            data['phone'] = phone
            data.pop('telephone', None)
            data.pop('mobile', None)
        
        # Email
        email = data.get('email') or data.get('mail') or ''
        if email:
            email = str(email).strip().lower()
            data['email'] = email
            data.pop('mail', None)
        
        # Card type (ensure it's set)
        if not data.get('type') or data.get('type') == 'unknown':
            number = data.get('number', '')
            if number:
                data['type'] = self._detect_card_type(number)
        
        # BIN from number
        if not data.get('bin') and data.get('number'):
            number = str(data.get('number', ''))
            if len(number) >= 6:
                data['bin'] = number[:6]
        
        # Set status
        if not data.get('status'):
            data['status'] = 'pending'
        
        # Timestamp
        if not data.get('created_at'):
            data['created_at'] = datetime.utcnow().isoformat() + 'Z'
        
        return data

    def _detect_card_type(self, number: str) -> str:
        """Detect card type from number."""
        num = str(number).replace(' ', '').replace('-', '')
        
        if not num or not num.isdigit():
            return 'unknown'
        
        # Visa
        if num[0] == '4':
            return 'visa'
        # Mastercard
        if num[:2] in ['51', '52', '53', '54', '55'] or (len(num) >= 4 and 2221 <= int(num[:4]) <= 2720):
            return 'mastercard'
        # Amex
        if num[:2] in ['34', '37']:
            return 'amex'
        # Discover
        if num[:4] == '6011' or num[:2] == '65':
            return 'discover'
        # Diners Club
        if num[:2] in ['36', '38']:
            return 'diners'
        # JCB
        if len(num) >= 4 and 3528 <= int(num[:4]) <= 3589:
            return 'jcb'
        
        return 'unknown'


# Convenience functions
def normalize_card(card_data: Dict[str, Any]) -> NormalizationResult:
    """
    Convenience function to normalize a single card.
    
    Args:
        card_data: Dictionary containing card data
        
    Returns:
        NormalizationResult with cleaned data
    """
    normalizer = DataNormalizer()
    return normalizer.normalize_card(card_data)


def normalize_cards(cards: List[Dict[str, Any]]) -> List[NormalizationResult]:
    """
    Convenience function to normalize multiple cards.
    
    Args:
        cards: List of card dictionaries
        
    Returns:
        List of NormalizationResult objects
    """
    normalizer = DataNormalizer()
    return normalizer.normalize_batch(cards)


def clean_card_number(number: str) -> str:
    """
    Convenience function to clean a card number.
    
    Args:
        number: Raw card number
        
    Returns:
        Cleaned card number
    """
    result = normalize_card({'number': number})
    return result.data.get('number', '')


def format_expiry(month: str, year: str) -> str:
    """
    Convenience function to format expiry date.
    
    Args:
        month: Month (1-12 or name)
        year: Year (2 or 4 digits)
        
    Returns:
        Formatted expiry string (MM/YYYY)
    """
    normalizer = DataNormalizer()
    m, y = normalizer._format_my(month, year)
    return f"{m}/{y}"
