
logger = logging.getLogger("addon-card-checker.user_manager")
"""
User Manager - Enterprise user management with JSON storage.
"""

import json
import hashlib
import secrets
import uuid
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any
import logging


class UserManager:
    """Manages enterprise users with secure authentication."""
    
    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent / 'data' / 'users.json'
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        self._users: Dict[str, Dict] = {}
        self._load()
    
    def _load(self) -> None:
        """Load users from JSON storage."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self._users = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._users = {}
    
    def _save(self) -> None:
        """Persist users to JSON storage."""
        with open(self.storage_path, 'w', encoding='utf-8') as f:
            json.dump(self._users, f, indent=2, default=str)
    
    def _hash_password(self, password: str, salt: Optional[str] = None) -> tuple[str, str]:
        """Hash password with salt using SHA-256."""
        if salt is None:
            salt = secrets.token_hex(32)
        hashed = hashlib.sha256((password + salt).encode()).hexdigest()
        return hashed, salt
    
    def _verify_password(self, password: str, hashed: str, salt: str) -> bool:
        """Verify password against stored hash."""
        computed, _ = self._hash_password(password, salt)
        return secrets.compare_digest(computed, hashed)
    
    def create_user(
        self, 
        username: str, 
        email: str, 
        password: str, 
        role: str = 'viewer'
    ) -> Dict[str, Any]:
        """
        Create a new user.
        
        Args:
            username: Unique username
            email: User email address
            password: Plain text password (will be hashed)
            role: User role (admin, editor, viewer)
            
        Returns:
            Created user dict (without password)
            
        Raises:
            ValueError: If username or email already exists
        """
        # Check for duplicates
        for user in self._users.values():
            if user['username'] == username:
                raise ValueError(f"Username '{username}' already exists")
            if user['email'] == email:
                raise ValueError(f"Email '{email}' already registered")
        
        # Hash password
        password_hash, salt = self._hash_password(password)
        
        # Create user
        user_id = str(uuid.uuid4())
        user = {
            'id': user_id,
            'username': username,
            'email': email,
            'password_hash': password_hash,
            'password_salt': salt,
            'role': role,
            'teams': [],
            'created_at': datetime.utcnow().isoformat(),
            'updated_at': datetime.utcnow().isoformat(),
            'last_login': None,
            'is_active': True,
            'sso_provider': None,
            'sso_id': None,
        }
        
        self._users[user_id] = user
        self._save()
        
        # Return without sensitive data
        return self._sanitize_user(user)
    
    def authenticate(self, username: str, password: str) -> Optional[Dict[str, Any]]:
        """
        Authenticate a user by username and password.
        
        Args:
            username: Username to authenticate
            password: Plain text password
            
        Returns:
            User dict if authentication successful, None otherwise
        """
        for user in self._users.values():
            if user['username'] == username and user['is_active']:
                if self._verify_password(password, user['password_hash'], user['password_salt']):
                    # Update last login
                    user['last_login'] = datetime.utcnow().isoformat()
                    self._save()
                    return self._sanitize_user(user)
        return None
    
    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user by ID."""
        user = self._users.get(user_id)
        return self._sanitize_user(user) if user else None
    
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """Get user by username."""
        for user in self._users.values():
            if user['username'] == username:
                return self._sanitize_user(user)
        return None
    
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """Get user by email."""
        for user in self._users.values():
            if user['email'] == email:
                return self._sanitize_user(user)
        return None
    
    def update_user(self, user_id: str, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Update user data.
        
        Args:
            user_id: User ID to update
            data: Dictionary of fields to update
            
        Returns:
            Updated user dict or None if not found
        """
        if user_id not in self._users:
            return None
        
        user = self._users[user_id]
        
        # Fields that can be updated
        allowed_fields = {'username', 'email', 'role', 'is_active'}
        
        for field, value in data.items():
            if field in allowed_fields:
                # Check uniqueness for username/email
                if field == 'username':
                    for u in self._users.values():
                        if u['id'] != user_id and u['username'] == value:
                            raise ValueError(f"Username '{value}' already exists")
                elif field == 'email':
                    for u in self._users.values():
                        if u['id'] != user_id and u['email'] == value:
                            raise ValueError(f"Email '{value}' already registered")
                user[field] = value
        
        # Handle password update separately
        if 'password' in data:
            password_hash, salt = self._hash_password(data['password'])
            user['password_hash'] = password_hash
            user['password_salt'] = salt
        
        user['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        
        return self._sanitize_user(user)
    
    def delete_user(self, user_id: str) -> bool:
        """
        Delete a user.
        
        Args:
            user_id: User ID to delete
            
        Returns:
            True if deleted, False if not found
        """
        if user_id in self._users:
            del self._users[user_id]
            self._save()
            return True
        return False
    
    def list_users(self, include_inactive: bool = False) -> List[Dict[str, Any]]:
        """
        List all users.
        
        Args:
            include_inactive: Include deactivated users
            
        Returns:
            List of user dicts
        """
        users = []
        for user in self._users.values():
            if include_inactive or user['is_active']:
                users.append(self._sanitize_user(user))
        return sorted(users, key=lambda x: x['created_at'])
    
    def link_sso(self, user_id: str, provider: str, sso_id: str) -> bool:
        """Link SSO account to user."""
        if user_id not in self._users:
            return False
        
        self._users[user_id]['sso_provider'] = provider
        self._users[user_id]['sso_id'] = sso_id
        self._users[user_id]['updated_at'] = datetime.utcnow().isoformat()
        self._save()
        return True
    
    def get_user_by_sso(self, provider: str, sso_id: str) -> Optional[Dict[str, Any]]:
        """Get user by SSO credentials."""
        for user in self._users.values():
            if user['sso_provider'] == provider and user['sso_id'] == sso_id:
                return self._sanitize_user(user)
        return None
    
    def add_team(self, user_id: str, team_id: str) -> bool:
        """Add user to a team."""
        if user_id not in self._users:
            return False
        
        if team_id not in self._users[user_id]['teams']:
            self._users[user_id]['teams'].append(team_id)
            self._save()
        return True
    
    def remove_team(self, user_id: str, team_id: str) -> bool:
        """Remove user from a team."""
        if user_id not in self._users:
            return False
        
        if team_id in self._users[user_id]['teams']:
            self._users[user_id]['teams'].remove(team_id)
            self._save()
        return True
    
    def _sanitize_user(self, user: Dict[str, Any]) -> Dict[str, Any]:
        """Remove sensitive fields from user dict."""
        return {k: v for k, v in user.items() if k not in ('password_hash', 'password_salt')}
