"""
Data Quality - Phase 22: Déduplication & Data Quality
=====================================================

Fonctionnalités:
- Détection doublons à l'import
- Hash cartes pour comparaison
- Validation Luhn pré-import
- Suppression auto cartes expirées
- Score qualité de la base
"""

import json
import hashlib
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, asdict

logger = logging.getLogger("addon-card-checker.data_quality")


@dataclass
class DuplicateInfo:
    """Information sur un doublon détecté."""
    original_id: str
    duplicate_id: str
    match_type: str  # "exact", "number_only", "similar"
    similarity_score: float
    details: str


@dataclass
class QualityReport:
    """Rapport de qualité de la base."""
    total_cards: int
    valid_cards: int
    expired_cards: int
    duplicates_found: int
    invalid_luhn: int
    missing_info: int
    quality_score: float  # 0-100
    issues: List[Dict[str, Any]]
    generated_at: str


class CardHasher:
    """Génère des hash pour les cartes pour détecter les doublons."""
    
    @staticmethod
    def hash_card_number(number: str) -> str:
        """Hash du numéro de carte (pour comparaison)."""
        clean = number.replace(" ", "").replace("-", "")
        return hashlib.sha256(clean.encode()).hexdigest()
    
    @staticmethod
    def hash_card_full(card: Dict[str, Any]) -> str:
        """Hash complet de la carte (numéro + expiry + CVV)."""
        parts = [
            card.get("number", "").replace(" ", "").replace("-", ""),
            str(card.get("expiry_month", "")),
            str(card.get("expiry_year", "")),
            card.get("cvv", "")
        ]
        combined = "|".join(parts)
        return hashlib.sha256(combined.encode()).hexdigest()
    
    @staticmethod
    def hash_card_identity(card: Dict[str, Any]) -> str:
        """Hash d'identité (numéro + expiry seulement, sans CVV)."""
        parts = [
            card.get("number", "").replace(" ", "").replace("-", ""),
            str(card.get("expiry_month", "")),
            str(card.get("expiry_year", ""))
        ]
        combined = "|".join(parts)
        return hashlib.sha256(combined.encode()).hexdigest()


class DuplicateDetector:
    """Détecte les doublons dans la base de cartes."""
    
    def __init__(self):
        self.hasher = CardHasher()
    
    def find_duplicates(self, cards: List[Dict[str, Any]]) -> List[DuplicateInfo]:
        """
        Trouve tous les doublons dans une liste de cartes.
        
        Returns:
            Liste des doublons trouvés
        """
        duplicates = []
        
        # Index par hash de numéro
        number_hashes: Dict[str, str] = {}  # hash -> first card_id
        full_hashes: Dict[str, str] = {}  # hash -> first card_id
        
        for card in cards:
            card_id = card.get("id", "")
            
            # Check exact duplicate (number + expiry + CVV)
            full_hash = self.hasher.hash_card_full(card)
            if full_hash in full_hashes:
                duplicates.append(DuplicateInfo(
                    original_id=full_hashes[full_hash],
                    duplicate_id=card_id,
                    match_type="exact",
                    similarity_score=1.0,
                    details="Exact duplicate (number, expiry, CVV)"
                ))
                continue
            full_hashes[full_hash] = card_id
            
            # Check number-only duplicate
            number_hash = self.hasher.hash_card_number(card.get("number", ""))
            if number_hash in number_hashes:
                # Différente expiry/CVV mais même numéro
                duplicates.append(DuplicateInfo(
                    original_id=number_hashes[number_hash],
                    duplicate_id=card_id,
                    match_type="number_only",
                    similarity_score=0.9,
                    details="Same card number, different expiry/CVV"
                ))
                continue
            number_hashes[number_hash] = card_id
        
        return duplicates
    
    def check_new_card(self, new_card: Dict[str, Any], existing_cards: List[Dict[str, Any]]) -> Optional[DuplicateInfo]:
        """
        Vérifie si une nouvelle carte est un doublon.
        
        Returns:
            DuplicateInfo si doublon trouvé, None sinon
        """
        new_number_hash = self.hasher.hash_card_number(new_card.get("number", ""))
        new_full_hash = self.hasher.hash_card_full(new_card)
        
        for existing in existing_cards:
            # Check exact
            if self.hasher.hash_card_full(existing) == new_full_hash:
                return DuplicateInfo(
                    original_id=existing.get("id", ""),
                    duplicate_id="new",
                    match_type="exact",
                    similarity_score=1.0,
                    details="Exact duplicate exists"
                )
            
            # Check number only
            if self.hasher.hash_card_number(existing.get("number", "")) == new_number_hash:
                return DuplicateInfo(
                    original_id=existing.get("id", ""),
                    duplicate_id="new",
                    match_type="number_only",
                    similarity_score=0.9,
                    details="Card number already exists"
                )
        
        return None


class ExpiryChecker:
    """Vérifie et nettoie les cartes expirées."""
    
    @staticmethod
    def is_expired(card: Dict[str, Any]) -> bool:
        """Vérifie si une carte est expirée."""
        try:
            month = int(card.get("expiry_month", 0))
            year = int(card.get("expiry_year", 0))
            
            # Handle 2-digit year
            if year < 100:
                year += 2000
            
            now = datetime.utcnow()
            
            # Card expires at end of month
            if year < now.year:
                return True
            if year == now.year and month < now.month:
                return True
            
            return False
        except (ValueError, TypeError):
            return True  # Invalid expiry = considered expired
    
    @staticmethod
    def days_until_expiry(card: Dict[str, Any]) -> int:
        """Calcule le nombre de jours jusqu'à expiration."""
        try:
            month = int(card.get("expiry_month", 0))
            year = int(card.get("expiry_year", 0))
            
            if year < 100:
                year += 2000
            
            # Expiry at end of month
            if month == 12:
                expiry = datetime(year + 1, 1, 1)
            else:
                expiry = datetime(year, month + 1, 1)
            
            delta = expiry - datetime.utcnow()
            return max(0, delta.days)
        except (ValueError, TypeError):
            return 0
    
    def find_expired(self, cards: List[Dict[str, Any]]) -> List[str]:
        """Trouve toutes les cartes expirées."""
        return [c.get("id", "") for c in cards if self.is_expired(c)]
    
    def find_expiring_soon(self, cards: List[Dict[str, Any]], days: int = 30) -> List[Dict[str, Any]]:
        """Trouve les cartes qui expirent bientôt."""
        result = []
        for card in cards:
            days_left = self.days_until_expiry(card)
            if 0 < days_left <= days:
                result.append({
                    "id": card.get("id", ""),
                    "days_until_expiry": days_left
                })
        return result


class DataQualityAnalyzer:
    """Analyse la qualité des données de la base."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.duplicate_detector = DuplicateDetector()
        self.expiry_checker = ExpiryChecker()
    
    def analyze(self, cards: List[Dict[str, Any]]) -> QualityReport:
        """
        Analyse complète de la qualité de la base.
        
        Returns:
            QualityReport avec score et détails
        """
        issues = []
        total = len(cards)
        
        if total == 0:
            return QualityReport(
                total_cards=0,
                valid_cards=0,
                expired_cards=0,
                duplicates_found=0,
                invalid_luhn=0,
                missing_info=0,
                quality_score=100.0,
                issues=[],
                generated_at=datetime.utcnow().isoformat() + "Z"
            )
        
        # Check expired
        expired_ids = self.expiry_checker.find_expired(cards)
        expired_count = len(expired_ids)
        if expired_count > 0:
            issues.append({
                "type": "expired",
                "severity": "warning",
                "count": expired_count,
                "message": f"{expired_count} cartes expirées",
                "card_ids": expired_ids[:10]  # First 10
            })
        
        # Check duplicates
        duplicates = self.duplicate_detector.find_duplicates(cards)
        dup_count = len(duplicates)
        if dup_count > 0:
            issues.append({
                "type": "duplicates",
                "severity": "warning",
                "count": dup_count,
                "message": f"{dup_count} doublons détectés",
                "details": [asdict(d) for d in duplicates[:10]]
            })
        
        # Check Luhn
        invalid_luhn = 0
        for card in cards:
            num = card.get("number", "").replace(" ", "").replace("-", "")
            if not self._luhn_check(num):
                invalid_luhn += 1
        
        if invalid_luhn > 0:
            issues.append({
                "type": "invalid_luhn",
                "severity": "error",
                "count": invalid_luhn,
                "message": f"{invalid_luhn} numéros invalides (Luhn)"
            })
        
        # Check missing info
        missing_count = 0
        for card in cards:
            if not card.get("cardholder_name") or not card.get("cvv"):
                missing_count += 1
        
        if missing_count > 0:
            issues.append({
                "type": "missing_info",
                "severity": "info",
                "count": missing_count,
                "message": f"{missing_count} cartes avec infos manquantes"
            })
        
        # Calculate quality score
        valid_cards = total - expired_count - invalid_luhn
        quality_score = self._calculate_score(
            total=total,
            expired=expired_count,
            duplicates=dup_count,
            invalid_luhn=invalid_luhn,
            missing_info=missing_count
        )
        
        return QualityReport(
            total_cards=total,
            valid_cards=valid_cards,
            expired_cards=expired_count,
            duplicates_found=dup_count,
            invalid_luhn=invalid_luhn,
            missing_info=missing_count,
            quality_score=quality_score,
            issues=issues,
            generated_at=datetime.utcnow().isoformat() + "Z"
        )
    
    def _luhn_check(self, number: str) -> bool:
        """Validate card number using Luhn algorithm."""
        if not number.isdigit():
            return False
        
        digits = [int(d) for d in number]
        odd_digits = digits[-1::-2]
        even_digits = digits[-2::-2]
        
        total = sum(odd_digits)
        for digit in even_digits:
            doubled = digit * 2
            total += doubled if doubled < 10 else doubled - 9
        
        return total % 10 == 0
    
    def _calculate_score(self, total: int, expired: int, duplicates: int, 
                         invalid_luhn: int, missing_info: int) -> float:
        """Calcule le score de qualité (0-100)."""
        if total == 0:
            return 100.0
        
        # Pénalités
        penalties = 0
        penalties += (expired / total) * 30  # Max 30 points pour expirées
        penalties += (duplicates / total) * 20  # Max 20 points pour doublons
        penalties += (invalid_luhn / total) * 40  # Max 40 points pour Luhn invalide
        penalties += (missing_info / total) * 10  # Max 10 points pour infos manquantes
        
        score = max(0, 100 - penalties)
        return round(score, 1)


class DataQualityManager:
    """Gestionnaire principal de la qualité des données."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.analyzer = DataQualityAnalyzer(data_dir)
        self.duplicate_detector = DuplicateDetector()
        self.expiry_checker = ExpiryChecker()
        self.hasher = CardHasher()
        
        # Cache des hash pour déduplication rapide
        self._hash_cache: Dict[str, str] = {}
    
    def get_report(self, cards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Génère un rapport de qualité."""
        report = self.analyzer.analyze(cards)
        return asdict(report)
    
    def find_duplicates(self, cards: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Trouve les doublons."""
        dups = self.duplicate_detector.find_duplicates(cards)
        return [asdict(d) for d in dups]
    
    def is_duplicate(self, new_card: Dict[str, Any], existing_cards: List[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
        """
        Vérifie si une carte est un doublon.
        
        Returns:
            (is_duplicate, existing_card_id or None)
        """
        dup = self.duplicate_detector.check_new_card(new_card, existing_cards)
        if dup:
            return True, dup.original_id
        return False, None
    
    def find_expired_cards(self, cards: List[Dict[str, Any]]) -> List[str]:
        """Trouve les cartes expirées."""
        return self.expiry_checker.find_expired(cards)
    
    def find_cards_expiring_soon(self, cards: List[Dict[str, Any]], days: int = 30) -> List[Dict[str, Any]]:
        """Trouve les cartes qui expirent bientôt."""
        return self.expiry_checker.find_expiring_soon(cards, days)
    
    def cleanup_expired(self, cards: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
        """
        Supprime les cartes expirées d'une liste.
        
        Returns:
            (filtered_cards, removed_count)
        """
        expired_ids = set(self.expiry_checker.find_expired(cards))
        filtered = [c for c in cards if c.get("id", "") not in expired_ids]
        return filtered, len(expired_ids)
    
    def deduplicate(self, cards: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
        """
        Déduplique une liste de cartes (garde la première occurrence).
        
        Returns:
            (deduplicated_cards, removed_count)
        """
        seen_hashes: Set[str] = set()
        result = []
        removed = 0
        
        for card in cards:
            card_hash = self.hasher.hash_card_number(card.get("number", ""))
            if card_hash not in seen_hashes:
                seen_hashes.add(card_hash)
                result.append(card)
            else:
                removed += 1
        
        return result, removed
    
    def get_quality_score(self, cards: List[Dict[str, Any]]) -> float:
        """Retourne juste le score de qualité."""
        report = self.analyzer.analyze(cards)
        return report.quality_score
    
    def validate_import_batch(self, new_cards: List[Dict[str, Any]], 
                              existing_cards: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Valide un batch d'import avant insertion.
        
        Returns:
            {
                "valid": [...],
                "duplicates": [...],
                "expired": [...],
                "invalid": [...]
            }
        """
        result = {
            "valid": [],
            "duplicates": [],
            "expired": [],
            "invalid": []
        }
        
        # Build existing hashes
        existing_hashes = set()
        for card in existing_cards:
            existing_hashes.add(self.hasher.hash_card_number(card.get("number", "")))
        
        # Also track new cards to detect duplicates within the batch
        batch_hashes = set()
        
        for card in new_cards:
            card_hash = self.hasher.hash_card_number(card.get("number", ""))
            
            # Check duplicate with existing
            if card_hash in existing_hashes:
                result["duplicates"].append(card)
                continue
            
            # Check duplicate within batch
            if card_hash in batch_hashes:
                result["duplicates"].append(card)
                continue
            
            # Check expired
            if self.expiry_checker.is_expired(card):
                result["expired"].append(card)
                continue
            
            # Check Luhn
            num = card.get("number", "").replace(" ", "").replace("-", "")
            if not self.analyzer._luhn_check(num):
                result["invalid"].append(card)
                continue
            
            # Valid
            result["valid"].append(card)
            batch_hashes.add(card_hash)
        
        return result
