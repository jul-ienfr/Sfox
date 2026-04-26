#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Addon Reporting - Exports PDF/Excel et rapports personnalisés
"""

import json
import csv
import io
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_logger = setup_logger("addon-reporting")


def api_export_metrics_csv(metrics_data: Dict[str, Any], filename: str = None) -> Dict[str, Any]:
    """
    API: Exporte les métriques en CSV.
    
    Args:
        metrics_data: Données de métriques
        filename: Nom du fichier de sortie
    
    Returns:
        Dict avec csv_content ou error
    """
    try:
        if not metrics_data or "runs" not in metrics_data:
            return {"error": "Invalid metrics data"}
        
        runs = metrics_data.get("runs", [])
        
        # Créer le CSV en mémoire
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=[
            'profile', 'url', 'status', 'duration', 'items', 'started_at', 'completed_at'
        ])
        
        writer.writeheader()
        for run in runs:
            writer.writerow({
                'profile': run.get('profile', ''),
                'url': run.get('url', ''),
                'status': run.get('status', ''),
                'duration': run.get('duration', ''),
                'items': run.get('items_found', ''),
                'started_at': run.get('started_at', ''),
                'completed_at': run.get('completed_at', '')
            })
        
        csv_content = output.getvalue()
        
        if not filename:
            filename = f"metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        return {
            "success": True,
            "filename": filename,
            "content": csv_content,
            "rows": len(runs),
            "format": "csv"
        }
    
    except Exception as e:
        return {"error": str(e)}


def api_export_metrics_json(metrics_data: Dict[str, Any], filename: str = None) -> Dict[str, Any]:
    """
    API: Exporte les métriques en JSON formaté.
    
    Args:
        metrics_data: Données de métriques
        filename: Nom du fichier de sortie
    
    Returns:
        Dict avec json_content ou error
    """
    try:
        if not metrics_data:
            return {"error": "Invalid metrics data"}
        
        json_content = json.dumps(metrics_data, ensure_ascii=False, indent=2)
        
        if not filename:
            filename = f"metrics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        return {
            "success": True,
            "filename": filename,
            "content": json_content,
            "format": "json"
        }
    
    except Exception as e:
        return {"error": str(e)}


def api_generate_report(report_type: str, metrics_data: Dict[str, Any], 
                       config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    API: Génère un rapport texte formaté.
    
    Args:
        report_type: Type de rapport (summary, detailed, trends)
        metrics_data: Données de métriques
        config: Configuration du rapport
    
    Returns:
        Dict avec report_content ou error
    """
    try:
        if not metrics_data:
            return {"error": "Invalid metrics data"}
        
        runs = metrics_data.get("runs", [])
        success_count = metrics_data.get("success_count", 0)
        failure_count = metrics_data.get("failure_count", 0)
        
        total_runs = len(runs)
        success_rate = (success_count / total_runs * 100) if total_runs > 0 else 0
        
        if report_type == "summary":
            report = _generate_summary_report(runs, success_count, failure_count, success_rate)
        elif report_type == "detailed":
            report = _generate_detailed_report(runs, success_count, failure_count, success_rate)
        elif report_type == "trends":
            report = _generate_trends_report(runs)
        else:
            return {"error": f"Unknown report type: {report_type}"}
        
        filename = f"report_{report_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        return {
            "success": True,
            "filename": filename,
            "content": report,
            "type": report_type,
            "format": "text"
        }
    
    except Exception as e:
        return {"error": str(e)}


def _generate_summary_report(runs: List[Dict], success: int, failure: int, rate: float) -> str:
    """Génère un rapport sommaire."""
    report = []
    report.append("=" * 60)
    report.append("CAMOUFOX DASHBOARD - SUMMARY REPORT")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("=" * 60)
    report.append("")
    
    report.append("KEY METRICS")
    report.append("-" * 40)
    report.append(f"Total Runs:        {len(runs)}")
    report.append(f"Successful:        {success}")
    report.append(f"Failed:            {failure}")
    report.append(f"Success Rate:      {rate:.1f}%")
    report.append("")
    
    if runs:
        total_duration = sum(float(r.get("duration", 0) or 0) for r in runs)
        avg_duration = total_duration / len(runs) if runs else 0
        
        report.append("DURATION STATS")
        report.append("-" * 40)
        report.append(f"Total Time:        {total_duration:.1f}s")
        report.append(f"Average Duration:  {avg_duration:.1f}s")
        report.append("")
    
    return "\n".join(report)


def _generate_detailed_report(runs: List[Dict], success: int, failure: int, rate: float) -> str:
    """Génère un rapport détaillé."""
    report = []
    report.append("=" * 80)
    report.append("CAMOUFOX DASHBOARD - DETAILED REPORT")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("=" * 80)
    report.append("")
    
    # Summary
    report.append("EXECUTIVE SUMMARY")
    report.append("-" * 80)
    report.append(f"Total Checkout Attempts:  {len(runs)}")
    report.append(f"Successful Checkouts:     {success}")
    report.append(f"Failed Checkouts:         {failure}")
    report.append(f"Success Rate:             {rate:.1f}%")
    report.append("")
    
    # Run details
    if runs:
        report.append("RECENT RUNS")
        report.append("-" * 80)
        for i, run in enumerate(runs[:10], 1):
            profile = run.get("profile", "N/A")
            status = run.get("status", "N/A")
            duration = run.get("duration", "N/A")
            items = run.get("items_found", 0)
            started = run.get("started_at", "N/A")
            
            report.append(f"{i}. {profile}")
            report.append(f"   Status:   {status}")
            report.append(f"   URL:      {run.get('url', 'N/A')}")
            report.append(f"   Duration: {duration}s")
            report.append(f"   Items:    {items}")
            report.append(f"   Started:  {started}")
            report.append("")
    
    return "\n".join(report)


def _generate_trends_report(runs: List[Dict]) -> str:
    """Génère un rapport de tendances."""
    report = []
    report.append("=" * 60)
    report.append("CAMOUFOX DASHBOARD - TRENDS REPORT")
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("=" * 60)
    report.append("")
    
    # Grouper par profil
    profiles = {}
    for run in runs:
        profile = run.get("profile", "unknown")
        if profile not in profiles:
            profiles[profile] = {"success": 0, "failed": 0, "total": 0}
        
        profiles[profile]["total"] += 1
        if run.get("status") == "success":
            profiles[profile]["success"] += 1
        else:
            profiles[profile]["failed"] += 1
    
    report.append("PERFORMANCE BY PROFILE")
    report.append("-" * 60)
    for profile, stats in sorted(profiles.items()):
        total = stats["total"]
        success_rate = (stats["success"] / total * 100) if total > 0 else 0
        report.append(f"{profile}")
        report.append(f"  Total:        {total}")
        report.append(f"  Successful:   {stats['success']}")
        report.append(f"  Failed:       {stats['failed']}")
        report.append(f"  Success Rate: {success_rate:.1f}%")
        report.append("")
    
    return "\n".join(report)


def api_get_report_templates() -> Dict[str, Any]:
    """
    API: Retourne les templates de rapport disponibles.
    
    Returns:
        Dict avec liste des templates
    """
    return {
        "templates": [
            {
                "id": "summary",
                "name": "Summary Report",
                "description": "Quick overview of key metrics",
                "icon": "📊"
            },
            {
                "id": "detailed",
                "name": "Detailed Report",
                "description": "Comprehensive analysis with run details",
                "icon": "📈"
            },
            {
                "id": "trends",
                "name": "Trends Report",
                "description": "Performance analysis by profile",
                "icon": "📉"
            },
            {
                "id": "html",
                "name": "HTML Report",
                "description": "Visual HTML report with charts",
                "icon": "🌐"
            },
            {
                "id": "comparison",
                "name": "Comparison Report",
                "description": "Compare two time periods",
                "icon": "⚖️"
            }
        ]
    }


def api_generate_html_report(metrics_data: Dict[str, Any], 
                             title: str = "Checkout Report") -> Dict[str, Any]:
    """
    API: Génère un rapport HTML visuel.
    
    Args:
        metrics_data: Données de métriques
        title: Titre du rapport
    
    Returns:
        Dict avec html_content ou error
    """
    try:
        if not metrics_data:
            return {"error": "Invalid metrics data"}
        
        runs = metrics_data.get("runs", [])
        success_count = metrics_data.get("success_count", 0)
        failure_count = metrics_data.get("failure_count", 0)
        total_runs = len(runs)
        success_rate = (success_count / total_runs * 100) if total_runs > 0 else 0
        
        # Calculer les métriques par jour
        daily_stats = {}
        for run in runs:
            date = run.get("started_at", "")[:10]
            if date:
                if date not in daily_stats:
                    daily_stats[date] = {"success": 0, "failure": 0}
                if run.get("status") == "success":
                    daily_stats[date]["success"] += 1
                else:
                    daily_stats[date]["failure"] += 1
        
        # Générer les données pour le graphique
        chart_labels = sorted(daily_stats.keys())[-14:]  # 14 derniers jours
        chart_success = [daily_stats.get(d, {}).get("success", 0) for d in chart_labels]
        chart_failure = [daily_stats.get(d, {}).get("failure", 0) for d in chart_labels]
        
        html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f5f7fa; padding: 20px; }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        h1 {{ color: #1a1a2e; margin-bottom: 20px; }}
        .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }}
        .card {{ background: white; padding: 20px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }}
        .card h3 {{ font-size: 14px; color: #666; margin-bottom: 8px; }}
        .card .value {{ font-size: 32px; font-weight: bold; }}
        .card.success .value {{ color: #10b981; }}
        .card.failure .value {{ color: #ef4444; }}
        .card.rate .value {{ color: #3b82f6; }}
        .chart-container {{ background: white; padding: 20px; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); margin-bottom: 30px; }}
        table {{ width: 100%; background: white; border-radius: 12px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); border-collapse: collapse; overflow: hidden; }}
        th, td {{ padding: 12px 16px; text-align: left; border-bottom: 1px solid #eee; }}
        th {{ background: #f8fafc; font-weight: 600; color: #374151; }}
        .status {{ padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 500; }}
        .status.success {{ background: #d1fae5; color: #059669; }}
        .status.failure {{ background: #fee2e2; color: #dc2626; }}
        .footer {{ text-align: center; margin-top: 30px; color: #666; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>{title}</h1>
        <p style="color: #666; margin-bottom: 20px;">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        
        <div class="cards">
            <div class="card">
                <h3>Total Runs</h3>
                <div class="value">{total_runs}</div>
            </div>
            <div class="card success">
                <h3>Successful</h3>
                <div class="value">{success_count}</div>
            </div>
            <div class="card failure">
                <h3>Failed</h3>
                <div class="value">{failure_count}</div>
            </div>
            <div class="card rate">
                <h3>Success Rate</h3>
                <div class="value">{success_rate:.1f}%</div>
            </div>
        </div>
        
        <div class="chart-container">
            <h2 style="margin-bottom: 20px;">Daily Performance</h2>
            <canvas id="chart" height="100"></canvas>
        </div>
        
        <h2 style="margin-bottom: 20px;">Recent Runs</h2>
        <table>
            <thead>
                <tr>
                    <th>Profile</th>
                    <th>URL</th>
                    <th>Status</th>
                    <th>Duration</th>
                    <th>Date</th>
                </tr>
            </thead>
            <tbody>
"""
        
        for run in runs[:20]:
            status_class = "success" if run.get("status") == "success" else "failure"
            html += f"""
                <tr>
                    <td>{run.get('profile', 'N/A')}</td>
                    <td style="max-width: 300px; overflow: hidden; text-overflow: ellipsis;">{run.get('url', 'N/A')[:50]}</td>
                    <td><span class="status {status_class}">{run.get('status', 'N/A')}</span></td>
                    <td>{run.get('duration', 'N/A')}s</td>
                    <td>{run.get('started_at', 'N/A')[:16]}</td>
                </tr>
"""
        
        html += f"""
            </tbody>
        </table>
        
        <p class="footer">Camoufox Optimizer - Automated Checkout System</p>
    </div>
    
    <script>
        const ctx = document.getElementById('chart').getContext('2d');
        new Chart(ctx, {{
            type: 'bar',
            data: {{
                labels: {json.dumps(chart_labels)},
                datasets: [{{
                    label: 'Success',
                    data: {json.dumps(chart_success)},
                    backgroundColor: '#10b981'
                }}, {{
                    label: 'Failure',
                    data: {json.dumps(chart_failure)},
                    backgroundColor: '#ef4444'
                }}]
            }},
            options: {{
                responsive: true,
                scales: {{
                    x: {{ stacked: true }},
                    y: {{ stacked: true, beginAtZero: true }}
                }}
            }}
        }});
    </script>
</body>
</html>
"""
        
        filename = f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        
        return {
            "success": True,
            "filename": filename,
            "content": html,
            "format": "html"
        }
    
    except Exception as e:
        return {"error": str(e)}


def api_generate_comparison_report(
    metrics_period1: Dict[str, Any],
    metrics_period2: Dict[str, Any],
    period1_name: str = "Period 1",
    period2_name: str = "Period 2"
) -> Dict[str, Any]:
    """
    API: Génère un rapport de comparaison entre deux périodes.
    
    Args:
        metrics_period1: Données de la première période
        metrics_period2: Données de la deuxième période
        period1_name: Nom de la première période
        period2_name: Nom de la deuxième période
    
    Returns:
        Dict avec report_content ou error
    """
    try:
        def get_stats(metrics):
            runs = metrics.get("runs", [])
            success = sum(1 for r in runs if r.get("status") == "success")
            failure = len(runs) - success
            rate = (success / len(runs) * 100) if runs else 0
            durations = [float(r.get("duration", 0) or 0) for r in runs]
            avg_duration = sum(durations) / len(durations) if durations else 0
            return {
                "total": len(runs),
                "success": success,
                "failure": failure,
                "rate": rate,
                "avg_duration": avg_duration
            }
        
        stats1 = get_stats(metrics_period1)
        stats2 = get_stats(metrics_period2)
        
        def diff_indicator(v1, v2, reverse=False):
            if v1 == v2:
                return "="
            better = v2 > v1 if not reverse else v2 < v1
            return "↑" if better else "↓"
        
        report = []
        report.append("=" * 70)
        report.append("CAMOUFOX DASHBOARD - COMPARISON REPORT")
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 70)
        report.append("")
        report.append(f"Comparing: {period1_name} vs {period2_name}")
        report.append("")
        
        report.append(f"{'Metric':<25} {period1_name:>15} {period2_name:>15} {'Change':>10}")
        report.append("-" * 70)
        
        # Total runs
        change = ((stats2["total"] - stats1["total"]) / stats1["total"] * 100) if stats1["total"] else 0
        report.append(f"{'Total Runs':<25} {stats1['total']:>15} {stats2['total']:>15} {change:>+.1f}%")
        
        # Success
        change = ((stats2["success"] - stats1["success"]) / stats1["success"] * 100) if stats1["success"] else 0
        report.append(f"{'Successful':<25} {stats1['success']:>15} {stats2['success']:>15} {change:>+.1f}%")
        
        # Failure
        report.append(f"{'Failed':<25} {stats1['failure']:>15} {stats2['failure']:>15}")
        
        # Success rate
        rate_diff = stats2["rate"] - stats1["rate"]
        report.append(f"{'Success Rate':<25} {stats1['rate']:>14.1f}% {stats2['rate']:>14.1f}% {rate_diff:>+.1f}pp")
        
        # Average duration
        dur_diff = stats2["avg_duration"] - stats1["avg_duration"]
        report.append(f"{'Avg Duration':<25} {stats1['avg_duration']:>14.1f}s {stats2['avg_duration']:>14.1f}s {dur_diff:>+.1f}s")
        
        report.append("")
        report.append("-" * 70)
        
        # Verdict
        improvements = 0
        if stats2["rate"] > stats1["rate"]:
            improvements += 1
        if stats2["success"] > stats1["success"]:
            improvements += 1
        if stats2["avg_duration"] < stats1["avg_duration"]:
            improvements += 1
        
        if improvements >= 2:
            verdict = "IMPROVED - Performance has gotten better"
        elif improvements == 1:
            verdict = "MIXED - Some metrics improved, others declined"
        else:
            verdict = "DECLINED - Performance has gotten worse"
        
        report.append(f"VERDICT: {verdict}")
        report.append("")
        
        filename = f"comparison_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        
        return {
            "success": True,
            "filename": filename,
            "content": "\n".join(report),
            "stats": {
                period1_name: stats1,
                period2_name: stats2
            },
            "format": "text"
        }
    
    except Exception as e:
        return {"error": str(e)}


def save_report_to_file(report_result: Dict[str, Any], output_dir: str = None) -> Dict[str, Any]:
    """
    Sauvegarde un rapport généré dans un fichier.
    
    Args:
        report_result: Résultat d'une fonction api_generate_* ou api_export_*
        output_dir: Répertoire de sortie (par défaut: data/reports)
    
    Returns:
        Dict avec le chemin du fichier ou error
    """
    if not report_result.get("success"):
        return report_result
    
    try:
        if output_dir:
            reports_dir = Path(output_dir)
        else:
            reports_dir = _BASE_DIR / "data" / "reports"
        
        reports_dir.mkdir(parents=True, exist_ok=True)
        
        filename = report_result.get("filename", f"report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        filepath = reports_dir / filename
        
        content = report_result.get("content", "")
        filepath.write_text(content, encoding="utf-8")
        
        return {
            "success": True,
            "filepath": str(filepath),
            "filename": filename,
            "size_bytes": filepath.stat().st_size
        }
    
    except Exception as e:
        return {"error": str(e)}


def list_reports(output_dir: str = None) -> List[Dict[str, Any]]:
    """
    Liste tous les rapports sauvegardés.
    
    Args:
        output_dir: Répertoire des rapports
    
    Returns:
        Liste des rapports avec métadonnées
    """
    if output_dir:
        reports_dir = Path(output_dir)
    else:
        reports_dir = _BASE_DIR / "data" / "reports"
    
    if not reports_dir.exists():
        return []
    
    reports = []
    for f in reports_dir.glob("*.*"):
        if f.is_file():
            reports.append({
                "filename": f.name,
                "path": str(f),
                "size_bytes": f.stat().st_size,
                "created_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
                "format": f.suffix[1:] if f.suffix else "unknown"
            })
    
    return sorted(reports, key=lambda x: x["created_at"], reverse=True)


_REPORTS_DIR = _BASE_DIR / "data" / "reports"
_CONFIG_PATH = _BASE_DIR / "data" / "addon_reporting_config.json"
_auto_report_config: Dict[str, Any] = {}


def _load_config() -> None:
    """Charge la configuration de l'addon."""
    global _auto_report_config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                _auto_report_config = json.load(f)
        except Exception as e:
            print(f"[addon-reporting] Erreur chargement config: {e}")
            _auto_report_config = {}
    else:
        _auto_report_config = {
            "auto_report_enabled": False,
            "report_on_checkout_complete": True,
            "report_format": "html",
            "auto_cleanup_days": 30
        }


def _save_config() -> None:
    """Sauvegarde la configuration."""
    try:
        _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(_auto_report_config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[addon-reporting] Erreur sauvegarde config: {e}")


def get_config() -> Dict[str, Any]:
    """Retourne la configuration actuelle."""
    if not _auto_report_config:
        _load_config()
    return _auto_report_config.copy()


def update_config(new_config: Dict[str, Any]) -> Dict[str, Any]:
    """Met à jour la configuration."""
    global _auto_report_config
    _load_config()
    _auto_report_config.update(new_config)
    _save_config()
    return {"success": True, "config": _auto_report_config}


def _on_checkout_complete(profile_name: str = None, url: str = None, 
                          success: bool = True, duration_seconds: float = None, **kwargs) -> None:
    """Hook appelé quand un checkout est terminé - génère un rapport automatique si configuré."""
    if not _auto_report_config.get("auto_report_enabled"):
        return
    
    if not _auto_report_config.get("report_on_checkout_complete"):
        return
    
    try:
        # Charger les métriques récentes
        metrics_path = _BASE_DIR / "data" / "addon_monitoring_metrics.json"
        if not metrics_path.exists():
            return
        
        with open(metrics_path, "r", encoding="utf-8") as f:
            metrics_data = json.load(f)
        
        # Générer un rapport pour ce checkout
        report_format = _auto_report_config.get("report_format", "html")
        
        checkout_summary = {
            "profile": profile_name,
            "url": url,
            "success": success,
            "duration_seconds": duration_seconds,
            "timestamp": datetime.now().isoformat()
        }
        
        if report_format == "html":
            report_result = api_generate_html_report(metrics_data)
        else:
            report_result = api_generate_report(metrics_data)
        
        if report_result.get("success"):
            # Sauvegarder le rapport
            filename = f"checkout_report_{profile_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{report_format}"
            report_result["filename"] = filename
            save_report_to_file(report_result)
            print(f"[addon-reporting] Rapport auto généré: {filename}")
    
    except Exception as e:
        print(f"[addon-reporting] Erreur génération rapport auto: {e}")


def _cleanup_old_reports() -> int:
    """Nettoie les rapports plus vieux que auto_cleanup_days."""
    cleanup_days = _auto_report_config.get("auto_cleanup_days", 30)
    if cleanup_days <= 0:
        return 0
    
    if not _REPORTS_DIR.exists():
        return 0
    
    import time
    cutoff = time.time() - (cleanup_days * 86400)
    deleted = 0
    
    try:
        for f in _REPORTS_DIR.glob("*.*"):
            if f.is_file() and f.stat().st_mtime < cutoff:
                f.unlink()
                deleted += 1
    except Exception as e:
        print(f"[addon-reporting] Erreur cleanup: {e}")
    
    return deleted


def register(register_hook):
    """Enregistrement add-on avec hooks pour auto-reporting."""
    _REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    _load_config()
    
    # Enregistrer les hooks
    register_hook("on_checkout_success", lambda **kw: _on_checkout_complete(success=True, **kw))
    register_hook("on_checkout_failure", lambda **kw: _on_checkout_complete(success=False, **kw))
    
    # Cleanup au démarrage
    deleted = _cleanup_old_reports()
    if deleted > 0:
        print(f"[addon-reporting] Nettoyage: {deleted} anciens rapports supprimés")


# Export functions
__all__ = [
    "api_export_metrics_csv",
    "api_export_metrics_json",
    "api_generate_report",
    "api_get_report_templates",
    "api_generate_html_report",
    "api_generate_comparison_report",
    "save_report_to_file",
    "list_reports",
    "register"
]
