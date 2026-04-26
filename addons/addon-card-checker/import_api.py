"""
Import API - Multi-format import endpoints for Card Checker.
Phase 6: API Endpoints for import multi-format feature.
"""

import os
import logging
import time
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict

from flask import Blueprint, request, jsonify, current_app, Response
from werkzeug.utils import secure_filename

from .constants import is_success

logger = logging.getLogger("addon-card-checker.import_api")

# Create blueprint
bp = Blueprint('card_checker_import', __name__, url_prefix='/api/card-checker')


def get_managers():
    """Get managers from app context."""
    ext = current_app.extensions.get('card_checker', {})
    return {
        'card_manager': ext.get('card_manager'),
        'profile_generator': ext.get('profile_generator'),
        'test_runner': ext.get('test_runner'),
        'result_tracker': ext.get('result_tracker'),
        'config': ext.get('config', {})
    }


def get_import_modules():
    """Get import-related modules."""
    ext = current_app.extensions.get('card_checker', {})
    return {
        'format_detector': ext.get('format_detector'),
        'import_queue': ext.get('import_queue'),
        'import_security': ext.get('import_security'),
        'custom_validator': ext.get('custom_validator'),
        'card_quality_scorer': ext.get('card_quality_scorer'),
        'import_history': ext.get('import_history'),
        'import_template_manager': ext.get('import_template_manager'),
        'import_metrics': ext.get('import_metrics'),
        'import_report_exporter': ext.get('import_report_exporter'),
        'import_alert_manager': ext.get('import_alert_manager'),
    }


@dataclass
class ImportResult:
    """Result of an import operation."""
    import_id: str
    file_name: str
    format_detected: str
    confidence: float
    imported: int = 0
    skipped: int = 0
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    duration_ms: int = 0
    dry_run: bool = False
    sample_rows: List[Dict] = field(default_factory=list)
    quality_score: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


# ==================== Import Analysis ====================

@bp.route('/cards/analyze', methods=['POST'])
def analyze_file():
    """
    Analyze a file to detect its format and provide preview.
    
    Request: multipart/form-data with 'file' field
    Response: FormatDetectionResult with sample rows
    """
    managers = get_managers()
    card_manager = managers['card_manager']
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    # Security validation
    import_modules = get_import_modules()
    import_security = import_modules.get('import_security')
    
    if import_security:
        # Validate file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > import_security.MAX_FILE_SIZE:
            return jsonify({
                "error": f"File too large (max {import_security.MAX_FILE_SIZE / 1024 / 1024}MB)"
            }), 400
        
        # Validate file extension
        if not import_security.validate_file(file.filename):
            return jsonify({"error": "File type not allowed"}), 400
    
    # Save temporarily
    filename = secure_filename(file.filename)
    temp_dir = Path(current_app.root_path) / "temp" / "import"
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    # Add timestamp to avoid conflicts
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    temp_filename = f"{timestamp}_{filename}"
    temp_path = temp_dir / temp_filename
    
    try:
        file.save(str(temp_path))
        
        # Detect format
        format_detector = import_modules.get('format_detector')
        
        if not format_detector:
            # Fallback to basic detection if format_detector not available
            from .format_detector import FormatDetector
            format_detector = FormatDetector()
        
        detection_result = format_detector.detect_format(str(temp_path))
        
        # Get quality scorer if available
        quality_scorer = import_modules.get('card_quality_scorer')
        if quality_scorer and detection_result.sample_rows:
            # Calculate quality score for sample
            quality_result = quality_scorer.score_batch(detection_result.sample_rows)
            detection_result.quality_score = quality_result.get('avg_score', 0.0)
        
        # Check for alerts
        alert_manager = import_modules.get('import_alert_manager')
        alerts = []
        if alert_manager and detection_result.row_count > 0:
            # Create a mock import result for alert checking
            mock_result = {
                'total': detection_result.row_count,
                'imported': detection_result.row_count,
                'skipped': 0,
                'errors': len(detection_result.errors),
                'format': detection_result.format.value
            }
            alerts = alert_manager.check_anomalies(mock_result)
        
        response_data = detection_result.to_dict()
        response_data['alerts'] = alerts
        response_data['file_name'] = filename
        response_data['file_size'] = file_size
        
        return jsonify(response_data)
        
    except Exception as e:
        logger.error(f"Error analyzing file: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        # Cleanup
        if temp_path.exists():
            try:
                temp_path.unlink()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
# ==================== Import Operations ====================

@bp.route('/cards/import', methods=['POST'])
def import_cards_v2():
    """
    Import cards from file with format auto-detection.
    
    Request parameters:
    - file: The file to import (multipart/form-data)
    - dry_run: If true, analyze only without importing (default: false)
    - skip_duplicates: Skip duplicate cards (default: true)
    - validate_rules: Apply validation rules (default: true)
    - batch_size: Number of cards per batch (default: 500)
    
    Response: ImportResult with statistics
    """
    managers = get_managers()
    card_manager = managers.get('card_manager')
    
    if not card_manager:
        return jsonify({"error": "Card manager not available"}), 500
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    # Parse options
    dry_run = request.form.get('dry_run', 'false').lower() == 'true'
    skip_duplicates = request.form.get('skip_duplicates', 'true').lower() == 'true'
    validate_rules = request.form.get('validate_rules', 'true').lower() == 'true'
    batch_size = int(request.form.get('batch_size', 500))
    
    import_modules = get_import_modules()
    import_security = import_modules.get('import_security')
    
    # Security validation
    if import_security:
        # Check rate limit
        user_id = request.remote_addr  # Simple IP-based rate limiting
        if not import_security.check_rate_limit(user_id):
            return jsonify({"error": "Rate limit exceeded"}), 429
        
        # Validate file size
        file.seek(0, os.SEEK_END)
        file_size = file.tell()
        file.seek(0)
        
        if file_size > import_security.MAX_FILE_SIZE:
            return jsonify({
                "error": f"File too large (max {import_security.MAX_FILE_SIZE / 1024 / 1024}MB)"
            }), 400
        
        # Validate file extension
        valid, message = import_security.validate_file(file.filename)
        if not valid:
            return jsonify({"error": message}), 400
    
    # Save temporarily
    filename = secure_filename(file.filename)
    temp_dir = Path(current_app.root_path) / "temp" / "import"
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    temp_filename = f"{timestamp}_{filename}"
    temp_path = temp_dir / temp_filename
    
    import_id = f"import_{uuid.uuid4().hex[:12]}"
    start_time = time.time()
    
    try:
        file.save(str(temp_path))
        
        # Detect format
        format_detector = import_modules.get('format_detector')
        if format_detector:
            detection = format_detector.detect_format(str(temp_path))
        else:
            from .format_detector import FormatDetector
            detector = FormatDetector()
            detection = detector.detect_format(str(temp_path))
        
        # Save snapshot for rollback if not dry run
        if not dry_run:
            import_history = import_modules.get('import_history')
            if import_history:
                cards_before = card_manager.count()
            else:
                cards_before = 0
        
        # Perform import
        if hasattr(card_manager, 'import_smart'):
            # Use the new import_smart method
            result = card_manager.import_smart(
                str(temp_path),
                dry_run=dry_run,
                skip_duplicates=skip_duplicates,
                validate=validate_rules,
                batch_size=batch_size
            )
        else:
            # Fallback to import_auto
            imported, skipped, errors = card_manager.import_auto(str(temp_path))
            result = {
                'imported': imported,
                'skipped': skipped,
                'errors': errors
            }
        
        # Calculate duration
        duration_ms = int((time.time() - start_time) * 1000)
        
        # Create import result
        import_result = ImportResult(
            import_id=import_id,
            file_name=filename,
            format_detected=detection.format.value,
            confidence=detection.confidence,
            imported=result.get('imported', 0),
            skipped=result.get('skipped', 0),
            errors=result.get('errors', []),
            warnings=result.get('warnings', []),
            duration_ms=duration_ms,
            dry_run=dry_run,
            sample_rows=detection.sample_rows[:10],  # Limit sample
            quality_score=detection.quality_score,
            metadata={
                'row_count': detection.row_count,
                'encoding': detection.encoding,
                'separator': detection.separator,
                'has_header': detection.has_header
            }
        )
        
        # Save to history
        if not dry_run:
            import_history = import_modules.get('import_history')
            if import_history:
                import_history.save_snapshot(
                    import_id,
                    cards_before,
                    result.get('imported', 0)
                )
        
        # Record metrics
        import_metrics = import_modules.get('import_metrics')
        if import_metrics:
            import_metrics.record_import(
                detection.format.value,
                result.get('imported', 0),
                result.get('skipped', 0),
                duration_ms
            )
        
        # Log audit
        import_audit_logger = import_modules.get('import_audit_logger')
        if import_audit_logger:
            import_audit_logger.log_import({
                'timestamp': datetime.utcnow().isoformat() + "Z",
                'import_id': import_id,
                'user_id': request.remote_addr,
                'file_name': filename,
                'format': detection.format.value,
                'cards_imported': result.get('imported', 0),
                'cards_skipped': result.get('skipped', 0),
                'errors_count': len(result.get('errors', [])),
                'dry_run': dry_run,
                'duration_ms': duration_ms
            })
        
        # Check for alerts
        import_alert_manager = import_modules.get('import_alert_manager')
        alerts = []
        if import_alert_manager:
            alerts = import_alert_manager.check_anomalies({
                'total': detection.row_count,
                'imported': result.get('imported', 0),
                'skipped': result.get('skipped', 0),
                'errors': len(result.get('errors', [])),
                'format': detection.format.value
            })
            import_result.alerts = alerts
        
        return jsonify(import_result.to_dict())
        
    except Exception as e:
        logger.error(f"Error importing file: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        # Cleanup
        if temp_path.exists():
            try:
                temp_path.unlink()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
@bp.route('/cards/import/batch', methods=['POST'])
def import_cards_batch():
    """
    Import cards from multiple files.
    
    Request: multipart/form-data with multiple 'files' field
    Response: BatchImportResult with results per file
    """
    managers = get_managers()
    card_manager = managers.get('card_manager')
    
    if not card_manager:
        return jsonify({"error": "Card manager not available"}), 500
    
    if 'files' not in request.files:
        return jsonify({"error": "No files provided"}), 400
    
    files = request.files.getlist('files')
    if not files:
        return jsonify({"error": "No files selected"}), 400
    
    # Parse options
    dry_run = request.form.get('dry_run', 'false').lower() == 'true'
    skip_duplicates = request.form.get('skip_duplicates', 'true').lower() == 'true'
    
    import_modules = get_import_modules()
    import_security = import_modules.get('import_security')
    
    batch_id = f"batch_{uuid.uuid4().hex[:12]}"
    results = []
    total_imported = 0
    total_skipped = 0
    total_errors = 0
    
    temp_dir = Path(current_app.root_path) / "temp" / "import" / batch_id
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    try:
        for file in files:
            if file.filename == '':
                continue
            
            filename = secure_filename(file.filename)
            temp_path = temp_dir / filename
            
            import_id = f"{batch_id}_{uuid.uuid4().hex[:8]}"
            start_time = time.time()
            
            try:
                file.save(str(temp_path))
                
                # Detect format
                format_detector = import_modules.get('format_detector')
                if format_detector:
                    detection = format_detector.detect_format(str(temp_path))
                else:
                    from .format_detector import FormatDetector
                    detector = FormatDetector()
                    detection = detector.detect_format(str(temp_path))
                
                # Import
                if hasattr(card_manager, 'import_smart'):
                    result = card_manager.import_smart(
                        str(temp_path),
                        dry_run=dry_run,
                        skip_duplicates=skip_duplicates
                    )
                else:
                    imported, skipped, errors = card_manager.import_auto(str(temp_path))
                    result = {
                        'imported': imported,
                        'skipped': skipped,
                        'errors': errors
                    }
                
                duration_ms = int((time.time() - start_time) * 1000)
                
                file_result = {
                    'file_name': filename,
                    'import_id': import_id,
                    'status': 'success',
                    'format_detected': detection.format.value,
                    'confidence': detection.confidence,
                    'imported': result.get('imported', 0),
                    'skipped': result.get('skipped', 0),
                    'errors': result.get('errors', [])[:5],  # Limit errors
                    'duration_ms': duration_ms
                }
                
                total_imported += result.get('imported', 0)
                total_skipped += result.get('skipped', 0)
                total_errors += len(result.get('errors', []))
                
            except Exception as e:
                file_result = {
                    'file_name': filename,
                    'import_id': import_id,
                    'status': 'error',
                    'error': str(e)
                }
                total_errors += 1
            
            results.append(file_result)
        
        return jsonify({
            'batch_id': batch_id,
            'total_files': len(results),
            'successful': sum(1 for r in results if is_success(r.get('status', ''))),
            'failed': sum(1 for r in results if r.get('status') == 'error'),
            'total_imported': total_imported,
            'total_skipped': total_skipped,
            'total_errors': total_errors,
            'dry_run': dry_run,
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error in batch import: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        # Cleanup
        if temp_dir.exists():
            try:
                import shutil
                shutil.rmtree(temp_dir)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
# ==================== Import Reports ====================

@bp.route('/cards/import/report', methods=['GET'])
def export_import_report():
    """
    Export an import report.
    
    Query parameters:
    - import_id: The import ID to generate report for
    - format: Export format (csv or pdf, default: csv)
    
    Response: File download
    """
    import_id = request.args.get('import_id')
    format_type = request.args.get('format', 'csv')
    
    if not import_id:
        return jsonify({"error": "import_id required"}), 400
    
    if format_type not in ('csv', 'pdf'):
        return jsonify({"error": "format must be 'csv' or 'pdf'"}), 400
    
    import_modules = get_import_modules()
    import_history = import_modules.get('import_history')
    import_report_exporter = import_modules.get('import_report_exporter')
    
    if not import_history:
        return jsonify({"error": "Import history not available"}), 500
    
    # Get import details
    import_details = import_history.get_import_details(import_id)
    if not import_details:
        return jsonify({"error": "Import not found"}), 404
    
    # Generate report
    temp_dir = Path(current_app.root_path) / "temp" / "reports"
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    
    try:
        if format_type == 'csv':
            if not import_report_exporter:
                # Fallback CSV generation
                output_path = temp_dir / f"import_report_{import_id}_{timestamp}.csv"
                import csv
                
                with open(output_path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(['Metric', 'Value'])
                    for key, value in import_details.items():
                        writer.writerow([key, value])
            else:
                output_path = temp_dir / f"import_report_{import_id}_{timestamp}.csv"
                import_report_exporter.export_csv(import_details, str(output_path))
            
            mimetype = 'text/csv'
            download_name = f"import_report_{import_id}.csv"
        
        else:  # pdf
            if not import_report_exporter:
                return jsonify({"error": "PDF export not available"}), 501
            
            output_path = temp_dir / f"import_report_{import_id}_{timestamp}.pdf"
            import_report_exporter.export_pdf(import_details, str(output_path))
            
            mimetype = 'application/pdf'
            download_name = f"import_report_{import_id}.pdf"
        
        # Read and return file
        with open(output_path, 'rb') as f:
            content = f.read()
        
        # Cleanup
        output_path.unlink()
        
        return Response(
            content,
            mimetype=mimetype,
            headers={
                'Content-Disposition': f'attachment;filename="{download_name}"'
            }
        )
        
    except Exception as e:
        logger.error(f"Error generating report: {e}")
        return jsonify({"error": str(e)}), 500


# ==================== Validation Rules ====================

@bp.route('/cards/import/validate/rules', methods=['GET'])
def get_validation_rules():
    """
    Get configured validation rules.
    
    Response: List of validation rules
    """
    import_modules = get_import_modules()
    custom_validator = import_modules.get('custom_validator')
    
    if not custom_validator:
        # Return default rules
        default_rules = [
            {
                'name': 'luhn_check',
                'field': 'number',
                'enabled': True,
                'severity': 'error'
            },
            {
                'name': 'not_expired',
                'field': 'expiry',
                'enabled': True,
                'severity': 'error'
            },
            {
                'name': 'cvv_length',
                'field': 'cvv',
                'enabled': True,
                'severity': 'error'
            },
            {
                'name': 'no_test_cards',
                'field': 'number',
                'enabled': True,
                'severity': 'warning'
            }
        ]
        return jsonify({'rules': default_rules})
    
    rules_config = custom_validator.get_rules_config()
    return jsonify(rules_config)


@bp.route('/cards/import/validate/rules', methods=['PUT'])
def update_validation_rules():
    """
    Update validation rules configuration.
    
    Request body: JSON with rules configuration
    Response: Updated rules
    """
    import_modules = get_import_modules()
    custom_validator = import_modules.get('custom_validator')
    
    if not custom_validator:
        return jsonify({"error": "Custom validator not available"}), 500
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    # Update rules
    if 'enable' in data:
        rule_name = data['enable']
        custom_validator.toggle_rule(rule_name, True)
    
    if 'disable' in data:
        rule_name = data['disable']
        custom_validator.toggle_rule(rule_name, False)
    
    if 'add' in data:
        rule_data = data['add']
        custom_validator.add_rule(
            name=rule_data.get('name'),
            field=rule_data.get('field'),
            check=rule_data.get('check'),
            severity=rule_data.get('severity', 'error')
        )
    
    if 'remove' in data:
        rule_name = data['remove']
        custom_validator.remove_rule(rule_name)
    
    return jsonify(custom_validator.get_rules_config())


# ==================== Import History ====================

@bp.route('/cards/import/history', methods=['GET'])
def get_import_history():
    """
    Get import history with pagination.
    
    Query parameters:
    - limit: Number of entries per page (default: 50)
    - offset: Page offset (default: 0)
    - format: Filter by format
    - status: Filter by status
    
    Response: Paginated import history
    """
    import_modules = get_import_modules()
    import_history = import_modules.get('import_history')
    
    if not import_history:
        return jsonify({"error": "Import history not available"}), 500
    
    limit = int(request.args.get('limit', 50))
    offset = int(request.args.get('offset', 0))
    format_filter = request.args.get('format')
    status_filter = request.args.get('status')
    
    history = import_history.get_history(
        limit=limit,
        offset=offset,
        format_filter=format_filter,
        status_filter=status_filter
    )
    
    return jsonify(history)


@bp.route('/cards/import/history/<import_id>/rollback', methods=['POST'])
def rollback_import(import_id: str):
    """
    Rollback a specific import.
    
    Response: Rollback result
    """
    import_modules = get_import_modules()
    import_history = import_modules.get('import_history')
    card_manager = get_managers().get('card_manager')
    
    if not import_history:
        return jsonify({"error": "Import history not available"}), 500
    
    if not card_manager:
        return jsonify({"error": "Card manager not available"}), 500
    
    try:
        removed_count = import_history.rollback(import_id, card_manager)
        
        return jsonify({
            'success': True,
            'import_id': import_id,
            'removed_count': removed_count
        })
    except Exception as e:
        logger.error(f"Error rolling back import: {e}")
        return jsonify({"error": str(e)}), 500


# ==================== Import Templates ====================

@bp.route('/cards/import/templates', methods=['GET'])
def get_import_templates():
    """
    Get all import templates.
    
    Response: List of templates
    """
    import_modules = get_import_modules()
    template_manager = import_modules.get('import_template_manager')
    
    if not template_manager:
        return jsonify({"error": "Template manager not available"}), 500
    
    templates = template_manager.list_templates()
    
    return jsonify({
        'templates': [t.to_dict() for t in templates],
        'count': len(templates)
    })


@bp.route('/cards/import/templates', methods=['POST'])
def create_import_template():
    """
    Create a new import template.
    
    Request body: Template configuration
    Response: Created template
    """
    import_modules = get_import_modules()
    template_manager = import_modules.get('import_template_manager')
    
    if not template_manager:
        return jsonify({"error": "Template manager not available"}), 500
    
    data = request.get_json()
    if not data:
        return jsonify({"error": "No data provided"}), 400
    
    try:
        from .import_template_manager import ImportTemplate
        
        template = ImportTemplate(
            name=data.get('name'),
            format=data.get('format'),
            separator=data.get('separator'),
            mapping=data.get('mapping', {}),
            has_header=data.get('has_header', False),
            options=data.get('options', {})
        )
        
        template_manager.save_template(template)
        
        return jsonify(template.to_dict()), 201
        
    except Exception as e:
        logger.error(f"Error creating template: {e}")
        return jsonify({"error": str(e)}), 500


@bp.route('/cards/import/templates/<template_name>', methods=['DELETE'])
def delete_import_template(template_name: str):
    """
    Delete an import template.
    
    Response: Deletion result
    """
    import_modules = get_import_modules()
    template_manager = import_modules.get('import_template_manager')
    
    if not template_manager:
        return jsonify({"error": "Template manager not available"}), 500
    
    success = template_manager.delete_template(template_name)
    
    if not success:
        return jsonify({"error": "Template not found"}), 404
    
    return jsonify({
        'success': True,
        'deleted': template_name
    })


@bp.route('/cards/import/templates/<template_name>/apply', methods=['POST'])
def apply_import_template(template_name: str):
    """
    Apply a template to a file import.
    
    Request: multipart/form-data with 'file' field
    Response: Import result with template applied
    """
    import_modules = get_import_modules()
    template_manager = import_modules.get('import_template_manager')
    
    if not template_manager:
        return jsonify({"error": "Template manager not available"}), 500
    
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400
    
    # Save temporarily
    filename = secure_filename(file.filename)
    temp_dir = Path(current_app.root_path) / "temp" / "import"
    temp_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    temp_filename = f"{timestamp}_{filename}"
    temp_path = temp_dir / temp_filename
    
    try:
        file.save(str(temp_path))
        
        # Apply template
        result = template_manager.apply_template(template_name, str(temp_path))
        
        return jsonify(result.to_dict())
        
    except Exception as e:
        logger.error(f"Error applying template: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        # Cleanup
        if temp_path.exists():
            try:
                temp_path.unlink()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
# ==================== Import Metrics ====================

@bp.route('/cards/import/metrics', methods=['GET'])
def get_import_metrics():
    """
    Get import metrics and dashboard data.
    
    Response: Dashboard metrics
    """
    import_modules = get_import_modules()
    import_metrics = import_modules.get('import_metrics')
    
    if not import_metrics:
        return jsonify({"error": "Import metrics not available"}), 500
    
    dashboard_data = import_metrics.get_dashboard_data()
    
    return jsonify(dashboard_data)


# ==================== Import Queue Status ====================

@bp.route('/cards/import/queue/status', methods=['GET'])
def get_import_queue_status():
    """
    Get current import queue status.
    
    Response: Queue status with active jobs
    """
    import_modules = get_import_modules()
    import_queue = import_modules.get('import_queue')
    
    if not import_queue:
        return jsonify({
            'available': False,
            'active_jobs': [],
            'pending_jobs': 0
        })
    
    status = import_queue.get_status()
    
    return jsonify(status)


@bp.route('/cards/import/queue/<job_id>', methods=['GET'])
def get_import_job_status(job_id: str):
    """
    Get status of a specific import job.
    
    Response: Job status with progress
    """
    import_modules = get_import_modules()
    import_queue = import_modules.get('import_queue')
    
    if not import_queue:
        return jsonify({"error": "Import queue not available"}), 500
    
    job_status = import_queue.get_job_status(job_id)
    
    if not job_status:
        return jsonify({"error": "Job not found"}), 404
    
    return jsonify(job_status)


@bp.route('/cards/import/queue/<job_id>/cancel', methods=['POST'])
def cancel_import_job(job_id: str):
    """
    Cancel an active import job.
    
    Response: Cancellation result
    """
    import_modules = get_import_modules()
    import_queue = import_modules.get('import_queue')
    
    if not import_queue:
        return jsonify({"error": "Import queue not available"}), 500
    
    success = import_queue.cancel_job(job_id)
    
    if not success:
        return jsonify({"error": "Job not found or cannot be cancelled"}), 404
    
    return jsonify({
        'success': True,
        'job_id': job_id,
        'status': 'cancelled'
    })
