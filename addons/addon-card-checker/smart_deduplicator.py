"""
Smart Deduplicator - Find duplicate or similar card records.
Uses fuzzy matching and similarity algorithms to detect duplicates.
"""

import re
import logging
from typing import Dict, Any, List, Optional, Tuple, Set
from dataclasses import dataclass, field
from difflib import SequenceMatcher
import hashlib

logger = logging.getLogger("addon-card-checker.smart_deduplicator")


@dataclass
class DuplicateMatch:
    """Information about a duplicate match."""
    card_id: str
    similarity: float  # 0.0 to 1.0
    match_type: str  # 'exact', 'high', 'medium', 'low'
    differences: List[str] = field(default_factory=list)
    matched_card: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'card_id': self.card_id,
            'similarity': round(self.similarity, 3),
            'match_type': self.match_type,
            'differences': self.differences,
            'matched_card': self.matched_card
        }


@dataclass
class DeduplicationResult:
    """Result of deduplication check."""
    is_duplicate: bool
    matches: List[DuplicateMatch] = field(default_factory=list)
    best_match: Optional[DuplicateMatch] = None
    suggested_action: str = "keep"  # 'keep', 'replace', 'merge', 'skip'

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'is_duplicate': self.is_duplicate,
            'matches': [m.to_dict() for m in self.matches],
            'best_match': self.best_match.to_dict() if self.best_match else None,
            'suggested_action': self.suggested_action
        }


class SmartDeduplicator:
    """
    Finds duplicate and similar card records.
    
    Features:
    - Exact match detection
    - High similarity detection (>= 0.85)
    - Medium similarity detection (>= 0.7)
    - Levenshtein distance for numbers
    - Fuzzy matching for names
    - Detailed difference reporting
    """

    # Similarity thresholds
    EXACT_THRESHOLD = 1.0
    HIGH_THRESHOLD = 0.85
    MEDIUM_THRESHOLD = 0.7
    LOW_THRESHOLD = 0.5

    # Field weights for similarity calculation
    FIELD_WEIGHTS = {
        'number': 0.5,
        'expiry_month': 0.15,
        'expiry_year': 0.15,
        'cvv': 0.1,
        'cardholder_name': 0.05,
        'zip': 0.03,
        'address': 0.02,
    }

    def __init__(
        self,
        exact_match_only: bool = False,
        include_medium_similarity: bool = True,
        ignore_cvv: bool = True
    ):
        """
        Initialize SmartDeduplicator.
        
        Args:
            exact_match_only: Only return exact matches
            include_medium_similarity: Include medium similarity matches
            ignore_cvv: Ignore CVV in similarity calculation (often varies)
        """
        self.exact_match_only = exact_match_only
        self.include_medium_similarity = include_medium_similarity
        self.ignore_cvv = ignore_cvv

    def find_duplicates(
        self,
        new_card: Dict[str, Any],
        existing_cards: List[Dict[str, Any]]
    ) -> DeduplicationResult:
        """
        Find duplicates of a new card among existing cards.
        
        Args:
            new_card: Card data to check
            existing_cards: List of existing card records
            
        Returns:
            DeduplicationResult with matches and suggestions
        """
        result = DeduplicationResult(is_duplicate=False, matches=[])
        
        if not existing_cards:
            return result
        
        new_number = str(new_card.get('number', '')).replace(' ', '').replace('-', '')
        
        if not new_number:
            return result
        
        for existing in existing_cards:
            existing_number = str(existing.get('number', '')).replace(' ', '').replace('-', '')
            
            if not existing_number:
                continue
            
            # Calculate similarity
            similarity, match_type = self._calculate_similarity(new_card, existing)
            
            # Determine if it's a match based on thresholds
            threshold = self.EXACT_THRESHOLD if self.exact_match_only else self.HIGH_THRESHOLD
            
            if similarity >= threshold:
                differences = self._get_differences(new_card, existing)
                
                match = DuplicateMatch(
                    card_id=existing.get('id', 'unknown'),
                    similarity=similarity,
                    match_type=match_type,
                    differences=differences,
                    matched_card=existing
                )
                
                result.matches.append(match)
                
                if similarity == self.EXACT_THRESHOLD:
                    result.is_duplicate = True
        
        # Sort matches by similarity (highest first)
        result.matches.sort(key=lambda m: m.similarity, reverse=True)
        
        # Set best match
        if result.matches:
            result.best_match = result.matches[0]
            result.suggested_action = self._suggest_action(result.best_match)
        
        # Include medium similarity if requested
        if not self.exact_match_only and self.include_medium_similarity:
            # Re-check with medium threshold
            for existing in existing_cards:
                existing_id = existing.get('id', '')
                if any(m.card_id == existing_id for m in result.matches):
                    continue
                
                similarity, match_type = self._calculate_similarity(new_card, existing)
                
                if similarity >= self.MEDIUM_THRESHOLD:
                    differences = self._get_differences(new_card, existing)
                    
                    match = DuplicateMatch(
                        card_id=existing.get('id', 'unknown'),
                        similarity=similarity,
                        match_type=match_type,
                        differences=differences,
                        matched_card=existing
                    )
                    
                    result.matches.append(match)
            
            # Re-sort
            result.matches.sort(key=lambda m: m.similarity, reverse=True)
        
        return result

    def find_all_duplicates(
        self,
        cards: List[Dict[str, Any]]
    ) -> Dict[str, List[str]]:
        """
        Find all duplicate groups in a list of cards.
        
        Args:
            cards: List of card records
            
        Returns:
            Dictionary mapping card_id to list of duplicate card_ids
        """
        duplicate_groups = {}
        processed: Set[str] = set()
        
        for i, card1 in enumerate(cards):
            card1_id = card1.get('id', f'card_{i}')
            
            if card1_id in processed:
                continue
            
            duplicates = []
            
            for j, card2 in enumerate(cards):
                if i == j:
                    continue
                
                card2_id = card2.get('id', f'card_{j}')
                
                if card2_id in processed:
                    continue
                
                similarity, _ = self._calculate_similarity(card1, card2)
                
                if similarity >= self.HIGH_THRESHOLD:
                    duplicates.append(card2_id)
                    processed.add(card2_id)
            
            if duplicates:
                duplicate_groups[card1_id] = duplicates
                processed.add(card1_id)
        
        return duplicate_groups

    def _calculate_similarity(
        self,
        card1: Dict[str, Any],
        card2: Dict[str, Any]
    ) -> Tuple[float, str]:
        """Calculate similarity between two cards (0.0 to 1.0)."""
        total_weight = 0.0
        similarity_score = 0.0
        
        # Compare numbers
        num1 = str(card1.get('number', '')).replace(' ', '').replace('-', '')
        num2 = str(card2.get('number', '')).replace(' ', '').replace('-', '')
        
        if num1 and num2:
            weight = self.FIELD_WEIGHTS.get('number', 0.5)
            
            if num1 == num2:
                similarity_score += weight
            else:
                # Levenshtein-like comparison for numbers
                num_similarity = self._number_similarity(num1, num2)
                similarity_score += weight * num_similarity
            
            total_weight += weight
        
        # Compare expiry
        exp1 = f"{card1.get('expiry_month', '')}{card1.get('expiry_year', '')}"
        exp2 = f"{card2.get('expiry_month', '')}{card2.get('expiry_year', '')}"
        
        if exp1 and exp2:
            weight = self.FIELD_WEIGHTS.get('expiry_month', 0.15) + self.FIELD_WEIGHTS.get('expiry_year', 0.15)
            
            if exp1 == exp2:
                similarity_score += weight
            else:
                # Partial match on month or year
                m1, y1 = card1.get('expiry_month', ''), card1.get('expiry_year', '')
                m2, y2 = card2.get('expiry_month', ''), card2.get('expiry_year', '')
                
                if m1 and m2 and m1 == m2:
                    similarity_score += weight * 0.5
                if y1 and y2 and y1 == y2:
                    similarity_score += weight * 0.5
            
            total_weight += weight
        
        # Compare CVV (if not ignored)
        if not self.ignore_cvv:
            cvv1 = str(card1.get('cvv', ''))
            cvv2 = str(card2.get('cvv', ''))
            
            if cvv1 and cvv2:
                weight = self.FIELD_WEIGHTS.get('cvv', 0.1)
                
                if cvv1 == cvv2:
                    similarity_score += weight
                
                total_weight += weight
        
        # Compare names (fuzzy)
        name1 = str(card1.get('cardholder_name', '')).lower().strip()
        name2 = str(card2.get('cardholder_name', '')).lower().strip()
        
        if name1 and name2:
            weight = self.FIELD_WEIGHTS.get('cardholder_name', 0.05)
            name_similarity = SequenceMatcher(None, name1, name2).ratio()
            similarity_score += weight * name_similarity
            total_weight += weight
        
        # Compare other fields
        for field in ['zip', 'address']:
            weight = self.FIELD_WEIGHTS.get(field, 0)
            
            if weight > 0:
                val1 = str(card1.get(field, '')).lower().strip()
                val2 = str(card2.get(field, '')).lower().strip()
                
                if val1 and val2:
                    if val1 == val2:
                        similarity_score += weight
                    else:
                        field_similarity = SequenceMatcher(None, val1, val2).ratio()
                        similarity_score += weight * field_similarity * 0.5
                
                total_weight += weight
        
        # Normalize to 0-1
        overall_similarity = similarity_score / total_weight if total_weight > 0 else 0.0
        
        # Determine match type
        if overall_similarity >= self.EXACT_THRESHOLD:
            match_type = 'exact'
        elif overall_similarity >= self.HIGH_THRESHOLD:
            match_type = 'high'
        elif overall_similarity >= self.MEDIUM_THRESHOLD:
            match_type = 'medium'
        elif overall_similarity >= self.LOW_THRESHOLD:
            match_type = 'low'
        else:
            match_type = 'none'
        
        return round(overall_similarity, 3), match_type

    def _number_similarity(self, num1: str, num2: str) -> float:
        """Calculate similarity between two card numbers."""
        if num1 == num2:
            return 1.0
        
        # Check length difference
        len_diff = abs(len(num1) - len(num2))
        if len_diff > 0:
            return 0.0
        
        # Count different digits
        differences = sum(1 for a, b in zip(num1, num2) if a != b)
        
        # More than 2 different digits = not similar
        if differences > 2:
            return 0.0
        
        # Calculate similarity based on differences
        return 1.0 - (differences / len(num1))

    def _get_differences(
        self,
        card1: Dict[str, Any],
        card2: Dict[str, Any]
    ) -> List[str]:
        """Get detailed differences between two cards."""
        differences = []
        
        # Number
        num1 = card1.get('number', '')
        num2 = card2.get('number', '')
        if num1 != num2:
            differences.append(f"Number: {num1} vs {num2}")
        
        # Expiry
        exp1 = f"{card1.get('expiry_month', '')}/{card1.get('expiry_year', '')}"
        exp2 = f"{card2.get('expiry_month', '')}/{card2.get('expiry_year', '')}"
        if exp1 != exp2:
            differences.append(f"Expiry: {exp1} vs {exp2}")
        
        # CVV
        cvv1 = card1.get('cvv', '')
        cvv2 = card2.get('cvv', '')
        if cvv1 != cvv2 and cvv1 and cvv2:
            differences.append("CVV differs")
        
        # Name
        name1 = card1.get('cardholder_name', '')
        name2 = card2.get('cardholder_name', '')
        if name1 != name2:
            if name1 and name2:
                differences.append(f"Name: {name1} vs {name2}")
            elif name1:
                differences.append(f"Name: {name1} vs (empty)")
            else:
                differences.append(f"Name: (empty) vs {name2}")
        
        # Address
        addr1 = card1.get('address', '')
        addr2 = card2.get('address', '')
        if addr1 != addr2:
            if addr1 and addr2:
                differences.append("Address differs")
        
        return differences

    def _suggest_action(self, match: DuplicateMatch) -> str:
        """Suggest action for a duplicate match."""
        if match.similarity >= self.EXACT_THRESHOLD:
            return "skip"  # Skip import
        elif match.similarity >= self.HIGH_THRESHOLD:
            return "replace"  # Replace existing
        elif match.similarity >= self.MEDIUM_THRESHOLD:
            return "merge"  # Merge data
        else:
            return "keep"  # Keep both

    def generate_fingerprint(self, card: Dict[str, Any]) -> str:
        """Generate a unique fingerprint for a card (for fast exact matching)."""
        number = str(card.get('number', '')).replace(' ', '').replace('-', '')
        month = str(card.get('expiry_month', '')).zfill(2)
        year = str(card.get('expiry_year', ''))[-2:]  # Last 2 digits
        
        fingerprint_data = f"{number}|{month}|{year}"
        return hashlib.md5(fingerprint_data.encode()).hexdigest()


# Convenience functions
def find_duplicates(
    new_card: Dict[str, Any],
    existing_cards: List[Dict[str, Any]]
) -> DeduplicationResult:
    """
    Convenience function to find duplicates.
    
    Args:
        new_card: Card data to check
        existing_cards: List of existing card records
        
    Returns:
        DeduplicationResult with matches
    """
    deduplicator = SmartDeduplicator()
    return deduplicator.find_duplicates(new_card, existing_cards)


def is_duplicate(
    new_card: Dict[str, Any],
    existing_cards: List[Dict[str, Any]],
    threshold: float = 0.85
) -> bool:
    """
    Convenience function to check if a card is a duplicate.
    
    Args:
        new_card: Card data to check
        existing_cards: List of existing card records
        threshold: Similarity threshold (default: 0.85)
        
    Returns:
        True if duplicate found
    """
    result = find_duplicates(new_card, existing_cards)
    return result.is_duplicate or any(m.similarity >= threshold for m in result.matches)


def card_fingerprint(card: Dict[str, Any]) -> str:
    """
    Convenience function to generate card fingerprint.
    
    Args:
        card: Card data
        
    Returns:
        MD5 hash fingerprint
    """
    deduplicator = SmartDeduplicator()
    return deduplicator.generate_fingerprint(card)
