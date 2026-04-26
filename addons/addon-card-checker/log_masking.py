"""
Log Masking - Automatic masking of sensitive data in logs.

This module provides automatic filtering and masking of sensitive data
in logs to prevent accidental exposure of:
- Card numbers (PAN)
- CVV/CVC codes
- Email addresses
- API keys and tokens
- Passwords and secrets

Usage:
    from log_masking import setup_log_masking, setup_all_card_checker_loggers

    # Setup for specific logger
    setup_log_masking('my.logger')

    # Setup for all card-checker loggers
    setup_all_card_checker_loggers()
"""

import re
import logging
from typing import Any, Dict, List, Tuple, Callable, Union


def _mask_card(number: str) -> str:
    """
    Mask a card number (keep first 4 and last 4 digits).

    Args:
        number: Card number (may include spaces or dashes)

    Returns:
        Masked card number (e.g., "4111****1111")
    """
    # Remove non-digit characters
    clean = re.sub(r'\D', '', str(number))

    # If too short, fully mask
    if len(clean) < 8:
        return '****'

    # Keep first 4 and last 4, always use exactly 4 asterisks for middle
    return f"{clean[:4]}****{clean[-4:]}"


def _mask_email(match) -> str:
    """
    Partially mask an email address.

    Args:
        match: Regex match object

    Returns:
        Masked email (e.g., "ab***@example.com")
    """
    local = match.group(1)
    domain = match.group(2)

    # Keep first 2 chars of local part
    if len(local) > 2:
        masked_local = f"{local[:2]}***"
    else:
        masked_local = "***"

    return f"{masked_local}@{domain}"


class SensitiveDataMasker(logging.Filter):
    """
    Logging filter that automatically masks sensitive data.

    This filter is applied to log records before they are formatted,
    ensuring that sensitive data is masked regardless of the output format.

    Patterns masked:
    - Card numbers (13-19 digits, various formats)
    - CVV/CVC codes (3-4 digits after keywords)
    - Email addresses (partial masking)
    - API keys/tokens (various patterns)
    - Authorization headers
    - Passwords and secrets

    Example:
        logger = logging.getLogger('my.logger')
        logger.addFilter(SensitiveDataMasker())

        # This will be automatically masked
        logger.info("Processing card 4111111111111111")
        # Output: "Processing card 4111****1111"
    """

    # Patterns to detect and mask: (pattern, replacement)
    # Replacement can be a string or a callable that takes a match object
    PATTERNS: List[Tuple[Union[str, re.Pattern], Union[str, Callable]]] = [
        # Card numbers (various formats)
        # Matches: 4111111111111111, 4111-1111-1111-1111, 4111 1111 1111 1111, 4111  1111  1111  1111
        (r'\b(\d{4}[-\s]*\d{4}[-\s]*\d{4}[-\s]*\d{1,7})\b', lambda m: _mask_card(m.group(1))),

        # CVV/CVC patterns
        # Matches: cvv: 123, cvc=456, security_code: 789, CVV is 123
        (r'(cvv|cvc|cvv2|cvc2|security_?code)[\s:=]+(?:is\s+)?(\d{3,4})', r'\1=***'),

        # Email addresses (partial masking)
        (r'\b([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})\b', _mask_email),

        # API keys/tokens (common patterns)
        # Matches: api_key=abc123, token: xyz789, secret=secret123
        (r'(api[_-]?key|token|secret|password)[\s:=]+([^\s,}\]]+)', r'\1=***REDACTED***'),

        # Authorization headers
        # Matches: Authorization: Bearer token123
        (r'(Authorization|Bearer):\s*([^\s,}\]]+)', r'\1: ***'),

        # Generic key-value with "password" or "secret"
        (r'(["\']?(?:password|passwd|pwd|secret)["\']?\s*[:=]\s*["\']?)([^"\'}\],\s]+)', r'\1***'),
    ]

    def filter(self, record: logging.LogRecord) -> bool:
        """
        Filter log record to mask sensitive data.

        Args:
            record: Log record to filter

        Returns:
            True to allow the record to be logged (after masking)
        """
        # Mask in the message
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            record.msg = self._mask_sensitive(record.msg)

        # Mask in args
        if hasattr(record, 'args') and record.args:
            if isinstance(record.args, dict):
                record.args = self._mask_dict(record.args)
            elif isinstance(record.args, (list, tuple)):
                record.args = tuple(self._mask_value(arg) for arg in record.args)

        return True

    def _mask_sensitive(self, text: str) -> str:
        """
        Mask sensitive data in text using defined patterns.

        Args:
            text: Text to mask

        Returns:
            Text with sensitive data masked
        """
        for pattern, replacement in self.PATTERNS:
            if callable(replacement):
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
            else:
                text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        return text

    def _mask_dict(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Recursively mask sensitive fields in dictionary.

        Known sensitive keys are fully masked, while other values
        are processed for potential sensitive content.

        Args:
            data: Dictionary to mask

        Returns:
            Dictionary with sensitive data masked
        """
        masked = {}

        # Known sensitive keys (case-insensitive)
        sensitive_keys = {
            'number', 'card_number', 'pan', 'cardnumber',
            'cvv', 'cvc', 'cvv2', 'cvc2', 'security_code', 'securitycode',
            'password', 'passwd', 'pwd',
            'api_key', 'apikey', 'token', 'access_token', 'refresh_token',
            'secret', 'client_secret', 'api_secret',
            'authorization', 'auth', 'bearer',
            'expiry', 'exp_month', 'exp_year',  # Keep these for context, but mask values
        }

        for key, value in data.items():
            key_lower = key.lower().replace('_', '').replace('-', '')

            # Check if key is sensitive
            if any(sens_key in key_lower for sens_key in sensitive_keys):
                # Determine masking strategy based on key type
                if any(k in key_lower for k in ['cvv', 'cvc', 'security']):
                    masked[key] = '***'
                elif any(k in key_lower for k in ['number', 'pan', 'card']):
                    masked[key] = _mask_card(str(value)) if value else '****'
                else:
                    masked[key] = '***REDACTED***'
            elif isinstance(value, dict):
                # Recursively mask nested dicts
                masked[key] = self._mask_dict(value)
            elif isinstance(value, (list, tuple)):
                # Mask lists/tuples
                masked[key] = type(value)(self._mask_value(item) for item in value)
            elif isinstance(value, str):
                # Mask string values
                masked[key] = self._mask_sensitive(value)
            else:
                # Keep other types as-is
                masked[key] = value

        return masked

    def _mask_value(self, value: Any) -> Any:
        """
        Mask a single value of any type.

        Args:
            value: Value to mask

        Returns:
            Masked value
        """
        if isinstance(value, str):
            return self._mask_sensitive(value)
        elif isinstance(value, dict):
            return self._mask_dict(value)
        elif isinstance(value, (list, tuple)):
            return type(value)(self._mask_value(item) for item in value)
        return value


def setup_log_masking(logger_name: str = None) -> logging.Logger:
    """
    Setup log masking for a specific logger.

    This function adds the SensitiveDataMasker filter to the specified logger
    if it hasn't been added already.

    Args:
        logger_name: Logger name (None for root logger)

    Returns:
        Logger instance with masking enabled

    Example:
        logger = setup_log_masking('addon-card-checker')
        logger.info("Card: 4111111111111111")  # Will be masked
    """
    logger = logging.getLogger(logger_name)

    # Check if filter already added (avoid duplicates)
    for f in logger.filters:
        if isinstance(f, SensitiveDataMasker):
            return logger

    # Add masking filter
    masker = SensitiveDataMasker()
    logger.addFilter(masker)

    return logger


def setup_all_card_checker_loggers():
    """
    Setup masking for all card-checker related loggers.

    This ensures comprehensive protection across all logging points
    in the card-checker addon.

    Call this once during addon initialization.
    """
    # Known card-checker loggers
    base_loggers = [
        'addon-card-checker',
        'addon-card-checker.api',
        'addon-card-checker.card_manager',
        'addon-card-checker.test_runner',
        'addon-card-checker.result_tracker',
        'addon-card-checker.security',
        'addon-card-checker.importer',
        'addon-card-checker.batch',
    ]

    # Setup each logger
    for logger_name in base_loggers:
        setup_log_masking(logger_name)

    # Also setup root logger as fallback
    setup_log_masking()

    # Log confirmation (this message itself will be masked if needed)
    logger = logging.getLogger('addon-card-checker')
    logger.info("Sensitive data masking activated for all card-checker loggers")


def mask_data(data: Any) -> Any:
    """
    Manually mask sensitive data in any Python object.

    Use this for explicitly masking data before logging,
    though the automatic filter should handle most cases.

    Args:
        data: Data to mask (dict, str, list, etc.)

    Returns:
        Masked data

    Example:
        masked = mask_data({"card_number": "4111111111111111"})
        logger.info(f"Data: {masked}")
    """
    masker = SensitiveDataMasker()
    return masker._mask_value(data)


# Export public API
__all__ = [
    'SensitiveDataMasker',
    'setup_log_masking',
    'setup_all_card_checker_loggers',
    'mask_data',
]
