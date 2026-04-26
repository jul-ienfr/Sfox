"""
Fixtures pytest pour les tests Card Checker.
"""

import sys
import pytest
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
import json

# Add addon directory to sys.path so modules can be imported
_addon_dir = Path(__file__).parent.parent
if str(_addon_dir) not in sys.path:
    sys.path.insert(0, str(_addon_dir))

# Prevent pytest from collecting the parent __init__.py (has relative imports)
collect_ignore = [str(_addon_dir / "__init__.py")]


@pytest.fixture
def sample_card():
    """Fixture pour une carte de test valide."""
    return {
        "id": "card_test123456",
        "number": "4111111111111111",  # Numéro Visa valide (Luhn OK)
        "expiry_month": "12",
        "expiry_year": "2028",
        "cvv": "123",
        "cardholder_name": "JOHN DOE",
        "type": "visa",
        "bin": "411111",
        "bank": "Test Bank",
        "country": "US",
        "status": "pending",
        "created_at": datetime.utcnow().isoformat() + "Z",
        "test_count": 0,
        "success_count": 0,
        "metadata": {}
    }


@pytest.fixture
def sample_card_mastercard():
    """Fixture pour une carte Mastercard de test."""
    return {
        "id": "card_mc123456",
        "number": "5425233430109903",  # Numéro Mastercard valide
        "expiry_month": "06",
        "expiry_year": "2027",
        "cvv": "456",
        "cardholder_name": "JANE SMITH",
        "type": "mastercard",
        "bin": "542523",
        "country": "FR",
        "status": "pending"
    }


@pytest.fixture
def sample_card_amex():
    """Fixture pour une carte American Express de test."""
    return {
        "id": "card_amex123456",
        "number": "371449635398431",  # Numéro Amex valide
        "expiry_month": "03",
        "expiry_year": "2029",
        "cvv": "1234",  # Amex utilise 4 chiffres
        "cardholder_name": "BOB WILSON",
        "type": "amex",
        "bin": "371449",
        "country": "UK"
    }


@pytest.fixture
def sample_card_invalid():
    """Fixture pour une carte invalide (échoue Luhn)."""
    return {
        "id": "card_invalid123",
        "number": "4111111111111112",  # Échoue le test Luhn
        "expiry_month": "12",
        "expiry_year": "2028",
        "cvv": "123",
        "cardholder_name": "INVALID USER"
    }


@pytest.fixture
def sample_card_expired():
    """Fixture pour une carte expirée."""
    return {
        "id": "card_expired123",
        "number": "4111111111111111",
        "expiry_month": "01",
        "expiry_year": "2020",  # Expiré
        "cvv": "123",
        "cardholder_name": "EXPIRED USER"
    }


@pytest.fixture
def sample_site():
    """Fixture pour un site de test."""
    return {
        "id": "site_test123",
        "name": "Test Store",
        "url": "https://teststore.example.com",
        "checkout_url": "https://teststore.example.com/checkout",
        "gateway": "stripe",
        "country": "US",
        "currency": "USD",
        "min_amount": 0.50,
        "max_amount": 100.00,
        "requires_3ds": False,
        "selectors": {
            "card_number": "#card-number",
            "expiry": "#expiry",
            "cvv": "#cvv",
            "submit": "#submit-button"
        },
        "enabled": True,
        "last_tested": None,
        "success_rate": 0.0
    }


@pytest.fixture
def sample_site_3ds():
    """Fixture pour un site avec 3DS obligatoire."""
    return {
        "id": "site_3ds123",
        "name": "Secure Store",
        "url": "https://securestore.example.com",
        "gateway": "adyen",
        "country": "FR",
        "currency": "EUR",
        "requires_3ds": True
    }


@pytest.fixture
def sample_result():
    """Fixture pour un résultat de test."""
    return {
        "id": "result_test123456",
        "card_id": "card_test123456",
        "site_config": "site_test123",
        "site_name": "Test Store",
        "status": "success",
        "error_code": None,
        "error_message": None,
        "error_category": None,
        "duration_ms": 2500,
        "tested_at": datetime.utcnow().isoformat() + "Z",
        "retry_count": 0,
        "metadata": {
            "browser": "camoufox",
            "proxy": "residential"
        }
    }


@pytest.fixture
def sample_result_failed():
    """Fixture pour un résultat d'échec."""
    return {
        "id": "result_failed123",
        "card_id": "card_test123456",
        "site_config": "site_test123",
        "site_name": "Test Store",
        "status": "failed",
        "error_code": "CARD_DECLINED",
        "error_message": "Your card was declined",
        "error_category": "payment_error",
        "duration_ms": 3200,
        "tested_at": datetime.utcnow().isoformat() + "Z",
        "retry_count": 1
    }


@pytest.fixture
def sample_profile():
    """Fixture pour un profil de test."""
    return {
        "id": "profile_test123",
        "card_id": "card_test123456",
        "profile_name": "CARD_1111_JOHN",
        "identity": {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe123@gmail.com",
            "phone": "+1 (555) 123-4567",
            "address": "123 Main Street",
            "city": "New York",
            "postal_code": "10001",
            "country": "US"
        },
        "payment": {
            "card_number": "4111111111111111",
            "expiry": "12/28",
            "cvv": "123",
            "cardholder": "JOHN DOE"
        },
        "strategy": "realistic",
        "auto_generated": True
    }


@pytest.fixture
def sample_bin_info():
    """Fixture pour des infos BIN."""
    return {
        "bin": "411111",
        "bank": "Test Bank USA",
        "card_type": "credit",
        "brand": "visa",
        "country": "US",
        "country_name": "United States",
        "prepaid": False,
        "commercial": False
    }


@pytest.fixture
def test_database(tmp_path):
    """Fixture pour une base de données temporaire."""
    data_dir = tmp_path / "card_checker_data"
    data_dir.mkdir(parents=True, exist_ok=True)
    
    # Créer quelques fichiers de données vides
    (data_dir / "cards.json").write_text("[]", encoding='utf-8')
    (data_dir / "card_profiles.json").write_text("[]", encoding='utf-8')
    (data_dir / "card_test_results.json").write_text("[]", encoding='utf-8')
    (data_dir / "cooldowns.json").write_text("{}", encoding='utf-8')
    (data_dir / "bin_database.json").write_text("{}", encoding='utf-8')
    
    yield data_dir
    
    # Cleanup
    if data_dir.exists():
        shutil.rmtree(data_dir)


@pytest.fixture
def test_database_with_data(test_database, sample_card, sample_result):
    """Fixture pour une base de données avec des données de test."""
    # Ajouter une carte
    cards_file = test_database / "cards.json"
    cards_file.write_text(json.dumps([sample_card]), encoding='utf-8')
    
    # Ajouter un résultat
    results_file = test_database / "card_test_results.json"
    results_file.write_text(json.dumps([sample_result]), encoding='utf-8')
    
    return test_database


@pytest.fixture
def mock_bin_database():
    """Fixture pour une base BIN simulée."""
    return {
        "411111": {
            "bin": "411111",
            "bank": "Test Bank",
            "brand": "visa",
            "type": "credit",
            "country": "US",
            "prepaid": False
        },
        "542523": {
            "bin": "542523",
            "bank": "French Bank",
            "brand": "mastercard",
            "type": "debit",
            "country": "FR",
            "prepaid": False
        },
        "371449": {
            "bin": "371449",
            "bank": "Amex Bank",
            "brand": "amex",
            "type": "credit",
            "country": "UK",
            "prepaid": False
        }
    }


@pytest.fixture
def sample_3ds_detection():
    """Fixture pour une détection 3DS."""
    return {
        "detected": True,
        "version": "2.1",
        "flow": "challenge",
        "provider": "verified_by_visa",
        "otp_type": "sms",
        "exemption_type": "",
        "confidence": 80.0,
        "raw_indicators": ["3ds_keywords_found", "version_2.1", "challenge_detected"],
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }
