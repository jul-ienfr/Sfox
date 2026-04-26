"""
Format Detector - Automatic detection of card file formats.
Supports emoji_kv, CSV (various separators), JSON, XML, YAML, Excel, and compressed files.
"""

import re
import json
import logging
from pathlib import Path
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
import hashlib

logger = logging.getLogger("addon-card-checker.format_detector")


class FileFormat(Enum):
    """Supported file formats for card import."""
    EMOJI_KV = "emoji_kv"           # Emoji-based key-value format (e.g., 💳: 1234...)
    KEY_VALUE = "key_value"         # Multi-line key:value format (e.g., Titulaire : Jean Dupont)
    CSV_PIPE = "csv_pipe"           # Pipe-separated values
    CSV_COMMA = "csv_comma"         # Comma-separated values
    CSV_SEMICOLON = "csv_semicolon" # Semicolon-separated values
    CSV_TAB = "csv_tab"             # Tab-separated values
    CSV_SPACE = "csv_space"         # Space-separated values
    CSV_COLON = "csv_colon"         # Colon-separated values
    JSON = "json"                   # JSON format
    JSON_LINES = "json_lines"       # JSON Lines (NDJSON)
    XML = "xml"                     # XML format
    YAML = "yaml"                   # YAML format
    EXCEL = "excel"                 # Excel (.xlsx, .xls)
    UNKNOWN = "unknown"             # Unknown format


@dataclass
class FormatDetectionResult:
    """Result of format detection."""
    format: FileFormat
    confidence: float  # 0.0 to 1.0
    separator: Optional[str] = None  # For CSV formats
    has_header: bool = False
    encoding: str = "utf-8"
    detected_fields: List[str] = field(default_factory=list)
    sample_rows: List[Dict[str, str]] = field(default_factory=list)
    row_count: int = 0
    quality_score: float = 0.0  # 0.0 to 1.0
    errors: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "format": self.format.value,
            "confidence": self.confidence,
            "separator": self.separator,
            "has_header": self.has_header,
            "encoding": self.encoding,
            "detected_fields": self.detected_fields,
            "sample_rows": self.sample_rows,
            "row_count": self.row_count,
            "quality_score": self.quality_score,
            "errors": self.errors,
            "metadata": self.metadata
        }


class FormatDetector:
    """
    Advanced format detector for card import files.
    
    Features:
    - Emoji-based format detection with scoring
    - Automatic separator detection for CSV files
    - JSON/XML/YAML detection
    - Encoding detection with fallbacks
    - Quality scoring for detected data
    """

    # Emoji markers for emoji_kv format
    EMOJI_MARKERS = {
        'card': ['💳', '💎', '🃏', '💼', '📇', '💰', '💵', '💸'],
        'number': ['🔢', '📊', '#', 'num'],
        'expiry': ['📅', '📆', 'cal', 'exp', 'date'],
        'cvv': ['🔒', '🛡️', '🔐', 'cvv', 'cvc', 'sec'],
        'name': ['👤', 'user', 'name', 'holder', 'titulaire'],
        'address': ['🏠', '📍', 'addr', 'address'],
        'zip': ['📮', 'zip', 'postal', 'code'],
        'country': ['🌍', '🏳️', 'country', 'pays'],
    }

    # Field name normalization mapping
    FIELD_MAPPING = {
        'number': ['ccnum', 'numero', 'number', 'num carte', 'num card', 'cc', 'pan', 'num'],
        'expiry': ['expiry', 'exp', 'expiration', 'date', 'valid', 'validite'],
        'cvv': ['cvv', 'cvc', 'cryptogramme', 'crypto', 'sec', 'security'],
        'name': ['name', 'nom', 'holder', 'titulaire', 'proprietaire', 'prenom'],
        'address': ['address', 'addr', 'adresse', 'voie'],
        'zip': ['zip', 'postal', 'cp', 'postcode'],
        'country': ['country', 'pays', 'nation'],
        'city': ['city', 'ville', 'cit'],
        'phone': ['phone', 'tel', 'telephone', 'mobile'],
        'email': ['email', 'mail', 'courriel'],
        'bank': ['banque', 'bank', 'bin info'],
    }

    # Known test card ranges
    TEST_CARD_RANGES = [
        ('4000000000000', '5000000000000'),  # Visa test
        ('5100000000000000', '5600000000000000'),  # Mastercard test
    ]

    # Minimum confidence thresholds
    MIN_CONFIDENCE = 0.5
    HIGH_CONFIDENCE = 0.8

    def __init__(self, max_sample_lines: int = 100, max_file_size_mb: int = 100):
        """
        Initialize FormatDetector.
        
        Args:
            max_sample_lines: Maximum lines to sample for detection
            max_file_size_mb: Maximum file size in MB to process
        """
        self.max_sample_lines = max_sample_lines
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self._cache: Dict[str, FormatDetectionResult] = {}

    def detect_format(self, file_path: str) -> FormatDetectionResult:
        """
        Detect the format of a card file.
        
        Args:
            file_path: Path to the file to analyze
            
        Returns:
            FormatDetectionResult with detected format and metadata
        """
        path = Path(file_path)
        
        # Check cache
        file_hash = self._get_file_hash(path)
        if file_hash in self._cache:
            logger.debug(f"Cache hit for {file_path}")
            return self._cache[file_hash]
        
        # Validate file
        if not path.exists():
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                errors=[f"File not found: {file_path}"]
            )
        
        file_size = path.stat().st_size
        if file_size > self.max_file_size_bytes:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                errors=[f"File too large: {file_size / 1024 / 1024:.1f}MB"]
            )
        
        # Detect encoding
        encoding = self._detect_encoding(path)
        
        # Read sample lines (max_sample_lines = number of lines, not bytes)
        try:
            lines = []
            with open(path, 'r', encoding=encoding, errors='replace') as f:
                for line in f:
                    lines.append(line.rstrip('\n\r'))
                    if len(lines) >= self.max_sample_lines:
                        break
        except Exception as e:
            logger.error(f"Error reading file {file_path}: {e}")
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding,
                errors=[f"Read error: {str(e)}"]
            )
        
        if not lines:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding,
                errors=["Empty file"]
            )
        
        # Detect format based on content
        result = self._detect_from_content(lines, file_path, encoding)
        result.row_count = self._count_rows(path)
        result.encoding = encoding
        
        # Cache result
        self._cache[file_hash] = result
        
        return result

    def _detect_from_content(
        self, 
        lines: List[str], 
        file_path: str,
        encoding: str
    ) -> FormatDetectionResult:
        """Detect format from content lines."""
        path = Path(file_path)
        ext = path.suffix.lower()
        
        # Check by extension first for specific formats
        if ext in ['.xlsx', '.xls']:
            return self._create_result(
                FileFormat.EXCEL, 0.95, encoding=encoding
            )
        
        if ext == '.json':
            return self._detect_json_format(lines, encoding)
        
        if ext == '.xml':
            return self._detect_xml_format(lines, encoding)
        
        if ext in ['.yaml', '.yml']:
            return self._detect_yaml_format(lines, encoding)
        
        # Check compressed files
        if ext in ['.zip', '.gz', '.bz2', '.tar', '.tgz']:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                errors=[f"Compressed file: {ext} (needs decompression)"]
            )
        
        # Detect emoji_kv format
        emoji_result = self._detect_emoji_kv_format(lines)
        if emoji_result.confidence >= self.HIGH_CONFIDENCE:
            return emoji_result
        
        # Detect JSON Lines
        if self._looks_like_json_lines(lines):
            return self._detect_json_lines_format(lines, encoding)

        # Detect multi-line key:value block format
        kv_result = self._detect_kv_block_format(lines, encoding)
        if kv_result.confidence >= self.MIN_CONFIDENCE:
            return kv_result

        # Detect structured formats (CSV variants)
        csv_result = self._detect_structured_format(lines, encoding)
        if csv_result.confidence >= self.MIN_CONFIDENCE:
            # If KV had some confidence but CSV won on confidence alone,
            # prefer KV if it has better quality score
            if (kv_result.confidence > 0.3 and
                kv_result.quality_score > csv_result.quality_score):
                return kv_result
            return csv_result

        # If nothing matched well, return the best result
        best = max(
            [emoji_result, kv_result, csv_result],
            key=lambda r: r.confidence
        )
        return best

    def _detect_emoji_kv_format(self, lines: List[str]) -> FormatDetectionResult:
        """
        Detect emoji-based key-value format.
        
        Format example:
        💳: 4242424242424242
        📅: 12/25
        🔒: 123
        """
        score = 0.0
        max_score = 5.0
        detected_fields = []
        sample_rows = []
        errors = []
        
        if not lines:
            return FormatDetectionResult(
                format=FileFormat.EMOJI_KV,
                confidence=0.0,
                errors=["No lines to analyze"]
            )
        
        # Count emoji blocks
        emoji_blocks = self._count_emoji_blocks(lines)
        if emoji_blocks > 0:
            score += min(emoji_blocks * 0.5, 2.0)
        
        # Analyze first few lines
        sample_lines = lines[:min(20, len(lines))]
        
        for line in sample_lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Check for emoji pattern
            emoji_pos = self._find_emoji_position(line)
            if emoji_pos >= 0:
                # Check if there's a separator after emoji
                if ':' in line or '|' in line or '→' in line:
                    score += 0.3
                    
                    # Extract field name
                    field_name = self._normalize_field_name(line[:emoji_pos + 2])
                    if field_name and field_name not in detected_fields:
                        detected_fields.append(field_name)
        
        # Calculate emoji quality
        quality = self._calculate_emoji_quality(lines)
        score += quality * 0.5
        
        # Check for Luhn-valid numbers
        for line in sample_lines:
            numbers = re.findall(r'\b\d{13,19}\b', line)
            for num in numbers:
                if self._validate_luhn(num):
                    score += 0.2
                    break
        
        # Build sample data
        if detected_fields:
            sample_rows = self._extract_emoji_sample(lines)
        
        # Normalize confidence
        confidence = min(score / max_score, 1.0)
        
        # Determine if this is likely emoji_kv
        is_emoji_kv = (
            confidence >= self.MIN_CONFIDENCE and
            emoji_blocks > 0 and
            len(detected_fields) >= 2
        )
        
        if not is_emoji_kv and confidence < self.MIN_CONFIDENCE:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=confidence,
                detected_fields=detected_fields,
                sample_rows=sample_rows
            )
        
        return FormatDetectionResult(
            format=FileFormat.EMOJI_KV,
            confidence=confidence,
            encoding='utf-8',
            detected_fields=detected_fields,
            sample_rows=sample_rows,
            quality_score=quality,
            metadata={
                'emoji_blocks': emoji_blocks,
                'score_breakdown': f"{score:.2f}/{max_score}"
            }
        )

    def _detect_kv_block_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """
        Detect multi-line key:value block format.

        Format example:
        Titulaire : TUAKOMBO Lesly
        Num carte : 4532123456789012
        Date Expiration : 12/25
        Cryptogramme visuel : 123

        (blank line separates cards)
        """
        if not lines:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN, confidence=0.0
            )

        # Match lines like "Key : Value" or "Key:Value"
        kv_pattern = re.compile(r'^([^:\d][^:]*?):\s*(.+)$')
        kv_lines = []
        non_empty_lines = 0
        keys_order = []

        for line in lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#'):
                continue
            non_empty_lines += 1
            match = kv_pattern.match(stripped)
            if match:
                key = match.group(1).strip()
                value = match.group(2).strip()
                kv_lines.append((key, value))
                keys_order.append(key.lower())

        if non_empty_lines == 0:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN, confidence=0.0
            )

        # What fraction of non-empty lines match KV pattern?
        kv_ratio = len(kv_lines) / non_empty_lines
        if kv_ratio < 0.6:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN, confidence=kv_ratio * 0.2
            )

        # Build unique key list preserving order of first appearance
        unique_keys = []
        seen = set()
        for key, _ in kv_lines:
            k_lower = key.lower()
            if k_lower not in seen:
                seen.add(k_lower)
                unique_keys.append(key)

        if len(unique_keys) < 2:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN, confidence=0.2
            )

        # Count card blocks (how many times the first key repeats)
        first_key = unique_keys[0].lower()
        card_count = keys_order.count(first_key)

        # Need at least 1 card block
        if card_count < 1:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN, confidence=0.2
            )

        # Build detected_fields as the unique key names
        detected_fields = unique_keys

        # Build sample_rows by grouping KV pairs into card blocks
        sample_rows = []
        current_card = {}
        for key, value in kv_lines:
            if key.lower() == first_key and current_card:
                sample_rows.append(current_card)
                current_card = {}
            current_card[key] = value
        if current_card:
            sample_rows.append(current_card)

        # Calculate confidence
        confidence = kv_ratio * 0.5
        if card_count >= 2:
            confidence += 0.2
        if len(unique_keys) >= 3:
            confidence += 0.15
        if len(unique_keys) >= 4:
            confidence += 0.1
        # Bonus if keys contain card-related terms
        card_keywords = {'carte', 'card', 'num', 'numero', 'number', 'titulaire',
                         'holder', 'name', 'nom', 'exp', 'expiration', 'date',
                         'cvv', 'cvc', 'cryptogramme', 'security', 'code'}
        matching_keywords = sum(
            1 for k in unique_keys
            if any(kw in k.lower() for kw in card_keywords)
        )
        if matching_keywords >= 2:
            confidence += 0.1

        # Calculate quality based on card data in values
        quality = 0.0
        quality_checks = 0
        for row in sample_rows[:10]:
            for key, value in row.items():
                value_clean = value.replace(' ', '').replace('-', '')
                # Card number
                if value_clean.isdigit() and len(value_clean) >= 13:
                    if self._validate_luhn(value_clean):
                        quality += 0.3
                    else:
                        quality += 0.1
                    quality_checks += 1
                # Date pattern
                elif re.search(r'\d{2}[/\\-]\d{2,4}', value):
                    quality += 0.2
                    quality_checks += 1
                # CVV
                elif value_clean.isdigit() and len(value_clean) in [3, 4]:
                    quality += 0.15
                    quality_checks += 1
        if quality_checks > 0:
            quality = min(quality / max(len(sample_rows[:10]), 1), 1.0)

        return FormatDetectionResult(
            format=FileFormat.KEY_VALUE,
            confidence=min(confidence, 1.0),
            separator=':',
            has_header=False,
            encoding=encoding,
            detected_fields=detected_fields,
            sample_rows=sample_rows[:5],
            row_count=len(kv_lines),
            quality_score=quality,
            metadata={
                'card_count': card_count,
                'kv_ratio': round(kv_ratio, 2),
                'unique_keys': len(unique_keys)
            }
        )

    def _detect_structured_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """Detect CSV-like structured formats."""
        if not lines:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0
            )
        
        # Potential separators
        separators = ['|', ',', ';', '\t', ':', ' ']
        best_result = FormatDetectionResult(
            format=FileFormat.UNKNOWN,
            confidence=0.0,
            encoding=encoding
        )
        
        best_score = 0.0
        for sep in separators:
            result = self._test_separator(lines, sep, encoding)
            # Combine confidence and quality to pick the best separator
            effective_score = result.confidence * 0.6 + result.quality_score * 0.4
            if effective_score > best_score:
                best_result = result
                best_score = effective_score

        return best_result

    def _test_separator(
        self,
        lines: List[str],
        separator: str,
        encoding: str
    ) -> FormatDetectionResult:
        """Test a specific separator for CSV format."""
        if not lines:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0
            )
        
        # Count columns in first non-empty lines
        column_counts = []
        sample_lines = []
        
        for line in lines[:min(20, len(lines))]:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Handle quoted values
            if separator in [',', ';', '|']:
                # Simple quoted split
                parts = self._split_csv_line(line, separator)
            else:
                parts = line.split(separator)
            
            parts = [p.strip() for p in parts if p.strip()]
            if parts:
                column_counts.append(len(parts))
                sample_lines.append(parts)
        
        if not column_counts:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0
            )
        
        # Check consistency
        most_common = max(set(column_counts), key=column_counts.count)
        consistency = column_counts.count(most_common) / len(column_counts)
        
        # Determine format
        format_map = {
            '|': FileFormat.CSV_PIPE,
            ',': FileFormat.CSV_COMMA,
            ';': FileFormat.CSV_SEMICOLON,
            '\t': FileFormat.CSV_TAB,
            ' ': FileFormat.CSV_SPACE,
            ':': FileFormat.CSV_COLON,
        }
        
        detected_format = format_map.get(separator, FileFormat.UNKNOWN)
        
        # Check for header
        has_header = self._detect_header(sample_lines)
        
        # Detect fields
        detected_fields = []
        if has_header and sample_lines:
            detected_fields = [f.strip('"\'') for f in sample_lines[0]]
        
        # Build sample rows
        sample_rows = []
        start_idx = 1 if has_header else 0
        for parts in sample_lines[start_idx:start_idx + 5]:
            if len(parts) == most_common:
                row = {}
                for i, field in enumerate(detected_fields if detected_fields
                                          else [f"field_{i}" for i in range(len(parts))]):
                    row[field] = parts[i] if i < len(parts) else ""
                sample_rows.append(row)
        
        # Calculate confidence
        confidence = consistency * 0.6
        if most_common >= 3:
            confidence += 0.2
        if most_common >= 5:
            confidence += 0.1
        if has_header:
            confidence += 0.1
        
        # Quality score based on card number detection
        quality_score = self._calculate_csv_quality(sample_lines, has_header)
        
        return FormatDetectionResult(
            format=detected_format,
            confidence=min(confidence, 1.0),
            separator=separator,
            has_header=has_header,
            encoding=encoding,
            detected_fields=detected_fields,
            sample_rows=sample_rows,
            quality_score=quality_score,
            metadata={
                'column_count': most_common,
                'consistency': consistency
            }
        )

    def _detect_json_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """Detect JSON format."""
        content = '\n'.join(lines)
        
        try:
            data = json.loads(content)
            
            if isinstance(data, list):
                if not data:
                    return FormatDetectionResult(
                        format=FileFormat.JSON,
                        confidence=0.5,
                        encoding=encoding
                    )
                first_item = data[0]
                detected_fields = list(first_item.keys()) if isinstance(first_item, dict) else []
                sample_rows = data[:5] if isinstance(data[0], dict) else []
            elif isinstance(data, dict):
                detected_fields = list(data.keys())
                sample_rows = [data]
            else:
                detected_fields = []
                sample_rows = []
            
            return FormatDetectionResult(
                format=FileFormat.JSON,
                confidence=1.0,
                encoding=encoding,
                detected_fields=detected_fields,
                sample_rows=sample_rows,
                metadata={'structure': 'array' if isinstance(data, list) else 'object'}
            )
        except json.JSONDecodeError:
            # Might be JSON Lines
            if self._looks_like_json_lines(lines):
                return self._detect_json_lines_format(lines, encoding)
            
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding,
                errors=["Invalid JSON format"]
            )

    def _detect_json_lines_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """Detect JSON Lines (NDJSON) format."""
        valid_count = 0
        detected_fields = set()
        sample_rows = []
        
        for line in lines[:min(50, len(lines))]:
            line = line.strip()
            if not line:
                continue
            
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    valid_count += 1
                    detected_fields.update(obj.keys())
                    if len(sample_rows) < 5:
                        sample_rows.append(obj)
            except json.JSONDecodeError:
                pass
        
        if valid_count == 0:
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding
            )
        
        confidence = min(valid_count / min(len(lines), 20), 1.0)
        
        return FormatDetectionResult(
            format=FileFormat.JSON_LINES,
            confidence=confidence,
            encoding=encoding,
            detected_fields=list(detected_fields),
            sample_rows=sample_rows,
            metadata={'valid_lines': valid_count}
        )

    def _detect_xml_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """Detect XML format."""
        content = '\n'.join(lines[:20])
        
        if not self._looks_like_xml(content):
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding,
                errors=["Does not look like XML"]
            )
        
        return FormatDetectionResult(
            format=FileFormat.XML,
            confidence=0.9,
            encoding=encoding,
            metadata={'note': 'XML parsing requires full file'}
        )

    def _detect_yaml_format(
        self,
        lines: List[str],
        encoding: str
    ) -> FormatDetectionResult:
        """Detect YAML format."""
        content = '\n'.join(lines[:20])
        
        if not self._looks_like_yaml(content):
            return FormatDetectionResult(
                format=FileFormat.UNKNOWN,
                confidence=0.0,
                encoding=encoding,
                errors=["Does not look like YAML"]
            )
        
        return FormatDetectionResult(
            format=FileFormat.YAML,
            confidence=0.8,
            encoding=encoding,
            metadata={'note': 'YAML parsing requires PyYAML'}
        )

    # ==================== Helper Methods ====================

    def _find_emoji_position(self, text: str) -> int:
        """Find the position of the first emoji in text."""
        for i, char in enumerate(text):
            if ord(char) >= 0x1F300:  # Emoji range
                return i
        return -1

    def _normalize_field_name(self, field_name: str) -> Optional[str]:
        """Normalize a field name to standard field."""
        field_lower = field_name.lower().strip()
        
        for standard, variants in self.FIELD_MAPPING.items():
            for variant in variants:
                if variant in field_lower:
                    return standard
        
        return None

    def _count_emoji_blocks(self, lines: List[str]) -> int:
        """Count blocks of emoji-separated data."""
        count = 0
        in_emoji_block = False
        
        for line in lines:
            has_emoji = any(ord(c) >= 0x1F300 for c in line)
            
            if has_emoji and not in_emoji_block:
                in_emoji_block = True
                count += 1
            elif not has_emoji and in_emoji_block:
                in_emoji_block = False
        
        return count

    def _calculate_emoji_quality(self, lines: List[str]) -> float:
        """Calculate quality score for emoji format (0-1)."""
        if not lines:
            return 0.0

        quality = 0.0
        data_lines = 0
        sample_lines = lines[:min(50, len(lines))]

        for line in sample_lines:
            stripped = line.strip()
            if not stripped or stripped.startswith('#') or stripped.startswith('---'):
                continue  # Skip blank/separator lines

            data_lines += 1
            line_score = 0.0

            # Check for emoji:value pairs (lenient - allow spaces/text between emoji and separator)
            if re.search(r'[^\x00-\x7F]', stripped) and re.search(r'[:→\|]', stripped):
                line_score += 0.4

            # Check for card numbers
            if re.search(r'\b\d{13,19}\b', stripped):
                line_score += 0.3

            # Check for date patterns
            if re.search(r'\d{2}[/\\-]\d{2,4}', stripped):
                line_score += 0.2

            # Check for CVV-like values
            if re.search(r'\b\d{3,4}\b', stripped) and not re.search(r'\b\d{5,}\b', stripped):
                line_score += 0.1

            quality += min(line_score, 1.0)

        if data_lines == 0:
            return 0.0

        return min(quality / data_lines, 1.0)

    def _validate_luhn(self, card_number: str) -> bool:
        """Validate a card number using the Luhn algorithm."""
        num = card_number.replace(' ', '').replace('-', '')
        
        if not num.isdigit() or len(num) < 13:
            return False
        
        total = 0
        reverse_digits = num[::-1]
        
        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        
        return total % 10 == 0

    def _detect_encoding(self, file_path: Path) -> str:
        """Detect file encoding with fallbacks."""
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
        
        # Try chardet if available
        try:
            import chardet
            with open(file_path, 'rb') as f:
                raw_data = f.read(4096)
                result = chardet.detect(raw_data)
                if result and result.get('encoding'):
                    return result['encoding']
        except (ImportError, ModuleNotFoundError) as e:
            logger.warning(f"Module import failed: {e}")
        except Exception as e:
            logger.debug(f"chardet detection failed: {e}")
        
        # Fallback: try encodings
        for enc in encodings:
            try:
                with open(file_path, 'r', encoding=enc) as f:
                    f.read(1024)
                return enc
            except (UnicodeDecodeError, UnicodeError):
                continue
        
        return 'utf-8'  # Last resort

    def _get_file_hash(self, file_path: Path) -> str:
        """Get MD5 hash of first 4KB for cache key."""
        try:
            with open(file_path, 'rb') as f:
                data = f.read(4096)
            return hashlib.md5(data).hexdigest()
        except Exception as e:
            logger.error(f"Error getting file hash: {e}", exc_info=True)
            return ""

    def _count_rows(self, file_path: Path) -> int:
        """Count total rows in file."""
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return sum(1 for _ in f)
        except Exception as e:
            logger.error(f"Error counting rows: {e}", exc_info=True)
            return 0

    def _detect_header(self, sample_lines: List[List[str]]) -> bool:
        """Detect if first row is a header."""
        if not sample_lines:
            return False
        
        first_row = sample_lines[0]
        
        # Check if first row contains non-numeric values
        for cell in first_row[:3]:  # Check first 3 cells
            if cell and not cell.replace(' ', '').replace('-', '').isdigit():
                return True
        
        # Check for common header keywords
        header_keywords = ['card', 'number', 'expiry', 'cvv', 'name', 'holder', 
                          'carte', 'numero', 'expiration', 'titulaire']
        for cell in first_row:
            if any(kw in cell.lower() for kw in header_keywords):
                return True
        
        return False

    def _split_csv_line(self, line: str, separator: str) -> List[str]:
        """Split a CSV line handling quoted values."""
        parts = []
        current = []
        in_quotes = False
        quote_char = None
        
        for i, char in enumerate(line):
            if char in '"\'':
                if not in_quotes:
                    in_quotes = True
                    quote_char = char
                elif char == quote_char:
                    # Check for escaped quote
                    if i + 1 < len(line) and line[i + 1] == char:
                        current.append(char)
                        i += 1
                    else:
                        in_quotes = False
                        quote_char = None
                else:
                    current.append(char)
            elif char == separator and not in_quotes:
                parts.append(''.join(current).strip())
                current = []
            else:
                current.append(char)
        
        if current:
            parts.append(''.join(current).strip())
        
        return parts

    def _calculate_csv_quality(
        self,
        sample_lines: List[List[str]],
        has_header: bool
    ) -> float:
        """Calculate quality score for CSV data."""
        if not sample_lines:
            return 0.0

        quality = 0.0
        start_idx = 1 if has_header else 0

        for parts in sample_lines[start_idx:start_idx + 10]:
            if not parts:
                continue

            found_card = False
            found_date = False
            found_cvv = False

            # Check ALL columns for card data (not just fixed positions)
            for cell in parts:
                cell_clean = cell.replace(' ', '').replace('-', '')

                # Card number (13-19 digits)
                if (not found_card and cell_clean.isdigit() and
                        13 <= len(cell_clean) <= 19):
                    if self._validate_luhn(cell_clean):
                        quality += 0.3
                    else:
                        quality += 0.1
                    found_card = True

                # Date pattern (MM/YY, MM/YYYY, MM-YY, etc.)
                elif not found_date and re.search(r'\d{2}[/\\-]\d{2,4}', cell):
                    quality += 0.2
                    found_date = True

                # CVV (3-4 digits)
                elif (not found_cvv and cell_clean.isdigit() and
                      len(cell_clean) in [3, 4]):
                    quality += 0.15
                    found_cvv = True

        return min(quality / 10, 1.0)

    def _extract_emoji_sample(self, lines: List[str]) -> List[Dict[str, str]]:
        """Extract sample rows from emoji format."""
        sample = []
        current_card = {}
        
        for line in lines[:min(100, len(lines))]:
            line = line.strip()
            if not line:
                continue
            
            # Check for emoji separator
            emoji_pos = self._find_emoji_position(line)
            if emoji_pos >= 0:
                # Check if this is a new card marker (card emoji)
                if any(e in line for e in self.EMOJI_MARKERS['card']):
                    if current_card:
                        sample.append(current_card)
                        if len(sample) >= 5:
                            break
                    current_card = {}
                
                # Extract value after emoji
                for sep in [':', '→', '|', '=']:
                    if sep in line:
                        parts = line.split(sep, 1)
                        if len(parts) == 2:
                            field = self._normalize_field_name(parts[0])
                            value = parts[1].strip()
                            if field:
                                current_card[field] = value
                            break
        
        if current_card and len(sample) < 5:
            sample.append(current_card)
        
        return sample

    def _looks_like_json(self, content: str) -> bool:
        """Check if content looks like JSON."""
        content = content.strip()
        return content.startswith('{') or content.startswith('[')

    def _looks_like_json_lines(self, lines: List[str]) -> bool:
        """Check if content looks like JSON Lines."""
        if not lines:
            return False
        
        valid_count = 0
        for line in lines[:min(20, len(lines))]:
            line = line.strip()
            if not line:
                continue
            if line.startswith('{') and line.endswith('}'):
                valid_count += 1
        
        return valid_count >= min(5, len(lines))

    def _looks_like_xml(self, content: str) -> bool:
        """Check if content looks like XML."""
        content = content.strip()
        return content.startswith('<?xml') or content.startswith('<')

    def _looks_like_yaml(self, content: str) -> bool:
        """Check if content looks like YAML."""
        # YAML often has key: value pairs with indentation
        lines = content.split('\n')
        yaml_indicators = 0
        
        for line in lines[:10]:
            stripped = line.lstrip()
            # Key: value pattern
            if re.match(r'^[\w_]+:\s*\S', stripped):
                yaml_indicators += 1
            # List items
            if stripped.startswith('- '):
                yaml_indicators += 1
        
        return yaml_indicators >= 2

    def _create_result(
        self,
        format: FileFormat,
        confidence: float,
        **kwargs
    ) -> FormatDetectionResult:
        """Create a FormatDetectionResult with defaults."""
        defaults = {
            'separator': None,
            'has_header': False,
            'encoding': 'utf-8',
            'detected_fields': [],
            'sample_rows': [],
            'row_count': 0,
            'quality_score': 0.0,
            'errors': [],
            'metadata': {}
        }
        defaults.update(kwargs)
        
        return FormatDetectionResult(
            format=format,
            confidence=confidence,
            **defaults
        )


# Convenience functions
def detect_file_format(file_path: str) -> FormatDetectionResult:
    """Convenience function to detect file format."""
    detector = FormatDetector()
    return detector.detect_format(file_path)


def is_card_file(file_path: str) -> Tuple[bool, FileFormat]:
    """
    Quick check if a file is a valid card file.
    
    Returns:
        Tuple of (is_valid, detected_format)
    """
    result = detect_file_format(file_path)
    return (
        result.format != FileFormat.UNKNOWN and 
        result.confidence >= 0.5,
        result.format
    )
