"""
SMS Client - Twilio integration for receiving SMS OTP codes.
"""

import asyncio
from typing import Optional, List, Dict, Any, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
import time

try:
    from twilio.rest import Client as TwilioClient
    from twilio.base.exceptions import TwilioRestException
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    TwilioClient = None
    TwilioRestException = Exception

try:
    import aiohttp
except ImportError:
    aiohttp = None

from .otp_parser import OTPParser, OTPResult

logger = logging.getLogger(__name__)


@dataclass
class SMSMessage:
    """Represents an SMS message."""
    id: str
    from_number: str
    to_number: str
    body: str
    date_sent: datetime
    status: str


class SMSClientError(Exception):
    """Base exception for SMS client errors."""
    pass


class ConnectionError(SMSClientError):
    """Connection-related errors."""
    pass


class AuthenticationError(SMSClientError):
    """Authentication-related errors."""
    pass


class SMSClient:
    """
    SMS client for receiving OTP codes via Twilio.
    
    Supports:
    - Twilio API integration
    - Virtual phone number management
    - SMS polling and waiting
    - OTP extraction from messages
    """
    
    def __init__(self):
        """Initialize the SMS client."""
        self._twilio: Optional[TwilioClient] = None
        self._connected = False
        self._account_sid: Optional[str] = None
        self._auth_token: Optional[str] = None
        self._virtual_numbers: List[str] = []
        self._parser = OTPParser()
    
    def connect_twilio(self, account_sid: str, auth_token: str) -> bool:
        """
        Connect to Twilio API.
        
        Args:
            account_sid: Twilio account SID
            auth_token: Twilio auth token
            
        Returns:
            True if connection successful.
            
        Raises:
            ImportError: If twilio library not installed.
            AuthenticationError: If credentials are invalid.
        """
        if not TWILIO_AVAILABLE:
            raise ImportError(
                "Twilio library not installed. Install with: pip install twilio"
            )
        
        try:
            self._twilio = TwilioClient(account_sid, auth_token)
            
            # Verify credentials by fetching account info
            account = self._twilio.api.accounts(account_sid).fetch()
            
            if account.status != 'active':
                raise AuthenticationError(f"Twilio account is not active: {account.status}")
            
            self._account_sid = account_sid
            self._auth_token = auth_token
            self._connected = True
            
            # Cache available phone numbers
            self._refresh_virtual_numbers()
            
            logger.info(f"Connected to Twilio account: {account.friendly_name}")
            return True
            
        except TwilioRestException as e:
            raise AuthenticationError(f"Twilio authentication failed: {e}")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Twilio: {e}")
    
    def _ensure_connected(self) -> None:
        """Ensure we're connected to Twilio."""
        if not self._connected or not self._twilio:
            raise ConnectionError("Not connected to Twilio. Call connect_twilio() first.")
    
    def _refresh_virtual_numbers(self) -> None:
        """Refresh the list of available virtual numbers."""
        self._ensure_connected()
        
        try:
            incoming_numbers = self._twilio.incoming_phone_numbers.list(limit=50)
            self._virtual_numbers = [num.phone_number for num in incoming_numbers]
            logger.info(f"Found {len(self._virtual_numbers)} virtual numbers")
        except TwilioRestException as e:
            logger.error(f"Failed to fetch virtual numbers: {e}")
            self._virtual_numbers = []
    
    def get_virtual_number(self, index: int = 0) -> Optional[str]:
        """
        Get an available virtual phone number.
        
        Args:
            index: Index of the number to return (default: first)
            
        Returns:
            Phone number string (e.g., +1234567890) or None if not available.
        """
        self._ensure_connected()
        
        if not self._virtual_numbers:
            self._refresh_virtual_numbers()
        
        if 0 <= index < len(self._virtual_numbers):
            return self._virtual_numbers[index]
        
        return None
    
    def get_all_virtual_numbers(self) -> List[str]:
        """
        Get all available virtual phone numbers.
        
        Returns:
            List of phone number strings.
        """
        self._ensure_connected()
        
        if not self._virtual_numbers:
            self._refresh_virtual_numbers()
        
        return self._virtual_numbers.copy()
    
    def purchase_number(
        self,
        area_code: Optional[str] = None,
        country: str = "US",
        sms_enabled: bool = True
    ) -> Optional[str]:
        """
        Purchase a new virtual phone number.
        
        Args:
            area_code: Preferred area code
            country: Country code (default: US)
            sms_enabled: Must support SMS
            
        Returns:
            The purchased phone number, or None if failed.
        """
        self._ensure_connected()
        
        try:
            # Search for available numbers
            search_params = {
                'country': country,
                'sms_enabled': sms_enabled,
            }
            
            if area_code:
                search_params['area_code'] = area_code
            
            available = self._twilio.available_phone_numbers(country) \
                .local.list(**search_params, limit=1)
            
            if not available:
                logger.warning(f"No available numbers found for criteria")
                return None
            
            # Purchase the first available number
            number = available[0]
            purchased = self._twilio.incoming_phone_numbers.create(
                phone_number=number.phone_number
            )
            
            # Update cache
            self._virtual_numbers.append(purchased.phone_number)
            
            logger.info(f"Purchased phone number: {purchased.phone_number}")
            return purchased.phone_number
            
        except TwilioRestException as e:
            logger.error(f"Failed to purchase number: {e}")
            return None
    
    def receive_sms(
        self,
        number: str,
        limit: int = 10,
        since: Optional[datetime] = None
    ) -> List[SMSMessage]:
        """
        Receive SMS messages sent to a number.
        
        Args:
            number: The virtual number to check
            limit: Maximum messages to return
            since: Only messages after this time
            
        Returns:
            List of SMSMessage objects, newest first.
        """
        self._ensure_connected()
        
        try:
            params = {
                'to': number,
                'limit': limit,
            }
            
            if since:
                params['date_sent_after'] = since
            
            messages = self._twilio.messages.list(**params)
            
            result = []
            for msg in messages:
                result.append(SMSMessage(
                    id=msg.sid,
                    from_number=msg.from_,
                    to_number=msg.to,
                    body=msg.body,
                    date_sent=msg.date_sent or datetime.now(),
                    status=msg.status
                ))
            
            return result
            
        except TwilioRestException as e:
            raise SMSClientError(f"Failed to receive SMS: {e}")
    
    def get_otp_from_sms(self, message: SMSMessage) -> Optional[OTPResult]:
        """
        Extract OTP code from an SMS message.
        
        Args:
            message: The SMS message to parse.
            
        Returns:
            OTPResult if found, None otherwise.
        """
        return self._parser.extract_code(message.body)
    
    def wait_for_otp(
        self,
        number: str,
        sender: Optional[str] = None,
        timeout: int = 120,
        poll_interval: int = 3
    ) -> Optional[OTPResult]:
        """
        Wait for an OTP SMS to arrive.
        
        Args:
            number: Virtual number to monitor
            sender: Expected sender number (optional)
            timeout: Maximum wait time in seconds
            poll_interval: How often to check for new messages
            
        Returns:
            OTPResult if found within timeout, None otherwise.
        """
        self._ensure_connected()
        
        start_time = datetime.now()
        checked_ids: set = set()
        
        # Get existing messages to skip
        existing = self.receive_sms(number, limit=50, since=start_time - timedelta(hours=1))
        for msg in existing:
            checked_ids.add(msg.id)
        
        while (datetime.now() - start_time).total_seconds() < timeout:
            # Poll for new messages
            messages = self.receive_sms(
                number,
                limit=10,
                since=start_time - timedelta(seconds=30)
            )
            
            for msg in messages:
                if msg.id in checked_ids:
                    continue
                checked_ids.add(msg.id)
                
                # Filter by sender if specified
                if sender and msg.from_number != sender:
                    continue
                
                # Try to extract OTP
                result = self._parser.extract_code(msg.body)
                
                if result and result.confidence > 0.5:
                    logger.info(f"Found OTP in SMS from {msg.from_number}: {result.code}")
                    return result
            
            # Wait before next poll
            time.sleep(poll_interval)
        
        logger.warning(f"No OTP found within {timeout} seconds")
        return None
    
    async def wait_for_otp_async(
        self,
        number: str,
        sender: Optional[str] = None,
        timeout: int = 120,
        poll_interval: int = 3,
        callback: Optional[Callable[[SMSMessage], None]] = None
    ) -> Optional[OTPResult]:
        """
        Async version of wait_for_otp.
        
        Args:
            number: Virtual number to monitor
            sender: Expected sender number (optional)
            timeout: Maximum wait time in seconds
            poll_interval: How often to check for new messages
            callback: Optional callback for each new message
            
        Returns:
            OTPResult if found within timeout, None otherwise.
        """
        self._ensure_connected()
        
        start_time = datetime.now()
        checked_ids: set = set()
        
        # Get existing messages to skip
        existing = self.receive_sms(number, limit=50, since=start_time - timedelta(hours=1))
        for msg in existing:
            checked_ids.add(msg.id)
        
        while (datetime.now() - start_time).total_seconds() < timeout:
            # Poll for new messages
            messages = self.receive_sms(
                number,
                limit=10,
                since=start_time - timedelta(seconds=30)
            )
            
            for msg in messages:
                if msg.id in checked_ids:
                    continue
                checked_ids.add(msg.id)
                
                # Call callback if provided
                if callback:
                    callback(msg)
                
                # Filter by sender if specified
                if sender and msg.from_number != sender:
                    continue
                
                # Try to extract OTP
                result = self._parser.extract_code(msg.body)
                
                if result and result.confidence > 0.5:
                    logger.info(f"Found OTP in SMS from {msg.from_number}: {result.code}")
                    return result
            
            # Wait before next poll
            await asyncio.sleep(poll_interval)
        
        logger.warning(f"No OTP found within {timeout} seconds")
        return None
    
    def send_sms(
        self,
        from_number: str,
        to_number: str,
        body: str
    ) -> Optional[str]:
        """
        Send an SMS message (useful for testing).
        
        Args:
            from_number: Your Twilio number
            to_number: Recipient number
            body: Message content
            
        Returns:
            Message SID if sent, None on failure.
        """
        self._ensure_connected()
        
        try:
            message = self._twilio.messages.create(
                body=body,
                from_=from_number,
                to=to_number
            )
            
            logger.info(f"Sent SMS to {to_number}: {message.sid}")
            return message.sid
            
        except TwilioRestException as e:
            logger.error(f"Failed to send SMS: {e}")
            return None
    
    def disconnect(self) -> None:
        """Disconnect from Twilio (cleanup)."""
        self._twilio = None
        self._connected = False
        self._virtual_numbers = []
        logger.info("Disconnected from Twilio")
    
    def __enter__(self):
        """Context manager entry."""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
        return False


# Alternative SMS providers (stubs for future implementation)
class SMSProvider:
    """Base class for SMS providers."""
    
    def connect(self, **credentials) -> bool:
        raise NotImplementedError
    
    def get_number(self) -> Optional[str]:
        raise NotImplementedError
    
    def receive(self, number: str) -> List[SMSMessage]:
        raise NotImplementedError


class TextNowProvider(SMSProvider):
    """TextNow SMS provider.

    Not implemented: TextNow does not provide a public API.
    Use SMSActivate or a supported provider instead.
    """

    def connect(self, email: str, password: str) -> bool:
        raise NotImplementedError("TextNow provider is not supported - use SMSActivate instead")

    def get_number(self) -> Optional[str]:
        raise NotImplementedError("TextNow provider is not supported")

    def receive(self, number: str) -> List[SMSMessage]:
        raise NotImplementedError("TextNow provider is not supported")


class VonageProvider(SMSProvider):
    """Vonage (Nexmo) SMS provider.

    Not implemented: requires a Vonage business account.
    Use SMSActivate or a supported provider instead.
    """

    def connect(self, api_key: str, api_secret: str) -> bool:
        raise NotImplementedError("Vonage provider is not supported - use SMSActivate instead")

    def get_number(self) -> Optional[str]:
        raise NotImplementedError("Vonage provider is not supported")

    def receive(self, number: str) -> List[SMSMessage]:
        raise NotImplementedError("Vonage provider is not supported")
