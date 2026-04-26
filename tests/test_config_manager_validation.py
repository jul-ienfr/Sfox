"""
Tests pour ConfigManager._validate_site_config() et get_site_config() (task 4.12).

Couvre :
- _validate_site_config : champs requis manquants
- _validate_site_config : cohérence phases_order ↔ injection_phases
- _validate_site_config : steps référencés dans injection_phases vs selectors
- _validate_site_config : config valide → aucun avertissement
- _validate_site_config : config vide → aucun avertissement (pas de crash)
- get_site_config : validation loguée au premier chargement uniquement
"""

import importlib
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict
from unittest.mock import patch
import pytest

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from src.config.manager import ConfigManager
except ImportError:
    pytest.skip("src.config.manager not importable", allow_module_level=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _fresh_manager() -> ConfigManager:
    """Contourne le singleton pour obtenir une instance testable."""
    # Réinitialiser le singleton entre les tests
    ConfigManager._instance = None
    ConfigManager._initialized = False
    return ConfigManager()


def _minimal_valid_config() -> Dict[str, Any]:
    return {
        "domains": ["example.com"],
        "phases_order": ["login", "cart"],
        "injection_phases": {
            "login": ["email", "password"],
            "cart": ["quantity"],
        },
        "selectors": {
            "email": {"selector": "#email"},
            "password": {"selector": "#password"},
            "quantity": {"selector": ".qty"},
        },
    }


# ---------------------------------------------------------------------------
# Tests _validate_site_config (unitaire)
# ---------------------------------------------------------------------------

class TestValidateSiteConfig:
    """Tests unitaires de _validate_site_config — méthode pure."""

    def setup_method(self):
        self.mgr = _fresh_manager()

    def test_valid_config_returns_no_warnings(self):
        """Une config valide ne doit générer aucun avertissement."""
        warnings = self.mgr._validate_site_config(_minimal_valid_config(), "example.com")
        assert warnings == []

    def test_empty_config_returns_no_warnings(self):
        """Une config vide (fichier absent/vide) ne doit pas planter."""
        warnings = self.mgr._validate_site_config({}, "example.com")
        assert warnings == []

    @pytest.mark.parametrize("missing_field", [
        "domains",
        "phases_order",
        "injection_phases",
        "selectors",
    ])
    def test_missing_required_field(self, missing_field):
        """Chaque champ requis manquant doit produire un avertissement."""
        config = _minimal_valid_config()
        del config[missing_field]
        warnings = self.mgr._validate_site_config(config, "example.com")
        assert any(missing_field in w for w in warnings), (
            f"Avertissement attendu pour '{missing_field}' manquant, got: {warnings}"
        )

    def test_phase_in_order_but_missing_from_injection_phases(self):
        """Phase présente dans phases_order mais absente de injection_phases."""
        config = _minimal_valid_config()
        config["phases_order"].append("payment")  # pas dans injection_phases
        warnings = self.mgr._validate_site_config(config, "shop.fr")
        assert any("payment" in w for w in warnings)

    def test_step_missing_from_selectors_and_checkboxes(self):
        """Step dans injection_phases mais absent de selectors ET checkboxes."""
        config = _minimal_valid_config()
        # Ajouter un step "newsletter" dans injection_phases sans le mettre dans selectors
        config["injection_phases"]["login"].append("newsletter")
        warnings = self.mgr._validate_site_config(config, "shop.fr")
        assert any("newsletter" in w for w in warnings)

    def test_step_present_in_checkboxes_is_valid(self):
        """Step dans checkboxes (pas selectors) ne doit pas générer d'avertissement."""
        config = _minimal_valid_config()
        config["injection_phases"]["login"].append("gdpr")
        config["checkboxes"] = {"gdpr": {"selector": "#gdpr"}}
        warnings = self.mgr._validate_site_config(config, "shop.fr")
        # gdpr est dans checkboxes → aucun avertissement pour ce step
        assert not any("gdpr" in w for w in warnings)

    def test_injection_phases_not_a_list_warns(self):
        """injection_phases[phase] qui n'est pas une liste doit générer un avertissement."""
        config = _minimal_valid_config()
        config["injection_phases"]["login"] = "should_be_list"  # str, not list
        warnings = self.mgr._validate_site_config(config, "example.com")
        assert any("login" in w and "liste" in w for w in warnings)

    def test_domain_included_in_warnings(self):
        """Le domaine doit apparaître dans le message d'avertissement."""
        config = _minimal_valid_config()
        del config["domains"]
        warnings = self.mgr._validate_site_config(config, "myshop.net")
        assert all("myshop.net" in w for w in warnings)

    def test_multiple_missing_fields_all_reported(self):
        """Tous les champs manquants doivent être signalés indépendamment."""
        config = {}  # Tout manquant — mais config vide → skip (design: {} = no-op)
        # Tester avec une config partielle qui a des champs mais en manque d'autres
        config = {"domains": ["x.com"]}  # manque phases_order, injection_phases, selectors
        warnings = self.mgr._validate_site_config(config, "x.com")
        assert len(warnings) >= 3  # au moins 3 champs manquants


# ---------------------------------------------------------------------------
# Tests get_site_config avec validation (intégration légère)
# ---------------------------------------------------------------------------

class TestGetSiteConfigValidation:
    """Tests d'intégration : get_site_config() logue les avertissements."""

    def setup_method(self):
        # Reset singleton complet pour chaque test
        ConfigManager._instance = None
        ConfigManager._initialized = False

    def test_valid_site_config_no_warning_logged(self, tmp_path, caplog):
        """Une config valide ne doit pas logger de WARNING."""
        # Setup : pointer ConfigManager vers un répertoire temporaire
        mgr = ConfigManager()
        site_dir = tmp_path / "sites"
        site_dir.mkdir()
        mgr.SITES_DIR = site_dir

        site_file = site_dir / "example.com.json"
        site_file.write_text(json.dumps(_minimal_valid_config()), encoding="utf-8")

        with caplog.at_level(logging.WARNING, logger="src.config.manager"):
            config = mgr.get_site_config("example.com")

        # Config doit être retournée correctement
        assert config.get("domains") == ["example.com"]
        # Aucun WARNING de validation
        site_warnings = [r for r in caplog.records
                         if r.levelno >= logging.WARNING and "[SiteConfig]" in r.message]
        assert site_warnings == []

    def test_invalid_site_config_logs_warning(self, tmp_path, caplog):
        """Une config invalide doit logger au moins un WARNING."""
        mgr = ConfigManager()
        site_dir = tmp_path / "sites"
        site_dir.mkdir()
        mgr.SITES_DIR = site_dir

        # Config sans selectors
        bad_config = {
            "domains": ["bad.com"],
            "phases_order": ["cart"],
            "injection_phases": {"cart": ["qty"]},
            # "selectors" manquant
        }
        site_file = site_dir / "bad.com.json"
        site_file.write_text(json.dumps(bad_config), encoding="utf-8")

        with caplog.at_level(logging.WARNING, logger="src.config.manager"):
            config = mgr.get_site_config("bad.com")

        # La config brute est quand même retournée
        assert config.get("domains") == ["bad.com"]
        # Le WARNING doit avoir été loggé
        site_warnings = [r for r in caplog.records
                         if r.levelno >= logging.WARNING and "[SiteConfig]" in r.message]
        assert len(site_warnings) >= 1

    def test_absent_site_config_no_crash(self, tmp_path):
        """Un fichier site config absent ne doit pas planter."""
        mgr = ConfigManager()
        mgr.SITES_DIR = tmp_path / "sites_empty"
        mgr.SITES_DIR.mkdir()

        config = mgr.get_site_config("nonexistent.com")
        assert config == {}

    def test_validation_runs_only_once(self, tmp_path, caplog):
        """La validation ne doit s'exécuter qu'au premier chargement (pas en cache)."""
        mgr = ConfigManager()
        site_dir = tmp_path / "sites"
        site_dir.mkdir()
        mgr.SITES_DIR = site_dir

        bad_config = {
            "domains": ["cached.com"],
            "phases_order": ["missing_phase"],
            "injection_phases": {},  # missing_phase absent
            "selectors": {},
        }
        (site_dir / "cached.com.json").write_text(json.dumps(bad_config), encoding="utf-8")

        with caplog.at_level(logging.WARNING, logger="src.config.manager"):
            mgr.get_site_config("cached.com")
            mgr.get_site_config("cached.com")  # 2e appel = depuis cache

        # Seul le premier appel doit valider
        validation_logs = [r for r in caplog.records
                           if "[SiteConfig]" in r.message and "missing_phase" in r.message]
        assert len(validation_logs) == 1  # exactement 1, pas 2

    def test_site_validated_domains_bounded(self, tmp_path):
        """_site_validated_domains ne doit pas dépasser 100 entrées (clear si plein)."""
        mgr = ConfigManager()
        site_dir = tmp_path / "sites"
        site_dir.mkdir()
        mgr.SITES_DIR = site_dir

        # Pré-remplir à 100 domaines
        mgr._site_validated_domains = set(f"domain{i}.com" for i in range(100))
        assert len(mgr._site_validated_domains) == 100

        # Charger un nouveau domaine → doit déclencher le clear + add
        config = _minimal_valid_config()
        (site_dir / "new.com.json").write_text(json.dumps(config), encoding="utf-8")
        mgr.get_site_config("new.com")

        # Après clear + add, exactement 1 domaine
        assert "new.com" in mgr._site_validated_domains
        assert len(mgr._site_validated_domains) == 1
