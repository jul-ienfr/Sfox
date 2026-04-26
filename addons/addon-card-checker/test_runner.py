"""
Test Runner - Execute card tests sequentially or in parallel.
"""

import asyncio
import logging
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict, field
from concurrent.futures import ThreadPoolExecutor, as_completed
from enum import Enum
import threading
import json
import time

try:
    from .constants import SUCCESS_STATUSES, VALID_EXECUTION_MODES, is_success
except ImportError:
    from constants import SUCCESS_STATUSES, VALID_EXECUTION_MODES, is_success

logger = logging.getLogger("addon-card-checker.test_runner")

# ✅ NOUVEAU: Import Real Test Executor (Point 3)
try:
    from .real_test_executor import RealTestExecutor, TestExecutionResult
    REAL_EXECUTOR_AVAILABLE = True
except ImportError:
    REAL_EXECUTOR_AVAILABLE = False
    RealTestExecutor = None
    TestExecutionResult = None


class TestStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    ERROR = "error"
    TIMEOUT = "timeout"
    BLOCKED = "blocked"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class SessionStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class TestResult:
    """Result of a single card test."""
    id: str
    card_id: str
    site_config: str
    site_name: str
    status: str
    error_type: Optional[str] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    error_category: Optional[str] = None
    response_code: Optional[str] = None
    duration_ms: int = 0
    tested_at: str = ""
    screenshot_path: Optional[str] = None
    logs_path: Optional[str] = None
    retry_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.id:
            self.id = f"result_{uuid.uuid4().hex[:12]}"
        if not self.tested_at:
            self.tested_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TestSession:
    """A test session containing multiple card tests."""
    id: str
    status: str = "pending"
    mode: str = "sequential"  # sequential, parallel
    parallel_workers: int = 1
    cards_total: int = 0
    cards_tested: int = 0
    cards_pending: int = 0
    cards_success: int = 0
    cards_failed: int = 0
    cards_error: int = 0
    cards_skipped: int = 0
    sites: List[str] = field(default_factory=list)
    sites_order: List[str] = field(default_factory=list)  # Ordered sites
    fallback_sites: List[str] = field(default_factory=list)  # Fallback sites
    card_ids: List[str] = field(default_factory=list)
    excluded_cards: Dict[str, List[str]] = field(default_factory=dict)  # card_id -> excluded sites
    results: List[str] = field(default_factory=list)  # Result IDs
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    paused_at: Optional[str] = None
    estimated_completion: Optional[str] = None
    progress_percent: float = 0.0
    checkpoint_file: Optional[str] = None  # For crash recovery
    last_processed_index: int = 0  # For crash recovery
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if not self.id:
            self.id = f"session_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        if not self.sites_order and self.sites:
            self.sites_order = self.sites.copy()
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TestRunner:
    """Execute card tests with support for sequential and parallel modes."""
    
    def __init__(
        self,
        card_manager,
        profile_generator,
        result_tracker,
        error_detector,
        screenshot_manager,
        log_manager,
        config: Dict[str, Any],
        socketio=None
    ):
        self.card_manager = card_manager
        self.profile_generator = profile_generator
        self.result_tracker = result_tracker
        self.error_detector = error_detector
        self.screenshot_manager = screenshot_manager
        self.log_manager = log_manager
        self.config = config
        self.socketio = socketio

        # Cooldown and rate limiting (injected from extension context)
        self.cooldown_manager = None
        self.rate_limiter = None
        self.velocity_detector = None
        self.balance_manager = None

        self._current_session: Optional[TestSession] = None
        self._executor: Optional[ThreadPoolExecutor] = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._lock = threading.Lock()

        # Real Test Executor - always initialize if available so mode can switch at runtime
        if REAL_EXECUTOR_AVAILABLE:
            self.real_executor = RealTestExecutor(
                config=config,
                error_detector=error_detector,
                screenshot_manager=screenshot_manager
            )
            logger.info("Real test executor initialized (Camoufox automation)")
        else:
            self.real_executor = None
            logger.warning("Real executor not available, only simulation mode will work")

    @property
    def execution_mode(self) -> str:
        """Read execution_mode live from config so API changes take effect immediately."""
        return self.config.get("execution_mode", "simulation")

    @property
    def simulation_mode(self) -> bool:
        """Read simulation_mode live from config."""
        return self.config.get("simulation_mode", False)
    
    def set_cooldown_manager(self, cooldown_manager):
        """Inject cooldown manager."""
        self.cooldown_manager = cooldown_manager
    
    def set_rate_limiter(self, rate_limiter):
        """Inject rate limiter."""
        self.rate_limiter = rate_limiter
    
    def set_velocity_detector(self, velocity_detector):
        """Inject velocity detector."""
        self.velocity_detector = velocity_detector
    
    def set_balance_manager(self, balance_manager):
        """Inject balance manager."""
        self.balance_manager = balance_manager
    
    # ==================== Session Management ====================
    
    def create_session(
        self,
        card_ids: List[str],
        site_configs: List[str],
        mode: str = "sequential",
        parallel_workers: int = 3,
        sites_order: Optional[List[str]] = None,
        fallback_sites: Optional[List[str]] = None,
        excluded_cards: Optional[Dict[str, List[str]]] = None
    ) -> TestSession:
        """
        Create a new test session.
        
        Args:
            card_ids: List of card IDs to test
            site_configs: List of site config files
            mode: "sequential" or "parallel"
            parallel_workers: Number of parallel workers (if mode=parallel)
            sites_order: Custom order for sites (priority)
            fallback_sites: Sites to try if primary sites fail
            excluded_cards: Dict of card_id -> list of sites to exclude
        """
        # Apply custom site order if provided
        ordered_sites = sites_order if sites_order else site_configs.copy()
        
        session = TestSession(
            id="",
            status="pending",
            mode=mode,
            parallel_workers=parallel_workers if mode == "parallel" else 1,
            cards_total=len(card_ids),
            cards_pending=len(card_ids),
            sites=site_configs,
            sites_order=ordered_sites,
            fallback_sites=fallback_sites or [],
            card_ids=card_ids,
            excluded_cards=excluded_cards or {}
        )
        
        # Create checkpoint file for crash recovery
        session.checkpoint_file = str(Path(self.config.get("data_dir", "data")) / "sessions" / f"{session.id}_checkpoint.json")
        
        logger.info(f"Created session {session.id}: {len(card_ids)} cards, {len(site_configs)} sites, mode={mode}")
        return session
    
    def _save_checkpoint(self, session: TestSession, index: int):
        """Save checkpoint for crash recovery."""
        if not session.checkpoint_file:
            return
        
        checkpoint_dir = Path(session.checkpoint_file).parent
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        
        checkpoint = {
            "session_id": session.id,
            "last_processed_index": index,
            "status": session.status,
            "cards_tested": session.cards_tested,
            "cards_success": session.cards_success,
            "cards_failed": session.cards_failed,
            "results": session.results,
            "saved_at": datetime.utcnow().isoformat() + "Z"
        }
        
        try:
            with open(session.checkpoint_file, 'w', encoding='utf-8') as f:
                json.dump(checkpoint, f, indent=2)
        except Exception as e:
            logger.warning(f"Failed to save checkpoint: {e}")
    
    def _cleanup_checkpoint(self, session: TestSession):
        """Remove checkpoint file after session finishes."""
        if not session.checkpoint_file:
            return
        try:
            checkpoint_path = Path(session.checkpoint_file)
            if checkpoint_path.exists():
                checkpoint_path.unlink()
                logger.debug(f"Cleaned up checkpoint for session {session.id}")
        except Exception as e:
            logger.warning(f"Failed to cleanup checkpoint: {e}")

    def _load_checkpoint(self, session: TestSession) -> Optional[Dict[str, Any]]:
        """Load checkpoint for crash recovery."""
        if not session.checkpoint_file:
            return None
        
        try:
            checkpoint_path = Path(session.checkpoint_file)
            if checkpoint_path.exists():
                with open(checkpoint_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load checkpoint: {e}")
        
        return None
    
    def resume_from_checkpoint(self, session_id: str) -> Optional[TestSession]:
        """Resume a session from its last checkpoint."""
        # Try to find checkpoint file
        checkpoint_dir = Path(self.config.get("data_dir", "data")) / "sessions"
        checkpoint_file = checkpoint_dir / f"{session_id}_checkpoint.json"
        
        if not checkpoint_file.exists():
            logger.warning(f"No checkpoint found for session {session_id}")
            return None
        
        try:
            with open(checkpoint_file, 'r', encoding='utf-8') as f:
                checkpoint = json.load(f)
            
            # Get original session
            session_data = self.result_tracker.get_session(session_id)
            if not session_data:
                logger.error(f"Session {session_id} not found in tracker")
                return None
            
            # Rebuild session
            session = TestSession(**{k: v for k, v in session_data.items() if k in TestSession.__dataclass_fields__})
            session.last_processed_index = checkpoint.get("last_processed_index", 0)
            session.status = "pending"
            
            logger.info(f"Resuming session {session_id} from index {session.last_processed_index}")
            return session
            
        except Exception as e:
            logger.error(f"Failed to resume from checkpoint: {e}")
            return None
    
    def start_session(self, session: TestSession):
        """Start running a test session. Requires user consent for real/preflight modes.

        Returns:
            tuple(bool, str|None): (success, error_message) or just bool for backward compat.
        """
        if self._current_session and self._current_session.status == "running":
            msg = "Une autre session de tests est déjà en cours"
            logger.warning(msg)
            return False, msg

        mode = self.execution_mode

        # Check browser availability for real/preflight modes
        if mode in ("real", "preflight"):
            if not self.real_executor:
                mode_label = "Preflight" if mode == "preflight" else "Réel"
                msg = (f"Mode {mode_label} impossible : aucun moteur de navigateur disponible. "
                       f"Installez Camoufox ou Playwright (Chrome).")
                logger.error(msg)
                return False, msg

            browser_type = self.config.get("browser_type", "camoufox")
            if browser_type == "camoufox" and not self.real_executor.camoufox_available:
                msg = ("Camoufox n'est pas installé. "
                       "Installez-le avec: pip install camoufox && python -m camoufox fetch, "
                       "ou changez le navigateur en Chrome dans Config > Tests.")
                logger.error(msg)
                return False, msg
            if browser_type == "chrome" and not self.real_executor.playwright_available:
                msg = ("Chrome (Playwright) n'est pas installé. "
                       "Installez-le avec: pip install playwright && playwright install chromium, "
                       "ou changez le navigateur en Camoufox dans Config > Tests.")
                logger.error(msg)
                return False, msg

        # Enforce consent check before real or preflight tests
        if mode in ("real", "preflight"):
            try:
                from .security import ComplianceManager
                compliance = ComplianceManager(Path(self.config.get("data_dir", "data")))
                compliance.check_consent_or_raise()
            except PermissionError:
                msg = "Consentement utilisateur requis avant de lancer des tests réels"
                logger.error(msg)
                return False, msg
            except ImportError:
                logger.error("ComplianceManager not available - cannot start real/preflight tests without security module")
                return False, "Module de sécurité indisponible"

        self._current_session = session
        self._stop_event.clear()
        self._pause_event.set()  # Not paused

        session.status = "running"
        session.started_at = datetime.utcnow().isoformat() + "Z"

        # Start in background thread
        thread = threading.Thread(target=self._run_session, args=(session,), daemon=True)
        thread.start()

        return True, None

    def pause_session(self) -> bool:
        """Pause the current session."""
        if not self._current_session or self._current_session.status != "running":
            return False
        
        self._pause_event.clear()
        self._current_session.status = "paused"
        self._emit_progress()
        return True
    
    def resume_session(self) -> bool:
        """Resume a paused session."""
        if not self._current_session or self._current_session.status != "paused":
            return False
        
        self._pause_event.set()
        self._current_session.status = "running"
        self._emit_progress()
        return True
    
    def cancel_session(self) -> bool:
        """Cancel the current session."""
        if not self._current_session:
            return False
        
        self._stop_event.set()
        self._pause_event.set()  # Unblock if paused
        self._current_session.status = "cancelled"
        self._current_session.ended_at = datetime.utcnow().isoformat() + "Z"
        self._emit_progress()
        return True
    
    def get_current_session(self) -> Optional[Dict[str, Any]]:
        """Get current session status."""
        if self._current_session:
            return self._current_session.to_dict()
        return None
    
    # ==================== Test Execution ====================
    
    def _run_session(self, session: TestSession):
        """Run the test session (called in background thread)."""
        try:
            if session.mode == "parallel":
                self._run_parallel(session)
            else:
                self._run_sequential(session)

            if session.status == "running":
                session.status = "completed"

        except Exception as e:
            logger.error(f"Session error: {e}")
            session.status = "error"
            session.metadata["error"] = str(e)

        finally:
            session.ended_at = datetime.utcnow().isoformat() + "Z"
            self.result_tracker.save_session(session)
            self._emit_progress()
            # Cleanup checkpoint file after session completes or is cancelled
            self._cleanup_checkpoint(session)
    
    def _run_sequential(self, session: TestSession):
        """Run tests sequentially."""
        cooldown = self.config.get("cooldown_between_tests_ms", 1000) / 1000
        
        # Use ordered sites
        sites_to_test = session.sites_order or session.sites
        
        # Build test queue with index for checkpoint
        test_queue = []
        for card_id in session.card_ids:
            for site_config in sites_to_test:
                test_queue.append((card_id, site_config))
        
        # Resume from checkpoint if needed
        start_index = session.last_processed_index
        
        for idx, (card_id, site_config) in enumerate(test_queue[start_index:], start=start_index):
            if self._stop_event.is_set():
                break
            
            # Wait if paused
            self._pause_event.wait()
            
            if self._stop_event.is_set():
                break
            
            card = self.card_manager.get(card_id)
            if not card:
                continue
            
            # Check if this card is excluded for this site
            excluded_sites = session.excluded_cards.get(card_id, [])
            if site_config in excluded_sites:
                logger.info(f"Skipping excluded site {site_config} for card {card_id}")
                session.cards_skipped += 1
                continue
            
            # Run single test
            result = self._run_single_test(card.to_dict(), site_config, session)
            self._process_result(result, session)
            
            # Save checkpoint every 10 tests
            if idx % 10 == 0:
                self._save_checkpoint(session, idx)
            
            # If test failed and we have fallback sites, try them
            if result.status != "success" and session.fallback_sites:
                for fallback_site in session.fallback_sites:
                    if fallback_site in excluded_sites or fallback_site == site_config:
                        continue
                    
                    logger.info(f"Trying fallback site {fallback_site} for card {card_id}")
                    fallback_result = self._run_single_test(card.to_dict(), fallback_site, session)
                    self._process_result(fallback_result, session)
                    
                    if is_success(fallback_result.status):
                        break  # Success on fallback, no need to try more
            
            # Cooldown between tests
            if cooldown > 0:
                time.sleep(cooldown)
        
        # Final checkpoint
        self._save_checkpoint(session, len(test_queue))
    
    def _run_parallel(self, session: TestSession):
        """Run tests in parallel."""
        workers = min(session.parallel_workers, self.config.get("max_workers", 5))
        
        # Use ordered sites
        sites_to_test = session.sites_order or session.sites
        
        # Build test queue: (index, card_id, site_config)
        test_queue = []
        for card_id in session.card_ids:
            for site_config in sites_to_test:
                # Check exclusions
                excluded_sites = session.excluded_cards.get(card_id, [])
                if site_config in excluded_sites:
                    session.cards_skipped += 1
                    continue
                test_queue.append((card_id, site_config))
        
        # Resume from checkpoint if needed
        start_index = session.last_processed_index
        test_queue = test_queue[start_index:]
        
        completed_count = 0
        
        with ThreadPoolExecutor(max_workers=workers) as executor:
            self._executor = executor
            futures = {}
            
            for card_id, site_config in test_queue:
                if self._stop_event.is_set():
                    break
                
                card = self.card_manager.get(card_id)
                if not card:
                    continue
                
                future = executor.submit(
                    self._run_single_test,
                    card.to_dict(),
                    site_config,
                    session
                )
                futures[future] = (card_id, site_config)
            
            for future in as_completed(futures):
                if self._stop_event.is_set():
                    break
                
                self._pause_event.wait()
                
                try:
                    result = future.result()
                    self._process_result(result, session)
                    
                    completed_count += 1
                    
                    # Save checkpoint every 10 tests
                    if completed_count % 10 == 0:
                        self._save_checkpoint(session, start_index + completed_count)
                    
                    # Try fallback if failed
                    if result.status != "success" and session.fallback_sites:
                        card_id, site_config = futures[future]
                        excluded_sites = session.excluded_cards.get(card_id, [])
                        
                        for fallback_site in session.fallback_sites:
                            if fallback_site in excluded_sites or fallback_site == site_config:
                                continue
                            
                            card = self.card_manager.get(card_id)
                            if card:
                                fallback_result = self._run_single_test(card.to_dict(), fallback_site, session)
                                self._process_result(fallback_result, session)
                                if is_success(fallback_result.status):
                                    break
                    
                except Exception as e:
                    logger.error(f"Test error: {e}")
        
        self._executor = None
        self._save_checkpoint(session, start_index + completed_count)
    
    def _run_single_test(
        self,
        card: Dict[str, Any],
        site_config: str,
        session: TestSession
    ) -> TestResult:
        """Run a single card test."""
        card_id = card.get("id", "")
        site_name = Path(site_config).stem if site_config else ""
        test_id = f"test_{uuid.uuid4().hex[:12]}"
        start_time = time.time()

        logger.info(f"[_run_single_test] card={card_id[-4:]}, site={site_config}, mode={self.execution_mode}")

        # Create test log (with fallback if log_manager unavailable)
        if self.log_manager:
            test_log = self.log_manager.create_test_log(
                test_id=test_id,
                card_id=card_id,
                site_name=site_config
            )
        else:
            # Minimal fallback log object
            class _FallbackLog:
                def info(self, *a, **kw): logger.info(f"[test] {a}")
                def error(self, *a, **kw): logger.error(f"[test] {a}")
                def warning(self, *a, **kw): logger.warning(f"[test] {a}")
            test_log = _FallbackLog()
            logger.warning("log_manager is None, using fallback logger")
        
        result = TestResult(
            id=test_id,
            card_id=card_id,
            site_config=site_config,
            site_name=site_name,
            status="pending"
        )
        
        try:
            # ========== COOLDOWN CHECK ==========
            if self.cooldown_manager:
                # Check if card is on cooldown
                if self.cooldown_manager.is_card_on_cooldown(card_id):
                    remaining_ms = self.cooldown_manager.get_card_cooldown_remaining(card_id)
                    logger.info(f"Card {card_id[-4:]} is on cooldown for {remaining_ms}ms, skipping")
                    result.status = "skipped"
                    result.error_code = "COOLDOWN_ACTIVE"
                    result.error_message = f"Card on cooldown for {remaining_ms}ms"
                    result.metadata["cooldown_remaining_ms"] = remaining_ms
                    return result
                
                # Check if site is on cooldown
                if self.cooldown_manager.is_site_on_cooldown(site_name):
                    remaining_ms = self.cooldown_manager.get_site_cooldown_remaining(site_name)
                    logger.info(f"Site {site_name} is on cooldown for {remaining_ms}ms, waiting...")
                    self.cooldown_manager.wait_for_site_cooldown(site_name)
            
            # ========== RATE LIMIT CHECK ==========
            if self.rate_limiter:
                if not self.rate_limiter.can_make_request(site_name):
                    wait_time = self.rate_limiter.get_wait_time(site_name)
                    logger.info(f"Rate limit reached for {site_name}, waiting {wait_time}ms")
                    if not self.rate_limiter.wait_for_slot(site_name, timeout_ms=60000):
                        result.status = "skipped"
                        result.error_code = "RATE_LIMIT_EXCEEDED"
                        result.error_message = "Rate limit timeout"
                        return result
                
                # Record the request
                self.rate_limiter.record_request(site_name)
            
            # ========== VELOCITY CHECK ==========
            if self.velocity_detector:
                bin_prefix = card.get("number", "")[:6] if card.get("number") else ""
                velocity_result = self.velocity_detector.is_velocity_exceeded(card_id, bin_prefix)
                
                if velocity_result.get("any"):
                    logger.warning(f"Velocity exceeded for card {card_id[-4:]}: {velocity_result}")
                    result.status = "skipped"
                    result.error_code = "VELOCITY_EXCEEDED"
                    result.error_message = f"Velocity check failed: {velocity_result}"
                    result.metadata["velocity_flags"] = velocity_result
                    return result
                
                # Record the attempt
                self.velocity_detector.record_attempt(card_id, bin_prefix)
            
            test_log.info(test_log.LogType.SYSTEM if hasattr(test_log, 'LogType') else "system",
                         f"Starting test for card {card_id[-4:]} on {site_config}")

            # Get or generate profile
            profile = self.profile_generator.get_by_card(card_id)
            if not profile and self.config.get("auto_generate_profiles", True):
                profile = self.profile_generator.generate(
                    card,
                    strategy=self.config.get("profile_strategy", "realistic")
                )

            # Choisir entre simulation, preflight et tests réels
            is_preflight = self.execution_mode == "preflight"
            is_real = self.execution_mode == "real"
            use_real = self.real_executor and (is_real or is_preflight)

            if (is_real or is_preflight) and not self.real_executor:
                # Real/Preflight requested but no browser available — error, don't fake results
                mode_label = "Preflight" if is_preflight else "Réel"
                browser_type = self.config.get("browser_type", "camoufox")
                error_msg = f"Navigateur ({browser_type}) non disponible — impossible d'exécuter en mode {mode_label}"
                test_log.error("error" if not hasattr(test_log, 'LogType') else test_log.LogType.ERROR, error_msg)
                result.status = "error"
                result.error_type = "environment"
                result.error_code = "BROWSER_UNAVAILABLE"
                result.error_message = error_msg
                result.metadata['mode'] = self.execution_mode
                result.metadata['browser_type'] = browser_type
            elif use_real:
                browser_type = self.config.get("browser_type", "camoufox")
                if is_preflight:
                    test_log.info("system", f"Executing PREFLIGHT test with {browser_type} (no submit)")
                else:
                    test_log.info("system", f"Executing REAL test with {browser_type}")

                execution_result = self.real_executor.execute_test_sync(
                    card=card,
                    site_config=site_config,
                    test_log=test_log,
                    skip_submit=is_preflight
                )

                # Mapper TestExecutionResult vers TestResult
                result.status = execution_result.status
                result.error_code = execution_result.error_code
                result.error_message = execution_result.error_message
                result.error_category = execution_result.error_category
                result.response_code = execution_result.response_code
                result.screenshot_path = execution_result.screenshot_path
                if execution_result.metadata:
                    result.metadata.update(execution_result.metadata)

                test_log.info("result", f"{'Preflight' if is_preflight else 'Real'} test completed: {result.status}")
            else:
                # Mode simulation (explicitement choisi)
                test_log.info("system", "Executing SIMULATED test")
                result = self._simulate_test(card, site_config, result, test_log)
            
            # ========== POST-TEST COOLDOWN ==========
            if self.cooldown_manager:
                if is_success(result.status):
                    self.cooldown_manager.set_card_cooldown(card_id, reason="success")
                elif result.status == "blocked":
                    self.cooldown_manager.set_card_cooldown(card_id, reason="block")
                elif result.status == "failed":
                    self.cooldown_manager.set_card_cooldown(card_id, reason="fail")
            
        except Exception as e:
            logger.error(f"Test failed: {e}")
            result.status = "error"
            result.error_message = str(e)
            result.error_type = "exception"
            
            # Apply cooldown on error
            if self.cooldown_manager:
                self.cooldown_manager.set_card_cooldown(card_id, reason="fail")
            
            if hasattr(test_log, 'error'):
                test_log.error(test_log.LogType.ERROR if hasattr(test_log, 'LogType') else "error", 
                              f"Test error: {e}")
        
        finally:
            # Calculate duration
            result.duration_ms = int((time.time() - start_time) * 1000)

            # Save log
            if self.log_manager:
                result.logs_path = self.log_manager.save_test_log(test_id)
        
        return result
    
    def _simulate_test(
        self,
        card: Dict[str, Any],
        site_config: str,
        result: TestResult,
        test_log
    ) -> TestResult:
        """
        Simulate a test (fallback when Camoufox is not available).
        Results are clearly marked as simulated.
        """
        import random

        # Simulate processing time
        time.sleep(random.uniform(0.5, 2.0))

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

        result.status = outcome[0]
        result.error_code = outcome[1]
        result.error_message = outcome[2]
        # Mark as simulation in metadata so UI/consumers know this isn't real
        result.metadata['mode'] = 'simulation'
        result.metadata['simulated'] = True
        result.metadata['warning'] = 'Results are simulated - Camoufox not available'

        if outcome[1]:
            error_info = self.error_detector.get_error_info(outcome[1])
            if error_info:
                result.error_category = error_info.category.value if hasattr(error_info.category, 'value') else error_info.category
                result.error_type = error_info.severity

        return result
    
    def _process_result(self, result: TestResult, session: TestSession):
        """Process a test result and update session."""
        with self._lock:
            # Save result with execution mode
            result_dict = result.to_dict()
            result_dict['mode'] = self.execution_mode
            self.result_tracker.add_result(result_dict)
            session.results.append(result.id)
            
            # Update session counters
            session.cards_tested += 1
            session.cards_pending = session.cards_total - session.cards_tested
            
            if is_success(result.status):
                session.cards_success += 1
            elif result.status in ["failed", "blocked"]:
                session.cards_failed += 1
            else:
                session.cards_error += 1
            
            # Update progress
            session.progress_percent = (session.cards_tested / max(session.cards_total, 1)) * 100
            
            # Update card status
            self.card_manager.mark_tested(
                result.card_id,
                success=(is_success(result.status))
            )
        
        # Emit progress update
        self._emit_progress()
    
    def _emit_progress(self):
        """Emit progress update via WebSocket."""
        if self.socketio and self._current_session:
            try:
                self.socketio.emit('card_checker_progress', {
                    'session': self._current_session.to_dict()
                })
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    # ==================== Quick Test ====================
    
    def quick_test(
        self,
        card_id: str,
        site_config: str
    ) -> Optional[Dict[str, Any]]:
        """Run a single quick test (blocking)."""
        card = self.card_manager.get(card_id)
        if not card:
            return None
        
        # Create mini session
        session = TestSession(
            id="",
            mode="sequential",
            cards_total=1,
            cards_pending=1,
            sites=[site_config],
            card_ids=[card_id]
        )
        
        result = self._run_single_test(card.to_dict(), site_config, session)
        result_dict = result.to_dict()
        result_dict['mode'] = self.execution_mode
        self.result_tracker.add_result(result_dict)
        self.card_manager.mark_tested(card_id, success=(is_success(result.status)))
        
        return result.to_dict()
    
    # ==================== Balance Discovery ====================
    
    def discover_balance(
        self,
        card_id: str,
        site_config: str,
        test_auth_func: Optional[Callable] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Discover the balance of a card using the balance manager.
        
        Args:
            card_id: Card ID
            site_config: Site config to use for auth testing
            test_auth_func: Optional custom auth function(amount) -> (approved, partial_amount)
        
        Returns:
            BalanceInfo dict or None
        """
        if not self.balance_manager:
            logger.warning("Balance manager not available")
            return None
        
        card = self.card_manager.get(card_id)
        if not card:
            logger.error(f"Card {card_id} not found")
            return None
        
        site_name = Path(site_config).stem if site_config else ""
        
        # Check cooldown before balance discovery
        if self.cooldown_manager and self.cooldown_manager.is_card_on_cooldown(card_id):
            remaining_ms = self.cooldown_manager.get_card_cooldown_remaining(card_id)
            return {
                "error": f"Card on cooldown for {remaining_ms}ms",
                "card_id": card_id,
                "cooldown_remaining_ms": remaining_ms
            }
        
        if not test_auth_func:
            logger.error("Balance discovery requires a real test_auth_func - cannot use simulation")
            return {
                "error": "No authorization test function provided. "
                         "Balance discovery requires a real auth function that attempts actual authorizations.",
                "card_id": card_id
            }

        auth_func = test_auth_func
        
        try:
            # Discover balance
            balance_info = self.balance_manager.discover_balance(
                card_id=card_id,
                test_auth_func=auth_func,
                site_name=site_name
            )
            
            # Store balance in card data
            if balance_info.balance is not None:
                self.card_manager.update(card_id, {
                    "discovered_balance": balance_info.balance,
                    "balance_currency": balance_info.currency,
                    "balance_confidence": balance_info.confidence,
                    "balance_discovered_at": balance_info.discovered_at,
                    "balance_method": balance_info.method_used.value if hasattr(balance_info.method_used, 'value') else str(balance_info.method_used)
                })
            
            return balance_info.to_dict()
            
        except Exception as e:
            logger.error(f"Balance discovery error: {e}")
            return {"error": str(e), "card_id": card_id}
    
    def get_card_balance(self, card_id: str) -> Optional[Dict[str, Any]]:
        """Get cached balance for a card."""
        if self.balance_manager:
            cached = self.balance_manager.get_cached_balance(card_id)
            if cached:
                return cached.to_dict()
        
        # Try from card data
        card = self.card_manager.get(card_id)
        if card:
            card_dict = card.to_dict() if hasattr(card, 'to_dict') else card
            if card_dict.get("discovered_balance") is not None:
                return {
                    "card_id": card_id,
                    "balance": card_dict.get("discovered_balance"),
                    "currency": card_dict.get("balance_currency", "USD"),
                    "confidence": card_dict.get("balance_confidence", 0),
                    "discovered_at": card_dict.get("balance_discovered_at"),
                    "method": card_dict.get("balance_method")
                }
        
        return None
    
    # ==================== Stats ====================
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get test runner statistics."""
        stats = {
            "has_active_session": self._current_session is not None,
            "current_session": self._current_session.to_dict() if self._current_session else None,
            "config": {
                "parallel_enabled": self.config.get("parallel_enabled", True),
                "max_workers": self.config.get("max_workers", 3),
                "cooldown_ms": self.config.get("cooldown_between_tests_ms", 1000)
            },
            "modules": {
                "cooldown_active": self.cooldown_manager is not None,
                "rate_limiter_active": self.rate_limiter is not None,
                "velocity_detector_active": self.velocity_detector is not None,
                "balance_manager_active": self.balance_manager is not None
            }
        }
        
        # Add cooldown stats
        if self.cooldown_manager:
            stats["cooldown"] = {
                "cards_on_cooldown": len(self.cooldown_manager.get_cards_on_cooldown())
            }
        
        # Add balance stats
        if self.balance_manager:
            stats["balance"] = self.balance_manager.get_statistics()
        
        return stats
