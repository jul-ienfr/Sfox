"""
Analytics Engine - Moteur principal d'analytics
================================================

Fournit des analyses avancées:
- Vue d'ensemble (overview)
- Tendances temporelles
- Stats par carte, site, BIN, PSP
- Heatmap d'activité
- Statistiques géographiques
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
from pathlib import Path
import json
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.analytics.engine")


class AnalyticsEngine:
    """Moteur d'analytics avancées pour Card Checker."""
    
    def __init__(self, data_dir: Path, result_tracker=None, card_manager=None):
        """
        Initialize analytics engine.
        
        Args:
            data_dir: Répertoire des données
            result_tracker: Instance de ResultTracker (optionnel)
            card_manager: Instance de CardManager (optionnel)
        """
        self.data_dir = Path(data_dir)
        self.result_tracker = result_tracker
        self.card_manager = card_manager
        self._cache: Dict[str, Any] = {}
        self._cache_expiry: Dict[str, datetime] = {}
    
    def _get_results(self) -> List[Dict[str, Any]]:
        """Récupère tous les résultats."""
        if self.result_tracker:
            return list(self.result_tracker._results.values())
        
        # Fallback: charge depuis le fichier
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
        
        # Fallback
        cards_file = self.data_dir / "card_checker_cards.json"
        if cards_file.exists():
            try:
                with open(cards_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get("cards", []) if isinstance(data, dict) else data
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return []
    
    def _get_cached(self, key: str, ttl_seconds: int = 300) -> Optional[Any]:
        """Récupère une valeur cachée si non expirée."""
        if key in self._cache:
            expiry = self._cache_expiry.get(key, datetime.min)
            if datetime.utcnow() < expiry:
                return self._cache[key]
        return None
    
    def _set_cached(self, key: str, value: Any, ttl_seconds: int = 300):
        """Met en cache une valeur."""
        self._cache[key] = value
        self._cache_expiry[key] = datetime.utcnow() + timedelta(seconds=ttl_seconds)
    
    def invalidate_cache(self):
        """Invalide tout le cache."""
        self._cache.clear()
        self._cache_expiry.clear()
    
    # ==================== Overview ====================
    
    def get_overview(self) -> Dict[str, Any]:
        """
        Vue d'ensemble complète des statistiques.
        
        Returns:
            Dict avec toutes les métriques principales
        """
        cached = self._get_cached("overview")
        if cached:
            return cached
        
        results = self._get_results()
        cards = self._get_cards()
        
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        week_start = now - timedelta(days=7)
        month_start = now - timedelta(days=30)
        
        # Compteurs
        total_tests = len(results)
        total_cards = len(cards)
        
        # Tests par période
        tests_today = 0
        tests_week = 0
        tests_month = 0
        success_today = 0
        success_week = 0
        success_month = 0
        
        # Stats globales
        total_success = 0
        total_duration = 0
        duration_count = 0
        
        # Par statut de carte
        card_status_counts = defaultdict(int)
        for card in cards:
            card_status_counts[card.get("status", "unknown")] += 1
        
        # Analyse des résultats
        for result in results:
            status = result.get("status", "")
            _success = is_success(status)

            if _success:
                total_success += 1
            
            # Duration
            duration = result.get("duration_ms", 0)
            if duration > 0:
                total_duration += duration
                duration_count += 1
            
            # Timestamp parsing
            ts_str = result.get("tested_at", result.get("timestamp", ""))
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                    
                    if ts >= today_start:
                        tests_today += 1
                        if _success:
                            success_today += 1

                    if ts >= week_start:
                        tests_week += 1
                        if _success:
                            success_week += 1

                    if ts >= month_start:
                        tests_month += 1
                        if _success:
                            success_month += 1
                            
                except (ValueError, TypeError):
                    pass
        
        # Calcul des taux
        def calc_rate(success, total):
            return round((success / total) * 100, 2) if total > 0 else 0
        
        overview = {
            "timestamp": now.isoformat() + "Z",
            
            # Totaux
            "total_tests": total_tests,
            "total_cards": total_cards,
            "total_success": total_success,
            "total_failed": total_tests - total_success,
            "success_rate": calc_rate(total_success, total_tests),
            
            # Aujourd'hui
            "today": {
                "tests": tests_today,
                "success": success_today,
                "failed": tests_today - success_today,
                "success_rate": calc_rate(success_today, tests_today)
            },
            
            # Cette semaine
            "week": {
                "tests": tests_week,
                "success": success_week,
                "failed": tests_week - success_week,
                "success_rate": calc_rate(success_week, tests_week)
            },
            
            # Ce mois
            "month": {
                "tests": tests_month,
                "success": success_month,
                "failed": tests_month - success_month,
                "success_rate": calc_rate(success_month, tests_month)
            },
            
            # Cartes par statut
            "cards_by_status": dict(card_status_counts),
            
            # Performance
            "avg_duration_ms": int(total_duration / max(duration_count, 1)),
            "total_duration_ms": total_duration,
            
            # Activité récente
            "active_cards": card_status_counts.get("success", 0) + card_status_counts.get("failed", 0),
            "pending_cards": card_status_counts.get("pending", 0) + card_status_counts.get("untested", 0)
        }
        
        self._set_cached("overview", overview)
        return overview
    
    # ==================== Trends ====================
    
    def get_trends(self, period: str = "daily", days: int = 30) -> Dict[str, Any]:
        """
        Analyse des tendances temporelles.
        
        Args:
            period: "hourly", "daily", "weekly", "monthly"
            days: Nombre de jours à analyser
            
        Returns:
            Données de tendance avec labels et séries
        """
        cache_key = f"trends_{period}_{days}"
        cached = self._get_cached(cache_key)
        if cached:
            return cached
        
        results = self._get_results()
        now = datetime.utcnow()
        start_date = now - timedelta(days=days)
        
        # Initialisation des buckets selon la période
        buckets = defaultdict(lambda: {
            "total": 0, 
            "success": 0, 
            "failed": 0,
            "duration_sum": 0,
            "duration_count": 0
        })
        
        # Générer les labels
        if period == "hourly":
            for i in range(min(days * 24, 168)):  # Max 7 jours en heures
                ts = now - timedelta(hours=i)
                key = ts.strftime("%Y-%m-%d %H:00")
                buckets[key]
        elif period == "weekly":
            for i in range(min(days // 7, 12)):
                ts = now - timedelta(weeks=i)
                key = f"{ts.year}-W{ts.isocalendar()[1]:02d}"
                buckets[key]
        elif period == "monthly":
            for i in range(min(days // 30 + 1, 12)):
                ts = now - timedelta(days=i * 30)
                key = ts.strftime("%Y-%m")
                buckets[key]
        else:  # daily
            for i in range(days):
                ts = now - timedelta(days=i)
                key = ts.strftime("%Y-%m-%d")
                buckets[key]
        
        # Remplissage
        for result in results:
            ts_str = result.get("tested_at", result.get("timestamp", ""))
            if not ts_str:
                continue
            
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                if ts < start_date:
                    continue
                
                # Déterminer le bucket
                if period == "hourly":
                    key = ts.strftime("%Y-%m-%d %H:00")
                elif period == "weekly":
                    key = f"{ts.year}-W{ts.isocalendar()[1]:02d}"
                elif period == "monthly":
                    key = ts.strftime("%Y-%m")
                else:
                    key = ts.strftime("%Y-%m-%d")
                
                buckets[key]["total"] += 1
                if is_success(result.get("status", "")):
                    buckets[key]["success"] += 1
                else:
                    buckets[key]["failed"] += 1
                
                duration = result.get("duration_ms", 0)
                if duration > 0:
                    buckets[key]["duration_sum"] += duration
                    buckets[key]["duration_count"] += 1
                    
            except (ValueError, TypeError):
                pass
        
        # Trier les labels
        labels = sorted(buckets.keys())
        
        # Construire les séries de données
        totals = []
        successes = []
        failures = []
        rates = []
        avg_durations = []
        
        for label in labels:
            b = buckets[label]
            totals.append(b["total"])
            successes.append(b["success"])
            failures.append(b["failed"])
            rates.append(round((b["success"] / b["total"] * 100), 2) if b["total"] > 0 else 0)
            avg_durations.append(
                int(b["duration_sum"] / b["duration_count"]) if b["duration_count"] > 0 else 0
            )
        
        # Calculer la tendance (régression linéaire simple)
        trend_direction = "stable"
        if len(rates) >= 3:
            recent_avg = sum(rates[-3:]) / 3
            older_avg = sum(rates[:3]) / 3
            diff = recent_avg - older_avg
            if diff > 5:
                trend_direction = "improving"
            elif diff < -5:
                trend_direction = "declining"
        
        trends = {
            "period": period,
            "days": days,
            "start_date": start_date.isoformat() + "Z",
            "end_date": now.isoformat() + "Z",
            "labels": labels,
            "datasets": {
                "total": totals,
                "success": successes,
                "failed": failures,
                "success_rate": rates,
                "avg_duration": avg_durations
            },
            "summary": {
                "total_tests": sum(totals),
                "total_success": sum(successes),
                "avg_success_rate": round(sum(rates) / max(len(rates), 1), 2),
                "trend_direction": trend_direction,
                "peak_day": labels[totals.index(max(totals))] if totals and max(totals) > 0 else None,
                "best_rate_day": labels[rates.index(max(rates))] if rates and max(rates) > 0 else None
            }
        }
        
        self._set_cached(cache_key, trends)
        return trends
    
    # ==================== Stats by Card ====================
    
    def get_by_card(self, card_id: str) -> Dict[str, Any]:
        """
        Statistiques détaillées pour une carte spécifique.
        
        Args:
            card_id: ID de la carte
            
        Returns:
            Stats complètes de la carte
        """
        results = self._get_results()
        cards = self._get_cards()
        
        # Trouver la carte
        card_info = None
        for card in cards:
            if card.get("id") == card_id:
                card_info = card
                break
        
        # Filtrer les résultats
        card_results = [r for r in results if r.get("card_id") == card_id]
        
        if not card_results:
            return {
                "card_id": card_id,
                "card_info": card_info,
                "found": False,
                "total_tests": 0
            }
        
        # Statistiques
        total = len(card_results)
        success = sum(1 for r in card_results if is_success(r.get("status", "")))
        total_duration = sum(r.get("duration_ms", 0) for r in card_results)
        
        # Par site
        by_site = defaultdict(lambda: {"tests": 0, "success": 0})
        for r in card_results:
            site = r.get("site_name", r.get("site_config", "unknown"))
            by_site[site]["tests"] += 1
            if is_success(r.get("status", "")):
                by_site[site]["success"] += 1
        
        # Erreurs
        errors = defaultdict(int)
        for r in card_results:
            if r.get("status") != "success" and r.get("error_code"):
                errors[r["error_code"]] += 1
        
        # Timeline des tests
        timeline = []
        for r in sorted(card_results, key=lambda x: x.get("tested_at", ""), reverse=True)[:20]:
            timeline.append({
                "tested_at": r.get("tested_at"),
                "site": r.get("site_name", r.get("site_config")),
                "status": r.get("status"),
                "duration_ms": r.get("duration_ms", 0),
                "error_code": r.get("error_code")
            })
        
        # Sites working/not working
        sites_ok = [s for s, stats in by_site.items() if stats["success"] > 0]
        sites_ko = [s for s, stats in by_site.items() if stats["success"] == 0]
        
        return {
            "card_id": card_id,
            "card_info": card_info,
            "found": True,
            "total_tests": total,
            "success_count": success,
            "failed_count": total - success,
            "success_rate": round((success / total) * 100, 2),
            "avg_duration_ms": int(total_duration / total) if total > 0 else 0,
            "by_site": {
                site: {
                    **stats,
                    "success_rate": round((stats["success"] / stats["tests"]) * 100, 2)
                }
                for site, stats in by_site.items()
            },
            "sites_working": sites_ok,
            "sites_not_working": sites_ko,
            "errors": dict(errors),
            "top_error": max(errors.items(), key=lambda x: x[1])[0] if errors else None,
            "timeline": timeline,
            "first_test": min((r.get("tested_at") for r in card_results if r.get("tested_at")), default=None),
            "last_test": max((r.get("tested_at") for r in card_results if r.get("tested_at")), default=None)
        }
    
    # ==================== Stats by Site ====================
    
    def get_by_site(self, site_id: str) -> Dict[str, Any]:
        """
        Statistiques détaillées pour un site spécifique.
        
        Args:
            site_id: ID/nom du site
            
        Returns:
            Stats complètes du site
        """
        results = self._get_results()
        
        # Filtrer les résultats
        site_results = [
            r for r in results 
            if r.get("site_config") == site_id or r.get("site_name") == site_id
        ]
        
        if not site_results:
            return {
                "site_id": site_id,
                "found": False,
                "total_tests": 0
            }
        
        total = len(site_results)
        success = sum(1 for r in site_results if is_success(r.get("status", "")))
        total_duration = sum(r.get("duration_ms", 0) for r in site_results)
        
        # Par BIN
        by_bin = defaultdict(lambda: {"tests": 0, "success": 0})
        for r in site_results:
            bin6 = r.get("bin", str(r.get("card_number", ""))[:6])
            if bin6 and len(bin6) >= 6:
                by_bin[bin6[:6]]["tests"] += 1
                if is_success(r.get("status", "")):
                    by_bin[bin6[:6]]["success"] += 1
        
        # Erreurs
        errors = defaultdict(int)
        for r in site_results:
            if r.get("status") != "success" and r.get("error_code"):
                errors[r["error_code"]] += 1
        
        # Performance horaire
        hourly_perf = defaultdict(lambda: {"tests": 0, "success": 0})
        for r in site_results:
            ts_str = r.get("tested_at", r.get("timestamp", ""))
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    hour = ts.hour
                    hourly_perf[hour]["tests"] += 1
                    if is_success(r.get("status", "")):
                        hourly_perf[hour]["success"] += 1
                except (ValueError, TypeError):
                    pass
        
        # Meilleure/pire heure
        best_hour = None
        worst_hour = None
        if hourly_perf:
            valid_hours = [(h, s) for h, s in hourly_perf.items() if s["tests"] >= 3]
            if valid_hours:
                rates = [(h, s["success"]/s["tests"]) for h, s in valid_hours]
                best_hour = max(rates, key=lambda x: x[1])[0]
                worst_hour = min(rates, key=lambda x: x[1])[0]
        
        # Top BINs
        bin_rates = [
            (bin6, stats["success"] / stats["tests"] * 100)
            for bin6, stats in by_bin.items()
            if stats["tests"] >= 2
        ]
        bin_rates.sort(key=lambda x: x[1], reverse=True)
        
        return {
            "site_id": site_id,
            "found": True,
            "total_tests": total,
            "success_count": success,
            "failed_count": total - success,
            "success_rate": round((success / total) * 100, 2),
            "avg_duration_ms": int(total_duration / total) if total > 0 else 0,
            "unique_cards_tested": len(set(r.get("card_id") for r in site_results if r.get("card_id"))),
            "unique_bins_tested": len(by_bin),
            "by_bin": {
                bin6: {
                    **stats,
                    "success_rate": round((stats["success"] / stats["tests"]) * 100, 2)
                }
                for bin6, stats in list(by_bin.items())[:20]
            },
            "top_bins": bin_rates[:10],
            "worst_bins": bin_rates[-10:] if len(bin_rates) > 10 else [],
            "errors": dict(errors),
            "top_error": max(errors.items(), key=lambda x: x[1])[0] if errors else None,
            "hourly_performance": {
                h: {"tests": s["tests"], "success_rate": round(s["success"]/s["tests"]*100, 2)}
                for h, s in sorted(hourly_perf.items())
            },
            "best_hour": best_hour,
            "worst_hour": worst_hour
        }
    
    # ==================== Stats by BIN ====================
    
    def get_by_bin(self, bin_prefix: str) -> Dict[str, Any]:
        """
        Statistiques détaillées pour un BIN spécifique.
        
        Args:
            bin_prefix: Préfixe BIN (6-8 chiffres)
            
        Returns:
            Stats complètes du BIN
        """
        results = self._get_results()
        cards = self._get_cards()
        
        bin6 = bin_prefix[:6] if len(bin_prefix) >= 6 else bin_prefix
        
        # Cartes avec ce BIN
        bin_cards = [
            c for c in cards
            if str(c.get("number", ""))[:len(bin6)] == bin6
        ]
        
        # Résultats avec ce BIN
        bin_results = []
        for r in results:
            r_bin = r.get("bin", str(r.get("card_number", ""))[:6])
            if r_bin and r_bin[:len(bin6)] == bin6:
                bin_results.append(r)
        
        if not bin_results:
            return {
                "bin": bin6,
                "found": False,
                "total_cards": len(bin_cards),
                "total_tests": 0
            }
        
        total = len(bin_results)
        success = sum(1 for r in bin_results if is_success(r.get("status", "")))
        
        # Par site
        by_site = defaultdict(lambda: {"tests": 0, "success": 0})
        for r in bin_results:
            site = r.get("site_name", r.get("site_config", "unknown"))
            by_site[site]["tests"] += 1
            if is_success(r.get("status", "")):
                by_site[site]["success"] += 1
        
        # Erreurs
        errors = defaultdict(int)
        for r in bin_results:
            if r.get("status") != "success" and r.get("error_code"):
                errors[r["error_code"]] += 1
        
        # Détection du type/banque (basique)
        bin_info = {
            "network": "unknown",
            "type": "unknown",
            "level": "unknown"
        }
        
        first_digit = bin6[0] if bin6 else ""
        if first_digit == "4":
            bin_info["network"] = "Visa"
        elif first_digit == "5":
            bin_info["network"] = "Mastercard"
        elif first_digit == "3":
            bin_info["network"] = "Amex/Diners"
        elif first_digit == "6":
            bin_info["network"] = "Discover"
        
        # Sites recommandés (meilleurs taux)
        site_rates = [
            (site, stats["success"] / stats["tests"] * 100)
            for site, stats in by_site.items()
            if stats["tests"] >= 2
        ]
        site_rates.sort(key=lambda x: x[1], reverse=True)
        
        return {
            "bin": bin6,
            "found": True,
            "bin_info": bin_info,
            "total_cards": len(bin_cards),
            "total_tests": total,
            "success_count": success,
            "failed_count": total - success,
            "success_rate": round((success / total) * 100, 2),
            "by_site": {
                site: {
                    **stats,
                    "success_rate": round((stats["success"] / stats["tests"]) * 100, 2)
                }
                for site, stats in by_site.items()
            },
            "recommended_sites": [s[0] for s in site_rates[:5]],
            "avoid_sites": [s[0] for s in site_rates[-3:]] if len(site_rates) > 3 else [],
            "errors": dict(errors),
            "top_error": max(errors.items(), key=lambda x: x[1])[0] if errors else None
        }
    
    # ==================== Stats by PSP ====================
    
    def get_by_psp(self, psp_id: str) -> Dict[str, Any]:
        """
        Statistiques détaillées pour un PSP (Payment Service Provider).
        
        Args:
            psp_id: ID/nom du PSP (stripe, adyen, checkout, etc.)
            
        Returns:
            Stats complètes du PSP
        """
        results = self._get_results()
        
        # Filtrer par PSP
        psp_results = [
            r for r in results
            if r.get("psp", "").lower() == psp_id.lower() or
               r.get("gateway", "").lower() == psp_id.lower() or
               psp_id.lower() in r.get("site_config", "").lower()
        ]
        
        if not psp_results:
            return {
                "psp_id": psp_id,
                "found": False,
                "total_tests": 0
            }
        
        total = len(psp_results)
        success = sum(1 for r in psp_results if is_success(r.get("status", "")))
        
        # Par code d'erreur
        error_codes = defaultdict(int)
        decline_reasons = defaultdict(int)
        for r in psp_results:
            if r.get("status") != "success":
                if r.get("error_code"):
                    error_codes[r["error_code"]] += 1
                if r.get("decline_code"):
                    decline_reasons[r["decline_code"]] += 1
        
        # Par type de carte
        by_network = defaultdict(lambda: {"tests": 0, "success": 0})
        for r in psp_results:
            network = r.get("card_network", r.get("card_type", "unknown"))
            by_network[network]["tests"] += 1
            if is_success(r.get("status", "")):
                by_network[network]["success"] += 1
        
        # Response times
        durations = [r.get("duration_ms", 0) for r in psp_results if r.get("duration_ms", 0) > 0]
        
        return {
            "psp_id": psp_id,
            "found": True,
            "total_tests": total,
            "success_count": success,
            "failed_count": total - success,
            "success_rate": round((success / total) * 100, 2),
            "performance": {
                "avg_duration_ms": int(sum(durations) / len(durations)) if durations else 0,
                "min_duration_ms": min(durations) if durations else 0,
                "max_duration_ms": max(durations) if durations else 0,
                "p95_duration_ms": sorted(durations)[int(len(durations) * 0.95)] if len(durations) > 20 else 0
            },
            "by_network": {
                network: {
                    **stats,
                    "success_rate": round((stats["success"] / stats["tests"]) * 100, 2)
                }
                for network, stats in by_network.items()
            },
            "error_codes": dict(error_codes),
            "decline_reasons": dict(decline_reasons),
            "top_errors": sorted(error_codes.items(), key=lambda x: x[1], reverse=True)[:5]
        }
    
    # ==================== Heatmap ====================
    
    def get_heatmap(self, period: str = "week") -> Dict[str, Any]:
        """
        Génère une heatmap d'activité 7x24 (jours x heures).
        
        Args:
            period: "week", "month", "all"
            
        Returns:
            Données de heatmap avec matrices de tests et taux de succès
        """
        cache_key = f"heatmap_{period}"
        cached = self._get_cached(cache_key)
        if cached:
            return cached
        
        results = self._get_results()
        now = datetime.utcnow()
        
        # Filtrer par période
        if period == "week":
            start_date = now - timedelta(days=7)
        elif period == "month":
            start_date = now - timedelta(days=30)
        else:
            start_date = datetime.min
        
        # Initialiser la matrice 7x24 (jours x heures)
        # 0 = Lundi, 6 = Dimanche
        matrix_tests = [[0 for _ in range(24)] for _ in range(7)]
        matrix_success = [[0 for _ in range(24)] for _ in range(7)]
        
        for result in results:
            ts_str = result.get("tested_at", result.get("timestamp", ""))
            if not ts_str:
                continue
            
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                if ts < start_date:
                    continue
                
                day = ts.weekday()  # 0-6
                hour = ts.hour  # 0-23
                
                matrix_tests[day][hour] += 1
                if is_success(result.get("status", "")):
                    matrix_success[day][hour] += 1
                    
            except (ValueError, TypeError):
                pass
        
        # Calculer les taux de succès
        matrix_rates = []
        for day in range(7):
            row = []
            for hour in range(24):
                tests = matrix_tests[day][hour]
                success = matrix_success[day][hour]
                rate = round((success / tests) * 100, 1) if tests > 0 else None
                row.append(rate)
            matrix_rates.append(row)
        
        # Identifier les meilleurs/pires créneaux
        slots = []
        for day in range(7):
            for hour in range(24):
                if matrix_tests[day][hour] >= 3:  # Minimum 3 tests
                    slots.append({
                        "day": day,
                        "hour": hour,
                        "tests": matrix_tests[day][hour],
                        "success": matrix_success[day][hour],
                        "rate": matrix_rates[day][hour]
                    })
        
        slots.sort(key=lambda x: x["rate"] or 0, reverse=True)
        
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        
        heatmap = {
            "period": period,
            "start_date": start_date.isoformat() + "Z" if start_date != datetime.min else None,
            "end_date": now.isoformat() + "Z",
            "days": day_names,
            "hours": list(range(24)),
            "matrix": {
                "tests": matrix_tests,
                "success": matrix_success,
                "rates": matrix_rates
            },
            "best_slots": slots[:5],
            "worst_slots": slots[-5:] if len(slots) > 5 else [],
            "summary": {
                "total_tests": sum(sum(row) for row in matrix_tests),
                "busiest_day": day_names[max(range(7), key=lambda d: sum(matrix_tests[d]))],
                "busiest_hour": max(range(24), key=lambda h: sum(matrix_tests[d][h] for d in range(7)))
            }
        }
        
        self._set_cached(cache_key, heatmap)
        return heatmap
    
    # ==================== Geographic Stats ====================
    
    def get_geographic(self) -> Dict[str, Any]:
        """
        Statistiques géographiques basées sur les BINs et IPs.
        
        Returns:
            Stats par pays/région
        """
        cached = self._get_cached("geographic")
        if cached:
            return cached
        
        results = self._get_results()
        cards = self._get_cards()
        
        # Stats par pays (basé sur les cartes)
        by_country = defaultdict(lambda: {
            "cards": 0, 
            "tests": 0, 
            "success": 0,
            "bins": set()
        })
        
        # Index des pays par carte
        card_countries = {}
        for card in cards:
            country = card.get("country", card.get("bin_country", "unknown"))
            card_id = card.get("id")
            if card_id:
                card_countries[card_id] = country
            by_country[country]["cards"] += 1
            
            bin6 = str(card.get("number", ""))[:6]
            if len(bin6) >= 6:
                by_country[country]["bins"].add(bin6)
        
        # Stats depuis les résultats
        for result in results:
            card_id = result.get("card_id")
            country = result.get("country", card_countries.get(card_id, "unknown"))
            
            by_country[country]["tests"] += 1
            if is_success(result.get("status", "")):
                by_country[country]["success"] += 1
        
        # Convertir les sets en counts
        country_stats = []
        for country, stats in by_country.items():
            if country == "unknown" and stats["tests"] == 0:
                continue
            country_stats.append({
                "country": country,
                "cards": stats["cards"],
                "unique_bins": len(stats["bins"]),
                "tests": stats["tests"],
                "success": stats["success"],
                "failed": stats["tests"] - stats["success"],
                "success_rate": round((stats["success"] / stats["tests"]) * 100, 2) if stats["tests"] > 0 else 0
            })
        
        # Trier par nombre de tests
        country_stats.sort(key=lambda x: x["tests"], reverse=True)
        
        # Top pays par taux de succès (min 5 tests)
        success_ranked = [
            c for c in country_stats if c["tests"] >= 5
        ]
        success_ranked.sort(key=lambda x: x["success_rate"], reverse=True)
        
        geographic = {
            "by_country": country_stats,
            "top_countries_by_volume": country_stats[:10],
            "top_countries_by_success": success_ranked[:10],
            "worst_countries": success_ranked[-5:] if len(success_ranked) > 5 else [],
            "summary": {
                "total_countries": len([c for c in country_stats if c["tests"] > 0]),
                "total_tests": sum(c["tests"] for c in country_stats),
                "most_tested_country": country_stats[0]["country"] if country_stats else None
            }
        }
        
        self._set_cached("geographic", geographic)
        return geographic
    
    # ==================== Combined Analysis ====================
    
    def get_full_analytics(self) -> Dict[str, Any]:
        """
        Retourne l'analyse complète combinée.
        
        Returns:
            Toutes les analytics en un seul objet
        """
        return {
            "overview": self.get_overview(),
            "trends": {
                "daily": self.get_trends("daily", 7),
                "weekly": self.get_trends("weekly", 28),
                "monthly": self.get_trends("monthly", 90)
            },
            "heatmap": self.get_heatmap("month"),
            "geographic": self.get_geographic(),
            "generated_at": datetime.utcnow().isoformat() + "Z"
        }


# Export
__all__ = ['AnalyticsEngine']
