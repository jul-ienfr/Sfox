"""
Tests unitaires pour CardManager.
"""

import pytest
import json
import tempfile
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from card_manager import CardManager, Card


class TestCardManager:
    """Tests pour CardManager."""
    
    def test_add_card(self, test_database, sample_card):
        """Test l'ajout d'une carte."""
        manager = CardManager(test_database)
        
        # Ajouter une carte
        card, errors = manager.create(sample_card)
        
        assert card is not None
        assert len(errors) == 0
        assert card.number == sample_card["number"]
        assert card.cardholder_name == sample_card["cardholder_name"]
        assert card.type == "visa"
        
        # Vérifier que la carte est persistée
        assert manager.get(card.id) is not None
        assert manager.count() == 1
    
    def test_add_card_duplicate(self, test_database, sample_card):
        """Test le rejet des doublons."""
        manager = CardManager(test_database)
        
        # Ajouter une carte
        card1, _ = manager.create(sample_card)
        assert card1 is not None
        
        # Essayer d'ajouter la même carte
        card2, errors = manager.create(sample_card)
        
        assert card2 is None
        assert len(errors) > 0
        assert "already exists" in errors[0].lower()
    
    def test_remove_card(self, test_database, sample_card):
        """Test la suppression d'une carte."""
        manager = CardManager(test_database)
        
        # Ajouter une carte
        card, _ = manager.create(sample_card)
        assert card is not None
        card_id = card.id
        
        # Supprimer la carte
        deleted = manager.delete(card_id)
        
        assert deleted is True
        assert manager.get(card_id) is None
        assert manager.count() == 0
    
    def test_remove_card_not_found(self, test_database):
        """Test la suppression d'une carte inexistante."""
        manager = CardManager(test_database)
        
        deleted = manager.delete("nonexistent_card_id")
        
        assert deleted is False
    
    def test_import_cards(self, test_database, tmp_path):
        """Test l'import de cartes depuis un fichier JSON."""
        manager = CardManager(test_database)
        
        # Créer un fichier JSON avec des cartes
        cards_data = [
            {
                "number": "4111111111111111",
                "expiry_month": "12",
                "expiry_year": "2028",
                "cvv": "123",
                "cardholder_name": "JOHN DOE"
            },
            {
                "number": "5425233430109903",
                "expiry_month": "06",
                "expiry_year": "2027",
                "cvv": "456",
                "cardholder_name": "JANE SMITH"
            }
        ]
        
        json_file = tmp_path / "cards_import.json"
        json_file.write_text(json.dumps(cards_data), encoding='utf-8')

        # Importer
        imported, skipped, errors = manager.import_json(str(json_file))

        assert imported == 2
        assert skipped == 0
        assert len(errors) == 0
        assert manager.count() == 2
    
    def test_import_cards_csv(self, test_database, tmp_path):
        """Test l'import de cartes depuis un fichier CSV."""
        manager = CardManager(test_database)
        
        # Créer un fichier CSV
        csv_content = """number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,2028,123,JOHN DOE
5425233430109903,06,2027,456,JANE SMITH"""
        
        csv_file = tmp_path / "cards_import.csv"
        csv_file.write_text(csv_content, encoding='utf-8')
        
        # Importer
        imported, skipped, errors = manager.import_csv(str(csv_file))
        
        assert imported == 2
        assert skipped == 0
        assert manager.count() == 2
    
    def test_import_cards_with_invalid(self, test_database, tmp_path):
        """Test l'import avec des cartes invalides."""
        manager = CardManager(test_database)
        
        cards_data = [
            {
                "number": "4111111111111111",  # Valide
                "expiry_month": "12",
                "expiry_year": "2028",
                "cvv": "123",
                "cardholder_name": "VALID USER"
            },
            {
                "number": "4111111111111112",  # Échoue Luhn
                "expiry_month": "12",
                "expiry_year": "2028",
                "cvv": "123",
                "cardholder_name": "INVALID USER"
            },
            {
                "number": "4111111111111111",  # Doublon
                "expiry_month": "12",
                "expiry_year": "2028",
                "cvv": "123",
                "cardholder_name": "DUPLICATE USER"
            }
        ]
        
        json_file = tmp_path / "cards_mixed.json"
        json_file.write_text(json.dumps(cards_data), encoding='utf-8')
        
        imported, skipped, errors = manager.import_json(str(json_file))
        
        assert imported == 1
        assert skipped == 2
        assert len(errors) == 2
        assert manager.count() == 1
    
    def test_export_cards(self, test_database, sample_card, sample_card_mastercard):
        """Test l'export des cartes."""
        manager = CardManager(test_database)
        
        # Ajouter des cartes
        manager.create(sample_card)
        manager.create(sample_card_mastercard)
        
        # Exporter
        cards = manager.get_all()
        
        assert len(cards) == 2
        assert all(isinstance(c, dict) for c in cards)
        
        # Vérifier les données (numbers may be masked for security)
        numbers = [c["number"] for c in cards]
        # Check either full number or masked version (first4****last4)
        assert any(sample_card["number"][:4] in n for n in numbers)
        assert any(sample_card_mastercard["number"][:4] in n for n in numbers)
    
    def test_export_cards_filtered(self, test_database, sample_card, sample_card_mastercard):
        """Test l'export avec filtres."""
        manager = CardManager(test_database)
        
        manager.create(sample_card)
        manager.create(sample_card_mastercard)
        
        # Filtrer par type
        visa_cards = manager.get_all(filters={"type": "visa"})
        mastercard_cards = manager.get_all(filters={"type": "mastercard"})
        
        assert len(visa_cards) == 1
        assert len(mastercard_cards) == 1
        assert visa_cards[0]["type"] == "visa"
        assert mastercard_cards[0]["type"] == "mastercard"
    
    def test_validate_card(self, test_database, sample_card):
        """Test la validation d'une carte valide."""
        manager = CardManager(test_database)
        
        card = Card.from_dict(sample_card)
        valid, errors = manager.validate_card(card)
        
        assert valid is True
        assert len(errors) == 0
    
    def test_validate_card_invalid_luhn(self, test_database, sample_card_invalid):
        """Test la validation avec échec Luhn."""
        manager = CardManager(test_database)
        
        card = Card.from_dict(sample_card_invalid)
        valid, errors = manager.validate_card(card)
        
        assert valid is False
        assert any("luhn" in e.lower() for e in errors)
    
    def test_validate_card_expired(self, test_database, sample_card_expired):
        """Test la validation d'une carte expirée."""
        manager = CardManager(test_database)
        
        card = Card.from_dict(sample_card_expired)
        valid, errors = manager.validate_card(card)
        
        assert valid is False
        assert any("expir" in e.lower() for e in errors)
    
    def test_validate_card_invalid_cvv(self, test_database, sample_card):
        """Test la validation avec CVV invalide."""
        manager = CardManager(test_database)
        
        sample_card["cvv"] = "AB"  # CVV invalide
        card = Card.from_dict(sample_card)
        valid, errors = manager.validate_card(card)
        
        assert valid is False
        assert any("cvv" in e.lower() for e in errors)
    
    def test_luhn_check_valid(self, test_database):
        """Test l'algorithme de Luhn avec numéros valides."""
        assert CardManager.luhn_check("4111111111111111") is True
        assert CardManager.luhn_check("5425233430109903") is True
        assert CardManager.luhn_check("371449635398431") is True
        assert CardManager.luhn_check("4111 1111 1111 1111") is True  # Avec espaces
    
    def test_luhn_check_invalid(self, test_database):
        """Test l'algorithme de Luhn avec numéros invalides."""
        assert CardManager.luhn_check("4111111111111112") is False
        assert CardManager.luhn_check("1234567890123456") is False
        assert CardManager.luhn_check("0000000000000000") is False
    
    def test_card_type_detection(self, test_database):
        """Test la détection automatique du type de carte."""
        manager = CardManager(test_database)
        
        visa_card = Card(id="", number="4111111111111111", expiry_month="12", 
                         expiry_year="2028", cvv="123", cardholder_name="TEST")
        assert visa_card.type == "visa"
        
        mc_card = Card(id="", number="5425233430109903", expiry_month="12",
                       expiry_year="2028", cvv="123", cardholder_name="TEST")
        assert mc_card.type == "mastercard"
        
        amex_card = Card(id="", number="371449635398431", expiry_month="12",
                         expiry_year="2028", cvv="1234", cardholder_name="TEST")
        assert amex_card.type == "amex"
    
    def test_update_card(self, test_database, sample_card):
        """Test la mise à jour d'une carte."""
        manager = CardManager(test_database)
        
        card, _ = manager.create(sample_card)
        card_id = card.id
        
        # Mettre à jour
        updated, errors = manager.update(card_id, {
            "status": "tested",
            "test_count": 5
        })
        
        assert updated is not None
        assert len(errors) == 0
        assert updated.status == "tested"
        assert updated.test_count == 5
    
    def test_get_statistics(self, test_database, sample_card, sample_card_mastercard):
        """Test les statistiques des cartes."""
        manager = CardManager(test_database)
        
        manager.create(sample_card)
        manager.create(sample_card_mastercard)
        
        stats = manager.get_statistics()
        
        assert stats["total"] == 2
        assert stats["by_type"]["visa"] == 1
        assert stats["by_type"]["mastercard"] == 1
        assert stats["by_status"]["pending"] == 2
    
    def test_card_bin_extraction(self, test_database, sample_card):
        """Test l'extraction automatique du BIN."""
        manager = CardManager(test_database)
        
        card, errors = manager.create(sample_card)
        
        assert card is not None
        assert len(errors) == 0
        assert card.bin == sample_card["number"][:6]
        assert len(card.bin) == 6
