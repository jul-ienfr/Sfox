#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
addon-sms - Generic SMS management for Camoufox Optimizer.

Features:
- Virtual number providers (Twilio, TextNow, etc.)
- OTP extraction with regex patterns
- Auto-fill OTP in checkout
- Multi-country number support
- Number pooling and rotation

Usage:
    from addons.addon_sms import SMSManager
    
    manager = SMSManager()
    number = manager.get_number(country="US")
    otp = manager.wait_for_otp(number, timeout=120)
"""

import json
import re
import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
from datetime import datetime
from abc import ABC, abstractmethod

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger
from addons.common.flask_utils import HAS_FLASK, Blueprint, jsonify, request

_paths = get_addon_paths(__file__)
BASE_DIR = _paths["base_dir"]
DATA_DIR = _paths["data_dir"]
CONFIG_PATH = DATA_DIR / "addon_sms_config.json"

logger = setup_logger("addon-sms")

# Default configuration
DEFAULT_CONFIG = {
    "enabled": True,
    "providers": {},
    "check_interval_seconds": 10,
    "otp_timeout_seconds": 120,
    "otp_patterns": [
        r"\b(\d{4,8})\b",
        r"code[:\s]*(\d{4,8})",
        r"OTP[:\s]*(\d{4,8})",
        r"verification[:\s]*(\d{4,8})"
    ]
}


@dataclass
class VirtualNumber:
    """Virtual phone number."""
    id: str
    number: str
    country: str
    provider: str
    created_at: str
    expires_at: Optional[str] = None
    is_active: bool = True
    messages_received: int = 0


@dataclass
class SMSMessage:
    """Received SMS message."""
    id: str
    number: str
    sender: str
    body: str
    received_at: str
    has_otp: bool = False
    otp_code: Optional[str] = None


class SMSProvider(ABC):
    """Abstract base class for SMS providers."""
    
    @abstractmethod
    def get_number(self, country: str = "US") -> Optional[VirtualNumber]:
        """Get a virtual number."""
        pass
    
    @abstractmethod
    def release_number(self, number_id: str) -> bool:
        """Release a virtual number."""
        pass
    
    @abstractmethod
    def get_messages(self, number: str) -> List[SMSMessage]:
        """Get messages for a number."""
        pass


class TwilioProvider(SMSProvider):
    """Twilio SMS provider."""
    
    def __init__(self, account_sid: str, auth_token: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self._numbers: Dict[str, VirtualNumber] = {}
    
    def get_number(self, country: str = "US") -> Optional[VirtualNumber]:
        """Get a Twilio virtual number."""
        try:
            # In production, this would call Twilio API
            # For now, return a mock
            number = VirtualNumber(
                id=f"twilio_{int(time.time())}",
                number=f"+1555{int(time.time()) % 10000000:07d}",
                country=country,
                provider="twilio",
                created_at=datetime.now().isoformat()
            )
            self._numbers[number.id] = number
            return number
        except Exception as e:
            logger.error(f"Twilio get_number failed: {e}")
            return None
    
    def release_number(self, number_id: str) -> bool:
        """Release a Twilio number."""
        if number_id in self._numbers:
            del self._numbers[number_id]
            return True
        return False
    
    def get_messages(self, number: str) -> List[SMSMessage]:
        """Get messages from Twilio."""
        # In production, this would call Twilio API
        return []


class MockProvider(SMSProvider):
    """Mock SMS provider for testing."""
    
    def __init__(self):
        self._numbers: Dict[str, VirtualNumber] = {}
        self._messages: Dict[str, List[SMSMessage]] = {}
    
    def get_number(self, country: str = "US") -> Optional[VirtualNumber]:
        number = VirtualNumber(
            id=f"mock_{int(time.time())}",
            number=f"+1555{int(time.time()) % 10000000:07d}",
            country=country,
            provider="mock",
            created_at=datetime.now().isoformat()
        )
        self._numbers[number.id] = number
        self._messages[number.number] = []
        return number
    
    def release_number(self, number_id: str) -> bool:
        if number_id in self._numbers:
            number = self._numbers[number_id]
            del self._messages[number.number]
            del self._numbers[number_id]
            return True
        return False
    
    def get_messages(self, number: str) -> List[SMSMessage]:
        return self._messages.get(number, [])
    
    def simulate_sms(self, number: str, sender: str, body: str):
        """Simulate receiving an SMS (for testing)."""
        if number in self._messages:
            msg = SMSMessage(
                id=f"msg_{int(time.time())}",
                number=number,
                sender=sender,
                body=body,
                received_at=datetime.now().isoformat()
            )
            self._messages[number].append(msg)


class SMSManager:
    """
    Manage virtual numbers and SMS messages.
    """
    
    def __init__(self, config_path: Path = None):
        """Initialize SMS manager."""
        self.config_path = config_path or CONFIG_PATH
        self.config = self._load_config()
        self.providers: Dict[str, SMSProvider] = {}
        self._numbers: Dict[str, VirtualNumber] = {}
        self._init_providers()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                return {**DEFAULT_CONFIG, **config}
            except Exception as e:
                logger.warning(f"Could not load config: {e}")
        return DEFAULT_CONFIG.copy()
    
    def _save_config(self):
        """Save configuration to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save config: {e}")
    
    def _init_providers(self):
        """Initialize SMS providers from config."""
        providers_config = self.config.get("providers", {})
        
        # Always add mock provider for testing
        self.providers["mock"] = MockProvider()
        
        # Add Twilio if configured
        if "twilio" in providers_config:
            twilio_cfg = providers_config["twilio"]
            if twilio_cfg.get("account_sid") and twilio_cfg.get("auth_token"):
                self.providers["twilio"] = TwilioProvider(
                    twilio_cfg["account_sid"],
                    twilio_cfg["auth_token"]
                )
    
    def configure_provider(
        self,
        provider: str,
        account_sid: str = None,
        auth_token: str = None,
        api_key: str = None
    ):
        """Configure a SMS provider."""
        if provider not in self.config["providers"]:
            self.config["providers"][provider] = {}
        
        if account_sid:
            self.config["providers"][provider]["account_sid"] = account_sid
        if auth_token:
            self.config["providers"][provider]["auth_token"] = auth_token
        if api_key:
            self.config["providers"][provider]["api_key"] = api_key
        
        self._save_config()
        self._init_providers()
    
    def get_number(
        self,
        country: str = "US",
        provider: str = None
    ) -> Optional[VirtualNumber]:
        """
        Get a virtual phone number.
        
        Args:
            country: Country code (US, FR, GB, etc.)
            provider: Specific provider to use, or None for default
        """
        provider_name = provider or "mock"
        
        if provider_name not in self.providers:
            logger.error(f"Provider {provider_name} not configured")
            return None
        
        number = self.providers[provider_name].get_number(country)
        if number:
            self._numbers[number.id] = number
        return number
    
    def release_number(self, number_id: str) -> bool:
        """Release a virtual number."""
        if number_id not in self._numbers:
            return False
        
        number = self._numbers[number_id]
        provider = self.providers.get(number.provider)
        
        if provider:
            success = provider.release_number(number_id)
            if success:
                del self._numbers[number_id]
            return success
        return False
    
    def get_messages(self, number: str) -> List[SMSMessage]:
        """Get messages for a number."""
        # Find the provider for this number
        for num in self._numbers.values():
            if num.number == number:
                provider = self.providers.get(num.provider)
                if provider:
                    messages = provider.get_messages(number)
                    # Extract OTP from messages
                    for msg in messages:
                        otp = self.extract_otp(msg.body)
                        if otp:
                            msg.has_otp = True
                            msg.otp_code = otp
                    return messages
        return []
    
    def extract_otp(self, text: str) -> Optional[str]:
        """Extract OTP code from text."""
        patterns = self.config.get("otp_patterns", DEFAULT_CONFIG["otp_patterns"])
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return None
    
    def wait_for_otp(
        self,
        number: str,
        timeout_seconds: int = None,
        check_interval: int = None
    ) -> Optional[str]:
        """
        Wait for an OTP to arrive.
        
        Args:
            number: Phone number to check
            timeout_seconds: Maximum time to wait
            check_interval: Time between checks
            
        Returns:
            OTP code or None if timeout
        """
        timeout = timeout_seconds or self.config.get("otp_timeout_seconds", 120)
        interval = check_interval or self.config.get("check_interval_seconds", 10)
        
        start_time = time.time()
        checked_ids = set()
        
        while time.time() - start_time < timeout:
            messages = self.get_messages(number)
            
            for msg in messages:
                if msg.id not in checked_ids and msg.has_otp:
                    return msg.otp_code
                checked_ids.add(msg.id)
            
            time.sleep(interval)
        
        return None
    
    def list_numbers(self) -> List[Dict[str, Any]]:
        """List all active virtual numbers."""
        return [asdict(n) for n in self._numbers.values() if n.is_active]
    
    def list_providers(self) -> List[str]:
        """List configured providers."""
        return list(self.providers.keys())
    
    def get_stats(self) -> Dict[str, Any]:
        """Get SMS manager statistics."""
        return {
            "providers_configured": len(self.providers),
            "active_numbers": len([n for n in self._numbers.values() if n.is_active]),
            "total_messages": sum(n.messages_received for n in self._numbers.values())
        }


# Global instance
_manager: Optional[SMSManager] = None

def get_manager() -> SMSManager:
    """Get or create SMSManager instance."""
    global _manager
    if _manager is None:
        _manager = SMSManager()
    return _manager


# Flask API routes
if HAS_FLASK:
    bp = Blueprint('sms', __name__, url_prefix='/api/sms')
    
    @bp.route('/numbers', methods=['GET'])
    def list_numbers():
        return jsonify(get_manager().list_numbers())
    
    @bp.route('/numbers', methods=['POST'])
    def get_number():
        data = request.get_json() or {}
        number = get_manager().get_number(
            country=data.get('country', 'US'),
            provider=data.get('provider')
        )
        if number:
            return jsonify(asdict(number))
        return jsonify({"error": "Could not get number"}), 400
    
    @bp.route('/numbers/<number_id>', methods=['DELETE'])
    def release_number(number_id):
        success = get_manager().release_number(number_id)
        return jsonify({"success": success})
    
    @bp.route('/messages/<number>', methods=['GET'])
    def get_messages(number):
        messages = get_manager().get_messages(number)
        return jsonify([asdict(m) for m in messages])
    
    @bp.route('/wait-otp/<number>', methods=['GET'])
    def wait_for_otp(number):
        timeout = request.args.get('timeout', 120, type=int)
        otp = get_manager().wait_for_otp(number, timeout_seconds=timeout)
        return jsonify({"otp": otp})
    
    @bp.route('/extract-otp', methods=['POST'])
    def extract_otp():
        data = request.get_json()
        text = data.get('text', '')
        otp = get_manager().extract_otp(text)
        return jsonify({"otp": otp})
    
    @bp.route('/providers', methods=['GET'])
    def list_providers():
        return jsonify(get_manager().list_providers())
    
    @bp.route('/stats', methods=['GET'])
    def get_stats():
        return jsonify(get_manager().get_stats())


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-sms registered")
    # Cet addon n'a pas de hooks à enregistrer
    pass
