"""
Card Manager - Import, validation, and CRUD operations for payment cards.
Enhanced with multi-format support and smart import capabilities.
"""

import json
import csv
import re
import uuid
import logging
import threading
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple, Callable
from dataclasses import dataclass, asdict, field
from time import time

# Import enhanced modules
try:
    from .format_detector import FormatDetector, FileFormat, FormatDetectionResult
    from .data_normalizer import DataNormalizer, NormalizationResult
    from .smart_deduplicator import SmartDeduplicator, DeduplicationResult
    from .compressed_handler import CompressedFileHandler
    from .import_security import ImportSecurity
    from .import_rate_limiter import ImportRateLimiter, ImportQuota
except ImportError:
    # Fallback for standalone usage
    from format_detector import FormatDetector, FileFormat, FormatDetectionResult
    from data_normalizer import DataNormalizer, NormalizationResult
    from smart_deduplicator import SmartDeduplicator, DeduplicationResult
    from compressed_handler import CompressedFileHandler
    from import_security import ImportSecurity
    from import_rate_limiter import ImportRateLimiter, ImportQuota

logger = logging.getLogger("addon-card-checker.card_manager")


@dataclass
class Card:
    """Payment card data model."""
    id: str
    number: str
    expiry_month: str
    expiry_year: str
    cvv: str
    cardholder_name: str
    type: str = "unknown"
    bin: str = ""
    bank: str = ""
    country: str = ""
    status: str = "pending"  # pending, tested, success, failed, blocked
    created_at: str = ""
    last_tested: Optional[str] = None
    test_count: int = 0
    success_count: int = 0
    profile_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.id:
            self.id = f"card_{uuid.uuid4().hex[:12]}"
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat() + "Z"
        if not self.bin and len(self.number) >= 6:
            self.bin = self.number[:6]
        if not self.type or self.type == "unknown":
            self.type = self._detect_card_type()
    
    def _detect_card_type(self) -> str:
        """Detect card type from number."""
        num = self.number.replace(" ", "").replace("-", "")
        if not num:
            return "unknown"
        
        # Visa
        if num[0] == "4":
            return "visa"
        # Mastercard
        if num[:2] in ["51", "52", "53", "54", "55"] or (len(num) >= 4 and 2221 <= int(num[:4]) <= 2720):
            return "mastercard"
        # Amex
        if num[:2] in ["34", "37"]:
            return "amex"
        # Discover
        if num[:4] == "6011" or num[:2] == "65" or (len(num) >= 6 and 622126 <= int(num[:6]) <= 622925):
            return "discover"
        # Diners Club
        if num[:2] in ["36", "38"] or num[:3] in ["300", "301", "302", "303", "304", "305"]:
            return "diners"
        # JCB
        if len(num) >= 4 and 3528 <= int(num[:4]) <= 3589:
            return "jcb"
        # Maestro
        if num[:4] in ["5018", "5020", "5038", "5893", "6304", "6759", "6761", "6762", "6763"]:
            return "maestro"
        # UnionPay
        if num[:2] == "62":
            return "unionpay"
        
        return "unknown"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (internal use - contains raw data)."""
        return asdict(self)

    def to_dict_masked(self) -> Dict[str, Any]:
        """Convert to dictionary with sensitive fields masked (for API responses)."""
        data = asdict(self)
        # Mask card number: keep first 4 and last 4
        if data.get('number') and len(data['number']) >= 8:
            num = data['number']
            data['number'] = f"{num[:4]}{'*' * (len(num) - 8)}{num[-4:]}"
        elif data.get('number'):
            data['number'] = '****'
        # Always mask CVV
        data['cvv'] = '***'
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Card':
        """Create from dictionary with field alias support."""
        # Mapping des alias de champs
        field_aliases = {
            'exp_month': 'expiry_month',
            'exp_year': 'expiry_year',
            'holder_name': 'cardholder_name',
            'name': 'cardholder_name',
            'holder': 'cardholder_name',
        }
        
        # Copier et normaliser les données
        normalized = {}
        extra_fields = {}
        for k, v in data.items():
            # Utiliser l'alias si disponible
            key = field_aliases.get(k, k)
            if key in cls.__dataclass_fields__:
                normalized[key] = v
            else:
                # Store extra fields for metadata
                extra_fields[k] = v

        # Build metadata from extra fields
        metadata = normalized.get('metadata', {})
        metadata.update(extra_fields)
        if metadata:
            normalized['metadata'] = metadata
        
        # Valeurs par défaut pour les champs obligatoires
        if 'cardholder_name' not in normalized:
            normalized['cardholder_name'] = ""
        if 'expiry_month' not in normalized:
            normalized['expiry_month'] = ""
        if 'expiry_year' not in normalized:
            normalized['expiry_year'] = ""
        if 'cvv' not in normalized:
            normalized['cvv'] = ""
        if 'number' not in normalized:
            normalized['number'] = ""
        if 'id' not in normalized:
            normalized['id'] = ""
        
        return cls(**{k: v for k, v in normalized.items() if k in cls.__dataclass_fields__})


class CardManager:
    """Manage payment cards: import, validation, CRUD operations."""

    CARDS_FILE = "cards.json"

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.cards_file = self.data_dir / self.CARDS_FILE
        self._cards: Dict[str, Card] = {}
        self._lock = threading.RLock()

        # Initialize card data encryption
        try:
            from .security import CardEncryption
        except ImportError:
            from security import CardEncryption
        self._encryption = CardEncryption()
        if self._encryption._has_crypto:
            logger.info("Card data encryption initialized")
        else:
            logger.warning("Card data encryption DISABLED - 'cryptography' package not installed")

        self._load()

        # Initialize enhanced modules
        self.format_detector = FormatDetector()
        self.data_normalizer = DataNormalizer()
        self.deduplicator = SmartDeduplicator()
        self.compressed_handler = CompressedFileHandler()
        self.security = ImportSecurity()

        # P0-CRITIQUE: Rate limiting to prevent DoS and memory saturation
        self.rate_limiter = ImportRateLimiter()
    
    def _load(self):
        """Load cards from file, decrypting sensitive fields."""
        with self._lock:
            if self.cards_file.exists():
                try:
                    with open(self.cards_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        for card_data in data:
                            # Decrypt sensitive fields if encrypted
                            for field in ('number', 'cvv'):
                                val = card_data.get(field, '')
                                if val and self._encryption.is_encrypted(val):
                                    card_data[field] = self._encryption.decrypt(val)
                        self._cards = {
                            card_data['id']: Card.from_dict(card_data)
                            for card_data in data
                        }
                    logger.info(f"Loaded {len(self._cards)} cards")
                except Exception as e:
                    logger.error(f"Failed to load cards: {e}")
                    self._cards = {}

    def _save(self):
        """Save cards to file, encrypting sensitive fields at rest."""
        with self._lock:
            try:
                self.data_dir.mkdir(parents=True, exist_ok=True)
                serialized = []
                for card in self._cards.values():
                    card_dict = card.to_dict()
                    # Encrypt PAN and CVV at rest
                    if card_dict.get('number') and not self._encryption.is_encrypted(card_dict['number']):
                        card_dict['number'] = self._encryption.encrypt(card_dict['number'])
                    if card_dict.get('cvv') and not self._encryption.is_encrypted(card_dict['cvv']):
                        card_dict['cvv'] = self._encryption.encrypt(card_dict['cvv'])
                    serialized.append(card_dict)
                with open(self.cards_file, 'w', encoding='utf-8') as f:
                    json.dump(serialized, f, indent=2, ensure_ascii=False)
                return True
            except Exception as e:
                logger.error(f"Failed to save cards: {e}")
                return False
    
    # ==================== Validation ====================
    
    @staticmethod
    def luhn_check(number: str) -> bool:
        """Validate card number using Luhn algorithm."""
        num = number.replace(" ", "").replace("-", "")
        if not num.isdigit():
            return False
        if all(d == "0" for d in num):
            return False

        digits = [int(d) for d in num]
        odd_digits = digits[-1::-2]
        even_digits = digits[-2::-2]
        
        total = sum(odd_digits)
        for digit in even_digits:
            doubled = digit * 2
            total += doubled if doubled < 10 else doubled - 9
        
        return total % 10 == 0
    
    @staticmethod
    def validate_expiry(month: str, year: str) -> bool:
        """Validate expiry date."""
        try:
            m = int(month)
            y = int(year)
            
            # Handle 2-digit year
            if y < 100:
                y += 2000
            
            if not (1 <= m <= 12):
                return False
            
            now = datetime.utcnow()
            expiry = datetime(y, m, 1)
            
            return expiry >= datetime(now.year, now.month, 1)
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def validate_cvv(cvv: str, card_type: str = "unknown") -> bool:
        """Validate CVV."""
        if not cvv.isdigit():
            return False
        
        # Amex uses 4-digit CVV
        if card_type == "amex":
            return len(cvv) == 4
        
        return len(cvv) in [3, 4]
    
    def validate_card(self, card: Card) -> Tuple[bool, List[str]]:
        """Validate a card completely."""
        errors = []
        
        # Clean number
        num = card.number.replace(" ", "").replace("-", "")
        
        # Check length
        if len(num) < 13 or len(num) > 19:
            errors.append("Invalid card number length")
        
        # Luhn check
        if not self.luhn_check(num):
            errors.append("Card number failed Luhn check")
        
        # Expiry
        if not self.validate_expiry(card.expiry_month, card.expiry_year):
            errors.append("Invalid or expired expiry date")
        
        # CVV
        if not self.validate_cvv(card.cvv, card.type):
            errors.append("Invalid CVV")
        
        return len(errors) == 0, errors
    
    # ==================== Import ====================
    
    def import_csv(self, file_path: str, has_header: bool = True) -> Tuple[int, int, List[str]]:
        """
        Import cards from CSV file.
        Expected columns: number, expiry_month, expiry_year, cvv, cardholder_name

        Returns: (imported_count, skipped_count, errors)
        """
        with self._lock:
            imported = 0
            skipped = 0
            errors = []

            try:
                # P0-CRITIQUE: Pre-check file size for rate limiting
                with open(file_path, 'r', encoding='utf-8') as f:
                    # Count lines to estimate cards
                    line_count = sum(1 for _ in f)
                    estimated_cards = line_count - (1 if has_header else 0)

                # Rate limiting check
                allowed, reason = self.rate_limiter.check_import_allowed(estimated_cards)
                if not allowed:
                    errors.append(f"RATE LIMIT: {reason}")
                    return 0, 0, errors

                with open(file_path, 'r', encoding='utf-8') as f:
                    reader = csv.reader(f)

                    if has_header:
                        header = next(reader, None)

                    for i, row in enumerate(reader, start=2 if has_header else 1):
                        if len(row) < 5:
                            errors.append(f"Row {i}: Not enough columns")
                            skipped += 1
                            continue

                        try:
                            card = Card(
                                id="",
                                number=row[0].strip(),
                                expiry_month=row[1].strip(),
                                expiry_year=row[2].strip(),
                                cvv=row[3].strip(),
                                cardholder_name=row[4].strip()
                            )

                            valid, card_errors = self.validate_card(card)
                            if not valid:
                                errors.append(f"Row {i}: {', '.join(card_errors)}")
                                skipped += 1
                                continue

                            # Check duplicate
                            if self._find_by_number(card.number):
                                errors.append(f"Row {i}: Duplicate card number")
                                skipped += 1
                                continue

                            self._cards[card.id] = card
                            imported += 1

                        except Exception as e:
                            errors.append(f"Row {i}: {str(e)}")
                            skipped += 1

                if imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                self.rate_limiter.record_import(imported)

                logger.info(f"CSV import: {imported} imported, {skipped} skipped")

            except Exception as e:
                errors.append(f"Failed to read CSV: {str(e)}")

            return imported, skipped, errors
    
    def import_json(self, file_path: str) -> Tuple[int, int, List[str]]:
        """
        Import cards from JSON file.
        Expected format: array of card objects or {"cards": [...]}

        Returns: (imported_count, skipped_count, errors)
        """
        with self._lock:
            imported = 0
            skipped = 0
            errors = []

            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Handle both formats
                cards_data = data if isinstance(data, list) else data.get("cards", [])

                # P0-CRITIQUE: Rate limiting check
                allowed, reason = self.rate_limiter.check_import_allowed(len(cards_data))
                if not allowed:
                    errors.append(f"RATE LIMIT: {reason}")
                    return 0, 0, errors

                for i, card_data in enumerate(cards_data):
                    try:
                        # Map common field names
                        normalized = {
                            "id": "",
                            "number": card_data.get("number", card_data.get("card_number", "")),
                            "expiry_month": str(card_data.get("expiry_month", card_data.get("exp_month", ""))),
                            "expiry_year": str(card_data.get("expiry_year", card_data.get("exp_year", ""))),
                            "cvv": str(card_data.get("cvv", card_data.get("cvc", card_data.get("cvv2", "")))),
                            "cardholder_name": card_data.get("cardholder_name", card_data.get("name", ""))
                        }

                        card = Card.from_dict(normalized)

                        valid, card_errors = self.validate_card(card)
                        if not valid:
                            errors.append(f"Card {i+1}: {', '.join(card_errors)}")
                            skipped += 1
                            continue

                        if self._find_by_number(card.number):
                            errors.append(f"Card {i+1}: Duplicate card number")
                            skipped += 1
                            continue

                        self._cards[card.id] = card
                        imported += 1

                    except Exception as e:
                        errors.append(f"Card {i+1}: {str(e)}")
                        skipped += 1

                if imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                self.rate_limiter.record_import(imported)

                logger.info(f"JSON import: {imported} imported, {skipped} skipped")

            except Exception as e:
                errors.append(f"Failed to read JSON: {str(e)}")

            return imported, skipped, errors
    
    def import_txt(self, file_path: str, separator: str = "|") -> Tuple[int, int, List[str]]:
        """
        Import cards from TXT file.
        Format: number|expiry_month|expiry_year|cvv|cardholder_name

        Returns: (imported_count, skipped_count, errors)
        """
        with self._lock:
            imported = 0
            skipped = 0
            errors = []

            try:
                # P0-CRITIQUE: Pre-check file size for rate limiting
                with open(file_path, 'r', encoding='utf-8') as f:
                    line_count = sum(1 for line in f if line.strip() and not line.strip().startswith("#"))

                # Rate limiting check
                allowed, reason = self.rate_limiter.check_import_allowed(line_count)
                if not allowed:
                    errors.append(f"RATE LIMIT: {reason}")
                    return 0, 0, errors

                with open(file_path, 'r', encoding='utf-8') as f:
                    for i, line in enumerate(f, start=1):
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue

                        parts = line.split(separator)
                        if len(parts) < 5:
                            errors.append(f"Line {i}: Not enough fields")
                            skipped += 1
                            continue

                        try:
                            card = Card(
                                id="",
                                number=parts[0].strip(),
                                expiry_month=parts[1].strip(),
                                expiry_year=parts[2].strip(),
                                cvv=parts[3].strip(),
                                cardholder_name=parts[4].strip()
                            )

                            valid, card_errors = self.validate_card(card)
                            if not valid:
                                errors.append(f"Line {i}: {', '.join(card_errors)}")
                                skipped += 1
                                continue

                            if self._find_by_number(card.number):
                                errors.append(f"Line {i}: Duplicate card number")
                                skipped += 1
                                continue

                            self._cards[card.id] = card
                            imported += 1

                        except Exception as e:
                            errors.append(f"Line {i}: {str(e)}")
                            skipped += 1

                if imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                self.rate_limiter.record_import(imported)

                logger.info(f"TXT import: {imported} imported, {skipped} skipped")

            except Exception as e:
                errors.append(f"Failed to read TXT: {str(e)}")

            return imported, skipped, errors
    
    def import_auto(self, file_path: str) -> Tuple[int, int, List[str]]:
        """Auto-detect file format and import."""
        with self._lock:
            path = Path(file_path)
            ext = path.suffix.lower()

            if ext == ".csv":
                # Auto-detect header: si la 1re cellule est un nombre (carte), pas de header
                has_header = True
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        first_line = f.readline().strip()
                        if first_line:
                            first_cell = first_line.split(",")[0].strip().replace('"', '')
                            if first_cell.isdigit():
                                has_header = False
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)
                return self.import_csv(file_path, has_header=has_header)
            elif ext == ".json":
                return self.import_json(file_path)
            elif ext == ".txt":
                return self.import_txt(file_path)
            else:
                return 0, 0, [f"Unsupported file format: {ext}"]
    
    # ==================== Enhanced Import Methods ====================
    
    @dataclass
    class ImportResult:
        """Detailed result of an import operation."""
        imported: int
        skipped: int
        errors: List[str]
        format_detected: str
        duration_ms: int
        warnings: List[str] = field(default_factory=list)
        duplicates_found: int = 0
        quality_score: float = 0.0
        sample_cards: List[Dict[str, Any]] = field(default_factory=list)
        
        def to_dict(self) -> Dict[str, Any]:
            """Convert to dictionary."""
            return {
                'imported': self.imported,
                'skipped': self.skipped,
                'errors': self.errors,
                'warnings': self.warnings,
                'format_detected': self.format_detected,
                'duration_ms': self.duration_ms,
                'duplicates_found': self.duplicates_found,
                'quality_score': self.quality_score,
                'sample_cards': self.sample_cards
            }
    
    def import_smart(
        self,
        file_path: str,
        dry_run: bool = False,
        skip_duplicates: bool = True,
        normalize: bool = True,
        validate: bool = True
    ) -> ImportResult:
        """
        Smart import with automatic format detection and data processing.

        Args:
            file_path: Path to the file to import
            dry_run: If True, analyze without importing
            skip_duplicates: Skip duplicate cards
            normalize: Normalize card data
            validate: Validate cards before import

        Returns:
            ImportResult with detailed statistics
        """
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected="unknown",
                duration_ms=0,
                warnings=[]
            )

            # Security check
            security_result = self.security.validate_file(file_path)
            if not security_result.is_valid:
                result.errors.extend(security_result.errors)
                result.duration_ms = int((time() - start_time) * 1000)
                return result

            # P0-CRITIQUE: Estimate file size for rate limiting (quick check)
            # We'll do a more accurate check later, but this prevents massive files early
            try:
                file_size = Path(file_path).stat().st_size
                # Rough estimate: 100 bytes per card average
                estimated_cards = max(1, file_size // 100)

                # Pre-check rate limit (this is approximate)
                allowed, reason = self.rate_limiter.check_import_allowed(estimated_cards)
                if not allowed:
                    result.errors.append(f"RATE LIMIT: {reason}")
                    result.duration_ms = int((time() - start_time) * 1000)
                    return result
            except Exception as e:
                logger.warning(f"Could not estimate file size for rate limiting: {e}")

            # Check for compressed file
            if self.compressed_handler.is_compressed(file_path):
                return self._import_compressed(
                    file_path, dry_run, skip_duplicates, normalize, validate
                )

            # Detect format
            try:
                detection = self.format_detector.detect_format(file_path)
                result.format_detected = detection.format.value
                result.quality_score = detection.quality_score

                if detection.format == FileFormat.UNKNOWN:
                    result.errors.append("Could not detect file format")
                    result.duration_ms = int((time() - start_time) * 1000)
                    return result
            except Exception as e:
                result.errors.append(f"Format detection failed: {str(e)}")
                result.duration_ms = int((time() - start_time) * 1000)
                return result

            # Route to appropriate import method
            try:
                if detection.format == FileFormat.EMOJI_KV:
                    return self._import_emoji_kv(
                        file_path, detection, dry_run, skip_duplicates, normalize, validate
                    )
                elif detection.format == FileFormat.EXCEL:
                    return self.import_excel(
                        file_path, dry_run, skip_duplicates, normalize, validate
                    )
                elif detection.format in [FileFormat.JSON, FileFormat.JSON_LINES]:
                    return self._import_json_advanced(
                        file_path, detection, dry_run, skip_duplicates, normalize, validate
                    )
                elif detection.format in [
                    FileFormat.CSV_PIPE, FileFormat.CSV_COMMA, FileFormat.CSV_SEMICOLON,
                    FileFormat.CSV_TAB, FileFormat.CSV_SPACE, FileFormat.CSV_COLON
                ]:
                    return self._import_csv_advanced(
                        file_path, detection, dry_run, skip_duplicates, normalize, validate
                    )
                else:
                    return self.import_generic(
                        file_path, dry_run, skip_duplicates, normalize, validate
                    )
            except Exception as e:
                result.errors.append(f"Import failed: {str(e)}")
                result.duration_ms = int((time() - start_time) * 1000)
                return result
    
    def import_emoji_kv(
        self,
        file_path: str,
        dry_run: bool = False,
        skip_duplicates: bool = True,
        normalize: bool = True,
        validate: bool = True
    ) -> ImportResult:
        """
        Import cards from emoji-based key-value format.

        Format example:
        💳: 4242424242424242
        📅: 12/25
        🔒: 123
        👤: John Doe
        """
        with self._lock:
            start_time = time()

            # Detect format first
            detection = self.format_detector.detect_format(file_path)

            return self._import_emoji_kv(
                file_path, detection, dry_run, skip_duplicates, normalize, validate
            )
    
    def _import_emoji_kv(
        self,
        file_path: str,
        detection: FormatDetectionResult,
        dry_run: bool,
        skip_duplicates: bool,
        normalize: bool,
        validate: bool
    ) -> ImportResult:
        """Internal method to import emoji_kv format."""
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected=FileFormat.EMOJI_KV.value,
                duration_ms=0,
                warnings=[]
            )

            try:
                with open(file_path, 'r', encoding=detection.encoding, errors='replace') as f:
                    lines = f.readlines()

                current_card = {}
                card_count = 0

                for line_num, line in enumerate(lines, 1):
                    line = line.strip()

                    if not line or line.startswith('#'):
                        # Empty line - process card if we have enough data
                        if current_card and 'number' in current_card:
                            self._process_import_card(
                                current_card, result, dry_run, skip_duplicates,
                                normalize, validate
                            )
                            current_card = {}
                            card_count += 1
                        continue

                    # Skip decoration lines like "[🍛] Tiers Part [🍛]"
                    if line.startswith('[') and line.endswith(']'):
                        continue

                    # Extract field:value from line (with or without emoji)
                    field = None
                    value = None
                    for sep in [':', '→', '|', '=']:
                        if sep in line:
                            parts = line.split(sep, 1)
                            if len(parts) == 2:
                                field = self._normalize_field_name(parts[0])
                                value = parts[1].strip().rstrip(';')
                                if field:
                                    break

                    if not field or not value:
                        continue

                    # If we encounter a 'number' field and current_card already has one,
                    # it's a new card - process the previous one first
                    if field == 'number' and 'number' in current_card:
                        self._process_import_card(
                            current_card, result, dry_run, skip_duplicates,
                            normalize, validate
                        )
                        current_card = {}
                        card_count += 1

                    # For name fields, concatenate instead of overwriting (Nom + Prénom)
                    if field == 'name' and field in current_card:
                        current_card[field] = current_card[field] + ' ' + value
                    else:
                        current_card[field] = value

                # Process last card
                if current_card and 'number' in current_card:
                    self._process_import_card(
                        current_card, result, dry_run, skip_duplicates,
                        normalize, validate
                    )

                # Save if not dry run and cards were imported
                if not dry_run and result.imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                if not dry_run and result.imported > 0:
                    self.rate_limiter.record_import(result.imported)

            except Exception as e:
                result.errors.append(f"Error reading file: {str(e)}")

            result.duration_ms = int((time() - start_time) * 1000)
            return result
    
    def import_excel(
        self,
        file_path: str,
        dry_run: bool = False,
        skip_duplicates: bool = True,
        normalize: bool = True,
        validate: bool = True
    ) -> ImportResult:
        """
        Import cards from Excel file (.xlsx, .xls).

        Args:
            file_path: Path to Excel file
            dry_run: If True, analyze without importing
            skip_duplicates: Skip duplicate cards
            normalize: Normalize card data
            validate: Validate cards before import

        Returns:
            ImportResult with detailed statistics
        """
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected=FileFormat.EXCEL.value,
                duration_ms=0,
                warnings=[]
            )

            try:
                import openpyxl
            except ImportError:
                result.errors.append("openpyxl not installed. Install with: pip install openpyxl")
                result.duration_ms = int((time() - start_time) * 1000)
                return result

            try:
                wb = openpyxl.load_workbook(file_path, read_only=True)
                sheet = wb.active

                # Read all cells from first row
                headers = []
                for cell in sheet[1]:
                    headers.append(str(cell.value).strip().lower() if cell.value else '')

                # Detect if first row is a header by checking ALL cells
                has_header = False
                if headers:
                    text_cells = 0
                    digit_cells = 0
                    for h in headers:
                        if not h:
                            continue
                        cleaned = h.replace(' ', '').replace('-', '').replace('_', '')
                        if cleaned.isdigit():
                            digit_cells += 1
                        else:
                            text_cells += 1
                            # Also check if any cell matches a known field name
                            if self._normalize_field_name(h):
                                has_header = True
                                break
                    if not has_header and text_cells > digit_cells:
                        has_header = True

                # Map columns to card fields using headers
                col_mapping = self._map_excel_columns(headers if has_header else [])
                # Keep track of unmapped header names for metadata
                unmapped_headers = {}
                if has_header:
                    for idx, h in enumerate(headers):
                        if h and idx not in col_mapping:
                            unmapped_headers[idx] = h

                start_row = 2 if has_header else 1

                for row_idx, row in enumerate(sheet.iter_rows(min_row=start_row, values_only=True), 1):
                    if not any(row):
                        continue

                    # Extract card data + preserve extra columns in metadata
                    card_data = {}
                    for col_idx, cell_value in enumerate(row):
                        if cell_value is None:
                            continue

                        val = str(cell_value).strip()
                        if not val:
                            continue

                        if col_idx in col_mapping:
                            card_data[col_mapping[col_idx]] = val
                        elif col_idx in unmapped_headers:
                            # Store extra columns with their header name
                            card_data[unmapped_headers[col_idx]] = val

                    if card_data:
                        self._process_import_card(
                            card_data, result, dry_run, skip_duplicates,
                            normalize, validate
                        )

                        if len(result.sample_cards) < 5:
                            result.sample_cards.append(card_data.copy())

                wb.close()

                # Save if not dry run
                if not dry_run and result.imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                if not dry_run and result.imported > 0:
                    self.rate_limiter.record_import(result.imported)

            except Exception as e:
                result.errors.append(f"Error reading Excel file: {str(e)}")

            result.duration_ms = int((time() - start_time) * 1000)
            return result
    
    def import_generic(
        self,
        file_path: str,
        dry_run: bool = False,
        skip_duplicates: bool = True,
        normalize: bool = True,
        validate: bool = True
    ) -> ImportResult:
        """
        Generic import for any supported format using automatic detection.
        This is the universal import method that handles all formats.

        Args:
            file_path: Path to the file
            dry_run: If True, analyze without importing
            skip_duplicates: Skip duplicate cards
            normalize: Normalize card data
            validate: Validate cards before import

        Returns:
            ImportResult with detailed statistics
        """
        with self._lock:
            return self.import_smart(file_path, dry_run, skip_duplicates, normalize, validate)
    
    def import_universal(
        self,
        file_path: str,
        dry_run: bool = False,
        skip_duplicates: bool = True,
        normalize: bool = True,
        validate: bool = True,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ) -> ImportResult:
        """
        Universal import that handles all formats including compressed files.

        Args:
            file_path: Path to the file or archive
            dry_run: If True, analyze without importing
            skip_duplicates: Skip duplicate cards
            normalize: Normalize card data
            validate: Validate cards before import
            progress_callback: Optional callback(current, total) for progress

        Returns:
            ImportResult with detailed statistics
        """
        with self._lock:
            return self.import_smart(file_path, dry_run, skip_duplicates, normalize, validate)
    
    # ==================== Import Helpers ====================
    
    def _import_compressed(
        self,
        file_path: str,
        dry_run: bool,
        skip_duplicates: bool,
        normalize: bool,
        validate: bool
    ) -> ImportResult:
        """Import from compressed file."""
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected="compressed",
                duration_ms=0,
                warnings=[]
            )

            try:
                extracted = self.compressed_handler.extract_all(file_path)

                for file_info in extracted:
                    # Import each extracted file
                    sub_result = self.import_smart(
                        file_info.path,
                        dry_run,
                        skip_duplicates,
                        normalize,
                        validate
                    )

                    result.imported += sub_result.imported
                    result.skipped += sub_result.skipped
                    result.errors.extend(sub_result.errors)
                    result.warnings.extend(sub_result.warnings)
                    result.duplicates_found += sub_result.duplicates_found
                    result.sample_cards.extend(sub_result.sample_cards[:5])

                # Cleanup extracted files
                import shutil
                import os
                for file_info in extracted:
                    try:
                        os.remove(file_info.path)
                    except Exception as e:
                        logger.error(f"Error: {e}", exc_info=True)
                try:
                    shutil.rmtree(os.path.dirname(extracted[0].path))
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)

                # P0-CRITIQUE: Record import for rate limiting
                # Note: Individual files already recorded, this is just aggregate tracking
                if not dry_run and result.imported > 0:
                    # Already recorded by sub-imports, no need to double-count
                    pass

            except Exception as e:
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                result.errors.append(f"Error extracting archive: {str(e)}")

            result.duration_ms = int((time() - start_time) * 1000)
            return result
    
    def _import_csv_advanced(
        self,
        file_path: str,
        detection: FormatDetectionResult,
        dry_run: bool,
        skip_duplicates: bool,
        normalize: bool,
        validate: bool
    ) -> ImportResult:
        """Internal advanced CSV import."""
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected=detection.format.value,
                duration_ms=0,
                warnings=[]
            )

            try:
                if not detection.detected_fields:
                    result.errors.append("No fields detected in CSV file - cannot map columns")
                    result.duration_ms = int((time() - start_time) * 1000)
                    return result

                # Build column mapping: index -> standard field name
                col_mapping = {}
                for i, field_name in enumerate(detection.detected_fields):
                    field = self._normalize_field_name(field_name)
                    if field:
                        col_mapping[i] = field

                if not col_mapping:
                    result.errors.append("No recognized card fields in CSV columns")
                    result.duration_ms = int((time() - start_time) * 1000)
                    return result

                with open(file_path, 'r', encoding=detection.encoding, errors='replace') as f:
                    reader = csv.reader(f, delimiter=detection.separator or ',')

                    start_idx = 1 if detection.has_header else 0

                    for row_idx, row in enumerate(reader, start=1):
                        if not row or row_idx < start_idx:
                            continue

                        # Map to card fields + preserve extra columns
                        card_data = {}
                        for i, value in enumerate(row):
                            val = value.strip()
                            if not val:
                                continue
                            if i in col_mapping:
                                card_data[col_mapping[i]] = val
                            elif i < len(detection.detected_fields):
                                # Store unmapped columns with their original header name
                                card_data[detection.detected_fields[i]] = val

                        if card_data:
                            self._process_import_card(
                                card_data, result, dry_run, skip_duplicates,
                                normalize, validate
                            )

                            if len(result.sample_cards) < 5:
                                result.sample_cards.append(card_data.copy())

                if not dry_run and result.imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                if not dry_run and result.imported > 0:
                    self.rate_limiter.record_import(result.imported)

            except Exception as e:
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                result.errors.append(f"Error reading CSV: {str(e)}")

            result.duration_ms = int((time() - start_time) * 1000)
            return result
    
    def _import_json_advanced(
        self,
        file_path: str,
        detection: FormatDetectionResult,
        dry_run: bool,
        skip_duplicates: bool,
        normalize: bool,
        validate: bool
    ) -> ImportResult:
        """Internal advanced JSON import."""
        with self._lock:
            start_time = time()
            result = self.ImportResult(
                imported=0,
                skipped=0,
                errors=[],
                format_detected=detection.format.value,
                duration_ms=0,
                warnings=[]
            )

            try:
                with open(file_path, 'r', encoding=detection.encoding, errors='replace') as f:
                    if detection.format == FileFormat.JSON_LINES:
                        # NDJSON format
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                card_data = json.loads(line)
                                self._process_import_card(
                                    card_data, result, dry_run, skip_duplicates,
                                    normalize, validate
                                )
                                if len(result.sample_cards) < 5:
                                    result.sample_cards.append(card_data.copy())
                            except json.JSONDecodeError:
                                continue
                    else:
                        # Regular JSON
                        data = json.load(f)
                        cards_data = data if isinstance(data, list) else [data]

                        for card_data in cards_data:
                            self._process_import_card(
                                card_data, result, dry_run, skip_duplicates,
                                normalize, validate
                            )
                            if len(result.sample_cards) < 5:
                                result.sample_cards.append(card_data.copy())

                if not dry_run and result.imported > 0:
                    self._save()

                # P0-CRITIQUE: Record import for rate limiting
                if not dry_run and result.imported > 0:
                    self.rate_limiter.record_import(result.imported)

            except Exception as e:
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                result.errors.append(f"Error reading JSON: {str(e)}")

            result.duration_ms = int((time() - start_time) * 1000)
            return result
    
    def _process_import_card(
        self,
        card_data: Dict[str, Any],
        result: ImportResult,
        dry_run: bool,
        skip_duplicates: bool,
        normalize: bool,
        validate: bool
    ):
        """Process a single card during import."""
        try:
            # Normalize data if requested
            if normalize:
                norm_result = self.data_normalizer.normalize_card(card_data)
                card_data = norm_result.data
                result.warnings.extend(norm_result.warnings)
                result.errors.extend([w for w in norm_result.warnings if not norm_result.is_valid])
            
            # Create Card object
            card = Card.from_dict(card_data)
            
            # Validate if requested
            if validate:
                is_valid, errors = self.validate_card(card)
                if not is_valid:
                    result.skipped += 1
                    result.errors.append(f"Card {card.number[:6]}...: {', '.join(errors)}")
                    return
            
            # Check for duplicates
            if skip_duplicates:
                existing_list = [c.to_dict() for c in self._cards.values()]
                dup_result = self.deduplicator.find_duplicates(card.to_dict(), existing_list)
                
                if dup_result.is_duplicate or dup_result.matches:
                    result.skipped += 1
                    result.duplicates_found += 1
                    return
            
            # Import card
            if not dry_run:
                self._cards[card.id] = card
            
            result.imported += 1
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.skipped += 1
            result.errors.append(f"Error processing card: {str(e)}")
    
    def _find_emoji_position(self, text: str) -> int:
        """Find the position of the first emoji in text."""
        for i, char in enumerate(text):
            if ord(char) >= 0x1F300:  # Emoji range
                return i
        return -1
    
    def _normalize_field_name(self, field_name: str) -> Optional[str]:
        """Normalize a field name to standard field."""
        field_lower = field_name.lower().strip()

        # Check text-based FIELD_MAPPING first
        for standard, variants in self.format_detector.FIELD_MAPPING.items():
            for variant in variants:
                if variant in field_lower:
                    return standard

        # Check emoji-based EMOJI_MARKERS (for bare emoji fields like "📅: 12/25")
        emoji_to_field = {
            'card': 'number',
            'number': 'number',
            'expiry': 'expiry',
            'cvv': 'cvv',
            'name': 'name',
            'address': 'address',
            'zip': 'zip',
            'country': 'country',
        }
        for marker_key, emojis in self.format_detector.EMOJI_MARKERS.items():
            for emoji in emojis:
                if emoji in field_name:
                    return emoji_to_field.get(marker_key, marker_key)

        return None
    
    def _map_excel_columns(self, headers: List[str]) -> Dict[int, str]:
        """Map Excel column indices to card field names."""
        mapping = {}
        
        for idx, header in enumerate(headers):
            field = self._normalize_field_name(header)
            if field:
                mapping[idx] = field
        
        # Default mapping if no headers
        if not mapping:
            mapping = {
                0: 'number',
                1: 'expiry_month',
                2: 'expiry_year',
                3: 'cvv',
                4: 'cardholder_name'
            }
        
        return mapping
    
    # ==================== CRUD ====================
    
    def create(self, card_data: Dict[str, Any]) -> Tuple[Optional[Card], List[str]]:
        """Create a new card."""
        with self._lock:
            card = Card.from_dict({**card_data, "id": ""})

            valid, errors = self.validate_card(card)
            if not valid:
                return None, errors

            if self._find_by_number(card.number):
                return None, ["Card number already exists"]

            self._cards[card.id] = card
            self._save()

            return card, []
    
    def get(self, card_id: str) -> Optional[Card]:
        """Get a card by ID."""
        with self._lock:
            return self._cards.get(card_id)
    
    def get_by_number(self, number: str) -> Optional[Card]:
        """Get a card by number."""
        with self._lock:
            return self._find_by_number(number)
    
    def get_all(self, filters: Optional[Dict[str, Any]] = None, masked: bool = True) -> List[Dict[str, Any]]:
        """Get all cards, optionally filtered. Returns masked data by default."""
        with self._lock:
            cards = list(self._cards.values())

            if filters:
                if "status" in filters:
                    cards = [c for c in cards if c.status == filters["status"]]
                if "type" in filters:
                    cards = [c for c in cards if c.type == filters["type"]]
                if "bin" in filters:
                    cards = [c for c in cards if c.bin.startswith(filters["bin"])]
                if "country" in filters:
                    cards = [c for c in cards if c.country == filters["country"]]

            if masked:
                return [c.to_dict_masked() for c in cards]
            return [c.to_dict() for c in cards]
    
    def update(self, card_id: str, updates: Dict[str, Any]) -> Tuple[Optional[Card], List[str]]:
        """Update a card."""
        with self._lock:
            card = self._cards.get(card_id)
            if not card:
                return None, ["Card not found"]

            # Apply updates
            for key, value in updates.items():
                if hasattr(card, key) and key not in ["id", "created_at"]:
                    setattr(card, key, value)

            self._save()
            return card, []
    
    def delete(self, card_id: str) -> bool:
        """Delete a card."""
        with self._lock:
            if card_id in self._cards:
                del self._cards[card_id]
                self._save()
                return True
            return False
    
    def delete_all(self) -> int:
        """Delete all cards."""
        with self._lock:
            count = len(self._cards)
            self._cards.clear()
            self._save()
            return count
    
    def count(self, filters: Optional[Dict[str, Any]] = None) -> int:
        """Count cards."""
        with self._lock:
            return len(self.get_all(filters))
    
    # ==================== Helpers ====================
    
    def _find_by_number(self, number: str) -> Optional[Card]:
        """Find card by number."""
        clean_number = number.replace(" ", "").replace("-", "")
        for card in self._cards.values():
            if card.number.replace(" ", "").replace("-", "") == clean_number:
                return card
        return None
    
    def get_pending(self) -> List[Card]:
        """Get all pending cards."""
        with self._lock:
            return [c for c in self._cards.values() if c.status == "pending"]
    
    def mark_tested(self, card_id: str, success: bool):
        """Mark a card as tested."""
        with self._lock:
            card = self._cards.get(card_id)
            if card:
                card.test_count += 1
                card.last_tested = datetime.utcnow().isoformat() + "Z"
                if success:
                    card.success_count += 1
                    card.status = "success"
                else:
                    card.status = "failed"
                self._save()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get card statistics."""
        with self._lock:
            cards = list(self._cards.values())

            return {
                "total": len(cards),
                "by_status": {
                    "pending": sum(1 for c in cards if c.status == "pending"),
                    "success": sum(1 for c in cards if c.status == "success"),
                    "failed": sum(1 for c in cards if c.status == "failed"),
                    "blocked": sum(1 for c in cards if c.status == "blocked"),
                },
                "by_type": {
                    "visa": sum(1 for c in cards if c.type == "visa"),
                    "mastercard": sum(1 for c in cards if c.type == "mastercard"),
                    "amex": sum(1 for c in cards if c.type == "amex"),
                    "other": sum(1 for c in cards if c.type not in ["visa", "mastercard", "amex"]),
                },
                "tested": sum(1 for c in cards if c.test_count > 0),
                "success_rate": (
                    sum(c.success_count for c in cards) / max(sum(c.test_count for c in cards), 1)
                ) * 100
            }
