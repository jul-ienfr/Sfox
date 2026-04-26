"""
Import Security - Security controls for card import operations.
Validates files, sanitizes data, and enforces rate limits.
"""

import os
import re
import logging
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger("addon-card-checker.import_security")


@dataclass
class SecurityValidationResult:
    """Result of security validation."""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    sanitized: bool = False
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'is_valid': self.is_valid,
            'errors': self.errors,
            'warnings': self.warnings,
            'sanitized': self.sanitized,
            'metadata': self.metadata
        }


class ImportSecurity:
    """
    Security controls for card import operations.
    
    Features:
    - File validation (size, extension, content)
    - Data sanitization (XSS prevention)
    - Rate limiting
    - Content scanning for threats
    """

    # Constants
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MAX_CARD_COUNT = 10000  # Maximum cards per import
    MAX_FIELD_LENGTH = 1000  # Maximum field length

    # Blocked file extensions
    BLOCKED_EXTENSIONS = {
        '.exe', '.bat', '.cmd', '.sh', '.ps1', '.dll', '.so',
        '.dylib', '.app', '.deb', '.rpm', '.dmg', '.iso',
        '.scr', '.vbs', '.js', '.jar', '.com', '.pif'
    }

    # Allowed file extensions for imports
    ALLOWED_EXTENSIONS = {
        '.txt', '.csv', '.json', '.xml', '.yaml', '.yml',
        '.xlsx', '.xls', '.zip', '.gz', '.bz2'
    }

    # XSS patterns to detect and remove
    XSS_PATTERNS = [
        r'<script[^>]*>.*?</script>',
        r'javascript:',
        r'on\w+\s*=',  # Event handlers like onclick=
        r'<iframe[^>]*>',
        r'<embed[^>]*>',
        r'<object[^>]*>',
    ]

    # SQL injection patterns (non-greedy to prevent ReDoS)
    SQL_INJECTION_PATTERNS = [
        r"(\bor\b|\band\b).{0,100}(\bwhere\b|\bselect\b|\bdrop\b|\bdelete\b|\binsert\b|\bupdate\b)",
        r"';.{0,50}--",
        r"'\s*(or|and)\s*'.{0,50}='",
    ]

    def __init__(
        self,
        max_file_size: int = MAX_FILE_SIZE,
        max_card_count: int = MAX_CARD_COUNT,
        enable_rate_limit: bool = True,
        rate_limit_window: int = 3600,  # 1 hour
        rate_limit_max: int = 100  # Max imports per window
    ):
        """
        Initialize ImportSecurity.
        
        Args:
            max_file_size: Maximum file size in bytes
            max_card_count: Maximum cards per import
            enable_rate_limit: Enable rate limiting
            rate_limit_window: Rate limit window in seconds
            rate_limit_max: Max imports per window per user
        """
        self.max_file_size = max_file_size
        self.max_card_count = max_card_count
        self.enable_rate_limit = enable_rate_limit
        self.rate_limit_window = rate_limit_window
        self.rate_limit_max = rate_limit_max
        
        # Rate limit tracking: user_id -> list of timestamps
        self._rate_limit_tracking: Dict[str, List[datetime]] = defaultdict(list)

    def validate_file(
        self,
        file_path: str,
        user_id: Optional[str] = None
    ) -> SecurityValidationResult:
        """
        Validate a file for import.
        
        Args:
            file_path: Path to the file
            user_id: Optional user ID for rate limiting
            
        Returns:
            SecurityValidationResult with validation status
        """
        result = SecurityValidationResult(is_valid=True)
        
        # Check rate limit
        if self.enable_rate_limit and user_id:
            if not self._check_rate_limit(user_id):
                result.is_valid = False
                result.errors.append(
                    f"Rate limit exceeded: max {self.rate_limit_max} "
                    f"imports per {self.rate_limit_window} seconds"
                )
                return result
        
        # Check file exists
        path = Path(file_path)
        if not path.exists():
            result.is_valid = False
            result.errors.append(f"File not found: {file_path}")
            return result
        
        # Check file size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            result.is_valid = False
            result.errors.append(
                f"File too large: {file_size / 1024 / 1024:.1f}MB "
                f"(max: {self.max_file_size / 1024 / 1024:.1f}MB)"
            )
        elif file_size == 0:
            result.is_valid = False
            result.errors.append("File is empty")
        
        # Check file extension
        ext = path.suffix.lower()
        if ext in self.BLOCKED_EXTENSIONS:
            result.is_valid = False
            result.errors.append(f"Blocked file type: {ext}")
        elif ext not in self.ALLOWED_EXTENSIONS:
            result.warnings.append(f"Uncommon file type: {ext}")
        
        # Check for path traversal in filename
        try:
            resolved = path.resolve()
            # Ensure the resolved path doesn't escape the expected directory
            if '..' in str(path.name) or '\x00' in str(path):
                result.is_valid = False
                result.errors.append("Invalid file path: path traversal detected")
        except (OSError, ValueError):
            result.is_valid = False
            result.errors.append("Invalid file path")
        
        # Scan file content for threats
        if path.stat().st_size < 10 * 1024 * 1024:  # Only scan files < 10MB
            threats = self._scan_file_for_threats(file_path)
            if threats:
                result.is_valid = False
                result.errors.extend(threats)
        
        # Store metadata
        result.metadata = {
            'file_size': file_size,
            'extension': ext,
            'filename': path.name,
        }
        
        return result

    def sanitize_card_data(
        self,
        card_data: Dict[str, Any]
    ) -> SecurityValidationResult:
        """
        Sanitize card data to remove potential threats.
        
        Args:
            card_data: Card data to sanitize
            
        Returns:
            SecurityValidationResult with sanitized data
        """
        result = SecurityValidationResult(is_valid=True)
        sanitized = card_data.copy()
        was_sanitized = False
        
        for key, value in sanitized.items():
            if isinstance(value, str):
                # Remove XSS threats
                original_value = value
                value = self._remove_xss(value)
                
                # Remove SQL injection patterns
                value = self._remove_sql_injection(value)
                
                # Limit field length
                if len(value) > self.MAX_FIELD_LENGTH:
                    value = value[:self.MAX_FIELD_LENGTH]
                    result.warnings.append(
                        f"Field '{key}' truncated to {self.MAX_FIELD_LENGTH} characters"
                    )
                
                # Strip control characters
                value = self._remove_control_chars(value)
                
                if value != original_value:
                    was_sanitized = True
                
                sanitized[key] = value
        
        result.sanitized = was_sanitized
        result.metadata = {'sanitized_data': sanitized}
        
        return result

    def sanitize_batch(
        self,
        cards: List[Dict[str, Any]]
    ) -> SecurityValidationResult:
        """
        Sanitize a batch of card data.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            SecurityValidationResult with all sanitized cards
        """
        result = SecurityValidationResult(is_valid=True)
        
        # Check card count
        if len(cards) > self.max_card_count:
            result.is_valid = False
            result.errors.append(
                f"Too many cards: {len(cards)} (max: {self.max_card_count})"
            )
            return result
        
        sanitized_cards = []
        total_sanitized = 0
        
        for card in cards:
            card_result = self.sanitize_card_data(card)
            sanitized_cards.append(card_result.metadata.get('sanitized_data', card))
            if card_result.sanitized:
                total_sanitized += 1
            
            if card_result.errors:
                result.errors.extend(card_result.errors)
        
        result.sanitized = total_sanitized > 0
        result.warnings.append(f"Sanitized {total_sanitized}/{len(cards)} cards")
        result.metadata = {'sanitized_cards': sanitized_cards}
        
        return result

    def check_rate_limit(self, user_id: str) -> bool:
        """
        Check if a user has exceeded their rate limit.
        
        Args:
            user_id: User identifier
            
        Returns:
            True if within limit, False if exceeded
        """
        return self._check_rate_limit(user_id)

    def record_import(self, user_id: str) -> None:
        """
        Record an import for rate limiting.
        
        Args:
            user_id: User identifier
        """
        self._rate_limit_tracking[user_id].append(datetime.now())

    def reset_rate_limit(self, user_id: Optional[str] = None) -> None:
        """
        Reset rate limit tracking.
        
        Args:
            user_id: Specific user to reset, or all if None
        """
        if user_id:
            self._rate_limit_tracking[user_id] = []
        else:
            self._rate_limit_tracking.clear()

    # ==================== Private methods ====================

    def _check_rate_limit(self, user_id: str) -> bool:
        """Check if user is within rate limit."""
        now = datetime.now()
        window_start = now - timedelta(seconds=self.rate_limit_window)
        
        # Get user's imports within window
        imports = self._rate_limit_tracking[user_id]
        
        # Remove old imports outside window
        self._rate_limit_tracking[user_id] = [
            imp for imp in imports if imp > window_start
        ]
        
        # Check count
        return len(self._rate_limit_tracking[user_id]) < self.rate_limit_max

    def _scan_file_for_threats(self, file_path: str) -> List[str]:
        """Scan file content for potential threats."""
        threats = []
        
        try:
            # Read first 10KB
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(10240)
            
            # Check for script tags
            if '<script' in content.lower():
                threats.append("Potential script injection detected")
            
            # Check for executable patterns
            if re.search(r'MZ[\x90\x00]{3}', content, re.IGNORECASE):
                threats.append("Potential executable file content")
            
            # Check for suspicious patterns
            suspicious_patterns = [
                r'eval\s*\(',
                r'document\.write',
                r'<iframe',
                r'javascript:',
            ]
            
            for pattern in suspicious_patterns:
                if re.search(pattern, content, re.IGNORECASE):
                    threats.append(f"Suspicious pattern detected: {pattern}")
                    break
                    
        except Exception as e:
            logger.warning(f"Error scanning file {file_path}: {e}")
        
        return threats

    def _remove_xss(self, text: str) -> str:
        """Remove potential XSS threats from text."""
        for pattern in self.XSS_PATTERNS:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE | re.DOTALL)
        
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        
        return text.strip()

    def _remove_sql_injection(self, text: str) -> str:
        """Remove potential SQL injection patterns."""
        for pattern in self.SQL_INJECTION_PATTERNS:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)
        return text

    def _remove_control_chars(self, text: str) -> str:
        """Remove control characters except newline and tab."""
        # Allow \n, \r, \t
        return ''.join(c for c in text if c.isprintable() or c in '\n\r\t')

    def generate_content_hash(self, file_path: str) -> str:
        """
        Generate hash of file content for integrity checking.
        
        Args:
            file_path: Path to the file
            
        Returns:
            SHA256 hash of file content
        """
        sha256_hash = hashlib.sha256()
        
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                sha256_hash.update(chunk)
        
        return sha256_hash.hexdigest()


# Convenience functions
def validate_import_file(
    file_path: str,
    user_id: Optional[str] = None
) -> SecurityValidationResult:
    """
    Convenience function to validate an import file.
    
    Args:
        file_path: Path to the file
        user_id: Optional user ID for rate limiting
        
    Returns:
        SecurityValidationResult
    """
    security = ImportSecurity()
    return security.validate_file(file_path, user_id)


def sanitize_card(card_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function to sanitize card data.
    
    Args:
        card_data: Card data to sanitize
        
    Returns:
        Sanitized card data
    """
    security = ImportSecurity()
    result = security.sanitize_card_data(card_data)
    return result.metadata.get('sanitized_data', card_data)


def is_rate_limited(user_id: str) -> bool:
    """
    Convenience function to check if user is rate limited.
    
    Args:
        user_id: User identifier
        
    Returns:
        True if rate limited (exceeded limit)
    """
    security = ImportSecurity()
    return not security.check_rate_limit(user_id)


def file_content_hash(file_path: str) -> str:
    """
    Convenience function to get file content hash.
    
    Args:
        file_path: Path to the file
        
    Returns:
        SHA256 hash
    """
    security = ImportSecurity()
    return security.generate_content_hash(file_path)
