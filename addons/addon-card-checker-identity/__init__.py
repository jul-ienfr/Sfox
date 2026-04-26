"""
addon-card-checker-identity - TIER 2 Module
============================================

Gestion des identités pour les tests de cartes.

Fonctionnalités:
- Génération d'identités complètes (nom, adresse, téléphone, email)
- Matching identité/carte (pays, cohérence)
- Pool d'identités réutilisables
- Rotation automatique
- Validation des données générées
"""

import json
import random
import string
import logging
import importlib.util
from pathlib import Path
from datetime import datetime, date
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, asdict, field

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
logger = setup_logger("addon-card-checker-identity")

__version__ = "1.0.0"
__author__ = "Camoufox Team"

# PII fields that should be encrypted at rest
_PII_FIELDS = ("first_name", "last_name", "full_name", "email", "phone", "street", "street2", "city")

# Lazy-loaded CardEncryption instance for PII protection
_pii_encryptor = None
_pii_encryptor_loaded = False


def _get_pii_encryptor():
    """Lazily load CardEncryption from addon-card-checker for PII encryption."""
    global _pii_encryptor, _pii_encryptor_loaded
    if _pii_encryptor_loaded:
        return _pii_encryptor
    _pii_encryptor_loaded = True
    try:
        security_path = Path(__file__).parent.parent / "addon-card-checker" / "security.py"
        if not security_path.exists():
            logger.warning("CardEncryption not available (security.py not found) - PII stored as plaintext")
            return None
        spec = importlib.util.spec_from_file_location("card_checker_security", security_path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _pii_encryptor = mod.CardEncryption()
        if not _pii_encryptor._has_crypto:
            logger.warning("cryptography package not installed - PII stored as plaintext")
            _pii_encryptor = None
        return _pii_encryptor
    except Exception as e:
        logger.warning(f"Could not initialize PII encryption: {e} - PII stored as plaintext")
        return None


@dataclass
class Identity:
    """Identité complète pour les tests."""
    id: str = ""
    
    # Nom
    first_name: str = ""
    last_name: str = ""
    full_name: str = ""
    gender: str = ""  # "M", "F"
    
    # Coordonnées
    email: str = ""
    phone: str = ""
    phone_country_code: str = ""
    
    # Adresse
    street: str = ""
    street2: str = ""
    city: str = ""
    state: str = ""
    zip_code: str = ""
    country: str = ""
    country_code: str = ""
    
    # Métadonnées
    birth_date: str = ""
    age: int = 0
    locale: str = "fr_FR"
    
    # Tracking
    created_at: str = ""
    used_count: int = 0
    last_used: Optional[str] = None
    linked_card_id: Optional[str] = None
    
    def __post_init__(self):
        if not self.id:
            import uuid
            self.id = f"identity_{uuid.uuid4().hex[:12]}"
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
        if self.first_name and self.last_name and not self.full_name:
            self.full_name = f"{self.first_name} {self.last_name}"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Identity':
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


# Données de génération par pays
LOCALE_DATA = {
    "fr_FR": {
        "first_names_m": ["Jean", "Pierre", "Michel", "Philippe", "François", "Nicolas", "Thomas", "Lucas", "Hugo", "Julien"],
        "first_names_f": ["Marie", "Sophie", "Isabelle", "Catherine", "Nathalie", "Valérie", "Céline", "Camille", "Emma", "Léa"],
        "last_names": ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand", "Leroy", "Moreau"],
        "cities": [
            {"city": "Paris", "zip": "75001", "state": ""},
            {"city": "Lyon", "zip": "69001", "state": ""},
            {"city": "Marseille", "zip": "13001", "state": ""},
            {"city": "Toulouse", "zip": "31000", "state": ""},
            {"city": "Nice", "zip": "06000", "state": ""},
            {"city": "Bordeaux", "zip": "33000", "state": ""},
            {"city": "Lille", "zip": "59000", "state": ""},
        ],
        "streets": ["Rue de la Paix", "Avenue des Champs-Élysées", "Boulevard Haussmann", "Rue du Commerce", "Place Bellecour"],
        "phone_prefix": "+33",
        "phone_format": "6XXXXXXXX",  # 9 digits after prefix
        "email_domains": ["gmail.com", "orange.fr", "free.fr", "yahoo.fr", "outlook.fr"],
        "country": "France",
        "country_code": "FR"
    },
    "en_US": {
        "first_names_m": ["John", "James", "Michael", "Robert", "David", "William", "Joseph", "Charles", "Thomas", "Daniel"],
        "first_names_f": ["Mary", "Patricia", "Jennifer", "Linda", "Elizabeth", "Barbara", "Susan", "Jessica", "Sarah", "Karen"],
        "last_names": ["Smith", "Johnson", "Williams", "Brown", "Jones", "Miller", "Davis", "Garcia", "Rodriguez", "Wilson"],
        "cities": [
            {"city": "New York", "zip": "10001", "state": "NY"},
            {"city": "Los Angeles", "zip": "90001", "state": "CA"},
            {"city": "Chicago", "zip": "60601", "state": "IL"},
            {"city": "Houston", "zip": "77001", "state": "TX"},
            {"city": "Phoenix", "zip": "85001", "state": "AZ"},
        ],
        "streets": ["Main Street", "Oak Avenue", "Maple Drive", "Cedar Lane", "Park Boulevard"],
        "phone_prefix": "+1",
        "phone_format": "XXXXXXXXXX",  # 10 digits
        "email_domains": ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com"],
        "country": "United States",
        "country_code": "US"
    },
    "en_GB": {
        "first_names_m": ["James", "Oliver", "William", "Harry", "George", "Jack", "Thomas", "Henry", "Charlie", "Oscar"],
        "first_names_f": ["Olivia", "Emily", "Amelia", "Isla", "Sophie", "Grace", "Lily", "Jessica", "Emma", "Charlotte"],
        "last_names": ["Smith", "Jones", "Taylor", "Brown", "Wilson", "Evans", "Thomas", "Johnson", "Roberts", "Walker"],
        "cities": [
            {"city": "London", "zip": "SW1A 1AA", "state": ""},
            {"city": "Manchester", "zip": "M1 1AA", "state": ""},
            {"city": "Birmingham", "zip": "B1 1AA", "state": ""},
            {"city": "Leeds", "zip": "LS1 1AA", "state": ""},
            {"city": "Liverpool", "zip": "L1 1AA", "state": ""},
        ],
        "streets": ["High Street", "Church Road", "Station Road", "Park Lane", "Victoria Road"],
        "phone_prefix": "+44",
        "phone_format": "7XXXXXXXXX",  # 10 digits
        "email_domains": ["gmail.com", "yahoo.co.uk", "outlook.com", "hotmail.co.uk", "btinternet.com"],
        "country": "United Kingdom",
        "country_code": "GB"
    },
    "de_DE": {
        "first_names_m": ["Lukas", "Leon", "Maximilian", "Felix", "Paul", "Jonas", "Tim", "Finn", "Elias", "Noah"],
        "first_names_f": ["Mia", "Emma", "Hannah", "Sofia", "Anna", "Lea", "Lena", "Marie", "Leonie", "Emily"],
        "last_names": ["Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz", "Hoffmann"],
        "cities": [
            {"city": "Berlin", "zip": "10115", "state": ""},
            {"city": "München", "zip": "80331", "state": ""},
            {"city": "Hamburg", "zip": "20095", "state": ""},
            {"city": "Frankfurt", "zip": "60311", "state": ""},
            {"city": "Köln", "zip": "50667", "state": ""},
        ],
        "streets": ["Hauptstraße", "Bahnhofstraße", "Schulstraße", "Gartenstraße", "Kirchstraße"],
        "phone_prefix": "+49",
        "phone_format": "1XXXXXXXXXX",  # 11 digits
        "email_domains": ["gmail.com", "web.de", "gmx.de", "t-online.de", "outlook.de"],
        "country": "Germany",
        "country_code": "DE"
    },
}


class IdentityGenerator:
    """Génère des identités réalistes."""
    
    def __init__(self, locale: str = "fr_FR"):
        self.locale = locale
        self.data = LOCALE_DATA.get(locale, LOCALE_DATA["fr_FR"])
    
    def generate(self, gender: str = None) -> Identity:
        """Génère une identité aléatoire."""
        if not gender:
            gender = random.choice(["M", "F"])
        
        # Nom
        if gender == "M":
            first_name = random.choice(self.data["first_names_m"])
        else:
            first_name = random.choice(self.data["first_names_f"])
        
        last_name = random.choice(self.data["last_names"])
        
        # Adresse
        city_info = random.choice(self.data["cities"])
        street_number = random.randint(1, 200)
        street = f"{street_number} {random.choice(self.data['streets'])}"
        
        # Téléphone
        phone_format = self.data["phone_format"]
        phone_digits = ''.join(
            random.choice(string.digits) if c == 'X' else c 
            for c in phone_format
        )
        phone = f"{self.data['phone_prefix']}{phone_digits}"
        
        # Email
        email_name = f"{first_name.lower()}.{last_name.lower()}{random.randint(1, 99)}"
        email_name = email_name.replace(" ", "").replace("'", "")
        # Normalize accents
        import unicodedata
        email_name = unicodedata.normalize('NFKD', email_name).encode('ASCII', 'ignore').decode('ASCII')
        email_domain = random.choice(self.data["email_domains"])
        email = f"{email_name}@{email_domain}"
        
        # Date de naissance (18-65 ans)
        age = random.randint(18, 65)
        birth_year = datetime.now().year - age
        birth_month = random.randint(1, 12)
        birth_day = random.randint(1, 28)
        birth_date = f"{birth_year}-{birth_month:02d}-{birth_day:02d}"
        
        return Identity(
            first_name=first_name,
            last_name=last_name,
            gender=gender,
            email=email,
            phone=phone,
            phone_country_code=self.data["phone_prefix"],
            street=street,
            city=city_info["city"],
            state=city_info.get("state", ""),
            zip_code=city_info["zip"],
            country=self.data["country"],
            country_code=self.data["country_code"],
            birth_date=birth_date,
            age=age,
            locale=self.locale
        )
    
    def generate_matching(self, card: Dict[str, Any]) -> Identity:
        """Génère une identité cohérente avec une carte."""
        # Utiliser le nom du cardholder si disponible
        cardholder = card.get("cardholder_name", "")
        
        identity = self.generate()
        
        if cardholder:
            parts = cardholder.strip().upper().split()
            if len(parts) >= 2:
                identity.first_name = parts[0].title()
                identity.last_name = " ".join(parts[1:]).title()
                identity.full_name = f"{identity.first_name} {identity.last_name}"
        
        # Lier à la carte
        identity.linked_card_id = card.get("id")
        
        return identity


class IdentityPool:
    """Pool d'identités réutilisables."""
    
    POOL_FILE = "identity_pool.json"
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self._identities: Dict[str, Identity] = {}
        self._load()
    
    def _load(self):
        """Charge le pool depuis le fichier, decrypting PII fields."""
        path = self.data_dir / self.POOL_FILE
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    # Decrypt PII fields if encrypted
                    enc = _get_pii_encryptor()
                    for item in data:
                        if enc:
                            for field in _PII_FIELDS:
                                val = item.get(field, "")
                                if isinstance(val, str) and val.startswith("ENC:"):
                                    try:
                                        item[field] = enc.decrypt(val)
                                    except Exception:
                                        pass  # Keep as-is if decryption fails
                    self._identities = {
                        i['id']: Identity.from_dict(i) for i in data
                    }
                logger.info(f"Loaded {len(self._identities)} identities")
            except Exception as e:
                logger.error(f"Failed to load identity pool: {e}")
    
    def _save(self):
        """Sauvegarde le pool, encrypting PII fields."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / self.POOL_FILE
            items = [i.to_dict() for i in self._identities.values()]
            # Encrypt PII fields before writing
            enc = _get_pii_encryptor()
            if enc:
                for item in items:
                    for field in _PII_FIELDS:
                        val = item.get(field, "")
                        if isinstance(val, str) and val and not val.startswith("ENC:"):
                            try:
                                item[field] = enc.encrypt(val)
                            except Exception:
                                pass  # Keep plaintext if encryption fails
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(items, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save identity pool: {e}")
    
    def add(self, identity: Identity) -> str:
        """Ajoute une identité au pool."""
        self._identities[identity.id] = identity
        self._save()
        return identity.id
    
    def get(self, identity_id: str) -> Optional[Identity]:
        """Récupère une identité."""
        return self._identities.get(identity_id)
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Récupère toutes les identités."""
        return [i.to_dict() for i in self._identities.values()]
    
    def get_for_card(self, card_id: str) -> Optional[Identity]:
        """Récupère l'identité liée à une carte."""
        for identity in self._identities.values():
            if identity.linked_card_id == card_id:
                return identity
        return None
    
    def get_by_country(self, country_code: str) -> List[Identity]:
        """Récupère les identités d'un pays."""
        return [i for i in self._identities.values() if i.country_code == country_code]
    
    def get_least_used(self, country_code: str = None) -> Optional[Identity]:
        """Récupère l'identité la moins utilisée."""
        candidates = list(self._identities.values())
        
        if country_code:
            candidates = [i for i in candidates if i.country_code == country_code]
        
        if not candidates:
            return None
        
        # Trier par nombre d'utilisations
        candidates.sort(key=lambda x: x.used_count)
        return candidates[0]
    
    def mark_used(self, identity_id: str):
        """Marque une identité comme utilisée."""
        identity = self._identities.get(identity_id)
        if identity:
            identity.used_count += 1
            identity.last_used = datetime.utcnow().isoformat() + "Z"
            self._save()
    
    def link_to_card(self, identity_id: str, card_id: str):
        """Lie une identité à une carte."""
        identity = self._identities.get(identity_id)
        if identity:
            identity.linked_card_id = card_id
            self._save()
    
    def delete(self, identity_id: str) -> bool:
        """Supprime une identité."""
        if identity_id in self._identities:
            del self._identities[identity_id]
            self._save()
            return True
        return False
    
    def count(self) -> int:
        """Retourne le nombre d'identités."""
        return len(self._identities)
    
    def populate(self, count: int, locale: str = "fr_FR"):
        """Pré-remplit le pool avec des identités."""
        generator = IdentityGenerator(locale)
        for _ in range(count):
            identity = generator.generate()
            self._identities[identity.id] = identity
        self._save()
        logger.info(f"Populated pool with {count} identities ({locale})")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques du pool."""
        identities = list(self._identities.values())
        
        by_country = {}
        by_gender = {"M": 0, "F": 0}
        total_used = 0
        
        for identity in identities:
            cc = identity.country_code
            by_country[cc] = by_country.get(cc, 0) + 1
            by_gender[identity.gender] = by_gender.get(identity.gender, 0) + 1
            if identity.used_count > 0:
                total_used += 1
        
        return {
            "total": len(identities),
            "used": total_used,
            "unused": len(identities) - total_used,
            "by_country": by_country,
            "by_gender": by_gender,
            "linked_to_cards": sum(1 for i in identities if i.linked_card_id)
        }


class IdentityManager:
    """Gestionnaire principal des identités."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.pool = IdentityPool(data_dir, config)
        self.generators: Dict[str, IdentityGenerator] = {}
    
    def _get_generator(self, locale: str) -> IdentityGenerator:
        """Récupère ou crée un générateur pour un locale."""
        if locale not in self.generators:
            self.generators[locale] = IdentityGenerator(locale)
        return self.generators[locale]
    
    def generate(self, locale: str = "fr_FR", gender: str = None, 
                 add_to_pool: bool = True) -> Identity:
        """Génère une nouvelle identité."""
        generator = self._get_generator(locale)
        identity = generator.generate(gender)
        
        if add_to_pool:
            self.pool.add(identity)
        
        return identity
    
    def generate_for_card(self, card: Dict[str, Any], 
                          add_to_pool: bool = True) -> Identity:
        """Génère une identité pour une carte."""
        # Déterminer le locale depuis le pays de la carte
        country = card.get("country", "FR")
        locale_map = {
            "FR": "fr_FR",
            "US": "en_US",
            "GB": "en_GB",
            "DE": "de_DE"
        }
        locale = locale_map.get(country, "fr_FR")
        
        generator = self._get_generator(locale)
        identity = generator.generate_matching(card)
        
        if add_to_pool:
            self.pool.add(identity)
        
        return identity
    
    def get_or_generate(self, card: Dict[str, Any]) -> Identity:
        """Récupère l'identité d'une carte ou en génère une nouvelle."""
        card_id = card.get("id", "")
        
        # Chercher une identité existante
        existing = self.pool.get_for_card(card_id)
        if existing:
            return existing
        
        # Générer une nouvelle
        identity = self.generate_for_card(card)
        self.pool.link_to_card(identity.id, card_id)
        
        return identity
    
    def get_identity(self, identity_id: str) -> Optional[Identity]:
        """Récupère une identité par ID."""
        return self.pool.get(identity_id)

    def update_identity(self, identity_id: str, data: Dict[str, Any]) -> Optional[Identity]:
        """Met à jour une identité existante."""
        identity = self.pool.get(identity_id)
        if not identity:
            return None

        # Mapping JS camelCase -> Python snake_case
        field_map = {
            "firstName": "first_name", "lastName": "last_name",
            "email": "email", "phone": "phone",
            "address": "street", "street": "street", "street2": "street2",
            "city": "city", "state": "state",
            "zipCode": "zip_code", "zip_code": "zip_code",
            "country": "country", "countryCode": "country_code",
            "dateOfBirth": "birth_date", "birth_date": "birth_date",
            "gender": "gender", "locale": "locale",
            "first_name": "first_name", "last_name": "last_name",
            "full_name": "full_name",
        }

        for js_key, py_key in field_map.items():
            if js_key in data:
                setattr(identity, py_key, data[js_key])

        # Recalculer full_name si prenom/nom modifie
        if identity.first_name and identity.last_name:
            identity.full_name = f"{identity.first_name} {identity.last_name}"

        self.pool._save()
        return identity
    
    def get_all(self) -> List[Dict[str, Any]]:
        """Récupère toutes les identités."""
        return self.pool.get_all()
    
    def delete(self, identity_id: str) -> bool:
        """Supprime une identité."""
        return self.pool.delete(identity_id)
    
    def populate_pool(self, count: int = 100, locale: str = "fr_FR"):
        """Pré-remplit le pool."""
        self.pool.populate(count, locale)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques."""
        return self.pool.get_statistics()


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-card-checker-identity registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass


def register_flask(app, socketio=None):
    """Enregistre l'addon avec l'application Flask."""
    if not app or not hasattr(app, 'root_path'):
        return None
    
    from flask import Blueprint, request, jsonify
    
    bp = Blueprint('card_checker_identity', __name__, url_prefix='/api/card-checker/identity')
    
    # Get data dir from app
    data_dir = Path(app.root_path).parent / "data"
    manager = IdentityManager(data_dir)
    
    @bp.route('/generate', methods=['POST'])
    def generate_identity():
        """Génère une nouvelle identité."""
        data = request.get_json() or {}
        locale = data.get('locale', 'fr_FR')
        gender = data.get('gender')
        
        identity = manager.generate(locale, gender)
        return jsonify(identity.to_dict()), 201
    
    @bp.route('/generate-for-card', methods=['POST'])
    def generate_for_card():
        """Génère une identité pour une carte."""
        data = request.get_json()
        if not data:
            return jsonify({"error": "Card data required"}), 400
        
        identity = manager.generate_for_card(data)
        return jsonify(identity.to_dict()), 201
    
    @bp.route('/', methods=['GET'])
    def list_identities():
        """Liste toutes les identités."""
        identities = manager.get_all()
        return jsonify({
            "identities": identities,
            "total": len(identities)
        })
    
    @bp.route('/<identity_id>', methods=['GET'])
    def get_identity(identity_id: str):
        """Récupère une identité."""
        identity = manager.get_identity(identity_id)
        if not identity:
            return jsonify({"error": "Identity not found"}), 404
        return jsonify(identity.to_dict())
    
    @bp.route('/<identity_id>', methods=['DELETE'])
    def delete_identity(identity_id: str):
        """Supprime une identité."""
        success = manager.delete(identity_id)
        if not success:
            return jsonify({"error": "Identity not found"}), 404
        return jsonify({"success": True, "deleted": identity_id})
    
    @bp.route('/populate', methods=['POST'])
    def populate_pool():
        """Pré-remplit le pool."""
        data = request.get_json() or {}
        count = data.get('count', 100)
        locale = data.get('locale', 'fr_FR')
        
        manager.populate_pool(count, locale)
        
        return jsonify({
            "success": True,
            "added": count,
            "locale": locale
        })
    
    @bp.route('/statistics', methods=['GET'])
    def get_statistics():
        """Retourne les statistiques."""
        return jsonify(manager.get_statistics())
    
    app.register_blueprint(bp)
    logger.info(f"addon-card-checker-identity v{__version__} registered")
    
    return {
        "name": "addon-card-checker-identity",
        "version": __version__,
        "status": "active",
        "api_prefix": "/api/card-checker/identity"
    }


# Export
__all__ = [
    'Identity',
    'IdentityGenerator',
    'IdentityPool',
    'IdentityManager',
    'register',
    '__version__'
]
