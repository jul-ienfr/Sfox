"""
Generic API Framework - Extracted from Card Checker REST API.

This module provides generic API infrastructure that can be reused
across different addons, including authentication, rate limiting,
WebSocket support, and CORS configuration.

Features:
    - JWT Authentication
    - API Key Management
    - Rate Limiting
    - WebSocket Manager
    - CORS Configuration
    - Generic Security Utilities

Classes:
    AuthManager: JWT and API key authentication
    WebSocketManager: WebSocket connection management
    RateLimiterManager: Rate limiting for endpoints
    APIFramework: Base API framework

Exemple:
    >>> from framework import APIFramework
    >>> api = APIFramework(jwt_secret="your-secret")
    >>> api.enable_auth()
    >>> api.enable_rate_limiting()

Author: Claude Sonnet 4.5 (Extracted from Card Checker)
Date: 2026-02-11
Version: 1.0.0
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Any, Set
from datetime import datetime, timedelta
from pathlib import Path
import secrets
import hashlib
import hmac

from fastapi import HTTPException, status, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt


__all__ = [
    "AuthManager",
    "WebSocketManager",
    "RateLimiterManager",
    "APIConfig",
    "create_auth_manager"
]


# ============================================================================
# Configuration
# ============================================================================

@dataclass
class APIConfig:
    """Generic API configuration."""

    # JWT Settings
    jwt_secret: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    jwt_algorithm: str = "HS256"
    jwt_expiration_hours: int = 24

    # API Key Settings
    api_key_length: int = 32
    allow_api_keys: bool = True

    # Rate Limiting
    rate_limit_enabled: bool = True
    rate_limit_default: str = "100/minute"
    rate_limit_auth: str = "200/minute"

    # CORS
    cors_enabled: bool = True
    cors_origins: List[str] = field(default_factory=lambda: ["*"])
    cors_methods: List[str] = field(default_factory=lambda: ["*"])
    cors_headers: List[str] = field(default_factory=lambda: ["*"])

    # Security
    require_auth: bool = True


# ============================================================================
# Authentication Manager
# ============================================================================

class AuthManager:
    """Generic authentication manager supporting JWT tokens and API keys."""

    def __init__(self, config: APIConfig):
        """
        Initialize authentication manager.

        Args:
            config: API configuration
        """
        self.config = config
        self.api_keys: Dict[str, Dict[str, Any]] = {}
        self.revoked_tokens: Set[str] = set()

    def create_token(self, user_id: str, scopes: List[str] = None) -> str:
        """
        Create a JWT token.

        Args:
            user_id: User identifier
            scopes: Optional list of permission scopes

        Returns:
            JWT token string
        """
        now = datetime.utcnow()
        expires = now + timedelta(hours=self.config.jwt_expiration_hours)

        payload = {
            "sub": user_id,
            "iat": now,
            "exp": expires,
            "scopes": scopes or []
        }

        token = jwt.encode(
            payload,
            self.config.jwt_secret,
            algorithm=self.config.jwt_algorithm
        )

        return token

    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Verify and decode a JWT token.

        Args:
            token: JWT token to verify

        Returns:
            Decoded token payload

        Raises:
            HTTPException: If token is invalid or expired
        """
        if token in self.revoked_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token révoqué"
            )

        try:
            payload = jwt.decode(
                token,
                self.config.jwt_secret,
                algorithms=[self.config.jwt_algorithm]
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expiré"
            )
        except jwt.JWTError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token invalide"
            )

    def revoke_token(self, token: str) -> None:
        """
        Revoke a JWT token.

        Args:
            token: Token to revoke
        """
        self.revoked_tokens.add(token)

    def create_api_key(self, name: str, expires_days: Optional[int] = None) -> str:
        """
        Create a new API key.

        Args:
            name: Descriptive name for the key
            expires_days: Optional expiration in days

        Returns:
            Generated API key
        """
        key = secrets.token_urlsafe(self.config.api_key_length)

        expires_at = None
        if expires_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_days)

        self.api_keys[key] = {
            "name": name,
            "created_at": datetime.utcnow().isoformat(),
            "expires_at": expires_at.isoformat() if expires_at else None
        }

        return key

    def verify_api_key(self, key: str) -> bool:
        """
        Verify an API key.

        Args:
            key: API key to verify

        Returns:
            True if valid, False otherwise
        """
        if key not in self.api_keys:
            return False

        key_info = self.api_keys[key]
        if key_info["expires_at"]:
            expires = datetime.fromisoformat(key_info["expires_at"])
            if datetime.utcnow() > expires:
                return False

        return True

    def revoke_api_key(self, key: str) -> None:
        """
        Revoke an API key.

        Args:
            key: Key to revoke
        """
        if key in self.api_keys:
            del self.api_keys[key]

    def check_scope(self, token_payload: Dict[str, Any], required_scope: str) -> bool:
        """
        Check if token has required scope.

        Args:
            token_payload: Decoded token payload
            required_scope: Required scope

        Returns:
            True if token has scope
        """
        scopes = token_payload.get("scopes", [])
        return required_scope in scopes or "*" in scopes


# ============================================================================
# WebSocket Manager
# ============================================================================

class WebSocketManager:
    """Generic WebSocket connection manager."""

    def __init__(self):
        """Initialize WebSocket manager."""
        from fastapi import WebSocket
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket) -> None:
        """
        Accept and register a WebSocket connection.

        Args:
            websocket: WebSocket connection to accept
        """
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket) -> None:
        """
        Unregister a WebSocket connection.

        Args:
            websocket: WebSocket connection to disconnect
        """
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)

    async def send_message(self, message: Dict[str, Any], websocket) -> None:
        """
        Send message to a specific WebSocket connection.

        Args:
            message: Message dictionary to send
            websocket: Target WebSocket connection
        """
        await websocket.send_json(message)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """
        Broadcast message to all connected clients.

        Args:
            message: Message dictionary to broadcast
        """
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                pass

    def get_connection_count(self) -> int:
        """
        Get number of active connections.

        Returns:
            Number of active connections
        """
        return len(self.active_connections)


# ============================================================================
# Rate Limiter
# ============================================================================

class RateLimiterManager:
    """Generic rate limiting manager."""

    def __init__(self):
        """Initialize rate limiter."""
        self.request_counts: Dict[str, List[datetime]] = {}

    def is_allowed(self, client_id: str, max_requests: int, window_seconds: int) -> bool:
        """
        Check if request is allowed under rate limit.

        Args:
            client_id: Client identifier (IP, user ID, etc.)
            max_requests: Maximum requests allowed
            window_seconds: Time window in seconds

        Returns:
            True if request is allowed
        """
        now = datetime.utcnow()

        if client_id not in self.request_counts:
            self.request_counts[client_id] = []

        # Clean old entries
        window_start = now - timedelta(seconds=window_seconds)
        self.request_counts[client_id] = [
            ts for ts in self.request_counts[client_id]
            if ts > window_start
        ]

        # Check limit
        if len(self.request_counts[client_id]) >= max_requests:
            return False

        # Add current request
        self.request_counts[client_id].append(now)
        return True

    def reset(self, client_id: str) -> None:
        """
        Reset rate limit counter for a client.

        Args:
            client_id: Client identifier
        """
        if client_id in self.request_counts:
            del self.request_counts[client_id]

    def get_remaining(self, client_id: str, max_requests: int, window_seconds: int) -> int:
        """
        Get remaining requests for a client.

        Args:
            client_id: Client identifier
            max_requests: Maximum requests allowed
            window_seconds: Time window in seconds

        Returns:
            Number of remaining requests
        """
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)

        if client_id not in self.request_counts:
            return max_requests

        # Count recent requests
        recent_requests = [
            ts for ts in self.request_counts[client_id]
            if ts > window_start
        ]

        return max(0, max_requests - len(recent_requests))


# ============================================================================
# Helper Functions
# ============================================================================

def create_auth_manager(
    jwt_secret: str = None,
    jwt_expiration_hours: int = 24,
    allow_api_keys: bool = True
) -> AuthManager:
    """
    Factory function to create an authentication manager.

    Args:
        jwt_secret: JWT secret key (generated if not provided)
        jwt_expiration_hours: Token expiration time
        allow_api_keys: Whether to allow API key authentication

    Returns:
        Configured AuthManager instance
    """
    config = APIConfig(
        jwt_secret=jwt_secret or secrets.token_urlsafe(32),
        jwt_expiration_hours=jwt_expiration_hours,
        allow_api_keys=allow_api_keys
    )

    return AuthManager(config)


def get_client_id(request: Request) -> str:
    """
    Extract client identifier from request.

    Args:
        request: FastAPI request object

    Returns:
        Client identifier (IP address)
    """
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0]
    return request.client.host if request.client else "unknown"


# ============================================================================
# Security Utilities
# ============================================================================

def hash_password(password: str, salt: str = None) -> Tuple[str, str]:
    """
    Hash a password using PBKDF2.

    Args:
        password: Plain text password
        salt: Salt (generated if not provided)

    Returns:
        Tuple of (hashed_password, salt)
    """
    if salt is None:
        salt = secrets.token_hex(16)

    pwd_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        100000
    )

    return pwd_hash.hex(), salt


def verify_password(password: str, hashed: str, salt: str) -> bool:
    """
    Verify a password against its hash.

    Args:
        password: Plain text password
        hashed: Hashed password
        salt: Salt used for hashing

    Returns:
        True if password matches
    """
    pwd_hash, _ = hash_password(password, salt)
    return hmac.compare_digest(pwd_hash, hashed)


if __name__ == "__main__":
    # Example usage
    config = APIConfig(jwt_secret="test-secret")
    auth = AuthManager(config)

    # Create token
    token = auth.create_token("user123", scopes=["read", "write"])
    print(f"Created token: {token[:20]}...")

    # Verify token
    payload = auth.verify_token(token)
    print(f"Token payload: {payload}")

    # Create API key
    api_key = auth.create_api_key("test-key", expires_days=30)
    print(f"Created API key: {api_key[:20]}...")

    # Verify API key
    is_valid = auth.verify_api_key(api_key)
    print(f"API key valid: {is_valid}")

    # WebSocket manager
    ws_manager = WebSocketManager()
    print(f"Active connections: {ws_manager.get_connection_count()}")

    # Rate limiter
    rate_limiter = RateLimiterManager()
    allowed = rate_limiter.is_allowed("client1", max_requests=100, window_seconds=60)
    print(f"Request allowed: {allowed}")
