"""
addon-card-checker - Core Module
================================
Payment card testing and validation system.

This is the CORE module (mandatory). All other card-checker modules depend on this.

Features:
- Card import (CSV, JSON, TXT)
- Card validation (Luhn algorithm)
- Automatic profile generation
- Sequential and parallel testing
- Error detection (50+ codes)
- Screenshots and structured logs
- Dashboard integration
- REST API
- 3D Secure detection & handling
"""

import os
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List, Callable

# ✅ SECURITY: Import log masking for sensitive data protection
from .log_masking import setup_all_card_checker_loggers

# ✅ NOUVEAU: Import Config Manager V2 (Point 5)
try:
    from .config_manager_v2 import ConfigManagerV2, get_config as get_config_v2, save_config as save_config_v2
    CONFIG_V2_AVAILABLE = True
except ImportError:
    CONFIG_V2_AVAILABLE = False
    ConfigManagerV2 = None

# Import 3DS module
try:
    from ..addon_card_checker_3ds import (
        ThreeDSDetector,
        ExemptionHandler,
        ThreeDSStats,
        ThreeDSInfo,
        ThreeDSVersion,
        ChallengeType,
        ThreeDSResult,
        detector as threeds_detector,
        exemption_handler as threeds_exemption_handler,
        stats as threeds_stats
    )
    THREEDS_AVAILABLE = True
except ImportError:
    # Fallback: try relative import with different path
    try:
        import importlib.util
        _threeds_path = Path(__file__).parent.parent / "addon-card-checker-3ds" / "__init__.py"
        if _threeds_path.exists():
            spec = importlib.util.spec_from_file_location("addon_card_checker_3ds", _threeds_path)
            _threeds_module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(_threeds_module)
            ThreeDSDetector = _threeds_module.ThreeDSDetector
            ExemptionHandler = _threeds_module.ExemptionHandler
            ThreeDSStats = _threeds_module.ThreeDSStats
            ThreeDSInfo = _threeds_module.ThreeDSInfo
            ThreeDSVersion = _threeds_module.ThreeDSVersion
            ChallengeType = _threeds_module.ChallengeType
            ThreeDSResult = _threeds_module.ThreeDSResult
            threeds_detector = _threeds_module.detector
            threeds_exemption_handler = _threeds_module.exemption_handler
            threeds_stats = _threeds_module.stats
            THREEDS_AVAILABLE = True
        else:
            THREEDS_AVAILABLE = False
    except Exception:
        THREEDS_AVAILABLE = False

# Module info
__version__ = "1.0.0"
__author__ = "SwiftFox Team"

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]

# Logger
logger = setup_logger("addon-card-checker")

# ✅ SECURITY: Activate log masking immediately after logger setup
setup_all_card_checker_loggers()
logger.info("Sensitive data masking activated for card-checker")

# ========== ADVANCED MODULES DYNAMIC IMPORT ==========

# Data Quality Module (Phase 22)
DATA_QUALITY_AVAILABLE = False
DataQualityManager = None
try:
    from .data_quality import DataQualityManager
    DATA_QUALITY_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# AVS Manager Module (Phase 18)
AVS_AVAILABLE = False
AVSManager = None
Address = None
try:
    from .avs_manager import AVSManager, Address
    AVS_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Config Center Module (Phase 47)
CONFIG_CENTER_AVAILABLE = False
ConfigCenter = None
try:
    from .config_center import ConfigCenter
    CONFIG_CENTER_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Analysis Center Module (Phase 48)
ANALYSIS_CENTER_AVAILABLE = False
AnalysisCenter = None
try:
    from .analysis_center import AnalysisCenter
    ANALYSIS_CENTER_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Corporate Cards Module (Phase 25)
CORPORATE_AVAILABLE = False
CorporateCardManager = None
CorporateBINDetector = None
CardCategory = None
CorporateInfo = None
try:
    from .corporate_cards import CorporateCardManager, CorporateBINDetector, CardCategory, CorporateInfo
    CORPORATE_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# ML Features Module (Phase 14)
ML_AVAILABLE = False
MLManager = None
SimplePredictor = None
ErrorNLPAnalyzer = None
AnomalyDetector = None
AutoTuner = None
try:
    from .ml_features import MLManager, SimplePredictor, ErrorNLPAnalyzer, AnomalyDetector, AutoTuner
    ML_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Advanced Features Module (Phase 9)
ADVANCED_FEATURES_AVAILABLE = False
BINInfo = None
BINChecker = None
SmartTester = None
CardCategorizer = None
BulkOperations = None
AdvancedFeaturesManager = None
try:
    from .advanced_features import (
        BINInfo,
        BINChecker,
        SmartTester,
        CardCategorizer,
        BulkOperations,
        AdvancedFeaturesManager
    )
    ADVANCED_FEATURES_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Auth Mode Module (Phase 16)
AUTH_MODE_AVAILABLE = False
AuthModeManager = None
AuthSitesDatabase = None
AuthType = None
AuthSite = None
AuthResult = None
try:
    from .auth_mode import AuthModeManager, AuthSitesDatabase, AuthType, AuthSite, AuthResult
    AUTH_MODE_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Integrations Module (Phase 7)
INTEGRATIONS_AVAILABLE = False
IntegrationManager = None
QueueIntegration = None
OrchestrationIntegration = None
ProxyIntegration = None
NotificationsIntegration = None
ReportingIntegration = None
try:
    from .integrations import (
        IntegrationManager,
        QueueIntegration,
        OrchestrationIntegration,
        ProxyIntegration,
        NotificationsIntegration,
        ReportingIntegration
    )
    INTEGRATIONS_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Security Module (Phase 8)
SECURITY_AVAILABLE = False
SecurityManager = None
CardEncryption = None
CardMasking = None
SecureCardStorage = None
DataPurge = None
SecureExport = None
AuditLogger = None
RateLimiter = None
RetryHandler = None
ErrorRateMonitor = None
ComplianceManager = None
try:
    from .security import (
        SecurityManager, CardEncryption, CardMasking, SecureCardStorage,
        DataPurge, SecureExport, AuditLogger, RateLimiter, RetryHandler,
        ErrorRateMonitor, ComplianceManager
    )
    SECURITY_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Extended Features Module (Phase 13)
EXTENDED_FEATURES_AVAILABLE = False
ExtendedFeaturesManager = None
BINDatabase = None
CardLimitsManager = None
CardRotation = None
SiteAnalyzer = None
WebhookManager = None
Scheduler = None
CardLevel = None
ExtendedBINInfo = None
try:
    from .extended_features import (
        ExtendedFeaturesManager,
        BINDatabase,
        CardLimitsManager,
        CardRotation,
        SiteAnalyzer,
        WebhookManager,
        Scheduler,
        CardLevel,
        ExtendedBINInfo
    )
    EXTENDED_FEATURES_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# 3DS Advanced Module (Phase 17)
THREEDS_ADVANCED_AVAILABLE = False
ThreeDSAdvancedManager = None
ThreeDSDetectorAdv = None
BIN3DSDatabase = None
try:
    from .threeds_advanced import (
        ThreeDSAdvancedManager,
        ThreeDSDetector as ThreeDSDetectorAdv,
        BIN3DSDatabase,
        ThreeDSVersion as ThreeDSVersionAdv,
        ThreeDSFlow,
        ThreeDSProvider,
        ThreeDSDetection,
        BIN3DSProfile,
        SCAExemption
    )
    THREEDS_ADVANCED_AVAILABLE = True
except (ImportError, ModuleNotFoundError) as e:
    logger.warning(f"Module import failed: {e}")
# Paths
ADDON_DIR = Path(__file__).parent
DATA_DIR = ADDON_DIR.parent.parent / "data"
STATIC_DIR = ADDON_DIR / "static"
TEMPLATES_DIR = ADDON_DIR / "templates"

# Config file
CONFIG_FILE = DATA_DIR / "addon_card_checker_config.json"

# Default config
DEFAULT_CONFIG = {
    "parallel_enabled": True,
    "max_workers": 3,
    "auto_generate_profiles": True,
    "profile_strategy": "realistic",
    "screenshot_on_error": True,
    "screenshot_on_success": False,
    "screenshot_dir": "screenshots/card_checker",
    "log_level": "INFO",
    "cooldown_between_tests_ms": 1000,
    "timeout_per_test_ms": 60000,
    "retry_on_error": True,
    "max_retries": 2,
    "save_results_realtime": True,
    # Optional modules - set to False to disable loading
    "modules": {
        "integrations": False,      # Phase 7 - Queue, Orchestration, Proxy, Notifications, Reporting
        "security": False,          # Phase 8 - Encryption, Masking, Audit, Rate limiting
        "bin_checker": True,        # Phase 9.1 - BIN lookup, country/bank detection
        "threeds_handler": False,   # Phase 9.2 - 3D Secure detection
        "smart_tester": True,       # Phase 9.3 - Smart prioritization, patterns
        "categorizer": True,        # Phase 9.4 - Auto-categorization (live/dead/partial)
        "bulk_operations": True,    # Phase 9.5 - Bulk import/export/cleanup
        "advanced_features": True,  # Phase 9 - All advanced features (consolidated)
        "extended_features": False, # Phase 13 - Extended features (BIN DB, site analysis, webhooks)
        "auth_mode": False,         # Phase 16 - Auth Only & Zero-Dollar Auth
        "threeds_advanced": False,  # Phase 17 - 3D Secure Advanced
        "cooldown": True,           # Cooldown & Rate Limiting
        "balance": True,            # Balance Discovery
        "data_quality": True,       # Phase 22 - Déduplication & Data Quality
        "avs": True,                # Phase 18 - AVS & Address Management
        "config_center": True,      # Phase 47 - Configuration Center
        "analysis_center": True,    # Phase 48 - Analysis Center
        "corporate": True,          # Phase 25 - Corporate Cards
        "ml": True                  # Phase 14 - ML Features
    },
    # Cooldown configuration
    "cooldown_config": {
        "default_cooldown_ms": 5000,
        "cooldown_after_success_ms": 3000,
        "cooldown_after_fail_ms": 10000,
        "cooldown_after_block_ms": 30000
    },
    # Balance discovery configuration
    "balance_config": {
        "enabled": True,
        "method": "binary_search",
        "min_amount": 0.01,
        "max_amount": 10000.0,
        "precision": 0.01,
        "max_attempts": 20
    },
    # Data Quality configuration (Phase 22)
    "data_quality_config": {
        "validate_on_import": True,
        "skip_duplicates": True,
        "skip_expired": True,
        "quality_threshold": 70
    },
    # AVS configuration (Phase 18)
    "avs_config": {
        "enabled": True,
        "require_full_match": False,
        "match_bin_country": True,
        "generate_matching_address": True
    },
    # Config Center configuration (Phase 47)
    "config_center_config": {
        "auto_save": True,
        "current_preset": "standard"
    },
    # Analysis Center configuration (Phase 48)
    "analysis_config": {
        "cache_ttl_seconds": 60,
        "trend_days": 7
    },
    # Corporate Cards configuration (Phase 25)
    "corporate_config": {
        "detect_on_import": True,
        "auto_categorize": True,
        "store_company_info": True
    },
    # ML Features configuration (Phase 14)
    "ml_config": {
        "auto_train": True,
        "min_samples_for_training": 50,
        "anomaly_detection_enabled": True,
        "auto_tuning_enabled": True
    },
    # Advanced Features configuration (Phase 9)
    "advanced_features_config": {
        "bin_api_enabled": True,  # Enabled by default for BIN enrichment
        "bin_api_url": "https://lookup.binlist.net/",
        "bin_api_fallback_url": "https://api.freebinchecker.com/bin/",  # Fallback API
        "bin_api_key": "",
        "bin_auto_enrich": True,  # Auto-enrich BINs on card import
        "smart_testing_enabled": True,
        "min_tests_for_category": 3,
        "bulk_batch_size": 1000,
        "txt_separator": "|"
    }
}


# ========== 3D SECURE FUNCTIONS ==========

def check_3ds(card: Dict[str, Any], site_config: Optional[Dict[str, Any]] = None, 
              page_content: str = "", page_url: str = "", html: str = "") -> Dict[str, Any]:
    """
    Check 3D Secure requirements for a card/transaction.
    
    Args:
        card: Card data dict (must have 'number' or 'bin')
        site_config: Optional site configuration
        page_content: Visible page text (for detection)
        page_url: Current page URL
        html: Raw HTML content
    
    Returns:
        Dict with 3DS detection results
    """
    if not THREEDS_AVAILABLE:
        return {
            "available": False,
            "error": "3DS module not available"
        }
    
    # Detect 3DS from page content
    info = threeds_detector.detect(page_content, page_url, html)
    
    # Get BIN from card
    card_number = card.get("number", "")
    bin_prefix = card.get("bin", card_number[:6] if len(card_number) >= 6 else "")
    
    # Build result
    result = {
        "available": True,
        "detected": info.detected,
        "version": info.version.value if info.version else "unknown",
        "is_frictionless": info.is_frictionless,
        "challenge_type": info.challenge_type.value if info.challenge_type else None,
        "provider": info.provider,
        "result": info.result.value if info.result else None,
        "iframe_url": info.iframe_url,
        "exemption_applied": info.exemption_applied,
        "eci": info.eci,
        "cavv": info.cavv,
        "bin": bin_prefix
    }
    
    return result


def get_3ds_stats(bin_prefix: Optional[str] = None) -> Dict[str, Any]:
    """
    Get 3DS statistics for a BIN or all BINs.
    
    Args:
        bin_prefix: Optional BIN to filter (6 digits)
    
    Returns:
        Dict with statistics
    """
    if not THREEDS_AVAILABLE:
        return {"available": False, "error": "3DS module not available"}
    
    stats = threeds_stats.get_stats(bin_prefix)
    
    if bin_prefix:
        return {
            "available": True,
            "bin": bin_prefix,
            "stats": stats,
            "3ds_rate": threeds_stats.get_3ds_rate(bin_prefix),
            "frictionless_rate": threeds_stats.get_frictionless_rate(bin_prefix)
        }
    
    # Aggregate stats for all BINs
    total = 0
    requires_3ds = 0
    frictionless = 0
    challenge = 0
    success = 0
    failed = 0
    versions = {}
    challenge_types = {}
    
    for bin_stats in stats.values():
        total += bin_stats.get("total", 0)
        requires_3ds += bin_stats.get("requires_3ds", 0)
        frictionless += bin_stats.get("frictionless", 0)
        challenge += bin_stats.get("challenge", 0)
        success += bin_stats.get("success", 0)
        failed += bin_stats.get("failed", 0)
        
        for v, count in bin_stats.get("versions", {}).items():
            versions[v] = versions.get(v, 0) + count
        for ct, count in bin_stats.get("challenge_types", {}).items():
            challenge_types[ct] = challenge_types.get(ct, 0) + count
    
    return {
        "available": True,
        "total_bins": len(stats),
        "aggregate": {
            "total": total,
            "requires_3ds": requires_3ds,
            "frictionless": frictionless,
            "challenge": challenge,
            "success": success,
            "failed": failed,
            "3ds_rate": (requires_3ds / total * 100) if total > 0 else 0,
            "frictionless_rate": (frictionless / requires_3ds * 100) if requires_3ds > 0 else 0
        },
        "versions": versions,
        "challenge_types": challenge_types,
        "by_bin": stats
    }


def record_3ds_result(bin_prefix: str, info: Any, result: Any) -> bool:
    """
    Record a 3DS test result for statistics.
    
    Args:
        bin_prefix: Card BIN (6 digits)
        info: ThreeDSInfo object or dict
        result: ThreeDSResult enum or string
    
    Returns:
        True if recorded successfully
    """
    if not THREEDS_AVAILABLE:
        return False
    
    try:
        # Convert dict to ThreeDSInfo if needed
        if isinstance(info, dict):
            threeds_info = ThreeDSInfo(
                detected=info.get("detected", False),
                version=ThreeDSVersion(info.get("version", "unknown")),
                is_frictionless=info.get("is_frictionless", False),
                challenge_type=ChallengeType(info.get("challenge_type")) if info.get("challenge_type") else None,
                provider=info.get("provider", "")
            )
        else:
            threeds_info = info
        
        # Convert string to ThreeDSResult if needed
        if isinstance(result, str):
            threeds_result = ThreeDSResult(result)
        else:
            threeds_result = result
        
        threeds_stats.record(bin_prefix, threeds_info, threeds_result)
        return True
    except Exception as e:
        logger.warning(f"Failed to record 3DS result: {e}")
        return False


def get_eligible_exemptions(amount: float, currency: str = "EUR", 
                            is_recurring: bool = False, is_corporate: bool = False,
                            merchant_tra_enabled: bool = False, is_trusted: bool = False) -> Dict[str, Any]:
    """
    Get eligible SCA exemptions for a transaction.
    
    Args:
        amount: Transaction amount
        currency: Currency code (EUR, GBP, USD, etc.)
        is_recurring: Is this a recurring transaction?
        is_corporate: Is this a corporate card?
        merchant_tra_enabled: Does merchant have TRA exemption?
        is_trusted: Is the merchant a trusted beneficiary?
    
    Returns:
        Dict with eligible exemptions and recommendation
    """
    if not THREEDS_AVAILABLE:
        return {"available": False, "error": "3DS module not available"}
    
    eligible = threeds_exemption_handler.check_eligible_exemptions(
        amount=amount,
        currency=currency,
        is_recurring=is_recurring,
        is_corporate=is_corporate,
        merchant_tra_enabled=merchant_tra_enabled,
        is_trusted=is_trusted
    )
    
    recommended = threeds_exemption_handler.recommend_exemption(amount, currency, eligible)
    
    return {
        "available": True,
        "eligible": [e.value for e in eligible],
        "recommended": recommended.value,
        "amount": amount,
        "currency": currency,
        "thresholds": ExemptionHandler.LOW_VALUE_THRESHOLDS
    }


def analyze_page_for_3ds(page_content: str, page_url: str = "", html: str = "") -> Dict[str, Any]:
    """
    Analyze a page to detect 3DS requirements.
    
    Args:
        page_content: Visible text content
        page_url: Current URL
        html: Raw HTML
    
    Returns:
        Dict with analysis results
    """
    if not THREEDS_AVAILABLE:
        return {"available": False, "error": "3DS module not available"}
    
    info = threeds_detector.detect(page_content, page_url, html)
    
    return {
        "available": True,
        "detected": info.detected,
        "version": info.version.value,
        "version_name": _get_version_name(info.version),
        "is_frictionless": info.is_frictionless,
        "challenge_type": info.challenge_type.value if info.challenge_type else None,
        "challenge_description": _get_challenge_description(info.challenge_type) if info.challenge_type else None,
        "provider": info.provider,
        "provider_name": _get_provider_name(info.provider),
        "result": info.result.value if info.result else None,
        "iframe_url": info.iframe_url,
        "analysis": {
            "has_3ds_form": "3d" in page_content.lower() or "secure" in page_content.lower(),
            "has_otp_field": "otp" in page_content.lower() or "code" in page_content.lower(),
            "has_iframe": bool(info.iframe_url)
        }
    }


def _get_version_name(version) -> str:
    """Get human-readable version name."""
    if not THREEDS_AVAILABLE:
        return "Unknown"
    names = {
        ThreeDSVersion.V1_0: "3D Secure 1.0 (Legacy)",
        ThreeDSVersion.V2_0: "3D Secure 2.0",
        ThreeDSVersion.V2_1: "3D Secure 2.1",
        ThreeDSVersion.V2_2: "3D Secure 2.2 (Latest)",
        ThreeDSVersion.UNKNOWN: "Unknown Version"
    }
    return names.get(version, "Unknown")


def _get_challenge_description(challenge_type) -> str:
    """Get challenge type description."""
    if not THREEDS_AVAILABLE:
        return "Unknown"
    descriptions = {
        ChallengeType.OTP_SMS: "SMS One-Time Password",
        ChallengeType.OTP_EMAIL: "Email One-Time Password",
        ChallengeType.OTP_APP: "Banking App OTP",
        ChallengeType.BIOMETRIC: "Biometric (Fingerprint/Face)",
        ChallengeType.PASSWORD: "Password/PIN",
        ChallengeType.PUSH_NOTIFICATION: "Push Notification",
        ChallengeType.DECOUPLED: "Decoupled Authentication",
        ChallengeType.UNKNOWN: "Unknown Challenge Type"
    }
    return descriptions.get(challenge_type, "Unknown")


def _get_provider_name(provider: str) -> str:
    """Get provider display name."""
    names = {
        "verified_by_visa": "Verified by Visa",
        "mastercard_secure": "Mastercard SecureCode",
        "amex_safekey": "American Express SafeKey",
        "discover_protectbuy": "Discover ProtectBuy",
        "jcb_jsecure": "JCB J/Secure"
    }
    return names.get(provider, provider.replace("_", " ").title() if provider else "Unknown")


def get_config() -> Dict[str, Any]:
    """
    Load addon configuration.

    ✅ NOUVEAU (Point 5): Uses Config Manager V2 with presets if available.
    Automatically detects preset from environment variable CARD_CHECKER_PRESET.

    Presets available:
    - production (default): Full features, security enabled
    - development: Debug mode, minimal modules
    - testing: CI/CD mode, simulation enabled
    """
    # ✅ NOUVEAU: Utiliser Config Manager V2 si disponible
    if CONFIG_V2_AVAILABLE:
        # Déterminer le preset depuis ENV ou default à production
        preset = os.environ.get("CARD_CHECKER_PRESET", "production")
        try:
            logger.info(f"Loading config with preset: {preset}")
            return get_config_v2(preset)
        except Exception as e:
            logger.warning(f"Config V2 failed: {e}, falling back to legacy")

    # Fallback: ancien système (legacy)
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # Merge with defaults
                return {**DEFAULT_CONFIG, **config}
        except Exception as e:
            logger.warning(f"Failed to load config: {e}, using defaults")
    return DEFAULT_CONFIG.copy()


def save_config(config: Dict[str, Any]) -> bool:
    """
    Save addon configuration.

    ✅ NOUVEAU (Point 5): Uses Config Manager V2 if available.
    """
    # ✅ NOUVEAU: Utiliser Config Manager V2 si disponible
    if CONFIG_V2_AVAILABLE:
        try:
            return save_config_v2(config)
        except Exception as e:
            logger.warning(f"Config V2 save failed: {e}, falling back to legacy")

    # Fallback: ancien système (legacy)
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Failed to save config: {e}")
        return False


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("Card Checker: registering hooks")
    # Cet addon n'a pas de hooks checkout à enregistrer
    # Il expose des APIs via blueprint pour le dashboard
    pass


def register_flask(app, socketio=None):
    """
    Register the addon with Flask app.

    Args:
        app: Flask app instance
        socketio: SocketIO instance (optional)

    Returns:
        dict: Registration info
    """

    # Flask mode - full initialization

    # NEW: Use modular blueprint architecture
    from .api import register_api_blueprints
    # from .import_api import bp as import_api_bp  # Temporairement désactivé - endpoints dans cards_bp
    from .card_manager import CardManager
    from .profile_generator import ProfileGenerator
    from .test_runner import TestRunner
    from .result_tracker import ResultTracker
    from .error_detector import ErrorDetector
    from .screenshot_manager import ScreenshotManager
    from .log_manager import LogManager
    
    # Initialize config
    config = get_config()
    modules_config = config.get("modules", {})
    
    # Set up logging with file rotation
    log_level = getattr(logging, config.get("log_level", "INFO"))
    logger.setLevel(log_level)

    log_dir = DATA_DIR / "logs" / "card_checker"
    log_dir.mkdir(parents=True, exist_ok=True)
    from logging.handlers import RotatingFileHandler
    file_handler = RotatingFileHandler(
        log_dir / "card_checker.log",
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))
    # Apply to all card-checker loggers
    cc_root = logging.getLogger("addon-card-checker")
    cc_root.setLevel(log_level)
    if not any(isinstance(h, RotatingFileHandler) for h in cc_root.handlers):
        cc_root.addHandler(file_handler)
    
    # Initialize CORE managers (always loaded)
    card_manager = CardManager(DATA_DIR)
    profile_generator = ProfileGenerator(DATA_DIR, config)
    error_detector = ErrorDetector()
    screenshot_manager = ScreenshotManager(DATA_DIR / config.get("screenshot_dir", "screenshots/card_checker"))
    log_manager = LogManager(DATA_DIR / "logs" / "card_checker")
    result_tracker = ResultTracker(DATA_DIR, socketio)
    test_runner = TestRunner(
        card_manager=card_manager,
        profile_generator=profile_generator,
        result_tracker=result_tracker,
        error_detector=error_detector,
        screenshot_manager=screenshot_manager,
        log_manager=log_manager,
        config=config,
        socketio=socketio
    )
    
    # Store core managers in app context
    if app and not hasattr(app, 'extensions'):
        app.extensions = {}
    
    if app:
        app.extensions['card_checker'] = {
            'card_manager': card_manager,
            'profile_generator': profile_generator,
            'test_runner': test_runner,
            'result_tracker': result_tracker,
            'error_detector': error_detector,
            'screenshot_manager': screenshot_manager,
            'log_manager': log_manager,
            'config': config,
            'loaded_modules': []
        }
        
        ext = app.extensions['card_checker']
    else:
        ext = {
            'card_manager': card_manager,
            'profile_generator': profile_generator,
            'test_runner': test_runner,
            'result_tracker': result_tracker,
            'error_detector': error_detector,
            'screenshot_manager': screenshot_manager,
            'log_manager': log_manager,
            'config': config,
            'loaded_modules': []
        }
    
    # ========== OPTIONAL MODULES (loaded conditionally) ==========
    
    # Phase 7: Integrations module
    if modules_config.get("integrations", True) and INTEGRATIONS_AVAILABLE:
        try:
            ext['integrations_manager'] = IntegrationManager(DATA_DIR, config.get("integrations_config", {}))
            ext['loaded_modules'].append('integrations')
            logger.info("  ├─ Module 'integrations' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'integrations' failed to load: {e}")
    
    # Phase 8: Security module
    if modules_config.get("security", True):
        try:
            from .security import SecurityManager
            ext['security_manager'] = SecurityManager(DATA_DIR, config.get("security_config", {}))
            ext['loaded_modules'].append('security')
            logger.info("  ├─ Module 'security' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'security' failed to load: {e}")
    
    # Phase 9.1: BIN Checker
    if modules_config.get("bin_checker", False):
        try:
            from .advanced_features import BINChecker
            ext['bin_checker'] = BINChecker(DATA_DIR, config.get("bin_config", {}))
            ext['loaded_modules'].append('bin_checker')
            logger.info("  ├─ Module 'bin_checker' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'bin_checker' failed to load: {e}")
    
    # Phase 9.2: 3D Secure Handler (using addon-card-checker-3ds)
    if THREEDS_AVAILABLE:
        ext['threeds'] = {
            'detector': threeds_detector,
            'exemption_handler': threeds_exemption_handler,
            'stats': threeds_stats,
            'check_3ds': check_3ds,
            'get_stats': get_3ds_stats,
            'record_result': record_3ds_result,
            'get_exemptions': get_eligible_exemptions,
            'analyze_page': analyze_page_for_3ds
        }
        ext['loaded_modules'].append('threeds')
        logger.info("  ├─ Module 'threeds' (addon-card-checker-3ds) loaded")
    elif modules_config.get("threeds_handler", False):
        # Fallback to old internal handler if available
        try:
            from .advanced_features import ThreeDSHandler
            ext['threeds_handler'] = ThreeDSHandler(DATA_DIR)
            ext['loaded_modules'].append('threeds_handler')
            logger.info("  ├─ Module 'threeds_handler' (legacy) loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'threeds_handler' failed to load: {e}")
    
    # Phase 9.3: Smart Tester
    if modules_config.get("smart_tester", False):
        try:
            from .advanced_features import SmartTester
            ext['smart_tester'] = SmartTester(DATA_DIR, config.get("smart_config", {}))
            ext['loaded_modules'].append('smart_tester')
            logger.info("  ├─ Module 'smart_tester' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'smart_tester' failed to load: {e}")
    
    # Phase 9.4: Card Categorizer
    if modules_config.get("categorizer", False):
        try:
            from .advanced_features import CardCategorizer
            ext['categorizer'] = CardCategorizer(config.get("min_tests_for_category", 3))
            ext['loaded_modules'].append('categorizer')
            logger.info("  ├─ Module 'categorizer' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'categorizer' failed to load: {e}")
    
    # Phase 9.5: Bulk Operations
    if modules_config.get("bulk_operations", False):
        try:
            from .advanced_features import BulkOperations
            ext['bulk_operations'] = BulkOperations(DATA_DIR, config.get("bulk_config", {}))
            ext['loaded_modules'].append('bulk_operations')
            logger.info("  ├─ Module 'bulk_operations' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'bulk_operations' failed to load: {e}")
    
    # Phase 9: Advanced Features Manager (consolidated)
    if modules_config.get("advanced_features", False) and ADVANCED_FEATURES_AVAILABLE:
        try:
            adv_config = config.get("advanced_features_config", {})
            ext['advanced_features_manager'] = AdvancedFeaturesManager(DATA_DIR, adv_config)
            # Also expose individual components if not already loaded
            if 'bin_checker' not in ext:
                ext['bin_checker'] = ext['advanced_features_manager'].bin_checker
            if 'smart_tester' not in ext:
                ext['smart_tester'] = ext['advanced_features_manager'].smart_tester
            if 'categorizer' not in ext:
                ext['categorizer'] = ext['advanced_features_manager'].categorizer
            if 'bulk_operations' not in ext:
                ext['bulk_operations'] = ext['advanced_features_manager'].bulk_ops
            ext['loaded_modules'].append('advanced_features')
            logger.info("  ├─ Module 'advanced_features' (consolidated) loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'advanced_features' failed to load: {e}")
    
    # Phase 13: Extended Features
    if modules_config.get("extended_features", False):
        try:
            from .extended_features import ExtendedFeaturesManager
            ext['extended_features'] = ExtendedFeaturesManager(DATA_DIR, config.get("extended_config", {}))
            ext['loaded_modules'].append('extended_features')
            logger.info("  ├─ Module 'extended_features' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'extended_features' failed to load: {e}")
    
    # Phase 16: Auth Mode
    if modules_config.get("auth_mode", False):
        try:
            from .auth_mode import AuthModeManager
            ext['auth_mode'] = AuthModeManager(DATA_DIR, config.get("auth_config", {}))
            ext['loaded_modules'].append('auth_mode')
            logger.info("  ├─ Module 'auth_mode' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'auth_mode' failed to load: {e}")
    
    # Phase 17: 3DS Advanced
    if modules_config.get("threeds_advanced", False):
        try:
            from .threeds_advanced import ThreeDSAdvancedManager
            ext['threeds_advanced'] = ThreeDSAdvancedManager(DATA_DIR, config.get("threeds_config", {}))
            ext['loaded_modules'].append('threeds_advanced')
            logger.info("  ├─ Module 'threeds_advanced' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'threeds_advanced' failed to load: {e}")
    
    # Cooldown Module (Rate Limiting)
    if modules_config.get("cooldown", True):
        try:
            import importlib.util
            cooldown_path = ADDON_DIR.parent / "addon-card-checker-cooldown" / "__init__.py"
            if cooldown_path.exists():
                spec = importlib.util.spec_from_file_location("addon_card_checker_cooldown", cooldown_path)
                cooldown_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(cooldown_module)
                
                ext['cooldown_manager'] = cooldown_module.cooldown_manager
                ext['rate_limiter'] = cooldown_module.rate_limiter
                ext['velocity_detector'] = cooldown_module.velocity_detector
                ext['loaded_modules'].append('cooldown')
                logger.info("  ├─ Module 'cooldown' loaded")
            else:
                logger.warning("  ├─ Module 'cooldown' not found")
        except Exception as e:
            logger.warning(f"  ├─ Module 'cooldown' failed to load: {e}")
    
    # Balance Module (Balance Discovery)
    if modules_config.get("balance", True):
        try:
            import importlib.util
            balance_path = ADDON_DIR.parent / "addon-card-checker-balance" / "__init__.py"
            if balance_path.exists():
                spec = importlib.util.spec_from_file_location("addon_card_checker_balance", balance_path)
                balance_module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(balance_module)
                
                ext['balance_manager'] = balance_module.balance_manager
                ext['loaded_modules'].append('balance')
                logger.info("  ├─ Module 'balance' loaded")
            else:
                logger.warning("  ├─ Module 'balance' not found")
        except Exception as e:
            logger.warning(f"  ├─ Module 'balance' failed to load: {e}")
    
    # Phase 22: Data Quality Module
    if modules_config.get("data_quality", True) and DATA_QUALITY_AVAILABLE:
        try:
            ext['data_quality_manager'] = DataQualityManager(
                DATA_DIR, 
                config.get("data_quality_config", {})
            )
            ext['loaded_modules'].append('data_quality')
            logger.info("  ├─ Module 'data_quality' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'data_quality' failed to load: {e}")
    
    # Phase 18: AVS Manager Module
    if modules_config.get("avs", True) and AVS_AVAILABLE:
        try:
            ext['avs_manager'] = AVSManager(
                DATA_DIR,
                config.get("avs_config", {})
            )
            ext['loaded_modules'].append('avs')
            logger.info("  ├─ Module 'avs' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'avs' failed to load: {e}")
    
    # Phase 47: Config Center Module
    if modules_config.get("config_center", True) and CONFIG_CENTER_AVAILABLE:
        try:
            ext['config_center'] = ConfigCenter(DATA_DIR)
            ext['loaded_modules'].append('config_center')
            logger.info("  ├─ Module 'config_center' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'config_center' failed to load: {e}")
    
    # Phase 48: Analysis Center Module
    if modules_config.get("analysis_center", True) and ANALYSIS_CENTER_AVAILABLE:
        try:
            ext['analysis_center'] = AnalysisCenter(DATA_DIR)
            ext['loaded_modules'].append('analysis_center')
            logger.info("  ├─ Module 'analysis_center' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'analysis_center' failed to load: {e}")
    
    # Phase 25: Corporate Cards Module
    if modules_config.get("corporate", True) and CORPORATE_AVAILABLE:
        try:
            ext['corporate_manager'] = CorporateCardManager(DATA_DIR, config.get("corporate_config", {}))
            ext['loaded_modules'].append('corporate')
            logger.info("  ├─ Module 'corporate' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'corporate' failed to load: {e}")
    
    # Phase 14: ML Features Module
    if modules_config.get("ml", True) and ML_AVAILABLE:
        try:
            ext['ml_manager'] = MLManager(DATA_DIR, config.get("ml_config", {}))
            ext['loaded_modules'].append('ml')
            logger.info("  ├─ Module 'ml' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'ml' failed to load: {e}")
    
    # Phase 8: Security Module
    if modules_config.get("security", True) and SECURITY_AVAILABLE:
        try:
            ext['security_manager'] = SecurityManager(DATA_DIR, config.get("security_config", {}))
            ext['loaded_modules'].append('security')
            logger.info("  ├─ Module 'security' loaded")
        except Exception as e:
            logger.warning(f"  ├─ Module 'security' failed to load: {e}")
    
    # Inject managers into test_runner
    if 'cooldown_manager' in ext:
        test_runner.set_cooldown_manager(ext['cooldown_manager'])
    if 'rate_limiter' in ext:
        test_runner.set_rate_limiter(ext['rate_limiter'])
    if 'velocity_detector' in ext:
        test_runner.set_velocity_detector(ext['velocity_detector'])
    if 'balance_manager' in ext:
        test_runner.set_balance_manager(ext['balance_manager'])

    # Register API routes - NEW modular blueprint architecture
    register_api_blueprints(app, ext, socketio)
    logger.info("Card Checker API blueprints registered (modular architecture)")

    # Register import API blueprint for multi-format import
    # app.register_blueprint(import_api_bp)  # Temporairement désactivé - endpoints dans cards_bp
    # logger.info("Card Checker Import API registered")
    
    # Register template folder
    if hasattr(app, 'jinja_loader'):
        # Add templates to search path
        pass
    
    loaded_count = len(ext['loaded_modules'])
    logger.info(f"addon-card-checker v{__version__} registered ({loaded_count} optional modules loaded)")
    
    return {
        "name": "addon-card-checker",
        "version": __version__,
        "status": "active",
        "dashboard_section": "card_checker",
        "api_prefix": "/api/card-checker",
        "loaded_modules": ext['loaded_modules']
    }


def get_dashboard_data() -> Dict[str, Any]:
    """Get data for dashboard display."""
    from .card_manager import CardManager
    from .result_tracker import ResultTracker
    
    card_manager = CardManager(DATA_DIR)
    result_tracker = ResultTracker(DATA_DIR)
    
    cards = card_manager.get_all()
    stats = result_tracker.get_statistics()
    sessions = result_tracker.get_sessions()
    
    return {
        "cards": {
            "total": len(cards),
            "by_status": _count_by_field(cards, "status"),
            "by_type": _count_by_field(cards, "type")
        },
        "stats": stats,
        "sessions": sessions[-10:] if sessions else [],  # Last 10 sessions
        "config": get_config()
    }


def _count_by_field(items: List[Dict], field: str) -> Dict[str, int]:
    """Count items by a specific field value."""
    counts = {}
    for item in items:
        value = item.get(field, "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


# Export main classes for external use
__all__ = [
    'register',
    'get_config',
    'save_config',
    'get_dashboard_data',
    '__version__',
    # 3DS functions
    'THREEDS_AVAILABLE',
    'check_3ds',
    'get_3ds_stats',
    'record_3ds_result',
    'get_eligible_exemptions',
    'analyze_page_for_3ds',
    # Data Quality (Phase 22)
    'DATA_QUALITY_AVAILABLE',
    'DataQualityManager',
    # AVS Manager (Phase 18)
    'AVS_AVAILABLE',
    'AVSManager',
    'Address',
    # Config Center (Phase 47)
    'CONFIG_CENTER_AVAILABLE',
    'ConfigCenter',
    # Analysis Center (Phase 48)
    'ANALYSIS_CENTER_AVAILABLE',
    'AnalysisCenter',
    # Corporate Cards (Phase 25)
    'CORPORATE_AVAILABLE',
    'CorporateCardManager',
    'CorporateBINDetector',
    'CardCategory',
    'CorporateInfo',
    # ML Features (Phase 14)
    'ML_AVAILABLE',
    'MLManager',
    'SimplePredictor',
    'ErrorNLPAnalyzer',
    'AnomalyDetector',
    'AutoTuner',
    # 3DS Advanced (Phase 17)
    'THREEDS_ADVANCED_AVAILABLE',
    'ThreeDSAdvancedManager',
    'ThreeDSDetectorAdv',
    'BIN3DSDatabase',
    'ThreeDSFlow',
    'ThreeDSProvider',
    'ThreeDSDetection',
    'BIN3DSProfile',
    'SCAExemption',
    # Auth Mode (Phase 16)
    'AUTH_MODE_AVAILABLE',
    'AuthModeManager',
    'AuthSitesDatabase',
    'AuthType',
    'AuthSite',
    'AuthResult',
    # Security (Phase 8)
    'SECURITY_AVAILABLE',
    'SecurityManager',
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
    # Extended Features (Phase 13)
    'EXTENDED_FEATURES_AVAILABLE',
    'ExtendedFeaturesManager',
    'BINDatabase',
    'CardLimitsManager',
    'CardRotation',
    'SiteAnalyzer',
    'WebhookManager',
    'Scheduler',
    'CardLevel',
    'ExtendedBINInfo',
    # Advanced Features (Phase 9)
    'ADVANCED_FEATURES_AVAILABLE',
    'BINInfo',
    'BINChecker',
    'SmartTester',
    'CardCategorizer',
    'BulkOperations',
    'AdvancedFeaturesManager',
    # Integrations (Phase 7)
    'INTEGRATIONS_AVAILABLE',
    'IntegrationManager',
    'QueueIntegration',
    'OrchestrationIntegration',
    'ProxyIntegration',
    'NotificationsIntegration',
    'ReportingIntegration'
]
