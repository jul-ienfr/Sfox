"""
Import Template Manager - Save and apply import templates.
Templates define column mappings and import preferences for different file formats.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.import_template_manager")


class TemplateFormat(Enum):
    """Supported template formats."""
    CSV = "csv"
    EXCEL = "excel"
    JSON = "json"
    EMOJI_KV = "emoji_kv"
    FIXED_WIDTH = "fixed_width"
    CUSTOM = "custom"


@dataclass
class ColumnMapping:
    """Mapping from source column to card field."""
    source_column: str
    target_field: str
    required: bool = True
    default_value: str = ""
    transform: Optional[str] = None  # e.g., "uppercase", "lowercase", "trim"


@dataclass
class ImportTemplate:
    """Import template configuration."""
    name: str
    format: TemplateFormat
    description: str = ""
    separator: str = ","  # For CSV formats
    has_header: bool = True
    column_mappings: List[ColumnMapping] = field(default_factory=list)
    skip_rows: int = 0
    encoding: str = "utf-8"
    normalize: bool = True
    validate: bool = True
    skip_duplicates: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""
    
    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
        if not self.updated_at:
            self.updated_at = self.created_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'name': self.name,
            'format': self.format.value,
            'description': self.description,
            'separator': self.separator,
            'has_header': self.has_header,
            'column_mappings': [
                {
                    'source_column': m.source_column,
                    'target_field': m.target_field,
                    'required': m.required,
                    'default_value': m.default_value,
                    'transform': m.transform
                }
                for m in self.column_mappings
            ],
            'skip_rows': self.skip_rows,
            'encoding': self.encoding,
            'normalize': self.normalize,
            'validate': self.validate,
            'skip_duplicates': self.skip_duplicates,
            'metadata': self.metadata,
            'created_at': self.created_at,
            'updated_at': self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ImportTemplate':
        """Create from dictionary."""
        mappings = [
            ColumnMapping(**m)
            for m in data.get('column_mappings', [])
        ]
        
        return cls(
            name=data['name'],
            format=TemplateFormat(data.get('format', 'csv')),
            description=data.get('description', ''),
            separator=data.get('separator', ','),
            has_header=data.get('has_header', True),
            column_mappings=mappings,
            skip_rows=data.get('skip_rows', 0),
            encoding=data.get('encoding', 'utf-8'),
            normalize=data.get('normalize', True),
            validate=data.get('validate', True),
            skip_duplicates=data.get('skip_duplicates', True),
            metadata=data.get('metadata', {}),
            created_at=data.get('created_at', ''),
            updated_at=data.get('updated_at', '')
        )


class ImportTemplateManager:
    """
    Manages import templates for different file formats.
    
    Features:
    - Save/load templates
    - Apply templates to files
    - Auto-generate templates from detected format
    - Built-in templates for common formats
    """
    
    DEFAULT_TEMPLATES_DIR = "data/import_templates"
    TEMPLATES_FILE = "data/import_templates/index.json"
    
    # Built-in templates
    BUILTIN_TEMPLATES = {
        "csv_standard": ImportTemplate(
            name="csv_standard",
            format=TemplateFormat.CSV,
            description="Standard CSV with columns: number,expiry_month,expiry_year,cvv,cardholder_name",
            separator=",",
            has_header=True,
            column_mappings=[
                ColumnMapping("number", "number", True),
                ColumnMapping("expiry_month", "expiry_month", True),
                ColumnMapping("expiry_year", "expiry_year", True),
                ColumnMapping("cvv", "cvv", True),
                ColumnMapping("cardholder_name", "cardholder_name", False)
            ]
        ),
        "csv_pipe": ImportTemplate(
            name="csv_pipe",
            format=TemplateFormat.CSV,
            description="Pipe-separated format: number|exp_month|exp_year|cvv|name",
            separator="|",
            has_header=False,
            column_mappings=[
                ColumnMapping("col0", "number", True),
                ColumnMapping("col1", "expiry_month", True),
                ColumnMapping("col2", "expiry_year", True),
                ColumnMapping("col3", "cvv", True),
                ColumnMapping("col4", "cardholder_name", False)
            ]
        ),
        "csv_semicolon": ImportTemplate(
            name="csv_semicolon",
            format=TemplateFormat.CSV,
            description="Semicolon-separated format (European)",
            separator=";",
            has_header=True,
            column_mappings=[
                ColumnMapping("number", "number", True),
                ColumnMapping("expiry_month", "expiry_month", True),
                ColumnMapping("expiry_year", "expiry_year", True),
                ColumnMapping("cvv", "cvv", True),
                ColumnMapping("cardholder_name", "cardholder_name", False)
            ]
        ),
        "emoji_simple": ImportTemplate(
            name="emoji_simple",
            format=TemplateFormat.EMOJI_KV,
            description="Emoji-based format with 💳, 📅, 🔒, 👤 emojis"
        ),
        "json_standard": ImportTemplate(
            name="json_standard",
            format=TemplateFormat.JSON,
            description="Standard JSON array format with card objects"
        ),
    }
    
    def __init__(self, templates_dir: Optional[str] = None):
        """
        Initialize ImportTemplateManager.
        
        Args:
            templates_dir: Directory for template storage
        """
        self.templates_dir = Path(templates_dir or self.DEFAULT_TEMPLATES_DIR)
        self.templates_file = Path(self.TEMPLATES_FILE)
        self._templates: Dict[str, ImportTemplate] = {}
        
        # Create directory
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        
        # Load templates
        self._load_templates()
    
    def save_template(self, template: ImportTemplate) -> bool:
        """
        Save a template.
        
        Args:
            template: Template to save
            
        Returns:
            True if save successful
        """
        try:
            # Update timestamp
            template.updated_at = datetime.utcnow().isoformat() + "Z"
            
            # Save to individual file
            template_file = self.templates_dir / f"{template.name}.json"
            with open(template_file, 'w', encoding='utf-8') as f:
                json.dump(template.to_dict(), f, indent=2)
            
            # Update index
            self._templates[template.name] = template
            self._save_index()
            
            logger.info(f"Saved template: {template.name}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving template: {e}")
            return False
    
    def get_template(self, name: str) -> Optional[ImportTemplate]:
        """
        Get a template by name.
        
        Args:
            name: Template name
            
        Returns:
            ImportTemplate if found, None otherwise
        """
        return self._templates.get(name)
    
    def list_templates(self) -> List[ImportTemplate]:
        """
        List all available templates.
        
        Returns:
            List of templates
        """
        return list(self._templates.values())
    
    def delete_template(self, name: str) -> bool:
        """
        Delete a template.
        
        Args:
            name: Template name
            
        Returns:
            True if deleted successfully
        """
        if name not in self._templates:
            return False
        
        # Don't delete built-in templates
        if name in self.BUILTIN_TEMPLATES:
            logger.warning(f"Cannot delete built-in template: {name}")
            return False
        
        try:
            # Remove file
            template_file = self.templates_dir / f"{name}.json"
            template_file.unlink(missing_ok=True)
            
            # Remove from index
            del self._templates[name]
            self._save_index()
            
            logger.info(f"Deleted template: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting template: {e}")
            return False
    
    def apply_template(
        self,
        template_name: str,
        file_path: str,
        card_manager
    ) -> Dict[str, Any]:
        """
        Apply a template to import a file.
        
        Args:
            template_name: Name of template to apply
            file_path: Path to file to import
            card_manager: CardManager instance
            
        Returns:
            Import result dictionary
        """
        template = self.get_template(template_name)
        if not template:
            return {
                'success': False,
                'error': f'Template not found: {template_name}'
            }
        
        # For emoji and JSON formats, use standard import
        if template.format in [TemplateFormat.EMOJI_KV, TemplateFormat.JSON]:
            result = card_manager.import_smart(
                file_path,
                dry_run=False,
                skip_duplicates=template.skip_duplicates,
                normalize=template.normalize,
                validate=template.validate
            )
            return {'success': True, **result.to_dict()}
        
        # For CSV formats, use the template settings
        # This is a simplified implementation
        return {
            'success': False,
            'error': f'Template-based import for {template.format.value} requires implementation'
        }
    
    def create_template_from_detection(
        self,
        name: str,
        detection_result: Any,
        sample_data: Optional[List[Dict[str, str]]] = None
    ) -> ImportTemplate:
        """
        Auto-create a template from format detection result.
        
        Args:
            name: Template name
            detection_result: FormatDetectionResult from FormatDetector
            sample_data: Optional sample data for column detection
            
        Returns:
            Created ImportTemplate
        """
        # Determine format
        format_map = {
            'csv_pipe': TemplateFormat.CSV,
            'csv_comma': TemplateFormat.CSV,
            'csv_semicolon': TemplateFormat.CSV,
            'csv_tab': TemplateFormat.CSV,
            'csv_space': TemplateFormat.CSV,
            'csv_colon': TemplateFormat.CSV,
            'emoji_kv': TemplateFormat.EMOJI_KV,
            'json': TemplateFormat.JSON,
            'json_lines': TemplateFormat.JSON,
        }
        
        detected_format = format_map.get(
            detection_result.format.value,
            TemplateFormat.CUSTOM
        )
        
        # Create column mappings from detected fields
        mappings = []
        if sample_data and sample_data[0]:
            for i, field in enumerate(detection_result.detected_fields):
                mappings.append(ColumnMapping(
                    source_column=field,
                    target_field=field,
                    required=i < 3  # First 3 fields required
                ))
        elif detection_result.detected_fields:
            for i, field in enumerate(detection_result.detected_fields):
                mappings.append(ColumnMapping(
                    source_column=field,
                    target_field=field,
                    required=i < 3
                ))
        
        # Determine separator for CSV formats
        separator_map = {
            'csv_pipe': '|',
            'csv_comma': ',',
            'csv_semicolon': ';',
            'csv_tab': '\t',
            'csv_space': ' ',
            'csv_colon': ':',
        }
        
        template = ImportTemplate(
            name=name,
            format=detected_format,
            description=f"Auto-generated from {detection_result.format.value} detection",
            separator=separator_map.get(
                detection_result.format.value,
                ','
            ),
            has_header=detection_result.has_header,
            column_mappings=mappings,
            encoding=detection_result.encoding,
            normalize=True,
            validate=True,
            skip_duplicates=True
        )
        
        return template
    
    def export_template(self, name: str, output_file: Path) -> bool:
        """
        Export a template to a file.
        
        Args:
            name: Template name
            output_file: Output file path
            
        Returns:
            True if export successful
        """
        template = self.get_template(name)
        if not template:
            return False
        
        try:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(template.to_dict(), f, indent=2)
            
            logger.info(f"Exported template: {name} to {output_file}")
            return True
            
        except Exception as e:
            logger.error(f"Error exporting template: {e}")
            return False
    
    def import_template(self, file_path: Path, name: Optional[str] = None) -> bool:
        """
        Import a template from a file.
        
        Args:
            file_path: Path to template file
            name: Optional new name for template
            
        Returns:
            True if import successful
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            template = ImportTemplate.from_dict(data)
            
            # Override name if provided
            if name:
                template.name = name
            
            return self.save_template(template)
            
        except Exception as e:
            logger.error(f"Error importing template: {e}")
            return False
    
    def _load_templates(self):
        """Load templates from disk."""
        # First load built-in templates
        self._templates = self.BUILTIN_TEMPLATES.copy()
        
        # Then load custom templates
        if self.templates_file.exists():
            try:
                with open(self.templates_file, 'r', encoding='utf-8') as f:
                    index_data = json.load(f)
                
                for template_file_name in index_data.get("templates", []):
                    template_file = self.templates_dir / template_file_name
                    if template_file.exists():
                        try:
                            with open(template_file, 'r', encoding='utf-8') as f:
                                template_data = json.load(f)
                            template = ImportTemplate.from_dict(template_data)
                            self._templates[template.name] = template
                        except Exception as e:
                            logger.error(f"Error loading template {template_file_name}: {e}")
                
            except Exception as e:
                logger.error(f"Error loading templates index: {e}")
        
        # Scan directory for any template files not in index
        for template_file in self.templates_dir.glob("*.json"):
            if template_file.name == "index.json":
                continue
            
            template_name = template_file.stem
            if template_name not in self._templates:
                try:
                    with open(template_file, 'r', encoding='utf-8') as f:
                        template_data = json.load(f)
                    template = ImportTemplate.from_dict(template_data)
                    self._templates[template.name] = template
                except Exception as e:
                    logger.error(f"Error loading template {template_file}: {e}")
        
        logger.info(f"Loaded {len(self._templates)} templates")
    
    def _save_index(self):
        """Save templates index to disk."""
        try:
            # Get list of custom template files (not built-in)
            custom_templates = [
                f"{name}.json"
                for name in self._templates.keys()
                if name not in self.BUILTIN_TEMPLATES
            ]
            
            index_data = {
                "updated_at": datetime.utcnow().isoformat() + "Z",
                "templates": custom_templates,
                "builtin_templates": list(self.BUILTIN_TEMPLATES.keys())
            }
            
            self.templates_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.templates_file, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving templates index: {e}")


# Convenience functions
def get_builtin_templates() -> Dict[str, ImportTemplate]:
    """Get all built-in templates."""
    return ImportTemplateManager.BUILTIN_TEMPLATES.copy()


def create_template(
    name: str,
    format_type: str,
    separator: str = ",",
    has_header: bool = True,
    column_mappings: Optional[List[Dict]] = None
) -> bool:
    """Create and save a new template."""
    manager = ImportTemplateManager()
    
    mappings = []
    if column_mappings:
        for m in column_mappings:
            mappings.append(ColumnMapping(
                source_column=m['source_column'],
                target_field=m['target_field'],
                required=m.get('required', True),
                default_value=m.get('default_value', ''),
                transform=m.get('transform')
            ))
    
    template = ImportTemplate(
        name=name,
        format=TemplateFormat(format_type),
        separator=separator,
        has_header=has_header,
        column_mappings=mappings
    )
    
    return manager.save_template(template)
