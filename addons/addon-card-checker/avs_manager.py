"""
AVS Manager - Phase 18: AVS & Address Management
================================================

Fonctionnalités:
- Matching AVS (adresse profil = carte)
- Niveaux de match (Full, Partial, ZIP)
- Adresse cohérente avec BIN country
- Adresses réelles via API
- Billing vs Shipping séparés
"""

import json
import logging
import random
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.avs_manager")


class AVSMatchLevel(Enum):
    """Niveaux de correspondance AVS."""
    FULL = "full"           # Adresse + ZIP exact
    PARTIAL = "partial"     # ZIP ou adresse partielle
    ZIP_ONLY = "zip_only"   # Seulement le ZIP
    ADDRESS_ONLY = "address_only"  # Seulement l'adresse
    NONE = "none"           # Aucune correspondance


class AddressType(Enum):
    """Type d'adresse."""
    BILLING = "billing"
    SHIPPING = "shipping"


@dataclass
class Address:
    """Modèle d'adresse."""
    street: str
    street2: str = ""
    city: str = ""
    state: str = ""
    zip_code: str = ""
    country: str = ""
    country_code: str = ""
    type: str = "billing"  # billing or shipping
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Address':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
    
    def is_complete(self) -> bool:
        """Vérifie si l'adresse est complète."""
        return all([self.street, self.city, self.zip_code, self.country_code])
    
    def normalize(self) -> 'Address':
        """Normalise l'adresse (majuscules, espaces)."""
        return Address(
            street=self.street.upper().strip(),
            street2=self.street2.upper().strip() if self.street2 else "",
            city=self.city.upper().strip(),
            state=self.state.upper().strip() if self.state else "",
            zip_code=self.zip_code.upper().strip().replace(" ", ""),
            country=self.country.upper().strip(),
            country_code=self.country_code.upper().strip(),
            type=self.type
        )


@dataclass
class AVSResult:
    """Résultat de vérification AVS."""
    match_level: str
    address_match: bool
    zip_match: bool
    country_match: bool
    score: float  # 0-100
    details: str
    recommendation: str


@dataclass
class BINCountryInfo:
    """Info pays par BIN."""
    bin: str
    country_code: str
    country_name: str
    confidence: float = 1.0


class AVSMatcher:
    """Compare les adresses pour AVS."""
    
    @staticmethod
    def match(billing_address: Address, card_address: Optional[Address]) -> AVSResult:
        """
        Compare l'adresse de facturation avec celle de la carte.
        
        Args:
            billing_address: Adresse de facturation utilisée
            card_address: Adresse associée à la carte (si connue)
        
        Returns:
            AVSResult avec niveau de correspondance
        """
        if not card_address:
            return AVSResult(
                match_level=AVSMatchLevel.NONE.value,
                address_match=False,
                zip_match=False,
                country_match=False,
                score=0,
                details="No card address to compare",
                recommendation="Address verification not possible"
            )
        
        # Normalize both addresses
        billing = billing_address.normalize()
        card = card_address.normalize()
        
        # Compare components
        zip_match = billing.zip_code == card.zip_code
        country_match = billing.country_code == card.country_code
        
        # Address match (partial string matching)
        address_match = False
        if billing.street and card.street:
            # Check if one contains the other
            address_match = (
                billing.street in card.street or 
                card.street in billing.street or
                billing.street == card.street
            )
        
        # Determine match level
        if address_match and zip_match and country_match:
            match_level = AVSMatchLevel.FULL
            score = 100
            recommendation = "Full match - proceed with transaction"
        elif zip_match and country_match:
            match_level = AVSMatchLevel.PARTIAL
            score = 75
            recommendation = "ZIP match - consider proceeding"
        elif zip_match:
            match_level = AVSMatchLevel.ZIP_ONLY
            score = 50
            recommendation = "ZIP only match - medium risk"
        elif address_match:
            match_level = AVSMatchLevel.ADDRESS_ONLY
            score = 40
            recommendation = "Address only match - verify ZIP"
        else:
            match_level = AVSMatchLevel.NONE
            score = 0
            recommendation = "No match - high risk"
        
        return AVSResult(
            match_level=match_level.value,
            address_match=address_match,
            zip_match=zip_match,
            country_match=country_match,
            score=score,
            details=f"Address: {address_match}, ZIP: {zip_match}, Country: {country_match}",
            recommendation=recommendation
        )


class BINCountryMatcher:
    """Match le pays de l'adresse avec le pays du BIN."""
    
    # Mapping BIN prefix -> country (simplified)
    BIN_COUNTRY_MAP = {
        # France
        "4970": "FR", "4974": "FR", "4975": "FR", "4978": "FR",
        "5131": "FR", "5132": "FR", "5136": "FR",
        # USA
        "4": "US",  # Default Visa
        "51": "US", "52": "US", "53": "US", "54": "US", "55": "US",  # Default MC
        # UK
        "4543": "GB", "4658": "GB", "4659": "GB",
        "5404": "GB", "5405": "GB",
        # Germany
        "4000": "DE",
        "5168": "DE",
        # Spain
        "4548": "ES",
        # Italy
        "4850": "IT",
    }
    
    @classmethod
    def get_country(cls, card_number: str) -> Optional[BINCountryInfo]:
        """
        Détermine le pays probable d'une carte à partir de son BIN.
        
        Note: Ce n'est qu'une estimation basée sur les préfixes.
        Pour une vraie base BIN, utiliser addon-card-checker-bank.
        """
        if not card_number:
            return None
        
        clean = card_number.replace(" ", "").replace("-", "")
        
        # Try longest match first
        for length in [6, 5, 4, 3, 2, 1]:
            prefix = clean[:length]
            if prefix in cls.BIN_COUNTRY_MAP:
                country_code = cls.BIN_COUNTRY_MAP[prefix]
                return BINCountryInfo(
                    bin=clean[:6],
                    country_code=country_code,
                    country_name=cls._get_country_name(country_code),
                    confidence=0.7 if length < 4 else 0.9
                )
        
        return None
    
    @staticmethod
    def _get_country_name(code: str) -> str:
        """Convertit code pays en nom."""
        names = {
            "FR": "France",
            "US": "United States",
            "GB": "United Kingdom",
            "DE": "Germany",
            "ES": "Spain",
            "IT": "Italy",
            "NL": "Netherlands",
            "BE": "Belgium",
            "CH": "Switzerland",
            "CA": "Canada",
            "AU": "Australia",
        }
        return names.get(code, code)
    
    @classmethod
    def match_country(cls, card_number: str, address: Address) -> Tuple[bool, float, str]:
        """
        Vérifie si le pays de l'adresse correspond au pays du BIN.
        
        Returns:
            (match, confidence, message)
        """
        bin_info = cls.get_country(card_number)
        
        if not bin_info:
            return True, 0.5, "Could not determine card country"
        
        if address.country_code.upper() == bin_info.country_code:
            return True, bin_info.confidence, f"Country match: {bin_info.country_name}"
        else:
            return False, bin_info.confidence, f"Country mismatch: card from {bin_info.country_name}, address in {address.country_code}"


class AddressGenerator:
    """Génère des adresses réalistes par pays."""
    
    # Adresses de test par pays
    SAMPLE_ADDRESSES = {
        "FR": [
            Address(street="123 Rue de la Paix", city="Paris", zip_code="75001", country="France", country_code="FR"),
            Address(street="45 Avenue des Champs-Élysées", city="Paris", zip_code="75008", country="France", country_code="FR"),
            Address(street="10 Place Bellecour", city="Lyon", zip_code="69002", country="France", country_code="FR"),
        ],
        "US": [
            Address(street="123 Main Street", city="New York", state="NY", zip_code="10001", country="United States", country_code="US"),
            Address(street="456 Oak Avenue", city="Los Angeles", state="CA", zip_code="90001", country="United States", country_code="US"),
            Address(street="789 Elm Road", city="Chicago", state="IL", zip_code="60601", country="United States", country_code="US"),
        ],
        "GB": [
            Address(street="10 Downing Street", city="London", zip_code="SW1A 2AA", country="United Kingdom", country_code="GB"),
            Address(street="221B Baker Street", city="London", zip_code="NW1 6XE", country="United Kingdom", country_code="GB"),
        ],
        "DE": [
            Address(street="Friedrichstraße 123", city="Berlin", zip_code="10117", country="Germany", country_code="DE"),
            Address(street="Maximilianstraße 45", city="München", zip_code="80539", country="Germany", country_code="DE"),
        ],
    }
    
    @classmethod
    def get_address_for_country(cls, country_code: str) -> Optional[Address]:
        """Retourne une adresse aléatoire pour un pays."""
        addresses = cls.SAMPLE_ADDRESSES.get(country_code.upper(), [])
        if addresses:
            return random.choice(addresses)
        return None
    
    @classmethod
    def get_matching_address(cls, card_number: str) -> Optional[Address]:
        """Retourne une adresse correspondant au pays du BIN."""
        bin_info = BINCountryMatcher.get_country(card_number)
        if bin_info:
            return cls.get_address_for_country(bin_info.country_code)
        return None


class AVSManager:
    """Gestionnaire principal AVS."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.matcher = AVSMatcher()
        self.bin_matcher = BINCountryMatcher()
        self.address_generator = AddressGenerator()
        
        # Cache des adresses par carte
        self._card_addresses: Dict[str, Address] = {}
        self._load_addresses()
    
    def _load_addresses(self):
        """Charge les adresses sauvegardées."""
        path = self.data_dir / "card_addresses.json"
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for card_id, addr_data in data.items():
                        self._card_addresses[card_id] = Address.from_dict(addr_data)
            except Exception as e:
                logger.error(f"Failed to load addresses: {e}")
    
    def _save_addresses(self):
        """Sauvegarde les adresses."""
        try:
            path = self.data_dir / "card_addresses.json"
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                data = {cid: addr.to_dict() for cid, addr in self._card_addresses.items()}
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save addresses: {e}")
    
    def set_card_address(self, card_id: str, address: Address):
        """Associe une adresse à une carte."""
        self._card_addresses[card_id] = address
        self._save_addresses()
    
    def get_card_address(self, card_id: str) -> Optional[Address]:
        """Récupère l'adresse d'une carte."""
        return self._card_addresses.get(card_id)
    
    def verify_avs(self, card_id: str, billing_address: Address) -> AVSResult:
        """
        Vérifie l'AVS pour une carte.
        
        Args:
            card_id: ID de la carte
            billing_address: Adresse de facturation utilisée
        
        Returns:
            Résultat AVS
        """
        card_address = self._card_addresses.get(card_id)
        return self.matcher.match(billing_address, card_address)
    
    def check_country_match(self, card_number: str, address: Address) -> Dict[str, Any]:
        """Vérifie si l'adresse correspond au pays du BIN."""
        match, confidence, message = self.bin_matcher.match_country(card_number, address)
        bin_info = self.bin_matcher.get_country(card_number)
        
        return {
            "match": match,
            "confidence": confidence,
            "message": message,
            "card_country": bin_info.country_code if bin_info else None,
            "address_country": address.country_code
        }
    
    def suggest_address(self, card_number: str) -> Optional[Dict[str, Any]]:
        """Suggère une adresse correspondant au pays du BIN."""
        address = self.address_generator.get_matching_address(card_number)
        if address:
            return address.to_dict()
        return None
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques AVS."""
        total_cards = len(self._card_addresses)
        complete_addresses = sum(1 for a in self._card_addresses.values() if a.is_complete())
        
        countries = {}
        for addr in self._card_addresses.values():
            cc = addr.country_code or "unknown"
            countries[cc] = countries.get(cc, 0) + 1
        
        return {
            "total_addresses": total_cards,
            "complete_addresses": complete_addresses,
            "incomplete_addresses": total_cards - complete_addresses,
            "by_country": countries
        }


# Export
__all__ = [
    'AVSMatchLevel',
    'AddressType',
    'Address',
    'AVSResult',
    'AVSMatcher',
    'BINCountryMatcher',
    'AddressGenerator',
    'AVSManager'
]
