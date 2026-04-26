"""
Auth Mode Module - Phase 16: Auth Only & Zero-Dollar Auth.

Features:
- Auth $0 / $1 mode (verify without purchase)
- Zero-dollar auth sites database
- Auth-only compatible site detection
- Test sites database (donation, trial, freemium)
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.auth_mode")


class AuthType(Enum):
    """Types of auth verification."""
    FULL_PURCHASE = "full_purchase"  # Complete checkout
    AUTH_ONLY = "auth_only"  # Auth without capture
    ZERO_DOLLAR = "zero_dollar"  # $0 auth
    ONE_DOLLAR = "one_dollar"  # $1 auth + void
    DONATION = "donation"  # Donation/pay-what-you-want
    TRIAL = "trial"  # Free trial with card
    PREAUTH = "preauth"  # Pre-authorization


@dataclass
class AuthSite:
    """Site that supports auth-only testing."""
    name: str
    url: str
    auth_type: str
    psp: str = ""
    min_amount: float = 0.0
    max_amount: float = 0.0
    currency: str = "USD"
    notes: str = ""
    success_rate: float = 0.0
    test_count: int = 0
    requires_account: bool = False
    supports_void: bool = True
    void_delay_seconds: int = 0
    country_restrictions: List[str] = field(default_factory=list)
    last_verified: str = ""
    is_active: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class AuthResult:
    """Result of an auth verification."""
    id: str
    card_id: str
    site_name: str
    auth_type: str
    amount: float
    currency: str
    success: bool
    auth_code: str = ""
    transaction_id: str = ""
    voided: bool = False
    void_timestamp: str = ""
    error_code: str = ""
    error_message: str = ""
    response_raw: str = ""
    timestamp: str = ""
    duration_ms: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AuthSitesDatabase:
    """Database of sites supporting auth-only testing.
    
    Sites are loaded from external JSON database file for easy maintenance.
    Custom sites can be added via auth_sites.json in the data directory.
    """
    
    # External database file path (relative to workspace root)
    DATABASE_FILE = "data/auth_sites_database.json"
    
    # Fallback default sites if external database is not available
    DEFAULT_SITES = [
        AuthSite(name="stripe_zero", url="https://stripe.com", auth_type="zero_dollar", psp="stripe", min_amount=0, max_amount=0, currency="USD", notes="Stripe $0 auth verification", supports_void=True),
        AuthSite(name="amazon_add_card", url="https://www.amazon.com/gp/wallet/manage/add-credit-card", auth_type="one_dollar", psp="amazon", min_amount=1, max_amount=1, currency="USD", notes="Amazon $1 void auto", supports_void=True),
        AuthSite(name="netflix", url="https://www.netflix.com/signup", auth_type="trial", psp="various", min_amount=0, max_amount=0, currency="USD", notes="Netflix trial", supports_void=False, requires_account=True),
        AuthSite(name="gofundme", url="https://www.gofundme.com", auth_type="donation", psp="stripe", min_amount=1, max_amount=10000, currency="USD", notes="GoFundMe donation", supports_void=False),
        AuthSite(name="booking", url="https://www.booking.com", auth_type="preauth", psp="various", min_amount=0, max_amount=0, currency="EUR", notes="Booking.com hotel preauth", supports_void=True),
    ]
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.sites_file = self.data_dir / "auth_sites.json"
        # Path to external JSON database (workspace root)
        self.database_file = Path(data_dir).parent / self.DATABASE_FILE
        self._sites: Dict[str, AuthSite] = {}
        self._load()
    
    def _load(self):
        """Load sites database from external JSON file.
        
        Priority:
        1. External database file (data/auth_sites_database.json) - main source
        2. Custom sites file (auth_sites.json) - for user additions
        3. DEFAULT_SITES - fallback
        """
        # Try to load from external database first
        db_loaded = False
        if self.database_file.exists():
            try:
                with open(self.database_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if "sites" in data:
                        for site_data in data["sites"]:
                            try:
                                # Create AuthSite from JSON data
                                site = AuthSite(
                                    name=site_data.get("name", ""),
                                    url=site_data.get("url", ""),
                                    auth_type=site_data.get("auth_type", ""),
                                    psp=site_data.get("psp", ""),
                                    min_amount=float(site_data.get("min_amount", 0)),
                                    max_amount=float(site_data.get("max_amount", 0)),
                                    currency=site_data.get("currency", "USD"),
                                    notes=site_data.get("notes", ""),
                                    requires_account=site_data.get("requires_account", False),
                                    supports_void=site_data.get("supports_void", True),
                                    void_delay_seconds=site_data.get("void_delay_seconds", 0),
                                    country_restrictions=site_data.get("country_restrictions", [])
                                )
                                self._sites[site.name] = site
                            except Exception as e:
                                logger.debug(f"Skipped invalid site entry: {e}")
                        logger.info(f"Loaded {len(self._sites)} sites from database")
                        db_loaded = True
            except Exception as e:
                logger.warning(f"Failed to load external database: {e}")
        
        # Load defaults if external DB failed
        if not db_loaded:
            for site in self.DEFAULT_SITES:
                self._sites[site.name] = site
            logger.info(f"Loaded {len(self._sites)} default sites")
        
        # Load custom sites (overrides/additions)
        if self.sites_file.exists():
            try:
                with open(self.sites_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for name, site_data in data.items():
                        self._sites[name] = AuthSite(**site_data)
                logger.info(f"Loaded custom sites from {self.sites_file}")
            except Exception as e:
                logger.warning(f"Failed to load custom sites: {e}")
    
    def _save(self):
        """Save sites database."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.sites_file, 'w', encoding='utf-8') as f:
                json.dump({k: v.to_dict() for k, v in self._sites.items()}, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save auth sites: {e}")
    
    def get_site(self, name: str) -> Optional[AuthSite]:
        """Get site by name."""
        return self._sites.get(name)
    
    def get_sites_by_type(self, auth_type: str) -> List[AuthSite]:
        """Get sites by auth type."""
        return [s for s in self._sites.values() if s.auth_type == auth_type and s.is_active]
    
    def get_all_sites(self) -> List[AuthSite]:
        """Get all sites."""
        return list(self._sites.values())
    
    def add_site(self, site: AuthSite):
        """Add or update a site."""
        self._sites[site.name] = site
        self._save()
    
    def update_site(self, name: str, updates: dict) -> Optional[AuthSite]:
        """Update a site's fields. Returns updated site or None."""
        if name not in self._sites:
            return None
        site = self._sites[name]
        for key, value in updates.items():
            if hasattr(site, key) and key != 'name':
                setattr(site, key, value)
        self._save()
        return site

    def set_site_active(self, name: str, active: bool) -> bool:
        """Set a site's active state."""
        if name not in self._sites:
            return False
        self._sites[name].is_active = active
        self._save()
        return True

    def batch_set_active(self, names: List[str], active: bool) -> int:
        """Set active state for multiple sites. Returns count of updated sites."""
        count = 0
        for name in names:
            if name in self._sites:
                self._sites[name].is_active = active
                count += 1
        if count > 0:
            self._save()
        return count

    def batch_remove(self, names: List[str]) -> int:
        """Remove multiple sites. Returns count of removed sites."""
        count = 0
        for name in names:
            if name in self._sites:
                del self._sites[name]
                count += 1
        if count > 0:
            self._save()
        return count

    def remove_site(self, name: str) -> bool:
        """Remove a site."""
        if name in self._sites:
            del self._sites[name]
            self._save()
            return True
        return False
    
    def record_test(self, name: str, success: bool):
        """Record a test result for a site."""
        if name in self._sites:
            site = self._sites[name]
            site.test_count += 1
            # Update success rate with exponential moving average
            alpha = 0.1
            site.success_rate = alpha * (100 if success else 0) + (1 - alpha) * site.success_rate
            site.last_verified = datetime.utcnow().isoformat() + "Z"
            self._save()
    
    def get_recommended(self, auth_type: str = None, limit: int = 10) -> List[AuthSite]:
        """Get recommended sites sorted by success rate."""
        sites = [s for s in self._sites.values() if s.is_active]
        if auth_type:
            sites = [s for s in sites if s.auth_type == auth_type]
        
        # Sort by success rate, then by test count
        sites.sort(key=lambda s: (s.success_rate, s.test_count), reverse=True)
        return sites[:limit]


class AuthModeManager:
    """Manager for auth-only testing mode."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        self.results_file = self.data_dir / "auth_results.json"
        self.state_file = self.data_dir / "auth_mode_state.json"
        
        self.sites_db = AuthSitesDatabase(data_dir)
        self._results: List[AuthResult] = []
        self._state: Dict[str, Any] = {"auth_only_mode": False}
        self._load_results()
        self._load_state()
    
    def _load_state(self):
        """Load auth mode state."""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    self._state = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save_state(self):
        """Save auth mode state."""
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self._state, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save auth mode state: {e}")
    
    def _load_results(self):
        """Load auth results."""
        if self.results_file.exists():
            try:
                with open(self.results_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._results = [AuthResult(**r) for r in data]
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save_results(self):
        """Save auth results."""
        try:
            # Keep last 1000 results
            self._results = self._results[-1000:]
            with open(self.results_file, 'w', encoding='utf-8') as f:
                json.dump([r.to_dict() for r in self._results], f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def get_auth_type_for_card(self, card: Dict, preferences: Dict = None) -> AuthType:
        """Determine best auth type for a card based on preferences and history."""
        prefs = preferences or {}
        
        # User preference
        if prefs.get("auth_type"):
            return AuthType(prefs["auth_type"])
        
        # Config default
        default = self.config.get("default_auth_type", "full_purchase")
        return AuthType(default)
    
    def create_auth_result(
        self,
        card_id: str,
        site_name: str,
        auth_type: AuthType,
        amount: float,
        currency: str = "USD"
    ) -> AuthResult:
        """Create a new auth result object."""
        import uuid
        return AuthResult(
            id=f"auth_{uuid.uuid4().hex[:12]}",
            card_id=card_id,
            site_name=site_name,
            auth_type=auth_type.value,
            amount=amount,
            currency=currency,
            success=False,
            timestamp=datetime.utcnow().isoformat() + "Z"
        )
    
    def record_result(self, result: AuthResult):
        """Record an auth result."""
        self._results.append(result)
        self.sites_db.record_test(result.site_name, result.success)
        self._save_results()
    
    def get_results(self, card_id: str = None, limit: int = 100) -> List[AuthResult]:
        """Get auth results, optionally filtered by card."""
        results = self._results
        if card_id:
            results = [r for r in results if r.card_id == card_id]
        return results[-limit:]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get auth statistics."""
        if not self._results:
            return {
                "total_auths": 0,
                "success_count": 0,
                "success_rate": 0,
                "by_type": {},
                "by_site": {}
            }
        
        total = len(self._results)
        success = sum(1 for r in self._results if r.success)
        
        by_type = {}
        for r in self._results:
            by_type.setdefault(r.auth_type, {"total": 0, "success": 0})
            by_type[r.auth_type]["total"] += 1
            if r.success:
                by_type[r.auth_type]["success"] += 1
        
        by_site = {}
        for r in self._results:
            by_site.setdefault(r.site_name, {"total": 0, "success": 0})
            by_site[r.site_name]["total"] += 1
            if r.success:
                by_site[r.site_name]["success"] += 1
        
        return {
            "total_auths": total,
            "success_count": success,
            "success_rate": (success / total * 100) if total > 0 else 0,
            "by_type": by_type,
            "by_site": dict(sorted(by_site.items(), key=lambda x: -x[1]["total"])[:10]),
            "voided_count": sum(1 for r in self._results if r.voided),
            "avg_amount": sum(r.amount for r in self._results) / total if total > 0 else 0
        }
    
    def is_auth_only_mode(self) -> bool:
        """Check if auth-only mode is enabled."""
        return self._state.get("auth_only_mode", False)
    
    def set_auth_only_mode(self, enabled: bool):
        """Set auth-only mode and persist."""
        self._state["auth_only_mode"] = enabled
        self._save_state()
        logger.info(f"Auth-only mode {'enabled' if enabled else 'disabled'}")


# Export
__all__ = [
    'AuthType',
    'AuthSite',
    'AuthResult',
    'AuthSitesDatabase',
    'AuthModeManager'
]
