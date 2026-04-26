"""
Tests unitaires pour ProfileGenerator.
"""

import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from profile_generator import ProfileGenerator, CardProfile


class TestProfileGenerator:
    """Tests pour ProfileGenerator."""
    
    def test_generate_profile(self, test_database, sample_card):
        """Test la génération d'un profil."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card, strategy="realistic")
        
        assert profile is not None
        assert profile.card_id == sample_card["id"]
        assert profile.identity is not None
        assert profile.payment is not None
        
        # Vérifier les champs d'identité
        assert "first_name" in profile.identity
        assert "last_name" in profile.identity
        assert "email" in profile.identity
        assert "phone" in profile.identity
        assert "address" in profile.identity
        assert "city" in profile.identity
        assert "postal_code" in profile.identity
        assert "country" in profile.identity
        
        # Vérifier les infos de paiement
        assert profile.payment["card_number"] == sample_card["number"]
        assert profile.payment["cvv"] == sample_card["cvv"]
    
    def test_generate_profile_minimal(self, test_database, sample_card):
        """Test la génération minimale."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card, strategy="minimal")
        
        assert profile is not None
        assert profile.identity["first_name"].upper() == "JOHN"
        assert profile.identity["last_name"].upper() == "DOE"
        # Minimal: champs vides ou basiques
        assert profile.strategy == "minimal"
    
    def test_generate_profile_from_cardholder(self, test_database, sample_card):
        """Test la génération basée sur le nom du porteur."""
        generator = ProfileGenerator(test_database)
        
        sample_card["cardholder_name"] = "ALICE MARTIN"
        profile = generator.generate(sample_card, strategy="from_cardholder")
        
        assert profile is not None
        assert profile.identity["first_name"] == "Alice"
        assert profile.identity["last_name"] == "Martin"
        assert "alice" in profile.identity["email"].lower()
    
    def test_generate_address(self, test_database, sample_card):
        """Test la génération d'adresse."""
        generator = ProfileGenerator(test_database)
        
        # Tester différents pays
        for country in ["US", "FR", "UK", "DE"]:
            sample_card["country"] = country
            profile = generator.generate(sample_card, strategy="realistic")
            
            assert profile.identity["country"] == country
            assert len(profile.identity["address"]) > 0
            assert len(profile.identity["city"]) > 0
            assert len(profile.identity["postal_code"]) > 0
    
    def test_generate_identity(self, test_database, sample_card):
        """Test la génération d'identité complète."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card, strategy="realistic")
        identity = profile.identity
        
        # Email valide
        assert "@" in identity["email"]
        assert "." in identity["email"]
        
        # Téléphone non vide
        assert len(identity["phone"]) > 0
        
        # Noms non vides
        assert len(identity["first_name"]) > 0
        assert len(identity["last_name"]) > 0
    
    def test_profile_consistency(self, test_database, sample_card):
        """Test la cohérence du profil."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card, strategy="realistic")
        
        # Le cardholder dans payment doit correspondre à l'identité
        cardholder = profile.payment["cardholder"]
        first_name = profile.identity["first_name"].upper()
        last_name = profile.identity["last_name"].upper()
        
        # Le cardholder contient le nom
        assert first_name in cardholder or last_name in cardholder
        
        # L'email contient le prénom ou nom
        email = profile.identity["email"].lower()
        assert profile.identity["first_name"].lower() in email or \
               profile.identity["last_name"].lower() in email
    
    def test_generate_variants(self, test_database, sample_card):
        """Test la génération de variants."""
        generator = ProfileGenerator(test_database)
        
        variants = generator.generate_variants(sample_card, count=3)
        
        assert len(variants) == 3
        
        # Vérifier que les variants sont différents
        emails = [v.identity["email"] for v in variants]
        assert len(set(emails)) == 3  # Tous uniques
        
        addresses = [v.identity["address"] for v in variants]
        assert len(set(addresses)) >= 2  # Au moins quelques différents
    
    def test_profile_persistence(self, test_database, sample_card):
        """Test la persistance des profils."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card)
        profile_id = profile.id
        
        # Recharger le générateur
        generator2 = ProfileGenerator(test_database)
        
        # Le profil doit être retrouvé
        loaded = generator2.get(profile_id)
        
        assert loaded is not None
        assert loaded.id == profile_id
        assert loaded.identity == profile.identity
    
    def test_get_by_card(self, test_database, sample_card):
        """Test la récupération par ID de carte."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card)
        card_id = sample_card["id"]
        
        # Récupérer par card_id
        found = generator.get_by_card(card_id)
        
        assert found is not None
        assert found.card_id == card_id
    
    def test_delete_profile(self, test_database, sample_card):
        """Test la suppression d'un profil."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card)
        profile_id = profile.id
        
        # Supprimer
        deleted = generator.delete(profile_id)
        
        assert deleted is True
        assert generator.get(profile_id) is None
    
    def test_phone_format_by_country(self, test_database, sample_card):
        """Test le format de téléphone par pays."""
        generator = ProfileGenerator(test_database)
        
        # France
        sample_card["country"] = "FR"
        profile_fr = generator.generate(sample_card)
        assert "+33" in profile_fr.identity["phone"]
        
        # USA
        sample_card["country"] = "US"
        profile_us = generator.generate(sample_card)
        assert "+1" in profile_us.identity["phone"]
        
        # UK
        sample_card["country"] = "UK"
        profile_uk = generator.generate(sample_card)
        assert "+44" in profile_uk.identity["phone"]
    
    def test_to_camoufox_profile(self, test_database, sample_card):
        """Test la conversion au format Camoufox."""
        generator = ProfileGenerator(test_database)
        
        profile = generator.generate(sample_card)
        camoufox = generator.to_camoufox_profile(profile)
        
        # Vérifier la structure
        assert "profile_name" in camoufox
        assert "identity" in camoufox
        assert "address" in camoufox
        assert "payment" in camoufox
        assert "metadata" in camoufox
        
        # Vérifier les sous-champs
        assert "first_name" in camoufox["identity"]
        assert "street" in camoufox["address"]
        assert "card_number" in camoufox["payment"]
    
    def test_generate_for_cards_bulk(self, test_database, sample_card, sample_card_mastercard):
        """Test la génération en masse."""
        generator = ProfileGenerator(test_database)
        
        cards = [sample_card, sample_card_mastercard]
        profiles = generator.generate_for_cards(cards)
        
        assert len(profiles) == 2
        
        # Vérifier que chaque carte a son profil
        card_ids = [p.card_id for p in profiles]
        assert sample_card["id"] in card_ids
        assert sample_card_mastercard["id"] in card_ids
