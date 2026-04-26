"""
Address Generator - Generate realistic addresses using Faker.

Supports multiple countries and generates addresses appropriate for card verification.
"""

from dataclasses import dataclass, field
from typing import Any, Optional
import logging
import random

try:
    from faker import Faker
    FAKER_AVAILABLE = True
except ImportError:
    FAKER_AVAILABLE = False

logger = logging.getLogger(__name__)


# Country to Faker locale mapping
COUNTRY_LOCALES = {
    "US": "en_US",
    "GB": "en_GB",
    "UK": "en_GB",
    "CA": "en_CA",
    "AU": "en_AU",
    "DE": "de_DE",
    "FR": "fr_FR",
    "ES": "es_ES",
    "IT": "it_IT",
    "NL": "nl_NL",
    "BE": "nl_BE",
    "BR": "pt_BR",
    "PT": "pt_PT",
    "MX": "es_MX",
    "AR": "es_AR",
    "JP": "ja_JP",
    "CN": "zh_CN",
    "KR": "ko_KR",
    "IN": "en_IN",
    "RU": "ru_RU",
    "PL": "pl_PL",
    "SE": "sv_SE",
    "NO": "no_NO",
    "DK": "da_DK",
    "FI": "fi_FI",
    "CH": "de_CH",
    "AT": "de_AT",
    "IE": "en_IE",
    "NZ": "en_NZ",
    "ZA": "en_ZA",
    "SG": "en_SG",
}

# US state abbreviations to names
US_STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming", "DC": "District of Columbia",
}


@dataclass
class Address:
    """Represents a full address."""
    
    street: str = ""
    street2: str = ""  # Apt, Suite, etc.
    city: str = ""
    state: str = ""  # State/Province/Region
    postal_code: str = ""
    country: str = "US"
    country_name: str = "United States"
    
    # Optional fields
    first_name: str = ""
    last_name: str = ""
    phone: str = ""
    email: str = ""
    company: str = ""
    
    # Metadata
    locale: str = "en_US"
    is_billing: bool = False
    is_shipping: bool = False
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "street": self.street,
            "street2": self.street2,
            "city": self.city,
            "state": self.state,
            "postal_code": self.postal_code,
            "country": self.country,
            "country_name": self.country_name,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "phone": self.phone,
            "email": self.email,
            "company": self.company,
        }
    
    @property
    def full_name(self) -> str:
        """Get full name."""
        return f"{self.first_name} {self.last_name}".strip()
    
    @property
    def one_line(self) -> str:
        """Get address as one line."""
        parts = [self.street]
        if self.street2:
            parts.append(self.street2)
        parts.append(self.city)
        if self.state:
            parts.append(self.state)
        parts.append(self.postal_code)
        parts.append(self.country)
        return ", ".join(filter(None, parts))
    
    def __str__(self) -> str:
        """String representation."""
        lines = []
        if self.full_name:
            lines.append(self.full_name)
        if self.company:
            lines.append(self.company)
        lines.append(self.street)
        if self.street2:
            lines.append(self.street2)
        lines.append(f"{self.city}, {self.state} {self.postal_code}")
        lines.append(self.country_name)
        return "\n".join(lines)


class AddressGenerator:
    """
    Generate realistic addresses using Faker.
    
    Supports multiple countries and locales.
    """
    
    def __init__(self):
        self._fakers: dict[str, Any] = {}
        self._default_faker: Optional[Any] = None
        
        if FAKER_AVAILABLE:
            self._default_faker = Faker("en_US")
            # Seed for reproducibility in tests
            Faker.seed(0)
    
    def _get_faker(self, locale: str) -> Any:
        """Get or create Faker instance for locale."""
        if not FAKER_AVAILABLE:
            return None
            
        if locale not in self._fakers:
            try:
                self._fakers[locale] = Faker(locale)
            except Exception:
                self._fakers[locale] = self._default_faker
        
        return self._fakers[locale]
    
    def generate(
        self,
        country: str = "US",
        region: Optional[str] = None,
        include_name: bool = True,
        include_phone: bool = False,
        include_email: bool = False,
        include_company: bool = False,
        complete: bool = False
    ) -> Address:
        """
        Generate a realistic address for a country.
        
        Args:
            country: ISO country code (US, GB, CA, etc.)
            region: Optional state/region to use
            include_name: Include first/last name
            include_phone: Include phone number
            include_email: Include email address
            include_company: Include company name
            complete: Include all optional fields
            
        Returns:
            Generated Address
        """
        country = country.upper()
        locale = COUNTRY_LOCALES.get(country, "en_US")
        fake = self._get_faker(locale)
        
        if complete:
            include_name = include_phone = include_email = True
        
        # Generate base address
        address = Address(
            country=country,
            locale=locale
        )
        
        if fake:
            address = self._generate_with_faker(
                fake, country, region, 
                include_name, include_phone, include_email, include_company
            )
        else:
            address = self._generate_fallback(country, region)
        
        return address
    
    def _generate_with_faker(
        self,
        fake: Any,
        country: str,
        region: Optional[str],
        include_name: bool,
        include_phone: bool,
        include_email: bool,
        include_company: bool
    ) -> Address:
        """Generate address using Faker."""
        address = Address(
            country=country,
            locale=COUNTRY_LOCALES.get(country, "en_US")
        )
        
        # Street address
        address.street = fake.street_address()
        
        # Sometimes add apartment/unit
        if random.random() < 0.3:
            address.street2 = fake.secondary_address()
        
        # City
        address.city = fake.city()
        
        # State/Province (country-specific)
        if region:
            address.state = region
        elif country == "US":
            address.state = fake.state_abbr()
        elif country in ("CA", "AU"):
            address.state = fake.state_abbr() if hasattr(fake, "state_abbr") else fake.province() if hasattr(fake, "province") else ""
        elif country == "GB":
            address.state = fake.county() if hasattr(fake, "county") else ""
        else:
            # Try common attribute names
            for attr in ("state", "province", "region", "county", "state_abbr"):
                if hasattr(fake, attr):
                    try:
                        address.state = getattr(fake, attr)()
                        break
                    except Exception:
                        continue
        
        # Postal code
        address.postal_code = fake.postcode()
        
        # Country name
        country_names = {
            "US": "United States",
            "GB": "United Kingdom",
            "UK": "United Kingdom",
            "CA": "Canada",
            "AU": "Australia",
            "DE": "Germany",
            "FR": "France",
            "ES": "Spain",
            "IT": "Italy",
            "NL": "Netherlands",
            "JP": "Japan",
            "CN": "China",
            "BR": "Brazil",
        }
        address.country_name = country_names.get(country, fake.country() if hasattr(fake, "country") else country)
        
        # Optional fields
        if include_name:
            address.first_name = fake.first_name()
            address.last_name = fake.last_name()
        
        if include_phone:
            address.phone = fake.phone_number()
        
        if include_email:
            if address.first_name and address.last_name:
                address.email = f"{address.first_name.lower()}.{address.last_name.lower()}@{fake.free_email_domain()}"
            else:
                address.email = fake.email()
        
        if include_company:
            address.company = fake.company()
        
        return address
    
    def _generate_fallback(self, country: str, region: Optional[str]) -> Address:
        """Generate address without Faker (fallback)."""
        # Simple fallback addresses
        fallbacks = {
            "US": Address(
                street="123 Main Street",
                city="New York",
                state="NY",
                postal_code="10001",
                country="US",
                country_name="United States"
            ),
            "GB": Address(
                street="10 Downing Street",
                city="London",
                state="Greater London",
                postal_code="SW1A 2AA",
                country="GB",
                country_name="United Kingdom"
            ),
            "CA": Address(
                street="100 Queen Street",
                city="Toronto",
                state="ON",
                postal_code="M5H 2N2",
                country="CA",
                country_name="Canada"
            ),
        }
        
        address = fallbacks.get(country, fallbacks["US"])
        address.country = country
        if region:
            address.state = region
        
        return address
    
    def generate_for_bin(
        self,
        bin_number: str,
        bin_info: Optional[dict] = None
    ) -> Address:
        """
        Generate address coherent with a BIN.
        
        Uses BIN info to determine country and generate
        an appropriate address.
        
        Args:
            bin_number: First 6-8 digits of card
            bin_info: Optional BIN lookup info
            
        Returns:
            Address matching the BIN's country
        """
        country = "US"  # Default
        
        if bin_info:
            country = bin_info.get("country", "US")
        else:
            # Basic BIN prefix to country mapping
            prefix = bin_number[:1] if bin_number else "4"
            
            # Very rough heuristics (real implementation would use BIN database)
            bin_countries = {
                "4": "US",   # Visa (mostly US)
                "5": "US",   # Mastercard (mostly US)
                "3": "US",   # Amex
                "6": "US",   # Discover
            }
            country = bin_countries.get(prefix, "US")
        
        return self.generate(
            country=country,
            include_name=True,
            include_phone=True,
            complete=True
        )
    
    def generate_billing(
        self,
        card: dict[str, Any],
        match_cardholder: bool = True
    ) -> Address:
        """
        Generate billing address for a card.
        
        Args:
            card: Card information dict
            match_cardholder: Use cardholder name if available
            
        Returns:
            Billing Address
        """
        country = card.get("country", "US")
        
        address = self.generate(
            country=country,
            include_name=True,
            include_phone=True,
            complete=True
        )
        
        address.is_billing = True
        
        # Use cardholder name if available
        if match_cardholder and "cardholder" in card:
            name_parts = card["cardholder"].split(" ", 1)
            address.first_name = name_parts[0]
            address.last_name = name_parts[1] if len(name_parts) > 1 else ""
        
        return address
    
    def generate_shipping(
        self,
        card: dict[str, Any],
        same_as_billing: Optional[Address] = None
    ) -> Address:
        """
        Generate shipping address for a card.
        
        Args:
            card: Card information dict
            same_as_billing: Optional billing address to copy
            
        Returns:
            Shipping Address
        """
        if same_as_billing:
            # Copy billing address
            address = Address(
                street=same_as_billing.street,
                street2=same_as_billing.street2,
                city=same_as_billing.city,
                state=same_as_billing.state,
                postal_code=same_as_billing.postal_code,
                country=same_as_billing.country,
                country_name=same_as_billing.country_name,
                first_name=same_as_billing.first_name,
                last_name=same_as_billing.last_name,
                phone=same_as_billing.phone,
                email=same_as_billing.email,
            )
        else:
            country = card.get("country", "US")
            address = self.generate(
                country=country,
                include_name=True,
                include_phone=True,
                complete=True
            )
        
        address.is_shipping = True
        address.is_billing = False
        
        return address
    
    def generate_batch(
        self,
        country: str = "US",
        count: int = 10,
        **kwargs
    ) -> list[Address]:
        """
        Generate multiple addresses.
        
        Args:
            country: Country code
            count: Number of addresses to generate
            **kwargs: Additional args for generate()
            
        Returns:
            List of Address objects
        """
        return [self.generate(country=country, **kwargs) for _ in range(count)]
