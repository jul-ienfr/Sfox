"""
Completeness Checker - Analyzes data completeness and suggests enrichment.
"""

from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, field
from enum import Enum


class FieldImportance(Enum):
    """Importance level for fields."""
    CRITICAL = "critical"       # Required for basic functionality
    IMPORTANT = "important"     # Highly recommended
    USEFUL = "useful"          # Nice to have
    OPTIONAL = "optional"      # Extra data


@dataclass
class FieldInfo:
    """Information about a field."""
    name: str
    importance: FieldImportance
    weight: float  # Weight for completeness calculation
    description: str = ""
    alternatives: List[str] = field(default_factory=list)
    validation_hint: Optional[str] = None


@dataclass
class CompletenessResult:
    """Result of completeness check."""
    card: Dict[str, Any]
    score: float  # 0-100
    present_fields: List[str]
    missing_fields: List[FieldInfo]
    empty_fields: List[str]
    grade: str  # A, B, C, D, F
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'score': round(self.score, 1),
            'grade': self.grade,
            'present_fields': self.present_fields,
            'missing_fields': [f.name for f in self.missing_fields],
            'empty_fields': self.empty_fields,
        }


@dataclass
class EnrichmentSuggestion:
    """Suggestion for enriching card data."""
    field: str
    source: str
    reason: str
    priority: int  # 1-5, 1 being highest
    method: Optional[str] = None


class CompletenessChecker:
    """
    Checks data completeness and provides enrichment suggestions.
    """
    
    # Field definitions with importance and weight
    FIELD_DEFINITIONS: Dict[str, FieldInfo] = {
        'number': FieldInfo(
            name='number',
            importance=FieldImportance.CRITICAL,
            weight=25.0,
            description='Card number (PAN)',
            alternatives=['card_number', 'pan'],
        ),
        'exp_month': FieldInfo(
            name='exp_month',
            importance=FieldImportance.CRITICAL,
            weight=12.5,
            description='Expiry month',
            alternatives=['expiry_month', 'month'],
        ),
        'exp_year': FieldInfo(
            name='exp_year',
            importance=FieldImportance.CRITICAL,
            weight=12.5,
            description='Expiry year',
            alternatives=['expiry_year', 'year'],
        ),
        'cvv': FieldInfo(
            name='cvv',
            importance=FieldImportance.CRITICAL,
            weight=15.0,
            description='Security code (CVV/CVC)',
            alternatives=['cvc', 'cvv2', 'security_code'],
        ),
        'holder_name': FieldInfo(
            name='holder_name',
            importance=FieldImportance.IMPORTANT,
            weight=10.0,
            description='Cardholder name',
            alternatives=['cardholder', 'name', 'card_holder'],
        ),
        'billing_address': FieldInfo(
            name='billing_address',
            importance=FieldImportance.IMPORTANT,
            weight=5.0,
            description='Billing street address',
            alternatives=['address', 'street'],
        ),
        'city': FieldInfo(
            name='city',
            importance=FieldImportance.IMPORTANT,
            weight=3.0,
            description='Billing city',
            alternatives=['billing_city'],
        ),
        'state': FieldInfo(
            name='state',
            importance=FieldImportance.USEFUL,
            weight=2.0,
            description='Billing state/province',
            alternatives=['province', 'region'],
        ),
        'zip_code': FieldInfo(
            name='zip_code',
            importance=FieldImportance.IMPORTANT,
            weight=5.0,
            description='Postal/ZIP code',
            alternatives=['zip', 'postal_code', 'postcode'],
        ),
        'country': FieldInfo(
            name='country',
            importance=FieldImportance.IMPORTANT,
            weight=3.0,
            description='Country code',
            alternatives=['country_code'],
        ),
        'phone': FieldInfo(
            name='phone',
            importance=FieldImportance.USEFUL,
            weight=2.0,
            description='Phone number',
            alternatives=['phone_number', 'mobile'],
        ),
        'email': FieldInfo(
            name='email',
            importance=FieldImportance.USEFUL,
            weight=2.0,
            description='Email address',
            alternatives=['email_address'],
        ),
        'bank': FieldInfo(
            name='bank',
            importance=FieldImportance.USEFUL,
            weight=1.5,
            description='Issuing bank name',
            alternatives=['issuer', 'bank_name'],
        ),
        'card_type': FieldInfo(
            name='card_type',
            importance=FieldImportance.USEFUL,
            weight=1.5,
            description='Card brand (Visa, MC, etc)',
            alternatives=['brand', 'type'],
        ),
    }
    
    def __init__(self, custom_fields: Optional[Dict[str, FieldInfo]] = None):
        """
        Initialize completeness checker.
        
        Args:
            custom_fields: Additional field definitions
        """
        self.fields = dict(self.FIELD_DEFINITIONS)
        if custom_fields:
            self.fields.update(custom_fields)
        
        self._total_weight = sum(f.weight for f in self.fields.values())
        self._stats = {
            'total_checked': 0,
            'average_score': 0.0,
            'grade_distribution': {'A': 0, 'B': 0, 'C': 0, 'D': 0, 'F': 0},
            'field_presence': {name: 0 for name in self.fields},
        }
    
    def check_completeness(self, card: Dict[str, Any]) -> CompletenessResult:
        """
        Check completeness of a card record.
        
        Args:
            card: Card data dictionary
            
        Returns:
            CompletenessResult with score and details
        """
        present_fields: List[str] = []
        missing_fields: List[FieldInfo] = []
        empty_fields: List[str] = []
        weighted_score = 0.0
        
        for field_name, field_info in self.fields.items():
            # Check if field is present (including alternatives)
            value = self._get_field_value(card, field_name, field_info.alternatives)
            
            if value is not None:
                if self._is_empty(value):
                    empty_fields.append(field_name)
                else:
                    present_fields.append(field_name)
                    weighted_score += field_info.weight
                    self._stats['field_presence'][field_name] += 1
            else:
                missing_fields.append(field_info)
        
        # Calculate score (0-100)
        score = (weighted_score / self._total_weight) * 100
        
        # Determine grade
        grade = self._calculate_grade(score, missing_fields)
        
        # Update stats
        self._update_stats(score, grade)
        
        return CompletenessResult(
            card=card,
            score=score,
            present_fields=present_fields,
            missing_fields=missing_fields,
            empty_fields=empty_fields,
            grade=grade,
        )
    
    def get_missing_fields(self, card: Dict[str, Any]) -> List[str]:
        """
        Get list of missing field names.
        
        Args:
            card: Card data dictionary
            
        Returns:
            List of missing field names
        """
        result = self.check_completeness(card)
        return [f.name for f in result.missing_fields]
    
    def suggest_enrichment(self, card: Dict[str, Any]) -> List[EnrichmentSuggestion]:
        """
        Suggest ways to enrich card data.
        
        Args:
            card: Card data dictionary
            
        Returns:
            List of enrichment suggestions sorted by priority
        """
        result = self.check_completeness(card)
        suggestions: List[EnrichmentSuggestion] = []
        
        # Get card number for BIN lookup suggestions
        number = self._get_field_value(card, 'number', ['card_number', 'pan'])
        bin_prefix = str(number)[:6] if number else None
        
        for field_info in result.missing_fields:
            suggestion = self._generate_suggestion(field_info, card, bin_prefix)
            if suggestion:
                suggestions.append(suggestion)
        
        # Add suggestions for empty fields
        for empty_field in result.empty_fields:
            field_info = self.fields.get(empty_field)
            if field_info:
                suggestion = self._generate_suggestion(field_info, card, bin_prefix)
                if suggestion:
                    suggestion.reason = f"Field '{empty_field}' exists but is empty"
                    suggestions.append(suggestion)
        
        # Sort by priority (lowest number = highest priority)
        suggestions.sort(key=lambda s: s.priority)
        
        return suggestions
    
    def batch_check(self, cards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Check completeness for a batch of cards.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            Summary statistics and per-card results
        """
        results: List[CompletenessResult] = []
        
        for card in cards:
            result = self.check_completeness(card)
            results.append(result)
        
        # Calculate summary
        scores = [r.score for r in results]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        # Field presence rates
        field_rates = {}
        for field_name in self.fields:
            present_count = sum(1 for r in results if field_name in r.present_fields)
            field_rates[field_name] = (present_count / len(cards) * 100) if cards else 0
        
        # Grade distribution
        grade_dist = {'A': 0, 'B': 0, 'C': 0, 'D': 0, 'F': 0}
        for result in results:
            grade_dist[result.grade] += 1
        
        # Most commonly missing fields
        missing_counts: Dict[str, int] = {}
        for result in results:
            for field_info in result.missing_fields:
                missing_counts[field_info.name] = missing_counts.get(field_info.name, 0) + 1
        
        commonly_missing = sorted(
            missing_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )[:10]
        
        return {
            'total_cards': len(cards),
            'average_score': round(avg_score, 1),
            'min_score': round(min(scores), 1) if scores else 0,
            'max_score': round(max(scores), 1) if scores else 0,
            'grade_distribution': grade_dist,
            'field_presence_rates': {k: round(v, 1) for k, v in field_rates.items()},
            'commonly_missing': [{'field': f, 'count': c, 'rate': round(c/len(cards)*100, 1)} 
                                for f, c in commonly_missing] if cards else [],
            'results': [r.to_dict() for r in results],
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get completeness checking statistics."""
        total = self._stats['total_checked']
        return {
            **self._stats,
            'field_presence_rates': {
                k: (v / total * 100) if total > 0 else 0
                for k, v in self._stats['field_presence'].items()
            },
        }
    
    def reset_stats(self) -> None:
        """Reset statistics."""
        self._stats = {
            'total_checked': 0,
            'average_score': 0.0,
            'grade_distribution': {'A': 0, 'B': 0, 'C': 0, 'D': 0, 'F': 0},
            'field_presence': {name: 0 for name in self.fields},
        }
    
    def get_field_importance(self, field_name: str) -> Optional[FieldImportance]:
        """Get importance level for a field."""
        field_info = self.fields.get(field_name)
        return field_info.importance if field_info else None
    
    def get_required_fields(self) -> List[str]:
        """Get list of critical (required) fields."""
        return [
            name for name, info in self.fields.items()
            if info.importance == FieldImportance.CRITICAL
        ]
    
    # Private helper methods
    
    def _get_field_value(
        self,
        card: Dict[str, Any],
        field_name: str,
        alternatives: List[str],
    ) -> Any:
        """Get field value, checking alternatives."""
        if field_name in card:
            return card[field_name]
        
        for alt in alternatives:
            if alt in card:
                return card[alt]
        
        return None
    
    def _is_empty(self, value: Any) -> bool:
        """Check if a value is effectively empty."""
        if value is None:
            return True
        if isinstance(value, str):
            return value.strip() == ''
        if isinstance(value, (list, dict)):
            return len(value) == 0
        return False
    
    def _calculate_grade(
        self,
        score: float,
        missing_fields: List[FieldInfo],
    ) -> str:
        """Calculate grade based on score and missing critical fields."""
        # Check for missing critical fields
        missing_critical = [
            f for f in missing_fields
            if f.importance == FieldImportance.CRITICAL
        ]
        
        # If any critical field is missing, cap at C
        if missing_critical:
            if score >= 50:
                return 'C'
            elif score >= 25:
                return 'D'
            else:
                return 'F'
        
        # Standard grade calculation
        if score >= 90:
            return 'A'
        elif score >= 75:
            return 'B'
        elif score >= 60:
            return 'C'
        elif score >= 40:
            return 'D'
        else:
            return 'F'
    
    def _update_stats(self, score: float, grade: str) -> None:
        """Update internal statistics."""
        total = self._stats['total_checked']
        current_avg = self._stats['average_score']
        
        self._stats['total_checked'] += 1
        self._stats['average_score'] = (current_avg * total + score) / (total + 1)
        self._stats['grade_distribution'][grade] += 1
    
    def _generate_suggestion(
        self,
        field_info: FieldInfo,
        card: Dict[str, Any],
        bin_prefix: Optional[str],
    ) -> Optional[EnrichmentSuggestion]:
        """Generate enrichment suggestion for a missing field."""
        
        # Priority based on importance
        priority_map = {
            FieldImportance.CRITICAL: 1,
            FieldImportance.IMPORTANT: 2,
            FieldImportance.USEFUL: 3,
            FieldImportance.OPTIONAL: 4,
        }
        priority = priority_map.get(field_info.importance, 5)
        
        # Field-specific suggestions
        if field_info.name == 'card_type' and bin_prefix:
            return EnrichmentSuggestion(
                field='card_type',
                source='BIN lookup',
                reason='Card type can be determined from the BIN (first 6 digits)',
                priority=priority,
                method=f'Use BIN database to lookup {bin_prefix[:6]}',
            )
        
        if field_info.name == 'bank' and bin_prefix:
            return EnrichmentSuggestion(
                field='bank',
                source='BIN lookup',
                reason='Issuing bank can be determined from the BIN',
                priority=priority,
                method=f'Use BIN database to lookup issuer for {bin_prefix[:6]}',
            )
        
        if field_info.name == 'country' and bin_prefix:
            return EnrichmentSuggestion(
                field='country',
                source='BIN lookup',
                reason='Country of issuance can be determined from the BIN',
                priority=priority,
                method='BIN lookup or infer from ZIP code format',
            )
        
        if field_info.name in ['city', 'state'] and card.get('zip_code'):
            return EnrichmentSuggestion(
                field=field_info.name,
                source='ZIP code lookup',
                reason=f'{field_info.description} can be derived from ZIP code',
                priority=priority,
                method=f"Use postal code database to lookup {card.get('zip_code')}",
            )
        
        if field_info.name == 'holder_name':
            return EnrichmentSuggestion(
                field='holder_name',
                source='Manual entry',
                reason='Cardholder name is required for most transactions',
                priority=priority,
                method='Request from user or extract from source document',
            )
        
        if field_info.name == 'exp_month' or field_info.name == 'exp_year':
            return EnrichmentSuggestion(
                field=field_info.name,
                source='Manual entry',
                reason='Expiry date is required for card validation',
                priority=1,  # Always high priority
                method='Check source document or request from user',
            )
        
        if field_info.name == 'cvv':
            return EnrichmentSuggestion(
                field='cvv',
                source='Manual entry',
                reason='CVV is required for card-not-present transactions',
                priority=1,
                method='Check source document (cannot be derived)',
            )
        
        # Generic suggestion
        return EnrichmentSuggestion(
            field=field_info.name,
            source='Manual entry',
            reason=f'{field_info.description} improves data quality',
            priority=priority,
            method='Add from source data if available',
        )
