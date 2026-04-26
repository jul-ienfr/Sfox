"""
OTP Module - Email/SMS One-Time Password handling for Card Checker.

This module provides utilities for:
- Email OTP retrieval (IMAP, OAuth)
- SMS OTP via Twilio
- Disposable email providers
- OTP parsing and extraction
- Automated verification handling
"""

from .email_client import EmailClient
from .sms_client import SMSClient
from .otp_parser import OTPParser
from .verification_handler import VerificationHandler
from .disposable_email import DisposableEmailProvider

__all__ = [
    "EmailClient",
    "SMSClient", 
    "OTPParser",
    "VerificationHandler",
    "DisposableEmailProvider",
]

__version__ = "1.0.0"
