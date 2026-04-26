"""
Real Test Executor - Execute real card tests with Playwright/Camoufox.

Replaces the simulation in test_runner.py with actual browser automation.

Features:
- Real browser automation with Camoufox (anti-detection)
- Site config-driven test execution
- 3D Secure detection and handling
- CAPTCHA detection
- Error extraction from page content
- Screenshot capture on error/success
- Detailed logging
"""

import asyncio
import copy
import sys
import logging
import json
import re
import time
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger("addon-card-checker.real_test_executor")


def _enum_val(v):
    """Safely get .value from an enum or return the string as-is."""
    return v.value if hasattr(v, 'value') else v


@dataclass
class TestExecutionResult:
    """Result of a real test execution."""
    status: str  # success, failed, error, blocked, timeout
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    error_category: Optional[str] = None
    response_code: Optional[str] = None
    duration_ms: int = 0
    screenshot_path: Optional[str] = None
    page_url: Optional[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class _ProfileManagerAdapter:
    """Adapts card checker card data to the ProfileManager interface
    expected by injection_engine.run_injection().

    run_injection reads: pm.data["identity"], pm.data["payment"],
    pm.data["fingerprint"], pm.name
    """

    def __init__(self, card: Dict[str, Any]):
        cardholder = card.get('cardholder_name', '')
        parts = cardholder.split() if cardholder else ['Card', 'Holder']
        first = parts[0] if parts else 'Card'
        last = parts[-1] if len(parts) > 1 else 'Holder'

        self.name = "card_checker"
        self.path = Path("data/card_checker_logs")
        self.data = {
            "identity": {
                "first_name": first,
                "last_name": last,
                "email": card.get('email', ''),
                "phone": card.get('phone', ''),
                "address": card.get('billing_address', card.get('address', '')),
                "zip_code": card.get('zip', card.get('postal_code', '')),
                "city": card.get('city', ''),
                "country": card.get('country', 'FR'),
            },
            "payment": {
                "card_number": card.get('number', ''),
                "expiry": f"{card.get('expiry_month', '').zfill(2)}/{card.get('expiry_year', '')[-2:]}",
                "cvv": card.get('cvv', ''),
            },
            "fingerprint": {},
        }

    def add_order_to_history(self, *args, **kwargs):
        """No-op for card checker context."""
        pass

    def save(self):
        """No-op — card checker profiles are managed separately."""
        pass


class _LoggerAdapter:
    """Adapts card checker test_log to the Logger interface
    expected by injection_engine.run_injection().

    run_injection calls: logger.write(tag, msg, color)
    """

    def __init__(self, test_log):
        self._log = test_log
        # Logger also needs a log_dir attribute for screenshot paths
        self.log_dir = Path(".")

    def write(self, tag: str, msg: str, color: str = ""):
        """Forward to test_log as info-level engine messages."""
        self._log.info("engine", f"[{tag}] {msg}")


class RealTestExecutor:
    """Execute real card tests with browser automation."""

    def __init__(self, config: Dict[str, Any], error_detector, screenshot_manager):
        """
        Initialize real test executor.

        Args:
            config: Card checker configuration
            error_detector: Error detector instance
            screenshot_manager: Screenshot manager instance
        """
        self.config = config
        self.error_detector = error_detector
        self.screenshot_manager = screenshot_manager

        # Check browser availability
        self.camoufox_available = False
        self.playwright_available = False
        self._injection_engine_available = False

        try:
            from camoufox.sync_api import Camoufox
            self.camoufox_available = True
        except ImportError:
            logger.warning("Camoufox not installed")

        # Check if injection engine is available (main checkout engine)
        try:
            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
            from injection_engine import run_injection
            from checkout_runner import AppConfig, load_country_codes
            self._injection_engine_available = True
        except ImportError as e:
            logger.warning(f"Injection engine not available, using simple form filler: {e}")

        try:
            from playwright.async_api import async_playwright
            self.playwright_available = True
        except ImportError:
            logger.warning("Playwright not installed")

        if not self.camoufox_available and not self.playwright_available:
            logger.warning("No browser engine available (Camoufox/Playwright) - real tests will fail")

    async def execute_test(
        self,
        card: Dict[str, Any],
        site_config: str,
        test_log,
        skip_submit: bool = False
    ) -> TestExecutionResult:
        """
        Execute a real test with browser automation.

        Args:
            card: Card data
            site_config: Path to site configuration file
            test_log: Test logger instance
            skip_submit: If True, fill form but don't click submit (preflight mode)

        Returns:
            TestExecutionResult with test outcome
        """
        start_time = time.time()
        # Preflight needs less time (no submit/response wait), default 60s vs 120s
        if skip_submit:
            global_timeout = self.config.get('preflight_timeout_ms', 60000) / 1000
        else:
            global_timeout = self.config.get('global_timeout_ms', 120000) / 1000

        # Load site configuration
        try:
            with open(site_config, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception as e:
            logger.error(f"Failed to load site config: {e}")
            return TestExecutionResult(
                status="error",
                error_code="CONFIG_ERROR",
                error_message=f"Failed to load site config: {e}",
                duration_ms=int((time.time() - start_time) * 1000)
            )

        # Determine which browser to use
        browser_type = self.config.get("browser_type", "camoufox")

        if browser_type == "chrome" and not self.playwright_available:
            return TestExecutionResult(
                status="error",
                error_code="BROWSER_UNAVAILABLE",
                error_message="Chrome (Playwright) n'est pas installé. Installez-le avec: pip install playwright && playwright install chromium",
                duration_ms=int((time.time() - start_time) * 1000)
            )

        if browser_type == "camoufox" and not self.camoufox_available:
            return TestExecutionResult(
                status="error",
                error_code="BROWSER_UNAVAILABLE",
                error_message="Camoufox n'est pas installé. Installez-le avec: pip install camoufox && python -m camoufox fetch",
                duration_ms=int((time.time() - start_time) * 1000)
            )

        # Execute real test
        try:
            if browser_type == "camoufox" and self._injection_engine_available:
                # Injection engine is sync — run in executor to keep async interface
                loop = asyncio.get_event_loop()
                result = await loop.run_in_executor(
                    None,
                    self._execute_with_injection_engine,
                    card, config, test_log, skip_submit
                )
            elif browser_type == "chrome":
                coro = self._execute_with_chrome(card, config, test_log, skip_submit=skip_submit)
                result = await asyncio.wait_for(coro, timeout=global_timeout)
            else:
                # Camoufox without injection engine — error
                return TestExecutionResult(
                    status="error",
                    error_code="ENGINE_UNAVAILABLE",
                    error_message="Injection engine not available. Check src/ imports.",
                    duration_ms=int((time.time() - start_time) * 1000)
                )

            result.duration_ms = int((time.time() - start_time) * 1000)
            return result
        except asyncio.TimeoutError:
            logger.error(f"Global timeout ({global_timeout}s) exceeded")
            return TestExecutionResult(
                status="timeout",
                error_code="GLOBAL_TIMEOUT",
                error_message=f"Test exceeded global timeout of {global_timeout}s",
                duration_ms=int((time.time() - start_time) * 1000)
            )
        except Exception as e:
            logger.error(f"Test execution error: {e}")
            return TestExecutionResult(
                status="error",
                error_code="EXECUTION_ERROR",
                error_message=str(e),
                duration_ms=int((time.time() - start_time) * 1000)
            )

    def _get_headless_value(self, config: Dict[str, Any]):
        """Get headless value from config center or browser config.

        Returns False (visible), True (headless), or 'virtual' (Xvfb on Linux).
        Priority: card checker config center > site config > default True.
        """
        # Check card checker config center setting first (self.config)
        raw = self.config.get('headless_mode')
        if raw is None:
            # Then site config
            raw = config.get('headless_mode')
        if raw is None:
            # Fallback to browser config in site JSON
            raw = config.get('browser', {}).get('headless', True)

        if raw == 'virtual':
            if sys.platform.startswith('linux'):
                return 'virtual'
            return True
        if raw in (True, 'true', 'yes', 1):
            return True
        if raw in (False, 'false', 'no', 0):
            return False
        return True

    # ==================== Injection Engine Integration ====================

    def _execute_with_injection_engine(
        self,
        card: Dict[str, Any],
        config: Dict[str, Any],
        test_log,
        skip_submit: bool = False
    ) -> TestExecutionResult:
        """Execute test using the main injection engine (sync Camoufox).

        This delegates form-filling to injection_engine.run_injection() which
        handles multi-phase checkouts, iframes, retries, etc.
        """
        from camoufox.sync_api import Camoufox
        import importlib
        import injection_engine as _ie_module
        importlib.reload(_ie_module)
        run_injection = _ie_module.run_injection
        from checkout_runner import AppConfig, load_country_codes

        # Ensure AppConfig is loaded
        if not AppConfig.DATA:
            AppConfig.load()

        # Resolve checkout URL
        checkout_url = (
            config.get('checkout_url')
            or card.get('_checkout_url')
            or config.get('url')
        )
        test_log.info("system", f"[InjectionEngine] Navigating to {checkout_url or 'N/A'}")

        if not checkout_url:
            return TestExecutionResult(
                status="error",
                error_code="CONFIG_ERROR",
                error_message="No checkout_url in site config and no URL provided"
            )

        # Build adapters
        pm_adapter = _ProfileManagerAdapter(card)
        logger_adapter = _LoggerAdapter(test_log)
        country_codes = load_country_codes()

        # Preflight: remove final confirmation/submit phase
        if skip_submit:
            config = self._make_preflight_config(config)

        # Inject test_amount from card checker config into site config
        test_amount = self.config.get('test_amount')
        if test_amount:
            config.setdefault('settings', {})['test_amount'] = str(test_amount)

        # Binaire local (Navigateur/Camoufox/)
        _camoufox_exe = Path(__file__).resolve().parents[2] / "Navigateur" / "Camoufox" / "camoufox.exe"
        _exe_kw = {"executable_path": str(_camoufox_exe)} if _camoufox_exe.exists() else {}

        try:
            with Camoufox(
                headless=self._get_headless_value(config),
                geoip=True,
                humanize=True,
                os=config.get('browser', {}).get('os', 'windows'),
                **_exe_kw,
            ) as browser:
                page = browser.new_page()

                viewport = config.get('browser', {}).get('viewport', {'width': 1920, 'height': 1080})
                page.set_viewport_size(viewport)

                # Navigate
                page.goto(checkout_url, wait_until='domcontentloaded', timeout=30000)

                # Run the injection engine
                test_log.info("system", "Starting injection engine")
                success = run_injection(
                    page, pm_adapter, config, logger_adapter,
                    country_codes, AppConfig, [checkout_url],
                    had_cookies_before_navigation=False,
                    test_mode=False,
                )

                # Analyze result
                result = self._analyze_post_injection(
                    page, success, test_log, card, skip_submit
                )

                # Screenshot
                self._take_screenshot_sync(page, card, result, test_log)

                return result

        except Exception as e:
            logger.error(f"Injection engine error: {e}", exc_info=True)
            test_log.error("error", f"Injection engine error: {e}")
            return TestExecutionResult(
                status="error",
                error_code="EXECUTION_ERROR",
                error_message=str(e)
            )

    @staticmethod
    def _make_preflight_config(config: Dict[str, Any]) -> Dict[str, Any]:
        """Create a config copy without the final submit/confirmation phase.

        For preflight mode we want the injection engine to fill everything
        up to (but not including) the final payment submission.
        """
        cfg = copy.deepcopy(config)
        # Support both "phases" and "injection_phases" keys
        phases = cfg.get("injection_phases") or cfg.get("phases", {})
        phases_key = "injection_phases" if "injection_phases" in cfg else "phases"
        if phases:
            phase_names = list(phases.keys())
            last_phase = phase_names[-1]
            # Remove last phase if it's a confirmation/submit/validation step
            if any(kw in last_phase.lower() for kw in [
                "confirm", "submit", "validation", "final", "payment_submit"
            ]):
                del phases[last_phase]
                cfg[phases_key] = phases
                logger.info(f"Preflight: removed final phase '{last_phase}'")
        return cfg

    def _analyze_post_injection(
        self,
        page,
        success: bool,
        test_log,
        card: Dict[str, Any],
        skip_submit: bool
    ) -> TestExecutionResult:
        """Analyze the page after run_injection() and build a TestExecutionResult."""
        result = TestExecutionResult(status="pending")
        result.page_url = page.url
        result.metadata['engine'] = 'injection_engine'

        if skip_submit:
            test_log.info("preflight", "Preflight complete - injection engine filled forms")
            result.status = "preflight_ok"
            result.metadata['mode'] = 'preflight'
            result.metadata['form_filled'] = success
            return result

        if not success:
            test_log.error("error", "Injection engine reported failure")
            result.status = "failed"
            result.error_code = "INJECTION_FAILED"
            result.error_message = "Injection engine could not complete checkout flow"
            return result

        # Injection succeeded - analyze page for payment result
        try:
            page_text = page.inner_text('body')
            page_html = page.content()
        except Exception:
            page_text = ""
            page_html = ""

        # Check for 3DS
        threeds_indicators = [
            'iframe[name*="3ds"]', 'iframe[name*="threeds"]',
            'iframe[src*="3dsecure"]', 'iframe[src*="acs."]',
            '#threeDSIframe', 'iframe[name*="challenge"]',
        ]
        for indicator in threeds_indicators:
            try:
                if page.query_selector(indicator):
                    test_log.warning("3ds", "3D Secure detected")
                    result.status = "error"
                    result.error_code = "3DS_REQUIRED"
                    result.error_message = "3D Secure authentication required"
                    result.metadata['threeds_detected'] = True
                    return result
            except Exception:
                continue

        # Use error_detector to classify the result
        error_code, error_category, confidence = self.error_detector.detect(
            text=page_text, html=page_html, response_code=""
        )
        test_log.info("result", f"Detected: {error_code} (confidence: {confidence:.2f})")

        if error_code == "SUCCESS":
            result.status = "success"
            test_log.info("success", "Payment successful")
        elif _enum_val(error_category) in ["card_declined", "insufficient_funds", "cvv_error", "avs_error"]:
            result.status = "failed"
            result.error_code = error_code
            result.error_message = self.error_detector.get_error_info(error_code).description
            result.error_category = _enum_val(error_category)
            test_log.warning("failed", f"Payment failed: {result.error_message}")
        elif _enum_val(error_category) in ["fraud_suspected", "blocked_card", "blocked_bin", "bot_detection"]:
            result.status = "blocked"
            result.error_code = error_code
            result.error_message = self.error_detector.get_error_info(error_code).description
            result.error_category = _enum_val(error_category)
            test_log.error("blocked", f"Blocked: {result.error_message}")
        else:
            result.status = "error"
            result.error_code = error_code
            result.error_message = self.error_detector.get_error_info(error_code).description
            result.error_category = _enum_val(error_category)
            test_log.error("error", f"Error: {result.error_message}")

        result.metadata['final_url'] = page.url
        return result

    def _take_screenshot_sync(self, page, card, result, test_log):
        """Take a screenshot (sync page) if configured."""
        screenshot_on_error = self.config.get('screenshot_on_error', True)
        screenshot_on_success = self.config.get('screenshot_on_success', False)
        is_preflight = result.metadata.get('mode') == 'preflight'

        should_screenshot = (
            is_preflight or
            (result.status != "success" and screenshot_on_error) or
            (result.status == "success" and screenshot_on_success)
        )
        if should_screenshot:
            try:
                ts = int(time.time())
                name = f"{card.get('id', 'unknown')}_{result.status}_{ts}"
                screenshot_dir = Path(self.config.get('screenshot_dir', 'data/card_checker_logs/screenshots'))
                screenshot_dir.mkdir(parents=True, exist_ok=True)
                path = screenshot_dir / f"{name}.png"
                page.screenshot(path=str(path))
                result.screenshot_path = str(path)
                test_log.info("screenshot", f"Screenshot saved: {path}")
            except Exception as e:
                test_log.warning("screenshot", f"Failed to capture screenshot: {e}")

    async def _execute_with_chrome(
        self,
        card: Dict[str, Any],
        config: Dict[str, Any],
        test_log,
        skip_submit: bool = False
    ) -> TestExecutionResult:
        """Execute test with Chrome/Chromium via Playwright."""
        from playwright.async_api import async_playwright

        result = TestExecutionResult(status="pending")

        try:
            async with async_playwright() as p:
                headless = self._get_headless_value(config)
                # Playwright headless doesn't support 'virtual' — treat as True
                if headless == 'virtual':
                    headless = True

                browser = await p.chromium.launch(headless=headless)
                context = await browser.new_context(
                    viewport=config.get('browser', {}).get('viewport', {'width': 1920, 'height': 1080}),
                    locale=config.get('browser', {}).get('locale', 'fr-FR'),
                )
                page = await context.new_page()

                checkout_url = (
                    config.get('checkout_url')
                    or card.get('_checkout_url')
                    or config.get('url')
                )
                test_log.info("system", f"[Chrome] Navigating to {checkout_url or 'N/A'}")

                if not checkout_url:
                    await browser.close()
                    return TestExecutionResult(
                        status="error",
                        error_code="CONFIG_ERROR",
                        error_message="No checkout_url in site config and no URL provided"
                    )

                await page.goto(checkout_url, wait_until='networkidle', timeout=30000)

                # Check for CAPTCHA
                if await self._detect_captcha(page):
                    test_log.warning("captcha", "CAPTCHA detected")
                    result.status = "blocked"
                    result.error_code = "CAPTCHA_REQUIRED"
                    result.error_message = "CAPTCHA detected on page"
                    result.page_url = page.url
                    await browser.close()
                    return result

                # Fill payment form
                selectors = config.get('selectors', {})
                try:
                    await self._fill_payment_form(page, card, selectors, config, test_log)
                except Exception as e:
                    logger.error(f"Form fill error: {e}", exc_info=True)
                    test_log.error("error", f"Failed to fill form: {e}")
                    result.status = "error"
                    result.error_code = "FORM_FILL_ERROR"
                    result.error_message = f"Failed to fill form: {e}"
                    result.page_url = page.url
                    await browser.close()
                    return result

                # Preflight mode: stop before submit
                if skip_submit:
                    test_log.info("preflight", "Preflight complete - form filled, skipping submit")
                    result.status = "preflight_ok"
                    result.metadata['mode'] = 'preflight'
                    result.metadata['form_filled'] = True
                    result.metadata['browser'] = 'chrome'
                    result.page_url = page.url

                    try:
                        ts = int(time.time())
                        screenshot_path = await self.screenshot_manager.take_screenshot_async(
                            page=page,
                            name=f"preflight_{card.get('id', 'unknown')}_{ts}"
                        )
                        result.screenshot_path = screenshot_path
                    except Exception as e:
                        test_log.warning("screenshot", f"Failed to capture preflight screenshot: {e}")

                    await browser.close()
                    return result

                # Submit payment
                test_log.info("action", "Submitting payment")
                try:
                    submit_selector = self._sel(selectors.get('submit_button', 'button[type="submit"]'))
                    await page.click(submit_selector)
                except Exception as e:
                    logger.error(f"Submit click error: {e}", exc_info=True)
                    result.status = "error"
                    result.error_code = "SUBMIT_ERROR"
                    result.error_message = f"Failed to click submit: {e}"
                    await browser.close()
                    return result

                # Wait for navigation
                test_log.info("system", "Waiting for payment response")
                try:
                    await page.wait_for_load_state('networkidle', timeout=20000)
                except Exception:
                    test_log.warning("timeout", "Network did not settle after submit, continuing")

                # Check for 3D Secure
                threeds_detected = await self._detect_3ds(page)
                if threeds_detected:
                    test_log.warning("3ds", "3D Secure detected")
                    result.status = "error"
                    result.error_code = "3DS_REQUIRED"
                    result.error_message = "3D Secure authentication required"
                    result.metadata['threeds_detected'] = True
                    result.page_url = page.url
                    await browser.close()
                    return result

                # Wait for result selector
                result_selector = self._sel(selectors.get('result_selector'))
                if result_selector:
                    try:
                        await page.wait_for_selector(result_selector, timeout=15000)
                    except Exception:
                        test_log.warning("timeout", "Result selector timeout")

                # Get page content for error detection
                result.page_url = page.url
                page_text = await page.inner_text('body')
                page_html = await page.content()

                error_code, error_category, confidence = self.error_detector.detect(
                    text=page_text, html=page_html, response_code=""
                )

                test_log.info("result", f"Detected: {error_code} (confidence: {confidence:.2f})")

                if error_code == "SUCCESS":
                    result.status = "success"
                    test_log.info("success", "Payment successful")
                elif _enum_val(error_category) in ["card_declined", "insufficient_funds", "cvv_error", "avs_error"]:
                    result.status = "failed"
                    result.error_code = error_code
                    result.error_message = self.error_detector.get_error_info(error_code).description
                    result.error_category = _enum_val(error_category)
                elif _enum_val(error_category) in ["fraud_suspected", "blocked_card", "blocked_bin", "bot_detection"]:
                    result.status = "blocked"
                    result.error_code = error_code
                    result.error_message = self.error_detector.get_error_info(error_code).description
                    result.error_category = _enum_val(error_category)
                else:
                    result.status = "error"
                    result.error_code = error_code
                    result.error_message = self.error_detector.get_error_info(error_code).description
                    result.error_category = _enum_val(error_category)

                result.metadata['final_url'] = page.url
                result.metadata['browser'] = 'chrome'

                # Screenshot
                screenshot_on_error = self.config.get('screenshot_on_error', True)
                screenshot_on_success = self.config.get('screenshot_on_success', False)
                should_screenshot = (
                    (result.status != "success" and screenshot_on_error) or
                    (result.status == "success" and screenshot_on_success)
                )
                if should_screenshot:
                    try:
                        screenshot_path = await self.screenshot_manager.take_screenshot_async(
                            page=page,
                            name=f"{card.get('id', 'unknown')}_{result.status}"
                        )
                        result.screenshot_path = screenshot_path
                    except Exception as e:
                        test_log.warning("screenshot", f"Failed to capture screenshot: {e}")

                await browser.close()
                return result

        except asyncio.TimeoutError:
            test_log.error("timeout", "Test timeout")
            return TestExecutionResult(status="timeout", error_code="TIMEOUT", error_message="Test execution timeout")
        except Exception as e:
            test_log.error("error", f"Unexpected error: {e}")
            return TestExecutionResult(status="error", error_code="EXECUTION_ERROR", error_message=str(e))

    async def _resolve_frame_context(self, page, selectors: Dict[str, str]):
        """
        Resolve the correct frame context for payment fields.

        PSPs like Stripe, Adyen, Braintree inject card fields into iframes.
        This method detects those iframes and returns the appropriate frame locator.

        Returns: (context, is_iframe) - context is page or frame_locator
        """
        # Check for known PSP iframe patterns
        iframe_selectors = [
            'iframe[name*="__privateStripeFrame"]',
            'iframe[src*="js.stripe.com"]',
            'iframe[src*="checkout.stripe.com"]',
            'iframe[name*="braintree"]',
            'iframe[src*="braintreegateway.com"]',
            'iframe[src*="adyen.com"]',
            'iframe[id*="adyen-checkout"]',
            'iframe[src*="payline"]',
            'iframe[src*="checkout"]',
        ]

        # Also check site config for explicit iframe selector
        iframe_selector = self._sel(selectors.get('payment_iframe'))
        if iframe_selector:
            iframe_selectors.insert(0, iframe_selector)

        for selector in iframe_selectors:
            try:
                iframe = page.frame_locator(selector).first
                # Test if the iframe is accessible by checking for any element
                count = await iframe.locator('input, select, button').count()
                if count > 0:
                    logger.info(f"Payment iframe detected: {selector}")
                    return iframe, True
            except Exception:
                continue

        return page, False

    async def _fill_in_context(self, context, selector: str, value: str, is_iframe: bool):
        """Fill a field in the correct context (page or iframe)."""
        if is_iframe:
            await context.locator(selector).fill(value)
        else:
            await context.fill(selector, value)

    @staticmethod
    def _sel(selector_value) -> str:
        """Extract CSS selector string from either a string or a dict config object.

        Site configs may use plain strings ('input#card') or objects
        ({'selector': 'input#card', 'selector_alt': [...]}).
        """
        if isinstance(selector_value, dict):
            return selector_value.get('selector', '')
        return selector_value

    async def _fill_payment_form(
        self,
        page,
        card: Dict[str, Any],
        selectors: Dict[str, str],
        config: Dict[str, Any],
        test_log
    ):
        """Fill payment form fields, with iframe PSP support."""
        # Resolve frame context for card fields
        context, is_iframe = await self._resolve_frame_context(page, selectors)
        if is_iframe:
            test_log.info("action", "PSP iframe detected, filling inside iframe")

        # Card number
        if 'card_number' in selectors:
            test_log.info("action", "Filling card number")
            await self._fill_in_context(context, self._sel(selectors['card_number']), card['number'], is_iframe)

        # Expiry date
        if 'expiry_month' in selectors and 'expiry_year' in selectors:
            test_log.info("action", "Filling expiry date")
            await self._fill_in_context(context, self._sel(selectors['expiry_month']), card['expiry_month'], is_iframe)
            await self._fill_in_context(context, self._sel(selectors['expiry_year']), card['expiry_year'], is_iframe)
        elif 'expiry' in selectors or 'card_expiry' in selectors:
            exp_key = 'expiry' if 'expiry' in selectors else 'card_expiry'
            expiry_value = f"{card['expiry_month']}/{card['expiry_year']}"
            await self._fill_in_context(context, self._sel(selectors[exp_key]), expiry_value, is_iframe)

        # CVV
        if 'cvv' in selectors or 'card_cvv' in selectors:
            cvv_key = 'cvv' if 'cvv' in selectors else 'card_cvv'
            test_log.info("action", "Filling CVV")
            await self._fill_in_context(context, self._sel(selectors[cvv_key]), card['cvv'], is_iframe)

        # Cardholder name (may be outside iframe on some PSPs)
        if 'cardholder_name' in selectors:
            test_log.info("action", "Filling cardholder name")
            try:
                await self._fill_in_context(context, self._sel(selectors['cardholder_name']), card['cardholder_name'], is_iframe)
            except Exception:
                # Cardholder name might be on the main page, not in iframe
                if is_iframe:
                    await page.fill(self._sel(selectors['cardholder_name']), card['cardholder_name'])

        # Additional fields (always on main page, not in PSP iframe)
        await self._fill_additional_fields(page, card, selectors, test_log)

    async def _fill_additional_fields(
        self,
        page,
        card: Dict[str, Any],
        selectors: Dict[str, str],
        test_log
    ):
        """Fill additional form fields (address, zip, etc.) on the main page."""
        field_map = {
            'billing_address': 'billing_address',
            'zip': 'zip',
            'city': 'city',
            'phone': 'phone',
            'email': 'email',
        }

        for selector_key, card_key in field_map.items():
            if selector_key in selectors and card.get(card_key):
                await page.fill(self._sel(selectors[selector_key]), card[card_key])

        # Country uses select_option instead of fill
        if 'country' in selectors and card.get('country'):
            await page.select_option(self._sel(selectors['country']), card['country'])

    async def _detect_captcha(self, page) -> bool:
        """Detect if CAPTCHA is present on page."""
        captcha_indicators = [
            'iframe[src*="recaptcha"]',
            'iframe[src*="hcaptcha"]',
            '.g-recaptcha',
            '.h-captcha',
            '#captcha',
            '[data-sitekey]'
        ]

        for indicator in captcha_indicators:
            try:
                element = await page.query_selector(indicator)
                if element:
                    return True
            except Exception:
                continue

        # Check page content
        page_text = await page.inner_text('body')
        if any(keyword in page_text.lower() for keyword in ['captcha', 'robot', 'verify you are human']):
            return True

        return False

    async def _detect_3ds(self, page) -> bool:
        """Detect if 3D Secure challenge is present on page."""
        threeds_indicators = [
            'iframe[name*="3ds"]',
            'iframe[name*="threeds"]',
            'iframe[src*="3dsecure"]',
            'iframe[src*="acs."]',
            '#threeDSIframe',
            '.three-ds-frame',
            'iframe[name*="challenge"]',
            '#cardinal-stepUpIframe',
        ]

        for indicator in threeds_indicators:
            try:
                element = await page.query_selector(indicator)
                if element:
                    return True
            except Exception:
                continue

        # Check URL for specific 3DS keywords (not generic "secure")
        url = page.url.lower()
        if any(keyword in url for keyword in ['3dsecure', '3ds2', '3ds/', 'threedsmethod', 'acs/']):
            return True

        # Check page content for 3DS-specific phrases
        try:
            page_text = await page.inner_text('body')
            if any(keyword in page_text.lower() for keyword in [
                '3d secure', 'verified by visa', 'mastercard securecode',
                'mastercard identity check', 'sca required',
                'enter your verification code', 'one-time password',
            ]):
                return True
        except Exception:
            pass

        return False

    async def _simulate_test(
        self,
        card: Dict[str, Any],
        config: Dict[str, Any],
        test_log,
        start_time: float
    ) -> TestExecutionResult:
        """Fallback simulation when Camoufox is not available."""
        import random

        test_log.warning("simulation", "Using SIMULATED test (Camoufox not available)")

        # Simulate processing time
        await asyncio.sleep(random.uniform(1.0, 3.0))

        # Simulate random outcomes
        outcomes = [
            ("success", None, None),
            ("failed", "DECLINED_GENERIC", "Card declined"),
            ("failed", "INSUFFICIENT_FUNDS", "Insufficient funds"),
            ("failed", "CVV_INVALID", "Invalid CVV"),
            ("error", "3DS_REQUIRED", "3D Secure required"),
            ("blocked", "FRAUD_SUSPECTED", "Fraud suspected"),
        ]

        outcome = random.choices(
            outcomes,
            weights=[30, 25, 15, 10, 15, 5],
            k=1
        )[0]

        result = TestExecutionResult(
            status=outcome[0],
            error_code=outcome[1],
            error_message=outcome[2],
            duration_ms=int((time.time() - start_time) * 1000),
            metadata={
                'mode': 'simulation',
                'simulated': True,
                'warning': 'Results are simulated - Camoufox not available'
            }
        )

        if outcome[1]:
            error_info = self.error_detector.get_error_info(outcome[1])
            if error_info:
                result.error_category = _enum_val(error_info.category)

        return result

    def execute_test_sync(
        self,
        card: Dict[str, Any],
        site_config: str,
        test_log,
        skip_submit: bool = False
    ) -> TestExecutionResult:
        """
        Synchronous entry point for test execution.

        For Camoufox + injection engine: calls the sync method directly.
        For Chrome fallback: creates an event loop for the async method.

        Args:
            card: Card data
            site_config: Path to site configuration file
            test_log: Test logger instance
            skip_submit: If True, fill form but don't click submit (preflight mode)

        Returns:
            TestExecutionResult
        """
        start_time = time.time()

        # Load site configuration
        try:
            import os as _os
            _abs_config = _os.path.abspath(site_config)
            logger.info(f"[CardChecker] Loading config: {site_config} -> {_abs_config}")
            with open(site_config, 'r', encoding='utf-8') as f:
                config = json.load(f)
            _p2_steps = config.get("injection_phases", {}).get("phase_2_payment_method", {}).get("steps", [])
            logger.info(f"[CardChecker] Phase 2 steps: {_p2_steps}")
            print(f"[CardChecker] CONFIG={_abs_config} | Phase2={_p2_steps}", flush=True)
        except Exception as e:
            logger.error(f"Failed to load site config: {e}")
            return TestExecutionResult(
                status="error",
                error_code="CONFIG_ERROR",
                error_message=f"Failed to load site config: {e}",
                duration_ms=int((time.time() - start_time) * 1000)
            )

        browser_type = self.config.get("browser_type", "camoufox")

        if browser_type == "camoufox" and self._injection_engine_available:
            # Direct sync call — no event loop needed
            result = self._execute_with_injection_engine(
                card, config, test_log, skip_submit
            )
            result.duration_ms = int((time.time() - start_time) * 1000)
            return result

        # Chrome fallback or Camoufox without injection engine: use async
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(
                self.execute_test(card, site_config, test_log, skip_submit=skip_submit)
            )
        finally:
            loop.close()


# Export
__all__ = [
    'RealTestExecutor',
    'TestExecutionResult'
]
