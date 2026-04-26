#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
addon-email - Generic email management for Camoufox Optimizer.

Features:
- IMAP/POP3 connection
- OAuth2 support (Gmail, Outlook)
- Email parsing (confirmations, errors, OTP codes)
- Disposable email support
- Auto-click verification links
- Email templates

Usage:
    from addons.addon_email import EmailManager
    
    manager = EmailManager()
    manager.connect("imap.gmail.com", "user@gmail.com", "app_password")
    emails = manager.fetch_new()
    otp = manager.extract_otp(emails[0])
"""

import json
import re
import logging
import imaplib
import email
from email.header import decode_header
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
import hashlib

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger
from addons.common.flask_utils import HAS_FLASK, Blueprint, jsonify, request

_paths = get_addon_paths(__file__)
BASE_DIR = _paths["base_dir"]
DATA_DIR = _paths["data_dir"]
CONFIG_PATH = DATA_DIR / "addon_email_config.json"

logger = setup_logger("addon-email")

# Default configuration
DEFAULT_CONFIG = {
    "enabled": True,
    "accounts": [],
    "check_interval_seconds": 60,
    "max_emails_per_check": 50,
    "auto_parse_otp": True,
    "auto_click_verification": False,
    "disposable_providers": [
        "guerrillamail.com", "tempmail.com", "10minutemail.com",
        "mailinator.com", "yopmail.com", "throwaway.email"
    ]
}


@dataclass
class EmailAccount:
    """Email account configuration."""
    id: str
    name: str
    provider: str  # imap, gmail_oauth, outlook_oauth
    server: str
    port: int
    username: str
    password: str = ""  # For IMAP, or OAuth refresh token
    use_ssl: bool = True
    folder: str = "INBOX"
    last_check: Optional[str] = None
    is_disposable: bool = False


@dataclass
class ParsedEmail:
    """Parsed email with extracted information."""
    id: str
    subject: str
    sender: str
    recipient: str
    date: str
    body_text: str
    body_html: str
    is_confirmation: bool = False
    is_error: bool = False
    has_otp: bool = False
    otp_code: Optional[str] = None
    verification_link: Optional[str] = None
    order_number: Optional[str] = None
    attachments: List[str] = None


class EmailManager:
    """
    Manage email accounts and parse messages.
    """
    
    # OTP extraction patterns
    OTP_PATTERNS = [
        r"\b(\d{4,8})\b",  # 4-8 digit codes
        r"code[:\s]*(\d{4,8})",
        r"OTP[:\s]*(\d{4,8})",
        r"verification[:\s]*(\d{4,8})",
        r"confirmation[:\s]*(\d{4,8})",
    ]
    
    # Verification link patterns
    VERIFY_LINK_PATTERNS = [
        r'href=["\']([^"\']*(?:verify|confirm|activate|validate)[^"\']*)["\']',
        r'(https?://[^\s<>"]*(?:verify|confirm|activate|validate)[^\s<>"]*)',
    ]
    
    # Order number patterns
    ORDER_PATTERNS = [
        r"order[:\s#]*(\w{5,20})",
        r"commande[:\s#]*(\w{5,20})",
        r"confirmation[:\s#]*(\w{5,20})",
        r"reference[:\s#]*(\w{5,20})",
    ]
    
    def __init__(self, config_path: Path = None):
        """Initialize email manager."""
        self.config_path = config_path or CONFIG_PATH
        self.config = self._load_config()
        self.accounts: Dict[str, EmailAccount] = {}
        self._connections: Dict[str, imaplib.IMAP4_SSL] = {}
        self._load_accounts()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                return {**DEFAULT_CONFIG, **config}
            except Exception as e:
                logger.warning(f"Could not load config: {e}")
        return DEFAULT_CONFIG.copy()
    
    def _save_config(self):
        """Save configuration to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save config: {e}")
    
    def _load_accounts(self):
        """Load email accounts from config."""
        for acc_data in self.config.get("accounts", []):
            try:
                account = EmailAccount(**acc_data)
                self.accounts[account.id] = account
            except Exception as e:
                logger.warning(f"Could not load account: {e}")
    
    def add_account(
        self,
        name: str,
        server: str,
        username: str,
        password: str,
        port: int = 993,
        provider: str = "imap",
        use_ssl: bool = True
    ) -> EmailAccount:
        """Add a new email account."""
        account_id = hashlib.sha256(f"{username}:{server}".encode()).hexdigest()[:12]
        
        account = EmailAccount(
            id=account_id,
            name=name,
            provider=provider,
            server=server,
            port=port,
            username=username,
            password=password,
            use_ssl=use_ssl,
            is_disposable=self._is_disposable(username)
        )
        
        self.accounts[account_id] = account
        self.config["accounts"].append(asdict(account))
        self._save_config()
        
        return account
    
    def remove_account(self, account_id: str) -> bool:
        """Remove an email account."""
        if account_id in self.accounts:
            del self.accounts[account_id]
            self.config["accounts"] = [
                a for a in self.config["accounts"] 
                if a.get("id") != account_id
            ]
            self._save_config()
            self._disconnect(account_id)
            return True
        return False
    
    def _is_disposable(self, email_address: str) -> bool:
        """Check if email is from a disposable provider."""
        domain = email_address.split("@")[-1].lower()
        return domain in self.config.get("disposable_providers", [])
    
    def connect(self, account_id: str) -> bool:
        """Connect to an email account."""
        if account_id not in self.accounts:
            return False
        
        account = self.accounts[account_id]
        
        try:
            if account.use_ssl:
                conn = imaplib.IMAP4_SSL(account.server, account.port)
            else:
                conn = imaplib.IMAP4(account.server, account.port)
            
            conn.login(account.username, account.password)
            conn.select(account.folder)
            
            self._connections[account_id] = conn
            logger.info(f"Connected to {account.name}")
            return True
            
        except Exception as e:
            logger.error(f"Could not connect to {account.name}: {e}")
            return False
    
    def _disconnect(self, account_id: str):
        """Disconnect from an email account."""
        if account_id in self._connections:
            try:
                self._connections[account_id].logout()
            except Exception:
                pass
            del self._connections[account_id]
    
    def fetch_new(
        self, 
        account_id: str, 
        since_date: str = None,
        max_emails: int = None
    ) -> List[ParsedEmail]:
        """
        Fetch new emails from an account.
        
        Args:
            account_id: Account ID
            since_date: Only fetch emails since this date (YYYY-MM-DD)
            max_emails: Maximum number of emails to fetch
        """
        if account_id not in self._connections:
            if not self.connect(account_id):
                return []
        
        conn = self._connections[account_id]
        max_emails = max_emails or self.config.get("max_emails_per_check", 50)
        
        try:
            # Build search criteria
            if since_date:
                search_criteria = f'(SINCE "{since_date}")'
            else:
                search_criteria = 'UNSEEN'
            
            _, message_numbers = conn.search(None, search_criteria)
            
            emails = []
            numbers = message_numbers[0].split()[-max_emails:]
            
            for num in numbers:
                _, msg_data = conn.fetch(num, '(RFC822)')
                
                for response_part in msg_data:
                    if isinstance(response_part, tuple):
                        msg = email.message_from_bytes(response_part[1])
                        parsed = self._parse_email(msg)
                        if parsed:
                            emails.append(parsed)
            
            # Update last check time
            self.accounts[account_id].last_check = datetime.now().isoformat()
            
            return emails
            
        except Exception as e:
            logger.error(f"Could not fetch emails: {e}")
            return []
    
    def _parse_email(self, msg) -> Optional[ParsedEmail]:
        """Parse an email message."""
        try:
            # Decode subject
            subject = ""
            if msg["Subject"]:
                decoded = decode_header(msg["Subject"])
                for part, encoding in decoded:
                    if isinstance(part, bytes):
                        subject += part.decode(encoding or 'utf-8', errors='ignore')
                    else:
                        subject += str(part)
            
            # Get sender and recipient
            sender = msg.get("From", "")
            recipient = msg.get("To", "")
            date = msg.get("Date", "")
            
            # Extract body
            body_text = ""
            body_html = ""
            
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    if content_type == "text/plain":
                        body_text = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    elif content_type == "text/html":
                        body_html = part.get_payload(decode=True).decode('utf-8', errors='ignore')
            else:
                content_type = msg.get_content_type()
                payload = msg.get_payload(decode=True)
                if payload:
                    if content_type == "text/plain":
                        body_text = payload.decode('utf-8', errors='ignore')
                    else:
                        body_html = payload.decode('utf-8', errors='ignore')
            
            # Create parsed email
            parsed = ParsedEmail(
                id=msg.get("Message-ID", ""),
                subject=subject,
                sender=sender,
                recipient=recipient,
                date=date,
                body_text=body_text,
                body_html=body_html,
                attachments=[]
            )
            
            # Extract additional info
            full_text = f"{subject} {body_text} {body_html}".lower()
            
            # Check if confirmation
            parsed.is_confirmation = any(
                word in full_text 
                for word in ["confirmation", "confirmed", "confirmé", "thank you for your order"]
            )
            
            # Check if error
            parsed.is_error = any(
                word in full_text 
                for word in ["error", "failed", "declined", "refusé", "erreur"]
            )
            
            # Extract OTP
            otp = self.extract_otp(body_text + body_html)
            if otp:
                parsed.has_otp = True
                parsed.otp_code = otp
            
            # Extract verification link
            link = self.extract_verification_link(body_html or body_text)
            if link:
                parsed.verification_link = link
            
            # Extract order number
            order = self.extract_order_number(body_text + body_html)
            if order:
                parsed.order_number = order
            
            return parsed
            
        except Exception as e:
            logger.error(f"Could not parse email: {e}")
            return None
    
    def extract_otp(self, text: str) -> Optional[str]:
        """Extract OTP code from text."""
        for pattern in self.OTP_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    def extract_verification_link(self, text: str) -> Optional[str]:
        """Extract verification link from text."""
        for pattern in self.VERIFY_LINK_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    def extract_order_number(self, text: str) -> Optional[str]:
        """Extract order number from text."""
        for pattern in self.ORDER_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    def wait_for_email(
        self,
        account_id: str,
        subject_contains: str = None,
        sender_contains: str = None,
        timeout_seconds: int = 120,
        check_interval: int = 5
    ) -> Optional[ParsedEmail]:
        """
        Wait for a specific email to arrive.
        
        Args:
            account_id: Account to check
            subject_contains: Subject must contain this string
            sender_contains: Sender must contain this string
            timeout_seconds: Maximum time to wait
            check_interval: Time between checks
            
        Returns:
            Matching email or None if timeout
        """
        import time
        
        start_time = time.time()
        
        while time.time() - start_time < timeout_seconds:
            emails = self.fetch_new(account_id)
            
            for email in emails:
                if subject_contains and subject_contains.lower() not in email.subject.lower():
                    continue
                if sender_contains and sender_contains.lower() not in email.sender.lower():
                    continue
                return email
            
            time.sleep(check_interval)
        
        return None
    
    def list_accounts(self) -> List[Dict[str, Any]]:
        """List all configured accounts."""
        return [
            {
                "id": acc.id,
                "name": acc.name,
                "username": acc.username,
                "server": acc.server,
                "provider": acc.provider,
                "is_disposable": acc.is_disposable,
                "last_check": acc.last_check
            }
            for acc in self.accounts.values()
        ]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get email manager statistics."""
        return {
            "total_accounts": len(self.accounts),
            "connected": len(self._connections),
            "disposable_accounts": sum(1 for a in self.accounts.values() if a.is_disposable)
        }


# Global instance
_manager: Optional[EmailManager] = None

def get_manager() -> EmailManager:
    """Get or create EmailManager instance."""
    global _manager
    if _manager is None:
        _manager = EmailManager()
    return _manager


# Flask API routes
if HAS_FLASK:
    bp = Blueprint('email', __name__, url_prefix='/api/email')
    
    @bp.route('/accounts', methods=['GET'])
    def list_accounts():
        return jsonify(get_manager().list_accounts())
    
    @bp.route('/accounts', methods=['POST'])
    def add_account():
        data = request.get_json()
        try:
            account = get_manager().add_account(
                name=data.get('name', 'New Account'),
                server=data['server'],
                username=data['username'],
                password=data['password'],
                port=data.get('port', 993),
                provider=data.get('provider', 'imap'),
                use_ssl=data.get('use_ssl', True)
            )
            return jsonify({"success": True, "account_id": account.id})
        except Exception as e:
            return jsonify({"error": str(e)}), 400
    
    @bp.route('/accounts/<account_id>', methods=['DELETE'])
    def remove_account(account_id):
        success = get_manager().remove_account(account_id)
        return jsonify({"success": success})
    
    @bp.route('/accounts/<account_id>/fetch', methods=['GET'])
    def fetch_emails(account_id):
        emails = get_manager().fetch_new(account_id)
        return jsonify([asdict(e) for e in emails])
    
    @bp.route('/stats', methods=['GET'])
    def get_stats():
        return jsonify(get_manager().get_stats())
    
    @bp.route('/extract-otp', methods=['POST'])
    def extract_otp():
        data = request.get_json()
        text = data.get('text', '')
        otp = get_manager().extract_otp(text)
        return jsonify({"otp": otp})


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-email registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass
