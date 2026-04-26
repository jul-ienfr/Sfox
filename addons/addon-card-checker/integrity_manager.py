"""
Integrity Manager - Data integrity verification with HMAC signatures.

Provides cryptographic integrity checks for card data files to:
- Detect data corruption (disk errors, etc.)
- Detect unauthorized modifications
- Maintain audit trail with timestamps
- Compatible with encryption (Phase 8)
"""

import hashlib
import hmac
import json
import secrets
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
from dataclasses import dataclass, asdict

logger = logging.getLogger("addon-card-checker.integrity")


@dataclass
class IntegrityInfo:
    """Integrity metadata for a file."""
    signature: str
    algorithm: str = "hmac-sha256"
    timestamp: str = ""
    file_size: int = 0
    checksum: str = ""  # SHA256 of raw data

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat() + "Z"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'IntegrityInfo':
        return cls(**{k: v for k, v in data.items() if k in cls.__annotations__})


class IntegrityManager:
    """Manage data integrity with HMAC signatures."""

    # Secret key file
    SECRET_KEY_FILE = "integrity_secret.key"

    def __init__(self, data_dir: Path, secret_key: Optional[bytes] = None):
        """
        Initialize integrity manager.

        Args:
            data_dir: Directory where secret key is stored
            secret_key: Optional custom secret key (for testing)
        """
        self.data_dir = Path(data_dir)
        self.secret_key_path = self.data_dir / self.SECRET_KEY_FILE

        if secret_key:
            self.secret_key = secret_key
        else:
            self.secret_key = self._load_or_create_secret_key()

    def _load_or_create_secret_key(self) -> bytes:
        """Load existing secret key or create a new one."""
        if self.secret_key_path.exists():
            try:
                with open(self.secret_key_path, 'rb') as f:
                    key = f.read()
                if len(key) == 32:
                    logger.info("Loaded existing secret key")
                    return key
                logger.warning("Invalid secret key file, creating new one")
            except Exception as e:
                logger.error(f"Failed to load secret key: {e}")

        # Generate new 256-bit key
        key = secrets.token_bytes(32)

        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.secret_key_path, 'wb') as f:
                f.write(key)
            # Set restrictive permissions (cross-platform)
            try:
                from .security import _restrict_file_permissions
            except ImportError:
                from security import _restrict_file_permissions
            _restrict_file_permissions(self.secret_key_path)
            logger.info("Created new secret key")
        except Exception as e:
            logger.error(f"Failed to save secret key: {e}")

        return key

    def _calculate_hmac(self, data: str) -> str:
        """Calculate HMAC-SHA256 signature."""
        return hmac.new(
            self.secret_key,
            data.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    def _calculate_checksum(self, data: str) -> str:
        """Calculate SHA256 checksum."""
        return hashlib.sha256(data.encode('utf-8')).hexdigest()

    def save_with_integrity(self, path: Path, data: Dict[str, Any]) -> bool:
        """
        Save data with integrity signature.

        Args:
            path: File path to save to
            data: Data to save

        Returns:
            True if successful
        """
        try:
            # Serialize data with sorted keys for consistent hashing
            json_data = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)

            # Calculate signatures
            signature = self._calculate_hmac(json_data)
            checksum = self._calculate_checksum(json_data)

            # Build integrity info
            integrity = IntegrityInfo(
                signature=signature,
                algorithm="hmac-sha256",
                timestamp=datetime.utcnow().isoformat() + "Z",
                file_size=len(json_data.encode('utf-8')),
                checksum=checksum
            )

            # Wrap data with integrity metadata
            wrapper = {
                "data": data,
                "integrity": integrity.to_dict(),
                "version": "1.0"
            }

            # Save to file
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(wrapper, f, indent=2, ensure_ascii=False)

            logger.debug(f"Saved with integrity: {path.name}")
            return True

        except Exception as e:
            logger.error(f"Failed to save with integrity: {e}")
            return False

    def load_with_integrity(self, path: Path) -> Tuple[Optional[Dict[str, Any]], bool, Optional[str]]:
        """
        Load data with integrity verification.

        Args:
            path: File path to load from

        Returns:
            Tuple of (data, is_valid, error_message)
            - data: Loaded data (None if failed)
            - is_valid: True if integrity check passed
            - error_message: Error description if invalid
        """
        try:
            # Load file
            with open(path, 'r', encoding='utf-8') as f:
                wrapper = json.load(f)

            # Check for integrity wrapper
            if "integrity" not in wrapper:
                # Old format without integrity
                logger.warning(f"File {path.name} has no integrity data (old format)")
                return wrapper, False, "No integrity data (old format)"

            # Extract data and integrity info
            data = wrapper.get("data", {})
            integrity_dict = wrapper.get("integrity", {})
            integrity = IntegrityInfo.from_dict(integrity_dict)

            # Reconstruct JSON for verification (must match original serialization)
            json_data = json.dumps(data, sort_keys=True, ensure_ascii=False, indent=2)

            # Calculate expected signature
            computed_signature = self._calculate_hmac(json_data)
            computed_checksum = self._calculate_checksum(json_data)

            # Verify HMAC signature (constant-time comparison)
            signature_valid = hmac.compare_digest(
                integrity.signature,
                computed_signature
            )

            # Verify checksum
            checksum_valid = hmac.compare_digest(
                integrity.checksum,
                computed_checksum
            )

            if not signature_valid:
                logger.error(f"❌ INTEGRITY CHECK FAILED: {path.name} (HMAC mismatch)")
                return data, False, "HMAC signature mismatch - data may be corrupted or tampered"

            if not checksum_valid:
                logger.error(f"❌ INTEGRITY CHECK FAILED: {path.name} (checksum mismatch)")
                return data, False, "Checksum mismatch - data corruption detected"

            # Verify file size
            current_size = len(json_data.encode('utf-8'))
            if integrity.file_size != current_size:
                logger.warning(f"File size mismatch: expected {integrity.file_size}, got {current_size}")

            logger.debug(f"✅ Integrity verified: {path.name} (signed at {integrity.timestamp})")
            return data, True, None

        except FileNotFoundError:
            return None, False, "File not found"
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            return None, False, f"Invalid JSON: {e}"
        except Exception as e:
            logger.error(f"Failed to load with integrity: {e}")
            return None, False, f"Load error: {e}"

    def verify_integrity(self, path: Path) -> Tuple[bool, Optional[str]]:
        """
        Verify file integrity without loading data.

        Args:
            path: File path to verify

        Returns:
            Tuple of (is_valid, error_message)
        """
        _, is_valid, error = self.load_with_integrity(path)
        return is_valid, error

    def migrate_file(self, path: Path) -> bool:
        """
        Migrate an old file (without integrity) to new format.

        Args:
            path: File path to migrate

        Returns:
            True if successful
        """
        try:
            # Load old format
            with open(path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Check if already migrated
            if "integrity" in data:
                logger.info(f"File already has integrity: {path.name}")
                return True

            # Save with integrity
            backup_path = path.with_suffix(path.suffix + '.backup')
            path.rename(backup_path)

            result = self.save_with_integrity(path, data)

            if result:
                logger.info(f"✅ Migrated {path.name} (backup: {backup_path.name})")
                # Optionally delete backup after successful migration
                # backup_path.unlink()
            else:
                # Restore backup on failure
                path.unlink(missing_ok=True)
                backup_path.rename(path)
                logger.error(f"Failed to migrate {path.name}, restored backup")

            return result

        except Exception as e:
            logger.error(f"Migration failed: {e}")
            return False

    def get_integrity_info(self, path: Path) -> Optional[IntegrityInfo]:
        """Get integrity information without loading full data."""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                wrapper = json.load(f)

            if "integrity" not in wrapper:
                return None

            return IntegrityInfo.from_dict(wrapper["integrity"])

        except Exception as e:
            logger.error(f"Failed to get integrity info: {e}")
            return None

    def rotate_secret_key(self, new_key: Optional[bytes] = None) -> bool:
        """
        Rotate the secret key (requires re-signing all files).

        WARNING: This invalidates all existing signatures!
        Files must be re-signed with new key.

        Args:
            new_key: Optional new key (generated if not provided)

        Returns:
            True if successful
        """
        try:
            # Backup old key
            if self.secret_key_path.exists():
                backup_path = self.secret_key_path.with_suffix('.key.old')
                self.secret_key_path.rename(backup_path)
                logger.info(f"Backed up old key to {backup_path.name}")

            # Generate or use provided key
            if new_key:
                if len(new_key) != 32:
                    raise ValueError("Key must be 32 bytes (256 bits)")
                self.secret_key = new_key
            else:
                self.secret_key = secrets.token_bytes(32)

            # Save new key
            with open(self.secret_key_path, 'wb') as f:
                f.write(self.secret_key)

            try:
                from .security import _restrict_file_permissions
            except ImportError:
                from security import _restrict_file_permissions
            _restrict_file_permissions(self.secret_key_path)
            logger.info("Secret key rotated successfully")
            logger.warning("⚠️  All files must be re-signed with new key!")

            return True

        except Exception as e:
            logger.error(f"Key rotation failed: {e}")
            return False


class IntegrityError(Exception):
    """Raised when integrity check fails."""
    pass


# Convenience functions for backward compatibility
def save_json_with_integrity(
    path: Path,
    data: Dict[str, Any],
    secret_key: Optional[bytes] = None
) -> bool:
    """Convenience function to save JSON with integrity."""
    manager = IntegrityManager(path.parent, secret_key)
    return manager.save_with_integrity(path, data)


def load_json_with_integrity(
    path: Path,
    secret_key: Optional[bytes] = None,
    raise_on_error: bool = False
) -> Tuple[Optional[Dict[str, Any]], bool]:
    """
    Convenience function to load JSON with integrity check.

    Args:
        path: File path
        secret_key: Optional secret key
        raise_on_error: If True, raise IntegrityError on failure

    Returns:
        Tuple of (data, is_valid)

    Raises:
        IntegrityError: If raise_on_error=True and integrity check fails
    """
    manager = IntegrityManager(path.parent, secret_key)
    data, is_valid, error = manager.load_with_integrity(path)

    if raise_on_error and not is_valid:
        raise IntegrityError(f"Integrity check failed: {error}")

    return data, is_valid


# Export
__all__ = [
    'IntegrityManager',
    'IntegrityInfo',
    'IntegrityError',
    'save_json_with_integrity',
    'load_json_with_integrity'
]
