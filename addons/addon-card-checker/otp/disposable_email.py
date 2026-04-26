"""
Disposable Email Provider - Temporary email addresses for verification.
"""

import asyncio
import hashlib
import random
import string
import time
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
from abc import ABC, abstractmethod
from enum import Enum
import logging

try:
    import aiohttp
except ImportError:
    aiohttp = None

try:
    import requests
except ImportError:
    requests = None

from .otp_parser import OTPParser, OTPResult

logger = logging.getLogger(__name__)


class Provider(Enum):
    """Available disposable email providers."""
    GUERRILLA = "guerrilla"
    TEMP_MAIL = "temp_mail"
    TEN_MINUTE_MAIL = "10minutemail"
    MAIL_TM = "mail_tm"
    FAKE_MAIL = "fake_mail"


@dataclass
class DisposableEmail:
    """Represents a disposable email address."""
    address: str
    provider: Provider
    created_at: datetime
    expires_at: Optional[datetime]
    session_data: Dict[str, Any]


@dataclass
class EmailMessage:
    """Represents an email in a disposable inbox."""
    id: str
    sender: str
    subject: str
    body_text: str
    body_html: str
    received_at: datetime


class DisposableEmailError(Exception):
    """Base exception for disposable email errors."""
    pass


class ProviderError(DisposableEmailError):
    """Provider-specific errors."""
    pass


class BaseProvider(ABC):
    """Base class for disposable email providers."""
    
    @abstractmethod
    def get_new_email(self) -> DisposableEmail:
        """Generate a new disposable email address."""
        pass
    
    @abstractmethod
    def check_inbox(self, email: DisposableEmail) -> List[EmailMessage]:
        """Check inbox for new messages."""
        pass
    
    @abstractmethod
    def get_message(self, email: DisposableEmail, message_id: str) -> Optional[EmailMessage]:
        """Get a specific message by ID."""
        pass


class GuerrillaMailProvider(BaseProvider):
    """
    Guerrilla Mail provider.
    https://www.guerrillamail.com/
    
    Free, no registration, 60-minute retention.
    """
    
    BASE_URL = "https://api.guerrillamail.com/ajax.php"
    
    DOMAINS = [
        "guerrillamail.com",
        "guerrillamail.info",
        "guerrillamail.net",
        "guerrillamail.org",
        "guerrillamailblock.com",
        "sharklasers.com",
        "grr.la",
        "spam4.me",
    ]
    
    def __init__(self):
        self._session_id: Optional[str] = None
        self._parser = OTPParser()
    
    def _make_request(self, function: str, **params) -> Dict[str, Any]:
        """Make API request to Guerrilla Mail."""
        if requests is None:
            raise ImportError("requests library required. Install with: pip install requests")
        
        params['f'] = function
        if self._session_id:
            params['sid_token'] = self._session_id
        
        try:
            response = requests.get(self.BASE_URL, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Update session ID
            if 'sid_token' in data:
                self._session_id = data['sid_token']
            
            return data
        except requests.RequestException as e:
            raise ProviderError(f"Guerrilla Mail request failed: {e}")
    
    def get_new_email(self) -> DisposableEmail:
        """Generate a new Guerrilla Mail address."""
        data = self._make_request('get_email_address')
        
        return DisposableEmail(
            address=data['email_addr'],
            provider=Provider.GUERRILLA,
            created_at=datetime.now(),
            expires_at=None,  # Guerrilla doesn't expire immediately
            session_data={
                'sid_token': data['sid_token'],
                'email_timestamp': data.get('email_timestamp', 0),
            }
        )
    
    def set_email_user(self, email: DisposableEmail, username: str) -> DisposableEmail:
        """Set a custom username for the email."""
        self._session_id = email.session_data.get('sid_token')
        
        data = self._make_request('set_email_user', email_user=username)
        
        email.address = data['email_addr']
        email.session_data['sid_token'] = data['sid_token']
        
        return email
    
    def check_inbox(self, email: DisposableEmail) -> List[EmailMessage]:
        """Check for new messages."""
        self._session_id = email.session_data.get('sid_token')
        
        data = self._make_request('get_email_list', offset=0)
        
        messages = []
        for msg in data.get('list', []):
            messages.append(EmailMessage(
                id=str(msg['mail_id']),
                sender=msg.get('mail_from', ''),
                subject=msg.get('mail_subject', ''),
                body_text=msg.get('mail_excerpt', ''),
                body_html='',
                received_at=datetime.fromtimestamp(int(msg.get('mail_timestamp', 0)))
            ))
        
        return messages
    
    def get_message(self, email: DisposableEmail, message_id: str) -> Optional[EmailMessage]:
        """Get full message content."""
        self._session_id = email.session_data.get('sid_token')
        
        data = self._make_request('fetch_email', email_id=message_id)
        
        if not data:
            return None
        
        return EmailMessage(
            id=str(data.get('mail_id', message_id)),
            sender=data.get('mail_from', ''),
            subject=data.get('mail_subject', ''),
            body_text=data.get('mail_body', ''),
            body_html=data.get('mail_body', ''),
            received_at=datetime.fromtimestamp(int(data.get('mail_timestamp', 0)))
        )


class MailTmProvider(BaseProvider):
    """
    Mail.tm provider.
    https://mail.tm/
    
    Free, API-based, longer retention.
    """
    
    BASE_URL = "https://api.mail.tm"
    
    def __init__(self):
        self._token: Optional[str] = None
        self._account_id: Optional[str] = None
        self._parser = OTPParser()
    
    def _get_headers(self) -> Dict[str, str]:
        """Get request headers."""
        headers = {'Content-Type': 'application/json'}
        if self._token:
            headers['Authorization'] = f'Bearer {self._token}'
        return headers
    
    def _get_domains(self) -> List[str]:
        """Get available domains."""
        if requests is None:
            raise ImportError("requests library required")
        
        try:
            response = requests.get(f"{self.BASE_URL}/domains", timeout=30)
            response.raise_for_status()
            data = response.json()
            return [d['domain'] for d in data.get('hydra:member', [])]
        except Exception as e:
            raise ProviderError(f"Failed to get domains: {e}")
    
    def get_new_email(self) -> DisposableEmail:
        """Generate a new Mail.tm address."""
        if requests is None:
            raise ImportError("requests library required")
        
        # Get available domains
        domains = self._get_domains()
        if not domains:
            raise ProviderError("No domains available")
        
        # Generate random address
        username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        domain = random.choice(domains)
        address = f"{username}@{domain}"
        password = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
        
        # Create account
        try:
            response = requests.post(
                f"{self.BASE_URL}/accounts",
                json={'address': address, 'password': password},
                headers=self._get_headers(),
                timeout=30
            )
            response.raise_for_status()
            account_data = response.json()
            self._account_id = account_data['id']
        except requests.RequestException as e:
            raise ProviderError(f"Failed to create account: {e}")
        
        # Login to get token
        try:
            response = requests.post(
                f"{self.BASE_URL}/token",
                json={'address': address, 'password': password},
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            response.raise_for_status()
            token_data = response.json()
            self._token = token_data['token']
        except requests.RequestException as e:
            raise ProviderError(f"Failed to authenticate: {e}")
        
        return DisposableEmail(
            address=address,
            provider=Provider.MAIL_TM,
            created_at=datetime.now(),
            expires_at=None,
            session_data={
                'token': self._token,
                'account_id': self._account_id,
                'password': password,
            }
        )
    
    def check_inbox(self, email: DisposableEmail) -> List[EmailMessage]:
        """Check for new messages."""
        if requests is None:
            raise ImportError("requests library required")
        
        self._token = email.session_data.get('token')
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/messages",
                headers=self._get_headers(),
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as e:
            raise ProviderError(f"Failed to check inbox: {e}")
        
        messages = []
        for msg in data.get('hydra:member', []):
            messages.append(EmailMessage(
                id=msg['id'],
                sender=msg.get('from', {}).get('address', ''),
                subject=msg.get('subject', ''),
                body_text=msg.get('intro', ''),
                body_html='',
                received_at=datetime.fromisoformat(msg['createdAt'].replace('Z', '+00:00'))
            ))
        
        return messages
    
    def get_message(self, email: DisposableEmail, message_id: str) -> Optional[EmailMessage]:
        """Get full message content."""
        if requests is None:
            raise ImportError("requests library required")
        
        self._token = email.session_data.get('token')
        
        try:
            response = requests.get(
                f"{self.BASE_URL}/messages/{message_id}",
                headers=self._get_headers(),
                timeout=30
            )
            response.raise_for_status()
            msg = response.json()
        except requests.RequestException as e:
            raise ProviderError(f"Failed to get message: {e}")
        
        return EmailMessage(
            id=msg['id'],
            sender=msg.get('from', {}).get('address', ''),
            subject=msg.get('subject', ''),
            body_text=msg.get('text', ''),
            body_html=msg.get('html', [''])[0] if msg.get('html') else '',
            received_at=datetime.fromisoformat(msg['createdAt'].replace('Z', '+00:00'))
        )


class TenMinuteMailProvider(BaseProvider):
    """
    10 Minute Mail provider (simulation).
    
    Note: 10minutemail.com doesn't have a public API.
    This uses a similar service or simulates the behavior.
    """
    
    def __init__(self):
        self._parser = OTPParser()
        # Use Mail.tm as backend (it's similar and has API)
        self._backend = MailTmProvider()
    
    def get_new_email(self) -> DisposableEmail:
        """Generate a new temporary email."""
        email = self._backend.get_new_email()
        email.provider = Provider.TEN_MINUTE_MAIL
        email.expires_at = datetime.fromtimestamp(
            email.created_at.timestamp() + 600  # 10 minutes
        )
        return email
    
    def check_inbox(self, email: DisposableEmail) -> List[EmailMessage]:
        """Check for new messages."""
        return self._backend.check_inbox(email)
    
    def get_message(self, email: DisposableEmail, message_id: str) -> Optional[EmailMessage]:
        """Get full message content."""
        return self._backend.get_message(email, message_id)


class DisposableEmailProvider:
    """
    Main interface for disposable email services.
    
    Supports multiple providers with automatic fallback.
    """
    
    PROVIDERS = {
        Provider.GUERRILLA: GuerrillaMailProvider,
        Provider.MAIL_TM: MailTmProvider,
        Provider.TEN_MINUTE_MAIL: TenMinuteMailProvider,
    }
    
    def __init__(self, preferred_provider: Provider = Provider.GUERRILLA):
        """
        Initialize the disposable email provider.
        
        Args:
            preferred_provider: Preferred provider to use.
        """
        self._preferred_provider = preferred_provider
        self._providers: Dict[Provider, BaseProvider] = {}
        self._parser = OTPParser()
        self._current_email: Optional[DisposableEmail] = None
    
    def _get_provider(self, provider: Provider) -> BaseProvider:
        """Get or create a provider instance."""
        if provider not in self._providers:
            if provider not in self.PROVIDERS:
                raise DisposableEmailError(f"Unsupported provider: {provider}")
            self._providers[provider] = self.PROVIDERS[provider]()
        return self._providers[provider]
    
    def get_new_email(self, provider: Optional[Provider] = None) -> DisposableEmail:
        """
        Generate a new disposable email address.
        
        Args:
            provider: Specific provider to use (uses preferred if not specified)
            
        Returns:
            DisposableEmail with the new address.
        """
        provider = provider or self._preferred_provider
        
        # Try preferred provider first
        providers_to_try = [provider]
        
        # Add fallbacks
        for p in self.PROVIDERS.keys():
            if p not in providers_to_try:
                providers_to_try.append(p)
        
        last_error = None
        for p in providers_to_try:
            try:
                provider_instance = self._get_provider(p)
                email = provider_instance.get_new_email()
                self._current_email = email
                logger.info(f"Created disposable email: {email.address} via {p.value}")
                return email
            except Exception as e:
                logger.warning(f"Provider {p.value} failed: {e}")
                last_error = e
                continue
        
        raise DisposableEmailError(f"All providers failed. Last error: {last_error}")
    
    def check_inbox(self, email: Optional[DisposableEmail] = None) -> List[EmailMessage]:
        """
        Check inbox for new messages.
        
        Args:
            email: Email to check (uses current if not specified)
            
        Returns:
            List of EmailMessage objects.
        """
        email = email or self._current_email
        if not email:
            raise DisposableEmailError("No email address set. Call get_new_email() first.")
        
        provider = self._get_provider(email.provider)
        return provider.check_inbox(email)
    
    def get_message(
        self,
        message_id: str,
        email: Optional[DisposableEmail] = None
    ) -> Optional[EmailMessage]:
        """
        Get full message content.
        
        Args:
            message_id: ID of the message to retrieve
            email: Email to check (uses current if not specified)
            
        Returns:
            EmailMessage or None if not found.
        """
        email = email or self._current_email
        if not email:
            raise DisposableEmailError("No email address set.")
        
        provider = self._get_provider(email.provider)
        return provider.get_message(email, message_id)
    
    def wait_for_email(
        self,
        email: Optional[DisposableEmail] = None,
        sender: Optional[str] = None,
        subject_contains: Optional[str] = None,
        timeout: int = 120,
        poll_interval: int = 5
    ) -> Optional[EmailMessage]:
        """
        Wait for an email to arrive.
        
        Args:
            email: Email to monitor (uses current if not specified)
            sender: Expected sender address
            subject_contains: Expected text in subject
            timeout: Maximum wait time in seconds
            poll_interval: How often to check
            
        Returns:
            EmailMessage if found, None otherwise.
        """
        email = email or self._current_email
        if not email:
            raise DisposableEmailError("No email address set.")
        
        start_time = time.time()
        seen_ids: set = set()
        
        # Get existing messages
        existing = self.check_inbox(email)
        for msg in existing:
            seen_ids.add(msg.id)
        
        while time.time() - start_time < timeout:
            messages = self.check_inbox(email)
            
            for msg in messages:
                if msg.id in seen_ids:
                    continue
                seen_ids.add(msg.id)
                
                # Filter by sender
                if sender and sender.lower() not in msg.sender.lower():
                    continue
                
                # Filter by subject
                if subject_contains and subject_contains.lower() not in msg.subject.lower():
                    continue
                
                # Get full message
                full_msg = self.get_message(msg.id, email)
                if full_msg:
                    logger.info(f"Received email from {full_msg.sender}: {full_msg.subject}")
                    return full_msg
            
            time.sleep(poll_interval)
        
        logger.warning(f"No matching email received within {timeout} seconds")
        return None
    
    def get_otp(
        self,
        email: Optional[DisposableEmail] = None,
        sender: Optional[str] = None,
        timeout: int = 120
    ) -> Optional[OTPResult]:
        """
        Wait for and extract OTP from an email.
        
        Args:
            email: Email to monitor
            sender: Expected sender
            timeout: Maximum wait time
            
        Returns:
            OTPResult if found, None otherwise.
        """
        message = self.wait_for_email(email, sender=sender, timeout=timeout)
        
        if not message:
            return None
        
        # Try to extract OTP from body
        text = f"{message.subject}\n{message.body_text}\n{message.body_html}"
        return self._parser.extract_code(text)
    
    @property
    def current_email(self) -> Optional[DisposableEmail]:
        """Get the current email address."""
        return self._current_email
    
    @property
    def current_address(self) -> Optional[str]:
        """Get the current email address string."""
        return self._current_email.address if self._current_email else None


# Convenience function
def get_temp_email(provider: str = "guerrilla") -> DisposableEmail:
    """
    Quick helper to get a temporary email address.
    
    Args:
        provider: Provider name ('guerrilla', 'mail_tm', '10minutemail')
        
    Returns:
        DisposableEmail with new address.
    """
    provider_map = {
        'guerrilla': Provider.GUERRILLA,
        'guerrillamail': Provider.GUERRILLA,
        'mail_tm': Provider.MAIL_TM,
        'mailtm': Provider.MAIL_TM,
        '10minutemail': Provider.TEN_MINUTE_MAIL,
        'tenminutemail': Provider.TEN_MINUTE_MAIL,
    }
    
    p = provider_map.get(provider.lower(), Provider.GUERRILLA)
    client = DisposableEmailProvider(p)
    return client.get_new_email()
