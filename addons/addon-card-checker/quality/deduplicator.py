
logger = logging.getLogger("addon-card-checker.deduplicator")
"""
Deduplicator - Identifies and removes duplicate card entries.
"""

from typing import Dict, List, Any, Optional, Callable, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
import hashlib
import logging


class DedupeStrategy(Enum):
    """Deduplication strategies."""
    KEEP_FIRST = "keep_first"       # Keep first occurrence
    KEEP_LAST = "keep_last"         # Keep last occurrence
    KEEP_BEST = "keep_best"         # Keep most complete/recent
    MERGE = "merge"                  # Merge data from duplicates


@dataclass
class DuplicateGroup:
    """A group of duplicate cards."""
    key: str
    cards: List[Dict[str, Any]]
    indices: List[int]
    primary_index: Optional[int] = None
    
    @property
    def count(self) -> int:
        return len(self.cards)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'key': self.key,
            'count': self.count,
            'indices': self.indices,
            'primary_index': self.primary_index,
        }


@dataclass
class DedupeResult:
    """Result of deduplication operation."""
    original_count: int
    unique_count: int
    duplicates_removed: int
    duplicate_groups: List[DuplicateGroup]
    deduplicated_data: List[Dict[str, Any]]
    
    @property
    def duplicate_rate(self) -> float:
        if self.original_count == 0:
            return 0.0
        return (self.duplicates_removed / self.original_count) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'original_count': self.original_count,
            'unique_count': self.unique_count,
            'duplicates_removed': self.duplicates_removed,
            'duplicate_rate': round(self.duplicate_rate, 2),
            'groups': [g.to_dict() for g in self.duplicate_groups],
        }


class Deduplicator:
    """
    Handles deduplication of card data with multiple strategies.
    """
    
    def __init__(self, data: Optional[List[Dict[str, Any]]] = None):
        """
        Initialize deduplicator.
        
        Args:
            data: List of card records to deduplicate
        """
        self.data = data or []
        self._duplicate_groups: List[DuplicateGroup] = []
        self._key_cache: Dict[str, List[int]] = {}
    
    def set_data(self, data: List[Dict[str, Any]]) -> None:
        """Set data to deduplicate."""
        self.data = data
        self._duplicate_groups = []
        self._key_cache = {}
    
    def find_duplicates(
        self,
        key_fields: Optional[List[str]] = None,
        normalize: bool = True,
    ) -> List[DuplicateGroup]:
        """
        Find duplicate entries in the data.
        
        Args:
            key_fields: Fields to use for duplicate detection
                       Default: ['number'] for card number only
            normalize: Whether to normalize values before comparison
            
        Returns:
            List of DuplicateGroup objects
        """
        if not self.data:
            return []
        
        # Default key fields
        if key_fields is None:
            key_fields = ['number', 'card_number']
        
        # Build key index
        self._key_cache = {}
        
        for idx, card in enumerate(self.data):
            key = self._generate_key(card, key_fields, normalize)
            if key:
                if key not in self._key_cache:
                    self._key_cache[key] = []
                self._key_cache[key].append(idx)
        
        # Find groups with duplicates
        self._duplicate_groups = []
        
        for key, indices in self._key_cache.items():
            if len(indices) > 1:
                cards = [self.data[i] for i in indices]
                group = DuplicateGroup(
                    key=key,
                    cards=cards,
                    indices=indices,
                )
                self._duplicate_groups.append(group)
        
        return self._duplicate_groups
    
    def deduplicate(
        self,
        strategy: DedupeStrategy = DedupeStrategy.KEEP_FIRST,
        key_fields: Optional[List[str]] = None,
        quality_scorer: Optional[Callable[[Dict[str, Any]], float]] = None,
    ) -> DedupeResult:
        """
        Deduplicate the data using specified strategy.
        
        Args:
            strategy: How to handle duplicates
            key_fields: Fields to use for duplicate detection
            quality_scorer: Custom function to score card quality (for KEEP_BEST)
            
        Returns:
            DedupeResult with deduplicated data
        """
        if not self.data:
            return DedupeResult(
                original_count=0,
                unique_count=0,
                duplicates_removed=0,
                duplicate_groups=[],
                deduplicated_data=[],
            )
        
        # Find duplicates if not already done
        if not self._duplicate_groups or key_fields:
            self.find_duplicates(key_fields)
        
        # Get indices to keep
        indices_to_remove: Set[int] = set()
        
        for group in self._duplicate_groups:
            primary_idx = self._select_primary(group, strategy, quality_scorer)
            group.primary_index = primary_idx
            
            # Mark others for removal
            for idx in group.indices:
                if idx != primary_idx:
                    indices_to_remove.add(idx)
        
        # Build deduplicated data
        deduplicated = []
        for idx, card in enumerate(self.data):
            if idx not in indices_to_remove:
                # For MERGE strategy, merge data from duplicates
                if strategy == DedupeStrategy.MERGE:
                    for group in self._duplicate_groups:
                        if group.primary_index == idx:
                            card = self._merge_cards(group.cards)
                            break
                deduplicated.append(card)
        
        return DedupeResult(
            original_count=len(self.data),
            unique_count=len(deduplicated),
            duplicates_removed=len(indices_to_remove),
            duplicate_groups=self._duplicate_groups,
            deduplicated_data=deduplicated,
        )
    
    def get_duplicate_stats(self) -> Dict[str, Any]:
        """
        Get statistics about duplicates.
        
        Returns:
            Dictionary with duplicate statistics
        """
        if not self._duplicate_groups:
            self.find_duplicates()
        
        total_cards = len(self.data)
        total_duplicates = sum(g.count - 1 for g in self._duplicate_groups)
        unique_cards = total_cards - total_duplicates
        
        # Distribution of duplicate group sizes
        size_distribution: Dict[int, int] = {}
        for group in self._duplicate_groups:
            size = group.count
            size_distribution[size] = size_distribution.get(size, 0) + 1
        
        # Most common duplicates (by key prefix for privacy)
        common_duplicates = sorted(
            self._duplicate_groups,
            key=lambda g: g.count,
            reverse=True
        )[:10]
        
        return {
            'total_cards': total_cards,
            'unique_cards': unique_cards,
            'total_duplicates': total_duplicates,
            'duplicate_groups': len(self._duplicate_groups),
            'duplicate_rate': (total_duplicates / max(1, total_cards)) * 100,
            'size_distribution': size_distribution,
            'top_duplicates': [
                {
                    'masked_key': self._mask_key(g.key),
                    'count': g.count,
                }
                for g in common_duplicates
            ],
        }
    
    def find_near_duplicates(
        self,
        similarity_threshold: float = 0.9,
    ) -> List[DuplicateGroup]:
        """
        Find near-duplicates (cards that are very similar but not exact matches).
        
        Args:
            similarity_threshold: Minimum similarity (0-1) to consider as near-duplicate
            
        Returns:
            List of near-duplicate groups
        """
        near_duplicates: List[DuplicateGroup] = []
        checked: Set[Tuple[int, int]] = set()
        
        for i, card1 in enumerate(self.data):
            group_indices = [i]
            group_cards = [card1]
            
            for j, card2 in enumerate(self.data):
                if i >= j or (i, j) in checked:
                    continue
                
                checked.add((i, j))
                similarity = self._calculate_similarity(card1, card2)
                
                if similarity >= similarity_threshold:
                    group_indices.append(j)
                    group_cards.append(card2)
            
            if len(group_indices) > 1:
                near_duplicates.append(DuplicateGroup(
                    key=f"near_dup_{i}",
                    cards=group_cards,
                    indices=group_indices,
                ))
        
        return near_duplicates
    
    def _generate_key(
        self,
        card: Dict[str, Any],
        key_fields: List[str],
        normalize: bool,
    ) -> Optional[str]:
        """Generate a unique key for duplicate detection."""
        parts = []
        
        for field in key_fields:
            value = card.get(field)
            if value is not None:
                value_str = str(value)
                if normalize:
                    value_str = self._normalize_value(value_str, field)
                parts.append(value_str)
        
        if not parts:
            return None
        
        return '|'.join(parts)
    
    def _normalize_value(self, value: str, field: str) -> str:
        """Normalize a value for comparison."""
        # Remove whitespace and common separators for card numbers
        if 'number' in field.lower():
            return value.replace(' ', '').replace('-', '').replace('.', '')
        
        # Lowercase and strip for text fields
        return value.lower().strip()
    
    def _select_primary(
        self,
        group: DuplicateGroup,
        strategy: DedupeStrategy,
        quality_scorer: Optional[Callable[[Dict[str, Any]], float]] = None,
    ) -> int:
        """Select the primary (kept) card from a duplicate group."""
        
        if strategy == DedupeStrategy.KEEP_FIRST:
            return group.indices[0]
        
        elif strategy == DedupeStrategy.KEEP_LAST:
            return group.indices[-1]
        
        elif strategy == DedupeStrategy.KEEP_BEST or strategy == DedupeStrategy.MERGE:
            if quality_scorer:
                scores = [(idx, quality_scorer(card)) 
                         for idx, card in zip(group.indices, group.cards)]
            else:
                scores = [(idx, self._default_quality_score(card))
                         for idx, card in zip(group.indices, group.cards)]
            
            # Sort by score descending
            scores.sort(key=lambda x: x[1], reverse=True)
            return scores[0][0]
        
        return group.indices[0]
    
    def _default_quality_score(self, card: Dict[str, Any]) -> float:
        """
        Calculate a quality score for a card.
        Higher score = better quality (more complete, more recent).
        """
        score = 0.0
        
        # Completeness bonus
        important_fields = ['number', 'exp_month', 'exp_year', 'cvv', 'holder_name', 
                          'billing_address', 'zip_code', 'country']
        for field in important_fields:
            if card.get(field):
                score += 10
        
        # Recency bonus (if timestamp available)
        timestamp = card.get('created_at') or card.get('timestamp') or card.get('added_date')
        if timestamp:
            try:
                if isinstance(timestamp, str):
                    dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                else:
                    dt = timestamp
                # Score based on how recent (within last year)
                age_days = (datetime.now() - dt.replace(tzinfo=None)).days
                recency_score = max(0, 365 - age_days) / 365 * 20
                score += recency_score
            except (ValueError, TypeError):
                pass
        
        # Validity bonus
        if card.get('is_valid') or card.get('valid'):
            score += 20
        
        # Status bonus
        status = str(card.get('status', '')).lower()
        if status == 'live':
            score += 30
        elif status == 'active':
            score += 25
        
        return score
    
    def _merge_cards(self, cards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Merge data from multiple duplicate cards."""
        if not cards:
            return {}
        
        # Start with the best card
        scores = [(card, self._default_quality_score(card)) for card in cards]
        scores.sort(key=lambda x: x[1], reverse=True)
        merged = dict(scores[0][0])
        
        # Fill in missing fields from other cards
        for card, _ in scores[1:]:
            for key, value in card.items():
                if key not in merged or merged[key] is None or merged[key] == '':
                    if value is not None and value != '':
                        merged[key] = value
        
        # Mark as merged
        merged['_merged'] = True
        merged['_merge_count'] = len(cards)
        
        return merged
    
    def _calculate_similarity(self, card1: Dict[str, Any], card2: Dict[str, Any]) -> float:
        """Calculate similarity between two cards (0-1)."""
        # Focus on card number similarity
        num1 = str(card1.get('number', card1.get('card_number', ''))).replace(' ', '').replace('-', '')
        num2 = str(card2.get('number', card2.get('card_number', ''))).replace(' ', '').replace('-', '')
        
        if not num1 or not num2:
            return 0.0
        
        # Levenshtein-like similarity
        if num1 == num2:
            return 1.0
        
        # Check if only a few digits differ
        if len(num1) == len(num2):
            matching = sum(1 for a, b in zip(num1, num2) if a == b)
            return matching / len(num1)
        
        # Different lengths - check common prefix/suffix
        common_prefix = 0
        for a, b in zip(num1, num2):
            if a == b:
                common_prefix += 1
            else:
                break
        
        return common_prefix / max(len(num1), len(num2))
    
    def _mask_key(self, key: str) -> str:
        """Mask a key for privacy (show first 6 and last 4)."""
        if len(key) <= 10:
            return '*' * len(key)
        return key[:6] + '*' * (len(key) - 10) + key[-4:]
