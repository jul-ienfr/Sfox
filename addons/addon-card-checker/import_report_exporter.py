"""
Import Report Exporter - Export import results as reports.
Generates CSV and PDF reports from import results.
"""

import csv
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.import_report_exporter")


class ReportFormat(Enum):
    """Supported report formats."""
    CSV = "csv"
    PDF = "pdf"
    JSON = "json"
    HTML = "html"


@dataclass
class ImportReportData:
    """Data for an import report."""
    import_id: str
    timestamp: str
    file_name: str
    file_format: str
    imported: int
    skipped: int
    errors: List[str]
    warnings: List[str]
    duplicates_found: int
    duration_ms: int
    quality_score: float
    cards: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'import_id': self.import_id,
            'timestamp': self.timestamp,
            'file_name': self.file_name,
            'file_format': self.file_format,
            'imported': self.imported,
            'skipped': self.skipped,
            'errors': self.errors,
            'warnings': self.warnings,
            'duplicates_found': self.duplicates_found,
            'duration_ms': self.duration_ms,
            'quality_score': self.quality_score,
            'cards': self.cards,
            'metadata': self.metadata
        }


@dataclass
class CardManagerResult:
    """Result from CardManager import."""
    imported: int
    skipped: int
    errors: List[str]
    format_detected: str
    duration_ms: int
    warnings: List[str] = field(default_factory=list)
    duplicates_found: int = 0
    quality_score: float = 0.0
    sample_cards: List[Dict[str, Any]] = field(default_factory=list)


class ImportReportExporter:
    """
    Export import results as reports.
    
    Features:
    - CSV export with error details
    - PDF export with formatting (optional)
    - JSON export for API responses
    - HTML export for viewing
    """
    
    def __init__(self, enable_pdf: bool = False):
        """
        Initialize ImportReportExporter.
        
        Args:
            enable_pdf: Whether to enable PDF export (requires reportlab)
        """
        self.enable_pdf = enable_pdf
        self.pdf_available = False
        
        if enable_pdf:
            try:
                import reportlab
                self.pdf_available = True
            except ImportError:
                logger.warning("reportlab not installed. PDF export disabled.")
    
    def export_csv(
        self,
        result: CardManagerResult,
        import_id: str,
        file_path: str,
        output_path: Path
    ) -> bool:
        """
        Export import result as CSV.
        
        Args:
            result: ImportResult from CardManager
            import_id: Import identifier
            file_path: Original file path
            output_path: Path to output CSV file
            
        Returns:
            True if export successful
        """
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # Write summary section
                writer.writerow(['IMPORT REPORT'])
                writer.writerow(['Import ID', import_id])
                writer.writerow(['Timestamp', datetime.utcnow().isoformat() + "Z"])
                writer.writerow(['File', file_path])
                writer.writerow(['Format Detected', result.format_detected])
                writer.writerow([])
                
                # Write statistics
                writer.writerow(['STATISTICS'])
                writer.writerow(['Imported', result.imported])
                writer.writerow(['Skipped', result.skipped])
                writer.writerow(['Duplicates Found', result.duplicates_found])
                writer.writerow(['Duration (ms)', result.duration_ms])
                writer.writerow(['Quality Score', round(result.quality_score, 2)])
                writer.writerow([])
                
                # Write errors if any
                if result.errors:
                    writer.writerow(['ERRORS'])
                    for i, error in enumerate(result.errors, 1):
                        writer.writerow([f'Error {i}', error])
                    writer.writerow([])
                
                # Write warnings if any
                if result.warnings:
                    writer.writerow(['WARNINGS'])
                    for i, warning in enumerate(result.warnings, 1):
                        writer.writerow([f'Warning {i}', warning])
                    writer.writerow([])
                
                # Write sample cards if available
                if result.sample_cards:
                    writer.writerow(['SAMPLE CARDS'])
                    
                    # Get all unique keys from sample cards
                    all_keys = set()
                    for card in result.sample_cards:
                        all_keys.update(card.keys())
                    
                    # Write header
                    writer.writerow(list(all_keys))
                    
                    # Write card data
                    for card in result.sample_cards:
                        row = [card.get(key, '') for key in all_keys]
                        writer.writerow(row)
            
            logger.info(f"Exported CSV report: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting CSV: {e}")
            return False
    
    def export_detailed_csv(
        self,
        report_data: ImportReportData,
        output_path: Path
    ) -> bool:
        """
        Export detailed import report as CSV.
        
        Args:
            report_data: ImportReportData with full details
            output_path: Path to output CSV file
            
        Returns:
            True if export successful
        """
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # Header
                writer.writerow(['IMPORT REPORT'])
                writer.writerow(['Import ID', report_data.import_id])
                writer.writerow(['Timestamp', report_data.timestamp])
                writer.writerow(['File', report_data.file_name])
                writer.writerow(['Format', report_data.file_format])
                writer.writerow([])
                
                # Statistics
                writer.writerow(['METRICS'])
                writer.writerow(['Cards Imported', report_data.imported])
                writer.writerow(['Cards Skipped', report_data.skipped])
                writer.writerow(['Duplicates', report_data.duplicates_found])
                writer.writerow(['Duration (ms)', report_data.duration_ms])
                writer.writerow(['Quality Score', round(report_data.quality_score, 2)])
                writer.writerow([])
                
                # Errors
                if report_data.errors:
                    writer.writerow(['ERRORS'])
                    for error in report_data.errors:
                        writer.writerow(['ERROR', error])
                    writer.writerow([])
                
                # Warnings
                if report_data.warnings:
                    writer.writerow(['WARNINGS'])
                    for warning in report_data.warnings:
                        writer.writerow(['WARNING', warning])
                    writer.writerow([])
                
                # Cards
                if report_data.cards:
                    writer.writerow(['IMPORTED CARDS'])
                    
                    # Get all keys
                    all_keys = set()
                    for card in report_data.cards:
                        all_keys.update(card.keys())
                    
                    # Write header
                    writer.writerow(sorted(all_keys))
                    
                    # Write cards (mask sensitive data)
                    for card in report_data.cards:
                        row = []
                        for key in sorted(all_keys):
                            value = card.get(key, '')
                            # Mask card numbers and CVV
                            if key in ['number', 'cvv', 'cvc']:
                                value = '***' if value else ''
                            row.append(value)
                        writer.writerow(row)
            
            logger.info(f"Exported detailed CSV report: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting detailed CSV: {e}")
            return False
    
    def export_pdf(
        self,
        report_data: ImportReportData,
        output_path: Path
    ) -> bool:
        """
        Export import report as PDF.
        
        Args:
            report_data: ImportReportData with full details
            output_path: Path to output PDF file
            
        Returns:
            True if export successful
        """
        if not self.pdf_available:
            logger.error("PDF export not available. Install reportlab.")
            return False
        
        try:
            from reportlab.lib.pagesizes import letter, A4
            from reportlab.lib import colors
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import (
                SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
            )
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Create PDF document
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=A4,
                rightMargin=50,
                leftMargin=50,
                topMargin=50,
                bottomMargin=50
            )
            
            styles = getSampleStyleSheet()
            styles.add(ParagraphStyle(
                name='CustomTitle',
                parent=styles['Heading1'],
                fontSize=18,
                textColor=colors.HexColor('#2c3e50'),
                spaceAfter=20
            ))
            styles.add(ParagraphStyle(
                name='CustomHeading',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#34495e'),
                spaceAfter=10
            ))
            
            elements = []
            
            # Title
            elements.append(Paragraph("Import Report", styles['CustomTitle']))
            elements.append(Spacer(1, 0.2*inch))
            
            # Summary table
            summary_data = [
                ['Import ID:', report_data.import_id],
                ['Timestamp:', report_data.timestamp],
                ['File:', report_data.file_name],
                ['Format:', report_data.file_format],
                ['Imported:', str(report_data.imported)],
                ['Skipped:', str(report_data.skipped)],
                ['Duplicates:', str(report_data.duplicates_found)],
                ['Duration:', f"{report_data.duration_ms} ms"],
                ['Quality Score:', f"{report_data.quality_score:.2f}"]
            ]
            
            summary_table = Table(summary_data, colWidths=[2*inch, 4*inch])
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#ecf0f1')),
                ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#2c3e50')),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            
            elements.append(summary_table)
            elements.append(Spacer(1, 0.3*inch))
            
            # Errors section
            if report_data.errors:
                elements.append(Paragraph("Errors", styles['CustomHeading']))
                
                error_data = [['#', 'Error Message']]
                for i, error in enumerate(report_data.errors[:20], 1):
                    error_data.append([str(i), error])
                
                if len(report_data.errors) > 20:
                    error_data.append(['...', f"and {len(report_data.errors) - 20} more errors"])
                
                error_table = Table(error_data, colWidths=[0.5*inch, 5.5*inch])
                error_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e74c3c')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ]))
                
                elements.append(error_table)
                elements.append(Spacer(1, 0.2*inch))
            
            # Warnings section
            if report_data.warnings:
                elements.append(Paragraph("Warnings", styles['CustomHeading']))
                
                warning_data = [['#', 'Warning Message']]
                for i, warning in enumerate(report_data.warnings[:20], 1):
                    warning_data.append([str(i), warning])
                
                warning_table = Table(warning_data, colWidths=[0.5*inch, 5.5*inch])
                warning_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f39c12')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
                    ('FONTSIZE', (0, 0), (-1, -1), 9),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ]))
                
                elements.append(warning_table)
            
            # Build PDF
            doc.build(elements)
            
            logger.info(f"Exported PDF report: {output_path}")
            return True
            
        except ImportError:
            logger.error("reportlab not installed. Cannot export PDF.")
            return False
        except Exception as e:
            logger.error(f"Error exporting PDF: {e}")
            return False
    
    def export_html(
        self,
        report_data: ImportReportData,
        output_path: Path
    ) -> bool:
        """
        Export import report as HTML.
        
        Args:
            report_data: ImportReportData with full details
            output_path: Path to output HTML file
            
        Returns:
            True if export successful
        """
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Import Report - {report_data.import_id}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 800px;
            margin: 40px auto;
            padding: 20px;
            background: #f5f5f5;
        }}
        .report {{
            background: white;
            border-radius: 8px;
            padding: 30px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 15px;
            margin: 20px 0;
        }}
        .metric {{
            background: #ecf0f1;
            padding: 15px;
            border-radius: 4px;
        }}
        .metric-label {{
            color: #7f8c8d;
            font-size: 12px;
            text-transform: uppercase;
        }}
        .metric-value {{
            color: #2c3e50;
            font-size: 24px;
            font-weight: bold;
        }}
        .errors, .warnings {{
            margin: 20px 0;
        }}
        .error-item, .warning-item {{
            padding: 10px;
            margin: 5px 0;
            border-left: 3px solid;
            background: #f8f9fa;
        }}
        .error-item {{
            border-color: #e74c3c;
        }}
        .warning-item {{
            border-color: #f39c12;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            padding: 10px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #3498db;
            color: white;
        }}
    </style>
</head>
<body>
    <div class="report">
        <h1>Import Report</h1>
        
        <div class="summary">
            <div class="metric">
                <div class="metric-label">Import ID</div>
                <div class="metric-value">{report_data.import_id[:12]}...</div>
            </div>
            <div class="metric">
                <div class="metric-label">Timestamp</div>
                <div class="metric-value" style="font-size: 14px;">{report_data.timestamp}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Format</div>
                <div class="metric-value">{report_data.file_format}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Imported</div>
                <div class="metric-value">{report_data.imported}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Skipped</div>
                <div class="metric-value">{report_data.skipped}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Duplicates</div>
                <div class="metric-value">{report_data.duplicates_found}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Duration</div>
                <div class="metric-value">{report_data.duration_ms} ms</div>
            </div>
            <div class="metric">
                <div class="metric-label">Quality Score</div>
                <div class="metric-value">{report_data.quality_score:.2f}</div>
            </div>
        </div>
"""
            
            # Errors section
            if report_data.errors:
                html += '<h2>Errors</h2><div class="errors">'
                for error in report_data.errors[:50]:
                    html += f'<div class="error-item">{error}</div>'
                if len(report_data.errors) > 50:
                    html += f'<div class="error-item">... and {len(report_data.errors) - 50} more errors</div>'
                html += '</div>'
            
            # Warnings section
            if report_data.warnings:
                html += '<h2>Warnings</h2><div class="warnings">'
                for warning in report_data.warnings[:50]:
                    html += f'<div class="warning-item">{warning}</div>'
                if len(report_data.warnings) > 50:
                    html += f'<div class="warning-item">... and {len(report_data.warnings) - 50} more warnings</div>'
                html += '</div>'
            
            # Cards table (if available and small count)
            if report_data.cards and len(report_data.cards) <= 100:
                html += '<h2>Imported Cards</h2><table><thead><tr>'
                
                # Get columns
                columns = set()
                for card in report_data.cards[:10]:
                    columns.update(card.keys())
                columns = sorted(columns)
                
                for col in columns:
                    html += f'<th>{col}</th>'
                html += '</tr></thead><tbody>'
                
                # Add rows (mask sensitive data)
                for card in report_data.cards:
                    html += '<tr>'
                    for col in columns:
                        value = card.get(col, '')
                        if col in ['number', 'cvv', 'cvc']:
                            value = '***'
                        html += f'<td>{value}</td>'
                    html += '</tr>'
                
                html += '</tbody></table>'
            
            html += """
    </div>
</body>
</html>
"""
            
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(html)
            
            logger.info(f"Exported HTML report: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting HTML: {e}")
            return False
    
    def export_json(
        self,
        report_data: ImportReportData,
        output_path: Path
    ) -> bool:
        """
        Export import report as JSON.
        
        Args:
            report_data: ImportReportData with full details
            output_path: Path to output JSON file
            
        Returns:
            True if export successful
        """
        try:
            import json
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Mask sensitive data in cards
            masked_data = report_data.to_dict()
            if 'cards' in masked_data:
                for card in masked_data['cards']:
                    if 'number' in card:
                        card['number'] = '***'
                    if 'cvv' in card or 'cvc' in card:
                        card['cvv'] = card.get('cvv', '***')
                        card['cvc'] = card.get('cvc', '***')
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(masked_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Exported JSON report: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting JSON: {e}")
            return False


# Convenience functions
def export_report(
    import_result: CardManagerResult,
    import_id: str,
    file_path: str,
    output_path: Path,
    format: str = "csv"
) -> bool:
    """Export an import report."""
    exporter = ImportReportExporter()
    
    if format == "csv":
        return exporter.export_csv(import_result, import_id, file_path, output_path)
    elif format == "json":
        report_data = ImportReportData(
            import_id=import_id,
            timestamp=datetime.utcnow().isoformat() + "Z",
            file_name=file_path,
            file_format=import_result.format_detected,
            imported=import_result.imported,
            skipped=import_result.skipped,
            errors=import_result.errors,
            warnings=import_result.warnings,
            duplicates_found=import_result.duplicates_found,
            duration_ms=import_result.duration_ms,
            quality_score=import_result.quality_score
        )
        return exporter.export_json(report_data, output_path)
    
    return False
