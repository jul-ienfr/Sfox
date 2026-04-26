"""
Report Generator - Génération de rapports
==========================================

Génère des rapports détaillés:
- Rapports quotidiens/hebdomadaires/mensuels
- Export CSV, JSON, PDF
- Templates personnalisables
"""

import logging
import csv
import json
from io import StringIO, BytesIO
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
from ..constants import is_success

logger = logging.getLogger("addon-card-checker.analytics.report_generator")


class ReportGenerator:
    """Générateur de rapports pour Card Checker."""
    
    def __init__(
        self, 
        data_dir: Path, 
        analytics_engine=None,
        metrics_calculator=None,
        forecaster=None
    ):
        """
        Initialize report generator.
        
        Args:
            data_dir: Répertoire des données
            analytics_engine: Instance d'AnalyticsEngine
            metrics_calculator: Instance de MetricsCalculator
            forecaster: Instance de Forecaster
        """
        self.data_dir = Path(data_dir)
        self.reports_dir = self.data_dir / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        self.analytics = analytics_engine
        self.metrics = metrics_calculator
        self.forecaster = forecaster
        
        # Templates
        self._templates: Dict[str, Dict[str, Any]] = {
            "daily": {
                "sections": ["overview", "trends", "top_cards", "top_sites", "errors"],
                "include_predictions": True
            },
            "weekly": {
                "sections": ["overview", "trends", "comparison", "by_day", "top_performers", "recommendations"],
                "include_predictions": True
            },
            "monthly": {
                "sections": ["overview", "trends", "comparison", "heatmap", "geographic", "roi", "full_analysis"],
                "include_predictions": False
            }
        }
    
    def _get_results(self) -> List[Dict[str, Any]]:
        """Récupère tous les résultats."""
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
        cards_file = self.data_dir / "card_checker_cards.json"
        if cards_file.exists():
            try:
                with open(cards_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return data.get("cards", []) if isinstance(data, dict) else data
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return []
    
    def _filter_by_period(
        self, 
        results: List[Dict[str, Any]], 
        start: datetime, 
        end: datetime
    ) -> List[Dict[str, Any]]:
        """Filtre les résultats par période."""
        filtered = []
        for r in results:
            ts_str = r.get("tested_at", r.get("timestamp", ""))
            if not ts_str:
                continue
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
                if start <= ts <= end:
                    filtered.append(r)
            except (ValueError, TypeError):
                pass
        return filtered
    
    # ==================== Daily Report ====================
    
    def generate_daily(self, date: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Génère un rapport quotidien.
        
        Args:
            date: Date du rapport (défaut: aujourd'hui)
            
        Returns:
            Rapport complet
        """
        if date is None:
            date = datetime.utcnow()
        
        start = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1) - timedelta(seconds=1)
        
        results = self._get_results()
        cards = self._get_cards()
        day_results = self._filter_by_period(results, start, end)
        
        # Statistiques de base
        total = len(day_results)
        success = sum(1 for r in day_results if is_success(r.get("status", "")))
        failed = total - success
        
        # Par heure
        hourly = {}
        for hour in range(24):
            hour_results = [
                r for r in day_results
                if self._get_hour(r) == hour
            ]
            hourly[f"{hour:02d}:00"] = {
                "tests": len(hour_results),
                "success": sum(1 for r in hour_results if is_success(r.get("status", ""))),
                "success_rate": round(
                    sum(1 for r in hour_results if is_success(r.get("status", ""))) / len(hour_results) * 100, 2
                ) if hour_results else 0
            }
        
        # Top sites
        site_stats = self._aggregate_by_field(day_results, "site_name", "site_config")
        top_sites = sorted(site_stats.items(), key=lambda x: x[1]["success_rate"], reverse=True)[:5]
        
        # Top erreurs
        error_counts = {}
        for r in day_results:
            if r.get("status") != "success" and r.get("error_code"):
                error_counts[r["error_code"]] = error_counts.get(r["error_code"], 0) + 1
        top_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[:5]
        
        # Comparaison avec hier
        yesterday_start = start - timedelta(days=1)
        yesterday_end = end - timedelta(days=1)
        yesterday_results = self._filter_by_period(results, yesterday_start, yesterday_end)
        
        yesterday_total = len(yesterday_results)
        yesterday_success = sum(1 for r in yesterday_results if is_success(r.get("status", "")))
        
        comparison = {
            "tests_change": total - yesterday_total,
            "tests_change_pct": round(((total - yesterday_total) / yesterday_total * 100), 2) if yesterday_total > 0 else 0,
            "success_rate_change": round(
                (success / total * 100 if total > 0 else 0) - 
                (yesterday_success / yesterday_total * 100 if yesterday_total > 0 else 0), 2
            )
        }
        
        # Prédiction pour demain
        prediction = None
        if self.forecaster:
            prediction = self.forecaster.predict_next_day()
        
        report = {
            "type": "daily",
            "date": date.strftime("%Y-%m-%d"),
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "period": {
                "start": start.isoformat() + "Z",
                "end": end.isoformat() + "Z"
            },
            "summary": {
                "total_tests": total,
                "success_count": success,
                "failed_count": failed,
                "success_rate": round((success / total * 100), 2) if total > 0 else 0,
                "unique_cards_tested": len(set(r.get("card_id") for r in day_results if r.get("card_id"))),
                "unique_sites_used": len(site_stats)
            },
            "comparison_vs_yesterday": comparison,
            "hourly_breakdown": hourly,
            "top_sites": [
                {"site": s[0], **s[1]} for s in top_sites
            ],
            "top_errors": [
                {"error_code": e[0], "count": e[1]} for e in top_errors
            ],
            "prediction_tomorrow": prediction
        }
        
        return report
    
    def _get_hour(self, result: Dict[str, Any]) -> int:
        """Extrait l'heure d'un résultat."""
        ts_str = result.get("tested_at", result.get("timestamp", ""))
        if ts_str:
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                return ts.hour
            except (ValueError, TypeError):
                pass
        return -1
    
    def _aggregate_by_field(
        self, 
        results: List[Dict[str, Any]], 
        *fields: str
    ) -> Dict[str, Dict[str, Any]]:
        """Agrège les résultats par champ."""
        stats = {}
        for r in results:
            key = None
            for field in fields:
                if r.get(field):
                    key = r[field]
                    break
            if not key:
                key = "unknown"
            
            if key not in stats:
                stats[key] = {"tests": 0, "success": 0}
            
            stats[key]["tests"] += 1
            if is_success(r.get("status", "")):
                stats[key]["success"] += 1
        
        # Calculer les taux
        for key in stats:
            s = stats[key]
            s["success_rate"] = round((s["success"] / s["tests"] * 100), 2) if s["tests"] > 0 else 0
        
        return stats
    
    # ==================== Weekly Report ====================
    
    def generate_weekly(self, week_start: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Génère un rapport hebdomadaire.
        
        Args:
            week_start: Début de la semaine (défaut: 7 derniers jours)
            
        Returns:
            Rapport complet
        """
        if week_start is None:
            week_start = datetime.utcnow() - timedelta(days=7)
        
        start = week_start.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=7)
        
        results = self._get_results()
        cards = self._get_cards()
        week_results = self._filter_by_period(results, start, end)
        
        total = len(week_results)
        success = sum(1 for r in week_results if is_success(r.get("status", "")))
        
        # Par jour
        daily_breakdown = {}
        for i in range(7):
            day = start + timedelta(days=i)
            day_end = day + timedelta(days=1)
            day_results = self._filter_by_period(week_results, day, day_end)
            
            day_total = len(day_results)
            day_success = sum(1 for r in day_results if is_success(r.get("status", "")))
            
            daily_breakdown[day.strftime("%Y-%m-%d")] = {
                "day_name": day.strftime("%A"),
                "tests": day_total,
                "success": day_success,
                "failed": day_total - day_success,
                "success_rate": round((day_success / day_total * 100), 2) if day_total > 0 else 0
            }
        
        # Comparaison avec semaine précédente
        prev_start = start - timedelta(days=7)
        prev_end = start
        prev_results = self._filter_by_period(results, prev_start, prev_end)
        
        prev_total = len(prev_results)
        prev_success = sum(1 for r in prev_results if is_success(r.get("status", "")))
        
        comparison = {
            "tests_change": total - prev_total,
            "tests_change_pct": round(((total - prev_total) / prev_total * 100), 2) if prev_total > 0 else 0,
            "success_change": success - prev_success,
            "success_rate_change": round(
                (success / total * 100 if total > 0 else 0) - 
                (prev_success / prev_total * 100 if prev_total > 0 else 0), 2
            )
        }
        
        # Top performers
        site_stats = self._aggregate_by_field(week_results, "site_name", "site_config")
        top_sites = sorted(
            [(k, v) for k, v in site_stats.items() if v["tests"] >= 5],
            key=lambda x: x[1]["success_rate"],
            reverse=True
        )[:10]
        
        # Cartes les plus testées
        card_stats = self._aggregate_by_field(week_results, "card_id")
        top_cards = sorted(card_stats.items(), key=lambda x: x[1]["tests"], reverse=True)[:10]
        
        # BINs performance
        bin_stats = {}
        for r in week_results:
            bin6 = str(r.get("bin", r.get("card_number", "")))[:6]
            if len(bin6) >= 6:
                if bin6 not in bin_stats:
                    bin_stats[bin6] = {"tests": 0, "success": 0}
                bin_stats[bin6]["tests"] += 1
                if is_success(r.get("status", "")):
                    bin_stats[bin6]["success"] += 1
        
        for bin6 in bin_stats:
            s = bin_stats[bin6]
            s["success_rate"] = round((s["success"] / s["tests"] * 100), 2) if s["tests"] > 0 else 0
        
        top_bins = sorted(
            [(k, v) for k, v in bin_stats.items() if v["tests"] >= 3],
            key=lambda x: x[1]["success_rate"],
            reverse=True
        )[:10]
        
        # Recommandations
        recommendations = self._generate_recommendations(week_results, site_stats, bin_stats)
        
        # Prédiction semaine suivante
        prediction = None
        if self.forecaster:
            prediction = self.forecaster.predict_next_week()
        
        report = {
            "type": "weekly",
            "week_number": start.isocalendar()[1],
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "period": {
                "start": start.isoformat() + "Z",
                "end": end.isoformat() + "Z"
            },
            "summary": {
                "total_tests": total,
                "success_count": success,
                "failed_count": total - success,
                "success_rate": round((success / total * 100), 2) if total > 0 else 0,
                "daily_avg_tests": round(total / 7, 1),
                "unique_cards": len(set(r.get("card_id") for r in week_results if r.get("card_id"))),
                "unique_sites": len(site_stats),
                "unique_bins": len(bin_stats)
            },
            "comparison_vs_last_week": comparison,
            "daily_breakdown": daily_breakdown,
            "top_sites": [{"site": s[0], **s[1]} for s in top_sites],
            "top_cards": [{"card_id": c[0], **c[1]} for c in top_cards],
            "top_bins": [{"bin": b[0], **b[1]} for b in top_bins],
            "recommendations": recommendations,
            "prediction_next_week": prediction
        }
        
        return report
    
    def _generate_recommendations(
        self, 
        results: List[Dict[str, Any]],
        site_stats: Dict[str, Any],
        bin_stats: Dict[str, Any]
    ) -> List[str]:
        """Génère des recommandations basées sur les données."""
        recommendations = []
        
        # Taux de succès global
        total = len(results)
        if total > 0:
            success_rate = sum(1 for r in results if is_success(r.get("status", ""))) / total * 100
            
            if success_rate < 20:
                recommendations.append(
                    f"⚠️ Low success rate ({success_rate:.1f}%). Review card quality and site compatibility."
                )
            elif success_rate > 50:
                recommendations.append(
                    f"✅ Good success rate ({success_rate:.1f}%). Consider scaling up testing volume."
                )
        
        # Sites à éviter
        bad_sites = [
            (site, stats) for site, stats in site_stats.items()
            if stats["tests"] >= 10 and stats["success_rate"] < 10
        ]
        if bad_sites:
            recommendations.append(
                f"🚫 Consider avoiding: {', '.join(s[0] for s in bad_sites[:3])} (very low success rates)"
            )
        
        # Sites recommandés
        good_sites = [
            (site, stats) for site, stats in site_stats.items()
            if stats["tests"] >= 10 and stats["success_rate"] > 40
        ]
        if good_sites:
            recommendations.append(
                f"⭐ Best performing sites: {', '.join(s[0] for s in good_sites[:3])}"
            )
        
        # BINs performants
        good_bins = [
            (bin6, stats) for bin6, stats in bin_stats.items()
            if stats["tests"] >= 5 and stats["success_rate"] > 50
        ]
        if good_bins:
            recommendations.append(
                f"💳 Top BINs: {', '.join(b[0] for b in good_bins[:3])} - prioritize these"
            )
        
        return recommendations
    
    # ==================== Monthly Report ====================
    
    def generate_monthly(self, month: Optional[datetime] = None) -> Dict[str, Any]:
        """
        Génère un rapport mensuel.
        
        Args:
            month: Mois du rapport (défaut: mois en cours)
            
        Returns:
            Rapport complet
        """
        if month is None:
            month = datetime.utcnow()
        
        start = month.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        # Trouver le dernier jour du mois
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)
        
        results = self._get_results()
        cards = self._get_cards()
        month_results = self._filter_by_period(results, start, end)
        
        total = len(month_results)
        success = sum(1 for r in month_results if is_success(r.get("status", "")))
        
        # Par semaine
        weekly_breakdown = {}
        current = start
        week_num = 1
        while current < end:
            week_end = min(current + timedelta(days=7), end)
            week_results = self._filter_by_period(month_results, current, week_end)
            
            week_total = len(week_results)
            week_success = sum(1 for r in week_results if is_success(r.get("status", "")))
            
            weekly_breakdown[f"Week {week_num}"] = {
                "start": current.strftime("%Y-%m-%d"),
                "end": week_end.strftime("%Y-%m-%d"),
                "tests": week_total,
                "success": week_success,
                "success_rate": round((week_success / week_total * 100), 2) if week_total > 0 else 0
            }
            
            current = week_end
            week_num += 1
        
        # Heatmap (aggregated)
        heatmap = self._generate_heatmap(month_results)
        
        # Geographic breakdown
        geographic = self._generate_geographic(month_results, cards)
        
        # ROI si metrics disponible
        roi = None
        if self.metrics:
            roi = self.metrics.calculate_roi({"days": 30})
        
        # Comparaison avec mois précédent
        prev_start = (start - timedelta(days=1)).replace(day=1)
        prev_end = start
        prev_results = self._filter_by_period(results, prev_start, prev_end)
        
        prev_total = len(prev_results)
        prev_success = sum(1 for r in prev_results if is_success(r.get("status", "")))
        
        comparison = {
            "tests_change": total - prev_total,
            "tests_change_pct": round(((total - prev_total) / prev_total * 100), 2) if prev_total > 0 else 0,
            "success_rate_change": round(
                (success / total * 100 if total > 0 else 0) - 
                (prev_success / prev_total * 100 if prev_total > 0 else 0), 2
            )
        }
        
        # Stats détaillées par site
        site_stats = self._aggregate_by_field(month_results, "site_name", "site_config")
        
        # Stats par type d'erreur
        error_stats = {}
        for r in month_results:
            if r.get("status") != "success":
                error = r.get("error_code", "unknown")
                category = r.get("error_category", "other")
                
                if category not in error_stats:
                    error_stats[category] = {"count": 0, "errors": {}}
                error_stats[category]["count"] += 1
                error_stats[category]["errors"][error] = error_stats[category]["errors"].get(error, 0) + 1
        
        report = {
            "type": "monthly",
            "month": start.strftime("%Y-%m"),
            "month_name": start.strftime("%B %Y"),
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "period": {
                "start": start.isoformat() + "Z",
                "end": end.isoformat() + "Z",
                "days": (end - start).days
            },
            "summary": {
                "total_tests": total,
                "success_count": success,
                "failed_count": total - success,
                "success_rate": round((success / total * 100), 2) if total > 0 else 0,
                "daily_avg_tests": round(total / max((end - start).days, 1), 1),
                "unique_cards": len(set(r.get("card_id") for r in month_results if r.get("card_id"))),
                "unique_sites": len(site_stats)
            },
            "comparison_vs_last_month": comparison,
            "weekly_breakdown": weekly_breakdown,
            "heatmap": heatmap,
            "geographic": geographic,
            "site_performance": {
                site: {**stats}
                for site, stats in sorted(site_stats.items(), key=lambda x: x[1]["tests"], reverse=True)[:20]
            },
            "error_analysis": error_stats,
            "roi": roi
        }
        
        return report
    
    def _generate_heatmap(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Génère les données de heatmap."""
        matrix = [[0 for _ in range(24)] for _ in range(7)]
        success_matrix = [[0 for _ in range(24)] for _ in range(7)]
        
        for r in results:
            ts_str = r.get("tested_at", r.get("timestamp", ""))
            if ts_str:
                try:
                    ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                    dow = ts.weekday()
                    hour = ts.hour
                    matrix[dow][hour] += 1
                    if is_success(r.get("status", "")):
                        success_matrix[dow][hour] += 1
                except (ValueError, TypeError):
                    pass
        
        # Calculer les taux
        rate_matrix = []
        for dow in range(7):
            row = []
            for hour in range(24):
                if matrix[dow][hour] > 0:
                    rate = round(success_matrix[dow][hour] / matrix[dow][hour] * 100, 1)
                else:
                    rate = None
                row.append(rate)
            rate_matrix.append(row)
        
        return {
            "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
            "hours": list(range(24)),
            "tests": matrix,
            "success": success_matrix,
            "rates": rate_matrix
        }
    
    def _generate_geographic(
        self, 
        results: List[Dict[str, Any]], 
        cards: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Génère les statistiques géographiques."""
        by_country = {}
        
        # Index des pays par carte
        card_countries = {}
        for card in cards:
            card_id = card.get("id")
            country = card.get("country", card.get("bin_country", "unknown"))
            if card_id:
                card_countries[card_id] = country
        
        for r in results:
            country = r.get("country", card_countries.get(r.get("card_id"), "unknown"))
            
            if country not in by_country:
                by_country[country] = {"tests": 0, "success": 0}
            
            by_country[country]["tests"] += 1
            if is_success(r.get("status", "")):
                by_country[country]["success"] += 1
        
        # Calculer les taux
        for country in by_country:
            s = by_country[country]
            s["success_rate"] = round((s["success"] / s["tests"] * 100), 2) if s["tests"] > 0 else 0
        
        return {
            "by_country": by_country,
            "top_countries": sorted(
                by_country.items(), 
                key=lambda x: x[1]["tests"], 
                reverse=True
            )[:10]
        }
    
    # ==================== Export Functions ====================
    
    def export_csv(
        self, 
        report: Dict[str, Any], 
        filename: Optional[str] = None
    ) -> Union[str, Path]:
        """
        Exporte un rapport en CSV.
        
        Args:
            report: Rapport à exporter
            filename: Nom du fichier (optionnel)
            
        Returns:
            Contenu CSV ou chemin du fichier
        """
        output = StringIO()
        
        report_type = report.get("type", "report")
        
        # Header info
        output.write(f"# {report_type.title()} Report\n")
        output.write(f"# Generated: {report.get('generated_at', '')}\n")
        output.write(f"# Period: {report.get('period', {}).get('start', '')} to {report.get('period', {}).get('end', '')}\n")
        output.write("\n")
        
        # Summary
        summary = report.get("summary", {})
        output.write("# Summary\n")
        writer = csv.writer(output)
        writer.writerow(["Metric", "Value"])
        for key, value in summary.items():
            writer.writerow([key, value])
        output.write("\n")
        
        # Daily/Weekly breakdown if available
        if "daily_breakdown" in report:
            output.write("# Daily Breakdown\n")
            breakdown = report["daily_breakdown"]
            if breakdown:
                first_key = list(breakdown.keys())[0]
                headers = ["Date"] + list(breakdown[first_key].keys())
                writer.writerow(headers)
                for date, data in breakdown.items():
                    writer.writerow([date] + list(data.values()))
            output.write("\n")
        
        if "weekly_breakdown" in report:
            output.write("# Weekly Breakdown\n")
            breakdown = report["weekly_breakdown"]
            if breakdown:
                first_key = list(breakdown.keys())[0]
                headers = ["Week"] + list(breakdown[first_key].keys())
                writer.writerow(headers)
                for week, data in breakdown.items():
                    writer.writerow([week] + list(data.values()))
            output.write("\n")
        
        # Top sites
        if "top_sites" in report:
            output.write("# Top Sites\n")
            sites = report["top_sites"]
            if sites:
                headers = list(sites[0].keys())
                writer.writerow(headers)
                for site in sites:
                    writer.writerow(list(site.values()))
            output.write("\n")
        
        csv_content = output.getvalue()
        
        if filename:
            filepath = self.reports_dir / filename
            with open(filepath, 'w', encoding='utf-8', newline='') as f:
                f.write(csv_content)
            return filepath
        
        return csv_content
    
    def export_json(
        self, 
        report: Dict[str, Any], 
        filename: Optional[str] = None,
        pretty: bool = True
    ) -> Union[str, Path]:
        """
        Exporte un rapport en JSON.
        
        Args:
            report: Rapport à exporter
            filename: Nom du fichier (optionnel)
            pretty: Formater le JSON
            
        Returns:
            Contenu JSON ou chemin du fichier
        """
        indent = 2 if pretty else None
        json_content = json.dumps(report, indent=indent, ensure_ascii=False, default=str)
        
        if filename:
            filepath = self.reports_dir / filename
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(json_content)
            return filepath
        
        return json_content
    
    def export_pdf(
        self, 
        report: Dict[str, Any], 
        filename: Optional[str] = None
    ) -> Union[bytes, Path]:
        """
        Exporte un rapport en PDF (format simplifié sans dépendance).
        
        Note: Pour un vrai PDF, installez reportlab ou weasyprint.
        Cette version génère un HTML formaté qui peut être imprimé en PDF.
        
        Args:
            report: Rapport à exporter
            filename: Nom du fichier (optionnel)
            
        Returns:
            Contenu HTML (pour impression PDF) ou chemin du fichier
        """
        report_type = report.get("type", "report").title()
        period = report.get("period", {})
        summary = report.get("summary", {})
        
        html = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>{report_type} Report</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        h1 {{ color: #333; border-bottom: 2px solid #333; }}
        h2 {{ color: #555; margin-top: 30px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
        th {{ background-color: #f5f5f5; }}
        .summary-box {{ background: #f9f9f9; padding: 20px; border-radius: 8px; margin: 20px 0; }}
        .metric {{ display: inline-block; margin: 10px 20px; text-align: center; }}
        .metric-value {{ font-size: 24px; font-weight: bold; color: #333; }}
        .metric-label {{ font-size: 12px; color: #666; }}
        .success {{ color: #28a745; }}
        .warning {{ color: #ffc107; }}
        .danger {{ color: #dc3545; }}
        @media print {{ body {{ margin: 20px; }} }}
    </style>
</head>
<body>
    <h1>📊 {report_type} Report</h1>
    <p><strong>Period:</strong> {period.get('start', 'N/A')} to {period.get('end', 'N/A')}</p>
    <p><strong>Generated:</strong> {report.get('generated_at', 'N/A')}</p>
    
    <div class="summary-box">
        <h2>Summary</h2>
        <div class="metric">
            <div class="metric-value">{summary.get('total_tests', 0)}</div>
            <div class="metric-label">Total Tests</div>
        </div>
        <div class="metric">
            <div class="metric-value success">{summary.get('success_count', 0)}</div>
            <div class="metric-label">Successes</div>
        </div>
        <div class="metric">
            <div class="metric-value danger">{summary.get('failed_count', 0)}</div>
            <div class="metric-label">Failures</div>
        </div>
        <div class="metric">
            <div class="metric-value">{summary.get('success_rate', 0)}%</div>
            <div class="metric-label">Success Rate</div>
        </div>
    </div>
"""
        
        # Ajouter les sections selon le type de rapport
        if "daily_breakdown" in report:
            html += "<h2>Daily Breakdown</h2><table><tr><th>Date</th><th>Tests</th><th>Success</th><th>Rate</th></tr>"
            for date, data in report["daily_breakdown"].items():
                html += f"<tr><td>{date}</td><td>{data.get('tests', 0)}</td><td>{data.get('success', 0)}</td><td>{data.get('success_rate', 0)}%</td></tr>"
            html += "</table>"
        
        if "top_sites" in report and report["top_sites"]:
            html += "<h2>Top Performing Sites</h2><table><tr><th>Site</th><th>Tests</th><th>Success Rate</th></tr>"
            for site in report["top_sites"][:10]:
                html += f"<tr><td>{site.get('site', 'N/A')}</td><td>{site.get('tests', 0)}</td><td>{site.get('success_rate', 0)}%</td></tr>"
            html += "</table>"
        
        if "recommendations" in report:
            html += "<h2>Recommendations</h2><ul>"
            for rec in report["recommendations"]:
                html += f"<li>{rec}</li>"
            html += "</ul>"
        
        html += """
    <footer style="margin-top: 50px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; font-size: 12px;">
        Generated by Card Checker Analytics
    </footer>
</body>
</html>
"""
        
        if filename:
            # Sauvegarder en HTML (peut être ouvert et imprimé en PDF)
            html_filename = filename.replace('.pdf', '.html')
            filepath = self.reports_dir / html_filename
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html)
            return filepath
        
        return html.encode('utf-8')
    
    # ==================== Utility ====================
    
    def generate_and_save(
        self, 
        report_type: str,
        date: Optional[datetime] = None,
        formats: List[str] = None
    ) -> Dict[str, Any]:
        """
        Génère et sauvegarde un rapport dans plusieurs formats.
        
        Args:
            report_type: "daily", "weekly", "monthly"
            date: Date de référence
            formats: Formats de sortie ["json", "csv", "pdf"]
            
        Returns:
            Info sur les fichiers générés
        """
        if formats is None:
            formats = ["json"]
        
        # Générer le rapport
        if report_type == "daily":
            report = self.generate_daily(date)
        elif report_type == "weekly":
            report = self.generate_weekly(date)
        elif report_type == "monthly":
            report = self.generate_monthly(date)
        else:
            return {"error": f"Unknown report type: {report_type}"}
        
        # Générer le nom de base
        date_str = (date or datetime.utcnow()).strftime("%Y-%m-%d")
        base_name = f"report_{report_type}_{date_str}"
        
        # Exporter dans chaque format
        files = {}
        
        if "json" in formats:
            files["json"] = str(self.export_json(report, f"{base_name}.json"))
        
        if "csv" in formats:
            files["csv"] = str(self.export_csv(report, f"{base_name}.csv"))
        
        if "pdf" in formats:
            files["pdf"] = str(self.export_pdf(report, f"{base_name}.pdf"))
        
        return {
            "report_type": report_type,
            "date": date_str,
            "files": files,
            "report": report
        }


# Export
__all__ = ['ReportGenerator']
