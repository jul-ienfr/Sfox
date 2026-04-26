"""
Example: API Framework Usage

This example demonstrates how to use the API Framework addon
for authentication, rate limiting, and WebSocket support.
"""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from framework import (
    create_auth_manager,
    WebSocketManager,
    RateLimiterManager,
    hash_password,
    verify_password
)


def example_authentication():
    """Demonstrate authentication features."""
    print("=== Authentication Examples ===\n")

    # Create auth manager
    auth = create_auth_manager(
        jwt_secret="example-secret-key",
        jwt_expiration_hours=24
    )

    # Example 1: Create JWT token
    print("1. Creating JWT token...")
    token = auth.create_token("user123", scopes=["read", "write", "admin"])
    print(f"   Token: {token[:50]}...\n")

    # Example 2: Verify JWT token
    print("2. Verifying JWT token...")
    try:
        payload = auth.verify_token(token)
        print(f"   User ID: {payload['sub']}")
        print(f"   Scopes: {payload['scopes']}")
        print(f"   Issued at: {payload['iat']}")
        print(f"   Expires at: {payload['exp']}\n")
    except Exception as e:
        print(f"   Error: {e}\n")

    # Example 3: Check scope
    print("3. Checking scopes...")
    has_read = auth.check_scope(payload, "read")
    has_delete = auth.check_scope(payload, "delete")
    print(f"   Has 'read' scope: {has_read}")
    print(f"   Has 'delete' scope: {has_delete}\n")

    # Example 4: Revoke token
    print("4. Revoking token...")
    auth.revoke_token(token)
    try:
        auth.verify_token(token)
        print("   Token still valid (unexpected!)\n")
    except Exception as e:
        print(f"   Token revoked successfully: {e}\n")

    # Example 5: Create API key
    print("5. Creating API key...")
    api_key = auth.create_api_key("my-application", expires_days=30)
    print(f"   API Key: {api_key}\n")

    # Example 6: Verify API key
    print("6. Verifying API key...")
    is_valid = auth.verify_api_key(api_key)
    print(f"   Valid: {is_valid}\n")

    # Example 7: Revoke API key
    print("7. Revoking API key...")
    auth.revoke_api_key(api_key)
    is_valid = auth.verify_api_key(api_key)
    print(f"   Valid after revocation: {is_valid}\n")


def example_rate_limiting():
    """Demonstrate rate limiting features."""
    print("=== Rate Limiting Examples ===\n")

    rate_limiter = RateLimiterManager()

    # Example 1: Check rate limit
    print("1. Testing rate limit (100 requests/minute)...")
    client_id = "client-123"

    allowed_count = 0
    denied_count = 0

    for i in range(120):
        if rate_limiter.is_allowed(client_id, max_requests=100, window_seconds=60):
            allowed_count += 1
        else:
            denied_count += 1

    print(f"   Allowed: {allowed_count}")
    print(f"   Denied: {denied_count}\n")

    # Example 2: Check remaining quota
    print("2. Checking remaining quota...")
    remaining = rate_limiter.get_remaining(client_id, max_requests=100, window_seconds=60)
    print(f"   Remaining requests: {remaining}\n")

    # Example 3: Reset rate limit
    print("3. Resetting rate limit...")
    rate_limiter.reset(client_id)
    remaining = rate_limiter.get_remaining(client_id, max_requests=100, window_seconds=60)
    print(f"   Remaining after reset: {remaining}\n")


def example_password_security():
    """Demonstrate password hashing features."""
    print("=== Password Security Examples ===\n")

    # Example 1: Hash password
    print("1. Hashing password...")
    password = "my-secure-password-123"
    hashed, salt = hash_password(password)
    print(f"   Hash: {hashed[:40]}...")
    print(f"   Salt: {salt}\n")

    # Example 2: Verify correct password
    print("2. Verifying correct password...")
    is_valid = verify_password(password, hashed, salt)
    print(f"   Valid: {is_valid}\n")

    # Example 3: Verify incorrect password
    print("3. Verifying incorrect password...")
    is_valid = verify_password("wrong-password", hashed, salt)
    print(f"   Valid: {is_valid}\n")


def example_websocket_manager():
    """Demonstrate WebSocket manager features."""
    print("=== WebSocket Manager Examples ===\n")

    ws_manager = WebSocketManager()

    print("1. WebSocket manager created")
    print(f"   Active connections: {ws_manager.get_connection_count()}\n")

    print("2. WebSocket manager is ready for:")
    print("   - accept connections with connect()")
    print("   - disconnect clients with disconnect()")
    print("   - send messages with send_message()")
    print("   - broadcast to all with broadcast()\n")

    print("   Note: Full WebSocket demo requires running FastAPI server")
    print("   See example_fastapi_integration.py for complete example\n")


def main():
    """Run all examples."""
    print("=" * 60)
    print("API Framework Addon - Examples")
    print("=" * 60)
    print()

    example_authentication()
    example_rate_limiting()
    example_password_security()
    example_websocket_manager()

    print("=" * 60)
    print("All examples completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
