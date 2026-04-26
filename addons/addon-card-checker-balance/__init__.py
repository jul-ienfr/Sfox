"""
addon-card-checker-balance - Balance Discovery Module
======================================================
Discover card balance using various methods.

Features:
- Binary search authorization
- Partial approval detection
- Balance inquiry API (when available)
- Velocity-aware testing
"""

import logging
from typing import Dict, Any, Optional, List, Tuple, Callable
from dataclasses import dataclass
from enum import Enum
import time

# Utilisation des utilitaires communs
from addons.common import setup_logger

__version__ = "1.0.0"
logger = setup_logger("addon-card-checker-balance")


class BalanceMethod(Enum):
    """Balance discovery methods."""
    BINARY_SEARCH = "binary_search"
    PARTIAL_APPROVAL = "partial_approval"
    BALANCE_API = "balance_api"
    VELOCITY_TEST = "velocity_test"
    SMART = "smart"  # Combination of methods


class BalanceResult(Enum):
    """Result of a balance check."""
    SUCCESS = "success"
    PARTIAL = "partial"
    DECLINED = "declined"
    TIMEOUT = "timeout"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass
class BalanceConfig:
    """Configuration for balance discovery."""
    method: BalanceMethod = BalanceMethod.BINARY_SEARCH
    min_amount: float = 0.01
    max_amount: float = 10000.0
    precision: float = 0.01
    max_attempts: int = 20
    timeout_per_attempt_ms: int = 30000
    use_partial_approval: bool = True
    currency: str = "USD"
    cooldown_between_attempts_ms: int = 2000


@dataclass
class BalanceInfo:
    """Balance discovery result."""
    card_id: str
    balance: Optional[float] = None
    balance_min: Optional[float] = None  # Minimum confirmed balance
    balance_max: Optional[float] = None  # Maximum possible balance
    currency: str = "USD"
    method_used: BalanceMethod = BalanceMethod.BINARY_SEARCH
    attempts: int = 0
    confidence: float = 0.0  # 0-100%
    discovered_at: str = ""
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "card_id": self.card_id,
            "balance": self.balance,
            "balance_min": self.balance_min,
            "balance_max": self.balance_max,
            "currency": self.currency,
            "method": self.method_used.value,
            "attempts": self.attempts,
            "confidence": self.confidence,
            "discovered_at": self.discovered_at,
            "error": self.error
        }


class BinarySearchBalanceFinder:
    """Find balance using binary search authorization."""
    
    def __init__(self, config: BalanceConfig):
        self.config = config
    
    def find_balance(
        self,
        card_id: str,
        test_auth_func,  # Function to test an authorization
        initial_min: Optional[float] = None,
        initial_max: Optional[float] = None
    ) -> BalanceInfo:
        """
        Find balance using binary search.
        
        Args:
            card_id: Card identifier
            test_auth_func: Function(amount) -> (approved: bool, partial_amount: float|None)
            initial_min: Starting minimum
            initial_max: Starting maximum
        
        Returns:
            BalanceInfo with discovered balance
        """
        from datetime import datetime
        
        info = BalanceInfo(
            card_id=card_id,
            currency=self.config.currency,
            method_used=BalanceMethod.BINARY_SEARCH,
            discovered_at=datetime.utcnow().isoformat() + "Z"
        )
        
        low = initial_min if initial_min is not None else self.config.min_amount
        high = initial_max if initial_max is not None else self.config.max_amount
        
        last_approved = 0.0
        
        try:
            # First, check if max amount works
            approved, partial = test_auth_func(high)
            info.attempts += 1
            
            if approved:
                # Balance is at least the max
                info.balance = high
                info.balance_min = high
                info.balance_max = None  # Could be higher
                info.confidence = 80.0
                return info
            
            if partial is not None and partial > 0:
                # Partial approval - we found the balance!
                info.balance = partial
                info.balance_min = partial
                info.balance_max = partial
                info.confidence = 95.0
                return info
            
            # Binary search
            while info.attempts < self.config.max_attempts:
                if high - low < self.config.precision:
                    break
                
                mid = (low + high) / 2
                mid = round(mid, 2)  # Round to cents
                
                # Cooldown between attempts
                if self.config.cooldown_between_attempts_ms > 0:
                    time.sleep(self.config.cooldown_between_attempts_ms / 1000)
                
                approved, partial = test_auth_func(mid)
                info.attempts += 1
                
                if approved:
                    # This amount is within balance
                    last_approved = mid
                    low = mid
                    info.balance_min = mid
                elif partial is not None and partial > 0:
                    # Partial approval
                    info.balance = partial
                    info.balance_min = partial
                    info.balance_max = partial
                    info.confidence = 95.0
                    return info
                else:
                    # Declined - balance is less than mid
                    high = mid
                    info.balance_max = mid
            
            # Final result
            info.balance = last_approved
            info.balance_min = low
            info.balance_max = high
            
            # Calculate confidence based on precision
            range_size = high - low
            if range_size <= self.config.precision:
                info.confidence = 95.0
            elif range_size <= self.config.precision * 10:
                info.confidence = 80.0
            elif range_size <= self.config.precision * 100:
                info.confidence = 60.0
            else:
                info.confidence = 40.0
            
        except Exception as e:
            logger.error(f"Balance discovery error: {e}")
            info.error = str(e)
            info.confidence = 0.0
        
        return info


class PartialApprovalDetector:
    """Detect partial approval capabilities and use them for balance discovery."""
    
    # Sites/gateways known to support partial approval
    PARTIAL_APPROVAL_SITES = [
        "amazon", "walmart", "target", "bestbuy",
        "stripe", "square", "shopify"
    ]
    
    def __init__(self, config: BalanceConfig):
        self.config = config
    
    def supports_partial_approval(self, site_name: str) -> bool:
        """Check if a site is known to support partial approval."""
        site_lower = site_name.lower()
        return any(s in site_lower for s in self.PARTIAL_APPROVAL_SITES)
    
    def find_balance_with_partial(
        self,
        card_id: str,
        test_auth_func,
        site_name: str
    ) -> BalanceInfo:
        """
        Find balance using partial approval if available.
        
        This method tries a high amount first, expecting partial approval
        to reveal the actual balance.
        """
        from datetime import datetime
        
        info = BalanceInfo(
            card_id=card_id,
            currency=self.config.currency,
            method_used=BalanceMethod.PARTIAL_APPROVAL,
            discovered_at=datetime.utcnow().isoformat() + "Z"
        )
        
        if not self.supports_partial_approval(site_name):
            info.error = "Site does not support partial approval"
            return info
        
        # Test amounts from high to low
        test_amounts = [
            self.config.max_amount,
            self.config.max_amount * 0.5,
            self.config.max_amount * 0.1,
            100.0,
            50.0,
            20.0
        ]
        
        for amount in test_amounts:
            if info.attempts >= self.config.max_attempts:
                break
            
            try:
                approved, partial = test_auth_func(amount)
                info.attempts += 1
                
                if partial is not None and partial > 0:
                    info.balance = partial
                    info.balance_min = partial
                    info.balance_max = partial
                    info.confidence = 95.0
                    return info
                
                if approved:
                    # Full amount approved, balance is at least this
                    info.balance_min = amount
                    if amount == self.config.max_amount:
                        info.balance = amount
                        info.confidence = 80.0
                        return info
                
            except Exception as e:
                logger.warning(f"Partial approval test error: {e}")
            
            # Cooldown
            if self.config.cooldown_between_attempts_ms > 0:
                time.sleep(self.config.cooldown_between_attempts_ms / 1000)
        
        info.confidence = 30.0
        return info


class BalanceManager:
    """Main balance discovery manager."""
    
    def __init__(self, config: Optional[BalanceConfig] = None):
        self.config = config or BalanceConfig()
        self._binary_finder = BinarySearchBalanceFinder(self.config)
        self._partial_detector = PartialApprovalDetector(self.config)
        self._cache: Dict[str, BalanceInfo] = {}
    
    def discover_balance(
        self,
        card_id: str,
        test_auth_func,
        site_name: str = "",
        method: Optional[BalanceMethod] = None
    ) -> BalanceInfo:
        """
        Discover balance using the best available method.
        
        Args:
            card_id: Card identifier
            test_auth_func: Function(amount) -> (approved, partial_amount)
            site_name: Site name (for method selection)
            method: Force a specific method
        
        Returns:
            BalanceInfo with results
        """
        used_method = method or self.config.method
        
        if used_method == BalanceMethod.SMART:
            # Try partial approval first if site supports it
            if self._partial_detector.supports_partial_approval(site_name):
                info = self._partial_detector.find_balance_with_partial(
                    card_id, test_auth_func, site_name
                )
                if info.balance is not None:
                    self._cache[card_id] = info
                    return info
            
            # Fall back to binary search
            used_method = BalanceMethod.BINARY_SEARCH
        
        if used_method == BalanceMethod.PARTIAL_APPROVAL:
            info = self._partial_detector.find_balance_with_partial(
                card_id, test_auth_func, site_name
            )
        else:
            info = self._binary_finder.find_balance(card_id, test_auth_func)
        
        self._cache[card_id] = info
        return info
    
    def get_cached_balance(self, card_id: str) -> Optional[BalanceInfo]:
        """Get cached balance for a card."""
        return self._cache.get(card_id)
    
    def clear_cache(self, card_id: Optional[str] = None):
        """Clear balance cache."""
        if card_id:
            self._cache.pop(card_id, None)
        else:
            self._cache.clear()
    
    def estimate_attempts_needed(
        self,
        min_amount: float,
        max_amount: float,
        precision: float
    ) -> int:
        """Estimate number of attempts needed for binary search."""
        import math
        
        if max_amount <= min_amount:
            return 1
        
        range_size = max_amount - min_amount
        steps = range_size / precision
        
        return int(math.ceil(math.log2(steps))) + 1
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get balance discovery statistics."""
        if not self._cache:
            return {"total": 0}
        
        balances = [i.balance for i in self._cache.values() if i.balance is not None]
        
        return {
            "total": len(self._cache),
            "discovered": len(balances),
            "avg_balance": sum(balances) / len(balances) if balances else 0,
            "min_balance": min(balances) if balances else 0,
            "max_balance": max(balances) if balances else 0,
            "avg_attempts": sum(i.attempts for i in self._cache.values()) / len(self._cache),
            "avg_confidence": sum(i.confidence for i in self._cache.values()) / len(self._cache)
        }


# Main instance
balance_config = BalanceConfig()
balance_manager = BalanceManager(balance_config)


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info(f"addon-card-checker-balance v{__version__} registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass


__all__ = [
    'BalanceManager',
    'BinarySearchBalanceFinder',
    'PartialApprovalDetector',
    'BalanceConfig',
    'BalanceInfo',
    'BalanceMethod',
    'BalanceResult',
    'balance_manager',
    'register'
]
