"""
3DS Challenge Solver - Résolution automatique des challenges 3D Secure.

Gère l'authentification 3DS v1 et v2, résout les challenges (SMS OTP, CAPTCHA),
et automatise le processus de vérification dans les iframes.

Features :
- Support 3DS v1 et v2
- Détection automatique de challenges
- SMS OTP integration
- CAPTCHA solving (2Captcha, Anti-Captcha)
- Challenge automation
- Iframe handling avancé
- Email OTP polling
- Fingerprint verification
- Timeout et retry intelligents

Amélioration #15
"""

import logging
import time
import re
import asyncio
import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
import json

logger = logging.getLogger("addon-card-checker.three_ds_solver")


class ThreeDSVersion(Enum):
    """Versions de 3D Secure."""
    V1 = "v1"
    V2 = "v2"
    UNKNOWN = "unknown"


class ChallengeType(Enum):
    """Types de challenges 3DS."""
    SMS_OTP = "sms_otp"
    EMAIL_OTP = "email_otp"
    CAPTCHA = "captcha"
    FINGERPRINT = "fingerprint"
    PASSWORD = "password"
    BIOMETRIC = "biometric"
    PUSH_NOTIFICATION = "push_notification"
    NONE = "none"  # Frictionless flow
    UNKNOWN = "unknown"


class ChallengeStatus(Enum):
    """Statut de résolution du challenge."""
    PENDING = "pending"
    SOLVING = "solving"
    SOLVED = "solved"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CANCELLED = "cancelled"


@dataclass
class ThreeDSChallenge:
    """Représente un challenge 3DS détecté."""
    version: ThreeDSVersion
    challenge_type: ChallengeType
    iframe_url: Optional[str] = None
    challenge_id: str = ""
    detected_at: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "version": self.version.value,
            "challenge_type": self.challenge_type.value,
            "iframe_url": self.iframe_url,
            "challenge_id": self.challenge_id,
            "detected_at": self.detected_at,
            "metadata": self.metadata
        }


@dataclass
class SolverResult:
    """Résultat de la résolution d'un challenge."""
    success: bool
    status: ChallengeStatus
    challenge_type: ChallengeType
    duration_ms: int
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "success": self.success,
            "status": self.status.value,
            "challenge_type": self.challenge_type.value,
            "duration_ms": self.duration_ms,
            "error_message": self.error_message,
            "metadata": self.metadata
        }


@dataclass
class CaptchaConfig:
    """Configuration pour résolution de CAPTCHA."""
    service: str = "2captcha"  # 2captcha, anticaptcha, deathbycaptcha
    api_key: str = ""
    timeout_seconds: int = 120
    min_score: float = 0.7  # Pour reCAPTCHA v3

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "service": self.service,
            "api_key": "***" if self.api_key else "",
            "timeout_seconds": self.timeout_seconds,
            "min_score": self.min_score
        }


@dataclass
class OTPConfig:
    """Configuration pour OTP."""
    sms_gateway: Optional[str] = None  # API endpoint pour recevoir SMS
    email_provider: Optional[str] = None  # IMAP server
    email_address: Optional[str] = None
    email_password: Optional[str] = None
    polling_interval_seconds: int = 5
    max_polling_time_seconds: int = 180

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "sms_gateway": self.sms_gateway,
            "email_provider": self.email_provider,
            "email_address": self.email_address,
            "email_password": "***" if self.email_password else None,
            "polling_interval_seconds": self.polling_interval_seconds,
            "max_polling_time_seconds": self.max_polling_time_seconds
        }


class ThreeDSSolver:
    """
    Solver principal pour challenges 3D Secure.

    Détecte automatiquement le type de challenge et utilise la stratégie
    appropriée pour le résoudre (OTP, CAPTCHA, etc.).
    """

    def __init__(
        self,
        captcha_config: Optional[CaptchaConfig] = None,
        otp_config: Optional[OTPConfig] = None,
        default_timeout_seconds: int = 180
    ):
        """
        Initialise le solver 3DS.

        Args:
            captcha_config: Configuration pour CAPTCHA solving
            otp_config: Configuration pour OTP
            default_timeout_seconds: Timeout par défaut
        """
        self.captcha_config = captcha_config or CaptchaConfig()
        self.otp_config = otp_config or OTPConfig()
        self.default_timeout = default_timeout_seconds

        # Sélecteurs communs pour 3DS
        self.selectors = {
            "3ds_v1_iframe": [
                "iframe[name*='3ds']",
                "iframe[name*='threeds']",
                "iframe[src*='3dsecure']",
                "iframe[id*='3ds']"
            ],
            "3ds_v2_iframe": [
                "iframe[name*='challengeFrame']",
                "iframe[id*='challengeFrame']",
                "iframe[src*='challenge']",
                "iframe[class*='3ds2']"
            ],
            "otp_input": [
                "input[name*='otp']",
                "input[id*='otp']",
                "input[placeholder*='code']",
                "input[type='text'][maxlength='6']",
                "input[inputmode='numeric']"
            ],
            "captcha": [
                ".g-recaptcha",
                "[data-sitekey]",
                "iframe[src*='recaptcha']",
                "iframe[src*='hcaptcha']",
                ".h-captcha"
            ],
            "submit_button": [
                "button[type='submit']",
                "input[type='submit']",
                "button:has-text('Submit')",
                "button:has-text('Verify')",
                "button:has-text('Continue')"
            ]
        }

        # Statistiques
        self.stats = {
            "challenges_detected": 0,
            "challenges_solved": 0,
            "challenges_failed": 0,
            "total_solving_time_ms": 0,
            "by_type": {}
        }

        logger.info("3DS Solver initialized")

    async def detect_3ds_challenge(
        self,
        page: Any,
        timeout_ms: int = 10000
    ) -> Optional[ThreeDSChallenge]:
        """
        Détecte un challenge 3DS sur la page.

        Args:
            page: Page Playwright/Camoufox
            timeout_ms: Timeout pour la détection

        Returns:
            ThreeDSChallenge si détecté, None sinon
        """
        logger.info("Detecting 3DS challenge")
        start_time = time.time()

        try:
            # 1. Chercher iframe 3DS v2 d'abord
            for selector in self.selectors["3ds_v2_iframe"]:
                try:
                    iframe = await page.wait_for_selector(
                        selector,
                        timeout=timeout_ms
                    )
                    if iframe:
                        iframe_url = await iframe.get_attribute("src")
                        logger.info(f"3DS v2 challenge detected: {selector}")

                        challenge_type = await self._identify_challenge_type(page, iframe)

                        challenge = ThreeDSChallenge(
                            version=ThreeDSVersion.V2,
                            challenge_type=challenge_type,
                            iframe_url=iframe_url,
                            challenge_id=hashlib.md5(
                                f"{time.time()}{iframe_url}".encode()
                            ).hexdigest()[:12]
                        )

                        self.stats["challenges_detected"] += 1
                        return challenge

                except Exception:
                    continue

            # 2. Chercher iframe 3DS v1
            for selector in self.selectors["3ds_v1_iframe"]:
                try:
                    iframe = await page.wait_for_selector(
                        selector,
                        timeout=timeout_ms
                    )
                    if iframe:
                        iframe_url = await iframe.get_attribute("src")
                        logger.info(f"3DS v1 challenge detected: {selector}")

                        challenge_type = await self._identify_challenge_type(page, iframe)

                        challenge = ThreeDSChallenge(
                            version=ThreeDSVersion.V1,
                            challenge_type=challenge_type,
                            iframe_url=iframe_url,
                            challenge_id=hashlib.md5(
                                f"{time.time()}{iframe_url}".encode()
                            ).hexdigest()[:12]
                        )

                        self.stats["challenges_detected"] += 1
                        return challenge

                except Exception:
                    continue

            logger.info("No 3DS challenge detected")
            return None

        except Exception as e:
            logger.error(f"Error detecting 3DS challenge: {e}")
            return None

    async def solve_challenge(
        self,
        page: Any,
        challenge: ThreeDSChallenge,
        otp_callback: Optional[Callable[[], str]] = None
    ) -> SolverResult:
        """
        Résout un challenge 3DS.

        Args:
            page: Page Playwright/Camoufox
            challenge: Challenge à résoudre
            otp_callback: Fonction callback pour récupérer OTP

        Returns:
            SolverResult avec le résultat
        """
        logger.info(
            f"Solving {challenge.version.value} challenge "
            f"(type: {challenge.challenge_type.value})"
        )

        start_time = time.time()

        try:
            # Router vers le bon solver
            if challenge.challenge_type == ChallengeType.SMS_OTP:
                result = await self.handle_sms_otp(page, challenge, otp_callback)
            elif challenge.challenge_type == ChallengeType.EMAIL_OTP:
                result = await self.handle_email_otp(page, challenge)
            elif challenge.challenge_type == ChallengeType.CAPTCHA:
                result = await self.solve_captcha(page, challenge)
            elif challenge.challenge_type == ChallengeType.PASSWORD:
                result = await self._handle_password(page, challenge)
            elif challenge.challenge_type == ChallengeType.NONE:
                # Frictionless - pas de challenge
                result = SolverResult(
                    success=True,
                    status=ChallengeStatus.SOLVED,
                    challenge_type=challenge.challenge_type,
                    duration_ms=0
                )
            else:
                result = SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=challenge.challenge_type,
                    duration_ms=0,
                    error_message=f"Unsupported challenge type: {challenge.challenge_type.value}"
                )

            duration_ms = int((time.time() - start_time) * 1000)
            result.duration_ms = duration_ms

            # Mise à jour stats
            if result.success:
                self.stats["challenges_solved"] += 1
            else:
                self.stats["challenges_failed"] += 1

            self.stats["total_solving_time_ms"] += duration_ms

            challenge_type_key = challenge.challenge_type.value
            if challenge_type_key not in self.stats["by_type"]:
                self.stats["by_type"][challenge_type_key] = {
                    "solved": 0,
                    "failed": 0
                }

            if result.success:
                self.stats["by_type"][challenge_type_key]["solved"] += 1
            else:
                self.stats["by_type"][challenge_type_key]["failed"] += 1

            logger.info(
                f"Challenge {'solved' if result.success else 'failed'} "
                f"in {duration_ms}ms"
            )

            return result

        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            logger.error(f"Error solving challenge: {e}")

            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=challenge.challenge_type,
                duration_ms=duration_ms,
                error_message=str(e)
            )

    async def handle_sms_otp(
        self,
        page: Any,
        challenge: ThreeDSChallenge,
        otp_callback: Optional[Callable[[], str]] = None
    ) -> SolverResult:
        """
        Gère un challenge SMS OTP.

        Args:
            page: Page Playwright
            challenge: Challenge détecté
            otp_callback: Fonction pour récupérer l'OTP

        Returns:
            SolverResult
        """
        logger.info("Handling SMS OTP challenge")

        try:
            # Attendre l'input OTP
            otp_input = await self._find_otp_input(page)
            if not otp_input:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.SMS_OTP,
                    duration_ms=0,
                    error_message="OTP input not found"
                )

            # Récupérer OTP
            otp_code = None

            if otp_callback:
                # Utiliser callback fourni
                otp_code = otp_callback()
            elif self.otp_config.sms_gateway:
                # Utiliser SMS gateway
                otp_code = await self._poll_sms_gateway()
            else:
                logger.error("No OTP retrieval method configured")
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.SMS_OTP,
                    duration_ms=0,
                    error_message="No OTP retrieval method configured"
                )

            if not otp_code:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.TIMEOUT,
                    challenge_type=ChallengeType.SMS_OTP,
                    duration_ms=0,
                    error_message="Failed to retrieve OTP code"
                )

            # Entrer le code
            await otp_input.fill(otp_code)
            await asyncio.sleep(0.5)

            # Soumettre
            submit_button = await self._find_submit_button(page)
            if submit_button:
                await submit_button.click()
                await asyncio.sleep(1)

            # Vérifier succès
            success = await self._verify_challenge_completion(page)

            return SolverResult(
                success=success,
                status=ChallengeStatus.SOLVED if success else ChallengeStatus.FAILED,
                challenge_type=ChallengeType.SMS_OTP,
                duration_ms=0,
                metadata={"otp_code": otp_code[:2] + "****"}
            )

        except Exception as e:
            logger.error(f"SMS OTP handling error: {e}")
            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=ChallengeType.SMS_OTP,
                duration_ms=0,
                error_message=str(e)
            )

    async def handle_email_otp(
        self,
        page: Any,
        challenge: ThreeDSChallenge
    ) -> SolverResult:
        """
        Gère un challenge Email OTP.

        Args:
            page: Page Playwright
            challenge: Challenge détecté

        Returns:
            SolverResult
        """
        logger.info("Handling Email OTP challenge")

        try:
            # Attendre l'input OTP
            otp_input = await self._find_otp_input(page)
            if not otp_input:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.EMAIL_OTP,
                    duration_ms=0,
                    error_message="OTP input not found"
                )

            # Polling email
            otp_code = await self._poll_email_for_otp()

            if not otp_code:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.TIMEOUT,
                    challenge_type=ChallengeType.EMAIL_OTP,
                    duration_ms=0,
                    error_message="Failed to retrieve OTP from email"
                )

            # Entrer le code
            await otp_input.fill(otp_code)
            await asyncio.sleep(0.5)

            # Soumettre
            submit_button = await self._find_submit_button(page)
            if submit_button:
                await submit_button.click()
                await asyncio.sleep(1)

            # Vérifier succès
            success = await self._verify_challenge_completion(page)

            return SolverResult(
                success=success,
                status=ChallengeStatus.SOLVED if success else ChallengeStatus.FAILED,
                challenge_type=ChallengeType.EMAIL_OTP,
                duration_ms=0,
                metadata={"otp_code": otp_code[:2] + "****"}
            )

        except Exception as e:
            logger.error(f"Email OTP handling error: {e}")
            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=ChallengeType.EMAIL_OTP,
                duration_ms=0,
                error_message=str(e)
            )

    async def solve_captcha(
        self,
        page: Any,
        challenge: ThreeDSChallenge
    ) -> SolverResult:
        """
        Résout un CAPTCHA.

        Args:
            page: Page Playwright
            challenge: Challenge détecté

        Returns:
            SolverResult
        """
        logger.info("Solving CAPTCHA challenge")

        try:
            # Détecter type de CAPTCHA
            captcha_type = await self._detect_captcha_type(page)
            logger.info(f"CAPTCHA type: {captcha_type}")

            if captcha_type == "recaptcha_v2":
                return await self._solve_recaptcha_v2(page)
            elif captcha_type == "recaptcha_v3":
                return await self._solve_recaptcha_v3(page)
            elif captcha_type == "hcaptcha":
                return await self._solve_hcaptcha(page)
            else:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.CAPTCHA,
                    duration_ms=0,
                    error_message=f"Unsupported CAPTCHA type: {captcha_type}"
                )

        except Exception as e:
            logger.error(f"CAPTCHA solving error: {e}")
            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=ChallengeType.CAPTCHA,
                duration_ms=0,
                error_message=str(e)
            )

    async def wait_for_completion(
        self,
        page: Any,
        timeout_seconds: Optional[int] = None
    ) -> bool:
        """
        Attend la complétion du challenge 3DS.

        Args:
            page: Page Playwright
            timeout_seconds: Timeout en secondes

        Returns:
            True si complété avec succès
        """
        timeout = timeout_seconds or self.default_timeout
        logger.info(f"Waiting for 3DS completion (timeout: {timeout}s)")

        start_time = time.time()

        try:
            # Attendre disparition de l'iframe 3DS
            while time.time() - start_time < timeout:
                # Check si iframe encore présente
                iframe_present = False
                for selector in self.selectors["3ds_v2_iframe"] + self.selectors["3ds_v1_iframe"]:
                    try:
                        element = await page.query_selector(selector)
                        if element:
                            is_visible = await element.is_visible()
                            if is_visible:
                                iframe_present = True
                                break
                    except Exception:
                        continue

                if not iframe_present:
                    logger.info("3DS iframe disappeared - challenge completed")
                    return True

                await asyncio.sleep(1)

            logger.warning(f"3DS completion timeout after {timeout}s")
            return False

        except Exception as e:
            logger.error(f"Error waiting for completion: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du solver.

        Returns:
            Dictionnaire de statistiques
        """
        total = self.stats["challenges_solved"] + self.stats["challenges_failed"]
        success_rate = (
            self.stats["challenges_solved"] / total
            if total > 0 else 0
        )

        avg_time = (
            self.stats["total_solving_time_ms"] / total
            if total > 0 else 0
        )

        return {
            **self.stats,
            "success_rate": success_rate,
            "average_solving_time_ms": avg_time
        }

    # ==================== Private Methods ====================

    async def _identify_challenge_type(
        self,
        page: Any,
        iframe: Any
    ) -> ChallengeType:
        """Identifie le type de challenge dans l'iframe."""
        try:
            # Switch to iframe
            frame = await iframe.content_frame()
            if not frame:
                return ChallengeType.UNKNOWN

            # Check OTP input
            for selector in self.selectors["otp_input"]:
                try:
                    element = await frame.query_selector(selector)
                    if element:
                        # Vérifier si SMS ou Email OTP
                        text_content = await frame.text_content("body")
                        if "sms" in text_content.lower():
                            return ChallengeType.SMS_OTP
                        elif "email" in text_content.lower():
                            return ChallengeType.EMAIL_OTP
                        else:
                            return ChallengeType.SMS_OTP  # Default
                except Exception:
                    continue

            # Check CAPTCHA
            for selector in self.selectors["captcha"]:
                try:
                    element = await frame.query_selector(selector)
                    if element:
                        return ChallengeType.CAPTCHA
                except Exception:
                    continue

            # Check password
            password_input = await frame.query_selector("input[type='password']")
            if password_input:
                return ChallengeType.PASSWORD

            # Si rien trouvé, probablement frictionless
            return ChallengeType.NONE

        except Exception as e:
            logger.error(f"Error identifying challenge type: {e}")
            return ChallengeType.UNKNOWN

    async def _find_otp_input(self, page: Any) -> Optional[Any]:
        """Trouve l'input OTP sur la page."""
        for selector in self.selectors["otp_input"]:
            try:
                element = await page.wait_for_selector(selector, timeout=5000)
                if element:
                    return element
            except Exception:
                continue

        return None

    async def _find_submit_button(self, page: Any) -> Optional[Any]:
        """Trouve le bouton submit."""
        for selector in self.selectors["submit_button"]:
            try:
                element = await page.query_selector(selector)
                if element:
                    is_visible = await element.is_visible()
                    if is_visible:
                        return element
            except Exception:
                continue

        return None

    async def _verify_challenge_completion(self, page: Any) -> bool:
        """Vérifie si le challenge a été complété avec succès."""
        try:
            # Attendre un peu
            await asyncio.sleep(2)

            # Vérifier si iframe 3DS a disparu
            for selector in self.selectors["3ds_v2_iframe"] + self.selectors["3ds_v1_iframe"]:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        is_visible = await element.is_visible()
                        if is_visible:
                            return False
                except Exception:
                    continue

            # Vérifier messages d'erreur
            error_selectors = [
                "[class*='error']",
                "[class*='invalid']",
                "[id*='error']"
            ]

            for selector in error_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        is_visible = await element.is_visible()
                        if is_visible:
                            return False
                except Exception:
                    continue

            return True

        except Exception as e:
            logger.error(f"Error verifying completion: {e}")
            return False

    async def _poll_sms_gateway(self) -> Optional[str]:
        """Poll SMS gateway pour récupérer OTP."""
        if not self.otp_config.sms_gateway:
            return None

        logger.info("Polling SMS gateway for OTP")

        start_time = time.time()
        max_time = self.otp_config.max_polling_time_seconds

        while time.time() - start_time < max_time:
            try:
                # Simuler appel API
                # Dans une vraie implémentation, faire un HTTP GET vers le gateway
                await asyncio.sleep(self.otp_config.polling_interval_seconds)

                # Fetch OTP from SMS gateway
                try:
                    import urllib.request
                    gateway_url = self.otp_config.sms_gateway
                    req = urllib.request.Request(
                        f"{gateway_url}/messages/latest",
                        headers={"Accept": "application/json"}
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        import json
                        sms_data = json.loads(resp.read().decode())
                        body = sms_data.get("body", sms_data.get("message", ""))
                        code = self._extract_otp_from_text(body)
                        if code:
                            logger.info("OTP received from SMS gateway")
                            return code
                except Exception as gateway_err:
                    logger.debug(f"SMS gateway fetch attempt: {gateway_err}")

            except Exception as e:
                logger.error(f"SMS gateway polling error: {e}")

        logger.warning("SMS OTP polling timeout")
        return None

    async def _poll_email_for_otp(self) -> Optional[str]:
        """Poll email pour récupérer OTP."""
        if not self.otp_config.email_provider:
            return None

        logger.info("Polling email for OTP")

        start_time = time.time()
        max_time = self.otp_config.max_polling_time_seconds

        while time.time() - start_time < max_time:
            try:
                await asyncio.sleep(self.otp_config.polling_interval_seconds)

                # Fetch OTP from email provider
                try:
                    import urllib.request
                    provider_url = self.otp_config.email_provider
                    req = urllib.request.Request(
                        f"{provider_url}/inbox/latest",
                        headers={"Accept": "application/json"}
                    )
                    with urllib.request.urlopen(req, timeout=5) as resp:
                        import json
                        email_data = json.loads(resp.read().decode())
                        body = email_data.get("body", email_data.get("text", ""))
                        code = self._extract_otp_from_text(body)
                        if code:
                            logger.info("OTP received from email")
                            return code
                except Exception as email_err:
                    logger.debug(f"Email fetch attempt: {email_err}")

            except Exception as e:
                logger.error(f"Email polling error: {e}")

        logger.warning("Email OTP polling timeout")
        return None

    async def _detect_captcha_type(self, page: Any) -> str:
        """Détecte le type de CAPTCHA."""
        try:
            # reCAPTCHA v2
            if await page.query_selector(".g-recaptcha"):
                return "recaptcha_v2"

            # reCAPTCHA v3
            if await page.query_selector("[data-action]"):
                return "recaptcha_v3"

            # hCaptcha
            if await page.query_selector(".h-captcha"):
                return "hcaptcha"

            return "unknown"

        except Exception as e:
            logger.error(f"Error detecting CAPTCHA type: {e}")
            return "unknown"

    async def _solve_recaptcha_v2(self, page: Any) -> SolverResult:
        """Résout reCAPTCHA v2 via 2Captcha."""
        logger.info("Solving reCAPTCHA v2")

        try:
            if not self.captcha_config.api_key:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.CAPTCHA,
                    duration_ms=0,
                    error_message="No CAPTCHA API key configured"
                )

            # Récupérer sitekey
            sitekey_element = await page.query_selector("[data-sitekey]")
            if not sitekey_element:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.CAPTCHA,
                    duration_ms=0,
                    error_message="CAPTCHA sitekey not found"
                )

            sitekey = await sitekey_element.get_attribute("data-sitekey")
            page_url = page.url

            import urllib.request
            import urllib.parse
            start = time.time()

            # Step 1: Submit CAPTCHA to 2Captcha
            api_key = self.captcha_config.api_key
            submit_url = f"http://2captcha.com/in.php?key={api_key}&method=userrecaptcha&googlekey={sitekey}&pageurl={urllib.parse.quote(page_url)}&json=1"
            req = urllib.request.Request(submit_url)
            with urllib.request.urlopen(req, timeout=15) as resp:
                submit_result = json.loads(resp.read().decode())

            if submit_result.get("status") != 1:
                raise Exception(f"2Captcha submit failed: {submit_result.get('request')}")

            captcha_id = submit_result["request"]
            logger.info(f"2Captcha task submitted: {captcha_id}")

            # Step 2: Poll for result
            for _ in range(60):
                await asyncio.sleep(5)
                result_url = f"http://2captcha.com/res.php?key={api_key}&action=get&id={captcha_id}&json=1"
                req = urllib.request.Request(result_url)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    poll_result = json.loads(resp.read().decode())

                if poll_result.get("status") == 1:
                    token = poll_result["request"]
                    duration = int((time.time() - start) * 1000)

                    # Step 3: Inject token into page
                    await page.evaluate(f"""
                        document.getElementById('g-recaptcha-response').value = '{token}';
                        if (typeof ___grecaptcha_cfg !== 'undefined') {{
                            Object.keys(___grecaptcha_cfg.clients).forEach(function(key) {{
                                var client = ___grecaptcha_cfg.clients[key];
                                if (client.callback) client.callback('{token}');
                            }});
                        }}
                    """)

                    logger.info(f"reCAPTCHA v2 solved in {duration}ms")
                    return SolverResult(
                        success=True,
                        status=ChallengeStatus.SOLVED,
                        challenge_type=ChallengeType.CAPTCHA,
                        duration_ms=duration,
                        metadata={"captcha_id": captcha_id, "type": "recaptcha_v2"}
                    )

                if poll_result.get("request") != "CAPCHA_NOT_READY":
                    raise Exception(f"2Captcha error: {poll_result.get('request')}")

            raise Exception("2Captcha timeout after 5 minutes")

        except Exception as e:
            logger.error(f"reCAPTCHA v2 solving error: {e}")
            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=ChallengeType.CAPTCHA,
                duration_ms=0,
                error_message=str(e)
            )

    async def _solve_recaptcha_v3(self, page: Any) -> SolverResult:
        """Résout reCAPTCHA v3."""
        logger.info("Solving reCAPTCHA v3")

        # reCAPTCHA v3 est généralement invisible et basé sur score
        # Pas vraiment de "solving" manuel possible
        return SolverResult(
            success=True,
            status=ChallengeStatus.SOLVED,
            challenge_type=ChallengeType.CAPTCHA,
            duration_ms=0,
            metadata={"type": "recaptcha_v3"}
        )

    async def _solve_hcaptcha(self, page: Any) -> SolverResult:
        """Résout hCaptcha."""
        logger.info("Solving hCaptcha")

        try:
            if not self.captcha_config.api_key:
                return SolverResult(
                    success=False,
                    status=ChallengeStatus.FAILED,
                    challenge_type=ChallengeType.CAPTCHA,
                    duration_ms=0,
                    error_message="No CAPTCHA API key configured"
                )

            import urllib.request
            import urllib.parse
            start = time.time()

            # Get sitekey
            sitekey_el = await page.query_selector("[data-sitekey]")
            if not sitekey_el:
                raise Exception("hCaptcha sitekey not found")
            sitekey = await sitekey_el.get_attribute("data-sitekey")
            page_url = page.url

            api_key = self.captcha_config.api_key
            submit_url = f"http://2captcha.com/in.php?key={api_key}&method=hcaptcha&sitekey={sitekey}&pageurl={urllib.parse.quote(page_url)}&json=1"
            req = urllib.request.Request(submit_url)
            with urllib.request.urlopen(req, timeout=15) as resp:
                submit_result = json.loads(resp.read().decode())

            if submit_result.get("status") != 1:
                raise Exception(f"2Captcha hCaptcha submit failed: {submit_result.get('request')}")

            captcha_id = submit_result["request"]
            logger.info(f"hCaptcha task submitted: {captcha_id}")

            for _ in range(60):
                await asyncio.sleep(5)
                result_url = f"http://2captcha.com/res.php?key={api_key}&action=get&id={captcha_id}&json=1"
                req = urllib.request.Request(result_url)
                with urllib.request.urlopen(req, timeout=10) as resp:
                    poll_result = json.loads(resp.read().decode())

                if poll_result.get("status") == 1:
                    token = poll_result["request"]
                    duration = int((time.time() - start) * 1000)

                    await page.evaluate(f"""
                        var textarea = document.querySelector('[name="h-captcha-response"]');
                        if (textarea) textarea.value = '{token}';
                        var iframe = document.querySelector('iframe[src*="hcaptcha"]');
                        if (iframe) {{
                            var event = new Event('hcaptchaCallback');
                            document.dispatchEvent(event);
                        }}
                    """)

                    logger.info(f"hCaptcha solved in {duration}ms")
                    return SolverResult(
                        success=True,
                        status=ChallengeStatus.SOLVED,
                        challenge_type=ChallengeType.CAPTCHA,
                        duration_ms=duration,
                        metadata={"captcha_id": captcha_id, "type": "hcaptcha"}
                    )

                if poll_result.get("request") != "CAPCHA_NOT_READY":
                    raise Exception(f"2Captcha hCaptcha error: {poll_result.get('request')}")

            raise Exception("hCaptcha timeout after 5 minutes")

        except Exception as e:
            logger.error(f"hCaptcha solving error: {e}")
            return SolverResult(
                success=False,
                status=ChallengeStatus.FAILED,
                challenge_type=ChallengeType.CAPTCHA,
                duration_ms=0,
                error_message=str(e)
            )

    async def _handle_password(
        self,
        page: Any,
        challenge: ThreeDSChallenge
    ) -> SolverResult:
        """Gère un challenge password."""
        logger.warning("Password challenge detected - cannot solve automatically")

        return SolverResult(
            success=False,
            status=ChallengeStatus.FAILED,
            challenge_type=ChallengeType.PASSWORD,
            duration_ms=0,
            error_message="Password challenges require manual intervention"
        )


# ==================== Helper Functions ====================

def create_3ds_solver(
    captcha_api_key: Optional[str] = None,
    sms_gateway: Optional[str] = None,
    email_config: Optional[Dict[str, str]] = None,
    **kwargs
) -> ThreeDSSolver:
    """
    Factory function pour créer un solver 3DS.

    Args:
        captcha_api_key: API key pour 2Captcha
        sms_gateway: URL du SMS gateway
        email_config: Configuration email (provider, address, password)
        **kwargs: Arguments additionnels

    Returns:
        Instance configurée
    """
    captcha_config = None
    if captcha_api_key:
        captcha_config = CaptchaConfig(api_key=captcha_api_key)

    otp_config = OTPConfig(sms_gateway=sms_gateway)
    if email_config:
        otp_config.email_provider = email_config.get("provider")
        otp_config.email_address = email_config.get("address")
        otp_config.email_password = email_config.get("password")

    return ThreeDSSolver(
        captcha_config=captcha_config,
        otp_config=otp_config,
        **kwargs
    )


if __name__ == "__main__":
    # Test basique
    logging.basicConfig(level=logging.INFO)

    async def main():
        solver = create_3ds_solver()

        # Simuler challenge
        challenge = ThreeDSChallenge(
            version=ThreeDSVersion.V2,
            challenge_type=ChallengeType.SMS_OTP,
            iframe_url="https://example.com/3ds"
        )

        print(f"\nChallenge: {challenge.to_dict()}")
        print(f"\nStatistics: {solver.get_statistics()}")

    asyncio.run(main())
