"""
Security Module - Data protection, encryption, and compliance.

Phase 8: Security and Best Practices
- AES-128-CBC encryption (Fernet) for card numbers
- Masking in logs
- Secure CVV handling
- Auto-purge old data
- Encrypted exports
- Audit logging
- Rate limiting
- Retry logic
"""

import os
import json
import base64
import hashlib
import hmac
import logging
import re
import gzip
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict, field
from threading import Lock
import secrets

logger = logging.getLogger("addon-card-checker.security")


def _restrict_file_permissions(filepath: Path) -> bool:
    """
    Restrict file permissions to owner-only access.

    On Unix/Linux: chmod 600.
    On Windows: icacls to remove inheritance and grant only current user.

    Returns True if permissions were successfully restricted.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        return False

    if os.name == "nt":
        # Windows: use icacls to restrict access to current user only
        try:
            username = os.environ.get("USERNAME", os.environ.get("USER", ""))
            if not username:
                logger.warning("Cannot determine Windows username for file permissions")
                return False

            filepath_str = str(filepath)
            # Disable inheritance, remove all inherited ACEs
            subprocess.run(
                ["icacls", filepath_str, "/inheritance:r"],
                capture_output=True, check=True, timeout=10
            )
            # Grant full control to current user only
            subprocess.run(
                ["icacls", filepath_str, "/grant:r", f"{username}:(F)"],
                capture_output=True, check=True, timeout=10
            )
            logger.debug(f"Restricted Windows permissions on {filepath.name}")
            return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired) as e:
            logger.warning(f"Could not set Windows permissions on {filepath.name}: {e}")
            return False
    else:
        # Unix/Linux/macOS
        try:
            os.chmod(filepath, 0o600)
            return True
        except OSError as e:
            logger.warning(f"Could not set Unix permissions on {filepath.name}: {e}")
            return False


# ==================== Encryption ====================

class CardEncryption:
    """
    AES-128-CBC encryption (Fernet) for card data at rest.

    Uses Fernet (AES-128 in CBC mode with HMAC-SHA256).
    When 'cryptography' is not installed, operates in degraded mode
    (no encryption) with warnings.
    """

    def __init__(self, key: Optional[str] = None):
        self._key = key
        self._cipher = None
        self._has_crypto = False
        self._init_cipher()

    def _init_cipher(self):
        """Initialize encryption cipher."""
        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

            if not self._key:
                # Generate or load key
                self._key = self._get_or_create_key()

            # Get or create unique salt per installation (SECURITY FIX)
            salt = self._get_or_create_salt()

            # Derive key using PBKDF2 (OWASP 2023: 600000 iterations minimum)
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=600000,
            )
            derived_key = base64.urlsafe_b64encode(kdf.derive(self._key.encode()))
            self._cipher = Fernet(derived_key)
            self._has_crypto = True

        except ImportError:
            logger.warning(
                "'cryptography' package not installed - card data encryption DISABLED. "
                "Install it with: pip install cryptography"
            )
            self._has_crypto = False
            self._cipher = None
    
    def _get_or_create_key(self) -> str:
        """Get or create encryption key.

        Checks SWIFTFOX_ENCRYPTION_KEY env var first, then falls back to file.
        """
        # E2: Check environment variable first
        env_key = os.environ.get("SWIFTFOX_ENCRYPTION_KEY")
        if env_key:
            return env_key

        key_file = Path(__file__).parent.parent.parent / "data" / ".card_checker_key"

        if key_file.exists():
            return key_file.read_text(encoding='utf-8').strip()

        # Generate new key
        key = secrets.token_urlsafe(32)
        key_file.parent.mkdir(parents=True, exist_ok=True)
        key_file.write_text(key, encoding='utf-8')

        # Restrict file permissions (owner read/write only)
        _restrict_file_permissions(key_file)

        return key

    def _get_or_create_salt(self) -> bytes:
        """Get or create unique salt per installation.

        Checks SWIFTFOX_ENCRYPTION_SALT env var first (base64-encoded),
        then falls back to file.
        """
        # E6: Check environment variable first
        env_salt = os.environ.get("SWIFTFOX_ENCRYPTION_SALT")
        if env_salt:
            return base64.urlsafe_b64decode(env_salt)

        salt_file = Path(__file__).parent.parent.parent / "data" / ".card_checker_salt"

        if salt_file.exists():
            # Load existing salt
            return base64.urlsafe_b64decode(salt_file.read_text(encoding='utf-8').strip())

        # Generate new random salt (32 bytes)
        salt = secrets.token_bytes(32)
        salt_file.parent.mkdir(parents=True, exist_ok=True)
        # Store as base64 for easy file storage
        salt_file.write_text(base64.urlsafe_b64encode(salt).decode(), encoding='utf-8')

        # Restrict file permissions (owner read/write only)
        _restrict_file_permissions(salt_file)

        logger.info("Generated new unique encryption salt for this installation")
        return salt
    
    def encrypt(self, data: str) -> str:
        """Encrypt data using Fernet (AES-128-CBC + HMAC-SHA256)."""
        if not data:
            return data

        if not self._has_crypto:
            raise RuntimeError(
                "Cannot encrypt card data: 'cryptography' package not installed. "
                "Install with: pip install cryptography"
            )

        encrypted = self._cipher.encrypt(data.encode())
        return f"ENC:{base64.urlsafe_b64encode(encrypted).decode()}"

    def decrypt(self, data: str) -> str:
        """Decrypt data."""
        if not data:
            return data

        if data.startswith("ENC:"):
            if not self._has_crypto:
                logger.error(
                    "Cannot decrypt ENC: data without 'cryptography' package. "
                    "Install with: pip install cryptography"
                )
                return data  # Return as-is rather than crash
            encrypted = base64.urlsafe_b64decode(data[4:])
            return self._cipher.decrypt(encrypted).decode()

        if data.startswith("OBF:"):
            raise ValueError(
                "OBF-encoded data detected (legacy XOR). "
                "Re-import cards to migrate to proper encryption."
            )

        # Not encrypted (plaintext) - return as-is for backward compat during migration
        logger.warning("Unencrypted card data detected - re-save to encrypt automatically")
        return data

    def is_encrypted(self, data: str) -> bool:
        """Check if data is encrypted."""
        return isinstance(data, str) and data.startswith("ENC:")


# ==================== Masking ====================

class CardMasking:
    """
    Mask sensitive card data for logging and display.
    
    Patterns:
    - Full: 4111111111111111 -> 4111****1111
    - Last4: **** **** **** 1111
    - BIN: 411111******
    """
    
    @staticmethod
    def mask_card_number(number: str, style: str = "default") -> str:
        """
        Mask a card number.
        
        Styles:
        - default: 4111****1111 (first 4, last 4)
        - last4: ****1111
        - bin: 411111******
        - full: ****************
        """
        if not number:
            return "****"
        
        # Clean number
        clean = re.sub(r'\D', '', number)
        
        if len(clean) < 8:
            return "****"
        
        if style == "last4":
            return f"****{clean[-4:]}"
        elif style == "bin":
            return f"{clean[:6]}{'*' * (len(clean) - 6)}"
        elif style == "full":
            return "*" * len(clean)
        else:  # default
            return f"{clean[:4]}{'*' * (len(clean) - 8)}{clean[-4:]}"
    
    @staticmethod
    def mask_cvv(cvv: str) -> str:
        """Mask CVV completely."""
        return "***" if cvv else ""
    
    @staticmethod
    def mask_expiry(month: str, year: str) -> str:
        """Show expiry (usually ok to display)."""
        return f"{month}/{year[-2:]}" if month and year else "**/**"
    
    @staticmethod
    def mask_in_text(text: str) -> str:
        """
        Find and mask card numbers in arbitrary text.
        """
        if not text:
            return text
        
        # Pattern for card numbers (13-19 digits, possibly with spaces/dashes)
        pattern = r'\b(\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{1,7})\b'
        
        def mask_match(match):
            number = re.sub(r'\D', '', match.group(1))
            if 13 <= len(number) <= 19:
                return CardMasking.mask_card_number(number)
            return match.group(0)
        
        return re.sub(pattern, mask_match, text)
    
    @staticmethod
    def mask_dict(data: Dict[str, Any], sensitive_fields: List[str] = None) -> Dict[str, Any]:
        """
        Mask sensitive fields in a dictionary.
        """
        if sensitive_fields is None:
            sensitive_fields = ['number', 'card_number', 'cvv', 'cvc', 'cvv2', 'security_code']
        
        result = {}
        for key, value in data.items():
            if key.lower() in sensitive_fields:
                if 'cvv' in key.lower() or 'cvc' in key.lower():
                    result[key] = CardMasking.mask_cvv(str(value))
                else:
                    result[key] = CardMasking.mask_card_number(str(value))
            elif isinstance(value, dict):
                result[key] = CardMasking.mask_dict(value, sensitive_fields)
            else:
                result[key] = value
        
        return result


# ==================== Secure Storage ====================

class SecureCardStorage:
    """
    Secure storage for card data with encryption and auto-purge.
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.encryption = CardEncryption()
        self._lock = Lock()
    
    def encrypt_card_data(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Encrypt sensitive card fields."""
        result = card.copy()
        
        # Encrypt card number
        if 'number' in result and not self.encryption.is_encrypted(result.get('number', '')):
            result['number'] = self.encryption.encrypt(result['number'])
        
        # Hash CVV (don't store raw, only hash for comparison)
        if 'cvv' in result:
            cvv = result['cvv']
            if not cvv.startswith('HASH:'):
                # Use HMAC-SHA256 with installation key for salted hashing
                key = self.encryption._key or "default"
                mac = hmac.new(key.encode(), cvv.encode(), hashlib.sha256).hexdigest()[:16]
                result['cvv_hash'] = f"HASH:{mac}"
                result['cvv'] = "***"  # Don't store actual CVV
        
        return result
    
    def decrypt_card_data(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Decrypt card fields for use."""
        result = card.copy()
        
        if 'number' in result:
            result['number'] = self.encryption.decrypt(result['number'])
        
        return result
    
    def verify_cvv(self, stored_hash: str, cvv: str) -> bool:
        """Verify CVV against stored hash (HMAC-SHA256 with installation key)."""
        if not stored_hash.startswith('HASH:'):
            return False

        stored = stored_hash[5:]
        key = self.encryption._key or "default"
        computed = hmac.new(key.encode(), cvv.encode(), hashlib.sha256).hexdigest()[:16]

        # Also try legacy plain SHA256 for backward compatibility
        if not secrets.compare_digest(stored, computed):
            legacy = hashlib.sha256(cvv.encode()).hexdigest()[:16]
            return secrets.compare_digest(stored, legacy)

        return True


# ==================== Auto Purge ====================

class DataPurge:
    """
    Automatic purge of old data for compliance.
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self._lock = Lock()
    
    def purge_old_results(self, max_age_days: int = 90) -> int:
        """Purge results older than max_age_days."""
        results_file = self.data_dir / "card_test_results.json"
        
        if not results_file.exists():
            return 0
        
        cutoff = datetime.utcnow() - timedelta(days=max_age_days)
        purged = 0
        
        with self._lock:
            try:
                with open(results_file, 'r', encoding='utf-8') as f:
                    results = json.load(f)
                
                original_count = len(results)
                results = [r for r in results if self._is_recent(r, cutoff)]
                purged = original_count - len(results)
                
                with open(results_file, 'w', encoding='utf-8') as f:
                    json.dump(results, f, indent=2)
                
                logger.info(f"Purged {purged} old results")
                
            except Exception as e:
                logger.error(f"Purge failed: {e}")
        
        return purged
    
    def purge_old_logs(self, max_age_days: int = 30) -> int:
        """Purge log files older than max_age_days."""
        logs_dir = self.data_dir / "logs" / "card_checker"
        
        if not logs_dir.exists():
            return 0
        
        cutoff = datetime.utcnow() - timedelta(days=max_age_days)
        purged = 0
        
        for log_file in logs_dir.glob("**/*.json*"):
            try:
                mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
                if mtime < cutoff:
                    log_file.unlink()
                    purged += 1
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        logger.info(f"Purged {purged} old log files")
        return purged
    
    def purge_old_screenshots(self, max_age_days: int = 30) -> int:
        """Purge screenshot files older than max_age_days."""
        screenshots_dir = self.data_dir / "screenshots" / "card_checker"
        
        if not screenshots_dir.exists():
            return 0
        
        cutoff = datetime.utcnow() - timedelta(days=max_age_days)
        purged = 0
        
        for screenshot in screenshots_dir.glob("**/*.png"):
            try:
                mtime = datetime.fromtimestamp(screenshot.stat().st_mtime)
                if mtime < cutoff:
                    screenshot.unlink()
                    purged += 1
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        logger.info(f"Purged {purged} old screenshots")
        return purged
    
    def _is_recent(self, result: Dict, cutoff: datetime) -> bool:
        """Check if result is recent."""
        try:
            tested_at = result.get("tested_at", "")
            if not tested_at:
                return True  # Keep if no date
            
            date = datetime.fromisoformat(tested_at.replace("Z", ""))
            return date >= cutoff
        except (ValueError, TypeError):
            return True


# ==================== Encrypted Export ====================

class SecureExport:
    """
    Export data with optional encryption.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.encryption = CardEncryption()
    
    def export_encrypted(self, data: Dict[str, Any], password: Optional[str] = None) -> bytes:
        """
        Export data as encrypted JSON.
        """
        # Serialize to JSON
        json_str = json.dumps(data, indent=2, ensure_ascii=False)
        
        # Compress
        compressed = gzip.compress(json_str.encode('utf-8'))
        
        # Encrypt if password provided
        if password:
            temp_enc = CardEncryption(key=password)
            if not temp_enc._has_crypto:
                logger.warning("Export without encryption - 'cryptography' package not installed")
                return compressed
            encrypted = temp_enc.encrypt(base64.b64encode(compressed).decode())
            return encrypted.encode()
        else:
            return compressed
    
    def import_encrypted(self, data: bytes, password: Optional[str] = None) -> Dict[str, Any]:
        """
        Import encrypted data.
        """
        if password:
            temp_enc = CardEncryption(key=password)
            decrypted = temp_enc.decrypt(data.decode())
            decompressed = gzip.decompress(base64.b64decode(decrypted))
        else:
            decompressed = gzip.decompress(data)
        
        return json.loads(decompressed.decode('utf-8'))


# ==================== Audit Logging ====================

@dataclass
class AuditEntry:
    """An audit log entry."""
    id: str
    timestamp: str
    action: str
    user: str
    resource_type: str
    resource_id: str
    details: Dict[str, Any] = field(default_factory=dict)
    ip_address: str = ""
    user_agent: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AuditLogger:
    """
    Audit logging for compliance and security.
    """
    
    AUDIT_FILE = "card_checker_audit.json"
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.audit_file = self.data_dir / self.AUDIT_FILE
        self._lock = Lock()
        self._entries: List[AuditEntry] = []
        self._load()
    
    def _load(self):
        """Load existing audit entries."""
        if self.audit_file.exists():
            try:
                with open(self.audit_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._entries = [AuditEntry(**e) for e in data]
            except Exception as e:
                logger.error(f"Failed to load audit log: {e}")
    
    def _save(self):
        """Save audit entries."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.audit_file, 'w', encoding='utf-8') as f:
                json.dump([e.to_dict() for e in self._entries], f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save audit log: {e}")
    
    def log(
        self,
        action: str,
        resource_type: str,
        resource_id: str,
        user: str = "system",
        details: Dict[str, Any] = None,
        ip_address: str = "",
        user_agent: str = ""
    ):
        """Log an audit event."""
        import uuid
        
        entry = AuditEntry(
            id=f"audit_{uuid.uuid4().hex[:12]}",
            timestamp=datetime.utcnow().isoformat() + "Z",
            action=action,
            user=user,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent
        )
        
        with self._lock:
            self._entries.append(entry)
            
            # Keep only last 10000 entries
            if len(self._entries) > 10000:
                self._entries = self._entries[-10000:]
            
            self._save()
    
    def log_card_import(self, count: int, source: str, user: str = "system"):
        """Log card import action."""
        self.log(
            action="import_cards",
            resource_type="cards",
            resource_id="bulk",
            user=user,
            details={"count": count, "source": source}
        )
    
    def log_card_delete(self, card_id: str, user: str = "system"):
        """Log card deletion."""
        self.log(
            action="delete_card",
            resource_type="card",
            resource_id=card_id,
            user=user
        )
    
    def log_test_session(self, session_id: str, action: str, user: str = "system"):
        """Log test session action."""
        self.log(
            action=f"session_{action}",
            resource_type="session",
            resource_id=session_id,
            user=user
        )
    
    def log_export(self, export_type: str, count: int, user: str = "system"):
        """Log data export."""
        self.log(
            action="export_data",
            resource_type="export",
            resource_id=export_type,
            user=user,
            details={"type": export_type, "count": count}
        )
    
    def get_entries(self, limit: int = 100, action: str = None) -> List[Dict[str, Any]]:
        """Get recent audit entries."""
        entries = self._entries
        
        if action:
            entries = [e for e in entries if e.action == action]
        
        return [e.to_dict() for e in entries[-limit:]]


# ==================== Rate Limiting ====================

class RateLimiter:
    """
    Rate limiting with configurable delays.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self._last_request: Dict[str, float] = {}
        self._request_counts: Dict[str, List[float]] = {}
        self._lock = Lock()
    
    def get_delay(self, site: str = "default") -> float:
        """
        Get delay before next request.
        
        Returns delay in seconds.
        """
        import time
        import random
        
        min_delay = self.config.get("min_delay_ms", 1000) / 1000
        max_delay = self.config.get("max_delay_ms", 3000) / 1000
        
        # Random delay within range
        base_delay = random.uniform(min_delay, max_delay)
        
        # Check if we need extra delay based on rate limit
        with self._lock:
            now = time.time()
            
            # Clean old entries
            if site in self._request_counts:
                minute_ago = now - 60
                self._request_counts[site] = [t for t in self._request_counts[site] if t > minute_ago]
            
            # Check rate limit
            site_limit = self.config.get("rate_limit_per_minute", 10)
            if site in self._request_counts and len(self._request_counts[site]) >= site_limit:
                # Need to wait
                oldest = min(self._request_counts[site])
                wait_until = oldest + 60
                extra_delay = max(0, wait_until - now)
                base_delay += extra_delay
        
        return base_delay
    
    def record_request(self, site: str = "default"):
        """Record a request for rate limiting."""
        import time
        
        with self._lock:
            now = time.time()
            self._last_request[site] = now
            
            if site not in self._request_counts:
                self._request_counts[site] = []
            self._request_counts[site].append(now)


# ==================== Retry Logic ====================

class RetryHandler:
    """
    Smart retry logic for temporary errors.
    """
    
    # Temporary errors that should be retried
    TEMPORARY_ERRORS = [
        'TIMEOUT', 'NETWORK_ERROR', 'GATEWAY_ERROR', 'PROCESSOR_UNAVAILABLE',
        'SERVICE_UNAVAILABLE', 'RATE_LIMITED', 'TRY_AGAIN', 'TEMPORARY_FAILURE'
    ]
    
    # Permanent errors that should not be retried
    PERMANENT_ERRORS = [
        'DECLINED', 'INVALID_CARD', 'EXPIRED_CARD', 'FRAUD_SUSPECTED',
        'STOLEN_CARD', 'BLOCKED', 'CVV_INVALID', 'AVS_FAILED'
    ]
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {}
        self.max_retries = self.config.get("max_retries", 3)
        self.base_delay = self.config.get("retry_base_delay_ms", 1000) / 1000
    
    def should_retry(self, error_code: str, retry_count: int) -> Tuple[bool, float]:
        """
        Determine if we should retry and how long to wait.
        
        Returns: (should_retry, delay_seconds)
        """
        if retry_count >= self.max_retries:
            return False, 0
        
        error_upper = error_code.upper() if error_code else ""
        
        # Check if permanent error
        for permanent in self.PERMANENT_ERRORS:
            if permanent in error_upper:
                return False, 0
        
        # Check if temporary error
        is_temporary = any(temp in error_upper for temp in self.TEMPORARY_ERRORS)
        
        if is_temporary:
            # Exponential backoff
            delay = self.base_delay * (2 ** retry_count)
            return True, delay
        
        # Default: don't retry unknown errors
        return False, 0
    
    def should_skip(self, error_code: str) -> bool:
        """Check if card should be skipped entirely."""
        error_upper = error_code.upper() if error_code else ""
        
        skip_codes = ['STOLEN', 'BLOCKED', 'FRAUD', 'LOST']
        return any(skip in error_upper for skip in skip_codes)


# ==================== Error Rate Monitoring ====================

class ErrorRateMonitor:
    """
    Monitor error rates and trigger alerts.
    """
    
    def __init__(self, config: Dict[str, Any] = None, notification_callback=None):
        self.config = config or {}
        self.notification_callback = notification_callback
        self._error_counts: Dict[str, int] = {}
        self._total_counts: Dict[str, int] = {}
        self._lock = Lock()
        self._alerted: Dict[str, datetime] = {}
    
    def record_result(self, site: str, success: bool, error_code: str = None):
        """Record a test result."""
        with self._lock:
            if site not in self._total_counts:
                self._total_counts[site] = 0
                self._error_counts[site] = 0
            
            self._total_counts[site] += 1
            if not success:
                self._error_counts[site] += 1
            
            self._check_alerts(site)
    
    def _check_alerts(self, site: str):
        """Check if we should send an alert."""
        threshold = self.config.get("error_rate_threshold", 0.5)
        min_tests = self.config.get("min_tests_for_alert", 10)
        alert_cooldown = self.config.get("alert_cooldown_minutes", 60)
        
        total = self._total_counts.get(site, 0)
        errors = self._error_counts.get(site, 0)
        
        if total < min_tests:
            return
        
        error_rate = errors / total
        
        if error_rate >= threshold:
            # Check cooldown
            last_alert = self._alerted.get(site)
            if last_alert:
                since_alert = datetime.utcnow() - last_alert
                if since_alert.total_seconds() < alert_cooldown * 60:
                    return
            
            # Send alert
            self._alerted[site] = datetime.utcnow()
            
            if self.notification_callback:
                self.notification_callback(
                    title=f"High Error Rate: {site}",
                    message=f"Error rate is {error_rate*100:.1f}% ({errors}/{total} tests)",
                    severity="warning"
                )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get error rate statistics."""
        stats = {}
        for site in self._total_counts:
            total = self._total_counts[site]
            errors = self._error_counts[site]
            stats[site] = {
                "total": total,
                "errors": errors,
                "error_rate": (errors / total) * 100 if total > 0 else 0
            }
        return stats
    
    def reset(self, site: str = None):
        """Reset counters."""
        with self._lock:
            if site:
                self._total_counts.pop(site, None)
                self._error_counts.pop(site, None)
            else:
                self._total_counts.clear()
                self._error_counts.clear()


# ==================== Compliance ====================

LEGAL_DISCLAIMER = """
LEGAL DISCLAIMER

This tool is provided for authorized testing purposes only. Users must:

1. Only test payment cards they own or have explicit written permission to test
2. Comply with all applicable laws and regulations including PCI-DSS
3. Not use this tool for any illegal, fraudulent, or unauthorized purposes
4. Accept full responsibility for their use of this tool

By using this tool, you acknowledge that:
- Card testing may be subject to legal restrictions in your jurisdiction
- Unauthorized card testing is illegal and may result in criminal prosecution
- The developers assume no liability for misuse of this tool

If you do not agree to these terms, do not use this tool.
"""


class ComplianceManager:
    """
    Compliance management for card testing.
    """
    
    CONSENT_FILE = "card_checker_consent.json"
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.consent_file = self.data_dir / self.CONSENT_FILE
        self._consent: Dict[str, Any] = {}
        self._load()
    
    def _load(self):
        """Load consent data."""
        if self.consent_file.exists():
            try:
                with open(self.consent_file, 'r', encoding='utf-8') as f:
                    self._consent = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)

    def _save(self):
        """Save consent data."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.consent_file, 'w', encoding='utf-8') as f:
                json.dump(self._consent, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save consent: {e}")
    
    def has_consent(self) -> bool:
        """Check if user has given consent."""
        return self._consent.get("accepted", False)
    
    def record_consent(self, user: str = "default"):
        """Record user consent."""
        self._consent = {
            "accepted": True,
            "user": user,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "disclaimer_version": "1.0"
        }
        self._save()
    
    def get_disclaimer(self) -> str:
        """Get the legal disclaimer."""
        return LEGAL_DISCLAIMER
    
    def check_consent_or_raise(self):
        """Check consent and raise if not given."""
        if not self.has_consent():
            raise PermissionError("User consent required before using Card Checker")


# ==================== Security Manager ====================

class SecurityManager:
    """
    Central security manager combining all security features.
    """
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        
        # Initialize components
        self.encryption = CardEncryption()
        self.masking = CardMasking()
        self.storage = SecureCardStorage(data_dir, config)
        self.purge = DataPurge(data_dir, config)
        self.export = SecureExport(config)
        self.audit = AuditLogger(data_dir)
        self.rate_limiter = RateLimiter(config.get("rate_limiting", {}))
        self.retry_handler = RetryHandler(config.get("retry", {}))
        self.error_monitor = ErrorRateMonitor(config.get("monitoring", {}))
        self.compliance = ComplianceManager(data_dir)
    
    def run_scheduled_purge(self):
        """Run scheduled data purge."""
        results_age = self.config.get("purge_results_after_days", 90)
        logs_age = self.config.get("purge_logs_after_days", 30)
        screenshots_age = self.config.get("purge_screenshots_after_days", 30)
        
        self.purge.purge_old_results(results_age)
        self.purge.purge_old_logs(logs_age)
        self.purge.purge_old_screenshots(screenshots_age)
    
    def get_status(self) -> Dict[str, Any]:
        """Get security status."""
        return {
            "encryption_available": self.encryption._has_crypto,
            "consent_given": self.compliance.has_consent(),
            "error_rates": self.error_monitor.get_stats(),
            "recent_audits": len(self.audit._entries)
        }


# Export
__all__ = [
    'CardEncryption',
    'CardMasking',
    'SecureCardStorage',
    'DataPurge',
    'SecureExport',
    'AuditLogger',
    'RateLimiter',
    'RetryHandler',
    'ErrorRateMonitor',
    'ComplianceManager',
    'SecurityManager',
    'LEGAL_DISCLAIMER'
]
