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

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent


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
            }
        ]
    }


# Export functions
__all__ = [
    "api_export_metrics_csv",
    "api_export_metrics_json",
    "api_generate_report",
    "api_get_report_templates"
]
