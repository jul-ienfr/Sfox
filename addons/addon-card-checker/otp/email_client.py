"""
Email Client - IMAP and OAuth email retrieval for OTP extraction.
"""

import imaplib
import email
from email.header import decode_header
from email.message import Message
import ssl
import base64
import json
import asyncio
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging

try:
    import aiohttp
except ImportError:
    aiohttp = None

from .otp_parser import OTPParser, OTPResult

logger = logging.getLogger(__name__)


@dataclass
class EmailMessage:
    """Represents an email message."""
    id: str
    subject: str
    sender: str
    recipient: str
    date: datetime
    body_text: str
    body_html: str
    raw_message: Message


class EmailClientError(Exception):
    """Base exception for email client errors."""
    pass


class ConnectionError(EmailClientError):
    """Connection-related errors."""
    pass


class AuthenticationError(EmailClientError):
    """Authentication-related errors."""
    pass


class EmailClient:
    """
    Email client for retrieving OTP codes via IMAP or OAuth.
    
    Supports:
    - Standard IMAP with username/password
    - OAuth2 for Gmail and Outlook
    - Email searching and filtering
    - OTP extraction from emails
    """
    
    # OAuth endpoints
    OAUTH_ENDPOINTS = {
        'gmail': {
            'auth_url': 'https://accounts.google.com/o/oauth2/v2/auth',
            'token_url': 'https://oauth2.googleapis.com/token',
            'imap_host': 'imap.gmail.com',
            'scope': 'https://mail.google.com/',
        },
        'outlook': {
            'auth_url': 'https://login.microsoftonline.com/common/oauth2/v2.0/authorize',
            'token_url': 'https://login.microsoftonline.com/common/oauth2/v2.0/token',
            'imap_host': 'outlook.office365.com',
            'scope': 'https://outlook.office.com/IMAP.AccessAsUser.All',
        },
    }
    
    def __init__(self):
        """Initialize the email client."""
        self._imap: Optional[imaplib.IMAP4_SSL] = None
        self._connected = False
        self._oauth_token: Optional[str] = None
        self._oauth_provider: Optional[str] = None
        self._parser = OTPParser()
        self._user: Optional[str] = None
    
    def connect_imap(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        ssl_context: Optional[ssl.SSLContext] = None
    ) -> bool:
        """
        Connect to an IMAP server with username/password.
        
        Args:
            host: IMAP server hostname
            port: IMAP server port (usually 993 for SSL)
            user: Email username
            password: Email password or app-specific password
            ssl_context: Optional SSL context for custom verification
            
        Returns:
            True if connection successful.
            
        Raises:
            ConnectionError: If connection fails.
            AuthenticationError: If authentication fails.
        """
        try:
            if ssl_context is None:
                ssl_context = ssl.create_default_context()
            
            self._imap = imaplib.IMAP4_SSL(host, port, ssl_context=ssl_context)
            
            try:
                self._imap.login(user, password)
            except imaplib.IMAP4.error as e:
                raise AuthenticationError(f"IMAP authentication failed: {e}")
            
            self._connected = True
            self._user = user
            logger.info(f"Connected to IMAP server {host} as {user}")
            return True
            
        except imaplib.IMAP4.error as e:
            raise ConnectionError(f"Failed to connect to IMAP server: {e}")
        except Exception as e:
            raise ConnectionError(f"Connection error: {e}")
    
    def connect_oauth(
        self,
        provider: str,
        access_token: str,
        user_email: Optional[str] = None
    ) -> bool:
        """
        Connect using OAuth2 token.
        
        Args:
            provider: OAuth provider ('gmail' or 'outlook')
            access_token: OAuth2 access token
            user_email: Email address (required for OAuth IMAP)
            
        Returns:
            True if connection successful.
            
        Raises:
            ValueError: If provider is not supported.
            ConnectionError: If connection fails.
            AuthenticationError: If authentication fails.
        """
        provider = provider.lower()
        if provider not in self.OAUTH_ENDPOINTS:
            raise ValueError(f"Unsupported OAuth provider: {provider}. Use 'gmail' or 'outlook'")
        
        if not user_email:
            raise ValueError("user_email is required for OAuth authentication")
        
        config = self.OAUTH_ENDPOINTS[provider]
        host = config['imap_host']
        
        try:
            self._imap = imaplib.IMAP4_SSL(host, 993)
            
            # Build OAuth2 authentication string
            auth_string = self._build_oauth2_string(user_email, access_token)
            
            try:
                self._imap.authenticate('XOAUTH2', lambda x: auth_string)
            except imaplib.IMAP4.error as e:
                raise AuthenticationError(f"OAuth authentication failed: {e}")
            
            self._connected = True
            self._oauth_token = access_token
            self._oauth_provider = provider
            self._user = user_email
            logger.info(f"Connected to {provider} via OAuth as {user_email}")
            return True
            
        except imaplib.IMAP4.error as e:
            raise ConnectionError(f"Failed to connect to {provider}: {e}")
        except Exception as e:
            raise ConnectionError(f"Connection error: {e}")
    
    def _build_oauth2_string(self, user: str, token: str) -> bytes:
        """Build OAuth2 authentication string for IMAP."""
        auth_string = f"user={user}\x01auth=Bearer {token}\x01\x01"
        return auth_string.encode('utf-8')
    
    def disconnect(self) -> None:
        """Disconnect from the IMAP server."""
        if self._imap and self._connected:
            try:
                self._imap.logout()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
            self._imap = None
            self._connected = False
            logger.info("Disconnected from IMAP server")
    
    def _ensure_connected(self) -> None:
        """Ensure we're connected to the server."""
        if not self._connected or not self._imap:
            raise ConnectionError("Not connected to IMAP server")
    
    def select_folder(self, folder: str = "INBOX") -> int:
        """
        Select a mailbox folder.
        
        Args:
            folder: Folder name (default: INBOX)
            
        Returns:
            Number of messages in the folder.
        """
        self._ensure_connected()
        
        try:
            status, data = self._imap.select(folder)
            if status != 'OK':
                raise EmailClientError(f"Failed to select folder {folder}")
            return int(data[0])
        except imaplib.IMAP4.error as e:
            raise EmailClientError(f"Error selecting folder: {e}")
    
    def fetch_recent(self, count: int = 10, folder: str = "INBOX") -> List[EmailMessage]:
        """
        Fetch recent emails.
        
        Args:
            count: Maximum number of emails to fetch
            folder: Folder to fetch from
            
        Returns:
            List of EmailMessage objects, newest first.
        """
        self._ensure_connected()
        self.select_folder(folder)
        
        try:
            # Search for all emails
            status, data = self._imap.search(None, 'ALL')
            if status != 'OK':
                return []
            
            email_ids = data[0].split()
            if not email_ids:
                return []
            
            # Get the most recent ones
            recent_ids = email_ids[-count:]
            recent_ids.reverse()  # Newest first
            
            messages = []
            for email_id in recent_ids:
                msg = self._fetch_email(email_id)
                if msg:
                    messages.append(msg)
            
            return messages
            
        except imaplib.IMAP4.error as e:
            raise EmailClientError(f"Error fetching emails: {e}")
    
    def search(
        self,
        query: Optional[str] = None,
        sender: Optional[str] = None,
        subject: Optional[str] = None,
        since: Optional[datetime] = None,
        unseen_only: bool = False,
        folder: str = "INBOX"
    ) -> List[EmailMessage]:
        """
        Search for emails matching criteria.
        
        Args:
            query: Text to search in body/subject
            sender: Filter by sender email
            subject: Filter by subject text
            since: Only emails after this date
            unseen_only: Only unread emails
            folder: Folder to search
            
        Returns:
            List of matching EmailMessage objects.
        """
        self._ensure_connected()
        self.select_folder(folder)
        
        # Build IMAP search criteria
        criteria = []
        
        if unseen_only:
            criteria.append('UNSEEN')
        
        if sender:
            criteria.append(f'FROM "{sender}"')
        
        if subject:
            criteria.append(f'SUBJECT "{subject}"')
        
        if since:
            date_str = since.strftime('%d-%b-%Y')
            criteria.append(f'SINCE {date_str}')
        
        if query:
            criteria.append(f'BODY "{query}"')
        
        if not criteria:
            criteria.append('ALL')
        
        search_criteria = ' '.join(criteria)
        
        try:
            status, data = self._imap.search(None, search_criteria)
            if status != 'OK':
                return []
            
            email_ids = data[0].split()
            messages = []
            
            for email_id in reversed(email_ids):  # Newest first
                msg = self._fetch_email(email_id)
                if msg:
                    messages.append(msg)
            
            return messages
            
        except imaplib.IMAP4.error as e:
            raise EmailClientError(f"Error searching emails: {e}")
    
    def _fetch_email(self, email_id: bytes) -> Optional[EmailMessage]:
        """Fetch a single email by ID."""
        try:
            status, data = self._imap.fetch(email_id, '(RFC822)')
            if status != 'OK' or not data or not data[0]:
                return None
            
            raw_email = data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            # Parse headers
            subject = self._decode_header(msg.get('Subject', ''))
            sender = self._decode_header(msg.get('From', ''))
            recipient = self._decode_header(msg.get('To', ''))
            date_str = msg.get('Date', '')
            
            # Parse date
            try:
                date = email.utils.parsedate_to_datetime(date_str)
            except Exception:
                date = datetime.now()
            
            # Extract body
            body_text, body_html = self._extract_body(msg)
            
            return EmailMessage(
                id=email_id.decode() if isinstance(email_id, bytes) else str(email_id),
                subject=subject,
                sender=sender,
                recipient=recipient,
                date=date,
                body_text=body_text,
                body_html=body_html,
                raw_message=msg
            )
            
        except Exception as e:
            logger.error(f"Error fetching email {email_id}: {e}")
            return None
    
    def _decode_header(self, header: str) -> str:
        """Decode an email header."""
        if not header:
            return ''
        
        try:
            decoded_parts = decode_header(header)
            result = []
            for part, charset in decoded_parts:
                if isinstance(part, bytes):
                    charset = charset or 'utf-8'
                    try:
                        result.append(part.decode(charset))
                    except Exception:
                        result.append(part.decode('utf-8', errors='replace'))
                else:
                    result.append(part)
            return ''.join(result)
        except Exception:
            return str(header)
    
    def _extract_body(self, msg: Message) -> Tuple[str, str]:
        """Extract text and HTML body from an email."""
        body_text = ''
        body_html = ''
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get('Content-Disposition', ''))
                
                # Skip attachments
                if 'attachment' in content_disposition:
                    continue
                
                try:
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or 'utf-8'
                        text = payload.decode(charset, errors='replace')
                        
                        if content_type == 'text/plain':
                            body_text = text
                        elif content_type == 'text/html':
                            body_html = text
                except Exception:
                    continue
        else:
            try:
                payload = msg.get_payload(decode=True)
                if payload:
                    charset = msg.get_content_charset() or 'utf-8'
                    text = payload.decode(charset, errors='replace')
                    
                    if msg.get_content_type() == 'text/html':
                        body_html = text
                    else:
                        body_text = text
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return body_text, body_html
    
    def get_otp_from_email(self, email_id: str) -> Optional[OTPResult]:
        """
        Extract OTP from a specific email.
        
        Args:
            email_id: The email ID to extract OTP from.
            
        Returns:
            OTPResult if found, None otherwise.
        """
        self._ensure_connected()
        
        msg = self._fetch_email(email_id.encode() if isinstance(email_id, str) else email_id)
        if not msg:
            return None
        
        # Try text body first, then HTML
        text_to_parse = msg.body_text or msg.body_html
        
        # Also include subject as it sometimes contains OTP
        full_text = f"{msg.subject}\n{text_to_parse}"
        
        return self._parser.extract_code(full_text)
    
    def wait_for_otp(
        self,
        sender: Optional[str] = None,
        subject_contains: Optional[str] = None,
        timeout: int = 120,
        poll_interval: int = 5
    ) -> Optional[OTPResult]:
        """
        Wait for an OTP email to arrive.
        
        Args:
            sender: Expected sender email
            subject_contains: Expected text in subject
            timeout: Maximum wait time in seconds
            poll_interval: How often to check for new emails
            
        Returns:
            OTPResult if found within timeout, None otherwise.
        """
        self._ensure_connected()
        
        start_time = datetime.now()
        checked_ids: set = set()
        
        while (datetime.now() - start_time).total_seconds() < timeout:
            # Get recent unseen emails
            emails = self.search(
                sender=sender,
                subject=subject_contains,
                unseen_only=True,
                since=start_time - timedelta(minutes=5)
            )
            
            for msg in emails:
                if msg.id in checked_ids:
                    continue
                checked_ids.add(msg.id)
                
                # Try to extract OTP
                text = f"{msg.subject}\n{msg.body_text or msg.body_html}"
                result = self._parser.extract_code(text)
                
                if result and result.confidence > 0.5:
                    logger.info(f"Found OTP in email from {msg.sender}: {result.code}")
                    return result
            
            # Wait before next poll
            import time
            time.sleep(poll_interval)
        
        logger.warning(f"No OTP found within {timeout} seconds")
        return None
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
        return False
