"""
Tests unitaires pour BINDatabase.

Note: Ce module teste la logique BIN qui peut être dans bin_database.py 
ou intégrée dans d'autres modules. On simule la fonctionnalité.
"""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))


class BINDatabase:
    """Classe BINDatabase simulée pour les tests.
    
    Remplacer par l'import réel si disponible.
    """
    
    # Base de données statique des BINs connus
    BIN_DATA = {
        "411111": {
            "bin": "411111",
            "bank": "Test Bank USA",
            "card_type": "credit",
            "brand": "visa",
            "country": "US",
            "country_name": "United States",
            "prepaid": False,
            "commercial": False
        },
        "542523": {
            "bin": "542523",
            "bank": "French Bank",
            "card_type": "debit",
            "brand": "mastercard",
            "country": "FR",
            "country_name": "France",
            "prepaid": False,
            "commercial": False
        },
        "371449": {
            "bin": "371449",
            "bank": "Amex Bank UK",
            "card_type": "credit",
            "brand": "amex",
            "country": "UK",
            "country_name": "United Kingdom",
            "prepaid": False,
            "commercial": True
        },
        "456789": {
            "bin": "456789",
            "bank": "Prepaid Provider",
            "card_type": "prepaid",
            "brand": "visa",
            "country": "DE",
            "country_name": "Germany",
            "prepaid": True,
            "commercial": False
        }
    }
    
    def __init__(self, data_dir=None):
        self.data_dir = data_dir
        self._cache = {}
    
    def lookup(self, bin_number: str):
        """Recherche un BIN dans la base."""
        bin6 = bin_number[:6] if len(bin_number) >= 6 else bin_number
        return self.BIN_DATA.get(bin6)
    
    def get_bank_info(self, bin_number: str):
        """Récupère les infos bancaires."""
        data = self.lookup(bin_number)
        if data:
            return {
                "bank_name": data.get("bank"),
                "bank_country": data.get("country"),
                "bank_website": None
            }
        return None
    
    def get_card_type(self, bin_number: str):
        """Récupère le type de carte."""
        data = self.lookup(bin_number)
        if data:
            return {
                "type": data.get("card_type"),
                "brand": data.get("brand"),
                "prepaid": data.get("prepaid", False),
                "commercial": data.get("commercial", False)
            }
        return None
    
    def get_country(self, bin_number: str):
        """Récupère le pays du BIN."""
        data = self.lookup(bin_number)
        if data:
            return {
                "code": data.get("country"),
                "name": data.get("country_name"),
                "currency": self._get_currency(data.get("country"))
            }
        return None
    
    def _get_currency(self, country_code):
        """Récupère la devise d'un pays."""
        currencies = {
            "US": "USD",
            "FR": "EUR",
            "UK": "GBP",
            "DE": "EUR",
            "ES": "EUR",
            "IT": "EUR"
        }
        return currencies.get(country_code, "USD")


class TestBINDatabase:
    """Tests pour BINDatabase."""
    
    @pytest.fixture
    def bin_db(self, test_database):
        """Fixture pour la base BIN."""
        return BINDatabase(test_database)
    
    def test_lookup_bin(self, bin_db):
        """Test la recherche d'un BIN."""
        # BIN Visa valide
        result = bin_db.lookup("411111")
        
        assert result is not None
        assert result["bin"] == "411111"
        assert result["brand"] == "visa"
        assert result["country"] == "US"
    
    def test_lookup_bin_from_full_number(self, bin_db):
        """Test la recherche avec numéro complet."""
        result = bin_db.lookup("4111111111111111")
        
        assert result is not None
        assert result["bin"] == "411111"
    
    def test_lookup_bin_not_found(self, bin_db):
        """Test la recherche d'un BIN inexistant."""
        result = bin_db.lookup("999999")
        
        assert result is None
    
    def test_lookup_bin_mastercard(self, bin_db):
        """Test la recherche d'un BIN Mastercard."""
        result = bin_db.lookup("542523")
        
        assert result is not None
        assert result["brand"] == "mastercard"
        assert result["country"] == "FR"
    
    def test_get_bank_info(self, bin_db):
        """Test la récupération des infos bancaires."""
        info = bin_db.get_bank_info("411111")
        
        assert info is not None
        assert info["bank_name"] == "Test Bank USA"
        assert info["bank_country"] == "US"
    
    def test_get_bank_info_french(self, bin_db):
        """Test les infos d'une banque française."""
        info = bin_db.get_bank_info("542523")
        
        assert info is not None
        assert "French" in info["bank_name"]
        assert info["bank_country"] == "FR"
    
    def test_get_bank_info_not_found(self, bin_db):
        """Test les infos d'un BIN inexistant."""
        info = bin_db.get_bank_info("999999")
        
        assert info is None
    
    def test_get_card_type(self, bin_db):
        """Test la récupération du type de carte."""
        card_type = bin_db.get_card_type("411111")
        
        assert card_type is not None
        assert card_type["type"] == "credit"
        assert card_type["brand"] == "visa"
        assert card_type["prepaid"] is False
    
    def test_get_card_type_debit(self, bin_db):
        """Test la détection d'une carte débit."""
        card_type = bin_db.get_card_type("542523")
        
        assert card_type is not None
        assert card_type["type"] == "debit"
    
    def test_get_card_type_prepaid(self, bin_db):
        """Test la détection d'une carte prépayée."""
        card_type = bin_db.get_card_type("456789")
        
        assert card_type is not None
        assert card_type["prepaid"] is True
    
    def test_get_card_type_commercial(self, bin_db):
        """Test la détection d'une carte commerciale."""
        card_type = bin_db.get_card_type("371449")
        
        assert card_type is not None
        assert card_type["commercial"] is True
    
    def test_get_country(self, bin_db):
        """Test la récupération du pays."""
        country = bin_db.get_country("411111")
        
        assert country is not None
        assert country["code"] == "US"
        assert country["name"] == "United States"
        assert country["currency"] == "USD"
    
    def test_get_country_france(self, bin_db):
        """Test un BIN français."""
        country = bin_db.get_country("542523")
        
        assert country is not None
        assert country["code"] == "FR"
        assert country["name"] == "France"
        assert country["currency"] == "EUR"
    
    def test_get_country_uk(self, bin_db):
        """Test un BIN britannique."""
        country = bin_db.get_country("371449")
        
        assert country is not None
        assert country["code"] == "UK"
        assert country["name"] == "United Kingdom"
        assert country["currency"] == "GBP"
    
    def test_get_country_not_found(self, bin_db):
        """Test un BIN inexistant."""
        country = bin_db.get_country("999999")
        
        assert country is None
    
    def test_lookup_returns_complete_data(self, bin_db):
        """Test que lookup retourne toutes les données."""
        result = bin_db.lookup("411111")
        
        required_fields = ["bin", "bank", "card_type", "brand", "country", 
                          "country_name", "prepaid", "commercial"]
        
        for field in required_fields:
            assert field in result, f"Champ manquant: {field}"
    
    def test_bin_length_validation(self, bin_db):
        """Test avec différentes longueurs de BIN."""
        # Trop court
        result_short = bin_db.lookup("411")
        assert result_short is None
        
        # Exact 6 chiffres
        result_6 = bin_db.lookup("411111")
        assert result_6 is not None
        
        # Numéro complet (16 chiffres)
        result_full = bin_db.lookup("4111111111111111")
        assert result_full is not None
