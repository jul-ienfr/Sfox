"""
Card Corrector - Suggest and apply corrections to card data.
Detects and fixes common typos and formatting errors.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger("addon-card-checker.card_corrector")


@dataclass
class CorrectionSuggestion:
    """A suggested correction for card data."""
    field: str
    original: str
    suggested: str
    reason: str
    confidence: float  # 0.0 to 1.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'field': self.field,
            'original': self.original,
            'suggested': self.suggested,
            'reason': self.reason,
            'confidence': round(self.confidence, 3)
        }


@dataclass
class CorrectionResult:
    """Result of applying corrections."""
    corrected_data: Dict[str, Any]
    suggestions: List[CorrectionSuggestion] = field(default_factory=list)
    applied: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'corrected_data': self.corrected_data,
            'suggestions': [s.to_dict() for s in self.suggestions],
            'applied': self.applied,
            'warnings': self.warnings
        }


class CardCorrector:
    """
    Suggests and applies corrections to card data.
    
    Features:
    - Typo detection (O→0, I→1, S→5, B→8)
    - Luhn-based digit correction
    - Date format corrections
    - CVV padding
    - Name case correction
    """

    # Common OCR/input typos
    TYPO_MAP = {
        'O': '0',  # Letter O to digit 0
        'o': '0',
        'I': '1',  # Letter I to digit 1
        'i': '1',
        'l': '1',  # Letter l to digit 1
        'S': '5',  # Letter S to digit 5
        's': '5',
        'B': '8',  # Letter B to digit 8
        'Z': '2',  # Letter Z to digit 2
        'z': '2',
        'G': '6',  # Letter G to digit 6
    }

    # Reverse typo map for numbers to letters
    REVERSE_TYPO_MAP = {
        '0': 'O',
        '1': 'I',
        '5': 'S',
        '8': 'B',
        '2': 'Z',
        '6': 'G',
    }

    def __init__(self, auto_apply: bool = False, min_confidence: float = 0.8):
        """
        Initialize CardCorrector.
        
        Args:
            auto_apply: Automatically apply high-confidence corrections
            min_confidence: Minimum confidence to auto-apply corrections
        """
        self.auto_apply = auto_apply
        self.min_confidence = min_confidence

    def suggest_corrections(
        self,
        card_data: Dict[str, Any]
    ) -> List[CorrectionSuggestion]:
        """
        Suggest corrections for card data.
        
        Args:
            card_data: Card data to analyze
            
        Returns:
            List of CorrectionSuggestion objects
        """
        suggestions = []
        
        # Check card number
        suggestions.extend(self._correct_number(card_data))
        
        # Check expiry date
        suggestions.extend(self._correct_expiry(card_data))
        
        # Check CVV
        suggestions.extend(self._correct_cvv(card_data))
        
        # Check name
        suggestions.extend(self._correct_name(card_data))
        
        return suggestions

    def apply_corrections(
        self,
        card_data: Dict[str, Any],
        suggestions: Optional[List[CorrectionSuggestion]] = None
    ) -> CorrectionResult:
        """
        Apply corrections to card data.
        
        Args:
            card_data: Original card data
            suggestions: Specific suggestions to apply (generates if None)
            
        Returns:
            CorrectionResult with corrected data and info
        """
        if suggestions is None:
            suggestions = self.suggest_corrections(card_data)
        
        result = CorrectionResult(corrected_data=card_data.copy())
        
        for suggestion in suggestions:
            # Apply if auto_apply and high confidence
            if self.auto_apply and suggestion.confidence >= self.min_confidence:
                result.corrected_data[suggestion.field] = suggestion.suggested
                result.applied.append(f"{suggestion.field}: {suggestion.reason}")
            else:
                result.suggestions.append(suggestion)
        
        return result

    def _correct_number(self, card: Dict[str, Any]) -> List[CorrectionSuggestion]:
        """Suggest corrections for card number."""
        suggestions = []
        number = card.get('number', '')
        
        if not number:
            return suggestions
        
        original = number
        number = str(number).replace(' ', '').replace('-', '')
        
        # Try OCR typo correction
        corrected = self._fix_ocr_typos(number)
        if corrected != number:
            if self._validate_luhn(corrected):
                suggestions.append(CorrectionSuggestion(
                    field='number',
                    original=original,
                    suggested=corrected,
                    reason="Fixed OCR typos (O→0, I→1, etc.)",
                    confidence=0.9
                ))
        
        # Try single-digit correction using Luhn
        if len(number) >= 13 and not self._validate_luhn(number):
            corrected = self._fix_one_digit_luhn(number)
            if corrected:
                suggestions.append(CorrectionSuggestion(
                    field='number',
                    original=original,
                    suggested=corrected,
                    reason="Fixed one digit to satisfy Luhn check",
                    confidence=0.7
                ))
        
        return suggestions

    def _correct_expiry(self, card: Dict[str, Any]) -> List[CorrectionSuggestion]:
        """Suggest corrections for expiry date."""
        suggestions = []
        
        month = card.get('expiry_month') or card.get('exp_month')
        year = card.get('expiry_year') or card.get('exp_year')
        
        if not month or not year:
            return suggestions
        
        # Try to fix month typos
        month = str(month).strip()
        
        # Check for letter-to-number typos
        if month.isalpha() and len(month) <= 3:
            corrected = self._fix_ocr_typos(month)
            if corrected.isdigit() and 1 <= int(corrected) <= 12:
                suggestions.append(CorrectionSuggestion(
                    field='expiry_month',
                    original=month,
                    suggested=corrected,
                    reason="Fixed month typo",
                    confidence=0.85
                ))
        
        # Try to infer year from 2 digits
        year = str(year).strip()
        if len(year) == 2 and year.isdigit():
            # Assume 20xx if > 50 else 21xx
            if int(year) > 50:
                suggested = f"19{year}"
            else:
                suggested = f"20{year}"
            
            suggestions.append(CorrectionSuggestion(
                field='expiry_year',
                original=year,
                suggested=suggested,
                reason="Expanded 2-digit year to 4-digit format",
                confidence=0.95
            ))
        
        return suggestions

    def _correct_cvv(self, card: Dict[str, Any]) -> List[CorrectionSuggestion]:
        """Suggest corrections for CVV."""
        suggestions = []
        cvv = card.get('cvv') or card.get('cvc')
        
        if not cvv:
            return suggestions
        
        original = cvv
        cvv = str(cvv).strip()
        cvv = re.sub(r'[^\d]', '', cvv)
        
        # Determine expected length
        card_type = card.get('type', 'unknown').lower()
        expected_length = 4 if card_type == 'amex' else 3
        
        # Suggest padding if too short
        if len(cvv) > 0 and len(cvv) < expected_length:
            suggestions.append(CorrectionSuggestion(
                field='cvv',
                original=original,
                suggested=cvv.zfill(expected_length),
                reason=f"Padded CVV to {expected_length} digits",
                confidence=0.7
            ))
        
        return suggestions

    def _correct_name(self, card: Dict[str, Any]) -> List[CorrectionSuggestion]:
        """Suggest corrections for cardholder name."""
        suggestions = []
        name = (
            card.get('cardholder_name') or 
            card.get('name') or 
            card.get('holder') or ''
        )
        
        if not name:
            return suggestions
        
        name = str(name).strip()
        
        # Suggest capitalization
        if name.islower() or name.isupper():
            corrected = self._proper_capitalize(name)
            if corrected != name:
                suggestions.append(CorrectionSuggestion(
                    field='cardholder_name',
                    original=name,
                    suggested=corrected,
                    reason="Applied proper capitalization",
                    confidence=0.9
                ))
        
        return suggestions

    def _fix_ocr_typos(self, text: str) -> str:
        """Fix common OCR/input typos in text."""
        result = ""
        for char in text:
            if char in self.TYPO_MAP:
                result += self.TYPO_MAP[char]
            else:
                result += char
        return result

    def _fix_one_digit_luhn(self, number: str) -> Optional[str]:
        """
        Try to fix a card number by changing one digit to satisfy Luhn.
        
        Args:
            number: Card number that failed Luhn
            
        Returns:
            Corrected number if found, None otherwise
        """
        number = number.replace(' ', '').replace('-', '')
        
        for i in range(len(number)):
            for digit in '0123456789':
                if digit == number[i]:
                    continue
                
                test_number = number[:i] + digit + number[i+1:]
                if self._validate_luhn(test_number):
                    return test_number
        
        return None

    def _proper_capitalize(self, name: str) -> str:
        """Apply proper capitalization to a name."""
        name = name.strip()
        
        # Handle prefixes
        prefixes = ['mc', 'mac', "o'", 'van', 'von', 'de', 'di']
        
        words = name.lower().split()
        capitalized = []
        
        for word in words:
            # Check for prefix
            is_prefix = False
            for prefix in prefixes:
                if word.lower().startswith(prefix):
                    is_prefix = True
                    # Capitalize prefix
                    capitalized.append(prefix.capitalize())
                    # Add rest capitalized
                    rest = word[len(prefix):]
                    if rest:
                        capitalized.append(rest.capitalize())
                    break
            
            if not is_prefix:
                capitalized.append(word.capitalize())
        
        result = ' '.join(capitalized)
        
        # Fix special cases
        result = re.sub(r" O'", " O'", result)
        result = re.sub(r" Mc([A-Z])", r" Mc\1", result)
        result = re.sub(r" Mac([A-Z])", r" Mac\1", result)
        
        return result

    def _validate_luhn(self, card_number: str) -> bool:
        """Validate a card number using the Luhn algorithm."""
        num = card_number.replace(' ', '').replace('-', '')
        
        if not num.isdigit() or len(num) < 13:
            return False
        
        total = 0
        reverse_digits = num[::-1]
        
        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        
        return total % 10 == 0


# Convenience functions
def suggest_card_corrections(card_data: Dict[str, Any]) -> List[CorrectionSuggestion]:
    """
    Convenience function to get correction suggestions.
    
    Args:
        card_data: Card data to analyze
        
    Returns:
        List of CorrectionSuggestion objects
    """
    corrector = CardCorrector()
    return corrector.suggest_corrections(card_data)


def correct_card(
    card_data: Dict[str, Any],
    auto_apply: bool = True
) -> CorrectionResult:
    """
    Convenience function to correct card data.
    
    Args:
        card_data: Card data to correct
        auto_apply: Automatically apply corrections
        
    Returns:
        CorrectionResult with corrected data
    """
    corrector = CardCorrector(auto_apply=auto_apply)
    return corrector.apply_corrections(card_data)


def fix_card_number(number: str) -> Optional[str]:
    """
    Convenience function to fix a card number.
    
    Args:
        number: Card number to fix
        
    Returns:
        Fixed number or None if cannot be fixed
    """
    corrector = CardCorrector()
    suggestions = corrector._correct_number({'number': number})
    
    if suggestions and suggestions[0].confidence >= 0.7:
        return suggestions[0].suggested
    
    return None
