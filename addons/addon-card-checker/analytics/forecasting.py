"""
Forecasting - Prévisions et analyses prédictives
=================================================

Module de prévision fournissant:
- Prédictions quotidiennes/hebdomadaires
- Détection de tendances
- Analyse de saisonnalité
- Alertes prédictives
"""

import logging
import math
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
from pathlib import Path
import json
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.analytics.forecasting")


class Forecaster:
    """Moteur de prévisions pour Card Checker."""
    
    def __init__(self, data_dir: Path, result_tracker=None):
        """
        Initialize forecaster.
        
        Args:
            data_dir: Répertoire des données
            result_tracker: Instance de ResultTracker (optionnel)
        """
        self.data_dir = Path(data_dir)
        self.result_tracker = result_tracker
    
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
    
    def _get_daily_stats(self, days: int = 30) -> List[Dict[str, Any]]:
        """Calcule les statistiques quotidiennes."""
        results = self._get_results()
        now = datetime.utcnow()
        start_date = now - timedelta(days=days)
        
        daily = defaultdict(lambda: {"date": None, "tests": 0, "success": 0})
        
        for result in results:
            ts_str = result.get("tested_at", result.get("timestamp", ""))
            if not ts_str:
                continue
            
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                if ts < start_date:
                    continue
                
                day_key = ts.strftime("%Y-%m-%d")
                daily[day_key]["date"] = day_key
                daily[day_key]["tests"] += 1
                if is_success(result.get("status", "")):
                    daily[day_key]["success"] += 1
                    
            except (ValueError, TypeError):
                pass
        
        # Calculer les taux
        for stats in daily.values():
            if stats["tests"] > 0:
                stats["rate"] = stats["success"] / stats["tests"] * 100
            else:
                stats["rate"] = 0
        
        # Trier par date
        return sorted(daily.values(), key=lambda x: x["date"])
    
    def _linear_regression(self, values: List[float]) -> Tuple[float, float]:
        """
        Régression linéaire simple.
        
        Returns:
            (slope, intercept)
        """
        n = len(values)
        if n < 2:
            return (0, values[0] if values else 0)
        
        x_mean = (n - 1) / 2
        y_mean = sum(values) / n
        
        numerator = sum((i - x_mean) * (values[i] - y_mean) for i in range(n))
        denominator = sum((i - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            return (0, y_mean)
        
        slope = numerator / denominator
        intercept = y_mean - slope * x_mean
        
        return (slope, intercept)
    
    def _moving_average(self, values: List[float], window: int = 7) -> List[float]:
        """Calcule la moyenne mobile."""
        if not values or window <= 0 or window > len(values):
            return values if values else []
        
        result = []
        for i in range(len(values)):
            start = max(0, i - window + 1)
            window_values = values[start:i + 1]
            result.append(sum(window_values) / len(window_values))
        
        return result
    
    # ==================== Predictions ====================
    
    def predict_next_day(self) -> Dict[str, Any]:
        """
        Prédit les métriques pour le jour suivant.
        
        Returns:
            Prédictions avec intervalles de confiance
        """
        daily_stats = self._get_daily_stats(30)
        
        if len(daily_stats) < 7:
            return {
                "available": False,
                "reason": "Insufficient data (need at least 7 days)",
                "days_available": len(daily_stats)
            }
        
        # Extraire les séries
        tests_series = [d["tests"] for d in daily_stats]
        rate_series = [d["rate"] for d in daily_stats]
        
        # Régression sur les tests
        tests_slope, tests_intercept = self._linear_regression(tests_series[-14:])
        next_tests = max(0, tests_intercept + tests_slope * len(tests_series[-14:]))
        
        # Régression sur le taux de succès
        rate_slope, rate_intercept = self._linear_regression(rate_series[-14:])
        next_rate = max(0, min(100, rate_intercept + rate_slope * len(rate_series[-14:])))
        
        # Moyenne mobile pour stabiliser
        ma_tests = self._moving_average(tests_series, 7)
        ma_rate = self._moving_average(rate_series, 7)
        
        # Prédiction combinée (50% régression, 50% MA)
        predicted_tests = int((next_tests + ma_tests[-1]) / 2) if ma_tests else int(next_tests)
        predicted_rate = round((next_rate + ma_rate[-1]) / 2, 2) if ma_rate else round(next_rate, 2)
        predicted_success = int(predicted_tests * predicted_rate / 100)
        
        # Calcul de l'écart-type pour l'intervalle de confiance
        def std_dev(values):
            if len(values) < 2:
                return 0
            mean = sum(values) / len(values)
            variance = sum((x - mean) ** 2 for x in values) / len(values)
            return math.sqrt(variance)
        
        tests_std = std_dev(tests_series[-7:])
        rate_std = std_dev(rate_series[-7:])
        
        tomorrow = datetime.utcnow() + timedelta(days=1)
        
        return {
            "available": True,
            "prediction_date": tomorrow.strftime("%Y-%m-%d"),
            "predicted": {
                "tests": predicted_tests,
                "success_rate": predicted_rate,
                "success_count": predicted_success,
                "failed_count": predicted_tests - predicted_success
            },
            "confidence_interval": {
                "tests": {
                    "low": max(0, int(predicted_tests - 1.96 * tests_std)),
                    "high": int(predicted_tests + 1.96 * tests_std)
                },
                "success_rate": {
                    "low": max(0, round(predicted_rate - 1.96 * rate_std, 2)),
                    "high": min(100, round(predicted_rate + 1.96 * rate_std, 2))
                }
            },
            "model": {
                "tests_trend": "increasing" if tests_slope > 0.5 else "decreasing" if tests_slope < -0.5 else "stable",
                "rate_trend": "improving" if rate_slope > 0.1 else "declining" if rate_slope < -0.1 else "stable"
            },
            "based_on_days": len(daily_stats)
        }
    
    def predict_next_week(self) -> Dict[str, Any]:
        """
        Prédit les métriques pour les 7 prochains jours.
        
        Returns:
            Prédictions quotidiennes avec totaux hebdomadaires
        """
        daily_stats = self._get_daily_stats(30)
        
        if len(daily_stats) < 14:
            return {
                "available": False,
                "reason": "Insufficient data (need at least 14 days)",
                "days_available": len(daily_stats)
            }
        
        tests_series = [d["tests"] for d in daily_stats]
        rate_series = [d["rate"] for d in daily_stats]
        
        # Patterns hebdomadaires (jour de la semaine)
        dow_patterns = defaultdict(list)
        for d in daily_stats:
            dt = datetime.strptime(d["date"], "%Y-%m-%d")
            dow = dt.weekday()
            dow_patterns[dow].append(d["tests"])
        
        dow_avg = {dow: sum(vals) / len(vals) for dow, vals in dow_patterns.items() if vals}
        overall_avg = sum(tests_series) / len(tests_series) if tests_series else 0
        
        # Facteurs saisonniers par jour
        dow_factors = {}
        for dow in range(7):
            if dow in dow_avg and overall_avg > 0:
                dow_factors[dow] = dow_avg[dow] / overall_avg
            else:
                dow_factors[dow] = 1.0
        
        # Tendance
        tests_slope, tests_intercept = self._linear_regression(tests_series[-14:])
        rate_slope, rate_intercept = self._linear_regression(rate_series[-14:])
        
        # Prédictions quotidiennes
        predictions = []
        now = datetime.utcnow()
        total_predicted_tests = 0
        total_predicted_success = 0
        
        for i in range(1, 8):
            day = now + timedelta(days=i)
            dow = day.weekday()
            
            # Prédiction de base + tendance + saisonnalité
            base_tests = tests_intercept + tests_slope * (len(tests_series) + i)
            adjusted_tests = max(0, base_tests * dow_factors.get(dow, 1.0))
            predicted_tests = int(adjusted_tests)
            
            base_rate = rate_intercept + rate_slope * (len(rate_series) + i)
            predicted_rate = max(0, min(100, base_rate))
            
            predicted_success = int(predicted_tests * predicted_rate / 100)
            
            predictions.append({
                "date": day.strftime("%Y-%m-%d"),
                "day_of_week": day.strftime("%A"),
                "tests": predicted_tests,
                "success_rate": round(predicted_rate, 2),
                "success": predicted_success,
                "failed": predicted_tests - predicted_success
            })
            
            total_predicted_tests += predicted_tests
            total_predicted_success += predicted_success
        
        return {
            "available": True,
            "prediction_start": predictions[0]["date"],
            "prediction_end": predictions[-1]["date"],
            "daily_predictions": predictions,
            "weekly_totals": {
                "tests": total_predicted_tests,
                "success": total_predicted_success,
                "failed": total_predicted_tests - total_predicted_success,
                "avg_success_rate": round(
                    (total_predicted_success / total_predicted_tests * 100) if total_predicted_tests > 0 else 0, 2
                )
            },
            "trends": {
                "volume_trend": "increasing" if tests_slope > 1 else "decreasing" if tests_slope < -1 else "stable",
                "rate_trend": "improving" if rate_slope > 0.2 else "declining" if rate_slope < -0.2 else "stable"
            },
            "seasonality": {
                "best_day": max(dow_factors.items(), key=lambda x: x[1])[0],
                "worst_day": min(dow_factors.items(), key=lambda x: x[1])[0],
                "factors": {
                    ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][dow]: round(factor, 2)
                    for dow, factor in dow_factors.items()
                }
            },
            "based_on_days": len(daily_stats)
        }
    
    # ==================== Trend Analysis ====================
    
    def get_trend_direction(self, metric: str = "success_rate", window: int = 7) -> Dict[str, Any]:
        """
        Détermine la direction de la tendance pour une métrique.
        
        Args:
            metric: "success_rate", "tests", "duration"
            window: Fenêtre d'analyse en jours
            
        Returns:
            Analyse de tendance
        """
        daily_stats = self._get_daily_stats(window * 3)  # 3x pour avoir assez de données
        
        if len(daily_stats) < window:
            return {
                "available": False,
                "reason": f"Insufficient data (need at least {window} days)"
            }
        
        # Extraire la métrique
        if metric == "success_rate":
            values = [d["rate"] for d in daily_stats]
        elif metric == "tests":
            values = [d["tests"] for d in daily_stats]
        else:
            values = [d["tests"] for d in daily_stats]  # fallback
        
        # Dernière période vs période précédente
        recent = values[-window:]
        previous = values[-2*window:-window] if len(values) >= 2*window else values[:window]
        
        recent_avg = sum(recent) / len(recent) if recent else 0
        previous_avg = sum(previous) / len(previous) if previous else 0
        
        # Régression linéaire sur la période récente
        slope, intercept = self._linear_regression(recent)
        
        # Déterminer la direction
        if slope > 0.5:
            direction = "increasing"
            strength = "strong" if slope > 2 else "moderate" if slope > 1 else "slight"
        elif slope < -0.5:
            direction = "decreasing"
            strength = "strong" if slope < -2 else "moderate" if slope < -1 else "slight"
        else:
            direction = "stable"
            strength = "neutral"
        
        # Changement en pourcentage
        if previous_avg > 0:
            pct_change = ((recent_avg - previous_avg) / previous_avg) * 100
        else:
            pct_change = 0
        
        return {
            "available": True,
            "metric": metric,
            "window_days": window,
            "direction": direction,
            "strength": strength,
            "slope": round(slope, 4),
            "current_avg": round(recent_avg, 2),
            "previous_avg": round(previous_avg, 2),
            "change_pct": round(pct_change, 2),
            "interpretation": self._interpret_trend(metric, direction, strength, pct_change)
        }
    
    def _interpret_trend(self, metric: str, direction: str, strength: str, pct_change: float) -> str:
        """Génère une interprétation en langage naturel."""
        metric_names = {
            "success_rate": "Success rate",
            "tests": "Test volume",
            "duration": "Response time"
        }
        
        metric_name = metric_names.get(metric, metric)
        
        if direction == "stable":
            return f"{metric_name} is stable with minimal variation."
        
        change_word = "improved" if (direction == "increasing" and metric != "duration") or \
                                    (direction == "decreasing" and metric == "duration") else "declined"
        
        return f"{metric_name} has {change_word} by {abs(pct_change):.1f}% ({strength} {direction} trend)."
    
    # ==================== Seasonality ====================
    
    def get_seasonality(self) -> Dict[str, Any]:
        """
        Analyse les patterns saisonniers (hebdomadaires et horaires).
        
        Returns:
            Patterns de saisonnalité détectés
        """
        results = self._get_results()
        
        if len(results) < 100:
            return {
                "available": False,
                "reason": "Insufficient data (need at least 100 results)"
            }
        
        # Patterns par jour de la semaine
        dow_stats = defaultdict(lambda: {"tests": 0, "success": 0})
        
        # Patterns par heure
        hour_stats = defaultdict(lambda: {"tests": 0, "success": 0})
        
        # Patterns par jour du mois
        dom_stats = defaultdict(lambda: {"tests": 0, "success": 0})
        
        for result in results:
            ts_str = result.get("tested_at", result.get("timestamp", ""))
            if not ts_str:
                continue
            
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                
                dow = ts.weekday()
                hour = ts.hour
                dom = ts.day
                
                dow_stats[dow]["tests"] += 1
                hour_stats[hour]["tests"] += 1
                dom_stats[dom]["tests"] += 1
                
                if is_success(result.get("status", "")):
                    dow_stats[dow]["success"] += 1
                    hour_stats[hour]["success"] += 1
                    dom_stats[dom]["success"] += 1
                    
            except (ValueError, TypeError):
                pass
        
        # Calculer les taux et normaliser
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        
        weekly_pattern = []
        total_weekly_tests = sum(s["tests"] for s in dow_stats.values())
        avg_weekly_tests = total_weekly_tests / 7 if total_weekly_tests > 0 else 1
        
        for dow in range(7):
            stats = dow_stats[dow]
            rate = (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0
            factor = stats["tests"] / avg_weekly_tests if avg_weekly_tests > 0 else 1
            weekly_pattern.append({
                "day": day_names[dow],
                "day_index": dow,
                "tests": stats["tests"],
                "success_rate": round(rate, 2),
                "volume_factor": round(factor, 2)
            })
        
        hourly_pattern = []
        total_hourly_tests = sum(s["tests"] for s in hour_stats.values())
        avg_hourly_tests = total_hourly_tests / 24 if total_hourly_tests > 0 else 1
        
        for hour in range(24):
            stats = hour_stats[hour]
            rate = (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0
            factor = stats["tests"] / avg_hourly_tests if avg_hourly_tests > 0 else 1
            hourly_pattern.append({
                "hour": hour,
                "hour_label": f"{hour:02d}:00",
                "tests": stats["tests"],
                "success_rate": round(rate, 2),
                "volume_factor": round(factor, 2)
            })
        
        # Identifier les pics et creux
        weekly_sorted = sorted(weekly_pattern, key=lambda x: x["tests"], reverse=True)
        hourly_sorted = sorted(hourly_pattern, key=lambda x: x["tests"], reverse=True)
        
        # Meilleurs moments par taux de succès
        weekly_by_rate = sorted(
            [w for w in weekly_pattern if w["tests"] >= 10],
            key=lambda x: x["success_rate"],
            reverse=True
        )
        hourly_by_rate = sorted(
            [h for h in hourly_pattern if h["tests"] >= 5],
            key=lambda x: x["success_rate"],
            reverse=True
        )
        
        return {
            "available": True,
            "weekly": {
                "pattern": weekly_pattern,
                "busiest_days": [weekly_sorted[0]["day"], weekly_sorted[1]["day"]] if len(weekly_sorted) >= 2 else [],
                "quietest_days": [weekly_sorted[-1]["day"], weekly_sorted[-2]["day"]] if len(weekly_sorted) >= 2 else [],
                "best_days": [w["day"] for w in weekly_by_rate[:2]] if weekly_by_rate else [],
                "worst_days": [w["day"] for w in weekly_by_rate[-2:]] if len(weekly_by_rate) >= 2 else []
            },
            "hourly": {
                "pattern": hourly_pattern,
                "peak_hours": [hourly_sorted[0]["hour"], hourly_sorted[1]["hour"], hourly_sorted[2]["hour"]] if len(hourly_sorted) >= 3 else [],
                "quiet_hours": [hourly_sorted[-1]["hour"], hourly_sorted[-2]["hour"]] if len(hourly_sorted) >= 2 else [],
                "best_hours": [h["hour"] for h in hourly_by_rate[:3]] if hourly_by_rate else [],
                "worst_hours": [h["hour"] for h in hourly_by_rate[-3:]] if len(hourly_by_rate) >= 3 else []
            },
            "recommendations": self._generate_seasonality_recommendations(weekly_pattern, hourly_pattern),
            "based_on_results": len(results)
        }
    
    def _generate_seasonality_recommendations(
        self, 
        weekly: List[Dict[str, Any]], 
        hourly: List[Dict[str, Any]]
    ) -> List[str]:
        """Génère des recommandations basées sur la saisonnalité."""
        recommendations = []
        
        # Meilleur jour
        best_day = max((w for w in weekly if w["tests"] >= 10), key=lambda x: x["success_rate"], default=None)
        if best_day:
            recommendations.append(
                f"Best day to test: {best_day['day']} (avg {best_day['success_rate']:.1f}% success rate)"
            )
        
        # Pire jour
        worst_day = min((w for w in weekly if w["tests"] >= 10), key=lambda x: x["success_rate"], default=None)
        if worst_day and worst_day != best_day:
            recommendations.append(
                f"Avoid testing on {worst_day['day']} if possible ({worst_day['success_rate']:.1f}% success rate)"
            )
        
        # Meilleures heures
        best_hours = sorted(
            (h for h in hourly if h["tests"] >= 5),
            key=lambda x: x["success_rate"],
            reverse=True
        )[:3]
        if best_hours:
            hours_str = ", ".join(f"{h['hour']:02d}:00" for h in best_hours)
            recommendations.append(f"Best hours to test: {hours_str}")
        
        # Heures à éviter
        worst_hours = sorted(
            (h for h in hourly if h["tests"] >= 5),
            key=lambda x: x["success_rate"]
        )[:3]
        if worst_hours:
            hours_str = ", ".join(f"{h['hour']:02d}:00" for h in worst_hours)
            recommendations.append(f"Consider avoiding: {hours_str}")
        
        return recommendations
    
    # ==================== Alerts ====================
    
    def get_predictive_alerts(self) -> List[Dict[str, Any]]:
        """
        Génère des alertes prédictives basées sur les tendances.
        
        Returns:
            Liste d'alertes avec sévérité et recommandations
        """
        alerts = []
        
        # Vérifier la tendance du taux de succès
        rate_trend = self.get_trend_direction("success_rate", 7)
        if rate_trend.get("available"):
            if rate_trend["direction"] == "decreasing" and rate_trend["strength"] in ["moderate", "strong"]:
                alerts.append({
                    "type": "declining_success_rate",
                    "severity": "warning" if rate_trend["strength"] == "moderate" else "critical",
                    "title": "Success Rate Declining",
                    "message": rate_trend["interpretation"],
                    "metric_value": rate_trend["current_avg"],
                    "change_pct": rate_trend["change_pct"],
                    "recommendation": "Review recent failures and consider adjusting test parameters."
                })
        
        # Vérifier le volume de tests
        volume_trend = self.get_trend_direction("tests", 7)
        if volume_trend.get("available"):
            if volume_trend["direction"] == "decreasing" and abs(volume_trend["change_pct"]) > 30:
                alerts.append({
                    "type": "volume_drop",
                    "severity": "info",
                    "title": "Test Volume Decreasing",
                    "message": volume_trend["interpretation"],
                    "metric_value": volume_trend["current_avg"],
                    "change_pct": volume_trend["change_pct"],
                    "recommendation": "Check if this is expected or if there are issues with test automation."
                })
        
        # Prédiction pour demain
        prediction = self.predict_next_day()
        if prediction.get("available"):
            predicted_rate = prediction["predicted"]["success_rate"]
            if predicted_rate < 20:
                alerts.append({
                    "type": "low_predicted_rate",
                    "severity": "warning",
                    "title": "Low Success Rate Predicted",
                    "message": f"Tomorrow's predicted success rate is {predicted_rate:.1f}%",
                    "metric_value": predicted_rate,
                    "recommendation": "Consider pausing automated tests and investigating root causes."
                })
        
        # Saisonnalité
        seasonality = self.get_seasonality()
        if seasonality.get("available"):
            now = datetime.utcnow()
            current_hour = now.hour
            current_dow = now.weekday()
            
            # Vérifier si c'est une mauvaise heure
            worst_hours = seasonality["hourly"].get("worst_hours", [])
            if current_hour in worst_hours[:2]:
                alerts.append({
                    "type": "suboptimal_time",
                    "severity": "info",
                    "title": "Suboptimal Testing Time",
                    "message": f"Current hour ({current_hour}:00) typically has lower success rates.",
                    "recommendation": f"Consider scheduling tests during peak hours: {seasonality['hourly'].get('best_hours', [])}"
                })
        
        return alerts


# Export
__all__ = ['Forecaster']
