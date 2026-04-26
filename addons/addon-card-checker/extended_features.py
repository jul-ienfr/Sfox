"""
Extended Features Module - Phase 13: Advanced functionality.

Features:
- BIN Database & Intelligence (extended)
- Advanced card management
- Intelligent testing
- Site analysis
- Amount management
- Multi-profiles per card
- Advanced proxy management
- Scheduling & automation
- Webhooks & API callbacks
- Advanced import/export
"""

import json
import logging
import uuid
import hashlib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple, Callable
from dataclasses import dataclass, asdict, field
from collections import defaultdict
from enum import Enum
import threading
import time

logger = logging.getLogger("addon-card-checker.extended")


# ==================== BIN Database Extended ====================

class CardLevel(Enum):
    """Card level/tier."""
    CLASSIC = "classic"
    GOLD = "gold"
    PLATINUM = "platinum"
    BLACK = "black"
    SIGNATURE = "signature"
    INFINITE = "infinite"
    WORLD = "world"
    WORLD_ELITE = "world_elite"
    UNKNOWN = "unknown"


@dataclass
class ExtendedBINInfo:
    """Extended BIN information."""
    bin: str
    bank_name: str = ""
    bank_url: str = ""
    bank_phone: str = ""
    country: str = ""
    country_code: str = ""
    card_brand: str = ""  # visa, mastercard, amex
    card_type: str = ""  # credit, debit, prepaid
    card_level: str = "unknown"
    is_prepaid: bool = False
    is_virtual: bool = False
    is_commercial: bool = False
    is_regulated: bool = False
    three_ds_likely: bool = False
    quality_score: float = 50.0  # 0-100
    success_rate: float = 0.0
    test_count: int = 0
    is_blacklisted: bool = False
    blacklist_reason: str = ""
    notes: str = ""
    last_updated: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BINDatabase:
    """Extended BIN database with intelligence."""
    
    # BIN quality factors
    QUALITY_FACTORS = {
        "credit": 10,
        "debit": 5,
        "prepaid": -20,
        "virtual": -15,
        "commercial": 5,
        "gold": 10,
        "platinum": 15,
        "black": 20,
        "world_elite": 25,
    }
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.db_file = self.data_dir / "bin_database.json"
        self.blacklist_file = self.data_dir / "bin_blacklist.json"
        self._database: Dict[str, ExtendedBINInfo] = {}
        self._blacklist: Dict[str, str] = {}  # bin -> reason
        self._success_history: Dict[str, List[bool]] = {}
        self._lock = threading.Lock()
        self._load()
    
    def _load(self):
        """Load BIN database."""
        if self.db_file.exists():
            try:
                with open(self.db_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._database = {k: ExtendedBINInfo(**v) for k, v in data.items()}
            except Exception as e:
                logger.warning(f"Failed to load BIN database: {e}")
        
        if self.blacklist_file.exists():
            try:
                with open(self.blacklist_file, 'r', encoding='utf-8') as f:
                    self._blacklist = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        """Save BIN database."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.db_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._database.items()}, f, indent=2)
            with open(self.blacklist_file, 'w', encoding='utf-8') as f:
                json.dump(self._blacklist, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save BIN database: {e}")
    
    def get_info(self, bin6: str) -> Optional[ExtendedBINInfo]:
        """Get BIN info."""
        return self._database.get(bin6)
    
    def update_info(self, bin6: str, info: ExtendedBINInfo):
        """Update BIN info."""
        with self._lock:
            info.last_updated = datetime.utcnow().isoformat() + "Z"
            self._database[bin6] = info
            self._save()
    
    def record_test_result(self, bin6: str, success: bool):
        """Record a test result to update success rate."""
        with self._lock:
            if bin6 not in self._success_history:
                self._success_history[bin6] = []
            
            self._success_history[bin6].append(success)
            # Keep last 100 results
            self._success_history[bin6] = self._success_history[bin6][-100:]
            
            # Update database
            if bin6 in self._database:
                info = self._database[bin6]
                history = self._success_history[bin6]
                info.test_count = len(history)
                info.success_rate = sum(1 for r in history if r) / len(history) * 100
                self._save()
    
    def calculate_quality_score(self, info: ExtendedBINInfo) -> float:
        """Calculate quality score for a BIN."""
        score = 50.0  # Base score
        
        # Type factors
        if info.card_type in self.QUALITY_FACTORS:
            score += self.QUALITY_FACTORS[info.card_type]
        
        # Level factors
        if info.card_level in self.QUALITY_FACTORS:
            score += self.QUALITY_FACTORS[info.card_level]
        
        # Virtual/prepaid penalty
        if info.is_virtual:
            score += self.QUALITY_FACTORS["virtual"]
        if info.is_prepaid:
            score += self.QUALITY_FACTORS["prepaid"]
        
        # Success rate bonus
        if info.test_count >= 10:
            score += (info.success_rate - 50) * 0.3
        
        # 3DS penalty
        if info.three_ds_likely:
            score -= 10
        
        # Blacklist
        if info.is_blacklisted:
            score = 0
        
        return max(0, min(100, score))
    
    def blacklist_bin(self, bin6: str, reason: str):
        """Add BIN to blacklist."""
        with self._lock:
            self._blacklist[bin6] = reason
            if bin6 in self._database:
                self._database[bin6].is_blacklisted = True
                self._database[bin6].blacklist_reason = reason
            self._save()
    
    def is_blacklisted(self, bin6: str) -> Tuple[bool, str]:
        """Check if BIN is blacklisted."""
        if bin6 in self._blacklist:
            return True, self._blacklist[bin6]
        return False, ""
    
    def get_best_bins(self, limit: int = 20) -> List[ExtendedBINInfo]:
        """Get best performing BINs."""
        bins = list(self._database.values())
        bins = [b for b in bins if not b.is_blacklisted and b.test_count >= 5]
        bins.sort(key=lambda b: b.success_rate, reverse=True)
        return bins[:limit]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics."""
        bins = list(self._database.values())
        return {
            "total_bins": len(bins),
            "blacklisted": sum(1 for b in bins if b.is_blacklisted),
            "tested_bins": sum(1 for b in bins if b.test_count > 0),
            "by_brand": self._count_by(bins, "card_brand"),
            "by_type": self._count_by(bins, "card_type"),
            "by_country": self._count_by(bins, "country_code"),
            "avg_success_rate": sum(b.success_rate for b in bins if b.test_count > 0) / max(1, sum(1 for b in bins if b.test_count > 0))
        }
    
    def _count_by(self, bins: List[ExtendedBINInfo], field: str) -> Dict[str, int]:
        counts = defaultdict(int)
        for b in bins:
            val = getattr(b, field, "") or "unknown"
            counts[val] += 1
        return dict(counts)


# ==================== Card Limits & Management ====================

@dataclass
class CardLimits:
    """Card usage limits."""
    card_id: str
    max_amount_per_tx: float = 0  # 0 = no limit
    max_amount_per_day: float = 0
    max_transactions_per_day: int = 0
    last_reset: str = ""
    current_day_amount: float = 0
    current_day_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def can_transact(self, amount: float) -> Tuple[bool, str]:
        """Check if transaction is allowed."""
        # Reset if new day
        today = datetime.utcnow().strftime("%Y-%m-%d")
        if self.last_reset != today:
            self.current_day_amount = 0
            self.current_day_count = 0
            self.last_reset = today
        
        if self.max_amount_per_tx > 0 and amount > self.max_amount_per_tx:
            return False, f"Amount {amount} exceeds per-transaction limit {self.max_amount_per_tx}"
        
        if self.max_amount_per_day > 0 and (self.current_day_amount + amount) > self.max_amount_per_day:
            return False, f"Would exceed daily amount limit {self.max_amount_per_day}"
        
        if self.max_transactions_per_day > 0 and self.current_day_count >= self.max_transactions_per_day:
            return False, f"Daily transaction limit {self.max_transactions_per_day} reached"
        
        return True, ""
    
    def record_transaction(self, amount: float):
        """Record a transaction."""
        today = datetime.utcnow().strftime("%Y-%m-%d")
        if self.last_reset != today:
            self.current_day_amount = 0
            self.current_day_count = 0
            self.last_reset = today
        
        self.current_day_amount += amount
        self.current_day_count += 1


class CardLimitsManager:
    """Manage card limits."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.limits_file = self.data_dir / "card_limits.json"
        self._limits: Dict[str, CardLimits] = {}
        self._load()
    
    def _load(self):
        if self.limits_file.exists():
            try:
                with open(self.limits_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._limits = {k: CardLimits(**v) for k, v in data.items()}
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        try:
            with open(self.limits_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._limits.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def get_limits(self, card_id: str) -> CardLimits:
        """Get or create limits for a card."""
        if card_id not in self._limits:
            self._limits[card_id] = CardLimits(card_id=card_id)
        return self._limits[card_id]
    
    def set_limits(self, card_id: str, limits: CardLimits):
        """Set limits for a card."""
        self._limits[card_id] = limits
        self._save()
    
    def check_transaction(self, card_id: str, amount: float) -> Tuple[bool, str]:
        """Check if a transaction is allowed."""
        limits = self.get_limits(card_id)
        return limits.can_transact(amount)
    
    def record_transaction(self, card_id: str, amount: float):
        """Record a transaction."""
        limits = self.get_limits(card_id)
        limits.record_transaction(amount)
        self._save()


# ==================== Card Rotation ====================

class CardRotation:
    """Manage card rotation to avoid blocks."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.rotation_file = self.data_dir / "card_rotation.json"
        self._usage: Dict[str, Dict[str, Any]] = {}  # card_id -> {last_used, count_today, sites_used}
        self._load()
    
    def _load(self):
        if self.rotation_file.exists():
            try:
                with open(self.rotation_file, 'r', encoding='utf-8') as f:
                    self._usage = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        try:
            with open(self.rotation_file, 'w', encoding='utf-8') as f:
                json.dump(self._usage, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def get_next_card(self, cards: List[Dict], site: str = None) -> Optional[Dict]:
        """Get next card in rotation, avoiding recently used ones."""
        min_interval_hours = self.config.get("min_interval_hours", 1)
        max_uses_per_day = self.config.get("max_uses_per_day", 10)
        now = datetime.utcnow()
        today = now.strftime("%Y-%m-%d")
        
        candidates = []
        
        for card in cards:
            card_id = card.get("id", "")
            usage = self._usage.get(card_id, {})
            
            # Reset daily count if new day
            if usage.get("date") != today:
                usage = {"date": today, "count": 0, "last_used": None, "sites": []}
                self._usage[card_id] = usage
            
            # Check daily limit
            if usage.get("count", 0) >= max_uses_per_day:
                continue
            
            # Check interval
            last_used = usage.get("last_used")
            if last_used:
                try:
                    last_dt = datetime.fromisoformat(last_used.replace("Z", ""))
                    hours_since = (now - last_dt).total_seconds() / 3600
                    if hours_since < min_interval_hours:
                        continue
                except ValueError:
                    pass
            
            # Check if already used on this site today
            if site and site in usage.get("sites", []):
                continue
            
            # Calculate priority (less used = higher priority)
            priority = 100 - usage.get("count", 0) * 10
            candidates.append((priority, card))
        
        if not candidates:
            return None
        
        # Sort by priority and return best
        candidates.sort(key=lambda x: -x[0])
        return candidates[0][1]
    
    def record_usage(self, card_id: str, site: str = None):
        """Record card usage."""
        now = datetime.utcnow()
        today = now.strftime("%Y-%m-%d")
        
        if card_id not in self._usage or self._usage[card_id].get("date") != today:
            self._usage[card_id] = {"date": today, "count": 0, "last_used": None, "sites": []}
        
        self._usage[card_id]["count"] = self._usage[card_id].get("count", 0) + 1
        self._usage[card_id]["last_used"] = now.isoformat() + "Z"
        
        if site and site not in self._usage[card_id].get("sites", []):
            self._usage[card_id].setdefault("sites", []).append(site)
        
        self._save()
    
    def get_usage_stats(self, card_id: str) -> Dict[str, Any]:
        """Get usage stats for a card."""
        return self._usage.get(card_id, {})


# ==================== Site Analysis ====================

@dataclass
class SiteProfile:
    """Site analysis profile."""
    site_name: str
    psp: str = ""  # stripe, adyen, paypal, etc.
    antifraud: str = ""  # riskified, signifyd, etc.
    difficulty_score: float = 50.0  # 0-100, higher = harder
    success_rate: float = 0.0
    test_count: int = 0
    avg_duration_ms: int = 0
    supports_auth_only: bool = False
    requires_3ds: bool = False
    best_hours: List[int] = field(default_factory=list)  # Best hours to test (0-23)
    blocked_bins: List[str] = field(default_factory=list)
    notes: str = ""
    last_updated: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SiteAnalyzer:
    """Analyze sites for optimal testing."""
    
    PSP_PATTERNS = {
        "stripe": ["stripe.com", "js.stripe.com", "api.stripe.com", "checkout.stripe.com"],
        "adyen": ["adyen.com", "checkoutshopper"],
        "paypal": ["paypal.com", "paypalobjects.com"],
        "braintree": ["braintreegateway.com", "braintree-api.com"],
        "square": ["squareup.com", "squareupsandbox.com"],
        "klarna": ["klarna.com", "klarnacdn.net"],
        "affirm": ["affirm.com"],
    }
    
    ANTIFRAUD_PATTERNS = {
        "riskified": ["riskified.com", "beacon.riskified.com"],
        "signifyd": ["signifyd.com"],
        "sift": ["sift.com", "siftscience.com"],
        "kount": ["kount.net", "kount.com"],
        "forter": ["forter.com"],
    }
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.profiles_file = self.data_dir / "site_profiles.json"
        self._profiles: Dict[str, SiteProfile] = {}
        self._test_history: Dict[str, List[Dict]] = {}
        self._load()
    
    def _load(self):
        if self.profiles_file.exists():
            try:
                with open(self.profiles_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    profiles = data.get("profiles", {})
                    self._profiles = {k: SiteProfile(**v) for k, v in profiles.items()}
                    self._test_history = data.get("history", {})
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        try:
            with open(self.profiles_file, 'w', encoding='utf-8') as f:
                json.dump({
                    "profiles": {k: v.to_dict() for k, v in self._profiles.items()},
                    "history": self._test_history
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def detect_psp(self, page_content: str, network_requests: List[str] = None) -> str:
        """Detect PSP from page content or network requests."""
        content_lower = page_content.lower() if page_content else ""
        
        for psp, patterns in self.PSP_PATTERNS.items():
            for pattern in patterns:
                if pattern in content_lower:
                    return psp
                if network_requests:
                    for req in network_requests:
                        if pattern in req.lower():
                            return psp
        return ""
    
    def detect_antifraud(self, page_content: str, network_requests: List[str] = None) -> str:
        """Detect anti-fraud from page content or network requests."""
        content_lower = page_content.lower() if page_content else ""
        
        for af, patterns in self.ANTIFRAUD_PATTERNS.items():
            for pattern in patterns:
                if pattern in content_lower:
                    return af
                if network_requests:
                    for req in network_requests:
                        if pattern in req.lower():
                            return af
        return ""
    
    def get_profile(self, site_name: str) -> Optional[SiteProfile]:
        """Get site profile."""
        return self._profiles.get(site_name)
    
    def update_profile(self, site_name: str, profile: SiteProfile):
        """Update site profile."""
        profile.last_updated = datetime.utcnow().isoformat() + "Z"
        self._profiles[site_name] = profile
        self._save()
    
    def record_test(self, site_name: str, success: bool, duration_ms: int, hour: int = None):
        """Record a test result."""
        if site_name not in self._test_history:
            self._test_history[site_name] = []
        
        if hour is None:
            hour = datetime.utcnow().hour
        
        self._test_history[site_name].append({
            "success": success,
            "duration_ms": duration_ms,
            "hour": hour,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        })
        
        # Keep last 500 tests
        self._test_history[site_name] = self._test_history[site_name][-500:]
        
        # Update profile stats
        if site_name not in self._profiles:
            self._profiles[site_name] = SiteProfile(site_name=site_name)
        
        profile = self._profiles[site_name]
        history = self._test_history[site_name]
        
        profile.test_count = len(history)
        profile.success_rate = sum(1 for h in history if h["success"]) / len(history) * 100
        profile.avg_duration_ms = sum(h["duration_ms"] for h in history) // len(history)
        
        # Calculate best hours
        hour_success = defaultdict(lambda: {"success": 0, "total": 0})
        for h in history:
            hour_success[h["hour"]]["total"] += 1
            if h["success"]:
                hour_success[h["hour"]]["success"] += 1
        
        best_hours = sorted(
            hour_success.items(),
            key=lambda x: x[1]["success"] / max(x[1]["total"], 1),
            reverse=True
        )[:5]
        profile.best_hours = [h[0] for h in best_hours]
        
        # Update difficulty score
        profile.difficulty_score = 100 - profile.success_rate
        
        self._save()
    
    def get_recommended_sites(self, limit: int = 10) -> List[SiteProfile]:
        """Get recommended sites (highest success rate)."""
        profiles = [p for p in self._profiles.values() if p.test_count >= 10]
        profiles.sort(key=lambda p: p.success_rate, reverse=True)
        return profiles[:limit]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get site statistics."""
        profiles = list(self._profiles.values())
        return {
            "total_sites": len(profiles),
            "sites_with_tests": sum(1 for p in profiles if p.test_count > 0),
            "by_psp": self._count_by(profiles, "psp"),
            "by_antifraud": self._count_by(profiles, "antifraud"),
            "avg_success_rate": sum(p.success_rate for p in profiles if p.test_count > 0) / max(1, sum(1 for p in profiles if p.test_count > 0)),
            "easiest_sites": [p.site_name for p in sorted(profiles, key=lambda x: x.difficulty_score)[:5]],
            "hardest_sites": [p.site_name for p in sorted(profiles, key=lambda x: -x.difficulty_score)[:5]]
        }
    
    def _count_by(self, profiles: List[SiteProfile], field: str) -> Dict[str, int]:
        counts = defaultdict(int)
        for p in profiles:
            val = getattr(p, field, "") or "unknown"
            counts[val] += 1
        return dict(counts)


# ==================== Webhooks ====================

@dataclass
class WebhookConfig:
    """Webhook configuration."""
    id: str
    url: str
    events: List[str]  # card_success, card_fail, session_complete, etc.
    secret: str = ""
    enabled: bool = True
    created_at: str = ""
    last_triggered: str = ""
    trigger_count: int = 0
    last_error: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class WebhookManager:
    """Manage webhooks and callbacks."""
    
    EVENTS = [
        "card_success",
        "card_fail",
        "card_blocked",
        "session_start",
        "session_complete",
        "session_error",
        "high_error_rate",
        "card_imported",
    ]
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.webhooks_file = self.data_dir / "webhooks.json"
        self._webhooks: Dict[str, WebhookConfig] = {}
        self._lock = threading.Lock()
        self._load()
    
    def _load(self):
        if self.webhooks_file.exists():
            try:
                with open(self.webhooks_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._webhooks = {k: WebhookConfig(**v) for k, v in data.items()}
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        try:
            with open(self.webhooks_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._webhooks.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def create_webhook(self, url: str, events: List[str]) -> WebhookConfig:
        """Create a new webhook."""
        webhook_id = f"wh_{uuid.uuid4().hex[:12]}"
        secret = hashlib.sha256(f"{webhook_id}{time.time()}".encode()).hexdigest()[:32]
        
        webhook = WebhookConfig(
            id=webhook_id,
            url=url,
            events=events,
            secret=secret,
            created_at=datetime.utcnow().isoformat() + "Z"
        )
        
        with self._lock:
            self._webhooks[webhook_id] = webhook
            self._save()
        
        return webhook
    
    def delete_webhook(self, webhook_id: str) -> bool:
        """Delete a webhook."""
        with self._lock:
            if webhook_id in self._webhooks:
                del self._webhooks[webhook_id]
                self._save()
                return True
        return False
    
    def get_webhooks(self) -> List[WebhookConfig]:
        """Get all webhooks."""
        return list(self._webhooks.values())
    
    def trigger(self, event: str, data: Dict[str, Any]):
        """Trigger webhooks for an event."""
        import urllib.request
        
        for webhook in self._webhooks.values():
            if not webhook.enabled or event not in webhook.events:
                continue
            
            try:
                payload = json.dumps({
                    "event": event,
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "data": data
                }).encode()
                
                # Create signature
                signature = hashlib.sha256(f"{webhook.secret}{payload.decode()}".encode()).hexdigest()
                
                req = urllib.request.Request(
                    webhook.url,
                    data=payload,
                    headers={
                        "Content-Type": "application/json",
                        "X-Webhook-Signature": signature,
                        "X-Webhook-Event": event
                    }
                )
                
                # Send asynchronously
                threading.Thread(target=self._send_webhook, args=(req, webhook.id)).start()
                
            except Exception as e:
                logger.warning(f"Failed to trigger webhook {webhook.id}: {e}")
    
    def _send_webhook(self, req, webhook_id: str):
        """Send webhook request."""
        import urllib.request
        import urllib.error
        
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                if webhook_id in self._webhooks:
                    self._webhooks[webhook_id].last_triggered = datetime.utcnow().isoformat() + "Z"
                    self._webhooks[webhook_id].trigger_count += 1
                    self._webhooks[webhook_id].last_error = ""
                    self._save()
        except urllib.error.URLError as e:
            if webhook_id in self._webhooks:
                self._webhooks[webhook_id].last_error = str(e)
                self._save()
            logger.warning(f"Webhook {webhook_id} failed: {e}")


# ==================== Scheduling ====================

@dataclass
class ScheduledTask:
    """Scheduled task."""
    id: str
    name: str
    task_type: str  # test_session, retest_failed, cleanup, etc.
    cron: str  # Cron expression or simple schedule
    config: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    last_run: str = ""
    next_run: str = ""
    run_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Scheduler:
    """Task scheduler."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.tasks_file = self.data_dir / "scheduled_tasks.json"
        self._tasks: Dict[str, ScheduledTask] = {}
        self._load()
    
    def _load(self):
        if self.tasks_file.exists():
            try:
                with open(self.tasks_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._tasks = {k: ScheduledTask(**v) for k, v in data.items()}
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        try:
            with open(self.tasks_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._tasks.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def create_task(self, name: str, task_type: str, schedule: str, config: Dict = None) -> ScheduledTask:
        """Create a scheduled task."""
        task_id = f"task_{uuid.uuid4().hex[:8]}"
        task = ScheduledTask(
            id=task_id,
            name=name,
            task_type=task_type,
            cron=schedule,
            config=config or {}
        )
        self._tasks[task_id] = task
        self._save()
        return task
    
    def delete_task(self, task_id: str) -> bool:
        """Delete a task."""
        if task_id in self._tasks:
            del self._tasks[task_id]
            self._save()
            return True
        return False
    
    def get_tasks(self) -> List[ScheduledTask]:
        """Get all tasks."""
        return list(self._tasks.values())
    
    def get_due_tasks(self) -> List[ScheduledTask]:
        """Get tasks that are due to run."""
        now = datetime.utcnow()
        due = []
        
        for task in self._tasks.values():
            if not task.enabled:
                continue
            
            # Simple daily schedule check
            if task.cron == "daily":
                if not task.last_run:
                    due.append(task)
                else:
                    try:
                        last = datetime.fromisoformat(task.last_run.replace("Z", ""))
                        if (now - last).days >= 1:
                            due.append(task)
                    except ValueError:
                        due.append(task)
        
        return due
    
    def mark_run(self, task_id: str):
        """Mark task as run."""
        if task_id in self._tasks:
            self._tasks[task_id].last_run = datetime.utcnow().isoformat() + "Z"
            self._tasks[task_id].run_count += 1
            self._save()


# ==================== Extended Features Manager ====================

class ExtendedFeaturesManager:
    """Central manager for extended features."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        
        # Initialize components
        self.bin_database = BINDatabase(data_dir)
        self.card_limits = CardLimitsManager(data_dir)
        self.card_rotation = CardRotation(data_dir, config.get("rotation", {}))
        self.site_analyzer = SiteAnalyzer(data_dir)
        self.webhooks = WebhookManager(data_dir)
        self.scheduler = Scheduler(data_dir)
    
    def get_status(self) -> Dict[str, Any]:
        """Get status of all extended features."""
        return {
            "bin_database": self.bin_database.get_statistics(),
            "site_analyzer": self.site_analyzer.get_statistics(),
            "webhooks": {
                "count": len(self.webhooks.get_webhooks()),
                "enabled": sum(1 for w in self.webhooks.get_webhooks() if w.enabled)
            },
            "scheduled_tasks": {
                "count": len(self.scheduler.get_tasks()),
                "enabled": sum(1 for t in self.scheduler.get_tasks() if t.enabled)
            }
        }


# Export
__all__ = [
    'CardLevel',
    'ExtendedBINInfo',
    'BINDatabase',
    'CardLimits',
    'CardLimitsManager',
    'CardRotation',
    'SiteProfile',
    'SiteAnalyzer',
    'WebhookConfig',
    'WebhookManager',
    'ScheduledTask',
    'Scheduler',
    'ExtendedFeaturesManager'
]
