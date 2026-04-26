"""
Verification Handler - Automated OTP filling and verification link handling.
"""

import asyncio
import re
from typing import Optional, List, Dict, Any, Union, Callable, Awaitable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import logging

try:
    from playwright.async_api import Page as AsyncPage, Locator as AsyncLocator
    from playwright.sync_api import Page as SyncPage, Locator as SyncLocator
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    AsyncPage = Any
    SyncPage = Any
    AsyncLocator = Any
    SyncLocator = Any

from .otp_parser import OTPParser, OTPResult, OTPType
from .email_client import EmailClient
from .sms_client import SMSClient

logger = logging.getLogger(__name__)


class VerificationType(Enum):
    """Types of verification methods."""
    EMAIL_CODE = "email_code"
    SMS_CODE = "sms_code"
    EMAIL_LINK = "email_link"
    AUTHENTICATOR = "authenticator"
    UNKNOWN = "unknown"


@dataclass
class VerificationResult:
    """Result of a verification attempt."""
    success: bool
    verification_type: VerificationType
    code_used: Optional[str]
    link_clicked: Optional[str]
    error: Optional[str]
    duration_seconds: float


class VerificationHandlerError(Exception):
    """Base exception for verification handler errors."""
    pass


class VerificationHandler:
    """
    Handler for automated OTP verification on web pages.
    
    Supports:
    - Waiting for OTP via email or SMS
    - Auto-filling OTP codes in input fields
    - Clicking verification links
    - Multiple verification flows
    """
    
    # Common OTP input field selectors
    OTP_INPUT_SELECTORS = [
        'input[name*="otp"]',
        'input[name*="code"]',
        'input[name*="pin"]',
        'input[name*="verification"]',
        'input[name*="token"]',
        'input[autocomplete="one-time-code"]',
        'input[inputmode="numeric"][maxlength="6"]',
        'input[inputmode="numeric"][maxlength="4"]',
        'input.otp-input',
        'input.verification-code',
        'input#otp',
        'input#code',
        'input#verification-code',
        '[data-testid*="otp"]',
        '[data-testid*="code"]',
    ]
    
    # Common submit button selectors
    SUBMIT_SELECTORS = [
        'button[type="submit"]',
        'input[type="submit"]',
        'button:has-text("Verify")',
        'button:has-text("Confirm")',
        'button:has-text("Submit")',
        'button:has-text("Continue")',
        'button:has-text("Vérifier")',
        'button:has-text("Confirmer")',
    ]
    
    def __init__(
        self,
        email_client: Optional[EmailClient] = None,
        sms_client: Optional[SMSClient] = None
    ):
        """
        Initialize the verification handler.
        
        Args:
            email_client: EmailClient instance for email OTPs
            sms_client: SMSClient instance for SMS OTPs
        """
        self._email_client = email_client
        self._sms_client = sms_client
        self._parser = OTPParser()
    
    def set_email_client(self, client: EmailClient) -> None:
        """Set the email client."""
        self._email_client = client
    
    def set_sms_client(self, client: SMSClient) -> None:
        """Set the SMS client."""
        self._sms_client = client
    
    async def wait_for_otp(
        self,
        otp_type: Union[VerificationType, str],
        timeout: int = 120,
        **kwargs
    ) -> Optional[OTPResult]:
        """
        Wait for an OTP to arrive via email or SMS.
        
        Args:
            otp_type: Type of OTP ('email_code', 'sms_code', or VerificationType)
            timeout: Maximum wait time in seconds
            **kwargs: Additional arguments for the specific client
                - For email: sender, subject_contains
                - For SMS: number, sender
                
        Returns:
            OTPResult if found, None otherwise.
        """
        if isinstance(otp_type, str):
            otp_type = VerificationType(otp_type)
        
        if otp_type == VerificationType.EMAIL_CODE:
            if not self._email_client:
                raise VerificationHandlerError("Email client not configured")
            
            return self._email_client.wait_for_otp(
                sender=kwargs.get('sender'),
                subject_contains=kwargs.get('subject_contains'),
                timeout=timeout
            )
        
        elif otp_type == VerificationType.SMS_CODE:
            if not self._sms_client:
                raise VerificationHandlerError("SMS client not configured")
            
            number = kwargs.get('number')
            if not number:
                number = self._sms_client.get_virtual_number()
            
            if not number:
                raise VerificationHandlerError("No virtual number available")
            
            return await self._sms_client.wait_for_otp_async(
                number=number,
                sender=kwargs.get('sender'),
                timeout=timeout
            )
        
        else:
            raise VerificationHandlerError(f"Unsupported OTP type: {otp_type}")
    
    async def auto_fill_otp(
        self,
        page: Union[AsyncPage, SyncPage],
        code: str,
        submit: bool = True,
        selectors: Optional[List[str]] = None
    ) -> bool:
        """
        Automatically fill OTP code into the page.
        
        Args:
            page: Playwright page object
            code: OTP code to fill
            submit: Whether to submit the form after filling
            selectors: Custom selectors to try (uses defaults if not provided)
            
        Returns:
            True if OTP was filled successfully.
        """
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError("Playwright not installed. Install with: pip install playwright")
        
        selectors = selectors or self.OTP_INPUT_SELECTORS
        
        # Try to find OTP input fields
        for selector in selectors:
            try:
                # Check if it's a split input (one box per digit)
                elements = await page.query_selector_all(f'{selector}:visible')
                
                if len(elements) == len(code):
                    # Split input - one character per field
                    for i, element in enumerate(elements):
                        await element.fill(code[i])
                    logger.info(f"Filled OTP in split inputs: {selector}")
                    
                    if submit:
                        await self._submit_form(page)
                    return True
                
                elif len(elements) == 1:
                    # Single input field
                    await elements[0].fill(code)
                    logger.info(f"Filled OTP in single input: {selector}")
                    
                    if submit:
                        await self._submit_form(page)
                    return True
                    
            except Exception as e:
                logger.debug(f"Selector {selector} failed: {e}")
                continue
        
        # Fallback: try to find any visible numeric input
        try:
            all_inputs = await page.query_selector_all('input:visible')
            for input_elem in all_inputs:
                input_type = await input_elem.get_attribute('type')
                maxlength = await input_elem.get_attribute('maxlength')
                
                if input_type in ('text', 'tel', 'number', None):
                    if maxlength and int(maxlength) == len(code):
                        await input_elem.fill(code)
                        logger.info("Filled OTP in fallback input")
                        
                        if submit:
                            await self._submit_form(page)
                        return True
        except Exception as e:
            logger.debug(f"Fallback input search failed: {e}")
        
        logger.warning("Could not find OTP input field")
        return False
    
    async def _submit_form(self, page: Union[AsyncPage, SyncPage]) -> bool:
        """Submit the OTP form."""
        for selector in self.SUBMIT_SELECTORS:
            try:
                button = await page.query_selector(f'{selector}:visible')
                if button:
                    await button.click()
                    logger.info(f"Clicked submit button: {selector}")
                    return True
            except Exception:
                continue
        
        # Try pressing Enter as fallback
        try:
            await page.keyboard.press('Enter')
            logger.info("Submitted form via Enter key")
            return True
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        return False
    
    async def click_verification_link(
        self,
        page: Union[AsyncPage, SyncPage],
        link: str,
        wait_for_navigation: bool = True,
        timeout: int = 30000
    ) -> bool:
        """
        Click a verification link on the page or navigate to it.
        
        Args:
            page: Playwright page object
            link: Verification URL
            wait_for_navigation: Wait for page load after clicking
            timeout: Navigation timeout in ms
            
        Returns:
            True if link was clicked/navigated successfully.
        """
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError("Playwright not installed")
        
        try:
            # Option 1: Find and click the link on the page
            link_element = await page.query_selector(f'a[href="{link}"]')
            
            if link_element:
                if wait_for_navigation:
                    await asyncio.gather(
                        page.wait_for_load_state('networkidle', timeout=timeout),
                        link_element.click()
                    )
                else:
                    await link_element.click()
                
                logger.info(f"Clicked verification link on page")
                return True
            
            # Option 2: Navigate directly to the link
            if wait_for_navigation:
                await page.goto(link, wait_until='networkidle', timeout=timeout)
            else:
                await page.goto(link, timeout=timeout)
            
            logger.info(f"Navigated to verification link")
            return True
            
        except Exception as e:
            logger.error(f"Failed to click/navigate verification link: {e}")
            return False
    
    async def handle_verification(
        self,
        page: Union[AsyncPage, SyncPage],
        verification_type: Union[VerificationType, str],
        timeout: int = 120,
        **kwargs
    ) -> VerificationResult:
        """
        Handle complete verification flow.
        
        Args:
            page: Playwright page object
            verification_type: Type of verification
            timeout: Maximum wait time for OTP
            **kwargs: Additional arguments for OTP waiting
            
        Returns:
            VerificationResult with outcome details.
        """
        start_time = datetime.now()
        
        if isinstance(verification_type, str):
            verification_type = VerificationType(verification_type)
        
        try:
            if verification_type in (VerificationType.EMAIL_CODE, VerificationType.SMS_CODE):
                # Wait for OTP
                otp_result = await self.wait_for_otp(
                    verification_type,
                    timeout=timeout,
                    **kwargs
                )
                
                if not otp_result:
                    return VerificationResult(
                        success=False,
                        verification_type=verification_type,
                        code_used=None,
                        link_clicked=None,
                        error="OTP not received within timeout",
                        duration_seconds=(datetime.now() - start_time).total_seconds()
                    )
                
                # Fill OTP
                filled = await self.auto_fill_otp(page, otp_result.code)
                
                if not filled:
                    return VerificationResult(
                        success=False,
                        verification_type=verification_type,
                        code_used=otp_result.code,
                        link_clicked=None,
                        error="Could not fill OTP in page",
                        duration_seconds=(datetime.now() - start_time).total_seconds()
                    )
                
                return VerificationResult(
                    success=True,
                    verification_type=verification_type,
                    code_used=otp_result.code,
                    link_clicked=None,
                    error=None,
                    duration_seconds=(datetime.now() - start_time).total_seconds()
                )
            
            elif verification_type == VerificationType.EMAIL_LINK:
                # Wait for email with link
                if not self._email_client:
                    raise VerificationHandlerError("Email client not configured")
                
                emails = self._email_client.search(
                    sender=kwargs.get('sender'),
                    subject=kwargs.get('subject_contains'),
                    unseen_only=True
                )
                
                link = None
                for email_msg in emails:
                    text = f"{email_msg.body_text}\n{email_msg.body_html}"
                    link = self._parser.extract_link(text)
                    if link:
                        break
                
                if not link:
                    # Poll for new email
                    start = datetime.now()
                    while (datetime.now() - start).total_seconds() < timeout:
                        emails = self._email_client.search(
                            sender=kwargs.get('sender'),
                            subject=kwargs.get('subject_contains'),
                            unseen_only=True
                        )
                        
                        for email_msg in emails:
                            text = f"{email_msg.body_text}\n{email_msg.body_html}"
                            link = self._parser.extract_link(text)
                            if link:
                                break
                        
                        if link:
                            break
                        
                        await asyncio.sleep(5)
                
                if not link:
                    return VerificationResult(
                        success=False,
                        verification_type=verification_type,
                        code_used=None,
                        link_clicked=None,
                        error="Verification link not received",
                        duration_seconds=(datetime.now() - start_time).total_seconds()
                    )
                
                # Click the link
                clicked = await self.click_verification_link(page, link)
                
                return VerificationResult(
                    success=clicked,
                    verification_type=verification_type,
                    code_used=None,
                    link_clicked=link if clicked else None,
                    error=None if clicked else "Failed to click verification link",
                    duration_seconds=(datetime.now() - start_time).total_seconds()
                )
            
            else:
                return VerificationResult(
                    success=False,
                    verification_type=verification_type,
                    code_used=None,
                    link_clicked=None,
                    error=f"Unsupported verification type: {verification_type}",
                    duration_seconds=(datetime.now() - start_time).total_seconds()
                )
                
        except Exception as e:
            logger.error(f"Verification failed: {e}")
            return VerificationResult(
                success=False,
                verification_type=verification_type,
                code_used=None,
                link_clicked=None,
                error=str(e),
                duration_seconds=(datetime.now() - start_time).total_seconds()
            )
    
    def detect_verification_type(
        self,
        page_content: str,
        page_url: str
    ) -> VerificationType:
        """
        Detect what type of verification the page is asking for.
        
        Args:
            page_content: Page HTML content
            page_url: Current page URL
            
        Returns:
            Detected VerificationType.
        """
        content_lower = page_content.lower()
        
        # Check for SMS indicators
        sms_patterns = [
            r'sms',
            r'text message',
            r'phone.*code',
            r'mobile.*verification',
            r'sent.*phone',
        ]
        
        for pattern in sms_patterns:
            if re.search(pattern, content_lower):
                return VerificationType.SMS_CODE
        
        # Check for email code indicators
        email_code_patterns = [
            r'email.*code',
            r'sent.*email.*code',
            r'check.*email',
            r'verification.*code.*email',
        ]
        
        for pattern in email_code_patterns:
            if re.search(pattern, content_lower):
                return VerificationType.EMAIL_CODE
        
        # Check for email link indicators
        email_link_patterns = [
            r'click.*link.*email',
            r'verification.*link',
            r'confirm.*email.*link',
            r'activate.*account.*email',
        ]
        
        for pattern in email_link_patterns:
            if re.search(pattern, content_lower):
                return VerificationType.EMAIL_LINK
        
        # Check for authenticator app
        auth_patterns = [
            r'authenticator',
            r'google.*auth',
            r'microsoft.*auth',
            r'authy',
            r'2fa.*app',
        ]
        
        for pattern in auth_patterns:
            if re.search(pattern, content_lower):
                return VerificationType.AUTHENTICATOR
        
        return VerificationType.UNKNOWN


# Sync wrapper for non-async contexts
class SyncVerificationHandler:
    """Synchronous wrapper for VerificationHandler."""
    
    def __init__(self, handler: VerificationHandler):
        self._handler = handler
        self._loop = None
    
    def _get_loop(self):
        if self._loop is None or self._loop.is_closed():
            self._loop = asyncio.new_event_loop()
        return self._loop
    
    def auto_fill_otp(self, page: SyncPage, code: str, submit: bool = True) -> bool:
        """Sync version of auto_fill_otp."""
        loop = self._get_loop()
        return loop.run_until_complete(
            self._handler.auto_fill_otp(page, code, submit)
        )
    
    def click_verification_link(self, page: SyncPage, link: str) -> bool:
        """Sync version of click_verification_link."""
        loop = self._get_loop()
        return loop.run_until_complete(
            self._handler.click_verification_link(page, link)
        )
