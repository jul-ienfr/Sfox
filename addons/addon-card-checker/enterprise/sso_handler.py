
logger = logging.getLogger("addon-card-checker.sso_handler")
"""
SSO Handler - Single Sign-On integration for enterprise authentication.
Supports SAML, OAuth2 (Google, Microsoft, Okta).
"""

import json
import hashlib
import secrets
import base64
import urllib.parse
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from enum import Enum
from dataclasses import dataclass, asdict
import logging


class SSOProvider(str, Enum):
    """Supported SSO providers."""
    GOOGLE = 'google'
    MICROSOFT = 'microsoft'
    OKTA = 'okta'
    SAML = 'saml'
    CUSTOM_OAUTH = 'custom_oauth'


@dataclass
class SSOConfig:
    """Configuration for an SSO provider."""
    provider: str
    client_id: str
    client_secret: str
    redirect_uri: str
    tenant_id: Optional[str] = None  # For Microsoft/Okta
    domain: Optional[str] = None  # For Okta
    scopes: Optional[List[str]] = None
    saml_metadata_url: Optional[str] = None
    saml_entity_id: Optional[str] = None
    enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SSOConfig':
        return cls(**data)


@dataclass
class SSOSession:
    """Represents an SSO authentication session."""
    session_id: str
    provider: str
    state: str
    nonce: str
    code_verifier: str  # PKCE
    redirect_uri: str
    created_at: str
    expires_at: str
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SSOSession':
        return cls(**data)


class SSOHandler:
    """Handles SSO authentication flows."""
    
    # OAuth2 endpoints for known providers
    PROVIDER_ENDPOINTS = {
        SSOProvider.GOOGLE.value: {
            'auth_url': 'https://accounts.google.com/o/oauth2/v2/auth',
            'token_url': 'https://oauth2.googleapis.com/token',
            'userinfo_url': 'https://www.googleapis.com/oauth2/v3/userinfo',
            'default_scopes': ['openid', 'email', 'profile'],
        },
        SSOProvider.MICROSOFT.value: {
            'auth_url': 'https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize',
            'token_url': 'https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token',
            'userinfo_url': 'https://graph.microsoft.com/v1.0/me',
            'default_scopes': ['openid', 'email', 'profile', 'User.Read'],
        },
        SSOProvider.OKTA.value: {
            'auth_url': 'https://{domain}/oauth2/default/v1/authorize',
            'token_url': 'https://{domain}/oauth2/default/v1/token',
            'userinfo_url': 'https://{domain}/oauth2/default/v1/userinfo',
            'default_scopes': ['openid', 'email', 'profile'],
        },
    }
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'sso.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._configs: Dict[str, Dict] = {}
        self._sessions: Dict[str, Dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load SSO configs from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._configs = data.get('configs', {})
                    self._sessions = data.get('sessions', {})
            except (json.JSONDecodeError, IOError):
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                self._configs = {}
                self._sessions = {}
    
    def _save(self) -> None:
        """Persist SSO configs to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump({
                'configs': self._configs,
                'sessions': self._sessions,
            }, f, indent=2, default=str)
    
    def _generate_pkce(self) -> tuple[str, str]:
        """Generate PKCE code verifier and challenge."""
        code_verifier = secrets.token_urlsafe(64)[:128]
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).decode().rstrip('=')
        return code_verifier, code_challenge
    
    def init_saml(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Initialize SAML SSO provider.
        
        Args:
            config: SAML configuration with:
                - entity_id: Service Provider entity ID
                - metadata_url: IdP metadata URL
                - acs_url: Assertion Consumer Service URL
                - slo_url: Single Logout URL (optional)
                
        Returns:
            Configured SAML provider info
        """
        required = ['entity_id', 'metadata_url', 'acs_url']
        for field in required:
            if field not in config:
                raise ValueError(f"Missing required SAML config: {field}")
        
        saml_config = {
            'provider': SSOProvider.SAML.value,
            'entity_id': config['entity_id'],
            'metadata_url': config['metadata_url'],
            'acs_url': config['acs_url'],
            'slo_url': config.get('slo_url'),
            'enabled': True,
            'created_at': datetime.utcnow().isoformat(),
        }
        
        self._configs[SSOProvider.SAML.value] = saml_config
        self._save()
        
        return saml_config
    
    def init_oauth(self, provider: str, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Initialize OAuth2 SSO provider.
        
        Args:
            provider: Provider name (google, microsoft, okta, custom_oauth)
            config: OAuth configuration with:
                - client_id: OAuth client ID
                - client_secret: OAuth client secret
                - redirect_uri: Callback URL
                - tenant_id: (Microsoft) Azure AD tenant
                - domain: (Okta) Okta domain
                - scopes: (optional) Custom scopes
                
        Returns:
            Configured OAuth provider info
        """
        required = ['client_id', 'client_secret', 'redirect_uri']
        for field in required:
            if field not in config:
                raise ValueError(f"Missing required OAuth config: {field}")
        
        if provider == SSOProvider.MICROSOFT.value and 'tenant_id' not in config:
            raise ValueError("Microsoft OAuth requires tenant_id")
        
        if provider == SSOProvider.OKTA.value and 'domain' not in config:
            raise ValueError("Okta OAuth requires domain")
        
        # Get default scopes for known providers
        default_scopes = []
        if provider in self.PROVIDER_ENDPOINTS:
            default_scopes = self.PROVIDER_ENDPOINTS[provider]['default_scopes']
        
        oauth_config = {
            'provider': provider,
            'client_id': config['client_id'],
            'client_secret': config['client_secret'],
            'redirect_uri': config['redirect_uri'],
            'tenant_id': config.get('tenant_id'),
            'domain': config.get('domain'),
            'scopes': config.get('scopes', default_scopes),
            'enabled': True,
            'created_at': datetime.utcnow().isoformat(),
        }
        
        # For custom OAuth, require additional endpoints
        if provider == SSOProvider.CUSTOM_OAUTH.value:
            for field in ['auth_url', 'token_url', 'userinfo_url']:
                if field not in config:
                    raise ValueError(f"Custom OAuth requires {field}")
            oauth_config['auth_url'] = config['auth_url']
            oauth_config['token_url'] = config['token_url']
            oauth_config['userinfo_url'] = config['userinfo_url']
        
        self._configs[provider] = oauth_config
        self._save()
        
        return oauth_config
    
    def get_auth_url(self, provider: str) -> Dict[str, Any]:
        """
        Generate OAuth2 authorization URL for a provider.
        
        Args:
            provider: SSO provider name
            
        Returns:
            Dict with auth_url and session_id
        """
        if provider not in self._configs:
            raise ValueError(f"Provider '{provider}' not configured")
        
        config = self._configs[provider]
        if not config.get('enabled', False):
            raise ValueError(f"Provider '{provider}' is disabled")
        
        # Get endpoints
        if provider in self.PROVIDER_ENDPOINTS:
            endpoints = self.PROVIDER_ENDPOINTS[provider]
            auth_url = endpoints['auth_url']
            
            # Replace placeholders
            if provider == SSOProvider.MICROSOFT.value:
                auth_url = auth_url.replace('{tenant}', config['tenant_id'])
            elif provider == SSOProvider.OKTA.value:
                auth_url = auth_url.replace('{domain}', config['domain'])
        elif provider == SSOProvider.CUSTOM_OAUTH.value:
            auth_url = config['auth_url']
        else:
            raise ValueError(f"Unknown provider: {provider}")
        
        # Generate PKCE and state
        code_verifier, code_challenge = self._generate_pkce()
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        
        # Create session
        session_id = secrets.token_urlsafe(16)
        session = SSOSession(
            session_id=session_id,
            provider=provider,
            state=state,
            nonce=nonce,
            code_verifier=code_verifier,
            redirect_uri=config['redirect_uri'],
            created_at=datetime.utcnow().isoformat(),
            expires_at=(datetime.utcnow() + timedelta(minutes=10)).isoformat(),
        )
        
        self._sessions[session_id] = session.to_dict()
        self._save()
        
        # Build auth URL
        params = {
            'client_id': config['client_id'],
            'redirect_uri': config['redirect_uri'],
            'response_type': 'code',
            'scope': ' '.join(config.get('scopes', ['openid', 'email', 'profile'])),
            'state': state,
            'nonce': nonce,
            'code_challenge': code_challenge,
            'code_challenge_method': 'S256',
        }
        
        full_auth_url = f"{auth_url}?{urllib.parse.urlencode(params)}"
        
        return {
            'auth_url': full_auth_url,
            'session_id': session_id,
            'expires_in': 600,  # 10 minutes
        }
    
    def authenticate_sso(
        self, 
        code: str, 
        state: str, 
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Complete SSO authentication with authorization code.
        
        In a real implementation, this would:
        1. Validate state matches session
        2. Exchange code for tokens using PKCE
        3. Fetch user info from provider
        4. Return user identity
        
        Args:
            code: Authorization code from provider
            state: State parameter from callback
            session_id: Optional session ID to validate
            
        Returns:
            User identity from SSO provider
        """
        # Find session by state
        session = None
        for sid, sess in self._sessions.items():
            if sess['state'] == state:
                session = sess
                session_id = sid
                break
        
        if not session:
            raise ValueError("Invalid or expired SSO session")
        
        # Check expiry
        expires_at = datetime.fromisoformat(session['expires_at'])
        if datetime.utcnow() > expires_at:
            del self._sessions[session_id]
            self._save()
            raise ValueError("SSO session expired")
        
        provider = session['provider']
        config = self._configs.get(provider)
        
        if not config:
            raise ValueError(f"Provider '{provider}' configuration missing")
        
        # In a real implementation, we would:
        # 1. POST to token_url with code + code_verifier
        # 2. Receive access_token and id_token
        # 3. GET userinfo_url with access_token
        # 4. Parse and return user info
        
        # For this implementation, we simulate the response
        # A production system would use httpx/aiohttp to make actual requests
        
        simulated_user = {
            'provider': provider,
            'sso_id': f"{provider}_{hashlib.sha256(code.encode()).hexdigest()[:16]}",
            'email': f"user_{code[:8]}@{provider}.example.com",
            'name': f"SSO User ({provider})",
            'email_verified': True,
            'authenticated_at': datetime.utcnow().isoformat(),
            'session_id': session_id,
        }
        
        # Clean up session
        del self._sessions[session_id]
        self._save()
        
        return simulated_user
    
    def validate_token(self, token: str, provider: str) -> Optional[Dict[str, Any]]:
        """
        Validate an SSO token (for API authentication).
        
        Args:
            token: Access or ID token
            provider: SSO provider
            
        Returns:
            Token claims if valid, None otherwise
        """
        # In production, this would:
        # - For JWT tokens: verify signature using provider's public keys
        # - For opaque tokens: introspect at provider's endpoint
        
        # Simulated validation
        if not token or len(token) < 10:
            return None
        
        return {
            'valid': True,
            'provider': provider,
            'expires_at': (datetime.utcnow() + timedelta(hours=1)).isoformat(),
        }
    
    def get_provider_config(self, provider: str) -> Optional[Dict[str, Any]]:
        """Get configuration for a provider (without secrets)."""
        config = self._configs.get(provider)
        if not config:
            return None
        
        # Return without sensitive data
        return {
            'provider': config['provider'],
            'enabled': config.get('enabled', False),
            'scopes': config.get('scopes', []),
            'redirect_uri': config.get('redirect_uri'),
            'created_at': config.get('created_at'),
        }
    
    def list_providers(self) -> List[Dict[str, Any]]:
        """List all configured SSO providers."""
        return [
            self.get_provider_config(provider)
            for provider in self._configs
        ]
    
    def enable_provider(self, provider: str) -> bool:
        """Enable an SSO provider."""
        if provider not in self._configs:
            return False
        
        self._configs[provider]['enabled'] = True
        self._save()
        return True
    
    def disable_provider(self, provider: str) -> bool:
        """Disable an SSO provider."""
        if provider not in self._configs:
            return False
        
        self._configs[provider]['enabled'] = False
        self._save()
        return True
    
    def delete_provider(self, provider: str) -> bool:
        """Remove an SSO provider configuration."""
        if provider in self._configs:
            del self._configs[provider]
            self._save()
            return True
        return False
    
    def cleanup_expired_sessions(self) -> int:
        """Remove expired SSO sessions. Returns count of removed sessions."""
        now = datetime.utcnow()
        expired = []
        
        for session_id, session in self._sessions.items():
            expires_at = datetime.fromisoformat(session['expires_at'])
            if now > expires_at:
                expired.append(session_id)
        
        for session_id in expired:
            del self._sessions[session_id]
        
        if expired:
            self._save()
        
        return len(expired)
