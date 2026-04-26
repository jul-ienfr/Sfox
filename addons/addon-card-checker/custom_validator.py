"""
Custom Validator - Configurable validation rules for card data.
Provides extensible validation with custom rules.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.custom_validator")


class Severity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"       # Prevents import
    WARNING = "warning"   # Allows import with warning
    INFO = "info"         # Informational only


@dataclass
class ValidationRule:
    """A single validation rule."""
    name: str
    field: str
    check: Callable[[Dict[str, Any]], Tuple[bool, Optional[str]]]
    severity: Severity = Severity.ERROR
    enabled: bool = True
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'name': self.name,
            'field': self.field,
            'severity': self.severity.value,
            'enabled': self.enabled,
            'description': self.description
        }


@dataclass
class ValidationIssue:
    """A validation issue found during checking."""
    field: str
    rule: str
    message: str
    severity: Severity

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'field': self.field,
            'rule': self.rule,
            'message': self.message,
            'severity': self.severity.value
        }


@dataclass
class ValidationResult:
    """Result of validating a card."""
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    info: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'is_valid': self.is_valid,
            'issues': [i.to_dict() for i in self.issues],
            'warnings': self.warnings,
            'info': self.info
        }


class CustomValidator:
    """
    Configurable validator for card data with custom rules.
    
    Features:
    - Built-in validation rules
    - Custom rule support
    - Enable/disable individual rules
    - Multiple severity levels
    - Configurable per user/system
    """

    # Default built-in rules
    DEFAULT_RULES = [
        ValidationRule(
            name='luhn_check',
            field='number',
            check=lambda c: CustomValidator._check_luhn(c),
            severity=Severity.ERROR,
            description='Validates card number using Luhn algorithm'
        ),
        ValidationRule(
            name='number_length',
            field='number',
            check=lambda c: CustomValidator._check_number_length(c),
            severity=Severity.ERROR,
            description='Validates card number length (13-19 digits)'
        ),
        ValidationRule(
            name='not_expired',
            field='expiry',
            check=lambda c: CustomValidator._check_not_expired(c),
            severity=Severity.ERROR,
            description='Validates card is not expired'
        ),
        ValidationRule(
            name='valid_expiry',
            field='expiry',
            check=lambda c: CustomValidator._check_valid_expiry(c),
            severity=Severity.ERROR,
            description='Validates expiry date format and values'
        ),
        ValidationRule(
            name='cvv_length',
            field='cvv',
            check=lambda c: CustomValidator._check_cvv_length(c),
            severity=Severity.WARNING,
            description='Validates CVV length (3 for most cards, 4 for Amex)'
        ),
        ValidationRule(
            name='no_test_cards',
            field='number',
            check=lambda c: CustomValidator._check_not_test_card(c),
            severity=Severity.WARNING,
            description='Flags known test card numbers'
        ),
        ValidationRule(
            name='has_name',
            field='cardholder_name',
            check=lambda c: CustomValidator._check_has_name(c),
            severity=Severity.INFO,
            description='Checks for cardholder name presence'
        ),
    ]

    # Test card prefixes
    TEST_PREFIXES = [
        '400000', '422222',  # Visa test
        '510000', '520000', '530000', '540000', '550000',  # Mastercard test
        '34', '37',  # Amex test
        '601100',  # Discover test
    ]

    def __init__(self, rules: Optional[List[ValidationRule]] = None):
        """
        Initialize CustomValidator.
        
        Args:
            rules: Custom validation rules (uses defaults if None)
        """
        self.rules = rules or [rule for rule in self.DEFAULT_RULES]

    def validate(self, card_data: Dict[str, Any]) -> ValidationResult:
        """
        Validate a card against all enabled rules.
        
        Args:
            card_data: Card data to validate
            
        Returns:
            ValidationResult with issues and validity
        """
        result = ValidationResult(is_valid=True)
        
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            try:
                passed, message = rule.check(card_data)
                
                if not passed:
                    issue = ValidationIssue(
                        field=rule.field,
                        rule=rule.name,
                        message=message or f"Rule '{rule.name}' failed",
                        severity=rule.severity
                    )
                    result.issues.append(issue)
                    
                    # Update validity based on severity
                    if rule.severity == Severity.ERROR:
                        result.is_valid = False
                    elif rule.severity == Severity.WARNING:
                        result.warnings.append(message or f"Rule '{rule.name}' failed")
                    else:
                        result.info.append(message or f"Rule '{rule.name}' failed")
                        
            except Exception as e:
                logger.error(f"Error executing rule {rule.name}: {e}")
                result.issues.append(ValidationIssue(
                    field=rule.field,
                    rule=rule.name,
                    message=f"Rule execution error: {str(e)}",
                    severity=Severity.WARNING
                ))
        
        return result

    def validate_batch(
        self,
        cards: List[Dict[str, Any]]
    ) -> List[ValidationResult]:
        """
        Validate multiple cards.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            List of ValidationResult objects
        """
        return [self.validate(card) for card in cards]

    def add_rule(self, rule: ValidationRule) -> None:
        """Add a new validation rule."""
        # Remove existing rule with same name
        self.rules = [r for r in self.rules if r.name != rule.name]
        self.rules.append(rule)

    def remove_rule(self, name: str) -> bool:
        """Remove a validation rule by name."""
        initial_count = len(self.rules)
        self.rules = [r for r in self.rules if r.name != name]
        return len(self.rules) < initial_count

    def toggle_rule(self, name: str, enabled: bool = None) -> bool:
        """
        Toggle a rule on/off.
        
        Args:
            name: Rule name
            enabled: Force to specific state, or toggle if None
            
        Returns:
            True if rule was found and toggled
        """
        for rule in self.rules:
            if rule.name == name:
                if enabled is None:
                    rule.enabled = not rule.enabled
                else:
                    rule.enabled = enabled
                return True
        return False

    def get_rules_config(self) -> List[Dict[str, Any]]:
        """Get current rules configuration."""
        return [rule.to_dict() for rule in self.rules]

    def set_rules_config(self, config: List[Dict[str, Any]]) -> None:
        """Update rules from configuration."""
        for rule_config in config:
            name = rule_config.get('name')
            if name:
                for rule in self.rules:
                    if rule.name == name:
                        rule.enabled = rule_config.get('enabled', rule.enabled)
                        if 'severity' in rule_config:
                            rule.severity = Severity(rule_config['severity'])
                        break

    # ==================== Built-in check methods ====================

    @staticmethod
    def _check_luhn(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check Luhn validation."""
        number = card.get('number', '')
        number = str(number).replace(' ', '').replace('-', '')
        
        if not number:
            return False, "Missing card number"
        
        if not number.isdigit():
            return False, "Card number contains non-digit characters"
        
        if len(number) < 13:
            return False, "Card number too short for Luhn check"
        
        # Luhn algorithm
        total = 0
        reverse_digits = number[::-1]
        
        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        
        if total % 10 != 0:
            return False, "Card number failed Luhn validation"
        
        return True, None

    @staticmethod
    def _check_number_length(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check card number length."""
        number = card.get('number', '')
        number = str(number).replace(' ', '').replace('-', '')
        
        if not number:
            return False, "Missing card number"
        
        length = len(number)
        if length < 13:
            return False, f"Card number too short: {length} digits (minimum 13)"
        
        if length > 19:
            return False, f"Card number too long: {length} digits (maximum 19)"
        
        return True, None

    @staticmethod
    def _check_not_expired(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check if card is not expired."""
        month = card.get('expiry_month') or card.get('exp_month')
        year = card.get('expiry_year') or card.get('exp_year')
        
        if not month or not year:
            return False, "Missing expiry date"
        
        try:
            month = int(str(month).strip())
            year = int(str(year).strip())
            
            # Normalize 2-digit years
            if year < 100:
                year += 2000 if year > 50 else 1900
            
            today = datetime.now()
            
            # Compare
            if year < today.year:
                return False, f"Card expired in {year}"
            
            if year == today.year and month < today.month:
                return False, f"Card expired in {month}/{year}"
            
            return True, None
            
        except (ValueError, TypeError):
            return False, "Invalid expiry date format"

    @staticmethod
    def _check_valid_expiry(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check if expiry date is valid."""
        month = card.get('expiry_month') or card.get('exp_month')
        year = card.get('expiry_year') or card.get('exp_year')
        
        if not month or not year:
            return False, "Missing expiry date components"
        
        try:
            month = int(str(month).strip())
            year = int(str(year).strip())
            
            # Validate month
            if month < 1 or month > 12:
                return False, f"Invalid month: {month} (must be 1-12)"
            
            # Validate year (reasonable range)
            current_year = datetime.now().year
            if year < 2000 or year > current_year + 20:
                return False, f"Suspicious year: {year}"
            
            return True, None
            
        except (ValueError, TypeError):
            return False, "Invalid expiry date format"

    @staticmethod
    def _check_cvv_length(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check CVV length."""
        cvv = card.get('cvv') or card.get('cvc')
        
        if not cvv:
            return True, None  # CVV is optional
        
        cvv = str(cvv).strip()
        cvv = re.sub(r'[^\d]', '', cvv)
        
        if not cvv:
            return True, None
        
        # Determine expected length
        card_type = card.get('type', 'unknown').lower()
        expected_length = 4 if card_type == 'amex' else 3
        
        if len(cvv) != expected_length:
            return False, f"CVV length mismatch: expected {expected_length}, got {len(cvv)}"
        
        return True, None

    @staticmethod
    def _check_not_test_card(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check if card is a known test card."""
        number = card.get('number', '')
        number = str(number).replace(' ', '').replace('-', '')
        
        if not number:
            return True, None
        
        for prefix in CustomValidator.TEST_PREFIXES:
            if number.startswith(prefix):
                return False, f"Test card detected (starts with {prefix})"
        
        return True, None

    @staticmethod
    def _check_has_name(card: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Check if cardholder name is present."""
        name = (
            card.get('cardholder_name') or 
            card.get('name') or 
            card.get('holder') or ''
        )
        
        if not name or not str(name).strip():
            return False, "No cardholder name provided"
        
        name_str = str(name).strip()

        # Check for placeholder values
        placeholders = ['test', 'unknown', 'n/a', 'none', 'xxx']
        if name_str.lower() in placeholders:
            return False, "Placeholder name detected"

        # Check max length
        if len(name_str) > 100:
            return False, "Cardholder name too long (max 100)"

        return True, None


# Convenience functions
def validate_card(
    card_data: Dict[str, Any],
    rules: Optional[List[ValidationRule]] = None
) -> ValidationResult:
    """
    Convenience function to validate a single card.
    
    Args:
        card_data: Card data to validate
        rules: Custom rules (uses defaults if None)
        
    Returns:
        ValidationResult
    """
    validator = CustomValidator(rules)
    return validator.validate(card_data)


def is_valid_card(card_data: Dict[str, Any]) -> bool:
    """
    Convenience function to check if a card is valid.
    
    Args:
        card_data: Card data to validate
        
    Returns:
        True if valid
    """
    result = validate_card(card_data)
    return result.is_valid


def create_rule(
    name: str,
    field: str,
    check: Callable[[Dict[str, Any]], Tuple[bool, Optional[str]]],
    severity: Severity = Severity.ERROR,
    description: str = ""
) -> ValidationRule:
    """
    Convenience function to create a validation rule.
    
    Args:
        name: Rule name
        field: Field to check
        check: Validation function
        severity: Issue severity
        description: Rule description
        
    Returns:
        ValidationRule instance
    """
    return ValidationRule(
        name=name,
        field=field,
        check=check,
        severity=severity,
        description=description
    )
