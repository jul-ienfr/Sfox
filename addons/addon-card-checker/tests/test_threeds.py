"""
Tests unitaires pour ThreeDSAdvancedManager.
"""

import pytest
from pathlib import Path
from datetime import datetime

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from threeds_advanced import (
    ThreeDSDetector,
    ThreeDSAdvancedManager,
    BIN3DSDatabase,
    ThreeDSDetection,
    ThreeDSVersion,
    ThreeDSFlow
)


class TestThreeDSDetector:
    """Tests pour ThreeDSDetector."""
    
    @pytest.fixture
    def detector(self):
        """Fixture pour le détecteur."""
        return ThreeDSDetector()
    
    def test_detect_version_2_1(self, detector):
        """Test la détection de 3DS 2.1."""
        content = """
        <html>
            <head><title>3D Secure Authentication</title></head>
            <body>
                <div class="threeds-container">
                    3DS 2.1 authentication required
                    Please wait while we verify your card.
                </div>
            </body>
        </html>
        """
        
        result = detector.detect(content)
        
        assert result.detected is True
        assert result.version == "2.1"
    
    def test_detect_version_2_0(self, detector):
        """Test la détection de 3DS 2.0."""
        content = "3DS2 verification - EMVCo 2.0 protocol"
        
        result = detector.detect(content)
        
        assert result.detected is True
        assert result.version == "2.0"
    
    def test_detect_version_1(self, detector):
        """Test la détection de 3DS 1.0."""
        content = """
        <html>
            <body>
                Verified by Visa - Payer Authentication
                Please enter your password to continue.
            </body>
        </html>
        """
        
        result = detector.detect(content)
        
        assert result.detected is True
        assert result.version == "1.0"
    
    def test_detect_no_3ds(self, detector):
        """Test sans 3DS."""
        content = """
        <html>
            <body>
                Thank you for your purchase!
                Your order has been confirmed.
            </body>
        </html>
        """
        
        result = detector.detect(content)
        
        assert result.detected is False
    
    def test_detect_provider_visa(self, detector):
        """Test la détection du provider Visa."""
        content = "Verified by Visa authentication"
        
        result = detector.detect(content)
        
        assert result.detected is True
        assert result.provider == "verified_by_visa"
    
    def test_detect_provider_mastercard(self, detector):
        """Test la détection du provider Mastercard."""
        content = "Mastercard SecureCode verification"
        
        result = detector.detect(content)
        
        assert result.detected is True
        assert result.provider == "mastercard_securecode"
    
    def test_detect_frictionless(self, detector):
        """Test la détection du flow frictionless."""
        content = "Frictionless authentication - no challenge required"
        
        result = detector.detect(content)
        
        assert result.flow == "frictionless"
    
    def test_detect_challenge_otp(self, detector):
        """Test la détection d'un challenge OTP."""
        content = """
        <div class="otp-container">
            Enter the one-time password sent to your phone.
            SMS code: _ _ _ _ _ _
        </div>
        """
        
        result = detector.detect(content)
        
        assert result.flow == "challenge"
        assert result.otp_type == "sms"
    
    def test_detect_challenge_email(self, detector):
        """Test la détection d'un challenge email."""
        content = "Enter the code sent to your email address"
        
        result = detector.detect(content)
        
        assert result.otp_type == "email"
    
    def test_detect_biometric(self, detector):
        """Test la détection de l'authentification biométrique."""
        content = "Please use your fingerprint or Face ID to authenticate"
        
        result = detector.detect(content)
        
        assert result.otp_type == "biometric"
    
    def test_detect_with_url(self, detector):
        """Test la détection avec URL ACS."""
        content = "Processing payment..."
        url = "https://acs.example.com/3dsecure/challenge"
        
        result = detector.detect(content, url=url)
        
        assert result.detected is True
    
    def test_detect_confidence(self, detector):
        """Test le calcul de confiance."""
        # Plusieurs indicateurs = haute confiance
        content = """
        3DS 2.1 Verified by Visa
        Enter SMS OTP code
        Challenge required
        """
        
        result = detector.detect(content)
        
        assert result.confidence > 50
        assert len(result.raw_indicators) >= 3


class TestBIN3DSDatabase:
    """Tests pour BIN3DSDatabase."""
    
    @pytest.fixture
    def bin_db(self, test_database):
        """Fixture pour la base BIN 3DS."""
        return BIN3DSDatabase(test_database)
    
    def test_record_result(self, bin_db):
        """Test l'enregistrement d'un résultat."""
        bin_db.record_3ds_result("411111", had_3ds=True, success=True)
        
        profile = bin_db.get_profile("411111")
        
        assert profile is not None
        assert profile.test_count == 1
    
    def test_record_multiple_results(self, bin_db):
        """Test plusieurs enregistrements."""
        bin_db.record_3ds_result("411111", had_3ds=True, success=True)
        bin_db.record_3ds_result("411111", had_3ds=True, success=True)
        bin_db.record_3ds_result("411111", had_3ds=True, success=False)
        
        profile = bin_db.get_profile("411111")
        
        assert profile.test_count == 3
    
    def test_get_3ds_score(self, bin_db):
        """Test le score 3DS."""
        # BIN inconnu = 50
        score = bin_db.get_3ds_score("999999")
        assert score == 50.0
        
        # BIN avec historique
        for _ in range(10):
            bin_db.record_3ds_result("411111", had_3ds=True, success=True)
        
        score = bin_db.get_3ds_score("411111")
        assert score > 50  # Devrait augmenter
    
    def test_is_always_3ds(self, bin_db):
        """Test les BINs toujours 3DS."""
        # Modifier un profil
        from threeds_advanced import BIN3DSProfile
        
        profile = BIN3DSProfile(
            bin="400000",
            always_3ds=True,
            bank_name="Test Bank"
        )
        bin_db.update_profile("400000", profile)
        
        assert bin_db.is_always_3ds("400000") is True
        assert bin_db.is_always_3ds("999999") is False
    
    def test_get_stats(self, bin_db):
        """Test les statistiques 3DS."""
        bin_db.record_3ds_result("411111", had_3ds=True, success=True)
        bin_db.record_3ds_result("542523", had_3ds=False, success=True)
        
        stats = bin_db.get_statistics()
        
        assert "total_bins" in stats
        assert "tested_bins" in stats
        assert stats["tested_bins"] >= 2


class TestThreeDSAdvancedManager:
    """Tests pour ThreeDSAdvancedManager."""
    
    @pytest.fixture
    def manager(self, test_database):
        """Fixture pour le manager."""
        return ThreeDSAdvancedManager(test_database)
    
    def test_detect_3ds(self, manager):
        """Test la détection via le manager."""
        content = "3DS 2.1 authentication required"
        
        detection = manager.detect_3ds(content)
        
        assert detection.detected is True
    
    def test_predict_3ds(self, manager):
        """Test la prédiction 3DS."""
        prediction = manager.predict_3ds("4111111111111111")
        
        assert "likelihood_score" in prediction
        assert "likelihood" in prediction
        assert "recommendation" in prediction
        assert prediction["bin"] == "411111"
    
    def test_record_3ds_event(self, manager):
        """Test l'enregistrement d'événement."""
        detection = ThreeDSDetection(
            detected=True,
            version="2.1",
            flow="challenge",
            otp_type="sms"
        )
        
        manager.record_3ds_event(
            card_number="4111111111111111",
            site_name="Test Store",
            detection=detection,
            success=True
        )
        
        stats = manager.get_statistics()
        
        assert stats["total_events"] >= 1
        assert stats["with_3ds"] >= 1
    
    def test_get_stats(self, manager):
        """Test les statistiques globales."""
        # Enregistrer quelques événements
        for i in range(5):
            detection = ThreeDSDetection(
                detected=i % 2 == 0,
                version="2.1",
                flow="challenge" if i % 2 == 0 else "frictionless"
            )
            manager.record_3ds_event(
                card_number=f"411111000000000{i}",
                site_name="Test Store",
                detection=detection,
                success=i < 3
            )
        
        stats = manager.get_statistics()
        
        assert stats["total_events"] == 5
        assert "with_3ds" in stats
        assert "without_3ds" in stats
        assert "success_rate_with_3ds" in stats
        assert "by_version" in stats
    
    def test_get_3ds_free_cards(self, manager, sample_card, sample_card_mastercard):
        """Test le filtrage des cartes sans 3DS."""
        cards = [sample_card, sample_card_mastercard]
        
        free_cards = manager.get_3ds_free_cards(cards)
        
        # Vérifie que la méthode retourne une liste
        assert isinstance(free_cards, list)
        
        # Chaque carte a une prédiction
        for card in free_cards:
            assert "_3ds_prediction" in card
    
    def test_should_skip_3ds_card(self, manager):
        """Test la décision de skip."""
        # Sans config, ne skip pas
        should_skip, reason = manager.should_skip_3ds_card("4111111111111111")
        assert should_skip is False
        
        # Avec config stricte
        manager.config["skip_3ds_cards"] = True
        manager.config["3ds_skip_threshold"] = 30
        
        should_skip, reason = manager.should_skip_3ds_card("4111111111111111")
        # Dépend du score du BIN
        assert isinstance(should_skip, bool)
    
    def test_predict_with_site_history(self, manager):
        """Test la prédiction avec historique de site."""
        # Enregistrer plusieurs événements 3DS pour un site
        for _ in range(5):
            detection = ThreeDSDetection(detected=True, version="2.1", flow="challenge")
            manager.record_3ds_event(
                card_number="4111111111111111",
                site_name="High 3DS Store",
                detection=detection,
                success=True
            )
        
        prediction = manager.predict_3ds("4111111111111111", site_name="High 3DS Store")
        
        # Le score devrait être ajusté
        assert prediction["likelihood_score"] > 50
    
    def test_history_persistence(self, test_database):
        """Test la persistance de l'historique."""
        mgr1 = ThreeDSAdvancedManager(test_database)
        
        detection = ThreeDSDetection(detected=True, version="2.1")
        mgr1.record_3ds_event(
            card_number="4111111111111111",
            site_name="Test Store",
            detection=detection,
            success=True
        )
        
        # Nouveau manager
        mgr2 = ThreeDSAdvancedManager(test_database)
        
        stats = mgr2.get_statistics()
        assert stats["total_events"] >= 1
