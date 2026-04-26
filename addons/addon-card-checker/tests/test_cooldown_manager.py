"""
Tests unitaires pour CooldownManager.

Note: Ce module teste la gestion des cooldowns entre tests.
"""

import logging
import pytest
import time

logger = logging.getLogger("addon-card-checker.test_cooldown_manager")
import json
from pathlib import Path
from datetime import datetime, timedelta

import sys
import logging
sys.path.insert(0, str(Path(__file__).parent.parent))


class CooldownManager:
    """Classe CooldownManager simulée pour les tests.
    
    Gère les délais entre tests pour éviter les blocages.
    """
    
    COOLDOWNS_FILE = "cooldowns.json"
    
    def __init__(self, data_dir):
        self.data_dir = Path(data_dir)
        self.cooldowns_file = self.data_dir / self.COOLDOWNS_FILE
        self._cooldowns = {}  # key -> expiry timestamp
        self._load()
    
    def _load(self):
        """Charge les cooldowns depuis le fichier."""
        if self.cooldowns_file.exists():
            try:
                with open(self.cooldowns_file, 'r', encoding='utf-8') as f:
                    self._cooldowns = json.load(f)
            except Exception:
                self._cooldowns = {}
    
    def _save(self):
        """Sauvegarde les cooldowns."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.cooldowns_file, 'w', encoding='utf-8') as f:
                json.dump(self._cooldowns, f)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def set_cooldown(self, key: str, duration_seconds: int):
        """Définit un cooldown pour une clé."""
        expiry = time.time() + duration_seconds
        self._cooldowns[key] = expiry
        self._save()
    
    def check_cooldown(self, key: str) -> tuple:
        """
        Vérifie si un cooldown est actif.
        
        Returns:
            (is_active: bool, remaining_seconds: float)
        """
        if key not in self._cooldowns:
            return False, 0
        
        expiry = self._cooldowns[key]
        now = time.time()
        
        if now >= expiry:
            # Cooldown expiré
            del self._cooldowns[key]
            self._save()
            return False, 0
        
        remaining = expiry - now
        return True, remaining
    
    def clear_cooldown(self, key: str) -> bool:
        """Supprime un cooldown."""
        if key in self._cooldowns:
            del self._cooldowns[key]
            self._save()
            return True
        return False
    
    def clear_all(self) -> int:
        """Supprime tous les cooldowns."""
        count = len(self._cooldowns)
        self._cooldowns.clear()
        self._save()
        return count
    
    def get_all_active(self) -> dict:
        """Récupère tous les cooldowns actifs."""
        now = time.time()
        active = {}
        
        for key, expiry in list(self._cooldowns.items()):
            if expiry > now:
                active[key] = {
                    "expiry": expiry,
                    "remaining": expiry - now
                }
            else:
                # Nettoyer les expirés
                del self._cooldowns[key]
        
        self._save()
        return active
    
    def set_card_cooldown(self, card_id: str, duration_seconds: int = 60):
        """Cooldown spécifique pour une carte."""
        self.set_cooldown(f"card:{card_id}", duration_seconds)
    
    def set_site_cooldown(self, site_id: str, duration_seconds: int = 30):
        """Cooldown spécifique pour un site."""
        self.set_cooldown(f"site:{site_id}", duration_seconds)
    
    def set_card_site_cooldown(self, card_id: str, site_id: str, duration_seconds: int = 120):
        """Cooldown pour une combinaison carte/site."""
        self.set_cooldown(f"card:{card_id}:site:{site_id}", duration_seconds)
    
    def can_test_card(self, card_id: str) -> tuple:
        """Vérifie si une carte peut être testée."""
        return not self.check_cooldown(f"card:{card_id}")[0], self.check_cooldown(f"card:{card_id}")[1]
    
    def can_test_site(self, site_id: str) -> tuple:
        """Vérifie si un site peut être testé."""
        return not self.check_cooldown(f"site:{site_id}")[0], self.check_cooldown(f"site:{site_id}")[1]


class TestCooldownManager:
    """Tests pour CooldownManager."""
    
    @pytest.fixture
    def cooldown_mgr(self, test_database):
        """Fixture pour le CooldownManager."""
        return CooldownManager(test_database)
    
    def test_set_cooldown(self, cooldown_mgr):
        """Test la définition d'un cooldown."""
        cooldown_mgr.set_cooldown("test_key", 60)
        
        is_active, remaining = cooldown_mgr.check_cooldown("test_key")
        
        assert is_active is True
        assert remaining > 55  # Environ 60 secondes
        assert remaining <= 60
    
    def test_set_cooldown_short(self, cooldown_mgr):
        """Test un cooldown court."""
        cooldown_mgr.set_cooldown("short_key", 2)
        
        is_active, remaining = cooldown_mgr.check_cooldown("short_key")
        assert is_active is True
        
        # Attendre un peu
        time.sleep(0.5)
        
        is_active, remaining = cooldown_mgr.check_cooldown("short_key")
        assert is_active is True
        assert remaining < 2
    
    def test_check_cooldown_inactive(self, cooldown_mgr):
        """Test un cooldown inexistant."""
        is_active, remaining = cooldown_mgr.check_cooldown("nonexistent_key")
        
        assert is_active is False
        assert remaining == 0
    
    def test_check_cooldown_multiple(self, cooldown_mgr):
        """Test plusieurs cooldowns."""
        cooldown_mgr.set_cooldown("key1", 60)
        cooldown_mgr.set_cooldown("key2", 120)
        cooldown_mgr.set_cooldown("key3", 30)
        
        active1, rem1 = cooldown_mgr.check_cooldown("key1")
        active2, rem2 = cooldown_mgr.check_cooldown("key2")
        active3, rem3 = cooldown_mgr.check_cooldown("key3")
        
        assert active1 is True
        assert active2 is True
        assert active3 is True
        assert rem1 < rem2
        assert rem3 < rem1
    
    def test_clear_cooldown(self, cooldown_mgr):
        """Test la suppression d'un cooldown."""
        cooldown_mgr.set_cooldown("to_clear", 60)
        
        # Vérifier qu'il est actif
        is_active, _ = cooldown_mgr.check_cooldown("to_clear")
        assert is_active is True
        
        # Supprimer
        cleared = cooldown_mgr.clear_cooldown("to_clear")
        
        assert cleared is True
        
        # Vérifier qu'il n'est plus actif
        is_active, _ = cooldown_mgr.check_cooldown("to_clear")
        assert is_active is False
    
    def test_clear_cooldown_not_found(self, cooldown_mgr):
        """Test la suppression d'un cooldown inexistant."""
        cleared = cooldown_mgr.clear_cooldown("nonexistent")
        
        assert cleared is False
    
    def test_clear_all(self, cooldown_mgr):
        """Test la suppression de tous les cooldowns."""
        cooldown_mgr.set_cooldown("key1", 60)
        cooldown_mgr.set_cooldown("key2", 60)
        cooldown_mgr.set_cooldown("key3", 60)
        
        count = cooldown_mgr.clear_all()
        
        assert count == 3
        
        # Vérifier qu'ils sont tous supprimés
        active1, _ = cooldown_mgr.check_cooldown("key1")
        active2, _ = cooldown_mgr.check_cooldown("key2")
        active3, _ = cooldown_mgr.check_cooldown("key3")
        
        assert active1 is False
        assert active2 is False
        assert active3 is False
    
    def test_cooldown_expiry(self, cooldown_mgr):
        """Test l'expiration d'un cooldown."""
        # Définir un cooldown très court
        cooldown_mgr.set_cooldown("expiring_key", 1)
        
        # Vérifier qu'il est actif
        is_active, _ = cooldown_mgr.check_cooldown("expiring_key")
        assert is_active is True
        
        # Attendre l'expiration
        time.sleep(1.2)
        
        # Vérifier qu'il a expiré
        is_active, remaining = cooldown_mgr.check_cooldown("expiring_key")
        
        assert is_active is False
        assert remaining == 0
    
    def test_cooldown_persistence(self, test_database):
        """Test la persistance des cooldowns."""
        mgr1 = CooldownManager(test_database)
        mgr1.set_cooldown("persistent_key", 300)
        
        # Créer une nouvelle instance
        mgr2 = CooldownManager(test_database)
        
        is_active, remaining = mgr2.check_cooldown("persistent_key")
        
        assert is_active is True
        assert remaining > 290
    
    def test_card_cooldown(self, cooldown_mgr):
        """Test le cooldown spécifique aux cartes."""
        card_id = "card_123"
        
        cooldown_mgr.set_card_cooldown(card_id, 60)
        
        can_test, wait = cooldown_mgr.can_test_card(card_id)
        
        assert can_test is False  # Ne peut pas tester pendant le cooldown
        assert wait > 0
    
    def test_site_cooldown(self, cooldown_mgr):
        """Test le cooldown spécifique aux sites."""
        site_id = "site_456"
        
        cooldown_mgr.set_site_cooldown(site_id, 30)
        
        can_test, wait = cooldown_mgr.can_test_site(site_id)
        
        assert can_test is False
        assert wait > 0
    
    def test_card_site_cooldown(self, cooldown_mgr):
        """Test le cooldown combiné carte/site."""
        card_id = "card_123"
        site_id = "site_456"
        
        cooldown_mgr.set_card_site_cooldown(card_id, site_id, 120)
        
        is_active, remaining = cooldown_mgr.check_cooldown(
            f"card:{card_id}:site:{site_id}"
        )
        
        assert is_active is True
        assert remaining > 110
    
    def test_get_all_active(self, cooldown_mgr):
        """Test la récupération de tous les cooldowns actifs."""
        cooldown_mgr.set_cooldown("active1", 60)
        cooldown_mgr.set_cooldown("active2", 120)
        
        active = cooldown_mgr.get_all_active()
        
        assert len(active) == 2
        assert "active1" in active
        assert "active2" in active
        assert "expiry" in active["active1"]
        assert "remaining" in active["active1"]
    
    def test_concurrent_cooldowns(self, cooldown_mgr):
        """Test plusieurs cooldowns simultanés."""
        # Définir des cooldowns pour différentes ressources
        cooldown_mgr.set_card_cooldown("card_1", 60)
        cooldown_mgr.set_card_cooldown("card_2", 30)
        cooldown_mgr.set_site_cooldown("site_1", 45)
        cooldown_mgr.set_card_site_cooldown("card_1", "site_1", 120)
        
        # Vérifier chaque cooldown
        can1, _ = cooldown_mgr.can_test_card("card_1")
        can2, _ = cooldown_mgr.can_test_card("card_2")
        can3, _ = cooldown_mgr.can_test_site("site_1")
        
        assert can1 is False
        assert can2 is False
        assert can3 is False
        
        # card_3 n'a pas de cooldown
        can4, wait = cooldown_mgr.can_test_card("card_3")
        assert can4 is True
        assert wait == 0
