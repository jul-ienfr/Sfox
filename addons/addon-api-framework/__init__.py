"""
API Framework Addon for Swiftfox

This addon provides a generic API framework with authentication, rate limiting,
WebSocket support, and security utilities that can be reused across different addons.

Modules:
    - framework: Core API framework with auth, rate limiting, and WebSocket

Features:
    - JWT Authentication
    - API Key Management
    - Rate Limiting
    - WebSocket Manager
    - CORS Configuration
    - Security Utilities

Author: Swiftfox Team
Version: 1.0.0
"""

try:
    from .framework import (
        AuthManager,
        WebSocketManager,
        RateLimiterManager,
        APIConfig,
        create_auth_manager,
        get_client_id,
        hash_password,
        verify_password
    )
except Exception:
    pass


__all__ = [
    # Core Classes
    "AuthManager",
    "WebSocketManager",
    "RateLimiterManager",
    "APIConfig",

    # Factory Functions
    "create_auth_manager",

    # Utilities
    "get_client_id",
    "hash_password",
    "verify_password"
]

__version__ = "1.0.0"
