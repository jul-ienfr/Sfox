"""
Metrics Calculator - Métriques personnalisées
==============================================

Calculateur de métriques avancées:
- Taux de succès avec filtres
- Temps moyens
- Coût par succès
- ROI estimé
- Métriques personnalisées
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from collections import defaultdict
from pathlib import Path
import json
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.analytics.metrics")


class MetricsCalculator:
    """Calculateur de métriques personnalisées."""
    
    # Coûts par défaut (estimations)
    DEFAULT_COSTS = {
        "per_test": 0.01,  # Coût par test (proxy, ressources, etc.)
        "per_success": 0.0,  # Coût additionnel par succès
        "per_failure": 0.005,  # Coût des retries/failures
        "card_acquisition": 0.5,  # Coût moyen d'acquisition d'une carte
        "time_value_per_hour": 10.0,  # Valeur du temps économisé
    }
    
    # Revenus par défaut (estimations)
    DEFAULT_REVENUE = {
        "per_valid_card": 5.0,  # Valeur d'une carte validée
        "per_successful_transaction": 2.0,  # Valeur d'une transaction réussie
    }
    
    def __init__(
        self, 
        data_dir: Path, 
        result_tracker=None, 
        card_manager=None,
        costs: Optional[Dict[str, float]] = None,
        revenue: Optional[Dict[str, float]] = None
    ):
        """
        Initialize metrics calculator.
        
        Args:
            data_dir: Répertoire des données
            result_tracker: Instance de ResultTracker
            card_manager: Instance de CardManager
            costs: Coûts personnalisés
            revenue: Revenus personnalisés
        """
        self.data_dir = Path(data_dir)
        self.result_tracker = result_tracker
        self.card_manager = card_manager
        self.costs = {**self.DEFAULT_COSTS, **(costs or {})}
        self.revenue = {**self.DEFAULT_REVENUE, **(revenue or {})}
        
        # Custom metrics registry
        self._custom_metrics: Dict[str, Callable] = {}
    
    def _get_results(self) -> List[Dict[str, Any]]:
        """Récupère tous les résultats."""
        if self.result_tracker:
            return list(self.result_tracker._results.values())
        
        results_file = self.data_dir / "card_test_results.json"
        if results_file.exists():
            try:
                with open(results_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return []
    
    def _get_cards(self) -> List[Dict[str, Any]]:
        """Récupère toutes les cartes."""
        if self.card_manager:
            return list(self.card_manager._cards.values())
        
        cards_file = self.data_dir / "card_checker_cards.json"
        if cards_file.exists():
            try:
                with open(cards_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get("cards", []) if isinstance(data, dict) else data
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return []
    
    def _apply_filters(
        self, 
        results: List[Dict[str, Any]], 
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """Applique des filtres aux résultats."""
        if not filters:
            return results
        
        filtered = results
        
        # Filtre par période
        if "start_date" in filters:
            start = datetime.fromisoformat(filters["start_date"].replace("Z", "+00:00")).replace(tzinfo=None)
            filtered = [
                r for r in filtered
                if self._parse_timestamp(r.get("tested_at", r.get("timestamp", ""))) >= start
            ]
        
        if "end_date" in filters:
            end = datetime.fromisoformat(filters["end_date"].replace("Z", "+00:00")).replace(tzinfo=None)
            filtered = [
                r for r in filtered
                if self._parse_timestamp(r.get("tested_at", r.get("timestamp", ""))) <= end
            ]
        
        if "days" in filters:
            start = datetime.utcnow() - timedelta(days=filters["days"])
            filtered = [
                r for r in filtered
                if self._parse_timestamp(r.get("tested_at", r.get("timestamp", ""))) >= start
            ]
        
        # Filtre par site
        if "site" in filters:
            site = filters["site"].lower()
            filtered = [
                r for r in filtered
                if site in r.get("site_config", "").lower() or site in r.get("site_name", "").lower()
            ]
        
        # Filtre par BIN
        if "bin" in filters:
            bin_prefix = filters["bin"]
            filtered = [
                r for r in filtered
                if str(r.get("bin", r.get("card_number", "")))[:len(bin_prefix)] == bin_prefix
            ]
        
        # Filtre par carte
        if "card_id" in filters:
            filtered = [r for r in filtered if r.get("card_id") == filters["card_id"]]
        
        # Filtre par statut
        if "status" in filters:
            filtered = [r for r in filtered if r.get("status") == filters["status"]]
        
        return filtered
    
    def _parse_timestamp(self, ts_str: str) -> datetime:
        """Parse un timestamp ISO."""
        if not ts_str:
            return datetime.min
        try:
            return datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except (ValueError, TypeError):
            return datetime.min
    
    # ==================== Success Rate ====================
    
    def calculate_success_rate(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Calcule le taux de succès avec filtres optionnels.
        
        Args:
            filters: Filtres optionnels (start_date, end_date, days, site, bin, card_id)
            
        Returns:
            Statistiques de taux de succès
        """
        results = self._apply_filters(self._get_results(), filters)
        
        if not results:
            return {
                "total_tests": 0,
                "success_count": 0,
                "failed_count": 0,
                "success_rate": 0.0,
                "filters_applied": filters or {},
                "message": "No results match the filters"
            }
        
        total = len(results)
        success = sum(1 for r in results if is_success(r.get("status", "")))
        failed = total - success
        
        # Calcul des intervalles de confiance (Wilson score)
        if total > 0:
            p = success / total
            z = 1.96  # 95% confidence
            denominator = 1 + z**2 / total
            center = (p + z**2 / (2 * total)) / denominator
            margin = z * ((p * (1 - p) / total + z**2 / (4 * total**2)) ** 0.5) / denominator
            ci_low = max(0, center - margin) * 100
            ci_high = min(1, center + margin) * 100
        else:
            ci_low = ci_high = 0
        
        return {
            "total_tests": total,
            "success_count": success,
            "failed_count": failed,
            "success_rate": round((success / total) * 100, 2),
            "confidence_interval": {
                "low": round(ci_low, 2),
                "high": round(ci_high, 2),
                "confidence_level": 0.95
            },
            "filters_applied": filters or {}
        }
    
    # ==================== Average Time ====================
    
    def calculate_avg_time(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Calcule les temps moyens de test.
        
        Args:
            filters: Filtres optionnels
            
        Returns:
            Statistiques de temps
        """
        results = self._apply_filters(self._get_results(), filters)
        
        if not results:
            return {
                "total_tests": 0,
                "avg_duration_ms": 0,
                "filters_applied": filters or {},
                "message": "No results match the filters"
            }
        
        # Collecter les durées
        durations = [r.get("duration_ms", 0) for r in results if r.get("duration_ms", 0) > 0]
        success_durations = [
            r.get("duration_ms", 0) for r in results 
            if r.get("duration_ms", 0) > 0 and is_success(r.get("status", ""))
        ]
        failed_durations = [
            r.get("duration_ms", 0) for r in results 
            if r.get("duration_ms", 0) > 0 and r.get("status") != "success"
        ]
        
        def calc_stats(values: List[int]) -> Dict[str, Any]:
            if not values:
                return {"avg": 0, "min": 0, "max": 0, "median": 0, "p95": 0, "p99": 0}
            
            sorted_vals = sorted(values)
            n = len(sorted_vals)
            
            return {
                "avg": int(sum(values) / n),
                "min": min(values),
                "max": max(values),
                "median": sorted_vals[n // 2],
                "p95": sorted_vals[int(n * 0.95)] if n >= 20 else sorted_vals[-1],
                "p99": sorted_vals[int(n * 0.99)] if n >= 100 else sorted_vals[-1]
            }
        
        all_stats = calc_stats(durations)
        success_stats = calc_stats(success_durations)
        failed_stats = calc_stats(failed_durations)
        
        return {
            "total_tests": len(results),
            "tests_with_duration": len(durations),
            "all": all_stats,
            "success": success_stats,
            "failed": failed_stats,
            "filters_applied": filters or {},
            "summary": {
                "avg_duration_ms": all_stats["avg"],
                "avg_success_duration_ms": success_stats["avg"],
                "avg_failed_duration_ms": failed_stats["avg"],
                "success_faster": success_stats["avg"] < failed_stats["avg"] if success_stats["avg"] > 0 and failed_stats["avg"] > 0 else None
            }
        }
    
    # ==================== Cost Analysis ====================
    
    def calculate_cost_per_success(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Calcule le coût par test réussi.
        
        Args:
            filters: Filtres optionnels
            
        Returns:
            Analyse des coûts
        """
        results = self._apply_filters(self._get_results(), filters)
        
        if not results:
            return {
                "total_tests": 0,
                "cost_per_success": 0,
                "filters_applied": filters or {},
                "message": "No results match the filters"
            }
        
        total = len(results)
        success = sum(1 for r in results if is_success(r.get("status", "")))
        failed = total - success
        
        # Calcul des coûts
        test_cost = total * self.costs["per_test"]
        success_cost = success * self.costs["per_success"]
        failure_cost = failed * self.costs["per_failure"]
        total_cost = test_cost + success_cost + failure_cost
        
        cost_per_success = total_cost / success if success > 0 else 0
        cost_per_test = total_cost / total if total > 0 else 0
        
        # Efficacité
        efficiency_score = (success / total) * 100 if total > 0 else 0
        
        return {
            "total_tests": total,
            "success_count": success,
            "failed_count": failed,
            "costs": {
                "test_cost": round(test_cost, 2),
                "success_cost": round(success_cost, 2),
                "failure_cost": round(failure_cost, 2),
                "total_cost": round(total_cost, 2)
            },
            "cost_per_success": round(cost_per_success, 4),
            "cost_per_test": round(cost_per_test, 4),
            "efficiency_score": round(efficiency_score, 2),
            "cost_settings": self.costs,
            "filters_applied": filters or {}
        }
    
    # ==================== ROI ====================
    
    def calculate_roi(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Calcule le retour sur investissement.
        
        Args:
            filters: Filtres optionnels
            
        Returns:
            Analyse ROI
        """
        results = self._apply_filters(self._get_results(), filters)
        cards = self._get_cards()
        
        if not results:
            return {
                "roi_percent": 0,
                "message": "No results to calculate ROI",
                "filters_applied": filters or {}
            }
        
        total = len(results)
        success = sum(1 for r in results if is_success(r.get("status", "")))
        
        # Cartes uniques validées
        validated_cards = set()
        for r in results:
            if is_success(r.get("status", "")) and r.get("card_id"):
                validated_cards.add(r["card_id"])
        
        # Coûts
        test_cost = total * self.costs["per_test"]
        failure_cost = (total - success) * self.costs["per_failure"]
        card_cost = len(cards) * self.costs["card_acquisition"]
        total_cost = test_cost + failure_cost + card_cost
        
        # Revenus estimés
        card_revenue = len(validated_cards) * self.revenue["per_valid_card"]
        transaction_revenue = success * self.revenue["per_successful_transaction"]
        total_revenue = card_revenue + transaction_revenue
        
        # Temps économisé (estimation: 5 min par test manuel)
        time_saved_hours = (total * 5) / 60  # 5 min par test
        time_value = time_saved_hours * self.costs["time_value_per_hour"]
        
        # ROI
        net_profit = total_revenue + time_value - total_cost
        roi_percent = (net_profit / total_cost * 100) if total_cost > 0 else 0
        
        # Payback
        if net_profit > 0 and total > 0:
            tests_per_day_avg = total / 30  # Estimation sur 30 jours
            daily_profit = net_profit / 30
            payback_days = total_cost / daily_profit if daily_profit > 0 else float('inf')
        else:
            payback_days = float('inf')
        
        return {
            "roi_percent": round(roi_percent, 2),
            "net_profit": round(net_profit, 2),
            "costs": {
                "tests": round(test_cost, 2),
                "failures": round(failure_cost, 2),
                "cards": round(card_cost, 2),
                "total": round(total_cost, 2)
            },
            "revenue": {
                "validated_cards": round(card_revenue, 2),
                "transactions": round(transaction_revenue, 2),
                "time_saved_value": round(time_value, 2),
                "total": round(total_revenue + time_value, 2)
            },
            "metrics": {
                "total_tests": total,
                "success_count": success,
                "validated_cards": len(validated_cards),
                "time_saved_hours": round(time_saved_hours, 1)
            },
            "payback_period_days": round(payback_days, 1) if payback_days != float('inf') else None,
            "is_profitable": net_profit > 0,
            "settings": {
                "costs": self.costs,
                "revenue": self.revenue
            },
            "filters_applied": filters or {}
        }
    
    # ==================== Custom Metrics ====================
    
    def register_metric(self, name: str, calculator: Callable[[List[Dict[str, Any]]], Any]):
        """
        Enregistre une métrique personnalisée.
        
        Args:
            name: Nom de la métrique
            calculator: Fonction qui prend les résultats et retourne une valeur
        """
        self._custom_metrics[name] = calculator
        logger.info(f"Registered custom metric: {name}")
    
    def calculate_custom(self, name: str, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Calcule une métrique personnalisée.
        
        Args:
            name: Nom de la métrique
            filters: Filtres optionnels
            
        Returns:
            Résultat de la métrique
        """
        if name not in self._custom_metrics:
            return {
                "error": f"Unknown metric: {name}",
                "available_metrics": list(self._custom_metrics.keys())
            }
        
        results = self._apply_filters(self._get_results(), filters)
        
        try:
            value = self._custom_metrics[name](results)
            return {
                "metric": name,
                "value": value,
                "total_results": len(results),
                "filters_applied": filters or {}
            }
        except Exception as e:
            return {
                "metric": name,
                "error": str(e),
                "filters_applied": filters or {}
            }
    
    def list_custom_metrics(self) -> List[str]:
        """Liste les métriques personnalisées enregistrées."""
        return list(self._custom_metrics.keys())
    
    # ==================== Aggregated Metrics ====================
    
    def get_all_metrics(self, filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Retourne toutes les métriques principales.
        
        Args:
            filters: Filtres optionnels
            
        Returns:
            Toutes les métriques agrégées
        """
        return {
            "success_rate": self.calculate_success_rate(filters),
            "timing": self.calculate_avg_time(filters),
            "costs": self.calculate_cost_per_success(filters),
            "roi": self.calculate_roi(filters),
            "generated_at": datetime.utcnow().isoformat() + "Z"
        }
    
    # ==================== Comparison ====================
    
    def compare_segments(
        self, 
        segment_field: str, 
        filters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Compare les métriques entre différents segments.
        
        Args:
            segment_field: Champ à utiliser pour la segmentation (site, bin, etc.)
            filters: Filtres optionnels
            
        Returns:
            Comparaison des segments
        """
        results = self._apply_filters(self._get_results(), filters)
        
        if not results:
            return {
                "segment_field": segment_field,
                "segments": {},
                "message": "No results"
            }
        
        # Grouper par segment
        segments = defaultdict(list)
        for r in results:
            key = r.get(segment_field, r.get(f"{segment_field}_name", "unknown"))
            if not key:
                key = "unknown"
            segments[key].append(r)
        
        # Calculer les métriques par segment
        segment_metrics = {}
        for segment, seg_results in segments.items():
            total = len(seg_results)
            success = sum(1 for r in seg_results if is_success(r.get("status", "")))
            durations = [r.get("duration_ms", 0) for r in seg_results if r.get("duration_ms", 0) > 0]
            
            segment_metrics[segment] = {
                "total_tests": total,
                "success_count": success,
                "success_rate": round((success / total) * 100, 2) if total > 0 else 0,
                "avg_duration_ms": int(sum(durations) / len(durations)) if durations else 0,
                "cost_estimate": round(total * self.costs["per_test"], 2)
            }
        
        # Trier par taux de succès
        sorted_segments = sorted(
            segment_metrics.items(),
            key=lambda x: x[1]["success_rate"],
            reverse=True
        )
        
        return {
            "segment_field": segment_field,
            "total_segments": len(segments),
            "segments": segment_metrics,
            "ranking": [s[0] for s in sorted_segments],
            "best_segment": sorted_segments[0][0] if sorted_segments else None,
            "worst_segment": sorted_segments[-1][0] if sorted_segments else None,
            "filters_applied": filters or {}
        }
    
    def update_costs(self, costs: Dict[str, float]):
        """Met à jour les paramètres de coût."""
        self.costs.update(costs)
    
    def update_revenue(self, revenue: Dict[str, float]):
        """Met à jour les paramètres de revenu."""
        self.revenue.update(revenue)


# Export
__all__ = ['MetricsCalculator']
