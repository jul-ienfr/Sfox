"""
Card Quality Scorer - Score card data quality and completeness.
Provides detailed quality metrics for imported card records.
"""

import re
import logging
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger("addon-card-checker.card_quality_scorer")


@dataclass
class QualityScore:
    """Quality score for a card record."""
    overall: float  # 0.0 to 1.0
    number_score: float = 0.0  # 0.0 to 0.3
    expiry_score: float = 0.0  # 0.0 to 0.2
    cvv_score: float = 0.0  # 0.0 to 0.2
    name_score: float = 0.0  # 0.0 to 0.15
    metadata_score: float = 0.0  # 0.0 to 0.15
    warnings: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'overall': round(self.overall, 3),
            'number_score': round(self.number_score, 3),
            'expiry_score': round(self.expiry_score, 3),
            'cvv_score': round(self.cvv_score, 3),
            'name_score': round(self.name_score, 3),
            'metadata_score': round(self.metadata_score, 3),
            'warnings': self.warnings,
            'suggestions': self.suggestions
        }


class CardQualityScorer:
    """
    Scores the quality of card data.
    
    Features:
    - Luhn validation for card numbers
    - Expiry date checking
    - CVV length validation
    - Name completeness
    - Metadata completeness
    - Actionable suggestions
    """

    # Weight for each score component
    NUMBER_WEIGHT = 0.3
    EXPIRY_WEIGHT = 0.2
    CVV_WEIGHT = 0.2
    NAME_WEIGHT = 0.15
    METADATA_WEIGHT = 0.15

    # Test card ranges to flag
    TEST_CARD_PREFIXES = [
        '400000', '422222',  # Test Visa
        '510000', '520000', '530000', '540000', '550000',  # Test Mastercard
        '34', '37',  # Amex test ranges
        '601100',  # Discover test
    ]

    def __init__(
        self,
        check_expired: bool = True,
        flag_test_cards: bool = True,
        require_name: bool = False
    ):
        """
        Initialize CardQualityScorer.
        
        Args:
            check_expired: Whether to check for expired cards
            flag_test_cards: Whether to flag known test card numbers
            require_name: Whether to require cardholder name for high score
        """
        self.check_expired = check_expired
        self.flag_test_cards = flag_test_cards
        self.require_name = require_name

    def score_card(self, card_data: Dict[str, Any]) -> QualityScore:
        """
        Score a card record's data quality.
        
        Args:
            card_data: Dictionary containing card data
            
        Returns:
            QualityScore with detailed metrics
        """
        score = QualityScore(overall=0.0)
        
        # Score each component
        score.number_score = self._score_number(card_data, score)
        score.expiry_score = self._score_expiry(card_data, score)
        score.cvv_score = self._score_cvv(card_data, score)
        score.name_score = self._score_name(card_data, score)
        score.metadata_score = self._score_metadata(card_data, score)
        
        # Calculate overall score
        score.overall = (
            score.number_score * self.NUMBER_WEIGHT +
            score.expiry_score * self.EXPIRY_WEIGHT +
            score.cvv_score * self.CVV_WEIGHT +
            score.name_score * self.NAME_WEIGHT +
            score.metadata_score * self.METADATA_WEIGHT
        )
        
        return score

    def score_batch(self, cards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Score multiple cards and return aggregate statistics.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            Dictionary with aggregate statistics
        """
        if not cards:
            return {
                'total': 0,
                'avg_score': 0.0,
                'high_quality': 0,
                'medium_quality': 0,
                'low_quality': 0,
                'common_issues': {}
            }
        
        scores = [self.score_card(card) for card in cards]
        
        # Calculate statistics
        avg_score = sum(s.overall for s in scores) / len(scores)
        
        high_quality = sum(1 for s in scores if s.overall >= 0.8)
        medium_quality = sum(1 for s in scores if 0.5 <= s.overall < 0.8)
        low_quality = sum(1 for s in scores if s.overall < 0.5)
        
        # Common issues
        all_warnings = []
        for s in scores:
            all_warnings.extend(s.warnings)
        
        common_issues = {}
        for warning in all_warnings:
            key = warning.split(':')[0] if ':' in warning else warning
            common_issues[key] = common_issues.get(key, 0) + 1
        
        return {
            'total': len(cards),
            'avg_score': round(avg_score, 3),
            'high_quality': high_quality,
            'medium_quality': medium_quality,
            'low_quality': low_quality,
            'common_issues': dict(sorted(common_issues.items(), key=lambda x: x[1], reverse=True))
        }

    def _score_number(self, card_data: Dict[str, Any], score: QualityScore) -> float:
        """Score card number quality (0.0 to 1.0)."""
        number = card_data.get('number', '')
        
        if not number:
            score.warnings.append("Missing card number")
            return 0.0
        
        # Clean number
        number = str(number).replace(' ', '').replace('-', '')
        number = re.sub(r'[^\d]', '', number)
        
        # Check length
        if len(number) < 13:
            score.warnings.append("Card number too short (<13 digits)")
            return 0.0
        
        if len(number) > 19:
            score.warnings.append("Card number too long (>19 digits)")
            return 0.0
        
        # Check for test cards
        if self.flag_test_cards:
            for prefix in self.TEST_CARD_PREFIXES:
                if number.startswith(prefix):
                    score.warnings.append(f"Test card number detected (starts with {prefix})")
                    return 0.5  # Penalize but don't fail completely
        
        # Luhn validation (most important)
        if self._validate_luhn(number):
            luhn_score = 1.0
        else:
            score.warnings.append("Card number failed Luhn validation")
            luhn_score = 0.3  # Severely penalize invalid Luhn
        
        # Length scoring (prefer 15-16 digits)
        length = len(number)
        if 15 <= length <= 16:
            length_score = 1.0
        elif 13 <= length <= 14:
            length_score = 0.8
        elif 17 <= length <= 19:
            length_score = 0.9
        else:
            length_score = 0.5
        
        # Combine scores
        return luhn_score * 0.8 + length_score * 0.2

    def _score_expiry(self, card_data: Dict[str, Any], score: QualityScore) -> float:
        """Score expiry date quality (0.0 to 1.0)."""
        month = card_data.get('expiry_month') or card_data.get('exp_month')
        year = card_data.get('expiry_year') or card_data.get('exp_year')
        
        if not month or not year:
            score.warnings.append("Missing expiry date")
            return 0.0
        
        # Validate month
        try:
            month = int(str(month).strip())
            if month < 1 or month > 12:
                score.warnings.append(f"Invalid month: {month}")
                return 0.0
            month_score = 1.0
        except (ValueError, TypeError):
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            score.warnings.append("Invalid month format")
            month_score = 0.0
        
        # Validate year
        try:
            year = int(str(year).strip())
            current_year = datetime.now().year
            
            # Normalize 2-digit years
            if year < 100:
                year += 2000 if year > 50 else 1900
            
            # Reasonable range check
            if year < 2000 or year > current_year + 20:
                score.warnings.append(f"Suspicious year: {year}")
                year_score = 0.5
            else:
                year_score = 1.0
        except (ValueError, TypeError):
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            score.warnings.append("Invalid year format")
            return 0.0
        
        # Check if expired
        if self.check_expired:
            if self._is_expired(month, year):
                score.warnings.append("Card is expired")
                return 0.0  # Expired cards get no score
        
        # Check if expiring soon (within 3 months)
        if self._is_expiring_soon(month, year):
            score.suggestions.append("Card expires soon (<3 months)")
        
        return month_score * 0.4 + year_score * 0.6

    def _score_cvv(self, card_data: Dict[str, Any], score: QualityScore) -> float:
        """Score CVV quality (0.0 to 1.0)."""
        cvv = card_data.get('cvv') or card_data.get('cvc')
        
        if not cvv:
            score.suggestions.append("Consider adding CVV for validation")
            return 0.5  # Missing CVV is a suggestion, not a warning
        
        cvv = str(cvv).strip()
        cvv = re.sub(r'[^\d]', '', cvv)
        
        # Determine expected length
        card_type = card_data.get('type', 'unknown').lower()
        expected_length = 4 if card_type == 'amex' else 3
        
        # Check length
        if len(cvv) == expected_length:
            return 1.0
        elif len(cvv) > 0:
            score.warnings.append(f"CVV length mismatch: expected {expected_length}, got {len(cvv)}")
            return 0.5
        else:
            return 0.0

    def _score_name(self, card_data: Dict[str, Any], score: QualityScore) -> float:
        """Score cardholder name quality (0.0 to 1.0)."""
        name = (
            card_data.get('cardholder_name') or 
            card_data.get('name') or 
            card_data.get('holder') or ''
        )
        
        if not name:
            if self.require_name:
                score.warnings.append("Missing cardholder name")
            else:
                score.suggestions.append("Cardholder name not provided")
            return 0.0
        
        name = str(name).strip()
        
        # Check length
        if len(name) < 2:
            score.warnings.append("Name too short")
            return 0.0
        
        # Check for multiple words
        words = name.split()
        if len(words) >= 2:
            word_count_score = 1.0
        else:
            score.suggestions.append("Consider providing full name (first + last)")
            word_count_score = 0.7
        
        # Check for common placeholders
        placeholders = ['test', 'unknown', 'n/a', 'none', 'xxx', 'holder']
        if name.lower() in placeholders:
            score.warnings.append("Placeholder name detected")
            return 0.0
        
        # Check format (should contain letters)
        if re.search(r'[a-zA-Z]{2,}', name):
            format_score = 1.0
        else:
            score.warnings.append("Name format appears invalid")
            format_score = 0.0
        
        return (word_count_score + format_score) / 2

    def _score_metadata(self, card_data: Dict[str, Any], score: QualityScore) -> float:
        """Score metadata completeness (0.0 to 1.0)."""
        scored_fields = 0
        total_score = 0.0
        
        # Address (0.3 weight)
        address = card_data.get('address', '')
        if address and len(str(address).strip()) > 5:
            total_score += 0.3
        else:
            score.suggestions.append("Consider adding address")
        scored_fields += 1
        
        # ZIP/Postal code (0.2 weight)
        zip_code = card_data.get('zip') or card_data.get('postal_code')
        if zip_code and len(str(zip_code).strip()) > 2:
            total_score += 0.2
        scored_fields += 1
        
        # City (0.15 weight)
        city = card_data.get('city', '')
        if city and len(str(city).strip()) > 2:
            total_score += 0.15
        scored_fields += 1
        
        # State/Province (0.15 weight)
        state = card_data.get('state') or card_data.get('province')
        if state and len(str(state).strip()) > 1:
            total_score += 0.15
        scored_fields += 1
        
        # Country (0.1 weight)
        country = card_data.get('country', '')
        if country and len(str(country).strip()) >= 2:
            total_score += 0.1
        else:
            score.suggestions.append("Consider adding country")
        scored_fields += 1
        
        # Phone (0.1 weight)
        phone = card_data.get('phone', '')
        if phone and len(str(phone).strip()) > 5:
            total_score += 0.1
        scored_fields += 1
        
        return total_score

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

    def _is_expired(self, month: int, year: int) -> bool:
        """Check if card is expired."""
        today = datetime.now()
        
        # Compare year first
        if year < today.year:
            return True
        elif year > today.year:
            return False
        
        # Same year, check month
        return month < today.month

    def _is_expiring_soon(self, month: int, year: int) -> bool:
        """Check if card expires within 3 months."""
        today = datetime.now()
        
        # If already expired, not "expiring soon"
        if self._is_expired(month, year):
            return False
        
        # Check if within 3 months
        exp_date = datetime(year, month, 1)
        months_until = (exp_date.year - today.year) * 12 + (exp_date.month - today.month)
        
        return months_until <= 3


# Convenience functions
def score_card_quality(card_data: Dict[str, Any]) -> QualityScore:
    """
    Convenience function to score a single card.
    
    Args:
        card_data: Dictionary containing card data
        
    Returns:
        QualityScore with detailed metrics
    """
    scorer = CardQualityScorer()
    return scorer.score_card(card_data)


def score_batch_quality(cards: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function to score multiple cards.
    
    Args:
        cards: List of card dictionaries
        
    Returns:
        Dictionary with aggregate statistics
    """
    scorer = CardQualityScorer()
    return scorer.score_batch(cards)


def validate_luhn(card_number: str) -> bool:
    """
    Convenience function to validate card number with Luhn.
    
    Args:
        card_number: Card number to validate
        
    Returns:
        True if valid
    """
    scorer = CardQualityScorer()
    return scorer._validate_luhn(card_number)


def is_expired(month: int, year: int) -> bool:
    """
    Convenience function to check if card is expired.
    
    Args:
        month: Expiry month (1-12)
        year: Expiry year (4 digits)
        
    Returns:
        True if expired
    """
    scorer = CardQualityScorer()
    return scorer._is_expired(month, year)
