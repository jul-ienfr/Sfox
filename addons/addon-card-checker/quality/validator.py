
logger = logging.getLogger("addon-card-checker.validator")
"""
Card Validator - Validates card data format and integrity.
"""

import re
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging


class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """Represents a validation issue."""
    field: str
    message: str
    severity: ValidationSeverity
    code: str
    value: Optional[Any] = None
    suggestion: Optional[str] = None


@dataclass
class ValidationResult:
    """Result of card validation."""
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    card_type: Optional[str] = None
    
    @property
    def errors(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == ValidationSeverity.ERROR]
    
    @property
    def warnings(self) -> List[ValidationIssue]:
        return [i for i in self.issues if i.severity == ValidationSeverity.WARNING]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'is_valid': self.is_valid,
            'card_type': self.card_type,
            'errors': [{'field': i.field, 'message': i.message, 'code': i.code} for i in self.errors],
            'warnings': [{'field': i.field, 'message': i.message, 'code': i.code} for i in self.warnings],
        }


class CardValidator:
    """
    Validates credit card data including number, expiry, and CVV.
    
    Supports multiple card types with specific validation rules.
    """
    
    # Card type patterns (prefix, lengths)
    CARD_PATTERNS = {
        'visa': {
            'pattern': r'^4[0-9]{12}(?:[0-9]{3})?$',
            'prefixes': ['4'],
            'lengths': [13, 16, 19],
            'cvv_length': 3,
        },
        'mastercard': {
            'pattern': r'^(5[1-5][0-9]{14}|2(2[2-9][0-9]{12}|[3-6][0-9]{13}|7[01][0-9]{12}|720[0-9]{12}))$',
            'prefixes': ['51', '52', '53', '54', '55', '22', '23', '24', '25', '26', '27'],
            'lengths': [16],
            'cvv_length': 3,
        },
        'amex': {
            'pattern': r'^3[47][0-9]{13}$',
            'prefixes': ['34', '37'],
            'lengths': [15],
            'cvv_length': 4,
        },
        'discover': {
            'pattern': r'^6(?:011|5[0-9]{2})[0-9]{12}$',
            'prefixes': ['6011', '65'],
            'lengths': [16],
            'cvv_length': 3,
        },
        'diners': {
            'pattern': r'^3(?:0[0-5]|[68][0-9])[0-9]{11}$',
            'prefixes': ['300', '301', '302', '303', '304', '305', '36', '38'],
            'lengths': [14],
            'cvv_length': 3,
        },
        'jcb': {
            'pattern': r'^(?:2131|1800|35\d{3})\d{11}$',
            'prefixes': ['2131', '1800', '35'],
            'lengths': [15, 16],
            'cvv_length': 3,
        },
        'unionpay': {
            'pattern': r'^62[0-9]{14,17}$',
            'prefixes': ['62'],
            'lengths': [16, 17, 18, 19],
            'cvv_length': 3,
        },
    }
    
    def __init__(self, strict_mode: bool = True):
        """
        Initialize validator.
        
        Args:
            strict_mode: If True, treat warnings as errors
        """
        self.strict_mode = strict_mode
        self._stats = {
            'total_validated': 0,
            'valid': 0,
            'invalid': 0,
            'by_type': {},
            'by_error': {},
        }
    
    def validate_card(self, card: Dict[str, Any]) -> ValidationResult:
        """
        Validate a complete card record.
        
        Args:
            card: Dictionary with card data (number, exp_month, exp_year, cvv, etc.)
            
        Returns:
            ValidationResult with all issues found
        """
        issues: List[ValidationIssue] = []
        card_type = None
        
        # Extract card number
        number = str(card.get('number', card.get('card_number', ''))).replace(' ', '').replace('-', '')
        
        # Validate number format and detect type
        if not number:
            issues.append(ValidationIssue(
                field='number',
                message='Card number is required',
                severity=ValidationSeverity.ERROR,
                code='MISSING_NUMBER',
            ))
        else:
            # Check if numeric
            if not number.isdigit():
                issues.append(ValidationIssue(
                    field='number',
                    message='Card number must contain only digits',
                    severity=ValidationSeverity.ERROR,
                    code='INVALID_CHARS',
                    value=number[:4] + '...',
                ))
            else:
                # Detect card type
                card_type = self.detect_card_type(number)
                
                if not card_type:
                    issues.append(ValidationIssue(
                        field='number',
                        message='Unknown card type',
                        severity=ValidationSeverity.WARNING,
                        code='UNKNOWN_TYPE',
                        value=number[:6] + '...',
                    ))
                
                # Validate length
                valid_lengths = self._get_valid_lengths(card_type)
                if len(number) not in valid_lengths:
                    issues.append(ValidationIssue(
                        field='number',
                        message=f'Invalid card number length: {len(number)} (expected {valid_lengths})',
                        severity=ValidationSeverity.ERROR,
                        code='INVALID_LENGTH',
                        value=len(number),
                    ))
                
                # Luhn check
                luhn_valid, luhn_msg = self.validate_luhn(number)
                if not luhn_valid:
                    issues.append(ValidationIssue(
                        field='number',
                        message=luhn_msg,
                        severity=ValidationSeverity.ERROR,
                        code='LUHN_FAILED',
                    ))
        
        # Validate expiry
        exp_month = card.get('exp_month', card.get('expiry_month'))
        exp_year = card.get('exp_year', card.get('expiry_year'))
        
        if exp_month is None or exp_year is None:
            if exp_month is None:
                issues.append(ValidationIssue(
                    field='exp_month',
                    message='Expiry month is required',
                    severity=ValidationSeverity.ERROR,
                    code='MISSING_EXP_MONTH',
                ))
            if exp_year is None:
                issues.append(ValidationIssue(
                    field='exp_year',
                    message='Expiry year is required',
                    severity=ValidationSeverity.ERROR,
                    code='MISSING_EXP_YEAR',
                ))
        else:
            expiry_valid, expiry_issues = self.validate_expiry(exp_month, exp_year)
            issues.extend(expiry_issues)
        
        # Validate CVV
        cvv = card.get('cvv', card.get('cvc', card.get('security_code')))
        if cvv is not None:
            cvv_valid, cvv_issues = self.validate_cvv(cvv, card_type)
            issues.extend(cvv_issues)
        else:
            issues.append(ValidationIssue(
                field='cvv',
                message='CVV is missing',
                severity=ValidationSeverity.WARNING,
                code='MISSING_CVV',
            ))
        
        # Check for test card numbers
        if number in self._get_test_cards():
            issues.append(ValidationIssue(
                field='number',
                message='This is a known test card number',
                severity=ValidationSeverity.WARNING,
                code='TEST_CARD',
            ))
        
        # Determine overall validity
        errors = [i for i in issues if i.severity == ValidationSeverity.ERROR]
        warnings = [i for i in issues if i.severity == ValidationSeverity.WARNING]
        
        is_valid = len(errors) == 0
        if self.strict_mode:
            is_valid = is_valid and len(warnings) == 0
        
        # Update stats
        self._update_stats(is_valid, card_type, issues)
        
        return ValidationResult(
            is_valid=is_valid,
            issues=issues,
            card_type=card_type,
        )
    
    def validate_luhn(self, number: str) -> Tuple[bool, str]:
        """
        Validate card number using Luhn algorithm.
        
        The Luhn algorithm:
        1. From right to left, double every second digit
        2. If doubling results in >9, subtract 9
        3. Sum all digits
        4. If sum % 10 == 0, number is valid
        
        Args:
            number: Card number (digits only)
            
        Returns:
            Tuple of (is_valid, message)
        """
        if not number or not number.isdigit():
            return False, "Card number must contain only digits"
        
        digits = [int(d) for d in number]
        
        # Double every second digit from right
        for i in range(len(digits) - 2, -1, -2):
            digits[i] *= 2
            if digits[i] > 9:
                digits[i] -= 9
        
        # Sum and check
        total = sum(digits)
        is_valid = total % 10 == 0
        
        if is_valid:
            return True, "Luhn check passed"
        else:
            # Calculate what the check digit should be
            expected = (10 - (total - int(number[-1])) % 10) % 10
            return False, f"Luhn check failed (checksum error, expected last digit: {expected})"
    
    def validate_expiry(self, month: Any, year: Any) -> Tuple[bool, List[ValidationIssue]]:
        """
        Validate expiry date.
        
        Args:
            month: Expiry month (1-12)
            year: Expiry year (2 or 4 digits)
            
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues: List[ValidationIssue] = []
        
        try:
            month = int(month)
            year = int(year)
        except (ValueError, TypeError):
            issues.append(ValidationIssue(
                field='expiry',
                message='Expiry date must be numeric',
                severity=ValidationSeverity.ERROR,
                code='INVALID_EXPIRY_FORMAT',
            ))
            return False, issues
        
        # Validate month
        if month < 1 or month > 12:
            issues.append(ValidationIssue(
                field='exp_month',
                message=f'Invalid month: {month} (must be 1-12)',
                severity=ValidationSeverity.ERROR,
                code='INVALID_MONTH',
                value=month,
            ))
        
        # Normalize year (handle 2-digit years)
        if year < 100:
            current_century = datetime.now().year // 100 * 100
            year += current_century
        
        # Validate year range
        current_year = datetime.now().year
        if year < current_year - 10 or year > current_year + 20:
            issues.append(ValidationIssue(
                field='exp_year',
                message=f'Suspicious year: {year}',
                severity=ValidationSeverity.WARNING,
                code='SUSPICIOUS_YEAR',
                value=year,
            ))
        
        # Check if expired
        now = datetime.now()
        if year < now.year or (year == now.year and month < now.month):
            issues.append(ValidationIssue(
                field='expiry',
                message=f'Card has expired ({month:02d}/{year})',
                severity=ValidationSeverity.ERROR,
                code='EXPIRED',
                value=f'{month:02d}/{year}',
            ))
        
        # Check if expiring soon (within 30 days)
        elif year == now.year and month == now.month:
            issues.append(ValidationIssue(
                field='expiry',
                message='Card expires this month',
                severity=ValidationSeverity.WARNING,
                code='EXPIRING_SOON',
            ))
        
        return len([i for i in issues if i.severity == ValidationSeverity.ERROR]) == 0, issues
    
    def validate_cvv(self, cvv: Any, card_type: Optional[str] = None) -> Tuple[bool, List[ValidationIssue]]:
        """
        Validate CVV/CVC code.
        
        Args:
            cvv: CVV code
            card_type: Card type for length validation
            
        Returns:
            Tuple of (is_valid, list of issues)
        """
        issues: List[ValidationIssue] = []
        cvv_str = str(cvv).strip()
        
        # Check if numeric
        if not cvv_str.isdigit():
            issues.append(ValidationIssue(
                field='cvv',
                message='CVV must contain only digits',
                severity=ValidationSeverity.ERROR,
                code='INVALID_CVV_FORMAT',
            ))
            return False, issues
        
        # Get expected length
        expected_length = 3
        if card_type:
            pattern = self.CARD_PATTERNS.get(card_type, {})
            expected_length = pattern.get('cvv_length', 3)
        
        # AMEX has 4-digit CVV, others have 3
        valid_lengths = [3, 4] if card_type is None else [expected_length]
        
        if len(cvv_str) not in valid_lengths:
            issues.append(ValidationIssue(
                field='cvv',
                message=f'Invalid CVV length: {len(cvv_str)} (expected {expected_length})',
                severity=ValidationSeverity.ERROR,
                code='INVALID_CVV_LENGTH',
                value=len(cvv_str),
            ))
        
        # Check for obvious patterns
        if cvv_str in ['000', '0000', '123', '1234', '111', '1111', '999', '9999']:
            issues.append(ValidationIssue(
                field='cvv',
                message='CVV appears to be a test/placeholder value',
                severity=ValidationSeverity.WARNING,
                code='SUSPICIOUS_CVV',
            ))
        
        return len([i for i in issues if i.severity == ValidationSeverity.ERROR]) == 0, issues
    
    def detect_card_type(self, number: str) -> Optional[str]:
        """
        Detect card type from number.
        
        Args:
            number: Card number (digits only)
            
        Returns:
            Card type name or None if unknown
        """
        number = number.replace(' ', '').replace('-', '')
        
        for card_type, pattern in self.CARD_PATTERNS.items():
            if re.match(pattern['pattern'], number):
                return card_type
        
        # Fallback: check prefixes
        for card_type, pattern in self.CARD_PATTERNS.items():
            for prefix in pattern['prefixes']:
                if number.startswith(prefix) and len(number) in pattern['lengths']:
                    return card_type
        
        return None
    
    def _get_valid_lengths(self, card_type: Optional[str]) -> List[int]:
        """Get valid lengths for a card type."""
        if card_type and card_type in self.CARD_PATTERNS:
            return self.CARD_PATTERNS[card_type]['lengths']
        # Generic valid lengths
        return [13, 14, 15, 16, 17, 18, 19]
    
    def _get_test_cards(self) -> set:
        """Get known test card numbers."""
        return {
            '4111111111111111',  # Visa test
            '4242424242424242',  # Stripe Visa test
            '5555555555554444',  # Mastercard test
            '5105105105105100',  # Mastercard test
            '378282246310005',   # Amex test
            '371449635398431',   # Amex test
            '6011111111111117',  # Discover test
            '6011000990139424',  # Discover test
            '30569309025904',    # Diners test
            '38520000023237',    # Diners test
            '3530111333300000',  # JCB test
            '3566002020360505',  # JCB test
        }
    
    def _update_stats(self, is_valid: bool, card_type: Optional[str], issues: List[ValidationIssue]) -> None:
        """Update internal statistics."""
        self._stats['total_validated'] += 1
        
        if is_valid:
            self._stats['valid'] += 1
        else:
            self._stats['invalid'] += 1
        
        if card_type:
            self._stats['by_type'][card_type] = self._stats['by_type'].get(card_type, 0) + 1
        
        for issue in issues:
            if issue.severity == ValidationSeverity.ERROR:
                self._stats['by_error'][issue.code] = self._stats['by_error'].get(issue.code, 0) + 1
    
    def get_stats(self) -> Dict[str, Any]:
        """Get validation statistics."""
        return {
            **self._stats,
            'validity_rate': self._stats['valid'] / max(1, self._stats['total_validated']) * 100,
        }
    
    def reset_stats(self) -> None:
        """Reset statistics."""
        self._stats = {
            'total_validated': 0,
            'valid': 0,
            'invalid': 0,
            'by_type': {},
            'by_error': {},
        }
