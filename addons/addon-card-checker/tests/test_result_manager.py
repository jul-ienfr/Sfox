"""
Tests unitaires pour ResultTracker (ResultManager).
"""

import pytest
import json
from pathlib import Path
from datetime import datetime, timedelta

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from result_tracker import ResultTracker


class TestResultManager:
    """Tests pour ResultTracker."""
    
    @pytest.fixture
    def result_mgr(self, test_database):
        """Fixture pour le ResultTracker."""
        return ResultTracker(test_database)
    
    def test_add_result(self, result_mgr, sample_result):
        """Test l'ajout d'un résultat."""
        success = result_mgr.add_result(sample_result)
        
        assert success is True
        
        # Vérifier que le résultat est stocké
        stored = result_mgr.get_result(sample_result["id"])
        
        assert stored is not None
        assert stored["id"] == sample_result["id"]
        assert stored["status"] == sample_result["status"]
        assert stored["card_id"] == sample_result["card_id"]
    
    def test_add_result_without_id(self, result_mgr):
        """Test l'ajout sans ID (doit échouer)."""
        result_without_id = {
            "card_id": "card_123",
            "status": "success"
        }
        
        success = result_mgr.add_result(result_without_id)
        
        assert success is False
    
    def test_add_multiple_results(self, result_mgr, sample_result, sample_result_failed):
        """Test l'ajout de plusieurs résultats."""
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        results = result_mgr.get_results()
        
        assert len(results) == 2
    
    def test_get_results(self, result_mgr, sample_result):
        """Test la récupération des résultats."""
        result_mgr.add_result(sample_result)
        
        results = result_mgr.get_results()
        
        assert len(results) == 1
        assert results[0]["id"] == sample_result["id"]
    
    def test_get_results_filtered_by_card(self, result_mgr, sample_result, sample_result_failed):
        """Test le filtrage par carte."""
        # Ajouter des résultats pour différentes cartes
        result_mgr.add_result(sample_result)
        
        other_result = sample_result_failed.copy()
        other_result["id"] = "result_other123"
        other_result["card_id"] = "card_other"
        result_mgr.add_result(other_result)
        
        # Filtrer par card_id
        results = result_mgr.get_results(card_id=sample_result["card_id"])
        
        assert len(results) == 1
        assert results[0]["card_id"] == sample_result["card_id"]
    
    def test_get_results_filtered_by_status(self, result_mgr, sample_result, sample_result_failed):
        """Test le filtrage par statut."""
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        # Filtrer les succès
        success_results = result_mgr.get_results(status="success")
        failed_results = result_mgr.get_results(status="failed")
        
        assert len(success_results) == 1
        assert len(failed_results) == 1
        assert success_results[0]["status"] == "success"
        assert failed_results[0]["status"] == "failed"
    
    def test_get_results_pagination(self, result_mgr, sample_result):
        """Test la pagination."""
        # Ajouter plusieurs résultats
        for i in range(10):
            result = sample_result.copy()
            result["id"] = f"result_{i}"
            result_mgr.add_result(result)
        
        # Récupérer avec limite
        page1 = result_mgr.get_results(limit=5, offset=0)
        page2 = result_mgr.get_results(limit=5, offset=5)
        
        assert len(page1) == 5
        assert len(page2) == 5
        
        # Vérifier qu'ils sont différents
        ids1 = [r["id"] for r in page1]
        ids2 = [r["id"] for r in page2]
        assert set(ids1).isdisjoint(set(ids2))
    
    def test_get_stats(self, result_mgr, sample_result, sample_result_failed):
        """Test les statistiques."""
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        stats = result_mgr.get_statistics()
        
        assert stats["total_tests"] == 2
        assert stats["success_count"] == 1
        assert stats["failed_count"] == 1
        assert stats["success_rate"] == 50.0
        assert "by_status" in stats
        assert stats["by_status"]["success"] == 1
        assert stats["by_status"]["failed"] == 1
    
    def test_get_stats_empty(self, result_mgr):
        """Test les statistiques sans données."""
        stats = result_mgr.get_statistics()
        
        assert stats["total_tests"] == 0
        assert stats["success_rate"] == 0
    
    def test_get_stats_by_site(self, result_mgr, sample_result):
        """Test les statistiques par site."""
        # Ajouter des résultats pour différents sites
        result_mgr.add_result(sample_result)
        
        result2 = sample_result.copy()
        result2["id"] = "result_2"
        result2["site_name"] = "Other Store"
        result2["status"] = "failed"
        result_mgr.add_result(result2)
        
        stats = result_mgr.get_statistics()
        
        assert "by_site" in stats
        assert sample_result["site_name"] in stats["by_site"]
        assert "Other Store" in stats["by_site"]
    
    def test_export_results(self, result_mgr, sample_result, sample_result_failed):
        """Test l'export des résultats."""
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        # Export JSON
        export = result_mgr.export_json()
        
        assert "exported_at" in export
        assert "statistics" in export
        assert "results" in export
        assert len(export["results"]) == 2
    
    def test_export_csv(self, result_mgr, sample_result, sample_result_failed):
        """Test l'export CSV."""
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        csv_output = result_mgr.export_csv()
        
        assert len(csv_output) > 0
        assert "id" in csv_output
        assert "status" in csv_output
        assert "success" in csv_output
        assert "failed" in csv_output
    
    def test_delete_result(self, result_mgr, sample_result):
        """Test la suppression d'un résultat."""
        result_mgr.add_result(sample_result)
        result_id = sample_result["id"]
        
        deleted = result_mgr.delete_result(result_id)
        
        assert deleted is True
        assert result_mgr.get_result(result_id) is None
    
    def test_delete_results_for_card(self, result_mgr, sample_result, sample_result_failed):
        """Test la suppression des résultats d'une carte."""
        # Les deux résultats ont le même card_id
        result_mgr.add_result(sample_result)
        result_mgr.add_result(sample_result_failed)
        
        count = result_mgr.delete_results_for_card(sample_result["card_id"])
        
        assert count == 2
        assert len(result_mgr.get_results()) == 0
    
    def test_get_results_for_card(self, result_mgr, sample_result):
        """Test la récupération de tous les résultats d'une carte."""
        for i in range(5):
            result = sample_result.copy()
            result["id"] = f"result_{i}"
            result_mgr.add_result(result)
        
        results = result_mgr.get_results_for_card(sample_result["card_id"])
        
        assert len(results) == 5
    
    def test_get_error_distribution(self, result_mgr, sample_result_failed):
        """Test la distribution des erreurs."""
        # Ajouter plusieurs erreurs différentes
        for i, error_code in enumerate(["CARD_DECLINED", "CARD_DECLINED", "INVALID_CVV", "INSUFFICIENT_FUNDS"]):
            result = sample_result_failed.copy()
            result["id"] = f"error_result_{i}"
            result["error_code"] = error_code
            result_mgr.add_result(result)
        
        errors = result_mgr.get_error_distribution()
        
        assert "by_code" in errors
        assert errors["by_code"]["CARD_DECLINED"] == 2
        assert errors["by_code"]["INVALID_CVV"] == 1
        assert errors["total_errors"] == 4
    
    def test_get_best_cards(self, result_mgr, sample_result):
        """Test les meilleures cartes."""
        # Carte avec 100% de succès
        for i in range(3):
            result = sample_result.copy()
            result["id"] = f"good_result_{i}"
            result["card_id"] = "good_card"
            result["status"] = "success"
            result_mgr.add_result(result)
        
        # Carte avec 50% de succès
        for i in range(2):
            result = sample_result.copy()
            result["id"] = f"mixed_result_{i}"
            result["card_id"] = "mixed_card"
            result["status"] = "success" if i == 0 else "failed"
            result_mgr.add_result(result)
        
        best = result_mgr.get_best_cards(limit=5)
        
        assert len(best) == 2
        assert best[0]["card_id"] == "good_card"
        assert best[0]["success_rate"] == 100.0
    
    def test_get_best_sites(self, result_mgr, sample_result):
        """Test les meilleurs sites."""
        # Site avec 100% de succès
        for i in range(3):
            result = sample_result.copy()
            result["id"] = f"good_site_result_{i}"
            result["site_name"] = "Good Store"
            result["status"] = "success"
            result_mgr.add_result(result)
        
        # Site avec 33% de succès
        for i in range(3):
            result = sample_result.copy()
            result["id"] = f"bad_site_result_{i}"
            result["site_name"] = "Bad Store"
            result["status"] = "success" if i == 0 else "failed"
            result_mgr.add_result(result)
        
        best = result_mgr.get_best_sites(limit=5)
        
        assert len(best) == 2
        assert best[0]["site"] == "Good Store"
        assert best[0]["success_rate"] == 100.0
    
    def test_persistence(self, test_database, sample_result):
        """Test la persistance des résultats."""
        mgr1 = ResultTracker(test_database)
        mgr1.add_result(sample_result)
        
        # Créer une nouvelle instance
        mgr2 = ResultTracker(test_database)
        
        results = mgr2.get_results()
        
        assert len(results) == 1
        assert results[0]["id"] == sample_result["id"]
    
    def test_delete_all_results(self, result_mgr, sample_result):
        """Test la suppression de tous les résultats."""
        for i in range(5):
            result = sample_result.copy()
            result["id"] = f"result_{i}"
            result_mgr.add_result(result)
        
        count = result_mgr.delete_all_results()
        
        assert count == 5
        assert len(result_mgr.get_results()) == 0
    
    def test_count(self, result_mgr, sample_result):
        """Test le comptage."""
        for i in range(3):
            result = sample_result.copy()
            result["id"] = f"result_{i}"
            result_mgr.add_result(result)
        
        counts = result_mgr.count()
        
        assert counts["results"] == 3
