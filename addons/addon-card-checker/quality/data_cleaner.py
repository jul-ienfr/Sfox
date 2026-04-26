"""
Data Cleaner - Cleans and normalizes card data.
"""

import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime
from .validator import CardValidator, ValidationSeverity


@dataclass
class CleaningResult:
    """Result of cleaning a card."""
    original: Dict[str, Any]
    cleaned: Dict[str, Any]
    changes: List[str]
    was_modified: bool
    is_valid: bool


class DataCleaner:
    """
    Cleans and normalizes card data.
    
    Handles:
    - Format normalization
    - Common error correction
    - Invalid data removal
    """
    
    # Common OCR/typo errors in card numbers
    DIGIT_CORRECTIONS = {
        'O': '0', 'o': '0',
        'I': '1', 'l': '1', 'i': '1',
        'Z': '2', 'z': '2',
        'E': '3',
        'A': '4', 'a': '4',
        'S': '5', 's': '5',
        'G': '6', 'g': '6',
        'T': '7',
        'B': '8', 'b': '8',
        'g': '9', 'q': '9',
    }
    
    # Month name to number mapping
    MONTH_NAMES = {
        'jan': 1, 'january': 1,
        'feb': 2, 'february': 2,
        'mar': 3, 'march': 3,
        'apr': 4, 'april': 4,
        'may': 5,
        'jun': 6, 'june': 6,
        'jul': 7, 'july': 7,
        'aug': 8, 'august': 8,
        'sep': 9, 'sept': 9, 'september': 9,
        'oct': 10, 'october': 10,
        'nov': 11, 'november': 11,
        'dec': 12, 'december': 12,
    }
    
    def __init__(self, validator: Optional[CardValidator] = None):
        """
        Initialize cleaner.
        
        Args:
            validator: CardValidator instance for validation
        """
        self.validator = validator or CardValidator(strict_mode=False)
        self._stats = {
            'total_cleaned': 0,
            'modified': 0,
            'unchanged': 0,
            'invalid_removed': 0,
            'fixes_by_type': {},
        }
    
    def clean_card(self, card: Dict[str, Any]) -> CleaningResult:
        """
        Clean a single card record.
        
        Args:
            card: Card data dictionary
            
        Returns:
            CleaningResult with original, cleaned data and changes
        """
        original = dict(card)
        cleaned = dict(card)
        changes: List[str] = []
        
        # 1. Normalize card number
        number_changes = self._clean_number(cleaned)
        changes.extend(number_changes)
        
        # 2. Normalize expiry
        expiry_changes = self._clean_expiry(cleaned)
        changes.extend(expiry_changes)
        
        # 3. Clean CVV
        cvv_changes = self._clean_cvv(cleaned)
        changes.extend(cvv_changes)
        
        # 4. Clean holder name
        name_changes = self._clean_holder_name(cleaned)
        changes.extend(name_changes)
        
        # 5. Normalize field names
        field_changes = self._normalize_field_names(cleaned)
        changes.extend(field_changes)
        
        # 6. Clean metadata
        meta_changes = self._clean_metadata(cleaned)
        changes.extend(meta_changes)
        
        # Validate cleaned card
        result = self.validator.validate_card(cleaned)
        
        # Update stats
        self._stats['total_cleaned'] += 1
        if changes:
            self._stats['modified'] += 1
        else:
            self._stats['unchanged'] += 1
        
        for change in changes:
            fix_type = change.split(':')[0] if ':' in change else change
            self._stats['fixes_by_type'][fix_type] = self._stats['fixes_by_type'].get(fix_type, 0) + 1
        
        return CleaningResult(
            original=original,
            cleaned=cleaned,
            changes=changes,
            was_modified=len(changes) > 0,
            is_valid=result.is_valid,
        )
    
    def normalize_format(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize card data to standard format.
        
        Args:
            card: Card data dictionary
            
        Returns:
            Normalized card dictionary
        """
        normalized = {}
        
        # Card number
        number = card.get('number') or card.get('card_number') or card.get('pan') or ''
        number = str(number).replace(' ', '').replace('-', '')
        normalized['number'] = number
        
        # Expiry
        exp_month = card.get('exp_month') or card.get('expiry_month') or card.get('month')
        exp_year = card.get('exp_year') or card.get('expiry_year') or card.get('year')
        
        # Try to extract from combined expiry
        if not exp_month or not exp_year:
            expiry = card.get('expiry') or card.get('exp') or card.get('expiration')
            if expiry:
                exp_month, exp_year = self._parse_combined_expiry(str(expiry))
        
        if exp_month:
            try:
                normalized['exp_month'] = int(exp_month)
            except ValueError:
                normalized['exp_month'] = self._parse_month(str(exp_month))
        
        if exp_year:
            try:
                year = int(exp_year)
                if year < 100:
                    year += 2000
                normalized['exp_year'] = year
            except ValueError:
                normalized['exp_year'] = None
        
        # CVV
        cvv = card.get('cvv') or card.get('cvc') or card.get('security_code') or card.get('cvv2')
        if cvv:
            normalized['cvv'] = str(cvv).strip()
        
        # Holder name
        name = card.get('holder_name') or card.get('cardholder') or card.get('name') or card.get('card_holder')
        if name:
            normalized['holder_name'] = self._normalize_name(str(name))
        
        # Billing info
        for field in ['billing_address', 'address', 'street']:
            if card.get(field):
                normalized['billing_address'] = str(card[field]).strip()
                break
        
        for field in ['zip_code', 'zip', 'postal_code', 'postcode']:
            if card.get(field):
                normalized['zip_code'] = str(card[field]).strip().upper()
                break
        
        for field in ['city', 'billing_city']:
            if card.get(field):
                normalized['city'] = str(card[field]).strip().title()
                break
        
        for field in ['state', 'province', 'region']:
            if card.get(field):
                normalized['state'] = str(card[field]).strip().upper()
                break
        
        for field in ['country', 'country_code']:
            if card.get(field):
                normalized['country'] = str(card[field]).strip().upper()
                break
        
        # Preserve other fields
        preserved_fields = ['id', 'created_at', 'updated_at', 'status', 'source', 'tags', 'notes']
        for field in preserved_fields:
            if field in card:
                normalized[field] = card[field]
        
        return normalized
    
    def fix_common_errors(self, card: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
        """
        Fix common errors in card data.
        
        Args:
            card: Card data dictionary
            
        Returns:
            Tuple of (fixed card, list of fixes applied)
        """
        fixed = dict(card)
        fixes: List[str] = []
        
        # Fix OCR errors in card number
        number = str(fixed.get('number', fixed.get('card_number', '')))
        original_number = number
        
        for wrong, correct in self.DIGIT_CORRECTIONS.items():
            if wrong in number:
                number = number.replace(wrong, correct)
        
        if number != original_number:
            fixed['number'] = number
            fixes.append(f"ocr_fix: corrected characters in card number")
        
        # Fix swapped month/year
        exp_month = fixed.get('exp_month')
        exp_year = fixed.get('exp_year')
        
        if exp_month and exp_year:
            try:
                month = int(exp_month)
                year = int(exp_year)
                
                # If month looks like a year and year looks like a month
                if month > 12 and 1 <= year <= 12:
                    fixed['exp_month'] = year
                    fixed['exp_year'] = month
                    fixes.append(f"swap_fix: swapped month and year")
            except ValueError:
                pass
        
        # Fix 2-digit year
        if exp_year:
            try:
                year = int(exp_year)
                if 0 <= year < 100:
                    fixed['exp_year'] = 2000 + year
                    fixes.append(f"year_fix: converted 2-digit year to 4-digit")
            except ValueError:
                pass
        
        # Fix CVV with leading zeros stripped
        cvv = fixed.get('cvv')
        if cvv:
            cvv_str = str(cvv)
            # If CVV is numeric and too short, might have lost leading zeros
            if cvv_str.isdigit() and len(cvv_str) < 3:
                fixed['cvv'] = cvv_str.zfill(3)
                fixes.append(f"cvv_fix: restored leading zeros")
        
        # Fix common BIN typos
        number = str(fixed.get('number', ''))
        common_bin_fixes = {
            '4111111111111111': None,  # Test card, leave as is
            '4000': '4',  # Common prefix
        }
        
        # Fix Luhn checksum if possible
        if number and len(number) >= 15:
            validator = CardValidator()
            luhn_valid, _ = validator.validate_luhn(number)
            
            if not luhn_valid:
                # Try fixing last digit
                corrected = self._fix_luhn_checksum(number)
                if corrected and corrected != number:
                    fixed['number'] = corrected
                    fixes.append(f"luhn_fix: corrected check digit")
        
        return fixed, fixes
    
    def remove_invalid(
        self,
        cards: List[Dict[str, Any]],
        keep_fixable: bool = True,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Remove invalid cards from a list.
        
        Args:
            cards: List of card dictionaries
            keep_fixable: If True, try to fix cards before removing
            
        Returns:
            Tuple of (valid cards, removed cards)
        """
        valid_cards: List[Dict[str, Any]] = []
        removed_cards: List[Dict[str, Any]] = []
        
        for card in cards:
            if keep_fixable:
                # Try to clean and fix
                result = self.clean_card(card)
                if result.is_valid:
                    valid_cards.append(result.cleaned)
                else:
                    removed_cards.append(card)
                    self._stats['invalid_removed'] += 1
            else:
                # Just validate without fixing
                validation = self.validator.validate_card(card)
                if validation.is_valid:
                    valid_cards.append(card)
                else:
                    removed_cards.append(card)
                    self._stats['invalid_removed'] += 1
        
        return valid_cards, removed_cards
    
    def batch_clean(
        self,
        cards: List[Dict[str, Any]],
        normalize: bool = True,
        fix_errors: bool = True,
    ) -> List[CleaningResult]:
        """
        Clean a batch of cards.
        
        Args:
            cards: List of card dictionaries
            normalize: Whether to normalize format
            fix_errors: Whether to fix common errors
            
        Returns:
            List of CleaningResult objects
        """
        results: List[CleaningResult] = []
        
        for card in cards:
            if normalize:
                card = self.normalize_format(card)
            
            if fix_errors:
                card, fixes = self.fix_common_errors(card)
                result = self.clean_card(card)
                result.changes.extend(fixes)
            else:
                result = self.clean_card(card)
            
            results.append(result)
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cleaning statistics."""
        return {
            **self._stats,
            'modification_rate': (
                self._stats['modified'] / max(1, self._stats['total_cleaned']) * 100
            ),
        }
    
    def reset_stats(self) -> None:
        """Reset statistics."""
        self._stats = {
            'total_cleaned': 0,
            'modified': 0,
            'unchanged': 0,
            'invalid_removed': 0,
            'fixes_by_type': {},
        }
    
    # Private helper methods
    
    def _clean_number(self, card: Dict[str, Any]) -> List[str]:
        """Clean card number."""
        changes = []
        
        # Get number from various possible fields
        number = None
        for field in ['number', 'card_number', 'pan', 'cc_number']:
            if card.get(field):
                number = str(card[field])
                if field != 'number':
                    card['number'] = number
                    del card[field]
                    changes.append(f"field_rename: {field} -> number")
                break
        
        if not number:
            return changes
        
        # Remove spaces, dashes, and other separators
        original = number
        number = re.sub(r'[\s\-\.\,]+', '', number)
        
        if number != original:
            card['number'] = number
            changes.append(f"format_clean: removed separators from number")
        
        return changes
    
    def _clean_expiry(self, card: Dict[str, Any]) -> List[str]:
        """Clean expiry date."""
        changes = []
        
        # Try to extract from combined expiry field
        for expiry_field in ['expiry', 'exp', 'expiration', 'exp_date']:
            if card.get(expiry_field):
                month, year = self._parse_combined_expiry(str(card[expiry_field]))
                if month and year:
                    card['exp_month'] = month
                    card['exp_year'] = year
                    del card[expiry_field]
                    changes.append(f"expiry_split: split combined expiry into month/year")
                break
        
        # Normalize month
        if card.get('exp_month'):
            try:
                month = int(card['exp_month'])
                if month < 1:
                    month = 1
                    changes.append(f"month_fix: corrected invalid month to 1")
                elif month > 12:
                    # Might be year, check if exp_year looks like month
                    exp_year = card.get('exp_year')
                    if exp_year and 1 <= int(exp_year) <= 12:
                        card['exp_month'], card['exp_year'] = int(exp_year), month
                        changes.append(f"expiry_swap: swapped month and year")
                        month = card['exp_month']
                    else:
                        month = 12
                        changes.append(f"month_fix: corrected invalid month to 12")
                card['exp_month'] = month
            except ValueError:
                # Try parsing as month name
                parsed = self._parse_month(str(card['exp_month']))
                if parsed:
                    card['exp_month'] = parsed
                    changes.append(f"month_parse: converted month name to number")
        
        # Normalize year
        if card.get('exp_year'):
            try:
                year = int(card['exp_year'])
                if year < 100:
                    year += 2000
                    card['exp_year'] = year
                    changes.append(f"year_expand: expanded 2-digit year")
            except ValueError:
                pass
        
        return changes
    
    def _clean_cvv(self, card: Dict[str, Any]) -> List[str]:
        """Clean CVV."""
        changes = []
        
        # Get CVV from various fields
        cvv = None
        for field in ['cvv', 'cvc', 'cvv2', 'cvc2', 'security_code']:
            if card.get(field):
                cvv = str(card[field]).strip()
                if field != 'cvv':
                    card['cvv'] = cvv
                    del card[field]
                    changes.append(f"field_rename: {field} -> cvv")
                break
        
        if cvv:
            # Remove non-digits
            cleaned = re.sub(r'\D', '', cvv)
            if cleaned != cvv:
                card['cvv'] = cleaned
                changes.append(f"cvv_clean: removed non-digit characters")
        
        return changes
    
    def _clean_holder_name(self, card: Dict[str, Any]) -> List[str]:
        """Clean holder name."""
        changes = []
        
        # Get name from various fields
        name = None
        for field in ['holder_name', 'cardholder', 'name', 'card_holder', 'cardholder_name']:
            if card.get(field):
                name = str(card[field])
                if field != 'holder_name':
                    card['holder_name'] = name
                    del card[field]
                    changes.append(f"field_rename: {field} -> holder_name")
                break
        
        if name:
            # Normalize name
            normalized = self._normalize_name(name)
            if normalized != name:
                card['holder_name'] = normalized
                changes.append(f"name_normalize: normalized holder name")
        
        return changes
    
    def _normalize_field_names(self, card: Dict[str, Any]) -> List[str]:
        """Normalize field names to standard format."""
        changes = []
        
        field_mappings = {
            # Number
            'card_number': 'number',
            'pan': 'number',
            'cc_number': 'number',
            'cardnumber': 'number',
            
            # Expiry
            'expiry_month': 'exp_month',
            'expirymonth': 'exp_month',
            'month': 'exp_month',
            'expiry_year': 'exp_year',
            'expiryyear': 'exp_year',
            'year': 'exp_year',
            
            # CVV
            'cvc': 'cvv',
            'cvv2': 'cvv',
            'cvc2': 'cvv',
            'security_code': 'cvv',
            
            # Name
            'cardholder': 'holder_name',
            'card_holder': 'holder_name',
            'cardholder_name': 'holder_name',
            
            # Address
            'address': 'billing_address',
            'street': 'billing_address',
            'zip': 'zip_code',
            'postal_code': 'zip_code',
            'postcode': 'zip_code',
        }
        
        for old_field, new_field in field_mappings.items():
            if old_field in card and new_field not in card:
                card[new_field] = card.pop(old_field)
                changes.append(f"field_rename: {old_field} -> {new_field}")
        
        return changes
    
    def _clean_metadata(self, card: Dict[str, Any]) -> List[str]:
        """Clean metadata fields."""
        changes = []
        
        # Normalize status
        if card.get('status'):
            status = str(card['status']).lower().strip()
            status_mappings = {
                'live': 'live',
                'active': 'live',
                'valid': 'live',
                'dead': 'dead',
                'invalid': 'dead',
                'declined': 'dead',
                'expired': 'expired',
                'unknown': 'unknown',
                'unchecked': 'unchecked',
            }
            normalized_status = status_mappings.get(status, 'unknown')
            if normalized_status != card['status']:
                card['status'] = normalized_status
                changes.append(f"status_normalize: {status} -> {normalized_status}")
        
        # Normalize country code
        if card.get('country'):
            country = str(card['country']).upper().strip()
            # Convert common names to ISO codes
            country_mappings = {
                'USA': 'US',
                'UNITED STATES': 'US',
                'UNITED KINGDOM': 'GB',
                'UK': 'GB',
                'GREAT BRITAIN': 'GB',
            }
            card['country'] = country_mappings.get(country, country)
        
        return changes
    
    def _parse_combined_expiry(self, expiry: str) -> Tuple[Optional[int], Optional[int]]:
        """Parse combined expiry string (e.g., '12/25', '12-2025', '1225')."""
        expiry = expiry.strip()
        
        # Try MM/YY or MM/YYYY
        match = re.match(r'^(\d{1,2})[/\-](\d{2,4})$', expiry)
        if match:
            month = int(match.group(1))
            year = int(match.group(2))
            if year < 100:
                year += 2000
            return month, year
        
        # Try MMYY or MMYYYY
        if expiry.isdigit():
            if len(expiry) == 4:
                return int(expiry[:2]), 2000 + int(expiry[2:])
            elif len(expiry) == 6:
                return int(expiry[:2]), int(expiry[2:])
        
        return None, None
    
    def _parse_month(self, month_str: str) -> Optional[int]:
        """Parse month from string (name or number)."""
        month_str = month_str.lower().strip()
        
        if month_str.isdigit():
            month = int(month_str)
            if 1 <= month <= 12:
                return month
        
        return self.MONTH_NAMES.get(month_str)
    
    def _normalize_name(self, name: str) -> str:
        """Normalize holder name."""
        # Remove extra whitespace
        name = ' '.join(name.split())
        
        # Convert to title case, but preserve common prefixes
        parts = name.split()
        normalized_parts = []
        
        preserve_upper = {'II', 'III', 'IV', 'JR', 'SR', 'MD', 'PHD', 'ESQ'}
        
        for part in parts:
            upper = part.upper()
            if upper in preserve_upper:
                normalized_parts.append(upper)
            else:
                normalized_parts.append(part.title())
        
        return ' '.join(normalized_parts)
    
    def _fix_luhn_checksum(self, number: str) -> Optional[str]:
        """Try to fix Luhn checksum by correcting last digit."""
        if not number or not number.isdigit():
            return None
        
        # Calculate correct check digit
        digits = [int(d) for d in number[:-1]]
        
        # Double every second digit from right (starting from the new last digit)
        for i in range(len(digits) - 1, -1, -2):
            digits[i] *= 2
            if digits[i] > 9:
                digits[i] -= 9
        
        total = sum(digits)
        check_digit = (10 - (total % 10)) % 10
        
        corrected = number[:-1] + str(check_digit)
        
        # Verify the fix worked
        validator = CardValidator()
        is_valid, _ = validator.validate_luhn(corrected)
        
        return corrected if is_valid else None
