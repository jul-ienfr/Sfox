"""
Profile Generator - Generate realistic profiles for cards.
"""

import json
import uuid
import random
import string
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, asdict, field

logger = logging.getLogger("addon-card-checker.profile_generator")

# Try to import faker, fallback to simple generation
try:
    from faker import Faker
    FAKER_AVAILABLE = True
except ImportError:
    FAKER_AVAILABLE = False
    logger.warning("Faker not installed, using simple profile generation")


@dataclass
class CardProfile:
    """Profile associated with a card."""
    id: str
    card_id: str
    profile_name: str
    identity: Dict[str, Any]
    payment: Dict[str, Any]
    created_at: str = ""
    auto_generated: bool = True
    strategy: str = "realistic"
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.id:
            self.id = f"profile_{uuid.uuid4().hex[:12]}"
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'CardProfile':
        """Create from dictionary with field alias support."""
        # Mapping des alias de champs
        field_aliases = {
            'name': 'profile_name',
        }
        
        # Copier et normaliser les données
        normalized = {}
        for k, v in data.items():
            key = field_aliases.get(k, k)
            if key in cls.__dataclass_fields__:
                normalized[key] = v
        
        # Valeurs par défaut pour les champs obligatoires
        if 'card_id' not in normalized:
            # Utiliser preferred_cards[0] si disponible
            preferred = data.get('preferred_cards', [])
            normalized['card_id'] = preferred[0] if preferred else ""
        if 'profile_name' not in normalized:
            normalized['profile_name'] = data.get('name', "")
        if 'identity' not in normalized:
            normalized['identity'] = {}
        if 'payment' not in normalized:
            # Construire un objet payment par défaut
            normalized['payment'] = {}
        if 'id' not in normalized:
            normalized['id'] = ""
        
        # Stocker les champs supplémentaires dans metadata
        metadata = normalized.get('metadata', {})
        for key in ['country', 'preferred_cards', 'usage_count', 'success_rate', 'last_used', 'notes']:
            if key in data:
                metadata[key] = data[key]
        if metadata:
            normalized['metadata'] = metadata
        
        return cls(**{k: v for k, v in normalized.items() if k in cls.__dataclass_fields__})


class ProfileGenerator:
    """Generate profiles for payment cards."""
    
    PROFILES_FILE = "card_profiles.json"
    
    # Country-specific settings
    COUNTRY_CONFIG = {
        "FR": {
            "locale": "fr_FR",
            "phone_prefix": "+33",
            "phone_format": "+33 6 ## ## ## ##",
            "postal_format": "#####",
        },
        "US": {
            "locale": "en_US",
            "phone_prefix": "+1",
            "phone_format": "+1 (###) ###-####",
            "postal_format": "#####",
        },
        "UK": {
            "locale": "en_GB",
            "phone_prefix": "+44",
            "phone_format": "+44 7### ######",
            "postal_format": "??# #??",
        },
        "DE": {
            "locale": "de_DE",
            "phone_prefix": "+49",
            "phone_format": "+49 1## #######",
            "postal_format": "#####",
        },
        "ES": {
            "locale": "es_ES",
            "phone_prefix": "+34",
            "phone_format": "+34 6## ### ###",
            "postal_format": "#####",
        },
        "IT": {
            "locale": "it_IT",
            "phone_prefix": "+39",
            "phone_format": "+39 3## ### ####",
            "postal_format": "#####",
        },
        "GB": {
            "locale": "en_GB",
            "phone_prefix": "+44",
            "phone_format": "+44 7### ######",
            "postal_format": "??# #??",
        },
    }
    
    def __init__(self, data_dir: Path, config: Optional[Dict[str, Any]] = None):
        self.data_dir = Path(data_dir)
        self.profiles_file = self.data_dir / self.PROFILES_FILE
        self.config = config or {}
        self._profiles: Dict[str, CardProfile] = {}
        self._fakers: Dict[str, Any] = {}
        self._load()
        self._init_fakers()
    
    def _load(self):
        """Load profiles from file."""
        if self.profiles_file.exists():
            try:
                with open(self.profiles_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._profiles = {
                        p['id']: CardProfile.from_dict(p)
                        for p in data
                    }
                logger.info(f"Loaded {len(self._profiles)} profiles")
            except Exception as e:
                logger.error(f"Failed to load profiles: {e}")
    
    def _save(self):
        """Save profiles to file."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.profiles_file, 'w', encoding='utf-8') as f:
                json.dump([p.to_dict() for p in self._profiles.values()], f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            logger.error(f"Failed to save profiles: {e}")
            return False
    
    def _init_fakers(self):
        """Initialize Faker instances for each locale."""
        if not FAKER_AVAILABLE:
            return
        
        for country, cfg in self.COUNTRY_CONFIG.items():
            try:
                self._fakers[country] = Faker(cfg["locale"])
            except Exception:
                self._fakers[country] = Faker("en_US")
        
        # Default faker
        self._fakers["default"] = Faker("en_US")
    
    def _get_faker(self, country: str = "US") -> Any:
        """Get Faker instance for country."""
        if not FAKER_AVAILABLE:
            return None
        return self._fakers.get(country, self._fakers.get("default"))
    
    # ==================== Generation ====================
    
    def generate(self, card: Dict[str, Any], strategy: str = "realistic") -> CardProfile:
        """
        Generate a profile for a card.
        
        Strategies:
        - minimal: Just payment info
        - realistic: Full fake identity
        - from_cardholder: Based on cardholder name
        """
        card_id = card.get("id", "")
        cardholder = card.get("cardholder_name", "")
        default_country = self.config.get("profile_country", "US") or "US"
        country = card.get("country") or default_country

        if strategy == "minimal":
            identity = self._generate_minimal(cardholder, country)
        elif strategy == "from_cardholder":
            identity = self._generate_from_cardholder(cardholder, country)
        else:  # realistic
            identity = self._generate_realistic(country)
        
        # Build payment info
        payment = {
            "card_number": card.get("number", ""),
            "expiry": f"{card.get('expiry_month', '').zfill(2)}/{card.get('expiry_year', '')[-2:]}",
            "cvv": card.get("cvv", ""),
            "cardholder": cardholder or f"{identity['first_name']} {identity['last_name']}".upper()
        }
        
        # Generate profile name
        last4 = card.get("number", "")[-4:] if card.get("number") else "XXXX"
        profile_name = f"CARD_{last4}_{identity['first_name'].upper()}"
        
        profile = CardProfile(
            id="",
            card_id=card_id,
            profile_name=profile_name,
            identity=identity,
            payment=payment,
            strategy=strategy
        )
        
        # Save
        self._profiles[profile.id] = profile
        self._save()
        
        logger.info(f"Generated profile {profile.id} for card {card_id}")
        return profile
    
    def _generate_minimal(self, cardholder: str, country: str) -> Dict[str, Any]:
        """Generate minimal identity."""
        parts = cardholder.split() if cardholder else ["John", "Doe"]
        first = parts[0] if parts else "John"
        last = parts[-1] if len(parts) > 1 else "Doe"
        
        return {
            "first_name": first.title(),
            "last_name": last.title(),
            "email": "",
            "phone": "",
            "address": "",
            "city": "",
            "postal_code": "",
            "country": country
        }
    
    def _generate_from_cardholder(self, cardholder: str, country: str) -> Dict[str, Any]:
        """Generate identity based on cardholder name."""
        parts = cardholder.split() if cardholder else ["John", "Doe"]
        first = parts[0] if parts else "John"
        last = parts[-1] if len(parts) > 1 else "Doe"
        
        faker = self._get_faker(country)
        cfg = self.COUNTRY_CONFIG.get(country, self.COUNTRY_CONFIG["US"])
        
        if FAKER_AVAILABLE and faker:
            email_domain = random.choice(["gmail.com", "yahoo.com", "outlook.com", "hotmail.com"])
            email = f"{first.lower()}.{last.lower()}{random.randint(1, 99)}@{email_domain}"
            
            return {
                "first_name": first.title(),
                "last_name": last.title(),
                "email": email,
                "phone": self._format_phone(cfg["phone_format"]),
                "address": faker.street_address(),
                "city": faker.city(),
                "postal_code": faker.postcode(),
                "country": country
            }
        else:
            return self._generate_simple(first, last, country)
    
    def _generate_realistic(self, country: str) -> Dict[str, Any]:
        """Generate fully realistic fake identity."""
        faker = self._get_faker(country)
        cfg = self.COUNTRY_CONFIG.get(country, self.COUNTRY_CONFIG["US"])
        
        if FAKER_AVAILABLE and faker:
            first = faker.first_name()
            last = faker.last_name()
            email_domain = random.choice(["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "protonmail.com"])
            
            return {
                "first_name": first,
                "last_name": last,
                "email": f"{first.lower()}.{last.lower()}{random.randint(1, 999)}@{email_domain}",
                "phone": self._format_phone(cfg["phone_format"]),
                "address": faker.street_address(),
                "city": faker.city(),
                "postal_code": faker.postcode(),
                "country": country
            }
        else:
            return self._generate_simple("John", "Doe", country)
    
    def _generate_simple(self, first: str, last: str, country: str) -> Dict[str, Any]:
        """Simple generation without Faker."""
        email_domain = random.choice(["gmail.com", "yahoo.com", "outlook.com"])
        cfg = self.COUNTRY_CONFIG.get(country, self.COUNTRY_CONFIG["US"])
        
        return {
            "first_name": first.title(),
            "last_name": last.title(),
            "email": f"{first.lower()}.{last.lower()}{random.randint(1, 999)}@{email_domain}",
            "phone": self._format_phone(cfg["phone_format"]),
            "address": f"{random.randint(1, 999)} Main Street",
            "city": "City",
            "postal_code": self._format_postal(cfg["postal_format"]),
            "country": country
        }
    
    def _format_phone(self, fmt: str) -> str:
        """Format phone number from pattern."""
        result = ""
        for c in fmt:
            if c == "#":
                result += str(random.randint(0, 9))
            else:
                result += c
        return result
    
    def _format_postal(self, fmt: str) -> str:
        """Format postal code from pattern."""
        result = ""
        for c in fmt:
            if c == "#":
                result += str(random.randint(0, 9))
            elif c == "?":
                result += random.choice(string.ascii_uppercase)
            else:
                result += c
        return result
    
    # ==================== CRUD ====================
    
    def get(self, profile_id: str) -> Optional[CardProfile]:
        """Get a profile by ID."""
        return self._profiles.get(profile_id)
    
    def get_by_card(self, card_id: str) -> Optional[CardProfile]:
        """Get profile by card ID."""
        for profile in self._profiles.values():
            if profile.card_id == card_id:
                return profile
        return None
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Get all profiles."""
        return [p.to_dict() for p in self._profiles.values()]
    
    def delete(self, profile_id: str) -> bool:
        """Delete a profile."""
        if profile_id in self._profiles:
            del self._profiles[profile_id]
            self._save()
            return True
        return False
    
    def delete_by_card(self, card_id: str) -> bool:
        """Delete profile by card ID."""
        profile = self.get_by_card(card_id)
        if profile:
            return self.delete(profile.id)
        return False

    def clear_all(self) -> int:
        """Delete all profiles."""
        count = len(self._profiles)
        self._profiles.clear()
        self._save()
        logger.info(f"Cleared all {count} profiles")
        return count
    
    # ==================== Bulk ====================
    
    def generate_for_cards(self, cards: List[Dict[str, Any]], strategy: str = "realistic") -> List[CardProfile]:
        """Generate profiles for multiple cards."""
        profiles = []
        for card in cards:
            # Skip if already has profile
            if not self.get_by_card(card.get("id", "")):
                profile = self.generate(card, strategy)
                profiles.append(profile)
        return profiles
    
    def generate_variants(self, card: Dict[str, Any], count: int = 3, vary_fields: List[str] = None) -> List[CardProfile]:
        """
        Generate multiple profile variants for a single card.
        
        Args:
            card: Card data
            count: Number of variants to generate
            vary_fields: Fields to vary (default: address, phone, email)
        
        Returns:
            List of CardProfile variants
        """
        if vary_fields is None:
            vary_fields = ["address", "phone", "email"]
        
        card_id = card.get("id", "")
        cardholder = card.get("cardholder_name", "")
        default_country = self.config.get("profile_country", "US") or "US"
        country = card.get("country") or default_country

        # Parse cardholder name
        parts = cardholder.split() if cardholder else ["John", "Doe"]
        first = parts[0] if parts else "John"
        last = parts[-1] if len(parts) > 1 else "Doe"
        
        variants = []
        faker = self._get_faker(country)
        cfg = self.COUNTRY_CONFIG.get(country, self.COUNTRY_CONFIG["US"])
        
        for i in range(count):
            # Base identity
            if FAKER_AVAILABLE and faker:
                email_domain = random.choice(["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "protonmail.com"])
                identity = {
                    "first_name": first.title(),
                    "last_name": last.title(),
                    "email": f"{first.lower()}.{last.lower()}{random.randint(1, 999)}@{email_domain}",
                    "phone": self._format_phone(cfg["phone_format"]),
                    "address": faker.street_address(),
                    "city": faker.city(),
                    "postal_code": faker.postcode(),
                    "country": country
                }
            else:
                identity = self._generate_simple(first, last, country)
            
            # Build payment info
            payment = {
                "card_number": card.get("number", ""),
                "expiry": f"{card.get('expiry_month', '').zfill(2)}/{card.get('expiry_year', '')[-2:]}",
                "cvv": card.get("cvv", ""),
                "cardholder": cardholder or f"{identity['first_name']} {identity['last_name']}".upper()
            }
            
            # Generate profile name with variant index
            last4 = card.get("number", "")[-4:] if card.get("number") else "XXXX"
            profile_name = f"CARD_{last4}_{identity['first_name'].upper()}_V{i+1}"
            
            profile = CardProfile(
                id="",
                card_id=card_id,
                profile_name=profile_name,
                identity=identity,
                payment=payment,
                strategy="variant",
                metadata={"variant_index": i + 1, "total_variants": count}
            )
            
            # Save
            self._profiles[profile.id] = profile
            variants.append(profile)
        
        self._save()
        logger.info(f"Generated {count} variants for card {card_id}")
        return variants
    
    def get_variants_for_card(self, card_id: str) -> List[CardProfile]:
        """Get all profile variants for a card."""
        return [p for p in self._profiles.values() if p.card_id == card_id]
    
    def count(self) -> int:
        """Count profiles."""
        return len(self._profiles)
    
    def to_camoufox_profile(self, profile: CardProfile) -> Dict[str, Any]:
        """Convert to browser profile format (Camoufox/Playwright)."""
        identity = profile.identity
        payment = profile.payment
        
        return {
            "profile_name": profile.profile_name,
            "identity": {
                "first_name": identity.get("first_name", ""),
                "last_name": identity.get("last_name", ""),
                "email": identity.get("email", ""),
                "phone": identity.get("phone", ""),
            },
            "address": {
                "street": identity.get("address", ""),
                "city": identity.get("city", ""),
                "postal_code": identity.get("postal_code", ""),
                "country": identity.get("country", ""),
            },
            "payment": {
                "card_number": payment.get("card_number", ""),
                "card_expiry": payment.get("expiry", ""),
                "card_cvv": payment.get("cvv", ""),
                "card_holder": payment.get("cardholder", ""),
            },
            "metadata": {
                "card_checker_profile_id": profile.id,
                "card_id": profile.card_id,
                "auto_generated": profile.auto_generated
            }
        }
