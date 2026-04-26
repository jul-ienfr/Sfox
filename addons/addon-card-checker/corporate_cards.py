"""
Corporate Cards - Phase 25: Corporate & Business Cards
=======================================================

Fonctionnalités:
- Détection cartes corporate via BIN
- Champs additionnels (company, VAT)
- Limites corporate plus hautes
- Stats séparées corporate vs personal
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.corporate_cards")


class CardCategory(Enum):
    """Catégorie de carte."""
    PERSONAL = "personal"
    CORPORATE = "corporate"
    BUSINESS = "business"
    PURCHASING = "purchasing"
    PREPAID = "prepaid"
    GOVERNMENT = "government"
    UNKNOWN = "unknown"


@dataclass
class CorporateInfo:
    """Informations corporate associées à une carte."""
    card_id: str
    category: str = "unknown"
    company_name: str = ""
    vat_number: str = ""
    registration_number: str = ""
    address: str = ""
    authorized_user: str = ""
    spending_limit: float = 0
    daily_limit: float = 0
    monthly_limit: float = 0
    allowed_categories: List[str] = field(default_factory=list)
    notes: str = ""
    detected_at: str = ""
    
    def __post_init__(self):
        if not self.detected_at:
            self.detected_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CorporateInfo':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


class CorporateBINDetector:
    """Détecte les cartes corporate à partir du BIN."""
    
    # Préfixes BIN connus pour les cartes corporate
    # Note: C'est une liste simplifiée pour la démonstration
    # Une vraie implémentation utiliserait une base BIN complète
    CORPORATE_BIN_PREFIXES: Dict[str, str] = {
        # Corporate Visa
        "448500": "corporate",
        "448501": "corporate",
        "448502": "corporate",
        "480000": "business",
        "480001": "business",
        
        # Corporate Mastercard
        "550000": "corporate",
        "550001": "corporate",
        "552000": "business",
        "552001": "business",
        
        # American Express Corporate
        "377700": "corporate",
        "377701": "corporate",
        "377800": "business",
        
        # Purchasing cards
        "451900": "purchasing",
        "451901": "purchasing",
        
        # Government
        "404900": "government",
        "404901": "government",
    }
    
    # Patterns plus larges (premiers 4 chiffres)
    BROAD_PATTERNS: Dict[str, str] = {
        # Visa corporate ranges (simplifiés)
        "4485": "corporate",
        "4800": "business",
        # Mastercard business
        "5500": "corporate",
        "5520": "business",
    }
    
    @classmethod
    def detect_category(cls, card_number: str) -> CardCategory:
        """
        Détecte la catégorie d'une carte à partir de son numéro.
        
        Returns:
            CardCategory
        """
        if not card_number:
            return CardCategory.UNKNOWN
        
        clean = card_number.replace(" ", "").replace("-", "")
        
        # Check exact BIN match (6 digits)
        bin6 = clean[:6]
        if bin6 in cls.CORPORATE_BIN_PREFIXES:
            category = cls.CORPORATE_BIN_PREFIXES[bin6]
            return CardCategory(category)
        
        # Check broader patterns (4 digits)
        bin4 = clean[:4]
        if bin4 in cls.BROAD_PATTERNS:
            category = cls.BROAD_PATTERNS[bin4]
            return CardCategory(category)
        
        # Default to personal
        return CardCategory.PERSONAL
    
    @classmethod
    def is_corporate(cls, card_number: str) -> bool:
        """Vérifie si une carte est corporate/business."""
        category = cls.detect_category(card_number)
        return category in [CardCategory.CORPORATE, CardCategory.BUSINESS, CardCategory.PURCHASING]
    
    @classmethod
    def get_expected_limits(cls, category: CardCategory) -> Dict[str, float]:
        """Retourne les limites attendues par catégorie."""
        limits = {
            CardCategory.PERSONAL: {
                "daily_limit": 5000,
                "monthly_limit": 20000,
                "single_transaction": 2000
            },
            CardCategory.CORPORATE: {
                "daily_limit": 50000,
                "monthly_limit": 200000,
                "single_transaction": 25000
            },
            CardCategory.BUSINESS: {
                "daily_limit": 25000,
                "monthly_limit": 100000,
                "single_transaction": 10000
            },
            CardCategory.PURCHASING: {
                "daily_limit": 100000,
                "monthly_limit": 500000,
                "single_transaction": 50000
            },
            CardCategory.GOVERNMENT: {
                "daily_limit": 10000,
                "monthly_limit": 50000,
                "single_transaction": 5000
            }
        }
        return limits.get(category, limits[CardCategory.PERSONAL])


class CorporateCardManager:
    """Gestionnaire des cartes corporate."""
    
    CORPORATE_FILE = "card_checker_corporate.json"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.detector = CorporateBINDetector()
        self._corporate_info: Dict[str, CorporateInfo] = {}
        self._load()
    
    def _load(self):
        """Charge les informations corporate."""
        path = self.data_dir / self.CORPORATE_FILE
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._corporate_info = {
                        info_data['card_id']: CorporateInfo.from_dict(info_data)
                        for info_data in data
                    }
                logger.info(f"Loaded {len(self._corporate_info)} corporate card infos")
            except Exception as e:
                logger.error(f"Failed to load corporate info: {e}")
    
    def _save(self):
        """Sauvegarde les informations corporate."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.CORPORATE_FILE
            with open(path, 'w', encoding='utf-8') as f:
                json.dump([info.to_dict() for info in self._corporate_info.values()], f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save corporate info: {e}")
    
    # ==================== Detection ====================
    
    def detect_and_categorize(self, card: Dict[str, Any]) -> CorporateInfo:
        """
        Détecte et catégorise une carte.
        
        Args:
            card: Données de la carte (doit contenir 'id' et 'number')
        
        Returns:
            CorporateInfo avec catégorie détectée
        """
        card_id = card.get("id", "")
        card_number = card.get("number", "")
        
        # Détection
        category = self.detector.detect_category(card_number)
        limits = self.detector.get_expected_limits(category)
        
        # Créer ou mettre à jour l'info
        if card_id in self._corporate_info:
            info = self._corporate_info[card_id]
            info.category = category.value
        else:
            info = CorporateInfo(
                card_id=card_id,
                category=category.value,
                daily_limit=limits.get("daily_limit", 0),
                monthly_limit=limits.get("monthly_limit", 0),
                spending_limit=limits.get("single_transaction", 0)
            )
            self._corporate_info[card_id] = info
        
        self._save()
        return info
    
    def categorize_all(self, cards: List[Dict[str, Any]]) -> Dict[str, List[str]]:
        """
        Catégorise toutes les cartes.
        
        Returns:
            {category: [card_ids]}
        """
        result: Dict[str, List[str]] = {}
        
        for card in cards:
            info = self.detect_and_categorize(card)
            category = info.category
            if category not in result:
                result[category] = []
            result[category].append(card.get("id", ""))
        
        return result
    
    # ==================== CRUD ====================
    
    def get_info(self, card_id: str) -> Optional[CorporateInfo]:
        """Récupère les infos corporate d'une carte."""
        return self._corporate_info.get(card_id)
    
    def update_info(self, card_id: str, updates: Dict[str, Any]) -> Optional[CorporateInfo]:
        """Met à jour les infos corporate."""
        if card_id not in self._corporate_info:
            self._corporate_info[card_id] = CorporateInfo(card_id=card_id)
        
        info = self._corporate_info[card_id]
        for key, value in updates.items():
            if hasattr(info, key) and key not in ["card_id", "detected_at"]:
                setattr(info, key, value)
        
        self._save()
        return info
    
    def set_company_details(self, card_id: str, company_name: str, 
                           vat_number: str = "", registration_number: str = "") -> bool:
        """Définit les détails de l'entreprise pour une carte."""
        return self.update_info(card_id, {
            "company_name": company_name,
            "vat_number": vat_number,
            "registration_number": registration_number
        }) is not None
    
    def set_limits(self, card_id: str, spending_limit: float = 0,
                   daily_limit: float = 0, monthly_limit: float = 0) -> bool:
        """Définit les limites d'une carte."""
        return self.update_info(card_id, {
            "spending_limit": spending_limit,
            "daily_limit": daily_limit,
            "monthly_limit": monthly_limit
        }) is not None
    
    # ==================== Filtering ====================
    
    def get_corporate_cards(self, cards: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filtre les cartes corporate."""
        return [c for c in cards if self.detector.is_corporate(c.get("number", ""))]
    
    def get_personal_cards(self, cards: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filtre les cartes personnelles."""
        return [c for c in cards if not self.detector.is_corporate(c.get("number", ""))]
    
    def get_cards_by_category(self, cards: List[Dict[str, Any]], 
                              category: str) -> List[Dict[str, Any]]:
        """Filtre les cartes par catégorie."""
        return [
            c for c in cards 
            if self.detector.detect_category(c.get("number", "")).value == category
        ]
    
    # ==================== Statistics ====================
    
    def get_statistics(self, cards: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Retourne les statistiques corporate vs personal."""
        if cards is None:
            # Use cached info
            by_category = {}
            for info in self._corporate_info.values():
                cat = info.category
                if cat not in by_category:
                    by_category[cat] = 0
                by_category[cat] += 1
            
            total = len(self._corporate_info)
            corporate_count = sum(
                by_category.get(c.value, 0) 
                for c in [CardCategory.CORPORATE, CardCategory.BUSINESS, CardCategory.PURCHASING]
            )
            
            return {
                "total_categorized": total,
                "by_category": by_category,
                "corporate_count": corporate_count,
                "personal_count": by_category.get("personal", 0),
                "corporate_percentage": (corporate_count / total * 100) if total > 0 else 0
            }
        else:
            # Analyze provided cards
            categories = self.categorize_all(cards)
            total = len(cards)
            
            corporate_count = sum(
                len(categories.get(c.value, [])) 
                for c in [CardCategory.CORPORATE, CardCategory.BUSINESS, CardCategory.PURCHASING]
            )
            
            return {
                "total_cards": total,
                "by_category": {k: len(v) for k, v in categories.items()},
                "corporate_count": corporate_count,
                "personal_count": len(categories.get("personal", [])),
                "corporate_percentage": (corporate_count / total * 100) if total > 0 else 0
            }
    
    def get_corporate_summary(self) -> Dict[str, Any]:
        """Retourne un résumé des cartes corporate avec détails."""
        corporate_cards = []
        for info in self._corporate_info.values():
            if info.category in ["corporate", "business", "purchasing"]:
                corporate_cards.append({
                    "card_id": info.card_id,
                    "category": info.category,
                    "company_name": info.company_name,
                    "has_vat": bool(info.vat_number),
                    "spending_limit": info.spending_limit
                })
        
        return {
            "total_corporate": len(corporate_cards),
            "cards": corporate_cards,
            "with_company_info": sum(1 for c in corporate_cards if c["company_name"]),
            "with_vat": sum(1 for c in corporate_cards if c["has_vat"])
        }


# Export
__all__ = [
    'CardCategory',
    'CorporateInfo',
    'CorporateBINDetector',
    'CorporateCardManager'
]
