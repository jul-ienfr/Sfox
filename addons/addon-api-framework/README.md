# API Framework Addon

**Version**: 1.0.0
**Author**: Swiftfox Team
**License**: MIT

## Overview

The API Framework addon provides a generic, reusable API infrastructure for building REST APIs with FastAPI. It includes authentication (JWT + API keys), rate limiting, WebSocket support, and security utilities.

## Features

### 1. Authentication Manager
- **JWT Tokens**: Create and verify JWT tokens
- **API Keys**: Generate and manage API keys
- **Token Revocation**: Revoke compromised tokens
- **Scope-Based Permissions**: Fine-grained access control
- **Expiration Management**: Configurable token/key expiration

### 2. WebSocket Manager
- **Connection Management**: Handle multiple WebSocket connections
- **Broadcasting**: Send messages to all connected clients
- **Individual Messaging**: Send to specific connections
- **Connection Tracking**: Monitor active connections

### 3. Rate Limiter
- **Flexible Limiting**: Per-client rate limiting
- **Time Windows**: Configurable time windows
- **Automatic Cleanup**: Remove old entries automatically
- **Remaining Quota**: Check remaining requests

### 4. Security Utilities
- **Password Hashing**: PBKDF2-based password hashing
- **Password Verification**: Secure password comparison
- **Client Identification**: Extract client IDs from requests

## Installation

```bash
cd addons/addon-api-framework
pip install -r requirements.txt
```

## Quick Start

### Authentication

```python
from addon_api_framework import create_auth_manager

# Create auth manager
auth = create_auth_manager(
    jwt_secret="your-secret-key",
    jwt_expiration_hours=24
)

# Create JWT token
token = auth.create_token("user123", scopes=["read", "write"])

# Verify token
try:
    payload = auth.verify_token(token)
    print(f"User: {payload['sub']}")
    print(f"Scopes: {payload['scopes']}")
except Exception as e:
    print(f"Invalid token: {e}")

# Create API key
api_key = auth.create_api_key("my-app", expires_days=30)
print(f"API Key: {api_key}")

# Verify API key
is_valid = auth.verify_api_key(api_key)
print(f"Valid: {is_valid}")
```

### WebSocket Manager

```python
from addon_api_framework import WebSocketManager
from fastapi import FastAPI, WebSocket

app = FastAPI()
ws_manager = WebSocketManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await ws_manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            # Broadcast to all clients
            await ws_manager.broadcast({
                "event": "message",
                "data": data
            })
    except:
        ws_manager.disconnect(websocket)
```

### Rate Limiting

```python
from addon_api_framework import RateLimiterManager, get_client_id
from fastapi import FastAPI, Request, HTTPException

app = FastAPI()
rate_limiter = RateLimiterManager()

@app.get("/api/data")
async def get_data(request: Request):
    client_id = get_client_id(request)

    # Allow 100 requests per minute
    if not rate_limiter.is_allowed(client_id, max_requests=100, window_seconds=60):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    return {"data": "your data"}
```

### Complete FastAPI Integration

```python
from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from addon_api_framework import AuthManager, APIConfig, RateLimiterManager

app = FastAPI()
security = HTTPBearer()
config = APIConfig(jwt_secret="your-secret")
auth = AuthManager(config)
rate_limiter = RateLimiterManager()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    return auth.verify_token(token)

@app.post("/api/auth/token")
async def login(username: str, password: str):
    # Verify credentials (implement your logic)
    if username == "admin" and password == "admin":
        token = auth.create_token(username, scopes=["read", "write"])
        return {"access_token": token, "token_type": "bearer"}
    raise HTTPException(status_code=401, detail="Invalid credentials")

@app.get("/api/protected")
async def protected_route(user: dict = Depends(get_current_user)):
    return {"message": f"Hello {user['sub']}!", "scopes": user['scopes']}
```

## Configuration

### API Configuration

```python
from addon_api_framework import APIConfig

config = APIConfig(
    # JWT Settings
    jwt_secret="your-secret-key",
    jwt_algorithm="HS256",
    jwt_expiration_hours=24,

    # API Key Settings
    api_key_length=32,
    allow_api_keys=True,

    # Rate Limiting
    rate_limit_enabled=True,
    rate_limit_default="100/minute",
    rate_limit_auth="200/minute",

    # CORS
    cors_enabled=True,
    cors_origins=["*"],
    cors_methods=["*"],
    cors_headers=["*"],

    # Security
    require_auth=True
)
```

## Security Best Practices

### JWT Tokens
1. Use strong secret keys (at least 32 bytes)
2. Set appropriate expiration times
3. Implement token refresh mechanism
4. Revoke tokens on logout
5. Use HTTPS in production

### API Keys
1. Generate unique keys per client
2. Set expiration dates
3. Store keys securely (hash them)
4. Implement key rotation
5. Monitor key usage

### Rate Limiting
1. Set appropriate limits per endpoint
2. Use stricter limits for sensitive operations
3. Consider user tiers (free, premium, etc.)
4. Log rate limit violations
5. Implement progressive penalties

### Password Security
1. Always hash passwords (never store plain text)
2. Use strong salt (generated per password)
3. Use secure comparison (hmac.compare_digest)
4. Implement password strength requirements
5. Consider adding 2FA

## API Reference

### AuthManager

```python
class AuthManager:
    def __init__(self, config: APIConfig)
    def create_token(self, user_id: str, scopes: List[str] = None) -> str
    def verify_token(self, token: str) -> Dict[str, Any]
    def revoke_token(self, token: str) -> None
    def create_api_key(self, name: str, expires_days: Optional[int] = None) -> str
    def verify_api_key(self, key: str) -> bool
    def revoke_api_key(self, key: str) -> None
    def check_scope(self, token_payload: Dict[str, Any], required_scope: str) -> bool
```

### WebSocketManager

```python
class WebSocketManager:
    def __init__(self)
    async def connect(self, websocket) -> None
    def disconnect(self, websocket) -> None
    async def send_message(self, message: Dict[str, Any], websocket) -> None
    async def broadcast(self, message: Dict[str, Any]) -> None
    def get_connection_count(self) -> int
```

### RateLimiterManager

```python
class RateLimiterManager:
    def __init__(self)
    def is_allowed(self, client_id: str, max_requests: int, window_seconds: int) -> bool
    def reset(self, client_id: str) -> None
    def get_remaining(self, client_id: str, max_requests: int, window_seconds: int) -> int
```

## Examples

Check the `examples/` directory for complete working examples:
- `example_auth.py`: Authentication examples
- `example_websocket.py`: WebSocket examples
- `example_rate_limiting.py`: Rate limiting examples
- `example_full_api.py`: Complete API with all features

## Dependencies

- Python 3.8+
- FastAPI
- PyJWT
- python-jose (optional, for additional JWT features)
- passlib (optional, for enhanced password hashing)

## Testing

```bash
pytest tests/
```

## Contributing

Contributions are welcome! Please submit pull requests or open issues on the main Swiftfox repository.

## License

MIT License - See LICENSE file for details.
