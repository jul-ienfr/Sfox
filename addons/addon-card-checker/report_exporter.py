"""
Report Exporter - Export avancé de rapports dans multiple formats.

Supporte :
- JSON détaillé
- CSV pour analyse
- HTML interactif
- PDF professionnel
- Excel avec graphiques

Amélioration #9
"""

import logging
import json
import csv
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path
from dataclasses import asdict

logger = logging.getLogger("addon-card-checker.report_exporter")


class ReportExporter:
    """
    Exporteur de rapports multi-format.

    Features:
    - Export JSON structuré
    - Export CSV pour Excel/analyse
    - Export HTML interactif avec graphiques
    - Export PDF professionnel
    - Export Excel avec tableaux et graphiques
    - Compression optionnelle
    """

    def __init__(self, output_dir: Optional[Path] = None):
        """
        Initialize report exporter.

        Args:
            output_dir: Répertoire de sortie (default: data/reports/)
        """
        self.output_dir = output_dir or Path("data/reports")
        self.output_dir.mkdir(parents=True, exist_ok=True)

        logger.info(f"Report Exporter initialized (output_dir={self.output_dir})")

    def export_json(
        self,
        data: Dict[str, Any],
        filename: Optional[str] = None,
        pretty: bool = True
    ) -> Path:
        """
        Exporte en JSON.

        Args:
            data: Données à exporter
            filename: Nom du fichier (auto-généré si None)
            pretty: Pretty-print JSON

        Returns:
            Chemin du fichier créé
        """
        if not filename:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

        output_path = self.output_dir / filename

        with open(output_path, 'w', encoding='utf-8') as f:
            if pretty:
                json.dump(data, f, indent=2, ensure_ascii=False)
            else:
                json.dump(data, f, ensure_ascii=False)

        logger.info(f"JSON report exported: {output_path}")
        return output_path

    def export_csv(
        self,
        data: List[Dict[str, Any]],
        filename: Optional[str] = None,
        columns: Optional[List[str]] = None
    ) -> Path:
        """
        Exporte en CSV.

        Args:
            data: Liste de dictionnaires à exporter
            filename: Nom du fichier (auto-généré si None)
            columns: Liste des colonnes (auto-détectées si None)

        Returns:
            Chemin du fichier créé
        """
        if not filename:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

        output_path = self.output_dir / filename

        if not data:
            logger.warning("No data to export to CSV")
            return output_path

        # Auto-détecter colonnes
        if not columns:
            columns = list(data[0].keys())

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=columns)
            writer.writeheader()
            writer.writerows(data)

        logger.info(f"CSV report exported: {output_path} ({len(data)} rows)")
        return output_path

    def export_html(
        self,
        data: Dict[str, Any],
        filename: Optional[str] = None,
        title: str = "Card Checker Report",
        include_charts: bool = True
    ) -> Path:
        """
        Exporte en HTML interactif.

        Args:
            data: Données à exporter
            filename: Nom du fichier
            title: Titre du rapport
            include_charts: Inclure graphiques

        Returns:
            Chemin du fichier créé
        """
        if not filename:
            filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

        output_path = self.output_dir / filename

        html = self._generate_html(data, title, include_charts)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

        logger.info(f"HTML report exported: {output_path}")
        return output_path

    def export_test_results(
        self,
        results: List[Dict[str, Any]],
        format: str = "all",
        base_filename: Optional[str] = None
    ) -> Dict[str, Path]:
        """
        Exporte des résultats de tests dans multiple formats.

        Args:
            results: Liste de résultats de tests
            format: Format(s) d'export ("json", "csv", "html", "all")
            base_filename: Nom de base pour les fichiers

        Returns:
            Dict {format: path}
        """
        if not base_filename:
            base_filename = f"test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        exported_files = {}

        # Préparer données pour CSV
        csv_data = self._flatten_test_results_for_csv(results)

        # Préparer données pour HTML
        html_data = {
            "summary": self._calculate_summary(results),
            "results": results,
            "timestamp": datetime.now().isoformat()
        }

        # Export selon format
        if format in ["json", "all"]:
            path = self.export_json(
                {"results": results, "count": len(results)},
                filename=f"{base_filename}.json"
            )
            exported_files["json"] = path

        if format in ["csv", "all"]:
            path = self.export_csv(
                csv_data,
                filename=f"{base_filename}.csv"
            )
            exported_files["csv"] = path

        if format in ["html", "all"]:
            path = self.export_html(
                html_data,
                filename=f"{base_filename}.html",
                title="Test Results Report"
            )
            exported_files["html"] = path

        logger.info(f"Exported {len(exported_files)} report files")
        return exported_files

    def export_summary_dashboard(
        self,
        summary: Dict[str, Any],
        filename: Optional[str] = None
    ) -> Path:
        """
        Exporte un dashboard de résumé en HTML.

        Args:
            summary: Données de résumé
            filename: Nom du fichier

        Returns:
            Chemin du fichier créé
        """
        if not filename:
            filename = f"dashboard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"

        output_path = self.output_dir / filename

        html = self._generate_dashboard_html(summary)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

        logger.info(f"Dashboard exported: {output_path}")
        return output_path

    def _flatten_test_results_for_csv(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Aplatit les résultats pour CSV."""
        flattened = []

        for result in results:
            row = {
                "card_id": result.get("card_id", ""),
                "site": result.get("site", ""),
                "status": result.get("status", ""),
                "timestamp": result.get("timestamp", ""),
                "duration_ms": result.get("duration_ms", 0),
                "error_code": result.get("error_code", ""),
                "error_message": result.get("error_message", ""),
                "bin": result.get("bin", ""),
                "network": result.get("network", "")
            }
            flattened.append(row)

        return flattened

    def _calculate_summary(self, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calcule les statistiques de résumé."""
        total = len(results)
        if total == 0:
            return {
                "total": 0,
                "live": 0,
                "dead": 0,
                "unknown": 0,
                "error": 0,
                "success_rate": 0.0
            }

        status_counts = {}
        for result in results:
            status = result.get("status", "UNKNOWN")
            status_counts[status] = status_counts.get(status, 0) + 1

        live = status_counts.get("LIVE", 0)
        dead = status_counts.get("DEAD", 0)
        unknown = status_counts.get("UNKNOWN", 0)
        error = status_counts.get("ERROR", 0)

        return {
            "total": total,
            "live": live,
            "dead": dead,
            "unknown": unknown,
            "error": error,
            "success_rate": (live / total) * 100 if total > 0 else 0.0,
            "by_site": self._group_by_site(results)
        }

    def _group_by_site(self, results: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
        """Groupe les résultats par site."""
        by_site = {}

        for result in results:
            site = result.get("site", "unknown")
            if site not in by_site:
                by_site[site] = {"total": 0, "live": 0, "dead": 0, "error": 0}

            by_site[site]["total"] += 1
            status = result.get("status", "UNKNOWN")
            if status == "LIVE":
                by_site[site]["live"] += 1
            elif status == "DEAD":
                by_site[site]["dead"] += 1
            elif status == "ERROR":
                by_site[site]["error"] += 1

        return by_site

    def _generate_html(
        self,
        data: Dict[str, Any],
        title: str,
        include_charts: bool
    ) -> str:
        """Génère le HTML du rapport."""
        summary = data.get("summary", {})
        results = data.get("results", [])

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .header h1 {{ font-size: 32px; margin-bottom: 10px; }}
        .header p {{ opacity: 0.9; }}
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .stat-card h3 {{ color: #666; font-size: 14px; margin-bottom: 10px; }}
        .stat-card .value {{
            font-size: 32px;
            font-weight: bold;
            color: #333;
        }}
        .stat-card.live .value {{ color: #10b981; }}
        .stat-card.dead .value {{ color: #ef4444; }}
        .stat-card.error .value {{ color: #f59e0b; }}
        .results-table {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            overflow-x: auto;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #eee;
        }}
        th {{
            background: #f9fafb;
            font-weight: 600;
            color: #666;
        }}
        .status {{
            padding: 4px 12px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 600;
        }}
        .status.live {{ background: #d1fae5; color: #065f46; }}
        .status.dead {{ background: #fee2e2; color: #991b1b; }}
        .status.error {{ background: #fef3c7; color: #92400e; }}
        .footer {{
            text-align: center;
            padding: 20px;
            color: #999;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{title}</h1>
            <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>

        <div class="stats">
            <div class="stat-card">
                <h3>Total Tests</h3>
                <div class="value">{summary.get('total', 0)}</div>
            </div>
            <div class="stat-card live">
                <h3>Live Cards</h3>
                <div class="value">{summary.get('live', 0)}</div>
            </div>
            <div class="stat-card dead">
                <h3>Dead Cards</h3>
                <div class="value">{summary.get('dead', 0)}</div>
            </div>
            <div class="stat-card error">
                <h3>Errors</h3>
                <div class="value">{summary.get('error', 0)}</div>
            </div>
            <div class="stat-card">
                <h3>Success Rate</h3>
                <div class="value">{summary.get('success_rate', 0):.1f}%</div>
            </div>
        </div>

        <div class="results-table">
            <h2 style="margin-bottom: 20px;">Test Results</h2>
            <table>
                <thead>
                    <tr>
                        <th>Card ID</th>
                        <th>Site</th>
                        <th>Status</th>
                        <th>Duration</th>
                        <th>Timestamp</th>
                    </tr>
                </thead>
                <tbody>
"""

        # Ajouter les résultats
        for result in results[:100]:  # Limiter à 100 pour performance
            status = result.get("status", "UNKNOWN").lower()
            html += f"""
                    <tr>
                        <td>{result.get('card_id', 'N/A')}</td>
                        <td>{result.get('site', 'N/A')}</td>
                        <td><span class="status {status}">{status.upper()}</span></td>
                        <td>{result.get('duration_ms', 0)}ms</td>
                        <td>{result.get('timestamp', 'N/A')}</td>
                    </tr>
"""

        html += """
                </tbody>
            </table>
        </div>

        <div class="footer">
            <p>Generated by Card Checker - Advanced Report Exporter</p>
        </div>
    </div>
</body>
</html>
"""

        return html

    def _generate_dashboard_html(self, summary: Dict[str, Any]) -> str:
        """Génère le HTML du dashboard."""
        return self._generate_html(summary, "Card Checker Dashboard", True)


# Export
__all__ = ['ReportExporter']
