"""
Analysis Center - Phase 48: Centre d'Analyse
=============================================

Vue unifiée de TOUTES les métriques et analyses.

Sections:
- Quick Glance: stats en temps réel
- Trends: graphiques temporels
- Drill-down: par carte, BIN, site, heure
- Comparaisons: périodes, segments
- Santé: alertes, anomalies
"""

import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
from collections import defaultdict
from .constants import is_success

logger = logging.getLogger("addon-card-checker.analysis_center")


@dataclass
class QuickGlance:
    """Vue rapide des métriques principales."""
    total_cards: int
    cards_tested: int
    cards_pending: int
    cards_success: int
    cards_failed: int
    success_rate: float
    total_tests: int
    tests_today: int
    tests_this_hour: int
    active_session: bool
    last_updated: str = ""
    
    def __post_init__(self):
        if not self.last_updated:
            self.last_updated = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TrendData:
    """Données de tendance."""
    labels: List[str]  # X axis labels (dates, hours, etc.)
    datasets: List[Dict[str, Any]]  # Series data
    period: str  # "hourly", "daily", "weekly"
    start_date: str
    end_date: str


@dataclass
class DrillDownData:
    """Données de drill-down."""
    dimension: str  # "card", "bin", "site", "hour", "day"
    items: List[Dict[str, Any]]
    total_items: int
    aggregation: str  # "count", "success_rate", "avg_time"


@dataclass
class ComparisonResult:
    """Résultat de comparaison."""
    period1: Dict[str, Any]
    period2: Dict[str, Any]
    changes: Dict[str, float]  # Key -> % change
    improved: List[str]
    degraded: List[str]


@dataclass
class HealthStatus:
    """Statut de santé global."""
    score: float  # 0-100
    status: str  # "healthy", "warning", "critical"
    checks: List[Dict[str, Any]]
    alerts: List[Dict[str, Any]]
    last_check: str = ""
    
    def __post_init__(self):
        if not self.last_check:
            self.last_check = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AnalysisCenter:
    """Centre d'analyse unifié."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._cache: Dict[str, Any] = {}
        self._cache_expiry: Dict[str, datetime] = {}
    
    def _get_cached(self, key: str, ttl_seconds: int = 60) -> Optional[Any]:
        """Récupère une valeur du cache si non expirée."""
        if key in self._cache:
            expiry = self._cache_expiry.get(key, datetime.min)
            if datetime.utcnow() < expiry:
                return self._cache[key]
        return None
    
    def _set_cached(self, key: str, value: Any, ttl_seconds: int = 60):
        """Met en cache une valeur."""
        self._cache[key] = value
        self._cache_expiry[key] = datetime.utcnow() + timedelta(seconds=ttl_seconds)
    
    # ==================== Quick Glance ====================
    
    def get_quick_glance(self, cards: List[Dict[str, Any]], 
                         results: List[Dict[str, Any]],
                         current_session: Optional[Dict[str, Any]] = None) -> QuickGlance:
        """
        Génère la vue rapide des métriques.
        """
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        hour_start = now.replace(minute=0, second=0, microsecond=0)
        
        # Card stats
        total_cards = len(cards)
        cards_by_status = defaultdict(int)
        for card in cards:
            cards_by_status[card.get("status", "unknown")] += 1
        
        # Results stats
        total_tests = len(results)
        tests_today = 0
        tests_this_hour = 0
        successes = 0
        
        for result in results:
            if is_success(result.get("status", "")):
                successes += 1
            
            ts_str = result.get("timestamp", "")
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                    if ts >= today_start:
                        tests_today += 1
                    if ts >= hour_start:
                        tests_this_hour += 1
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)
        success_rate = (successes / total_tests * 100) if total_tests > 0 else 0
        
        return QuickGlance(
            total_cards=total_cards,
            cards_tested=cards_by_status.get("success", 0) + cards_by_status.get("failed", 0),
            cards_pending=cards_by_status.get("pending", 0),
            cards_success=cards_by_status.get("success", 0),
            cards_failed=cards_by_status.get("failed", 0),
            success_rate=round(success_rate, 2),
            total_tests=total_tests,
            tests_today=tests_today,
            tests_this_hour=tests_this_hour,
            active_session=current_session is not None
        )
    
    # ==================== Trends ====================
    
    def get_trends(self, results: List[Dict[str, Any]], 
                   period: str = "daily",
                   days: int = 7) -> Dict[str, Any]:
        """
        Génère les données de tendance.
        
        Args:
            period: "hourly", "daily", "weekly"
            days: Nombre de jours à inclure
        """
        now = datetime.utcnow()
        start_date = now - timedelta(days=days)
        
        # Group by period
        if period == "hourly":
            buckets = defaultdict(lambda: {"total": 0, "success": 0})
            for i in range(24):
                hour = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=i)
                key = hour.strftime("%H:00")
                buckets[key]  # Initialize
        elif period == "weekly":
            buckets = defaultdict(lambda: {"total": 0, "success": 0})
            for i in range(4):
                week_start = now - timedelta(weeks=i)
                key = f"Week {week_start.isocalendar()[1]}"
                buckets[key]
        else:  # daily
            buckets = defaultdict(lambda: {"total": 0, "success": 0})
            for i in range(days):
                day = now - timedelta(days=i)
                key = day.strftime("%Y-%m-%d")
                buckets[key]
        
        # Populate buckets
        for result in results:
            ts_str = result.get("timestamp", "")
            if not ts_str:
                continue
            
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                if ts < start_date:
                    continue
                
                if period == "hourly":
                    key = ts.strftime("%H:00")
                elif period == "weekly":
                    key = f"Week {ts.isocalendar()[1]}"
                else:
                    key = ts.strftime("%Y-%m-%d")
                
                buckets[key]["total"] += 1
                if is_success(result.get("status", "")):
                    buckets[key]["success"] += 1
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        # Build chart data
        labels = sorted(buckets.keys(), reverse=(period != "hourly"))
        totals = [buckets[l]["total"] for l in labels]
        successes = [buckets[l]["success"] for l in labels]
        rates = [
            (buckets[l]["success"] / buckets[l]["total"] * 100) if buckets[l]["total"] > 0 else 0
            for l in labels
        ]
        
        return {
            "labels": labels,
            "datasets": [
                {"label": "Total Tests", "data": totals, "type": "bar"},
                {"label": "Successes", "data": successes, "type": "bar"},
                {"label": "Success Rate %", "data": rates, "type": "line", "yAxisID": "percentage"}
            ],
            "period": period,
            "start_date": start_date.isoformat() + "Z",
            "end_date": now.isoformat() + "Z"
        }
    
    # ==================== Drill-Down ====================
    
    def drill_down_by_bin(self, cards: List[Dict[str, Any]], 
                          results: List[Dict[str, Any]],
                          limit: int = 20) -> Dict[str, Any]:
        """Analyse par BIN."""
        bin_stats = defaultdict(lambda: {"cards": 0, "tests": 0, "success": 0})
        
        # Count cards per BIN
        for card in cards:
            bin6 = card.get("bin", card.get("number", "")[:6])
            if bin6:
                bin_stats[bin6]["cards"] += 1
        
        # Count results per BIN
        for result in results:
            bin6 = result.get("bin", result.get("card_number", "")[:6])
            if bin6:
                bin_stats[bin6]["tests"] += 1
                if is_success(result.get("status", "")):
                    bin_stats[bin6]["success"] += 1
        
        # Build items
        items = []
        for bin6, stats in bin_stats.items():
            items.append({
                "bin": bin6,
                "cards": stats["cards"],
                "tests": stats["tests"],
                "successes": stats["success"],
                "success_rate": (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0
            })
        
        # Sort by tests descending
        items.sort(key=lambda x: x["tests"], reverse=True)
        
        return {
            "dimension": "bin",
            "items": items[:limit],
            "total_items": len(items),
            "aggregation": "count"
        }
    
    def drill_down_by_site(self, results: List[Dict[str, Any]], 
                           limit: int = 20) -> Dict[str, Any]:
        """Analyse par site."""
        site_stats = defaultdict(lambda: {"tests": 0, "success": 0, "errors": defaultdict(int)})
        
        for result in results:
            site = result.get("site_name", result.get("site_config", "unknown"))
            site_stats[site]["tests"] += 1
            if is_success(result.get("status", "")):
                site_stats[site]["success"] += 1
            else:
                error = result.get("error_code", "unknown")
                site_stats[site]["errors"][error] += 1
        
        items = []
        for site, stats in site_stats.items():
            top_error = max(stats["errors"].items(), key=lambda x: x[1])[0] if stats["errors"] else None
            items.append({
                "site": site,
                "tests": stats["tests"],
                "successes": stats["success"],
                "failures": stats["tests"] - stats["success"],
                "success_rate": (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0,
                "top_error": top_error
            })
        
        items.sort(key=lambda x: x["tests"], reverse=True)
        
        return {
            "dimension": "site",
            "items": items[:limit],
            "total_items": len(items),
            "aggregation": "count"
        }
    
    def drill_down_by_hour(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyse par heure de la journée."""
        hour_stats = {h: {"tests": 0, "success": 0} for h in range(24)}
        
        for result in results:
            ts_str = result.get("timestamp", "")
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    hour = ts.hour
                    hour_stats[hour]["tests"] += 1
                    if is_success(result.get("status", "")):
                        hour_stats[hour]["success"] += 1
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)
        items = []
        for hour, stats in hour_stats.items():
            items.append({
                "hour": hour,
                "hour_label": f"{hour:02d}:00",
                "tests": stats["tests"],
                "successes": stats["success"],
                "success_rate": (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0
            })
        
        return {
            "dimension": "hour",
            "items": items,
            "total_items": 24,
            "aggregation": "count",
            "best_hour": max(items, key=lambda x: x["success_rate"])["hour"] if items else None,
            "worst_hour": min((i for i in items if i["tests"] > 0), key=lambda x: x["success_rate"], default={}).get("hour")
        }
    
    def drill_down_by_card_type(self, cards: List[Dict[str, Any]], 
                                results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyse par type de carte."""
        type_stats = defaultdict(lambda: {"cards": 0, "tests": 0, "success": 0})
        
        # Card types
        card_types = {}
        for card in cards:
            card_types[card.get("id", "")] = card.get("type", "unknown")
            type_stats[card.get("type", "unknown")]["cards"] += 1
        
        # Results by type
        for result in results:
            card_id = result.get("card_id", "")
            card_type = card_types.get(card_id, "unknown")
            type_stats[card_type]["tests"] += 1
            if is_success(result.get("status", "")):
                type_stats[card_type]["success"] += 1
        
        items = []
        for card_type, stats in type_stats.items():
            items.append({
                "type": card_type,
                "cards": stats["cards"],
                "tests": stats["tests"],
                "successes": stats["success"],
                "success_rate": (stats["success"] / stats["tests"] * 100) if stats["tests"] > 0 else 0
            })
        
        items.sort(key=lambda x: x["cards"], reverse=True)
        
        return {
            "dimension": "card_type",
            "items": items,
            "total_items": len(items),
            "aggregation": "count"
        }
    
    # ==================== Comparisons ====================
    
    def compare_periods(self, results: List[Dict[str, Any]], 
                        period1_days: Tuple[int, int] = (7, 14),
                        period2_days: Tuple[int, int] = (0, 7)) -> Dict[str, Any]:
        """
        Compare deux périodes.
        
        Args:
            period1_days: (start_days_ago, end_days_ago) pour période 1
            period2_days: (start_days_ago, end_days_ago) pour période 2
        """
        now = datetime.utcnow()
        
        def get_period_stats(start_days: int, end_days: int):
            start = now - timedelta(days=start_days)
            end = now - timedelta(days=end_days)
            
            period_results = []
            for result in results:
                ts_str = result.get("timestamp", "")
                if ts_str:
                    try:
                        ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                        if end <= ts <= start:
                            period_results.append(result)
                    except Exception as e:
                        logger.error(f"Error: {e}", exc_info=True)
            total = len(period_results)
            successes = sum(1 for r in period_results if is_success(r.get("status", "")))
            
            return {
                "total_tests": total,
                "successes": successes,
                "failures": total - successes,
                "success_rate": (successes / total * 100) if total > 0 else 0,
                "start_date": end.isoformat() + "Z",
                "end_date": start.isoformat() + "Z"
            }
        
        p1 = get_period_stats(period1_days[0], period1_days[1])
        p2 = get_period_stats(period2_days[0], period2_days[1])
        
        # Calculate changes
        changes = {}
        for key in ["total_tests", "successes", "success_rate"]:
            if p1[key] > 0:
                changes[key] = ((p2[key] - p1[key]) / p1[key]) * 100
            else:
                changes[key] = 100 if p2[key] > 0 else 0
        
        improved = [k for k, v in changes.items() if v > 0]
        degraded = [k for k, v in changes.items() if v < 0]
        
        return {
            "period1": p1,
            "period2": p2,
            "changes": changes,
            "improved": improved,
            "degraded": degraded
        }
    
    # ==================== Health Status ====================
    
    def get_health_status(self, cards: List[Dict[str, Any]], 
                          results: List[Dict[str, Any]],
                          sessions: List[Dict[str, Any]] = None) -> HealthStatus:
        """Évalue la santé globale du système."""
        checks = []
        alerts = []
        score = 100.0
        
        # Check 1: Recent success rate
        recent_results = results[-100:] if len(results) >= 100 else results
        if recent_results:
            recent_success = sum(1 for r in recent_results if is_success(r.get("status", "")))
            recent_rate = recent_success / len(recent_results) * 100
            
            checks.append({
                "name": "Recent Success Rate",
                "value": round(recent_rate, 1),
                "status": "ok" if recent_rate >= 30 else "warning" if recent_rate >= 10 else "critical",
                "threshold": 30
            })
            
            if recent_rate < 30:
                score -= 20
                alerts.append({
                    "type": "low_success_rate",
                    "severity": "warning" if recent_rate >= 10 else "critical",
                    "message": f"Low success rate: {recent_rate:.1f}%"
                })
        
        # Check 2: Pending cards ratio
        total_cards = len(cards)
        pending_cards = sum(1 for c in cards if c.get("status") == "pending")
        if total_cards > 0:
            pending_ratio = pending_cards / total_cards * 100
            
            checks.append({
                "name": "Pending Cards",
                "value": round(pending_ratio, 1),
                "status": "ok" if pending_ratio < 80 else "warning",
                "threshold": 80
            })
        
        # Check 3: Expired cards
        now = datetime.utcnow()
        expired = 0
        for card in cards:
            try:
                year = int(card.get("expiry_year", 0))
                month = int(card.get("expiry_month", 0))
                if year < 100:
                    year += 2000
                if year < now.year or (year == now.year and month < now.month):
                    expired += 1
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        if total_cards > 0:
            expired_ratio = expired / total_cards * 100
            checks.append({
                "name": "Expired Cards",
                "value": round(expired_ratio, 1),
                "status": "ok" if expired_ratio < 10 else "warning" if expired_ratio < 30 else "critical",
                "threshold": 10
            })
            
            if expired_ratio >= 10:
                score -= min(20, expired_ratio / 2)
                alerts.append({
                    "type": "expired_cards",
                    "severity": "warning",
                    "message": f"{expired} expired cards ({expired_ratio:.1f}%)"
                })
        
        # Check 4: Error diversity (too many same errors = bad)
        if results:
            error_counts = defaultdict(int)
            for r in results[-100:]:
                if r.get("status") != "success":
                    error_counts[r.get("error_code", "unknown")] += 1
            
            if error_counts:
                top_error_count = max(error_counts.values())
                top_error = max(error_counts.items(), key=lambda x: x[1])[0]
                total_errors = sum(error_counts.values())
                concentration = top_error_count / total_errors * 100
                
                checks.append({
                    "name": "Error Concentration",
                    "value": round(concentration, 1),
                    "status": "ok" if concentration < 50 else "warning",
                    "details": f"Top error: {top_error}"
                })
                
                if concentration >= 80:
                    alerts.append({
                        "type": "error_concentration",
                        "severity": "warning",
                        "message": f"{concentration:.0f}% of errors are '{top_error}'"
                    })
        
        # Determine overall status
        if score >= 80:
            status = "healthy"
        elif score >= 50:
            status = "warning"
        else:
            status = "critical"
        
        return HealthStatus(
            score=max(0, round(score, 1)),
            status=status,
            checks=checks,
            alerts=alerts
        )
    
    # ==================== Summary ====================
    
    def get_full_analysis(self, cards: List[Dict[str, Any]], 
                          results: List[Dict[str, Any]],
                          current_session: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Retourne l'analyse complète."""
        return {
            "quick_glance": self.get_quick_glance(cards, results, current_session).to_dict(),
            "trends_daily": self.get_trends(results, "daily", 7),
            "trends_hourly": self.get_trends(results, "hourly", 1),
            "drill_down": {
                "by_bin": self.drill_down_by_bin(cards, results, 10),
                "by_site": self.drill_down_by_site(results, 10),
                "by_hour": self.drill_down_by_hour(results),
                "by_card_type": self.drill_down_by_card_type(cards, results)
            },
            "comparison": self.compare_periods(results),
            "health": self.get_health_status(cards, results).to_dict(),
            "generated_at": datetime.utcnow().isoformat() + "Z"
        }


# Export
__all__ = [
    'QuickGlance',
    'TrendData',
    'DrillDownData',
    'ComparisonResult',
    'HealthStatus',
    'AnalysisCenter'
]
